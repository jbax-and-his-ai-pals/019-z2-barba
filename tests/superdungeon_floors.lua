-- Superdungeon Stock Entrance + Bidirectional 5-Floor Elevator + HUD FL-X test.
local outDir = OUTPUT_DIR
local report = assert(io.open(outDir .. '/superdungeon-floors.txt', 'w'))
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
local curFloor = 0
local ikMinX, ikMaxX = 9999, -1
local elevYOnUp = 0
local testedEntranceBounce = false
local testedFl4Bounce = false
local lastWalkX, walkStuckFrames, jumpHold = -1, 0, 0

local function walkInput(dir, allowJump)
    if not allowJump then
        lastWalkX, walkStuckFrames, jumpHold = -1, 0, 0
        return { [dir] = true }
    end
    local wx = r(0x003B) * 256 + r(0x004D)
    if wx == lastWalkX then
        walkStuckFrames = walkStuckFrames + 1
    else
        lastWalkX = wx
        walkStuckFrames = 0
    end
    if jumpHold == 0 and (walkStuckFrames >= 20 or (frame % 60) == 0) then
        jumpHold = 18
        walkStuckFrames = 0
    end
    local jumpNow = jumpHold > 0
    if jumpHold > 0 then jumpHold = jumpHold - 1 end
    return { [dir] = true, a = jumpNow, b = (not jumpNow) and ((frame % 20) < 4) }
end

local function roomWalkDirToExit()
    local rm = r(0x0561)
    local exitRoom = r(0x67BC)
    if rm == exitRoom then
        return (r(0x67BD) == 0) and 'left' or 'right'
    end
    local connL = r(0x6AFC + rm * 4)
    if connL ~= 0xFC and (connL >> 2) == exitRoom then
        return 'left'
    end
    local connR = r(0x6AFC + rm * 4 + 3)
    if connR ~= 0xFC and (connR >> 2) == exitRoom then
        return 'right'
    end
    if rm == 0 then
        -- 3-room linear: follow whichever side is open
        return (connR == 0xFC) and 'left' or 'right'
    end
    -- Middle room R1 in 3-room linear: exitRoom is R2, away from R0
    return (connL ~= 0xFC and (connL >> 2) == 0) and 'right' or 'left'
end

local EXPECTED_WORLD = { [0] = 3, [1] = 3, [2] = 3, [3] = 3, [4] = 3 }
local EXPECTED_CHR   = { [0] = 0x04, [1] = 0x05, [2] = 0x05, [3] = 0x05, [4] = 0x05 }

local function saveShot(name)
    local png = emu.takeScreenshot()
    local f = assert(io.open(outDir .. '/' .. name, 'wb'))
    f:write(png)
    f:close()
end

local function despawnNonElevEnemies()
    for i = 0, 5 do
        if r(0x00B6 + i) ~= 0 and r(0x00A1 + i) ~= 0x13 then
            w(0x00B6 + i, 0)
        end
    end
end

