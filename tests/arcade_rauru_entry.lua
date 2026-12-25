-- Verify Rauru's east open house (Room $02 page 1) is closed, Barba's Arcade ($1C)
-- is entered from Rauru's far-left house (Room $01 page 1) on page 0,
-- West Wing ($1C) page 3 has a mirrored right black door to East Wing ($2A) page 0,
-- East Wing ($2A) page 3 has a solid right wall, and walking left from $2A -> $1C p3 -> $1C p0 -> Rauru $01
-- preserves indoor state and clean black doorways with zero $FF white tiles.
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local nt = emu.memType.nesNametableRam
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end
local function readNt(a) return emu.read(a, nt) end

local report = assert(io.open(OUTPUT_DIR .. '/arcade-rauru-entry.txt', 'w'))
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

local function saveShot(name)
    local png = emu.takeScreenshot()
    local f = assert(io.open(OUTPUT_DIR .. '/' .. name, 'wb'))
    f:write(png)
    f:close()
end

local function checkLeftDoorBlack(ntBase, label)
    local badFF, nonF4 = 0, 0
    for c = 0, 1 do
        for r = 19, 25 do
            local t = readNt(ntBase + r * 32 + c)
            if t == 0xFF then badFF = badFF + 1 end
            if t ~= 0xF4 then nonF4 = nonF4 + 1 end
        end
    end
    for c = 2, 3 do
        for r = 20, 25 do
            local t = readNt(ntBase + r * 32 + c)
            if t == 0xFF then badFF = badFF + 1 end
            if t ~= 0xF4 then nonF4 = nonF4 + 1 end
        end
    end
    check(badFF == 0 and nonF4 == 0,
        string.format('%s left black door is clean $F4 (badFF=%d nonF4=%d)', label, badFF, nonF4))
end

local function checkRightDoorBlack(ntBase, label)
    local badFF, nonF4 = 0, 0
    for c = 30, 31 do
        for r = 19, 25 do
            local t = readNt(ntBase + r * 32 + c)
            if t == 0xFF then badFF = badFF + 1 end
            if t ~= 0xF4 then nonF4 = nonF4 + 1 end
        end
    end
    for c = 28, 29 do
        for r = 20, 25 do
            local t = readNt(ntBase + r * 32 + c)
            if t == 0xFF then badFF = badFF + 1 end
            if t ~= 0xF4 then nonF4 = nonF4 + 1 end
        end
    end
    local wall5A = (readNt(ntBase + 16 * 32 + 28) == 0x5A and readNt(ntBase + 16 * 32 + 29) == 0x5A)
    local hdr5C = (readNt(ntBase + 19 * 32 + 28) == 0x5C and readNt(ntBase + 19 * 32 + 29) == 0x5D
        and readNt(ntBase + 18 * 32 + 30) == 0x5C and readNt(ntBase + 18 * 32 + 31) == 0x5D)
    check(badFF == 0 and nonF4 == 0 and wall5A and hdr5C,
        string.format('%s right black door is clean $F4 + angled wall (badFF=%d nonF4=%d wall5A=%s hdr5C=%s)',
            label, badFF, nonF4, tostring(wall5A), tostring(hdr5C)))
end

local frame = 0
local phase = 'boot'
local phaseStart = 0

