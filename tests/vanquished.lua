-- Test the "<BOSS> VANQUISHED" banner sequence on Helmethead (Bosses F2).
dofile(TEST_DIR..'/newgame.lua')
local mem = emu.memType.nesMemory
local function r(addr) return emu.read(addr, mem) end
local function w(addr, val) emu.write(addr, val, mem) end
local function readFile(path)
    local f = assert(io.open(path, 'rb'))
    local d = f:read('*a')
    f:close()
    return d
end

local buildReport = readFile(OUTPUT_DIR..'/build-report.json')
local digest = assert(buildReport:match('"output_sha256"%s*:%s*"(%x+)"'))
local pack = OUTPUT_DIR..'/test-pack/'..digest:sub(1, 12)..'/bosses/'

local report = assert(io.open(OUTPUT_DIR..'/vanquished.txt', 'w'))
local errors = 0
local function check(ok, msg)
    report:write((ok and 'PASS ' or 'FAIL ')..msg..'\n')
    if not ok then errors = errors + 1 end
end

local frame = 0
local phase = 'load'
local bossSlot = nil
local seen = {}
local shotTaken = false
local keyDropped = false
local lockX, lockY = nil, nil
local movedDuringBanner = false
local menuDuringBanner = false
local spellDuringBanner = false
local unlockStartX, unlockFrames = nil, 0
local resumeFrames = 0

local loadCb
loadCb = emu.addMemoryCallback(function()
    if phase == 'load' then
        emu.loadSavestate(readFile(pack..'boss-helmethead.mss'))
        phase = 'find_boss'
        emu.removeMemoryCallback(loadCb, emu.callbackType.exec, 0x8000, 0xFFFF)
    end
end, emu.callbackType.exec, 0x8000, 0xFFFF)

