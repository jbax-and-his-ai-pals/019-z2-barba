-- Palace 6 Rebonack miniboss regression (room $2C):
-- 1) Dark Souls bottom boss health bar activates with boss index 2 (REBONACK).
-- 2) Defeating Rebonack triggers the Vanquished banner with boss index 2 (REBONACK)
--    and defeat word < 8 (not "LINK EVICTED").
dofile(TEST_DIR..'/newgame.lua')
local mem = emu.memType.nesMemory
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end

local report = assert(io.open(OUTPUT_DIR..'/p6_rebonack.txt', 'w'))
local errors = 0
local function check(ok, msg)
    report:write((ok and 'PASS ' or 'FAIL ')..msg..string.char(10))
    if not ok then errors = errors + 1 end
end

local frame = 0
local target = nil
local sawSoulsActive = false
local soulsBossIdx = nil
local sawVanq = false
local vanqBoss, vanqWord = nil, nil
local defeatedAt = nil
local reported = false

emu.addEventCallback(function()
    local b = newGameInput(frame)
    if frame > 1150 then
        b = {start=false, select=false, a=false, b=false, up=false, down=false, left=false, right=false}
        local px = r(0x3B)*256 + r(0x4D)
        if target then
            local bx = r(0x3C+target)*256 + r(0x4E+target)
            if bx < px - 96 then b.left = true
            elseif bx > px + 96 then b.right = true
            elseif bx < px - 28 then b.left = (frame % 6 < 4)
            elseif bx > px + 28 then b.right = (frame % 6 < 4)
            elseif bx < px and r(0x9F) ~= 2 and frame % 40 == 0 then b.left = true
            elseif bx > px and r(0x9F) ~= 1 and frame % 40 == 0 then b.right = true end
            b.a = (frame % 90 < 25)
            b.b = (frame % 10 < 3)
        else
            b.right = true
        end
    end
    emu.setInput(b, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    frame = frame + 1
    if frame == 1000 then
        w(0x700, 9)
        w(0x777, 7); w(0x778, 8); w(0x779, 8)
        w(0x783, 8); w(0x784, 8); w(0x773, 255); w(0x774, 255)
        for a = 0x77B, 0x782 do w(a, 1) end
        for a = 0x785, 0x78C do w(a, 1) end
        w(0x793, 0); w(0x796, 0)
        w(0x76F, 0); w(0x749, 0); w(0x74A, 0)
        w(0x770, 0xFF); w(0x771, 0xFF)
        w(0x707, 4); w(0x706, 2); w(0x769, 4)
        w(0x561, 0x2C); w(0x568, 5); w(0x56B, 6); w(0x56C, 1)
        w(0x701, 0); w(0x75C, 0); w(0x704, 0)
        w(0x736, 0); w(0x73D, 0); w(0x726, 1)
    end
    if frame > 1100 then
        if frame % 30 == 0 then w(0x774, 255); w(0x773, 255) end
        local best = nil
        for s = 0, 5 do
            if r(0xB6+s) == 1 then
                local id = r(0xA1+s)
                if id == 0x20 or id == 0x0A then best = s end
            end
        end
        target = best
        if r(0x6352) == 1 then
            sawSoulsActive = true
            soulsBossIdx = r(0x6354)
        end
        if r(0x6742) > 0 and r(0x6742) < 0x80 and not sawVanq then
            sawVanq = true
            vanqBoss = r(0x6745)
            vanqWord = r(0x6755)
        end
        if sawVanq and not defeatedAt then
            defeatedAt = frame
        end
    end
    if not reported and ((defeatedAt and frame >= defeatedAt + 60) or frame == 1100 + 8000) then
        reported = true
        report:write(string.format('frame=%d sawSouls=%s soulsIdx=%s sawVanq=%s vanqBoss=%s vanqWord=%s\n',
            frame, tostring(sawSoulsActive), tostring(soulsBossIdx),
            tostring(sawVanq), tostring(vanqBoss), tostring(vanqWord)))
        check(sawSoulsActive, 'Dark Souls boss bar activated for Palace 6 Rebonack')
        check(soulsBossIdx == 2, 'Dark Souls boss bar shows REBONACK (index 2)')
        check(sawVanq, 'Vanquished banner triggered on Palace 6 Rebonack defeat')
        check(vanqBoss == 2, 'Vanquished banner shows REBONACK (index 2), not LINK (5)')
        check(vanqWord ~= nil and vanqWord < 8, 'Vanquished banner uses normal defeat word (<8), not EVICTED (8)')
        report:write('RESULT '..(errors == 0 and 'PASS' or 'FAIL')..'\n')
        report:close()
        stopScenario(errors == 0 and 0 or 1)
    end
end, emu.eventType.endFrame)
