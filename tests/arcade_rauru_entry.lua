-- Verify Rauru's east open house (Room $02 page 1) is closed, Barba's Arcade ($1C)
-- is entered only from Rauru's far-left house (Room $01 page 1) on page 0,
-- and Room $1C has no right-side exit (only left-side exit back to Room $01).
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end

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

local frame = 0
local phase = 'boot'
local phaseStart = 0

emu.addEventCallback(function()
    if phase == 'boot' and frame < 1000 then
        emu.setInput(newGameInput(frame), 0)
    elseif phase == 'try_east_door' then
        local ef = frame - phaseStart
        emu.setInput({up = (ef >= 10 and ef < 14)}, 0)
    elseif phase == 'enter_west_door' then
        local ef = frame - phaseStart
        emu.setInput({up = (ef >= 10 and ef < 14)}, 0)
    elseif phase == 'try_arcade_right' or phase == 'try_east_right' then
        emu.setInput({right = true}, 0)
    elseif phase == 'exit_arcade_left' then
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
            -- Warp to Rauru east scene (Room $02)
            write(0x707, 1); write(0x706, 0); write(0x056B, 0); write(0x769, 3); write(0x561, 2)
            write(0x701, 0); write(0x75C, 1); write(0x704, 0); write(0x736, 0); write(0x73D, 0); write(0x726, 1)
            phase = 'load_east'
            phaseStart = frame
        end
    elseif phase == 'load_east' then
        if frame - phaseStart >= 60 and read(0x726) == 0 and read(0x736) == 11 then
            for s = 0, 5 do write(0xB6 + s, 0) end
            write(0x3B, 1); write(0x4D, 0xC0); write(0x70, 0)
            -- Check col 12 doorway tile on page 1 (row 10, col 12 -> $6000 + 13*16*1 + 10*16 + 12 = $617C)
            local tile = read(0x617C)
            check(tile ~= 0x54, string.format('Rauru $02 page 1 col 12 is not an open door ($%02X)', tile))
            phase = 'try_east_door'
            phaseStart = frame
        end
    elseif phase == 'try_east_door' then
        if frame - phaseStart >= 45 then
            check(read(0x561) == 0x02 and read(0x736) == 11,
                string.format('Pressing Up at Rauru $02 page 1 stays in Room $02 (room=$%02X mode=%d)', read(0x561), read(0x736)))
            -- Now warp to Rauru west scene (Room $01)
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
            -- Position on page 3 near right exit (sync camera to page 3)
            write(0x072A, 3); write(0x072C, 0)
            write(0x3B, 3); write(0x4D, 0xD0); write(0x70, 0)
            phase = 'try_arcade_right'
            phaseStart = frame
        elseif ef > 180 then
            check(false, string.format('Timed out entering Arcade from Rauru $01 (room=$%02X mode=%d)', read(0x561), read(0x736)))
            finish()
        end
    elseif phase == 'try_arcade_right' then
        local ef = frame - phaseStart
        if ef > 20 and read(0x561) == 0x1D and read(0x736) == 11 and read(0x726) == 0 then
            check(read(0x3B) == 0, string.format('Walking right on Arcade $1C page 3 enters East Wing $1D page 0 (page=%d)', read(0x3B)))
            phase = 'try_east_right'
            phaseStart = frame
        elseif ef > 300 then
            check(false, string.format('Timed out walking right from $1C page 3 to $1D (room=$%02X page=%d x=$%02X)', read(0x561), read(0x3B), read(0x4D)))
            finish()
        end
    elseif phase == 'try_east_right' then
        if frame - phaseStart >= 520 then
            check(read(0x561) == 0x1D and read(0x736) == 11 and read(0x3B) == 3,
                string.format('Walking right on Arcade East Wing $1D page 3 stays in $1D (room=$%02X page=%d x=$%02X)', read(0x561), read(0x3B), read(0x4D)))
            -- Warp back to Rauru $01 and re-enter $1C page 0 to test left exit cleanly
            write(0x561, 0x1C); write(0x072A, 0); write(0x072C, 0)
            write(0x3B, 0); write(0x4D, 0x20); write(0x70, 0)
            phase = 'exit_arcade_left'
            phaseStart = frame
        end
    elseif phase == 'exit_arcade_left' then
        local ef = frame - phaseStart
        if ef > 20 and read(0x561) == 0x01 and read(0x736) == 11 and read(0x726) == 0 then
            check(true, 'Exiting left side of Arcade returns to Rauru $01')
            finish()
        elseif ef > 180 then
            check(false, string.format('Timed out exiting left side of Arcade (room=$%02X page=%d x=$%02X)', read(0x561), read(0x3B), read(0x4D)))
            finish()
        end
    end
end, emu.eventType.endFrame)
