-- Standalone Barba Snake verification (Mapper 4 / 176):
--   1. Boot + SNAKE_NMI_HOOK ($7840) + debounce ($7FFF == $3C)
--   2. Standalone Start+Select stays in game
--   3. Quest Mode start -> Stage 0 Hyrule Field
--   4. 180-degree self-reverse protection + orthogonal steering + food eat + length growth
--   5. Pause & Resume (Start)
--   6. Stage 4 Clear -> Victory screen + Barba roar + standalone Start returns to Title
--   7. Endless Mode selection & gameplay
local mem = emu.memType.nesMemory
local ppu = emu.memType.nesPpuMemory
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end
local function ppuRead(a) return emu.read(a, ppu) end

local ZP_MODE       = 0x15
local ZP_PLAY_MODE  = 0x16
local ZP_STAGE      = 0x17
local ZP_LIVES      = 0x18
local ZP_CUR_DIR    = 0x19
local ZP_NEXT_DIR   = 0x1A
local ZP_SNAKE_LEN  = 0x20
local ZP_EATEN      = 0x21
local ZP_GOAL       = 0x22
local ZP_HEAD_X     = 0x23
local ZP_HEAD_Y     = 0x24
local ZP_FOOD_X     = 0x25
local ZP_FOOD_Y     = 0x26
local ZP_SCORE3     = 0x32
local ZP_TITLE_SEL  = 0x35
local ZP_ROAR_TMR   = 0x36
local ZP_MUS_ON     = 0x41
local ZP_MUS_EN     = 0x42
local ZP_MUS_STEP   = 0x43

local report = assert(io.open(OUTPUT_DIR .. '/snake_standalone.txt', 'w'))
local errors = 0
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    report:flush()
    if not cond then errors = errors + 1 end
end

local done = false
local function finish()
    if done then return end
    done = true
    report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
    report:close()
    local stop = emu.exit or emu.stop
    stop(errors == 0 and 0 or 1)
end

local frame = 0
local phase = 'boot'
local phaseStart = 0
local nmiHookCount = 0
local origNmiCount = 0
local sq1Writes, sq2Writes, triWrites, nseWrites = 0, 0, 0, 0

emu.addMemoryCallback(function() nmiHookCount = nmiHookCount + 1 end, emu.callbackType.exec, 0x7840)
emu.addMemoryCallback(function() origNmiCount = origNmiCount + 1 end, emu.callbackType.exec, 0xE000)
emu.addMemoryCallback(function() sq1Writes = sq1Writes + 1 end, emu.callbackType.write, 0x4002)
emu.addMemoryCallback(function() sq2Writes = sq2Writes + 1 end, emu.callbackType.write, 0x4006)
emu.addMemoryCallback(function() triWrites = triWrites + 1 end, emu.callbackType.write, 0x400A)
emu.addMemoryCallback(function() nseWrites = nseWrites + 1 end, emu.callbackType.write, 0x400E)

local btn = {}
emu.addEventCallback(function()
    emu.setInput(btn, 0)
end, emu.eventType.inputPolled)

local function snap(name)
    local png = emu.takeScreenshot()
    local out = assert(io.open(OUTPUT_DIR .. '/' .. name, 'wb'))
    out:write(png); out:close()
