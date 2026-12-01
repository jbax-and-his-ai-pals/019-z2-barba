-- Three-BARREL stress probe in the Palace 2 spells checkpoint (crowded corridor).
-- Casts BARREL three times, then (1) stands still and (2) chases the barrels right,
-- counting lag frames while any barrel is active.
-- Requires the current-hash 'spells' test pack (create_test_pack.py --set spells).
-- python tools/emulator_test.py tests/perf_barrel_chase.lua
dofile(TEST_DIR..'/newgame.lua')
local mem = emu.memType.nesMemory
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end
local NL = string.char(10)
local function readFile(p) local f = assert(io.open(p, 'rb')); local d = f:read('*a'); f:close(); return d end
local digest = assert(readFile(OUTPUT_DIR..'/build-report.json'):match('"output_sha256"%s*:%s*"(%x+)"'))
local pack = OUTPUT_DIR..'/test-pack/'..digest:sub(1, 12)..'/spells/spells-p2-green.mss'
local report = assert(io.open(OUTPUT_DIR..'/perf-barrel-chase.txt', 'w'))

-- Build #1126 (before the BARREL CPU cuts): still 267 lag / chase 278 lag.
-- Build #1130: still 0 / chase 59 (the chase stalls where the room alone peaks ~27.5k).
local CASES = {
    {name='p2-3barrels-still', chase=false, frames=360, maxLag=6},
    {name='p2-3barrels-chase', chase=true,  frames=600, maxLag=90},
}

local idx, cur, pending, frame = 0, nil, false, 0
local nmiStart, nmis = nil, 0
local failures = 0
local function cycles() return emu.getState()['cpu.cycleCount'] end
local function barrels()
    local n = 0
    for _, a in ipairs({0x6688, 0x66D6, 0x66DF}) do if r(a) ~= 0 then n = n + 1 end end
    return n
end

local function finish()
    local avg = cur.nmiCount > 0 and math.floor(cur.nmiSum / cur.nmiCount) or 0
    local ok = cur.maxBarrels == 3 and cur.lag <= cur.spec.maxLag
    if not ok then failures = failures + 1 end
    report:write(string.format('%s %-18s activeFrames=%d barrels=%d lag=%d (max %d) nmiAvg=%d nmiMax=%d'..NL,
        ok and 'PASS' or 'FAIL', cur.spec.name, cur.active, cur.maxBarrels, cur.lag, cur.spec.maxLag, avg, cur.nmiMax))
    report:flush()
end

emu.addMemoryCallback(function()
    if pending then
        pending = false
        if cur then finish() end
        idx = idx + 1
        local spec = CASES[idx]
        if not spec then
            report:write('RESULT '..(failures == 0 and 'PASS' or 'FAIL')..NL)
            report:close()
            stopScenario(failures == 0 and 0 or 1)
            return
        end
        assert(emu.loadSavestate(readFile(pack)), 'spells-p2-green loads')
        w(0x749, 11); w(0x74A, 0)   -- BARREL selected, recast allowed
        cur = {spec=spec, age=0, ticks=0, lag=0, active=0, maxBarrels=0, nmiSum=0, nmiCount=0, nmiMax=0}
        nmiStart = nil
        return
    end
    nmiStart = cycles()
    nmis = nmis + 1
    if cur then cur.ticks = cur.ticks + 1 end
end, emu.callbackType.exec, 0xC07B)

emu.addMemoryCallback(function()
    if nmiStart and cur and barrels() > 0 then
        local c = cycles() - nmiStart
        cur.nmiSum = cur.nmiSum + c
        cur.nmiCount = cur.nmiCount + 1
        if c > cur.nmiMax then cur.nmiMax = c end
    end
    nmiStart = nil
end, emu.callbackType.exec, LABELS.NmiRti or 0xC1B2)

-- Inputs follow game ticks, so casts land on the same ticks whatever the lag.
emu.addEventCallback(function()
    local b = {start=false, select=false, a=false, b=false, up=false, down=false, left=false, right=false}
    if cur then
        local t = cur.ticks
        b.select = (t >= 5 and t < 7) or (t >= 35 and t < 37) or (t >= 65 and t < 67)
        b.right = cur.spec.chase and t >= 70
    end
    emu.setInput(b, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    frame = frame + 1
    if not cur then
        if frame == 30 and idx == 0 then pending = true end
        nmis = 0
        return
    end
    cur.age = cur.age + 1
    w(0x773, 255); w(0x774, 255)
    local n = barrels()
    if n > cur.maxBarrels then cur.maxBarrels = n end
    if n > 0 and cur.age > 1 then
        cur.active = cur.active + 1
        if nmis == 0 then cur.lag = cur.lag + 1 end
    end
    nmis = 0
    if cur.age == cur.spec.frames then pending = true end
end, emu.eventType.endFrame)
