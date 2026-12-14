-- Secret Bar (Mido $0B -> Room $1F): bartender serves a drink,
-- setting DRUNK_TIMER, wobbling 4 scanline IRQ bands, and bending music pitch.
dofile(TEST_DIR .. '/newgame.lua')

local mem = emu.memType.nesMemory
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end

local report = assert(io.open(OUTPUT_DIR .. '/secret_bar.txt', 'w'))
local fails = 0
local function check(ok, msg)
    report:write((ok and 'PASS ' or 'FAIL ') .. msg .. '\n')
    report:flush()
    if not ok then fails = fails + 1 end
end

local DRUNK_TIMER  = 0x6957
local DRUNK_SUB    = 0x6958
local DRUNK_LO_SQ2 = 0x695B
local DRUNK_LO_TRI = 0x695C
local DRUNK_WAS_ON = 0x695D
local IRQ_COUNT    = 0x64D7
local IRQ_X        = 0x64DC

local frame = 0
local phase = 'boot'
local phaseFrame = 0
local btn = {}
local finished = false

local sq2MinDelta, sq2MaxDelta = 999, -999
local triMinDelta, triMaxDelta = 999, -999
local bandVals = {}
local irq4Seen = false
local doorEntered = false
local barTalked1 = false
local barTalked2 = false

emu.addMemoryCallback(function(addr, val)
    if phase == 'drunk_observe' and r(DRUNK_TIMER) > 0 then
        if addr == 0x4006 and r(0xE7) ~= 0 and r(DRUNK_LO_SQ2) ~= 0 then
            local d = val - r(DRUNK_LO_SQ2)
            if d < sq2MinDelta then sq2MinDelta = d end
            if d > sq2MaxDelta then sq2MaxDelta = d end
        elseif addr == 0x400A and r(DRUNK_LO_TRI) ~= 0 then
            local d = val - r(DRUNK_LO_TRI)
            if d < triMinDelta then triMinDelta = d end
            if d > triMaxDelta then triMaxDelta = d end
        end
    end
end, emu.callbackType.write, 0x4002, 0x400A)