local function checkHudFloor(expectedFloorIdx)
    local t0 = rp(0x2055)
    local t1 = rp(0x2056)
    local t2 = rp(0x2057)
    local t3 = rp(0x2058)
    if expectedFloorIdx == 0 then
        check(t0 == 0xF4 and t1 == 0xF4 and t2 == 0xF4 and t3 == 0xF4,
            string.format('Entrance HUD blank at $2055..$2058 (got %02X %02X %02X %02X)', t0, t1, t2, t3))
    else
        local d0 = 0xD0 + math.floor(expectedFloorIdx / 10)
        local d1 = 0xD0 + (expectedFloorIdx % 10)
        check(t0 == 0xDF and t1 == 0xE5 and t2 == d0 and t3 == d1,
            string.format('HUD FL%02d at $2055..$2058 (got %02X %02X %02X %02X)',
                expectedFloorIdx, t0, t1, t2, t3))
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
    if frame > 15000 then
        check(false, string.format('Timeout in phase=%s floor=%d $0736=$%02X $0561=$%02X X=$%02X:%02X $0754=$%02X $2A=$%02X $A7=$%02X $0743=$%02X $6791=%d',
            phase, curFloor, r(0x0736), r(0x0561), r(0x003B), r(0x004D),
            r(0x0754), r(0x002A), r(0x00A7), r(0x0743), r(0x6791)))
        finish(false)
        return
    end

    if r(0x6790) == 1 then
        w(0x0774, 0x80)
    end

    if phase == 'boot' then
        curInput = newGameInput(frame)
        if frame > 720 and r(0x0736) == 0x0B then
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
            phase = 'enter_sd'
        end
        return
    end

    if phase == 'enter_sd' then
        curInput = {left = true}
        if r(0x0736) == 0x0B and r(0x6790) == 1 then
            curInput = {}
            curFloor = 0
            phase = 'entrance_check'
            waitFrames = 0
        end
        return
    end

    if phase == 'entrance_check' then
        curInput = {}
        waitFrames = waitFrames + 1
        if waitFrames == 15 then
            check(r(0x6790) == 1 and r(0x6791) == 0, 'Entrance SD_ACTIVE == 1, SD_FLOOR == 0')
            check(r(0x0707) == 3 and r(0x070B) == 0x04, 'Entrance World 3 CHR $04')
            checkHudFloor(0)
            saveShot('sd_entrance.png')
            phase = 'walk_to_elev'
            waitFrames = 0
        end
        return
    end

    if phase == 'floor_r0_arrive_down' then
        -- Arrived from upper floor at top shaft (Y=$10); hold DOWN until flush at Y=$98
        curInput = {down = true}
        waitFrames = waitFrames + 1
        if waitFrames == 2 then
            local arrY = r(0x002A)
            check(arrY < 0x60, string.format('FL-%d arrived at top shaft (Y=$%02X)', curFloor, arrY))
        end
        if r(0x002A) >= 0x98 then
            curInput = {}
            phase = 'floor_r0_check'
            waitFrames = 0
        end
        return
    end

    if phase == 'floor_r0_check' then
        curInput = {}
        waitFrames = waitFrames + 1
        if waitFrames == 15 then
            check(r(0x6790) == 1, string.format('FL-%d SD_ACTIVE == 1', curFloor))
            check(r(0x6791) == curFloor, string.format('FL-%d SD_FLOOR == %d (got %d)', curFloor, curFloor, r(0x6791)))
            check(r(0x0561) == 0, string.format('FL-%d Room 0 $0561 == 0', curFloor))
            check(r(0x0707) == EXPECTED_WORLD[curFloor],
                string.format('FL-%d $0707 == %d (got %d)', curFloor, EXPECTED_WORLD[curFloor], r(0x0707)))
            check(r(0x070B) == EXPECTED_CHR[curFloor],
                string.format('FL-%d $070B == $%02X (got $%02X)', curFloor, EXPECTED_CHR[curFloor], r(0x070B)))
            check((r(0x6792) & 0x01) == 0,
                string.format('FL-%d R0 has no FLAG_OUTDOOR_CLOUDS ($6792=$%02X)', curFloor, r(0x6792)))
            check(r(0x7C03) == 0x08 and (r(0x7C02) & 0x80) == 0,
                string.format('FL-%d R0 is palace interior ($7C02=$%02X $7C03=$%02X)', curFloor, r(0x7C02), r(0x7C03)))
            checkHudFloor(curFloor)
            if curFloor == 1 and not testedEntranceBounce then
                saveShot('sd_fl1_room0.png')
                testedEntranceBounce = true
                phase = 'ascend_to_prev'
                waitFrames = 0
                return
            elseif curFloor == 2 then
                saveShot('sd_fl2_room0.png')
            elseif curFloor == 3 then
                saveShot('sd_fl3_room0.png')
            elseif curFloor == 4 and not testedFl4Bounce then
                saveShot('sd_fl4_room0.png')
                testedFl4Bounce = true
                phase = 'ascend_to_prev'
                waitFrames = 0
                return
            end
            phase = 'walk_to_r1'
        end
        return
    end

    if phase == 'ascend_to_prev' then
        curInput = {up = true}
        if r(0x0736) == 0x0B and r(0x6791) == curFloor - 1 then
            curFloor = curFloor - 1
            phase = 'ascend_settle_flush'
            waitFrames = 0
        end
        return
    end

    if phase == 'ascend_settle_flush' then
        curInput = {up = true}
        waitFrames = waitFrames + 1
        if waitFrames == 2 then
            local arrY = r(0x002A)
            check(arrY >= 0xA0, string.format('Ascended to FL-%d bottom shaft (Y=$%02X)', curFloor, arrY))
        end
        if r(0x002A) <= 0x98 and waitFrames >= 5 then
            -- Keep holding UP briefly to verify it stops flush at $98
            if waitFrames >= 30 then
                local yFlush = r(0x002A)
                check(yFlush >= 0x96 and yFlush <= 0x9A, string.format('Ascent stopped flush at Y=$%02X', yFlush))
                checkHudFloor(curFloor)
                curInput = {}
                phase = 'ride_elev_down'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'walk_to_r1' then
        local exitRoom = r(0x67BC)
        if r(0x0736) == 0x0B and r(0x0561) == exitRoom then
            curInput = {}
            waitFrames = 0
            phase = 'r1_settled'
            ikMinX, ikMaxX = 9999, -1
            return
        end
        despawnNonElevEnemies()
        curInput = walkInput(roomWalkDirToExit(), true)
        return
    end

    if phase == 'r1_settled' then
        curInput = {}
        waitFrames = waitFrames + 1
        if curFloor == 1 then
            if waitFrames == 20 then
                saveShot('sd_fl1_room1.png')
                check((r(0x6792) & 0x01) == 0 and r(0x7C03) == 0x08,
                    string.format('FL-1 exit room is palace interior ($6792=$%02X $7C03=$%02X)', r(0x6792), r(0x7C03)))
                phase = 'walk_to_elev'
                waitFrames = 0
            end
        elseif curFloor == 4 then
            if waitFrames == 20 then
                saveShot('sd_fl4_room1.png')
                checkHudFloor(4)
                finish(true)
            end
        else
            if waitFrames == 10 then
                phase = 'walk_to_elev'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'walk_to_elev' then
        despawnNonElevEnemies()
        local exitPage = (curFloor == 0) and 1 or r(0x67BD)
        local dir = (curFloor == 0) and 'right' or roomWalkDirToExit()
        local xlo = r(0x004D)
        local nearElev = (r(0x003B) == exitPage) and ((dir == 'right' and xlo >= 0x40) or (dir == 'left' and xlo <= 0xB0))
        curInput = walkInput(dir, not nearElev)
        local atElev = (r(0x0754) ~= 0 and r(0x003B) == exitPage) and ((dir == 'right' and xlo >= 0x70) or (dir == 'left' and xlo <= 0x80))
        if atElev then
            curInput = {}
            phase = 'settle_elev'
            waitFrames = 0
        end
        return
    end

    if phase == 'settle_elev' then
        local xlo = r(0x004D)
        if xlo < 0x70 then
            curInput = {right = true}
        elseif xlo > 0x7E then
            curInput = {left = true}
        else
            curInput = {}
        end
        waitFrames = waitFrames + 1
        if waitFrames >= 15 and xlo >= 0x70 and xlo <= 0x7E then
            curInput = {}
            if curFloor == 0 then
                elevYOnUp = r(0x002A)
                phase = 'test_elev_up'
                waitFrames = 0
            else
                phase = 'ride_elev_down'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'test_elev_up' then
        curInput = {up = true}
        waitFrames = waitFrames + 1
        if waitFrames >= 25 then
            local yNow = r(0x002A)
            check(yNow >= elevYOnUp, string.format('Entrance Elevator UP blocked (startY=$%02X nowY=$%02X)', elevYOnUp, yNow))
            curInput = {}
            phase = 'ride_elev_down'
            waitFrames = 0
        end
        return
    end

    if phase == 'ride_elev_down' then
        curInput = {down = true}
        if r(0x0736) == 0x0B and r(0x6791) == curFloor + 1 then
            curInput = {}
            curFloor = curFloor + 1
            phase = 'floor_r0_arrive_down'
            waitFrames = 0
        end
        return
    end
end, emu.eventType.endFrame)
