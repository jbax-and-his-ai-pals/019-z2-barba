-- Phase 5C: Side-view HUD Speedrun Timer (OPT_FLAGS & $02) end-to-end test.
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local ppu = emu.memType.nesPpuMemory
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end
local function rp(a) return emu.read(a, ppu) end

local report = assert(io.open(OUTPUT_DIR .. '/hud_speed_timer.txt', 'w'))
local errors = 0
local function check(ok, msg)
    report:write((ok and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not ok then errors = errors + 1 end
end

local function readHudTimerTiles()
    local t = {}
    for i = 0, 7 do
        t[i + 1] = rp(0x2037 + i)
    end
    return t
end

local function allBlank(t)
    for i = 1, 8 do
        if t[i] ~= 0xF4 then return false end
    end
    return true
end

local function expectedTiles()
    local hr  = r(0x6859)
    local min = r(0x6858)
    local sec = r(0x6857)
    return {
        0xD0 + math.floor(hr / 10),  0xD0 + (hr % 10),  0xCF,
        0xD0 + math.floor(min / 10), 0xD0 + (min % 10), 0xCF,
        0xD0 + math.floor(sec / 10), 0xD0 + (sec % 10),
    }
end

local function tilesMatch(a, b)
    for i = 1, 8 do
        if a[i] ~= b[i] then return false end
    end
    return true
end

local function fmtTiles(t)
    return string.format('%02X %02X %02X %02X %02X %02X %02X %02X',
        t[1], t[2], t[3], t[4], t[5], t[6], t[7], t[8])
end

local function saveShot(name)
    local png = emu.takeScreenshot()
    if png then
        local f = io.open(OUTPUT_DIR .. '/' .. name, 'wb')
        if f then f:write(png); f:close() end
    end
end

local frame = 0
local phase = 'boot'
local age = 0
local held = {}
local secBefore = 0
local srBefore = 0

emu.addEventCallback(function()
    local b = newGameInput(frame)
    if phase ~= 'boot' then
        b = {start=false,select=false,a=false,b=false,up=false,down=false,left=false,right=false}
        if held.start then b.start = true end
        if held.b then b.b = true end
        if held.a then b.a = true end
        if held.down then b.down = true end
    end
    emu.setInput(b, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if phase == 'done' then return end
    frame = frame + 1
    age = age + 1
    held = {}

    if phase == 'boot' then
        if frame >= 1000 and r(0x0736) == 0x0B and r(0x074C) == 0 and r(0x0726) == 0 then
            local t = readHudTimerTiles()
            check((r(0x6844) & 0x02) == 0, string.format('Default OPT_FLAGS bit 1 OFF ($%02X)', r(0x6844)))
            check(allBlank(t), 'Default HUD $2037..$203E all $F4 (' .. fmtTiles(t) .. ')')
            held.start = true
            phase = 'wait_pause1'; age = 0
        end
    elseif phase == 'wait_pause1' then
        if r(0x0524) == 5 and r(0x6697) == 2 then
            held.b = true
            phase = 'wait_opt1'; age = 0
        elseif age > 120 then
            check(false, 'Pause menu opened (1)'); report:close(); stopScenario(1); return
        end
    elseif phase == 'wait_opt1' then
        if r(0x0524) == 5 and r(0x6697) == 4 and r(0x6781) == 0 and age >= 22 then
            held.down = true
            phase = 'wait_row1_on'; age = 0
        elseif age > 120 then
            check(false, 'Options menu opened (1)'); report:close(); stopScenario(1); return
        end
    elseif phase == 'wait_row1_on' then
        if age == 4 then
            check(r(0x6699) == 1, string.format('Cursor on row 1 SPEED TIMER (slot=%d)', r(0x6699)))
            held.a = true
            phase = 'wait_toggle_on'; age = 0
        end
    elseif phase == 'wait_toggle_on' then
        if age == 4 then
            check((r(0x6844) & 0x02) == 0x02, string.format('OPT_FLAGS bit 1 toggled ON ($%02X)', r(0x6844)))
            local got = readHudTimerTiles()
            local exp = expectedTiles()
            check(tilesMatch(got, exp), 'Live preview in Options (' .. fmtTiles(got) .. ' == ' .. fmtTiles(exp) .. ')')
            saveShot('hud-speed-timer-options.png')
            held.start = true
            phase = 'wait_unpause1'; age = 0
        end
    elseif phase == 'wait_unpause1' then
        if r(0x0524) == 0 and r(0x6697) == 0 then
            secBefore = r(0x6857)
            phase = 'run_live'; age = 0
        elseif age > 120 then
            check(false, 'Unpaused after toggle ON'); report:close(); stopScenario(1); return
        end
    elseif phase == 'run_live' then
        if age == 90 then
            local secNow = r(0x6857)
            check(secNow ~= secBefore, string.format('SPEEDRUN_FRAMES+1 advanced (%d -> %d)', secBefore, secNow))
            local got = readHudTimerTiles()
            local exp = expectedTiles()
            check(tilesMatch(got, exp), 'Live HUD timer updated (' .. fmtTiles(got) .. ' == ' .. fmtTiles(exp) .. ')')
            saveShot('hud-speed-timer-live.png')
            -- Trigger Mode 9 Palace 1 corridor load (same setup as tests/hud_timing.lua)
            w(0x707,3); w(0x706,0); w(0x769,3); w(0x561,5)
            w(0x568,0); w(0x56B,1); w(0x56C,0); w(0x701,0); w(0x75C,0); w(0x704,0)
            w(0x736,0); w(0x73D,0); w(0x726,1)
            phase = 'wait_palace'; age = 0
        end
    elseif phase == 'wait_palace' then
        if r(0x0736) == 0x0B and r(0x0726) == 0 and age > 15 then
            phase = 'palace_settle'; age = 0
        elseif age > 240 then
            check(false, 'Palace 1 Mode 9 room load completed'); report:close(); stopScenario(1); return
        end
    elseif phase == 'palace_settle' then
        if age == 10 then
            local got = readHudTimerTiles()
            local exp = expectedTiles()
            check(tilesMatch(got, exp), 'Palace HUD timer redrawn (' .. fmtTiles(got) .. ' == ' .. fmtTiles(exp) .. ')')
            saveShot('hud-speed-timer-palace.png')
            held.start = true
            phase = 'wait_pause2'; age = 0
        end
    elseif phase == 'wait_pause2' then
        if r(0x0524) == 5 and r(0x6697) == 2 then
            held.b = true
            phase = 'wait_opt2'; age = 0
        elseif age > 120 then
            check(false, 'Pause menu opened (2)'); report:close(); stopScenario(1); return
        end
    elseif phase == 'wait_opt2' then
        if r(0x0524) == 5 and r(0x6697) == 4 and r(0x6781) == 0 and age >= 22 then
            held.down = true
            phase = 'wait_row1_off'; age = 0
        elseif age > 120 then
            check(false, 'Options menu opened (2)'); report:close(); stopScenario(1); return
        end
    elseif phase == 'wait_row1_off' then
        if age == 4 then
            held.a = true
            phase = 'wait_toggle_off'; age = 0
        end
    elseif phase == 'wait_toggle_off' then
        if age == 4 then
            check((r(0x6844) & 0x02) == 0, string.format('OPT_FLAGS bit 1 toggled OFF ($%02X)', r(0x6844)))
            local got = readHudTimerTiles()
            check(allBlank(got), 'HUD timer erased immediately on toggle OFF (' .. fmtTiles(got) .. ')')
            held.start = true
            phase = 'wait_unpause2'; age = 0
        end
    elseif phase == 'wait_unpause2' then
        if r(0x0524) == 0 and r(0x6697) == 0 then
            srBefore = r(0x6856) + r(0x6857) * 60
            phase = 'run_off'; age = 0
        elseif age > 120 then
            check(false, 'Unpaused after toggle OFF'); report:close(); stopScenario(1); return
        end
    elseif phase == 'run_off' then
        if age == 75 then
            local srNow = r(0x6856) + r(0x6857) * 60
            check(srNow > srBefore, string.format('SPEEDRUN_FRAMES still ticks while HUD OFF (%d -> %d)', srBefore, srNow))
            local got = readHudTimerTiles()
            check(allBlank(got), 'HUD $2037..$203E remains all $F4 while OFF (' .. fmtTiles(got) .. ')')
            report:write('RESULT ' .. (errors == 0 and 'PASS' or 'FAIL') .. '\n')
            phase = 'done'; report:close(); stopScenario(errors == 0 and 0 or 1); return
        end
    end
end, emu.eventType.endFrame)