emu.addEventCallback(function()
    local b = newGameInput(frame)
    if phase ~= 'boot' then
        b = btn
    end
    emu.setInput(b, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if finished then return end
    frame = frame + 1
    phaseFrame = phaseFrame + 1
    btn = {start=false, select=false, a=false, b=false, up=false, down=false, left=false, right=false}

    if phase == 'boot' then
        if r(0x0736) == 0x0B then
            -- Warp to Mido $0B (page 0) using standard town load
            w(0x00B5, 1)
            w(0x0707, 1)
            w(0x0706, 0)
            w(0x0769, 3)
            w(0x056B, 3)
            w(0x0561, 0x0B)
            w(0x0568, 2)
            w(0x056C, 1)
            w(0x0701, 0)
            w(0x075C, 0)
            w(0x0704, 0)
            w(0x0736, 0)
            w(0x073D, 0)
            w(0x0726, 1)
            w(0x0748, 0x32)
            phase = 'wait_mido'
            phaseFrame = 0
        end
    elseif phase == 'wait_mido' then
        if phaseFrame >= 50 and r(0x0736) == 0x0B and r(0x0726) == 0 and r(0x0561) == 0x0B then
            -- Find open door tile ($54) on page 0 at street level (row 10..11)
            local doorCol = nil
            for row = 10, 11 do
                for col = 0, 15 do
                    if r(0x6000 + row * 16 + col) == 0x54 then
                        doorCol = col
                        break
                    end
                end
                if doorCol then break end
            end
            check(doorCol ~= nil, 'Mido $0B page 0 has open door to Secret Bar')
            if doorCol then
                local row11 = {}
                for c = 0, 15 do row11[#row11+1] = string.format('%02X', r(0x60B0 + c)) end
                report:write('INFO doorCol=' .. doorCol .. ' row11=' .. table.concat(row11, ' ') .. '\n')
                for x = 0, 5 do w(0xB6 + x, 0) end
                w(0x003B, 0)
                w(0x004D, math.max(0, doorCol * 16 - 8))
                w(0x0070, 0)
                w(0x0029, 176)
                phase = 'enter_bar'
                phaseFrame = 0
            else
                phase = 'done'
            end
        end
    elseif phase == 'enter_bar' then
        btn.up = (phaseFrame <= 20)
        if r(0x0736) == 0x0B and r(0x0561) == 0x1F then
            doorEntered = true
            phase = 'find_bartender'
            phaseFrame = 0
        elseif phaseFrame > 120 then
            report:write(string.format('INFO enter_bar timeout room=%02X mode=%d dlg=%d x=%d\n',
                r(0x0561), r(0x0736), r(0x074C), r(0x004D)))
            phase = 'done'
        end
    elseif phase == 'find_bartender' then
        if phaseFrame > 30 and r(0x0736) == 0x0B and r(0x0726) == 0 then
            local npcSlot = nil
            for x = 0, 5 do
                if r(0xB6 + x) == 1 and r(0x3C + x) == r(0x3B) then
                    npcSlot = x
                    break
                end
            end
            if npcSlot then
                local nx = r(0x4E + npcSlot)
                local px = r(0x004D)
                if math.abs(nx - px) > 20 then
                    btn.right = (px < nx)
                    btn.left = (px > nx)
                else
                    phase = 'talk_1'
                    phaseFrame = 0
                end
            elseif phaseFrame > 120 then
                check(false, 'Found bartender NPC in Room $1F')
                phase = 'done'
            end
        end
    elseif phase == 'talk_1' then
        btn.up = (phaseFrame >= 4 and phaseFrame <= 10)
        if r(DRUNK_TIMER) > 0 then
            barTalked1 = true
            check(r(DRUNK_TIMER) == 25, string.format('First drink sets DRUNK_TIMER=25 (got %d)', r(DRUNK_TIMER)))
            phase = 'dismiss_1'
            phaseFrame = 0
        elseif phaseFrame > 60 then
            report:write(string.format('INFO talk_1 timeout dlg=%d x=%d\n', r(0x074C), r(0x004D)))
            phase = 'done'
        end
    elseif phase == 'dismiss_1' then
        if r(0x074C) ~= 0 then
            btn.b = (phaseFrame % 6 < 3)
        elseif phaseFrame > 10 then
            phase = 'drunk_observe'
            phaseFrame = 0
        end
    elseif phase == 'drunk_observe' then
        if r(IRQ_COUNT) == 4 then irq4Seen = true end
        for i = 0, 3 do
            local v = r(IRQ_X + i)
            bandVals[v] = true
        end
        if phaseFrame >= 100 then
            phase = 'talk_2'
            phaseFrame = 0
        end
    elseif phase == 'talk_2' then
        btn.up = (phaseFrame <= 4)
        if r(0x074C) ~= 0 and r(DRUNK_TIMER) == 25 then
            barTalked2 = true
            check(r(DRUNK_TIMER) == 25, string.format('Second drink tops up DRUNK_TIMER=25 (got %d)', r(DRUNK_TIMER)))
            phase = 'dismiss_2'
            phaseFrame = 0
        elseif phaseFrame > 60 then
            phase = 'done'
        end
    elseif phase == 'dismiss_2' then
        if r(0x074C) ~= 0 then
            btn.b = (phaseFrame % 6 < 3)
        elseif phaseFrame > 10 then
            -- Fast-forward drunk expiration
            w(DRUNK_TIMER, 1)
            w(DRUNK_SUB, 2)
            phase = 'wait_sober'
            phaseFrame = 0
        end
    elseif phase == 'wait_sober' then
        if phaseFrame >= 15 then
            check(r(DRUNK_TIMER) == 0, string.format('DRUNK_TIMER expires to 0 (got %d)', r(DRUNK_TIMER)))
            check(r(DRUNK_WAS_ON) == 0, string.format('DRUNK_WAS_ON clears to 0 (got %d)', r(DRUNK_WAS_ON)))
            check(r(IRQ_COUNT) == 1, string.format('IRQ_COUNT restores to 1 when sober (got %d)', r(IRQ_COUNT)))
            phase = 'done'
        end
    end

    if phase == 'done' or frame >= 1800 then
        finished = true
        check(doorEntered, 'Entered Secret Bar (Room $1F) from Mido $0B')
        check(barTalked1, 'Bartender served first drink')
        check(barTalked2, 'Bartender served second drink while drunk')
        check(irq4Seen, 'Drunk mode expands scanline IRQ to 4 bands')
        local distinctX = 0
        for _ in pairs(bandVals) do distinctX = distinctX + 1 end
        check(distinctX >= 4, string.format('Scanline IRQ_X wobbles across >= 4 distinct offsets (got %d)', distinctX))
        local audioBent = (sq2MinDelta < 0 and sq2MaxDelta > 0) or (triMinDelta < 0 and triMaxDelta > 0)
        check(audioBent, string.format('Music period bends both flat and sharp (sq2=[%d..%d], tri=[%d..%d])',
            sq2MinDelta, sq2MaxDelta, triMinDelta, triMaxDelta))
        report:write(string.format('RESULT %s (%d failures)\n', fails == 0 and 'PASS' or 'FAIL', fails))
        report:close()
        emu.stop(fails == 0 and 0 or 1)
    end
end, emu.eventType.endFrame)
