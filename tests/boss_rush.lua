-- End-to-end Boss Rush Palace regression (Mapper 176 & Standalone MMC3):
-- Enters the Boss Rush Palace 1 tile above North Castle (X=$17, Y=$33),
-- descends from the Lobby through all 8 bosses back-to-back, verifies
-- Souls Boss Bar, Vanquished banners, gate shatters, Halfway Full Restore,
-- Dark Barba final victory + return to Overworld, and BOSS_RUSH_TIMES/FLAGS.
local outDir = OUTPUT_DIR
local report = assert(io.open(outDir .. '/boss-rush.txt', 'w'))
local fails = 0

local frame = 0
local function log(msg) report:write(string.format('[f=%d] %s\n', frame, msg)); report:flush() end
local function check(ok, msg)
    if ok then log('PASS ' .. msg)
    else fails = fails + 1; log('FAIL ' .. msg) end
end
local function r(a) return emu.read(a, emu.memType.nesMemory) end
local function w(a, v) emu.write(a, v, emu.memType.nesMemory) end
local function rp(a) return emu.read(a, emu.memType.nesPpuDebug) end

dofile(TEST_DIR .. '/newgame.lua')

local done = false
local phase = 'boot'
local waitFrames = 0
local curInput = {}
local curStage = 0
local stageSub = ''
local sawSouls = false
local sawVanq = false
local sawGate = false
local sawPitMode = false
local sawPitRoar = false
local sawPitPose = false
local pitShotTaken = false
local prevStage = 0

local function saveShot(name)
    local png = emu.takeScreenshot()
    local f = assert(io.open(outDir .. '/' .. name, 'wb'))
    f:write(png)
    f:close()
end

local function grantMaxStats()
    w(0x0777, 8); w(0x0778, 8); w(0x0779, 8) -- Atk/Mag/Life 8
    w(0x0783, 8); w(0x0784, 8)               -- 8 MP/HP containers
    w(0x0773, 0xFF); w(0x0774, 0xFF)
    for i = 0, 7 do w(0x077B + i, 1) end
    w(0x0796, 0x14) -- Downstab ($10) & Upstab ($04)
end

local function finish(ok)
    if done then return end
    done = true
    log(string.format('RESULT %s', (ok and fails == 0) and 'PASS' or 'FAIL'))
    report:close()
    stopScenario((ok and fails == 0) and 0 or 1)
end

