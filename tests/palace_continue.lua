-- Palace-entrance continues regression:
-- 1) Default ON (OPT_FLAGS=$0D) in Palace 2 ($0707=3, $056B=2, $0561=$17) -> continues at Palace 2 entrance ($0561=$0E).
-- 2) Toggled OFF (OPT_FLAGS bit 0 = 0) in Palace 2 -> continues at North Castle ($0707=0, $0561=$00).
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end

local report = assert(io.open(OUTPUT_DIR .. '/palace_continue.txt', 'w'))
local errors = 0
local function check(ok, msg)
    report:write((ok and 'PASS ' or 'FAIL ') .. msg .. '\n')
    report:flush()
    if not ok then errors = errors + 1 end
end

local frame = 0
local age = 0
local phase = 'boot'
local pendingSave = false
local pendingNext = false
local base = nil
local caseIndex = 0
local leftSide = false

local cases = {
    {
        name = 'Palace 2 continue ON (default)',
        setup = function()
            w(0x0706, 0x00)
            w(0x0707, 0x03)
            w(0x056B, 0x02)
            w(0x0561, 0x17)
            w(0x0700, 0x01)
            w(0x0774, 0x00)
            w(0x0494, 0x01)
            w(0x050C, 0x00)
        end,
        verify = function()
            check(r(0x0707) == 0x03 and r(0x056B) == 0x02 and r(0x0561) == 0x0E and r(0x0700) == 0x03,
                string.format('Palace 2 ON respawn: world=%d town=%d room=$%02X lives=%d',
                    r(0x0707), r(0x056B), r(0x0561), r(0x0700)))
        end,
    },
    {
        name = 'Palace 2 continue OFF -> North Castle',
        setup = function()
            w(0x6844, r(0x6844) & 0xFE)
            w(0x0706, 0x00)
            w(0x0707, 0x03)
            w(0x056B, 0x02)
            w(0x0561, 0x17)
            w(0x0700, 0x01)
            w(0x0774, 0x00)
            w(0x0494, 0x01)
            w(0x050C, 0x00)
        end,
        verify = function()
            check(r(0x0707) == 0x00 and r(0x0561) == 0x00 and r(0x0700) == 0x03,
                string.format('Palace 2 OFF respawn: world=%d room=$%02X lives=%d',
                    r(0x0707), r(0x0561), r(0x0700)))
        end,
    },
}

local function nextCase()
    caseIndex = caseIndex + 1
    local c = cases[caseIndex]
    if not c then
        report:write('RESULT ' .. (errors == 0 and 'PASS' or 'FAIL') .. '\n')
        report:close()
        stopScenario(errors == 0 and 0 or 1)
        return
    end
    emu.loadSavestate(base)
    age = 0
    leftSide = false
    phase = 'dead'
    c.setup()
end

emu.addEventCallback(function()
    local b = newGameInput(frame)
    if base then
        b = {start=false,select=false,a=false,b=false,up=false,down=false,left=false,right=false}
        if phase == 'dead' and (age % 40) < 3 then
            b.start = true
        end
    end
    emu.setInput(b, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    frame = frame + 1
    if not base then
        if not pendingSave and frame >= 1000 and r(0x0736) == 0x0B and r(0x074C) == 0 then
            check(r(0x6844) == 0x0D, string.format('OPT_FLAGS default $0D (got $%02X)', r(0x6844)))
            pendingSave = true
        end
        return
    end
    if pendingNext then return end
    age = age + 1
    local c = cases[caseIndex]
    if phase == 'dead' then
        if r(0x0736) ~= 0x0B then leftSide = true end
        if leftSide and r(0x0736) == 0x0B and r(0x074C) == 0 and age > 60 then
            c.verify()
            pendingNext = true
            phase = 'wait'
        elseif age > 4000 then
            check(false, c.name .. ': timed out returning to side-view')
            pendingNext = true
            phase = 'wait'
        end
    end
end, emu.eventType.endFrame)

emu.addMemoryCallback(function()
    if pendingSave then
        pendingSave = false
        base = emu.createSavestate()
        nextCase()
    elseif pendingNext then
        pendingNext = false
        nextCase()
    end
end, emu.callbackType.exec, 0xC07B)