emu.addEventCallback(function()
    if phase == 'find_boss' then
        emu.setInput({right = true, a = true}, 0)
    elseif phase == 'wait_vanq' and r(0x6742) >= 1 and r(0x6742) <= 4 then
        local pulse = (frame % 2) == 0
        emu.setInput({right = true, a = true, b = true, start = pulse, select = pulse}, 0)
    elseif phase == 'wait_unlock' then
        emu.setInput({right = true}, 0)
    elseif phase == 'wait_resume_controls' then
        local pulse = (frame % 4) == 1
        if resumeFrames <= 10 then
            emu.setInput({select = pulse}, 0)
        else
            emu.setInput({start = pulse}, 0)
        end
    else
        emu.setInput({}, 0)
    end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    frame = frame + 1
    if phase == 'load' or phase == 'done' then
        return
    end

    if phase == 'find_boss' then
        for slot = 0, 5 do
            if r(0xB6 + slot) == 1 and r(0xA1 + slot) == 0x21 and r(0x0728) ~= 0 then
                bossSlot = slot
                -- Trigger vanilla fatal blow: $6E1D[$21]=$FF, short flash $040E=4, $C2=0
                w(0x6E1D + 0x21, 0xFF)
                w(0x040E + slot, 4)
                w(0x00C2 + slot, 0)
                w(0x077B, 1)
                w(0x0749, 0)
                w(0x074A, 0)
                w(0x0773, 0xFF)
                w(0x076F, 0)
                phase = 'wait_vanq'
                return
            end
        end
        if frame > 500 then
            check(false, 'helmethead did not spawn')
            emu.stop(1)
        end
        return
    end

    local vs = r(0x6742)
    seen[vs] = true

    if phase == 'wait_vanq' then
        -- Key must NOT drop while Vanquished banner is active
        if vs >= 1 and vs <= 4 then
            local px = r(0x3B) * 256 + r(0x4D)
            local py = r(0x29)
            if not lockX then
                lockX, lockY = px, py
            elseif px ~= lockX or py ~= lockY then
                movedDuringBanner = true
            end
            if r(0x0524) ~= 0 then
                menuDuringBanner = true
            end
            if r(0x076F) ~= 0 or r(0x0773) ~= 0xFF then
                spellDuringBanner = true
            end
            if r(0x00AF + bossSlot) == 0x08 and r(0x00A1 + bossSlot) == 0x01 then
                check(false, 'key dropped early during VANQ_STATE='..vs)
            end
        end
        if vs == 3 and not shotTaken and r(0x6743) >= 20 then
            shotTaken = true
            -- Check screen buffer in banner band (y=102..118) and room below (y=150..175)
            local px = emu.getScreenBuffer()
            local bandBright, bandBlack, belowNonBlack = 0, 0, 0
            local bandColors, bandColorCount = {}, 0
            for y = 102, 118 do
                for x = 0, 255 do
                    local c = px[y * 256 + x + 1] & 0xFFFFFF
                    if not bandColors[c] then
                        bandColors[c] = true
                        bandColorCount = bandColorCount + 1
                    end
                    if x >= 40 and x <= 215 then
                        if c == 0 then
                            bandBlack = bandBlack + 1
                        else
                            bandBright = bandBright + 1
                        end
                    end
                end
            end
            for y = 150, 175 do
                for x = 32, 224 do
                    local c = px[y * 256 + x + 1] & 0xFFFFFF
                    if c ~= 0 then belowNonBlack = belowNonBlack + 1 end
                end
            end
            check(bandBright > 50, 'banner text pixels visible ('..bandBright..')')
            check(bandBlack > 500, 'banner dark backdrop visible ('..bandBlack..')')
            check(bandColorCount <= 4, 'no sprite pixels peek through banner (colors='..bandColorCount..')')
            check(belowNonBlack > 100, 'room below banner intact ('..belowNonBlack..')')
            local png = emu.takeScreenshot()
            local f = assert(io.open(OUTPUT_DIR..'/vanquished_helmethead.png', 'wb'))
            f:write(png)
            f:close()
        end
        if vs == 0xFF or (seen[4] and vs == 0) then
            phase = 'wait_key'
        elseif frame > 1500 then
            check(false, 'timed out waiting for VANQ_STATE=0xFF (last='..vs..', tmr='..r(0x6743)..')')
            emu.stop(1)
        end
    elseif phase == 'wait_key' then
        if r(0x00B6 + bossSlot) == 1 and r(0x00A1 + bossSlot) == 0x01 and r(0x00AF + bossSlot) == 0x08 then
            keyDropped = true
            phase = 'wait_unlock'
            unlockStartX = r(0x3B) * 256 + r(0x4D)
            unlockFrames = 0
            check(true, 'key dropped after banner finished')
            check(seen[1] and seen[2] and seen[3] and seen[4], 'visited all banner states 1..4')
            check(lockX ~= nil and not movedDuringBanner, 'player movement locked during banner')
            check(not menuDuringBanner, 'pause menu blocked during banner')
            check(not spellDuringBanner, 'spell casting blocked during banner')
        elseif frame > 1300 then
            phase = 'done'
            check(false, 'key did not drop after VANQ_STATE=0xFF')
            report:write('RESULT FAIL\n')
            report:close()
            emu.stop(1)
        end
    elseif phase == 'wait_unlock' then
        unlockFrames = unlockFrames + 1
        local px = r(0x3B) * 256 + r(0x4D)
        if px > unlockStartX then
            phase = 'wait_resume_controls'
            resumeFrames = 0
            check(true, 'player movement resumed after banner finished')
        elseif unlockFrames > 30 then
            phase = 'done'
            check(false, 'player movement did not resume after banner finished')
            report:write('RESULT FAIL\n')
            report:close()
            emu.stop(1)
        end
    elseif phase == 'wait_resume_controls' then
        resumeFrames = resumeFrames + 1
        if r(0x0524) ~= 0 and r(0x076F) ~= 0 then
            phase = 'done'
            check(true, 'pause menu and spell casting resumed after banner finished')
            report:write('RESULT '..(errors == 0 and 'PASS' or 'FAIL')..'\n')
            report:close()
            emu.stop(errors == 0 and 0 or 1)
        elseif resumeFrames > 30 then
            phase = 'done'
            check(false, string.format('controls did not resume (menu=%d spell=%d)', r(0x0524), r(0x076F)))
            report:write('RESULT FAIL\n')
            report:close()
            emu.stop(1)
        end
    end
end, emu.eventType.endFrame)
