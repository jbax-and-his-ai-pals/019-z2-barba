-- Barba's Beef (Family Feud) end-to-end gameplay verification.
-- Verifies:
--   1. Title screen boots and advances to Name Setup (scr=$05) with default P1="BARBA" and a Zelda II CPU name.
--   2. Stage Overview (scr=$06, mode=1) & Face-Off (scr=$09, mode=2) load Round 1 and a Zelda II Main Round puzzle ($0317 < 35).
--   3. Face-Off accepts a valid Z2 answer and advances to P1's Stage Close-Up (scr=$0D, mode=0).
--   4. Fast Money (mode=3, scr=$03) loads a Zelda II Fast Money puzzle ($031B < 27), accepts a valid Z2 answer, and triggers DPCM roar ($4015 bit 4).

local mem = emu.memType.nesMemory
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end

local results = {}
local done = false
local frame = 0
local inp = {}

local function check(cond, msg)
    results[#results + 1] = (cond and 'PASS ' or 'FAIL ') .. msg
end

local function finish()
    if done then return end
    done = true
    local allOk = true
    for _, line in ipairs(results) do
        if line:sub(1, 4) == 'FAIL' then allOk = false break end
    end
    results[#results + 1] = allOk and 'RESULT PASS' or 'RESULT FAIL'
    local f = assert(io.open(OUTPUT_DIR .. '/feud_barba_gameplay.txt', 'w'))
    f:write(table.concat(results, '\n') .. '\n')
    f:close()
    local stop = emu.exit or emu.stop
    stop(allOk and 0 or 1)
end

local ALL_MAIN = {
    [0]='HORSE HEAD', [1]='CANDLE', [2]='SHIELD', [3]='SWORD', [4]='PARAPA PALACE',
    [5]='RAURU', [6]='200', [7]='100', [8]='50', [9]='STALFOS',
    [10]='IRON KNUCKLE', [11]='WIZZROBE', [12]='FOKKA', [13]='DARIA', [14]='GRASS',
    [15]='HEALER', [16]='RAFT', [17]='P-BAG', [18]='FAIRY', [19]='THUNDER BIRD',
    [20]='CAVE', [21]='DEATH MOUNTAIN', [22]='ATTACK', [23]='LINK', [24]='ROAD',
    [25]='COURAGE', [26]='SHIELD', [27]='FIRE', [28]='FAIRY', [29]='HEAL',
    [30]='P-BAG', [31]='IRON KNUCKLE', [32]='ROCK', [33]='GELDARM', [34]='THUNDER',
}

local FM_ANS1 = {
    [0]='SCALES', [1]='200', [2]='ORANGE', [3]='TROPHY', [4]='LIFE',
    [5]='MOBLIN', [6]='WEST HYRULE', [7]='DOLL', [8]='RED', [9]='LAVA',
    [10]='LIFE', [11]='BARBA', [12]='GANON', [13]='ROCK', [14]='SPELL',
    [15]='PARAPA PALACE', [16]='NABOORU', [17]='8', [18]='SIGNS', [19]='ERROR',
    [20]='FORWARD', [21]='BARBA', [22]='BARBA', [23]='RED', [24]='LIFE',
    [25]='TEKTITE', [26]='PIT',
}

local function readFamilyName(base)
    local out = {}
    for i = 0, 9 do
        local b = read(base + i)
        local ch = b & 0x7F
        if ch >= 0x41 and ch <= 0x5A then
            out[#out + 1] = string.char(ch)
        elseif ch == 0x20 and #out > 0 then
            out[#out + 1] = ' '
        end
        if (b & 0x80) ~= 0 then break end
    end
    return table.concat(out)
end

local sawDmcRoar = false
emu.addMemoryCallback(function(addr, val)
    if (val & 0x10) ~= 0 then sawDmcRoar = true end
end, emu.callbackType.write, 0x4015)

local submitCool = 0
local function submitText(txt)
    for i = 1, #txt do write(0x0360 + i - 1, string.byte(txt, i)) end
    write(0x0360 + #txt, 0)
    write(0x035F, #txt)
    write(0x0347, 8)
    write(0x0348, 7)
    submitCool = 12
end

local phase = 'title'
local checkedNames = false
local checkedFaceoff = false
local stageEnterFrame = nil
local checkedStageWall = false
local fmFirstKbdFrame = nil
local fmSubmitted = false
local fmAccepted = false
local fmStartScore = 0
local fmWait = 0

emu.addEventCallback(function() emu.setInput(inp, 0) end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    inp = {}

    local scr = read(0x0345)
    local mode = read(0x04D3)
    local kbd = read(0x035E)
    local fms = read(0x04E2)
    local q = read(0x0317)

    if submitCool > 0 then
        submitCool = submitCool - 1
        if submitCool >= 8 and submitCool <= 10 then inp = {a = true} end
        return
    end

    if phase == 'title' then
        if scr == 0x05 then
            check(true, 'Title advanced to Name Setup (scr=$05)')
            phase = 'names'
        elseif frame > 120 and frame % 25 == 0 then
            inp = {start = true}
        end

    elseif phase == 'names' then
        if scr == 0x06 and mode == 1 then
            phase = 'overview'
        elseif frame % 24 == 0 then
            inp = {start = true}
        elseif frame % 14 < 2 then
            inp = {a = true}
        end

    elseif phase == 'overview' then
        if not checkedNames and (read(0x0300) & 0x7F) >= 0x41 and (read(0x0308) & 0x7F) >= 0x41 then
            local p1 = readFamilyName(0x0300)
            local cpu = readFamilyName(0x0308)
            checkedNames = true
            check(p1 == 'BARBA', 'Default P1 family name is BARBA (got "' .. p1 .. '")')
            check(#cpu >= 3 and cpu ~= 'SMITH' and cpu ~= 'JONES',
                'CPU family name is Zelda II opponent (got "' .. cpu .. '")')
        end
        if scr == 0x09 and mode == 2 then
            check(checkedNames, 'Family names populated before Face-Off')
            check(read(0x0310) == 1, string.format('Round 1 active ($0310=%d)', read(0x0310)))
            phase = 'faceoff'
        elseif frame % 20 == 0 then
            inp = {a = true}
        end

    elseif phase == 'faceoff' then
        if scr == 0x0D and mode == 0 then
            check(true, 'Face-Off accepted Z2 answer and entered P1 Stage Close-Up (scr=$0D)')
            check(read(0x05BD) == 0 and read(0x0047) == 0,
                string.format('BG block queue cleared on Stage Close-Up entry ($05BD=%d $47=%d)',
                    read(0x05BD), read(0x0047)))
            stageEnterFrame = frame
            phase = 'stage'
        elseif kbd == 0 and frame % 12 == 0 then
            inp = {a = true}
        elseif kbd == 1 then
            if not checkedFaceoff then
                checkedFaceoff = true
                check(q < 35, string.format('Main Round Z2 puzzle index valid ($0317=%d < 35)', q))
            end
            submitText(ALL_MAIN[q] or 'BARBA')
        end

    elseif phase == 'stage' then
        if not checkedStageWall and stageEnterFrame and frame >= stageEnterFrame + 20 then
            checkedStageWall = true
            local ntMem = emu.memType.nesNametableRam
            local bad = {}
            for off = 0x0180, 0x01FF do
                local t = emu.read(off, ntMem)
                if t ~= 0x00 then
                    bad[#bad + 1] = string.format('$%04X=%02X', 0x2000 + off, t)
                end
            end
            check(#bad == 0, 'Stage Close-Up brown wall (rows 12-15) has no stray tiles' ..
                (#bad > 0 and (' (' .. table.concat(bad, ',') .. ')') or ''))
            local ppuDbg = emu.memType.nesPpuDebug
            local portraitNonZero = 0
            local portraitChrOk = false
            for off = 0x0206, 0x02D9 do
                local t = emu.read(off, ntMem)
                if t ~= 0x00 then
                    portraitNonZero = portraitNonZero + 1
                    for b = 0, 15 do
                        if emu.read(t * 16 + b, ppuDbg) ~= 0 then portraitChrOk = true break end
                    end
                end
            end
            check(portraitNonZero >= 8 and portraitChrOk,
                string.format('Stage Close-Up contestant portraits populated with non-blank CHR (%d tiles)',
                    portraitNonZero))
        end
        -- Boost P1 to 300 so wrong-answer round end advances straight to Fast Money
        write(0x04C3, 0x2C); write(0x04C4, 0x01)
        write(0x04C5, 0x00); write(0x04C6, 0x00)
        if mode == 3 and scr == 0x03 then
            phase = 'fast_money'
        elseif kbd == 1 then
            submitText('ZZZZ')
        elseif frame % 16 == 0 then
            inp = {a = true}
        end

    elseif phase == 'fast_money' then
        if not fmFirstKbdFrame and kbd == 1 then
            fmFirstKbdFrame = frame
        end
        if fmFirstKbdFrame and not fmSubmitted and frame >= fmFirstKbdFrame + 15 and kbd == 1 then
            local fmIdx = read(0x031B)
            check(fmIdx < 27, string.format('Fast Money Z2 puzzle index valid ($031B=%d < 27)', fmIdx))
            fmStartScore = read(0x05F9)
            submitText(FM_ANS1[fmIdx] or 'BARBA')
            fmSubmitted = true
            fmWait = frame
        elseif fmSubmitted then
            if kbd == 0 then fmAccepted = true end
            if fmAccepted or frame - fmWait > 240 then
                check(fmAccepted, 'Fast Money accepted Z2 answer (kbd returned to 0)')
                check(sawDmcRoar, 'DPCM roar ($4015 bit 4) triggered during gameplay')
                finish()
            end
        elseif fms == 1 and frame % 20 == 0 then
            inp = {a = true}
        end
    end

    if frame >= 12000 then
        check(false, string.format('Timed out in phase=%s scr=%02X mode=%02X kbd=%d fms=%d',
            phase, scr, mode, kbd, fms))
        finish()
    end
end, emu.eventType.endFrame)