end

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    btn = {}

    if phase == 'boot' then
        if frame == 80 then
            check(nmiHookCount >= 60, 'SNAKE_NMI_HOOK ticked (' .. nmiHookCount .. ')')
            check(origNmiCount >= 60, 'SNAKE_ORIG_NMI ticked (' .. origNmiCount .. ')')
            check(read(0x7FFF) == 0x3C, string.format('Debounce reached $3C ($%02X)', read(0x7FFF)))
            check(read(ZP_MODE) == 0, string.format('Title mode active (%d)', read(ZP_MODE)))
            -- Verify DRAGON logo tiles at rows 1..4 ($2024+) drawn in NT0
            check(ppuRead(0x2044) >= 0xA8 and ppuRead(0x2068) >= 0xA8, 'Title DRAGON logo tiles drawn in NT0')
            check(read(ZP_SNAKE_LEN) >= 4,
                string.format('Title demo Barba moved, ate jar, and grew (len=%d)', read(ZP_SNAKE_LEN)))
            check(read(ZP_MUS_ON) == 1 and read(ZP_MUS_STEP) >= 6,
                string.format('Title chiptune active and advancing (mus_on=%d step=%d)', read(ZP_MUS_ON), read(ZP_MUS_STEP)))
            check(sq1Writes >= 4 and sq2Writes >= 4 and triWrites >= 4 and nseWrites >= 4,
                string.format('All 4 APU channels driven on title (sq1=%d sq2=%d tri=%d nse=%d)',
                    sq1Writes, sq2Writes, triWrites, nseWrites))
            snap('snake_title.png')
            phase = 'title_mus_toggle'
            phaseStart = frame
        end

    elseif phase == 'title_mus_toggle' then
        local dt = frame - phaseStart
        if dt >= 2 and dt < 5 then btn = {b = true} end
        if dt == 12 then
            check(read(ZP_MUS_EN) == 0 and read(ZP_MUS_ON) == 0,
                string.format('Title B toggled music OFF (en=%d on=%d)', read(ZP_MUS_EN), read(ZP_MUS_ON)))
            check(ppuRead(0x2338) == (0x1D + 14) and ppuRead(0x2339) == (0x1D + 5), 'Title MUSIC: OFF rendered in NT0')
        elseif dt >= 16 and dt < 19 then
            btn = {b = true}
        elseif dt == 26 then
            check(read(ZP_MUS_EN) == 1 and read(ZP_MUS_ON) == 1,
                string.format('Title B toggled music ON (en=%d on=%d)', read(ZP_MUS_EN), read(ZP_MUS_ON)))
            phase = 'start_select'
            phaseStart = frame
        end

    elseif phase == 'start_select' then
        btn = {start = true, select = true}
        if frame - phaseStart == 20 then
            check(read(ZP_MODE) == 0, 'Standalone Start+Select stays on Title')
            phase = 'start_quest'
            phaseStart = frame
        end

    elseif phase == 'start_quest' then
        local dt = frame - phaseStart
        if dt >= 2 and dt < 6 then btn = {start = true} end
        if dt == 60 then
            check(read(ZP_MODE) == 2 and read(ZP_PLAY_MODE) == 0,
                string.format('Quest Playing active (mode=%d play=%d)', read(ZP_MODE), read(ZP_PLAY_MODE)))
            check(read(ZP_MUS_ON) == 1 and read(ZP_MUS_EN) == 1,
                string.format('Music kept looping after game start (mus_on=%d en=%d)', read(ZP_MUS_ON), read(ZP_MUS_EN)))
            check(read(ZP_STAGE) == 0 and read(ZP_LIVES) == 3,
                string.format('Stage 1 with 3 lives (stg=%d lives=%d)', read(ZP_STAGE), read(ZP_LIVES)))
            check(read(ZP_SNAKE_LEN) == 3 and read(ZP_CUR_DIR) == 1,
                string.format('Initial length 3 facing Right (len=%d dir=%d)', read(ZP_SNAKE_LEN), read(ZP_CUR_DIR)))
            snap('snake_stage1.png')
            -- Try pressing Left (180-degree opposite of Right) -> must be ignored!
            phase = 'test_180'
            phaseStart = frame
        end

    elseif phase == 'test_180' then
        local dt = frame - phaseStart
        if dt >= 2 and dt < 6 then btn = {left = true} end
        if dt == 18 then
            check(read(ZP_CUR_DIR) == 1 and read(ZP_NEXT_DIR) == 1,
                string.format('180-degree Left reverse ignored while moving Right (cur=%d next=%d)',
                    read(ZP_CUR_DIR), read(ZP_NEXT_DIR)))
            -- Place food directly 2 tiles ahead of head!
            local hx, hy = read(ZP_HEAD_X), read(ZP_HEAD_Y)
            local fx, fy = hx + 2, hy
            -- Clear old food cell and place food at (fx, fy)
            local oldFx, oldFy = read(ZP_FOOD_X), read(ZP_FOOD_Y)
            write(0x6000 + oldFy * 14 + oldFx, 0)
            write(0x6000 + fy * 14 + fx, 3)
            write(ZP_FOOD_X, fx); write(ZP_FOOD_Y, fy)
            phase = 'test_eat'
            phaseStart = frame
        end

    elseif phase == 'test_eat' then
        local dt = frame - phaseStart
        if dt == 36 then
            check(read(ZP_SNAKE_LEN) == 4 and read(ZP_EATEN) == 1,
                string.format('Snake ate food and grew to len=4 (len=%d eaten=%d)', read(ZP_SNAKE_LEN), read(ZP_EATEN)))
            check(read(ZP_SCORE3) == 1, string.format('Score incremented to 10 (score3=%d)', read(ZP_SCORE3)))
            phase = 'test_turn_pause'
            phaseStart = frame
        end

    elseif phase == 'test_turn_pause' then
        local dt = frame - phaseStart
        if dt >= 2 and dt < 5 then btn = {up = true} end
        if dt >= 22 and dt < 26 then btn = {start = true} end
        if dt == 38 then
            check(read(ZP_CUR_DIR) == 0, string.format('Turned Up cleanly (dir=%d)', read(ZP_CUR_DIR)))
            check(read(ZP_MODE) == 3, string.format('Start paused game (mode=%d)', read(ZP_MODE)))
            check(ppuRead(0x239C) == (0x1D + 14) and ppuRead(0x239D) == 0,
                string.format('Pause footer cleanly cleared trailing SE ($239C=%02X $239D=%02X)',
                    ppuRead(0x239C), ppuRead(0x239D)))
        elseif dt >= 40 and dt < 43 then
            btn = {b = true}
        elseif dt == 48 then
            check(read(ZP_MUS_EN) == 0 and read(ZP_MUS_ON) == 0,
                string.format('Pause B toggled music OFF (en=%d on=%d)', read(ZP_MUS_EN), read(ZP_MUS_ON)))
        elseif dt >= 50 and dt < 53 then
            btn = {b = true}
        elseif dt == 58 then
            check(read(ZP_MUS_EN) == 1 and read(ZP_MUS_ON) == 1,
                string.format('Pause B toggled music ON (en=%d on=%d)', read(ZP_MUS_EN), read(ZP_MUS_ON)))
        elseif dt >= 60 and dt < 64 then
            btn = {start = true}
        elseif dt == 76 then
            check(read(ZP_MODE) == 2, string.format('Start resumed game (mode=%d)', read(ZP_MODE)))
            -- Verify no tongue sprites exist in OAM ($0200-$02FF uses tiles 01..04)
            local hasTongue = false
            for slot = 0, 63 do
                local y = read(0x0200 + slot * 4)
                local t = read(0x0200 + slot * 4 + 1)
                if y < 0xEF and t >= 1 and t <= 4 then hasTongue = true end
            end
            check(not hasTongue, 'Barba tongue sprite removed from OAM')
            -- Force crash into top wall with eaten_cnt > 0 and verify eaten_cnt resets to 0 on death!
            write(0x24, 0); write(ZP_CUR_DIR, 0); write(ZP_NEXT_DIR, 0); write(0x1C, 1)
            phase = 'test_death_reset'
            phaseStart = frame
        end

    elseif phase == 'test_death_reset' then
        local dt = frame - phaseStart
        if dt == 50 then
            check(read(ZP_MODE) == 2 and read(ZP_LIVES) == 2,
                string.format('Respawned after crash with 2 lives (mode=%d lives=%d)', read(ZP_MODE), read(ZP_LIVES)))
            check(read(ZP_EATEN) == 0 and read(ZP_SNAKE_LEN) == 3,
                string.format('Current stage counter reset to 0 on death (eaten=%d len=%d)', read(ZP_EATEN), read(ZP_SNAKE_LEN)))
            -- Advance cleanly into Stage 2 (Palace Halls) via Stage 1 clear
            write(ZP_STAGE, 1)
            write(0x1C, 2); write(0x1D, 6)
            write(ZP_EATEN, read(ZP_GOAL) - 1)
            local hx, hy = read(ZP_HEAD_X), read(ZP_HEAD_Y)
            local dx = {[0]=0, [1]=1, [2]=0, [3]=-1}
            local dy = {[0]=-1, [1]=0, [2]=1, [3]=0}
            local d = read(ZP_CUR_DIR)
            local fx, fy = hx + dx[d], hy + dy[d]
            local oldFx, oldFy = read(ZP_FOOD_X), read(ZP_FOOD_Y)
            write(0x6000 + oldFy * 14 + oldFx, 0)
            write(0x6000 + fy * 14 + fx, 3)
            write(ZP_FOOD_X, fx); write(ZP_FOOD_Y, fy)
            phase = 'wait_stage2_palace'
            phaseStart = frame
        end

    elseif phase == 'wait_stage2_palace' then
        if read(ZP_MODE) == 2 and read(ZP_STAGE) == 2 then
            phase = 'check_stage2_palace'
            phaseStart = frame
        elseif frame - phaseStart > 200 then
            check(false, string.format('Entered Stage 2 Palace Halls (mode=%d stg=%d)', read(ZP_MODE), read(ZP_STAGE)))
            finish()
        end

    elseif phase == 'check_stage2_palace' then
        if frame - phaseStart == 5 then
            local hasPathFloor = false
            for i = 0, 139 do
                if read(0x6100 + i) == 0xB4 then hasPathFloor = true end
            end
            local hasPathTile = false
            for r = 0, 19 do
                for c = 0, 27 do
                    local t = ppuRead(0x20C2 + r * 32 + c)
                    if t >= 0xB4 and t <= 0xB7 then hasPathTile = true end
                end
            end
            check(not hasPathFloor and not hasPathTile,
                'Stage 2 Palace Halls has no road/path floor tiles')
            snap('snake_stage3_palace.png')
            -- Advance cleanly into Stage 3 (Great Palace)
            write(0x1C, 2); write(0x1D, 6)
            write(ZP_EATEN, read(ZP_GOAL) - 1)
            local hx, hy = read(ZP_HEAD_X), read(ZP_HEAD_Y)
            local dx = {[0]=0, [1]=1, [2]=0, [3]=-1}
            local dy = {[0]=-1, [1]=0, [2]=1, [3]=0}
            local d = read(ZP_CUR_DIR)
            local fx, fy = hx + dx[d], hy + dy[d]
            local oldFx, oldFy = read(ZP_FOOD_X), read(ZP_FOOD_Y)
            write(0x6000 + oldFy * 14 + oldFx, 0)
            write(0x6000 + fy * 14 + fx, 3)
            write(ZP_FOOD_X, fx); write(ZP_FOOD_Y, fy)
            phase = 'wait_stage3_gp'
            phaseStart = frame
        end

    elseif phase == 'wait_stage3_gp' then
        if read(ZP_MODE) == 2 and read(ZP_STAGE) == 3 then
            phase = 'check_stage3_gp'
            phaseStart = frame
        elseif frame - phaseStart > 200 then
            check(false, string.format('Entered Stage 3 Great Palace (mode=%d stg=%d)', read(ZP_MODE), read(ZP_STAGE)))
            finish()
        end

    elseif phase == 'check_stage3_gp' then
        if frame - phaseStart == 5 then
            local p1a, p1b, p1c = ppuRead(0x3F05), ppuRead(0x3F06), ppuRead(0x3F07)
            local p3a, p3b, p3c = ppuRead(0x3F0D), ppuRead(0x3F0E), ppuRead(0x3F0F)
            check(p1a == 0x07 and p1b == 0x27 and p1c == 0x37,
                string.format('Great Palace BG Pal 1 is gold/bronze ($%02X/$%02X/$%02X)', p1a, p1b, p1c))
            check(p3a == 0x0C and p3b == 0x1C and p3c == 0x3C,
                string.format('Great Palace BG Pal 3 is teal/cyan ($%02X/$%02X/$%02X)', p3a, p3b, p3c))
            local tCorner = ppuRead(0x20C2)
            local aCorner = (ppuRead(0x23C8) >> 6) & 3
            check(tCorner == 0xD4 and aCorner == 3,
                string.format('Great Palace corner (0,0) is Teal Orb Pedestal ($%02X pal=%d)', tCorner, aCorner))
            local tPillar = ppuRead(0x21C8)
            local aPillar = (ppuRead(0x23DA) >> 4) & 3
            check(tPillar == 0xA0 and aPillar == 1,
                string.format('Great Palace pillar (3,4) is Gold Beveled Brick ($%02X pal=%d)', tPillar, aPillar))
            local tFloor = ppuRead(0x20C6)
            local aFloor = (ppuRead(0x23C9) >> 6) & 3
            check(tFloor == 0xC8 and aFloor == 1,
                string.format('Great Palace floor (2,0) is Dark Brick ($%02X pal=%d)', tFloor, aFloor))
            local tBridge = ppuRead(0x20C8)
            local aBridge = (ppuRead(0x23CA) >> 4) & 3
            check(tBridge == 0xCC and aBridge == 3,
                string.format('Great Palace causeway (3,0) is Teal Brick ($%02X pal=%d)', tBridge, aBridge))
            snap('snake_stage4_great_palace.png')
            -- Feed final pickup directly ahead of head (6,5) to trigger Victory
            write(0x1C, 2); write(0x1D, 6)
            write(ZP_EATEN, 15); write(ZP_GOAL, 16)
            local hx, hy = read(ZP_HEAD_X), read(ZP_HEAD_Y)
            local dx = {[0]=0, [1]=1, [2]=0, [3]=-1}
            local dy = {[0]=-1, [1]=0, [2]=1, [3]=0}
            local d = read(ZP_CUR_DIR)
            local fx, fy = hx + dx[d], hy + dy[d]
            local oldFx, oldFy = read(ZP_FOOD_X), read(ZP_FOOD_Y)
            write(0x6000 + oldFy * 14 + oldFx, 0)
            write(0x6000 + fy * 14 + fx, 3)
            write(ZP_FOOD_X, fx); write(ZP_FOOD_Y, fy)
            phase = 'test_victory'
            phaseStart = frame
        end

    elseif phase == 'test_victory' then
        local dt = frame - phaseStart
        if dt == 18 then
            check(read(ZP_MODE) == 7, string.format('Stage 4 clear entered Victory mode (mode=%d)', read(ZP_MODE)))
            check(read(ZP_ROAR_TMR) > 0, string.format('Victory triggered sampled Barba roar (roar_tmr=%d)', read(ZP_ROAR_TMR)))
            snap('snake_victory.png')
        elseif dt >= 30 and dt < 34 then
            btn = {start = true}
        elseif dt == 45 then
            check(read(ZP_MODE) == 0, string.format('Standalone Victory Start returned to Title (mode=%d)', read(ZP_MODE)))
            phase = 'test_endless'
            phaseStart = frame
        end

    elseif phase == 'test_endless' then
        local dt = frame - phaseStart
        if dt >= 2 and dt < 6 then btn = {down = true} end
        if dt >= 12 and dt < 16 then btn = {a = true} end
        if dt == 70 then
            check(read(ZP_TITLE_SEL) == 1, string.format('Title cursor selected Endless (sel=%d)', read(ZP_TITLE_SEL)))
            check(read(ZP_MODE) == 2 and read(ZP_PLAY_MODE) == 1,
                string.format('Endless Mode playing (mode=%d play=%d)', read(ZP_MODE), read(ZP_PLAY_MODE)))
            snap('snake_endless.png')
            write(ZP_LIVES, 1)
            phase = 'test_gameover'
            phaseStart = frame
        end

    elseif phase == 'test_gameover' then
        local dt = frame - phaseStart
        btn = {up = true}
        if read(ZP_MODE) == 6 then
            if not goStart then goStart = frame end
            if frame - goStart == 3 then
                local ok_r3 = true
                for i = 0x19, 0x1E do
                    if read(0x6200 + i) ~= 0 or ppuRead(0x23C0 + i) ~= 0 then ok_r3 = false end
                end
                local ok_r4 = true
                for i = 0x21, 0x26 do
                    if (read(0x6200 + i) % 16) ~= 0 or (ppuRead(0x23C0 + i) % 16) ~= 0 then ok_r4 = false end
                end
                check(ok_r3 and ok_r4, 'Game Over box attributes set to Pal 0 without bleed')
                snap('snake_gameover.png')
                finish()
            end
        elseif dt > 120 then
            check(false, string.format('Game Over reached (mode=%d)', read(ZP_MODE)))
            finish()
        end
    end
end, emu.eventType.endFrame)
