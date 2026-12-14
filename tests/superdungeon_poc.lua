-- Superdungeon Proof-of-Concept regression:
-- 1. Boot New Game, exit North Castle to West Hyrule Overworld (X=$17, Y=$34).
-- 2. Verify Palace tile at (X=$16, Y=$34) and step left to enter Superdungeon.
-- 3. Verify Room 0 state, custom palette, enemies, and screenshot.
-- 4. Walk right into Room 1, verify Room 1 state, enemies, far-right wall, and screenshot.
-- 5. Walk left back to Room 0 and exit to Overworld; verify clean exit.

local outDir = OUTPUT_DIR
local report = assert(io.open(outDir .. '/superdungeon-poc.txt', 'w'))
local fails = 0

local function log(msg) report:write(msg .. '\n'); report:flush() end
local function check(ok, msg)
    if ok then log('PASS ' .. msg)
    else fails = fails + 1; log('FAIL ' .. msg) end
end
local function r(a) return emu.read(a, emu.memType.nesMemory) end
local function w(a, v) emu.write(a, v, emu.memType.nesMemory) end
local function rp(a) return emu.read(a, emu.memType.nesPpuDebug) end

dofile(TEST_DIR .. '/newgame.lua')

local frame = 0
local done = false
local phase = 'boot'
local waitFrames = 0
local seenR0Enemies = {}
local seenR1Enemies = {}
local r1MaxX = 0
local r1StuckFrames = 0

local function saveShot(name)
    local png = emu.takeScreenshot()
    local f = assert(io.open(outDir .. '/' .. name, 'wb'))
    f:write(png)
    f:close()
end

local function recordEnemies(tbl)
    for i = 0, 5 do
        if r(0x00B6 + i) ~= 0 then
            tbl[r(0x00A1 + i)] = true
        end
    end
end

local function finish(ok)
    if done then return end
    done = true
    log(string.format('RESULT %s', (ok and fails == 0) and 'PASS' or 'FAIL'))
    report:close()
    stopScenario((ok and fails == 0) and 0 or 1)
end

local curInput = {}
emu.addEventCallback(function()
    if not done then
        emu.setInput(curInput, 0)
    end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    if frame > 4500 then
        check(false, string.format('Timeout in phase=%s $0736=$%02X $0561=$%02X X=$%02X:%02X',
            phase, r(0x0736), r(0x0561), r(0x003B), r(0x004D)))
        finish(false)
        return
    end

    if phase == 'boot' then
        curInput = newGameInput(frame)
        if frame > 720 and r(0x0736) == 0x0B then
            -- In North Castle ($0736=$0B); walk left to exit to Overworld
            curInput = {}
            phase = 'exit_castle'
        end
        return
    end

    if phase == 'exit_castle' then
        curInput = {left = true}
        if r(0x0736) == 0x05 then
            curInput = {}
            phase = 'ow_wait'
            waitFrames = 0
        end
        return
    end

    if phase == 'ow_wait' then
        curInput = {}
        waitFrames = waitFrames + 1
        if waitFrames >= 10 then
            check(r(0x0074) == 0x17 and r(0x0073) == 0x34,
                string.format('Overworld pos at North Castle X=$%02X Y=$%02X', r(0x0074), r(0x0073)))
            phase = 'enter_sd'
        end
        return
    end

    if phase == 'enter_sd' then
        curInput = {left = true}
        if r(0x0736) == 0x0B and r(0x6790) == 1 then
            curInput = {}
            phase = 'r0_check'
            waitFrames = 0
        end
        return
    end

    if phase == 'r0_check' then
        waitFrames = waitFrames + 1
        if waitFrames == 5 then
            check(r(0x6790) == 1, 'SD_ACTIVE == 1')
            check(r(0x6791) == 0, 'SD_FLOOR == 0')
            check(r(0x0707) == 3, string.format('$0707 == 3 (got %d)', r(0x0707)))
            check(r(0x0561) == 0, string.format('Room 0 $0561 == 0 (got %d)', r(0x0561)))
            check(r(0x056B) == 0, string.format('$056B == 0 (got %d)', r(0x056B)))
            check(r(0x070B) == 0x04, string.format('$070B == $04 (got $%02X)', r(0x070B)))
            check(r(0x64F2) == 1, string.format('IS_CLOUD_ROOM == 1 (got %d)', r(0x64F2)))
            check(rp(0x3F06) == 0x04 and rp(0x3F07) == 0x24 and rp(0x3F0D) == 0x38,
                string.format('Custom palette PPU $3F06=$%02X $3F07=$%02X $3F0D=$%02X',
                    rp(0x3F06), rp(0x3F07), rp(0x3F0D)))
            w(0x0774, 0xFF) -- keep Barba healthy during walk
            phase = 'r0_walk'
            waitFrames = 0
        end
        return
    end

    if phase == 'r0_walk' then
        w(0x0774, 0xFF)
        local jump = (waitFrames % 45) < 15
        curInput = {right = true, a = jump}
        recordEnemies(seenR0Enemies)
        waitFrames = waitFrames + 1
        if waitFrames == 180 then
            saveShot('superdungeon-room0.png')
        end
        if r(0x0561) == 1 and r(0x0736) == 0x0B then
            check(seenR0Enemies[0x04] == true, 'Room 0 spawned Bot ($04)')
            check(seenR0Enemies[0x1F] == true or seenR0Enemies[0x06] == true,
                'Room 0 spawned Stalfos/Bubble')
            phase = 'r1_walk'
            waitFrames = 0
        end
        return
    end

    if phase == 'r1_walk' then
        w(0x0774, 0xFF)
        -- Jump periodically to clear the central lava pit
        local jump = (waitFrames % 45) < 15
        curInput = {right = true, a = jump}
        recordEnemies(seenR1Enemies)
        waitFrames = waitFrames + 1
        if waitFrames == 120 then
            saveShot('superdungeon-room1.png')
        end
        local wx = r(0x003B) * 256 + r(0x004D)
        if wx > r1MaxX then
            r1MaxX = wx
            r1StuckFrames = 0
        elseif waitFrames > 60 then
            r1StuckFrames = r1StuckFrames + 1
        end
        if r1StuckFrames >= 40 then
            check(r(0x0561) == 1, 'Room 1 right wall stops Barba inside Room 1')
            check(seenR1Enemies[0x18] == true or seenR1Enemies[0x19] == true,
                'Room 1 spawned Ironknuckle ($18/$19)')
            phase = 'r1_return'
            waitFrames = 0
        end
        return
    end

    if phase == 'r1_return' then
        w(0x0774, 0xFF)
        local jump = (waitFrames % 45) < 15
        curInput = {left = true, a = jump}
        waitFrames = waitFrames + 1
        if r(0x0561) == 0 and r(0x0736) == 0x0B then
            phase = 'r0_exit'
            waitFrames = 0
        end
        return
    end

    if phase == 'r0_exit' then
        w(0x0774, 0xFF)
        local jump = (waitFrames % 45) < 15
        curInput = {left = true, a = jump}
        waitFrames = waitFrames + 1
        if r(0x0736) == 0x05 then
            check(r(0x0707) == 0, 'Exited to Overworld ($0707 == 0)')
            check(r(0x6790) == 0, 'SD_ACTIVE == 0 on Overworld')
            check(r(0x0074) == 0x16 and r(0x0073) == 0x34,
                string.format('Overworld exit pos X=$%02X Y=$%02X', r(0x0074), r(0x0073)))
            finish(true)
        end
        return
    end
end, emu.eventType.endFrame)