emu.addEventCallback(function()
    if phase == 'boot' and frame < 1000 then
        emu.setInput(newGameInput(frame), 0)
    elseif phase == 'try_east_door' or phase == 'enter_west_door' then
        local ef = frame - phaseStart
        emu.setInput({up = (ef >= 10 and ef < 14)}, 0)
    elseif phase == 'try_arcade_right' or phase == 'try_east_right' then
        emu.setInput({right = true}, 0)
    elseif phase == 'walk_east_to_west' or phase == 'walk_west_to_left_door' or phase == 'exit_arcade_left' then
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
            write(0x707, 1); write(0x706, 0); write(0x056B, 0); write(0x769, 3); write(0x561, 2)
            write(0x701, 0); write(0x75C, 1); write(0x704, 0); write(0x736, 0); write(0x73D, 0); write(0x726, 1)
            phase = 'load_east'
            phaseStart = frame
        end
    elseif phase == 'load_east' then
        if frame - phaseStart >= 60 and read(0x726) == 0 and read(0x736) == 11 then
            for s = 0, 5 do write(0xB6 + s, 0) end
            write(0x3B, 1); write(0x4D, 0xC0); write(0x70, 0)
            local tile = read(0x617C)
            check(tile ~= 0x54, string.format('Rauru $02 page 1 col 12 is not an open door ($%02X)', tile))
            phase = 'try_east_door'
            phaseStart = frame
        end
    elseif phase == 'try_east_door' then
        if frame - phaseStart >= 45 then
            check(read(0x561) == 0x02 and read(0x736) == 11,
                string.format('Pressing Up at Rauru $02 page 1 stays in Room $02 (room=$%02X mode=%d)', read(0x561), read(0x736)))
            write(0x707, 1); write(0x706, 0); write(0x056B, 0); write(0x769, 3); write(0x561, 1)
            write(0x701, 0); write(0x75C, 1); write(0x704, 0); write(0x736, 0); write(0x73D, 0); write(0x726, 1)
            phase = 'load_west'
            phaseStart = frame
        end
    elseif phase == 'load_west' then
        if frame - phaseStart >= 60 and read(0x726) == 0 and read(0x736) == 11 then
            for s = 0, 5 do write(0xB6 + s, 0) end
            write(0x3B, 1); write(0x4D, 40); write(0x70, 0)
            phase = 'enter_west_door'
            phaseStart = frame
        end
    elseif phase == 'enter_west_door' then
        local ef = frame - phaseStart
        if ef > 30 and read(0x561) == 0x1C and read(0x736) == 11 and read(0x726) == 0 then
            check(read(0x3B) == 0, string.format('Rauru $01 page 1 enters Arcade $1C on page 0 (page=%d)', read(0x3B)))
            write(0x072A, 3); write(0x072C, 0); write(0x0746, 1)
            write(0x3B, 3); write(0x4D, 0xC8); write(0x70, 0)
            phase = 'check_west_right_door'
            phaseStart = frame
        elseif ef > 180 then
            check(false, string.format('Timed out entering Arcade from Rauru $01 (room=$%02X mode=%d)', read(0x561), read(0x736)))
            finish()
        end
    elseif phase == 'check_west_right_door' then
        if frame - phaseStart >= 15 then
            checkRightDoorBlack(0x0400, 'West Wing $1C p3')
            phase = 'try_arcade_right'
            phaseStart = frame
        end
    elseif phase == 'try_arcade_right' then
        local ef = frame - phaseStart
        if ef > 20 and read(0x561) == 0x2A and read(0x736) == 11 and read(0x726) == 0 then
            check(read(0x3B) == 0 and read(0x075B) == 1,
                string.format('Walking right on Arcade $1C p3 enters East Wing $2A p0 indoors (page=%d depth=%d)', read(0x3B), read(0x075B)))
            phase = 'check_east_left_door'
            phaseStart = frame
        elseif ef > 300 then
            check(false, string.format('Timed out walking right from $1C p3 to $2A (room=$%02X page=%d x=$%02X)', read(0x561), read(0x3B), read(0x4D)))
            finish()
        end
    elseif phase == 'check_east_left_door' then
        if frame - phaseStart >= 20 then
            checkLeftDoorBlack(0x0000, 'East Wing $2A p0')
            saveShot('arcade_east_left_door.png')
            phase = 'try_east_right'
            phaseStart = frame
        end
    elseif phase == 'try_east_right' then
        if frame - phaseStart >= 700 then
            check(read(0x561) == 0x2A and read(0x736) == 11 and read(0x3B) == 3 and read(0x4D) >= 0xA0,
                string.format('Walking right on Arcade East Wing $2A p3 stays in $2A (room=$%02X page=%d x=$%02X)', read(0x561), read(0x3B), read(0x4D)))
            write(0x072A, 0); write(0x072C, 0); write(0x0746, 0)
            write(0x3B, 0); write(0x4D, 0x20); write(0x70, 0)
            phase = 'walk_east_to_west'
            phaseStart = frame
        end
    elseif phase == 'walk_east_to_west' then
        local ef = frame - phaseStart
        if ef > 20 and read(0x561) == 0x1C and read(0x736) == 11 and read(0x726) == 0 and read(0xB5) >= 1 then
            check(read(0x3B) == 3 and read(0x075B) == 1,
                string.format('Walking left from $2A p0 returns to $1C p3 indoors (page=%d depth=%d)', read(0x3B), read(0x075B)))
            phase = 'check_west_return_right'
            phaseStart = frame
        elseif ef > 240 then
            check(false, string.format('Timed out walking left from $2A p0 to $1C p3 (room=$%02X page=%d x=$%02X)', read(0x561), read(0x3B), read(0x4D)))
            finish()
        end
    elseif phase == 'check_west_return_right' then
        if frame - phaseStart >= 20 then
            checkRightDoorBlack(0x0400, 'West Wing $1C p3 (return)')
            saveShot('arcade_west_right_door.png')
            phase = 'walk_west_to_left_door'
            phaseStart = frame
        end
    elseif phase == 'walk_west_to_left_door' then
        if read(0x561) == 0x1C and read(0x3B) == 0 and read(0x4D) <= 0x28 then
            phase = 'check_west_left_door'
            phaseStart = frame
        elseif frame - phaseStart > 700 then
            check(false, string.format('Timed out walking all the way left in $1C (room=$%02X page=%d x=$%02X)', read(0x561), read(0x3B), read(0x4D)))
            finish()
        end
    elseif phase == 'check_west_left_door' then
        if frame - phaseStart >= 10 then
            checkLeftDoorBlack(0x0000, 'West Wing $1C p0 (walkback)')
            saveShot('arcade_west_left_walkback.png')
            phase = 'exit_arcade_left'
            phaseStart = frame
        end
    elseif phase == 'exit_arcade_left' then
        local ef = frame - phaseStart
        if ef > 20 and read(0x561) == 0x01 and read(0x736) == 11 and read(0x726) == 0 then
            check(read(0x075B) == 0, string.format('Exiting left side of Arcade returns to Rauru $01 (depth=%d)', read(0x075B)))
            finish()
        elseif ef > 180 then
            check(false, string.format('Timed out exiting left side of Arcade (room=$%02X page=%d x=$%02X)', read(0x561), read(0x3B), read(0x4D)))
            finish()
        end
    end
end, emu.eventType.endFrame)