emu.addEventCallback(function()
    if not done then emu.setInput(curInput, 0) end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    if frame > 20000 then
        saveShot('br-timeout.png')
        local slots = ''
        for s = 0, 5 do
            if r(0x00B6 + s) ~= 0 then
                slots = slots .. string.format('[%d:id=%02X,x=%02X%02X,hp=%02X,u=%02X]',
                    s, r(0x00A1 + s), r(0x003C + s), r(0x004E + s), r(0x00C2 + s), r(0x0081 + s))
            end
        end
        check(false, string.format('Timeout in phase=%s stage=%d sub=%s $0736=$%02X X=$%02X:%02X Y=$%02X $0728=$%02X $6742=$%02X gate=$%02X/%02X/%02X 6E1B=$%02X slots=%s',
            phase, curStage, stageSub, r(0x0736), r(0x003B), r(0x004D), r(0x0029), r(0x0728), r(0x6742), r(0x6225), r(0x6235), r(0x6245), r(0x6E1B), slots))
        finish(false)
        return
    end

    -- Keep Barba alive during the 8-boss gauntlet (during Stage 4 walk_to_pit we drop HP/MP to test Halfway heal)
    if r(0x6790) == 2 and curStage >= 1 then
        if not (curStage == 4 and stageSub == 'walk_to_pit') then
            w(0x0774, 0x80)
            w(0x0773, 0xFF)
        end
        -- Avoid triggering the Level Up modal mid-test (already Lv 8/8/8)
        w(0x0775, 0)
        w(0x0776, 0)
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
            check(r(0x0073) == 0x34 and r(0x0074) == 0x17, string.format('Outside North Castle ($73=$%02X,$74=$%02X)', r(0x0073), r(0x0074)))
            phase = 'enter_br'
        end
        return
    end

    if phase == 'enter_br' then
        curInput = {up = true}
        if r(0x0736) == 0x0B and r(0x6790) == 2 then
            curInput = {}
            phase = 'lobby'
            waitFrames = 0
        end
        return
    end

    if phase == 'lobby' then
        curInput = {}
        waitFrames = waitFrames + 1
        if waitFrames == 20 then
            check(r(0x6790) == 2 and r(0x6782) == 0, 'Boss Rush Lobby active (SD_ACTIVE=2, BR_STAGE=0)')
            check(r(0x6792) == 0x01, 'Lobby outdoor cloud flag set (no elevator)')
            -- Verify HUD "RUSH" at $2055..$2058
            local h0, h1, h2, h3 = rp(0x2055), rp(0x2056), rp(0x2057), rp(0x2058)
            check(h0 == 0xEB and h1 == 0xEE and h2 == 0xEC and h3 == 0xE1,
                string.format('Lobby HUD RUSH (%02X %02X %02X %02X)', h0, h1, h2, h3))
            saveShot('br-lobby.png')
            grantMaxStats()
            -- Walk right to drop into the Lobby pit at col 23..24
            phase = 'lobby_walk'
            waitFrames = 0
        end
        return
    end

    if phase == 'lobby_walk' then
        if r(0x0736) == 0x0F then
            sawPitMode = true
            if r(0x05EE) == 0x81 then sawPitRoar = true end
            if r(0x0080) == 0x09 then sawPitPose = true end
            if not pitShotTaken and r(0x0029) >= 0x60 then
                pitShotTaken = true
                saveShot('br-pitfall.png')
            end
        end
        if r(0x0736) == 0x0B then
            local px = r(0x003B) * 256 + r(0x004D)
            local jmp = (px >= 0x40 and px <= 0x80 and (frame % 16) < 8)
            curInput = jmp and {right = true, a = true} or {right = true}
        else
            curInput = {}
        end
        if r(0x0736) == 0x0B and r(0x6782) == 1 and r(0x0726) == 0 then
            check(sawPitMode, 'Lobby pit triggered Mode $0F fall scene')
            check(sawPitRoar, 'Lobby pit played FALL_ROAR ($05EE=$81)')
            check(sawPitPose, 'Lobby pit drew Barba downstabbing/falling pose ($80=$09)')
            check(r(0x0029) < 0x50, string.format('Stage 1 dropped in from ceiling ($29=$%02X)', r(0x0029)))
            curInput = {}
            curStage = 1
            phase = 'boss_stage'
            stageSub = 'walk_to_arena'
            sawSouls = false
            sawVanq = false
            sawGate = false
            waitFrames = 0
        end
        return
    end

    if phase == 'boss_stage' then
        if curStage == 8 and r(0x6790) == 0 then
            curInput = {}
            phase = 'verify_win'
            waitFrames = 0
            return
        end
        local st = r(0x6782)
        if st ~= curStage then
            -- Transitioned!
            check(sawPitMode and sawPitRoar,
                string.format('Stage %d -> %d transitioned via pit + FALL_ROAR', curStage, st))
            if curStage == 4 then
                -- Halfway Full Restore check after Carock!
                check(r(0x0774) == 0xFF and r(0x0773) == 0xFF,
                    string.format('Halfway full HP/MP restore after Carock (HP=$%02X MP=$%02X)', r(0x0774), r(0x0773)))
            end
            curStage = st
            stageSub = 'walk_to_arena'
            sawSouls = false
            sawVanq = false
            sawGate = false
            waitFrames = 0
        end

        if stageSub == 'walk_to_arena' then
            if r(0x0736) == 0x0B and r(0x0726) == 0 then
                waitFrames = waitFrames + 1
                if waitFrames == 5 then
                    local h0, h1, h2, h3 = rp(0x2055), rp(0x2056), rp(0x2057), rp(0x2058)
                    check(h0 == 0xDB and h1 == 0xEB and h2 == 0xD0 and h3 == (0xD0 + curStage),
                        string.format('Stage %d HUD BR0%d (%02X %02X %02X %02X)', curStage, curStage, h0, h1, h2, h3))
                    if curStage == 7 then
                        -- Verify Thunderbird fallback when Thunder ($0782) is absent
                        w(0x0782, 0)
                    end
                end
                -- Walk right onto Page 1 after dropping down from ceiling shaft
                local jmp = (curStage == 6 and (frame % 16) < 8)
                curInput = jmp and {right = true, a = true} or {right = true}
                if r(0x072A) >= 1 and r(0x0728) ~= 0 then
                    curInput = {}
                    stageSub = 'wait_souls'
                    waitFrames = 0
                end
            else
                curInput = {}
            end
            return
        end

        if stageSub == 'wait_souls' then
            curInput = {}
            waitFrames = waitFrames + 1
            local sact = r(0x6352)
            local sidx = r(0x6354)
            if sact == 1 then
                check(sidx == curStage - 1, string.format('Stage %d Souls boss idx %d', curStage, sidx))
                sawSouls = true
                if curStage == 1 then saveShot('br-horsehead.png')
                elseif curStage == 6 then saveShot('br-lavalink.png')
                elseif curStage == 8 then saveShot('br-darkbarba.png') end
                stageSub = 'fight'
                waitFrames = 0
            elseif waitFrames > 600 then
                check(false, string.format('Stage %d Souls bar never activated ($6352=%d $6354=%d $0728=%d $63=%d)',
                    curStage, sact, sidx, r(0x0728), r(0x0063)))
                finish(false)
            end
            return
        end

        if stageSub == 'fight' then
            waitFrames = waitFrames + 1
            if curStage == 8 then
                -- Dark Barba in slot 0 ($A1 == $23): wait for phase 3 ($63 == 3) before lowering HP
                if r(0x00B6) == 1 and r(0x00A1) == 0x23 and r(0x0063) == 3 and r(0x0505) == 0 and r(0x00C2) > 1 and waitFrames >= 10 then
                    w(0x00C2, 1)
                end
                local bx = r(0x003B) * 256 + r(0x004D)
                local dx = r(0x003C) * 256 + r(0x004E)
                local shoot = ((frame % 8) < 3)
                if bx < dx - 24 then
                    curInput = {right = true, b = shoot or nil}
                elseif bx > dx + 24 then
                    curInput = {left = true, b = shoot or nil}
                else
                    curInput = {b = shoot or nil}
                end
                if r(0x6742) ~= 0 and not sawVanq then
                    sawVanq = true
                    check(r(0x6745) == 7, string.format('Stage 8 Dark Barba Vanquished banner (VANQ_BOSS=%d)', r(0x6745)))
                end
                if r(0x0736) == 0x05 and r(0x6790) == 0 then
                    curInput = {}
                    phase = 'verify_win'
                    waitFrames = 0
                end
                return
            else
                -- Stages 1..7: lower boss HP to 1 and fire/slash to trigger authentic death
                local function isActiveBoss(slot)
                    if r(0x00B6 + slot) ~= 1 then return false end
                    local aid = r(0x00A1 + slot)
                    if aid == 0x20 and r(0x0081 + slot) ~= 0 then return false end -- riderless horse
                    return aid >= 0x20 or (curStage == 3 and aid == 0x0A)
                end
                if curStage == 4 and waitFrames >= 10 and not _G.checkedNoElev4 then
                    _G.checkedNoElev4 = true
                    for s = 0, 5 do
                        check(not (r(0x00B6 + s) == 1 and r(0x00A1 + s) == 0x13),
                            string.format('Stage 4 slot %d has no $13 elevator', s))
                    end
                end
                for slot = 0, 5 do
                    if isActiveBoss(slot) then
                        if curStage == 4 and r(0x00A1 + slot) == 0x22 and not _G.checkedCarockHalf then
                            local oi = r(0x0091 + slot)
                            if r(0x0200 + oi) < 0xF0 then
                                _G.checkedCarockHalf = true
                                check(r(0x0200 + oi + 0x18) < 0xF0 and r(0x0201 + oi + 0x18) ~= 0xAC,
                                    string.format('Stage 4 Carock 2nd-half OAM intact at +$18 (oi=$%02X)', oi))
                            end
                        end
                        if curStage == 7 and waitFrames == 1 then
                            check(r(0x00C2 + slot) <= 0xBF, string.format('Thunderbird non-Thunder HP cap ($%02X)', r(0x00C2 + slot)))
                        end
                        if r(0x00C2 + slot) > 1 and waitFrames >= 5 then
                            w(0x00C2 + slot, 1)
                        end
                    end
                end
                -- Face boss and fire breath
                local bx = r(0x003B) * 256 + r(0x004D)
                local ex = 0x1D0
                for slot = 0, 5 do
                    if isActiveBoss(slot) then
                        ex = r(0x003C + slot) * 256 + r(0x004E + slot)
                    end
                end
                local shoot = ((frame % 8) < 2)
                local jmp = (curStage == 7 or (curStage == 3 and waitFrames > 60) or waitFrames > 180) and ((frame % 36) < 16)
                local aimUp = (curStage == 7) or nil
                if curStage == 3 and ex >= 0x1EA and bx > 0x160 then
                    -- Lure dismounted Rebonack left onto Page 1 instead of pressing against $01EA wall
                    curInput = {left = true}
                elseif bx > ex + 10 then
                    curInput = {left = true, up = aimUp, b = shoot or nil, a = jmp or nil}
                elseif bx < ex - 10 then
                    curInput = {right = true, up = aimUp, b = shoot or nil, a = jmp or nil}
                else
                    -- Very close: hold B (or face away slightly) to swing/burn
                    curInput = ((frame % 16) < 8) and {left = true, up = aimUp, b = shoot or nil, a = jmp or nil} or {right = true, up = aimUp, b = shoot or nil, a = jmp or nil}
                end
                if r(0x6742) ~= 0 and not sawVanq then
                    sawVanq = true
                    check(r(0x6745) == curStage - 1,
                        string.format('Stage %d Vanquished banner (VANQ_BOSS=%d)', curStage, r(0x6745)))
                end
                if r(0x6787) == 1 and r(0x0728) == 0 and r(0x6786) == 0 then
                    sawGate = true
                    check(r(0x6225) == 0x42 and r(0x6235) == 0x42 and r(0x6245) == 0x42,
                        string.format('Stage %d gate col 37 shattered ($6225=%02X %02X %02X)', curStage, r(0x6225), r(0x6235), r(0x6245)))
                    if curStage == 4 then
                        -- Drop HP/MP right before the Stage 4->5 pit so Halfway Full Restore is observable
                        w(0x0774, 0x40)
                        w(0x0773, 0x40)
                    end
                    curInput = {}
                    stageSub = 'walk_to_pit'
                    waitFrames = 0
                    sawPitMode = false
                    sawPitRoar = false
                end
                return
            end
        end

        if stageSub == 'walk_to_pit' then
            if r(0x0736) == 0x0F then
                sawPitMode = true
                if r(0x05EE) == 0x81 then sawPitRoar = true end
            end
            waitFrames = waitFrames + 1
            if waitFrames == 4 then
                check(r(0x07FB) == 0x02,
                    string.format('Stage %d palace music resumed after boss defeat ($07FB=$%02X)', curStage, r(0x07FB)))
                check(rp(0x23EA) == 0x55 and rp(0x23F2) == 0x55,
                    string.format('Stage %d shattered gate cleared PPU attr ($23EA=%02X $23F2=%02X)',
                        curStage, rp(0x23EA), rp(0x23F2)))
            end
            if r(0x0736) == 0x0B then
                local jmp = (curStage == 6 and (frame % 24) < 8)
                curInput = jmp and {right = true, a = true} or {right = true}
            else
                curInput = {}
            end
            return
        end
    end

    if phase == 'verify_win' then
        curInput = {}
        if r(0x0736) ~= 0x05 then return end
        waitFrames = waitFrames + 1
        if waitFrames == 20 then
            check(r(0x6790) == 0, 'Returned cleanly from Boss Rush (SD_ACTIVE=0)')
            check(r(0x0736) == 0x05, 'Overworld mode active after victory')
            check(r(0x0073) == 0x33 and r(0x0074) == 0x17,
                string.format('Overworld position at Boss Rush Palace ($73=$%02X,$74=$%02X)', r(0x0073), r(0x0074)))
            check((r(0x6847) & 0x01) == 0x01, string.format('BOSS_RUSH_FLAGS cleared bit set ($%02X)', r(0x6847)))
            check(r(0x6869) >= 1, string.format('BOSS_RUSH_CLEARS=%d >= 1', r(0x6869)))
            local bMin, bSec, bFrm = r(0x6866), r(0x6867), r(0x6868)
            check((bMin + bSec + bFrm) > 0, string.format('Best time recorded (%02d:%02d.%02d)', bMin, bSec, bFrm))
            check(r(0x0774) == 0xFF and r(0x0773) == 0xFF, 'HP and MP refilled after Boss Rush victory')
            saveShot('br-overworld-win.png')
            -- Step right off the Boss Rush tile onto the plain ($18, $33), then re-enter Lobby
            phase = 'reenter_step_off'
            waitFrames = 0
        end
        return
    end

    if phase == 'reenter_step_off' then
        curInput = {right = true}
        if r(0x0074) >= 0x18 then
            curInput = {}
            waitFrames = waitFrames + 1
            if waitFrames >= 6 then
                phase = 'reenter_lobby'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'reenter_lobby' then
        curInput = {left = true}
        if r(0x0736) == 0x0B and r(0x6790) == 2 and r(0x0726) == 0 then
            curInput = {}
            phase = 'lobby_pause'
            waitFrames = 0
        end
        return
    end

    if phase == 'lobby_pause' then
        waitFrames = waitFrames + 1
        curInput = (waitFrames == 15) and {start = true} or {}
        if r(0x0524) == 5 and r(0x6697) == 2 then
            curInput = {b = true}
            phase = 'lobby_opt'
            waitFrames = 0
        end
        return
    end

    if phase == 'lobby_opt' then
        curInput = {}
        if r(0x0524) == 5 and r(0x6697) == 4 and r(0x6781) == 0 then
            curInput = {select = true}
            phase = 'lobby_stats'
            waitFrames = 0
        end
        return
    end

    if phase == 'lobby_stats' then
        curInput = {}
        waitFrames = waitFrames + 1
        if waitFrames > 5 and r(0x0524) == 5 and r(0x6781) == 1 then
            local function ntContains(seq)
                for _, base in ipairs({0x2000, 0x2400}) do
                    for off = 0, 959 - #seq do
                        local ok = true
                        for k = 1, #seq do
                            if rp(base + off + k - 1) ~= seq[k] then ok = false; break end
                        end
                        if ok then return true end
                    end
                end
                return false
            end
            check(ntContains({0xDB, 0xEB, 0xF4, 0xDB, 0xDE, 0xEC, 0xED}), 'RUN STATS displays BR BEST row')
            check(ntContains({0xDC, 0xE5, 0xEB}), 'RUN STATS displays CLR count')
            saveShot('br-run-stats.png')
            curInput = {start = true}
            phase = 'lobby_unpause'
            waitFrames = 0
        end
        return
    end

    if phase == 'lobby_unpause' then
        curInput = {}
        if r(0x0524) == 0 and r(0x6697) == 0 then
            phase = 'lobby_exit_left'
            waitFrames = 0
        end
        return
    end

    if phase == 'lobby_exit_left' then
        curInput = {left = true}
        if r(0x0736) == 0x05 and r(0x6790) == 0 then
            curInput = {}
            waitFrames = waitFrames + 1
            if waitFrames >= 10 then
                check(r(0x6790) == 0 and r(0x6782) == 0, 'Lobby left exit returned cleanly (SD_ACTIVE=0, BR_STAGE=0)')
                check(r(0x0073) == 0x33 and r(0x0074) == 0x17, 'Lobby left exit at Boss Rush tile ($33,$17)')
                finish(true)
            end
        end
        return
    end
end, emu.eventType.endFrame)
