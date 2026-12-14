-- Regression test for Super Barba Bros. title & attract-demo R0 CHR bank switching.
local mem = emu.memType.nesMemory
local oam = emu.memType.nesSpriteRam
local function r(a) return emu.read(a, mem) end

local report = assert(io.open(OUTPUT_DIR .. '/smb-demo-barba.txt', 'w'))
local errors = 0
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not cond then errors = errors + 1 end
end

local mmc3Sel = 0
local r0Bank = -1
emu.addMemoryCallback(function(_, v) mmc3Sel = v & 0x07 end, emu.callbackType.write, 0x8000)
emu.addMemoryCallback(function(_, v)
    if mmc3Sel == 0 then r0Bank = v end
end, emu.callbackType.write, 0x8001)

local frame = 0
local sawTitleSmall = false
local sawDemoRoar = false
local sawDemoSuper = false
local sawDemoSuperOam = false
local done = false

local function finish()
    done = true
    check(sawTitleSmall, 'Title screen uses Small Wyrmling R0=0 ($0770=0, $0754=1)')
    check(sawDemoRoar, 'Attract demo Mushroom growth uses Roaring Barba R0=14 ($0770=0, $0754=0)')
    check(sawDemoSuper, 'Attract demo Super Barba uses Super Barba R0=2 ($0770=0, $0754=0)')
    check(sawDemoSuperOam, 'Attract demo Super Barba renders Full Body OAM tiles ($00-$05 and $30-$3B)')
    report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
    report:close()
    emu.stop(errors == 0 and 0 or 1)
end

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    local mode = r(0x0770)
    local task = r(0x0772)
    local size = r(0x0754)
    if frame == 45 then
        sawTitleSmall = (mode == 0 and task == 3 and size == 1 and r0Bank == 0 and r(0x7C1C) == 0)
    end
    if mode == 0 and task == 3 and size == 0 then
        if r0Bank == 14 then sawDemoRoar = true end
        if r0Bank == 2 then
            sawDemoSuper = true
            local hasHead = false
            local hasTrail = false
            for i = 0, 252, 4 do
                local y = emu.read(i, oam)
                local t = emu.read(i + 1, oam)
                if y > 0x08 and y < 0xEC then
                    if t <= 0x05 then hasHead = true end
                    if t >= 0x30 and t <= 0x3B then hasTrail = true end
                end
            end
            if hasHead and hasTrail then sawDemoSuperOam = true end
        end
    end
    if sawTitleSmall and sawDemoRoar and sawDemoSuper and sawDemoSuperOam then
        finish()
    elseif frame >= 1500 then
        finish()
    end
end, emu.eventType.endFrame)
