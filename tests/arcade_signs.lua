-- Verify Barba's Arcade (Rauru $1C) signs stream column-by-column in the offscreen
-- seam so each tile column scrolls onto the screen pixel-smoothly without popping.
-- Run: python tools/emulator_test.py tests/arcade_signs.lua

dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local nt = emu.memType.nesNametableRam
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end
local function readNt(addr) return emu.read(addr, nt) end

local report = assert(io.open(OUTPUT_DIR .. '/arcade-signs.txt', 'w'))
local errors = 0
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not cond then errors = errors + 1 end
end

local done = false
local function finish()
    done = true
    report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
    report:close()
    emu.stop(errors == 0 and 0 or 1)
end

-- Booth sign_col = ((xlo + 8) & 0xF0) / 8 - 4 (signed: a booth near a page's left
-- edge starts its sign in the previous page). Booth x_lo values come from
-- tools/portal_pool.py CANDIDATE_DOORS (Rauru $1C, 4 pages, 5 booths).
local boothDoors = {
    {page = 0, xlo = 0x58, name = 'P0 Waldo',
     m = {0x00, 0x01, 0x01, 0x00, 0x02, 0x03},
     rug = {0x12, 0x13, 0x14, 0x15, 0x14, 0x15, 0x14, 0x15, 0x14, 0x15, 0x16, 0x17}},
    {page = 1, xlo = 0x08, name = 'P1 Feud',
     m = {0x2A, 0x2B, 0x2C, 0x2D, 0x2E, 0x2F},
     rug = {0x5D, 0x5F, 0x60, 0x61, 0x62, 0x63, 0x64, 0x65, 0x60, 0x61, 0x66, 0x67}},
    {page = 1, xlo = 0xB8, name = 'P1 DK',
     m = {0x68, 0x68, 0x68, 0x68, 0x69, 0x6A},
     rug = {0x79, 0x7A, 0x7B, 0x7C, 0x7B, 0x7C, 0x7B, 0x7C, 0x7B, 0x7C, 0x7D, 0x7E}},
    {page = 2, xlo = 0x68, name = 'P2 Duck',
     m = {0xCA, 0xCA, 0xCA, 0xCA, 0xCB, 0xCB},
     rug = {0x12, 0x13, 0x14, 0x15, 0x14, 0x15, 0x14, 0x15, 0x14, 0x15, 0x16, 0x17}},
    {page = 3, xlo = 0x18, name = 'P3 Wheel',
     m = {0xCA, 0xCA, 0xCA, 0xCA, 0xCB, 0xCB},
     rug = {0x79, 0x7A, 0x7B, 0x7C, 0x7B, 0x7C, 0x7B, 0x7C, 0x7B, 0x7C, 0x7D, 0x7E}},
}
local booths = {}
for _, d in ipairs(boothDoors) do
    local signCol = math.floor(((d.xlo + 8) & 0xF0) / 8) - 4
    booths[#booths + 1] = {x0 = d.page * 256 + signCol * 8, name = d.name, m = d.m, rug = d.rug}
end

local frame = 0
local phase = 'boot'
local phaseStart = 0

local walkRightBadCols = 0
local walkLeftBadCols = 0
local firstBadDetail = nil
local maxCamStep = 0
local prevCamX = nil
local sawSmoothStep = false

local function checkVisibleColumns(dirLabel)
    if read(0x736) ~= 11 or read(0x561) ~= 0x1C or read(0x726) ~= 0 then return end
    local camX = read(0x72A) * 256 + read(0x72C)
    if prevCamX ~= nil then
        local step = math.abs(camX - prevCamX)
        if step > maxCamStep then maxCamStep = step end
        if step == 1 then sawSmoothStep = true end
    end
    prevCamX = camX

    for _, b in ipairs(booths) do
        for c = 0, 9 do
            local colX = b.x0 + c * 8
            local ntBase = (math.floor(colX / 256) % 2) * 0x0400
            local ntCol = math.floor(colX / 8) % 32
            -- Strictly visible on screen: [camX, camX + 255] overlaps [colX, colX + 7]
            if colX + 7 >= camX and colX <= camX + 255 then
                local r16 = readNt(ntBase + 16 * 32 + ntCol)
                local r19 = readNt(ntBase + 19 * 32 + ntCol)
                local expTop = c == 0 and b.m[1] or (c == 9 and b.m[2] or b.m[5])
                local expBot = c == 0 and b.m[3] or (c == 9 and b.m[4] or b.m[6])
                local ok = (r16 == expTop and r19 == expBot)
                if ok and c >= 2 and c <= 7 then
                    local r26 = readNt(ntBase + 26 * 32 + ntCol)
                    local r27 = readNt(ntBase + 27 * 32 + ntCol)
                    local ri = (c - 2) * 2 + 1
                    if r26 ~= b.rug[ri] or r27 ~= b.rug[ri + 1] then ok = false end
                end
                if not ok then
                    if dirLabel == 'right' then
                        walkRightBadCols = walkRightBadCols + 1
                    else
                        walkLeftBadCols = walkLeftBadCols + 1
                    end
                    if not firstBadDetail then
                        firstBadDetail = string.format('%s %s col=%d camX=%d colX=%d r16=$%02X r19=$%02X',
                            dirLabel, b.name, c, camX, colX, r16, r19)
                    end
                end
            end
        end
    end
end

emu.addEventCallback(function()
    if done then return end
    if phase == 'boot' then
        if frame < 1000 then
            emu.setInput(newGameInput(frame), 0)
        else
            emu.setInput({}, 0)
        end
    elseif phase == 'enter_arcade' then
        local ef = frame - phaseStart
        emu.setInput({up = (ef >= 10 and ef < 14)}, 0)
    elseif phase == 'walk_right' then
        emu.setInput({right = true}, 0)
    elseif phase == 'walk_left' then
        emu.setInput({left = true}, 0)
    else
        emu.setInput({}, 0)
    end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    if phase == 'boot' then
        if frame == 1000 then
            write(0x707, 1); write(0x706, 0); write(0x056B, 0); write(0x769, 3); write(0x561, 1)
            write(0x701, 0); write(0x75C, 1); write(0x704, 0); write(0x736, 0); write(0x73D, 0); write(0x726, 1)
            phase = 'load_rauru'
            phaseStart = frame
        end
    elseif phase == 'load_rauru' then
        if frame - phaseStart >= 60 and read(0x726) == 0 and read(0x736) == 11 then
            for s = 0, 5 do write(0xB6 + s, 0) end
            write(0x3B, 1); write(0x4D, 40); write(0x70, 0)
            phase = 'enter_arcade'
            phaseStart = frame
        end
    elseif phase == 'enter_arcade' then
        local ef = frame - phaseStart
        if ef > 30 and read(0x561) == 0x1C and read(0x736) == 11 and read(0x726) == 0 then
            check(true, 'Entered Barba Arcade room $1C')
            phase = 'settle_p0'
            phaseStart = frame
        elseif ef > 180 then
            check(false, 'Timed out entering Barba Arcade')
            finish()
        end
    elseif phase == 'settle_p0' then
        if frame - phaseStart >= 5 then
            checkVisibleColumns('right')
            phase = 'walk_right'
            phaseStart = frame
        end
    elseif phase == 'walk_right' then
        checkVisibleColumns('right')
        if read(0x3B) >= 3 and read(0x4D) >= 0x60 then
            check(walkRightBadCols == 0,
                string.format('All visible sign/rug columns present while walking right (bad=%d%s)',
                    walkRightBadCols, firstBadDetail and (', first=' .. firstBadDetail) or ''))
            firstBadDetail = nil
            phase = 'walk_left'
            phaseStart = frame
        elseif frame - phaseStart > 1000 then
            check(false, string.format('Timed out walking right (page=%d x=%d)', read(0x3B), read(0x4D)))
            finish()
        end
    elseif phase == 'walk_left' then
        checkVisibleColumns('left')
        if read(0x3B) == 0 and read(0x4D) <= 0x20 then
            check(walkLeftBadCols == 0,
                string.format('All visible sign/rug columns present while walking left (bad=%d%s)',
                    walkLeftBadCols, firstBadDetail and (', first=' .. firstBadDetail) or ''))
            check(sawSmoothStep and maxCamStep <= 2,
                string.format('Camera scrolled pixel-smoothly (saw1px=%s maxStep=%d)',
                    tostring(sawSmoothStep), maxCamStep))
            finish()
        elseif frame - phaseStart > 1000 then
            check(false, string.format('Timed out walking left (page=%d x=%d)', read(0x3B), read(0x4D)))
            finish()
        end
    end
end, emu.eventType.endFrame)
