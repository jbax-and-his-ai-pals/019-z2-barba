-- End-to-end in-ROM test for Barba Snake:
--   1. Darunia street R$0F p0 door -> R$3C Mini-Arcade marks slot discovered + opens portal message
--   2. Enter Barba Snake -> NMI ticks at $7840, Start+Select returns cleanly to Barba ($C07B) without reward
--   3. Enter Barba Snake from Barba's Arcade (R$1C p0 booth x=$C0) -> clear Stage 4 -> Victory returns cleanly,
--      grants $63BB = 1 (Serpent Fang), and sets Player Card / Arcade Clear sign
--   4. Non-town enemy kill in Zelda II triggers Serpent Fang (+4 HP heal)
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end

local report = assert(io.open(OUTPUT_DIR .. '/snake_in_rom.txt', 'w'))
local errors = 0
local done = false
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    report:flush()
    if not cond then errors = errors + 1 end
end
local function finish()
    if done then return end
    done = true
    report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
    report:close()
    emu.stop(errors == 0 and 0 or 1)
end

local frame = 0
local phase = 'boot'
local phaseStart = 0
local fedWin = false

local btn = {}
emu.addEventCallback(function()
    if phase == 'boot' and frame < 1000 then
        emu.setInput(newGameInput(frame), 0)
    else
        emu.setInput(btn, 0)
    end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    btn = {}

    if phase == 'boot' then
        if frame == 720 then
            -- Warp to Darunia street R$0F page 0 (world=2, sub=5, room=0x0F)
            write(0x707, 2); write(0x706, 0); write(0x056B, 5); write(0x769, 3); write(0x561, 0x0F)
            write(0x701, 0); write(0x75C, 0); write(0x704, 0); write(0x736, 0); write(0x73D, 0); write(0x726, 1)
            phase = 'load_darunia'
            phaseStart = frame
        end

    elseif phase == 'load_darunia' then
        if frame - phaseStart >= 35 and read(0x726) == 0 and read(0x736) == 11 and read(0x29) ~= 0 then
            for s = 0, 5 do write(0xB6 + s, 0) end
            write(0x3B, 0); write(0x4D, 0xB0); write(0x70, 0); write(0x0503, 0)
            phase = 'enter_darunia_door'
            phaseStart = frame
        elseif frame - phaseStart > 180 then
            check(false, string.format('Timed out loading Darunia (mode=%d 726=%d y=%02X 503=%02X)',
                read(0x736), read(0x726), read(0x29), read(0x0503)))
            finish()
        end

    elseif phase == 'enter_darunia_door' then
        local dt = frame - phaseStart
        if dt >= 10 and dt < 15 then btn = {up = true} end
        if dt > 30 and read(0x561) == 0x3C and read(0x726) == 0 and read(0x736) == 11 and read(0x29) ~= 0 and read(0x0503) == 0 then
            check(true, 'Darunia R$0F p0 door entered R$3C Mini-Arcade')
            check((read(0x6807) & 0x04) ~= 0, string.format('Slot 11 discovered in RA_DISCOVERY_HI ($6807=$%02X)', read(0x6807)))
            phase = 'walk_mini_door'
            phaseStart = frame
        elseif dt > 180 then
            local c9 = read(0x6000 + 9*16 + 11)
            local c10 = read(0x6000 + 10*16 + 11)
            local c11 = read(0x6000 + 11*16 + 11)
            local c12 = read(0x6000 + 12*16 + 11)
            check(false, string.format('Timed out entering R$3C (room=$%02X mode=%d y=$%02X col11=[%02X %02X %02X %02X])',
                read(0x561), read(0x736), read(0x29), c9, c10, c11, c12))
            finish()
        end

    elseif phase == 'walk_mini_door' then
        write(0x4D, 0x70); write(0x70, 0)
        phase = 'enter_snake_1'
        phaseStart = frame

    elseif phase == 'enter_snake_1' then
        local dt = frame - phaseStart
        if dt >= 4 and dt < 8 then btn = {up = true} end
        if dt == 12 then
            check(read(0x74C) == 0x02, 'Darunia R$3C portal door opened INSERT COIN box')
        end
        if dt >= 45 and read(0x74C) == 0x02 and (dt % 8) < 2 then btn = {b = true} end
        local nmi = read(0xFFFA) + read(0xFFFB) * 256
        if dt > 50 and nmi == 0x7840 then
            check(true, 'Entered Barba Snake from Darunia ($FFFA=$7840)')
            phase = 'guest_exit'
            phaseStart = frame
        elseif dt > 420 then
            check(false, string.format('Timed out entering Snake (nmi=$%04X)', nmi))
            finish()
        end

    elseif phase == 'guest_exit' then
        local dt = frame - phaseStart
        if dt >= 65 then btn = {start = true, select = true} end
        local nmi = read(0xFFFA) + read(0xFFFB) * 256
        if dt > 65 and nmi == 0xC07B then
            check(read(0x63BB) == 0, 'Start+Select returned without unlocking reward ($63BB=0)')
            phase = 'wait_z2_back1'
            phaseStart = frame
        elseif dt > 400 then
            check(false, string.format('Timed out on Start+Select return (nmi=$%04X)', nmi))
            finish()
        end

    elseif phase == 'wait_z2_back1' then
        if frame - phaseStart >= 20 and read(0x726) == 0 and read(0x736) == 11 then
            check(read(0x561) == 0x3C, string.format('Restored cleanly to R$3C (room=$%02X)', read(0x561)))
            -- Warp to Rauru street ($01) page 1 and enter Barba's Arcade ($1C) through the arcade door
            write(0x707, 1); write(0x706, 0); write(0x056B, 0); write(0x769, 3); write(0x561, 1)
            write(0x701, 0); write(0x75C, 1); write(0x704, 0); write(0x736, 0); write(0x73D, 0); write(0x726, 1)
            phase = 'load_rauru'
            phaseStart = frame
        elseif frame - phaseStart > 200 then
            check(false, string.format('Timed out waiting z2 back1 (room=%02X mode=%d 726=%d)',
                read(0x561), read(0x736), read(0x726)))
            finish()
        end

    elseif phase == 'load_rauru' then
        if frame - phaseStart >= 35 and read(0x726) == 0 and read(0x736) == 11 and read(0x29) ~= 0 then
            for s = 0, 5 do write(0xB6 + s, 0) end
            write(0x3B, 1); write(0x4D, 40); write(0x70, 0); write(0x0503, 0)
            phase = 'enter_arcade_door'
            phaseStart = frame
        elseif frame - phaseStart > 180 then
            check(false, string.format('Timed out loading Rauru (room=%02X mode=%d 726=%d)',
                read(0x561), read(0x736), read(0x726)))
            finish()
        end

    elseif phase == 'enter_arcade_door' then
        local dt = frame - phaseStart
        if dt >= 4 and dt < 8 then btn = {up = true} end
        if dt > 20 and read(0x561) == 0x1C and read(0x726) == 0 and read(0x736) == 11 and read(0x29) ~= 0 then
            for s = 0, 5 do write(0xB6 + s, 0) end
            write(0x3B, 0); write(0x4D, 0xC0); write(0x70, 0); write(0x0503, 0)
            phase = 'enter_snake_2'
            phaseStart = frame
        elseif dt > 180 then
            check(false, string.format('Timed out entering Arcade R$1C (room=%02X mode=%d 726=%d)',
                read(0x561), read(0x736), read(0x726)))
            finish()
        end

    elseif phase == 'enter_snake_2' then
        local dt = frame - phaseStart
        if dt >= 4 and dt < 8 then btn = {up = true} end
        if dt >= 45 and read(0x74C) == 0x02 and (dt % 8) < 2 then btn = {b = true} end
        local nmi = read(0xFFFA) + read(0xFFFB) * 256
        if dt > 50 and nmi == 0x7840 then
            check(true, 'Entered Barba Snake from Barba Arcade p0 booth 7 (x=$C0)')
            phase = 'play_to_win'
            phaseStart = frame
        elseif dt > 300 then
            check(false, string.format('Timed out entering Snake from Arcade (nmi=$%04X room=%02X x=%02X msg=%02X game=%02X 74C=%02X 6807=%02X)',
                nmi, read(0x561), read(0x4D), read(0x647F), read(0x648A), read(0x74C), read(0x6807)))
            finish()
        end

    elseif phase == 'play_to_win' then
        local dt = frame - phaseStart
        if dt >= 15 and (dt % 12) < 3 and read(0x15) == 0 then
            btn = {start = true}
        elseif not fedWin and read(0x15) == 2 then
            fedWin = true
            -- Stage 4 final pickup directly ahead of head
            write(0x17, 3); write(0x1C, 2); write(0x1D, 6); write(0x21, 15); write(0x22, 16)
            local dx = {[0]=0, [1]=1, [2]=0, [3]=-1}
            local dy = {[0]=-1, [1]=0, [2]=1, [3]=0}
            local d = read(0x19)
            local fx, fy = read(0x23) + dx[d], read(0x24) + dy[d]
            local oldFx, oldFy = read(0x25), read(0x26)
            write(0x6000 + oldFy * 14 + oldFx, 0)
            write(0x6000 + fy * 14 + fx, 3)
            write(0x25, fx); write(0x26, fy)
        end
        local nmi = read(0xFFFA) + read(0xFFFB) * 256
        if fedWin and nmi == 0xC07B then
            phase = 'test_fang_heal'
            phaseStart = frame
        elseif dt > 700 then
            check(false, string.format('Timed out on Stage 4 win return (mode=%d nmi=$%04X)', read(0x15), nmi))
            finish()
        end

    elseif phase == 'test_fang_heal' then
        if frame - phaseStart >= 20 and read(0x726) == 0 and read(0x736) == 11 then
            check(read(0x63BB) == 1, string.format('Stage 4 clear unlocked Serpent Fang ($63BB=$%02X)', read(0x63BB)))
            check(read(0x74C) == 0x02, 'Win return displayed SERPENT FANG dialogue in Arcade')
            -- Warp to West Hyrule grass encounter (world=0) to test Serpent Fang +4 HP on enemy kill
            write(0x707, 0); write(0x706, 0); write(0x769, 0); write(0x561, 0)
            write(0x701, 0); write(0x75C, 0); write(0x704, 0); write(0x736, 0); write(0x73D, 0); write(0x726, 1)
            write(0x74C, 0); write(0xDE, 0)
            phase = 'load_encounter'
            phaseStart = frame
        elseif frame - phaseStart > 200 then
            check(false, string.format('Timed out waiting fang dlg (mode=%d 726=%d 74C=%02X)',
                read(0x736), read(0x726), read(0x74C)))
            finish()
        end

    elseif phase == 'load_encounter' then
        if frame - phaseStart >= 20 and read(0x707) == 0 and read(0x726) == 0 and read(0x736) == 11 and read(0x3B) == 1 and read(0x0503) == 0 then
            for s = 0, 5 do write(0xB6 + s, 0) end
            -- Spawn a 1-HP Bot ($03) on Barba's current page right in front of Barba, set HP=0x20 (< max)
            local p = read(0x3B)
            local px = read(0x4D)
            local bx = px < 190 and (px + 44) or (px - 44)
            local dir = px < 190 and 1 or 2
            write(0x784, 4) -- 4 containers (max 0x7F)
            write(0x774, 0x20)
            write(0x777, 1) -- Attack level 1
            write(0x5F, dir); write(0x9F, dir); write(0x70, 0); write(0x0503, 0)
            write(0xB6, 1); write(0xA1, 4); write(0xC2, 1); write(0xA8, 0); write(0x1A, 1)
            write(0x444, 0); write(0x40E, 0); write(0x518, 0); write(0x71, 0); write(0x57E, 0)
            write(0x4E, bx); write(0x3C, p); write(0x2A, read(0x29) + 4)
            phase = 'kill_bot'
            phaseStart = frame
        elseif frame - phaseStart > 180 then
            check(false, string.format('Timed out loading encounter (mode=%d 726=%d y=%02X)',
                read(0x736), read(0x726), read(0x29)))
            finish()
        end

    elseif phase == 'kill_bot' then
        local dt = frame - phaseStart
        if (dt >= 4 and dt < 8) or (dt >= 30 and dt < 34) then btn = {b = true} end
        if dt > 10 and read(0xB6) == 0 then
            local hp = read(0x774)
            check(hp >= 0x24, string.format('Serpent Fang healed Barba on non-town kill ($0774=$%02X >= $24)', hp))
            finish()
        elseif dt > 120 then
            local hp = read(0x774)
            check(false, string.format('Timed out killing Bot (hp=$%02X bot=$%02X bx=%d px=%d 3B=%d 3C=%d)',
                hp, read(0xB6), read(0x4E), read(0x4D), read(0x3B), read(0x3C)))
            finish()
        end
    end
end, emu.eventType.endFrame)
