-- Comprehensive Endless Procedural Superdungeon test (Mapper 176 & Standalone MMC3).
local outDir = OUTPUT_DIR
local report = assert(io.open(outDir .. '/superdungeon-endless.txt', 'w'))
local fails = 0

local function log(msg) report:write(msg .. '\n'); report:flush() end
local function check(ok, msg)
    if ok then log('PASS ' .. msg)
    else fails = fails + 1; log('FAIL ' .. msg) end
end
local function r(a) return emu.read(a, emu.memType.nesMemory) end
local function w(a, v) emu.write(a, v, emu.memType.nesMemory) end
local function rp(a) return emu.read(a, emu.memType.nesPpuDebug) end
local function rpal(a) return emu.read(a, emu.memType.nesPaletteRam) end

dofile(TEST_DIR .. '/newgame.lua')

local frame = 0
local done = false
local phase = 'boot'
local waitFrames = 0
local curInput = {}
local sweepTargets = {
    {1, 0}, {1, 1}, {2, 0}, {2, 1}, {3, 0}, {3, 1},
    {4, 0}, {4, 1}, {4, 2}, {6, 0}, {6, 1}, {11, 0}, {11, 1}, {21, 0}, {21, 1},
}
local sweepIdx = 0
local sweepChecked = 0
local unlitBusyVblankOk = true

emu.addMemoryCallback(function()
    if phase == 'unlit_nocandle_busy' then
        local sl = emu.getState()['ppu.scanline']
        if sl < 241 or sl > 259 then unlitBusyVblankOk = false end
    end
end, emu.callbackType.write, 0x2007, 0x2007)

local function isSolidTile(t)
    return t == 0x45 or t == 0x48 or t == 0x4B or t == 0x4C or t == 0x4D or t == 0x4E or t == 0x4F or t == 0x50 or t == 0xC6 or t == 0xD1
end

local function checkCurrentRoomSpawns(fl, rm)
    local pageBase = { [0] = 0x6000, [1] = 0x60D0, [2] = 0x61A0, [3] = 0x6270 }
    local len = r(0x7000)
    local widthCols = (((r(0x7C01) >> 5) & 3) + 1) * 16
    local rflags = r(0x6792)
    local connL = r(0x6AFC + rm * 4)
    local connR = r(0x6AFC + rm * 4 + 3)
    local leftLimit = 4
    local rightLimit = widthCols - 3
    if rm == 0 and connR == 0xFC then
        rightLimit = widthCols - 10
    elseif (rflags & 0x04) ~= 0 and connL == 0xFC then
        leftLimit = ((rflags & 0x20) ~= 0) and 11 or 10
    elseif (rflags & 0x04) ~= 0 then
        rightLimit = widthCols - 10
    end
    for i = 1, len - 1, 2 do
        local b1 = r(0x7000 + i)
        local b2 = r(0x7000 + i + 1)
        local yIdx = (b1 >> 4) & 7
        local x = b1 & 0x0F
        local page = (b2 >> 6) & 3
        local eid = b2 & 0x3F
        local col = page * 16 + x
        local base = pageBase[page]
        local t5  = r(base + 5 * 16 + x)
        local t6  = r(base + 6 * 16 + x)
        local t9  = r(base + 9 * 16 + x)
        local t10 = r(base + 10 * 16 + x)
        local t11 = r(base + 11 * 16 + x)
        local inBounds = (col >= leftLimit and col < rightLimit)
        local ok = inBounds
        if yIdx == 3 then -- Y_MID aerial (Bubbles/Moas/Ra)
            local skipPage = (connR == 0xFC) and 1 or 0
            if (rflags & 0x08) ~= 0 and page == skipPage then ok = false end
            if isSolidTile(t5) or (eid == 0x17 and isSolidTile(t6)) then ok = false end
        elseif yIdx == 7 then -- Y_FLOOR grounded
            if isSolidTile(t9) or isSolidTile(t10) or (not isSolidTile(t11)) then ok = false end
        end
        if not ok then
            check(false, string.format('FL-%d R%d spawn #%d eid=$%02X yIdx=%d col=%d/%d tiles=[%02X,%02X,%02X,%02X,%02X]',
                fl, rm, math.floor((i - 1) / 2), eid, yIdx, col, rightLimit, t5, t6, t9, t10, t11))
        end
        sweepChecked = sweepChecked + 1
    end
end

local function saveShot(name)
    local png = emu.takeScreenshot()
    local f = assert(io.open(outDir .. '/' .. name, 'wb'))
    f:write(png)
    f:close()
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
    if frame > 18000 then
        check(false, string.format('Timeout in phase=%s floor=%d $0736=$%02X $0561=$%02X X=$%02X:%02X Y=$%02X/$%02X $DE=$%02X $0726=$%02X $0524=$%02X',
            phase, r(0x6791), r(0x0736), r(0x0561), r(0x003B), r(0x004D), r(0x0029), r(0x002A), r(0x00DE), r(0x0726), r(0x0524)))
        finish(false)
        return
    end

    if r(0x6790) == 1 then
        w(0x0774, 0x80) -- keep HP full during automated traversal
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
        if waitFrames >= 10 then phase = 'enter_sd' end
        return
    end

    if phase == 'enter_sd' then
        curInput = {left = true}
        if r(0x0736) == 0x0B and r(0x6790) == 1 then
            curInput = {}
            phase = 'check_f0'
            waitFrames = 0
        end
        return
    end

    if phase == 'check_f0' then
        curInput = {}
        waitFrames = waitFrames + 1
        if waitFrames == 20 then
            check(r(0x6790) == 1 and r(0x6791) == 0, 'FL-0 Entrance active')
            check(r(0x679A) ~= 0 or r(0x679B) ~= 0, 'Run seed initialized')
            -- Jump directly to FL-1 via elevator state to test procedural FL-1
            w(0x6791, 1)
            w(0x6793, 1) -- SD_FLOOR_STEP = 1
            w(0x0561, 0)
            w(0x0704, 1)
            w(0x0705, 1)
            w(0x0736, 0) -- Game Mode 0
            phase = 'wait_fl1'
            waitFrames = 0
        end
        return
    end

    if phase == 'wait_fl1' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 1 then
            waitFrames = waitFrames + 1
            if waitFrames == 20 then
                check(r(0x0707) == 3 and r(0x070B) == 0x05, string.format('FL-1 is World 3 Palace (CHR $%02X)', r(0x070B)))
                check((r(0x6792) & 0x01) == 0 and (r(0x7C02) & 0x80) == 0 and r(0x7C03) == 0x08, 'FL-1 is palace interior (no clouds, ceiling on, bg_pal=1)')
                check(rp(0x2055) == 0xDF and rp(0x2056) == 0xE5 and rp(0x2057) == 0xD0 and rp(0x2058) == 0xD1, 'HUD shows FL01')
                saveShot('sd_fl1_palace.png')
                -- Jump to FL-5 Boss Refight (Horsehead)
                w(0x6791, 5)
                w(0x6793, 1)
                w(0x0561, 0)
                w(0x0704, 1)
                w(0x0705, 1)
                w(0x0736, 0)
                phase = 'wait_fl5_boss'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'wait_fl5_boss' then
        if r(0x0736) == 0x0B and r(0x6791) == 5 and r(0x0561) == 0 then
            if r(0x002A) < 0x98 and r(0x003B) == 0 then
                curInput = {down = true}
                waitFrames = 0
                return
            elseif r(0x072A) == 0 then
                curInput = {right = true}
                waitFrames = 0
                return
            end
            curInput = {}
            waitFrames = waitFrames + 1
            if waitFrames == 30 then
                check(r(0x0707) == 3 and (r(0x6792) & 0x40) ~= 0, 'FL-5 R0 is Boss Room (FLAG_BOSS_ROOM)')
                check(r(0x6352) ~= 0, 'Dark Souls Boss Bar active on FL-5 Horsehead')
                local hhY, hhX, hhSlot = nil, nil, nil
                for s = 0, 5 do
                    if r(0xB6 + s) > 0 and r(0xA1 + s) == 0x20 then
                        hhY = r(0x2A + s)
                        hhX = r(0x3C + s) * 256 + r(0x4E + s)
                        hhSlot = s
                    end
                end
                check(hhY == 0xA0, string.format('FL-5 Horsehead grounded at Y=$A0 (got $%02X)', hhY or -1))
                check(hhX and hhX >= 0x1C0, string.format('FL-5 Horsehead starts on right side (X=$%03X)', hhX or -1))
                saveShot('sd_fl5_boss.png')
                -- Finish off Horsehead to verify no key drop, gate shatter, and music restart
                if hhSlot then w(0xC2 + hhSlot, 1) end
                w(0x0770, 0xFF)
                w(0x0771, 0xFF)
                w(0x0793, 0)
                phase = 'kill_fl5_boss'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'kill_fl5_boss' then
        waitFrames = waitFrames + 1
        local hhAlive, anyActive = false, false
        for s = 0, 5 do
            if r(0xB6 + s) > 0 then
                anyActive = true
                if r(0xB6 + s) == 1 and r(0xA1 + s) == 0x20 then
                    hhAlive = true
                    if r(0xC2 + s) > 0 and r(0x040E + s) == 0 then
                        w(0x81 + s, 2) -- keep Horsehead mid-swing until fatal blow
                    end
                end
            end
        end
        if r(0x6742) ~= 0 then _G.sawFl5Vanq = r(0x6745) end
        if hhAlive then
            local px = r(0x003B) * 256 + r(0x004D)
            curInput = { right = px < 0x1D0, a = (waitFrames % 48 < 16), b = (waitFrames % 8 < 3) }
        else
            curInput = {}
            if not anyActive and r(0x67AE) == 0 and r(0x0728) == 0 then
                if waitFrames < 5000 then
                    waitFrames = 5000 -- wait a few frames for NMI audio driver to process $EB=$02
                elseif waitFrames >= 5005 then
                    if r(0xDDEC) == 0x4C then
                        check(_G.sawFl5Vanq == 0,
                            string.format('FL-5 Horsehead mid-swing showed VANQUISHED banner (boss=%s)', tostring(_G.sawFl5Vanq)))
                    end
                    check(r(0x0793) == 0, string.format('FL-5 boss drops no key ($0793=%d)', r(0x0793)))
                    check(r(0x684C) >= 1, string.format('STAT_SD_BOSSES incremented (%d)', r(0x684C)))
                    check(r(0x07FB) == 0x02, string.format('Palace music resumed after boss death ($07FB=$%02X)', r(0x07FB)))
                    check(r(0x00CC) >= 0xB0, string.format('Barba beat FL-5 boss on right side ($CC=$%02X)', r(0x00CC)))
                    -- Col 44 (page 2 -> $61A0 + row*16 + 12 = $622C/$623C/$624C; NT $2000 col2=24)
                    local m8, m9, m10 = r(0x622C), r(0x623C), r(0x624C)
                    check(m8 == 0x42 and m9 == 0x42 and m10 == 0x42,
                        string.format('Shattered boss gate clears $6270 map to $42 (got %02X %02X %02X)', m8, m9, m10))
                    local g0 = rp(0x2000 + 20 * 32 + 24)
                    local g1 = rp(0x2000 + 20 * 32 + 25)
                    local g2 = rp(0x2000 + 21 * 32 + 24)
                    local g3 = rp(0x2000 + 21 * 32 + 25)
                    check(g0 == 0x68 and g1 == 0x69 and g2 == 0x69 and g3 == 0x68,
                        string.format('Shattered boss gate restores palace wall $68/$69 (got %02X %02X / %02X %02X)', g0, g1, g2, g3))
                    phase = 'recenter_fl5_left'
                    waitFrames = 0
                end
            end
        end
        return
    end

    if phase == 'walk_past_boss_gate' then
        -- Scroll right past col 44 so the nametable column streamer draws col 44 from $6270
        curInput = { right = true }
        waitFrames = waitFrames + 1
        local wx = r(0x003B) * 256 + r(0x004D)
        if not _G.checkedGateScroll and wx >= 0x2C0 then
            _G.checkedGateScroll = true
            local g0 = rp(0x2000 + 20 * 32 + 24)
            local g1 = rp(0x2000 + 20 * 32 + 25)
            local g2 = rp(0x2000 + 21 * 32 + 24)
            local g3 = rp(0x2000 + 21 * 32 + 25)
            check(g0 == 0x68 and g1 == 0x69 and g2 == 0x69 and g3 == 0x68,
                string.format('Col 44 streamed as palace wall $68/$69 on scroll (got %02X %02X / %02X %02X)', g0, g1, g2, g3))
            saveShot('sd_fl5_gate_clear.png')
        end
        if r(0x0561) == 1 then
            check(_G.checkedGateScroll == true, 'Walked cleanly past shattered boss gate into Sanctuary R1')
            curInput = {}
            phase = 'wait_fl5_sanc'
            waitFrames = 0
        elseif waitFrames > 360 then
            check(false, string.format('Failed walking right past boss gate (X=%d:$%02X cam=%d:$%02X)',
                r(0x003B), r(0x004D), r(0x072A), r(0x072C)))
            finish(false)
        end
        return
    end

    if phase == 'recenter_fl5_left' then
        curInput = { left = true }
        waitFrames = waitFrames + 1
        if waitFrames <= 100 then
            if r(0x00CC) <= 0x72 then
                check(r(0x072A) == 1 and r(0x072C) == 0,
                    string.format('Camera stays at $0100 while Barba walks left to center ($072A=%d $072C=$%02X $CC=$%02X)',
                        r(0x072A), r(0x072C), r(0x00CC)))
                phase = 'scroll_fl5_left'
                waitFrames = 0
            end
        else
            check(false, string.format('Barba stuck off-center walking left after FL-5 boss ($CC=$%02X $072A=%d:$%02X)',
                r(0x00CC), r(0x072A), r(0x072C)))
            finish(false)
        end
        return
    end

    if phase == 'scroll_fl5_left' then
        curInput = { left = true }
        waitFrames = waitFrames + 1
        if waitFrames == 30 then
            local cam = r(0x072A) * 256 + r(0x072C)
            check(cam < 0x100 and r(0x00CC) >= 0x68 and r(0x00CC) <= 0x74,
                string.format('Camera resumes scrolling left once centered (cam=$%03X $CC=$%02X)', cam, r(0x00CC)))
            -- Walk right past col 44 into FL-5 R1 Sanctuary so column streamer redraws col 44
            _G.checkedGateScroll = false
            phase = 'walk_past_boss_gate'
            waitFrames = 0
        end
        return
    end

    if phase == 'wait_fl5_sanc' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 5 and r(0x0561) == 1 then
            waitFrames = waitFrames + 1
            if waitFrames == 25 then
                check(r(0x6849) >= 5, string.format('SD_SHORTCUT_MAX unlocked >= 5 (got %d)', r(0x6849)))
                check(r(0x684A) >= 5, string.format('STAT_SD_DEEPEST >= 5 (got %d)', r(0x684A)))
                local hasFairy, hasRedJar, hasExtra = false, false, false
                local fairyY = -1
                for s = 0, 5 do
                    if r(0xB6 + s) == 1 then
                        local eid = r(0xA1 + s)
                        if eid == 0x00 then
                            hasFairy = true
                            fairyY = r(0x2A + s)
                        elseif eid == 0x01 then
                            local item = r(0xAF + s)
                            if item == 0x91 then hasRedJar = true else hasExtra = true end
                        end
                    end
                end
                check(hasFairy and hasRedJar and not hasExtra,
                    string.format('Sanctuary has only Fairy + Red Jar (fairy=%s jar=%s extra=%s)',
                        tostring(hasFairy), tostring(hasRedJar), tostring(hasExtra)))
                check(fairyY >= 0x88 and fairyY <= 0xA0,
                    string.format('Sanctuary Fairy spawns at reachable height (Y=$%02X)', fairyY))
                check(rpal(0x05) == 0x07 and rpal(0x06) == 0x17 and rpal(0x07) == 0x27,
                    string.format('Sanctuary R1 uses SD_PAL_SANCTUARY (got %02X,%02X,%02X)', rpal(0x05), rpal(0x06), rpal(0x07)))
                saveShot('sd_fl5_sanctuary.png')
                -- Jump to FL-6 (mid-tier mixed strata: World 3 or World 4)
                w(0x6791, 6)
                w(0x6793, 1)
                w(0x0561, 0)
                w(0x0704, 1)
                w(0x0705, 1)
                w(0x0736, 0)
                phase = 'wait_fl6'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'wait_fl6' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 6 then
            waitFrames = waitFrames + 1
            if waitFrames == 25 then
                local wld, chr = r(0x0707), r(0x070B)
                check((wld == 3 and (chr == 0x05 or chr == 0x0B)) or (wld == 4 and (chr == 0x0A or chr == 0x0C)),
                    string.format('FL-6 is valid mixed W3/W4 Palace (W%d CHR $%02X)', wld, chr))
                check(rp(0x2055) == 0xDF and rp(0x2056) == 0xE5 and rp(0x2057) == 0xD0 and rp(0x2058) == 0xD6, 'HUD shows FL06')
                -- Jump to FL-11 with seed $A5/$5A (rolls W4 CHR $0C)
                w(0x679A, 0xA5)
                w(0x679B, 0x5A)
                w(0x6791, 11)
                w(0x6793, 1)
                w(0x0561, 0)
                w(0x0704, 1)
                w(0x0705, 1)
                w(0x0736, 0)
                phase = 'wait_fl11'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'wait_fl11' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 11 then
            waitFrames = waitFrames + 1
            if waitFrames == 25 then
                check(r(0x0707) == 4 and (r(0x070B) == 0x0A or r(0x070B) == 0x0C),
                    string.format('FL-11 ($A5/$5A) is World 4 Palace (CHR $%02X)', r(0x070B)))
                check(rp(0x2055) == 0xDF and rp(0x2056) == 0xE5 and rp(0x2057) == 0xD1 and rp(0x2058) == 0xD1, 'HUD shows FL11')
                saveShot('sd_fl11_palace.png')
                -- Jump to FL-15 Boss (Rebonack) to verify fast-kill unlock & right-side recentering
                w(0x6791, 15)
                w(0x6793, 1)
                w(0x0561, 0)
                w(0x0704, 1)
                w(0x0705, 1)
                w(0x0736, 0)
                phase = 'wait_fl15_boss'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'wait_fl15_boss' then
        if r(0x0736) == 0x0B and r(0x6791) == 15 and r(0x0561) == 0 then
            if r(0x002A) < 0x98 and r(0x003B) == 0 then
                curInput = {down = true}
                return
            elseif r(0x072A) == 0 then
                curInput = {right = true}
                return
            end
            if r(0x00CC) < 0xC8 then
                curInput = {right = true}
                return
            end
            w(0x0770, 0xFF); w(0x0771, 0xFF)
            waitFrames = waitFrames + 1
            curInput = {left = (waitFrames < 2), down = true, b = (waitFrames % 6 < 3)}
            local anyReb = false
            for s = 0, 5 do
                if r(0xB6 + s) > 0 then
                    local eid = r(0xA1 + s)
                    if eid == 0x20 or eid == 0x0A then
                        anyReb = true
                        if r(0xB6 + s) == 1 and ((eid == 0x20 and r(0x81 + s) == 0) or eid == 0x0A) then
                            w(0xC2 + s, 1)
                            w(0x4E + s, r(0x4D) - 18)
                            w(0x3C + s, r(0x3B))
                            w(0x2A + s, r(0x29))
                        end
                    end
                end
            end
            if not anyReb and r(0x67AE) == 0 then
                check(r(0x0728) == 0, string.format('FL-15 Rebonack death keeps $0728=0 (got %d)', r(0x0728)))
                phase = 'recenter_fl15_left'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'recenter_fl15_left' then
        curInput = { left = true }
        waitFrames = waitFrames + 1
        if waitFrames <= 100 then
            if r(0x00CC) <= 0x72 then
                check(r(0x072A) == 1 and r(0x072C) == 0 and r(0x0728) == 0,
                    string.format('FL-15 camera stays at $0100 while Barba walks to center ($072A=%d $072C=$%02X $CC=$%02X)',
                        r(0x072A), r(0x072C), r(0x00CC)))
                -- Jump to FL-21 with seed $12/$34 (rolls World 5 Great Palace, CHR $06)
                w(0x679A, 0x12)
                w(0x679B, 0x34)
                w(0x6791, 21)
                w(0x6793, 1)
                w(0x0561, 0)
                w(0x0704, 1)
                w(0x0705, 1)
                w(0x0736, 0)
                phase = 'wait_fl21'
                waitFrames = 0
            end
        else
            check(false, string.format('FL-15 Barba stuck off-center walking left ($CC=$%02X $0728=%d $072A=%d:$%02X)',
                r(0x00CC), r(0x0728), r(0x072A), r(0x072C)))
            finish(false)
        end
        return
    end

    if phase == 'wait_fl21' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 21 then
            waitFrames = waitFrames + 1
            if waitFrames == 25 then
                check(r(0x0707) == 5 and r(0x070B) == 0x06,
                    string.format('FL-21 is Stratum 4 Great Palace (CHR $%02X)', r(0x070B)))
                check(rp(0x2055) == 0xDF and rp(0x2056) == 0xE5 and rp(0x2057) == 0xD2 and rp(0x2058) == 0xD1, 'HUD shows FL21')
                sweepIdx = 1
                local tgt = sweepTargets[sweepIdx]
                w(0x6791, tgt[1])
                w(0x6793, 1)
                w(0x0561, tgt[2])
                w(0x0704, (tgt[2] == 0) and 1 or 0)
                w(0x0705, (tgt[2] == 0) and 1 or 0)
                w(0x0736, 0)
                phase = 'sweep_spawns'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'sweep_spawns' then
        curInput = {}
        local tgt = sweepTargets[sweepIdx]
        if r(0x0736) == 0x0B and r(0x6791) == tgt[1] and r(0x0561) == tgt[2] then
            waitFrames = waitFrames + 1
            if waitFrames == 4 then
                checkCurrentRoomSpawns(tgt[1], tgt[2])
                sweepIdx = sweepIdx + 1
                while sweepIdx <= #sweepTargets do
                    local nextTgt = sweepTargets[sweepIdx]
                    -- Skip R2 if previous check wasn't on same floor with 3 rooms; safe to check FL-4 R2 only if rooms==3
                    if nextTgt[2] == 2 and nextTgt[1] == tgt[1] and r(0x67B8) < 3 then
                        sweepIdx = sweepIdx + 1
                    else
                        break
                    end
                end
                if sweepIdx > #sweepTargets then
                    check(sweepChecked >= 20, string.format('Procedural spawn sweep verified %d enemies clear of walls', sweepChecked))
                    -- Test FL-4 @topo3_wing left exit (R0 -> R2) and 48-col backtracking (R1 -> R0) with seed $14/$FD
                    w(0x679A, 0x14)
                    w(0x679B, 0xFD)
                    w(0x6791, 4)
                    w(0x6793, 1)
                    w(0x0561, 0)
                    w(0x0704, 1)
                    w(0x0705, 1)
                    w(0x0736, 0)
                    phase = 'wing_r0_down'
                    waitFrames = 0
                    return
                end
                local nextTgt = sweepTargets[sweepIdx]
                w(0x6791, nextTgt[1])
                w(0x6793, 1)
                w(0x0561, nextTgt[2])
                w(0x0704, (nextTgt[2] == 0) and 1 or 0)
                w(0x0705, (nextTgt[2] == 0) and 1 or 0)
                w(0x0736, 0)
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'wing_r0_down' then
        if r(0x0736) == 0x0B and r(0x6791) == 4 and r(0x0561) == 0 then
            if r(0x002A) < 0x98 then
                curInput = {down = true}
                return
            end
            curInput = {}
            waitFrames = waitFrames + 1
            if waitFrames == 5 then
                check(r(0x6AFC) == 0x09, string.format('FL-4 @topo3_wing R0 L=$09 (got $%02X)', r(0x6AFC)))
                check((r(0x7C01) & 0x60) == 0x40, string.format('FL-4 R0 is 48-col ($7C01=$%02X)', r(0x7C01)))
                phase = 'wing_walk_left_r2'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'wing_walk_left_r2' then
        if r(0x0736) == 0x0B and r(0x0561) == 2 then
            curInput = {}
            waitFrames = waitFrames + 1
            if waitFrames == 15 then
                local xhi, xlo, py = r(0x003B), r(0x004D), r(0x0029)
                check(r(0x072A) == 1 and xhi == 1 and xlo >= 0xB0,
                    string.format('R0->R2 left exit enters Page 1 right edge ($072A=%d X=%d:$%02X)', r(0x072A), xhi, xlo))
                check(py >= 0x80 and py <= 0xB8, string.format('R0->R2 Barba grounded (Y=$%02X)', py))
                phase = 'wing_walk_right_r0'
                waitFrames = 0
            end
        else
            curInput = {left = true}
        end
        return
    end

    if phase == 'wing_walk_right_r0' then
        if r(0x0736) == 0x0B and r(0x0561) == 0 then
            curInput = {}
            waitFrames = waitFrames + 1
            if waitFrames == 15 then
                local xhi, xlo, py = r(0x003B), r(0x004D), r(0x0029)
                check(r(0x072A) == 0 and xhi == 0 and xlo <= 0x40,
                    string.format('R2->R0 right exit enters Page 0 left edge ($072A=%d X=%d:$%02X)', r(0x072A), xhi, xlo))
                check(py >= 0x80 and py <= 0xB8, string.format('R2->R0 Barba grounded (Y=$%02X)', py))
                -- Load R1 and walk left back into 48-col R0 to verify Page 2 right-edge entry
                w(0x6793, 1)
                w(0x0561, 1)
                w(0x0704, 0)
                w(0x0705, 0)
                w(0x0736, 0)
                phase = 'wait_r1_backtrack'
                waitFrames = 0
            end
        else
            curInput = {right = true}
        end
        return
    end

    if phase == 'wait_r1_backtrack' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x0561) == 1 then
            waitFrames = waitFrames + 1
            if waitFrames == 5 then
                phase = 'r1_walk_left_r0'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'r1_walk_left_r0' then
        if r(0x0736) == 0x0B and r(0x0561) == 0 then
            curInput = {}
            waitFrames = waitFrames + 1
            if waitFrames == 15 then
                local xhi, xlo, py = r(0x003B), r(0x004D), r(0x0029)
                check(r(0x072A) == 2 and xhi == 2 and xlo >= 0xB0,
                    string.format('R1->R0 left exit enters 48-col Page 2 right edge ($072A=%d X=%d:$%02X)', r(0x072A), xhi, xlo))
                check(py >= 0x80 and py <= 0xB8, string.format('R1->R0 Barba grounded (Y=$%02X)', py))
                -- Verify FL-1 left-exit topology (seed $15/$5A -> @topo2_left on FL-1, R1(elev_down L) <- R0)
                w(0x679A, 0x15)
                w(0x679B, 0x5A)
                w(0x6791, 1)
                w(0x6793, 1)
                w(0x0561, 0)
                w(0x0704, 1)
                w(0x0705, 1)
                w(0x0736, 0)
                phase = 'left_topo_r0'
                waitFrames = 0
            end
        else
            curInput = {left = true}
        end
        return
    end

    if phase == 'left_topo_r0' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 1 and r(0x0561) == 0 then
            waitFrames = waitFrames + 1
            if waitFrames == 20 then
                check(r(0x6AFF) == 0xFC and r(0x67BD) == 0,
                    string.format('FL-1 left-going topology: R0 R=$FC SD_EXIT_PAGE=0 ($6AFF=$%02X)', r(0x6AFF)))
                -- Also check W3 (FL-1) and W5 (FL-21) lava IRQ R1 cycling
                w(0x679A, 0x37)
                w(0x679B, 0x91)
                w(0x6791, 1)
                w(0x6793, 1)
                w(0x0561, 1)
                w(0x0704, 0)
                w(0x0705, 0)
                w(0x0736, 0)
                phase = 'lava_w3_check'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'lava_w3_check' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 1 and r(0x0561) == 1 then
            waitFrames = waitFrames + 1
            if waitFrames == 2 then
                -- Force lava metatile $83 into row 11 ($60B5) if room didn't roll lava, or verify natural lava
                if r(0x64E8) == 0 then w(0x60B5, 0x83) end
                w(0x64E9, 0xFF) -- force rescan if we injected after frame 1
                _G.sdW3Banks = {}
            end
            if waitFrames >= 5 and waitFrames <= 40 then
                _G.sdW3Banks[r(0x64EF)] = true
            end
            if waitFrames == 40 then
                local n = 0
                for _ in pairs(_G.sdW3Banks) do n = n + 1 end
                check(r(0x64E8) == 1 and n == 4,
                    string.format('FL-1 W3 CHR $05 lava IRQ cycles 4 R1 banks (hasLava=%d banks=%d $60B5=%02X $0726=%d $074C=%d $070B=%02X)',
                        r(0x64E8), n, r(0x60B5), r(0x0726), r(0x074C), r(0x070B)))
                -- Now transition to FL-21 with seed $12/$34 (W5 Great Palace CHR $06) R1
                w(0x679A, 0x12)
                w(0x679B, 0x34)
                w(0x6791, 21)
                w(0x6793, 1)
                w(0x0561, 1)
                w(0x0704, 0)
                w(0x0705, 0)
                w(0x0736, 0)
                phase = 'lava_w5_check'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'lava_w5_check' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 21 and r(0x0561) == 1 then
            waitFrames = waitFrames + 1
            if waitFrames == 2 then
                -- Verify cache invalidated across floors: if room has no natural row-10 $83, ROOM_HAS_LAVA must drop to 0 first
                local hasNatural = false
                for _, base in ipairs({0x60A0, 0x6170, 0x6240, 0x6310}) do
                    for x = 0, 47 do
                        if r(base + x) == 0x83 then hasNatural = true end
                    end
                end
                check(r(0x64E8) == (hasNatural and 1 or 0),
                    string.format('FL-21 R1 ROOM_HAS_LAVA matches map after floor switch (%d vs %s)', r(0x64E8), tostring(hasNatural)))
                if not hasNatural then
                    w(0x60A5, 0x83)
                    w(0x64E9, 0xFF)
                end
                _G.sdW5Banks = {}
            end
            if waitFrames >= 5 and waitFrames <= 40 then
                _G.sdW5Banks[r(0x64EF)] = true
            end
            if waitFrames == 40 then
                local n = 0
                for _ in pairs(_G.sdW5Banks) do n = n + 1 end
                check(r(0x64E8) == 1 and n == 4,
                    string.format('FL-21 W5 CHR $06 row-10 lava IRQ cycles 4 R1 banks (hasLava=%d banks=%d)', r(0x64E8), n))
                -- Verify left-side Arena (seed $06/$91 FL-6 R1 entered from right doorway)
                w(0x679A, 0x06)
                w(0x679B, 0x91)
                w(0x6791, 6)
                w(0x6793, 1)
                w(0x0561, 1)
                w(0x0701, 1)
                w(0x0704, 0)
                w(0x0705, 0)
                w(0x075C, 1)
                w(0x0736, 0)
                phase = 'left_arena_r0'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'left_arena_r0' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 6 and r(0x0561) == 1 then
            waitFrames = waitFrames + 1
            if waitFrames == 15 then
                local gate = r(0x67AE)
                local q = r(0x67AC)
                local left = r(0x67AD)
                local nEn = math.floor((r(0x7000) - 1) / 2)
                check((r(0x6792) & 0x20) ~= 0 and gate == 10,
                    string.format('FL-6 R1 is left-side Arena (flags=$%02X gate=%d)', r(0x6792), gate))
                check(left == 0 and q == nEn and nEn >= 2,
                    string.format('Arena quota=%d matches placed enemies=%d (left=%d)', q, nEn, left))
                local allInside = true
                for i = 1, r(0x7000) - 1, 2 do
                    local b1, b2 = r(0x7000 + i), r(0x7000 + i + 1)
                    local ec = ((b2 >> 6) & 3) * 16 + (b1 & 0x0F)
                    if ec < 11 or ec > 28 then allInside = false end
                end
                check(allInside, 'All left-side Arena enemies spawn inside [11..28] (none behind col 10 gate)')
                phase = 'left_arena_clear'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'left_arena_clear' then
        waitFrames = waitFrames + 1
        w(0x077C, 0) -- no Jump spell
        local gate = r(0x67AE)
        if gate ~= 0 then
            w(0x6681, 0x02) -- HEAVY breath pierces shields so Arena enemies don't block test shots
            -- Walk left toward col 10 to trigger all left-side spawns, and dispatch active non-elev enemies
            for s = 0, 5 do
                if r(0xB6 + s) == 1 and r(0xA1 + s) ~= 0x13 then
                    if not _G.savedArenaShot then
                        _G.savedArenaShot = true
                        saveShot('sd_fl6_left_arena.png')
                    end
                    local wx = r(0x003B) * 256 + r(0x004D)
                    local tx = math.max(0xB8, wx - 20)
                    w(0xC2 + s, 1)
                    w(0x4E + s, tx & 0xFF)
                    w(0x3C + s, (tx >> 8) & 0xFF)
                    w(0x2A + s, r(0x29))
                end
            end
            local wx = r(0x003B) * 256 + r(0x004D)
            curInput = { left = (wx > 0xB8), b = (waitFrames % 6 < 3) }
            if waitFrames > 900 then
                check(false, string.format('Timed out clearing left-side Arena (X=%d:$%02X gate=%d quota=%d left=%d)',
                    r(0x003B), r(0x004D), r(0x67AE), r(0x67AC), r(0x67AD)))
                finish(false)
            end
        else
            -- Gate shattered! Verify $6000 map & PPU col 10 restored, and walk left onto elev_down (cols 7..8)
            _G.shatterFrames = (_G.shatterFrames or 0) + 1
            local m8, m9, m10 = r(0x608A), r(0x609A), r(0x60AA)
            if not _G.checkedArenaShatter and _G.shatterFrames >= 8 then
                _G.checkedArenaShatter = true
                check(m8 == 0x42 and m9 == 0x42 and m10 == 0x42,
                    string.format('Arena gate shatter clears $6000 col 10 to $42 (got %02X %02X %02X)', m8, m9, m10))
                local g0 = rp(0x2000 + 20 * 32 + 20)
                local g1 = rp(0x2000 + 20 * 32 + 21)
                check(g0 == 0x68 and g1 == 0x69,
                    string.format('Arena gate shatter restores col 10 PPU to $68/$69 (got %02X %02X)', g0, g1))
                local a5, a6 = rp(0x23ED), rp(0x23F5)
                check((a5 & 0x33) == 0x11 and (a6 & 0x03) == 0x01,
                    string.format('Arena gate shatter restores col 10 PPU attr ($23ED=$%02X $23F5=$%02X)', a5, a6))
            end
            curInput = { left = true }
            if r(0x0754) ~= 0 and r(0x003B) == 0 and r(0x004D) <= 0x88 then
                check(true, 'Barba stepped onto left-side Arena elev_down without Jump spell')
                -- Verify FL-6 unlit room behavior: seed $06/$04 -> FL-6 R0 has FLAG_UNLIT, R1 is lit
                w(0x679A, 0x06)
                w(0x679B, 0x04)
                w(0x6791, 6)
                w(0x6793, 1)
                w(0x0561, 0)
                w(0x0704, 1)
                w(0x0705, 1)
                w(0x0785, 0) -- no Candle
                w(0x0736, 0)
                phase = 'unlit_nocandle'
                waitFrames = 0
            elseif _G.shatterFrames > 400 then
                check(false, string.format('Timed out reaching elev_down after Arena (X=%d:$%02X gate=%d quota=%d)',
                    r(0x003B), r(0x004D), r(0x67AE), r(0x67AC)))
                finish(false)
            end
        end
        return
    end

    if phase == 'unlit_nocandle' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 6 and r(0x0561) == 0 then
            waitFrames = waitFrames + 1
            if waitFrames == 20 then
                check((r(0x6792) & 0x10) ~= 0 and r(0x67BF) == 1,
                    string.format('FL-6 R0 unlit without Candle sets FLAG_UNLIT & SD_DARK_ROOM=1 (flags=$%02X dark=%d)',
                        r(0x6792), r(0x67BF)))
                check(rpal(0x05) == 0x12 and rpal(0x06) == 0x01 and rpal(0x07) == 0x0F
                    and rpal(0x09) == 0x0F and rpal(0x0D) == 0x0F
                    and rpal(0x11) == 0x01 and rpal(0x12) == 0x21 and rpal(0x13) == 0x11
                    and rpal(0x19) == 0x0F and rpal(0x1D) == 0x0F,
                    string.format('FL-6 unlit (no Candle) matches cold blue/black cave palette (BG1=%02X,%02X,%02X Barba=%02X,%02X,%02X)',
                        rpal(0x05), rpal(0x06), rpal(0x07), rpal(0x11), rpal(0x12), rpal(0x13)))
                check(r(0x64FF) == 0 and r(0x6741) == 0, 'FL-6 unlit idle keeps CAVE_GLOW_ON=0 and CAVE_LIGHT_DISP=0')
                -- Verify visible screen PPU attributes put $42/$43/$44 on BG3 (%11 -> $0F black) and $4B on BG1 (%01)
                local function checkUnlitAttrs()
                    local nt = emu.memType.nesNametableRam
                    local camCol = math.floor((r(0x072A) * 256 + r(0x072C) + 8) / 16)
                    local pageMem = { [0] = 0x6000, [1] = 0x60D0, [2] = 0x61A0, [3] = 0x6270 }
                    for col = camCol, camCol + 14 do
                        local pg = math.floor(col / 16)
                        local tc = col % 16
                        local attrBase = ((pg % 2) == 0) and 0x3C0 or 0x7C0
                        local ac = math.floor(tc / 2)
                        local qc = tc % 2
                        for tr = 0, 12 do
                            local ar = math.floor(tr / 2) + 1
                            local qr = tr % 2
                            local attrByte = emu.read(attrBase + ar * 8 + ac, nt)
                            local mt = r(pageMem[pg] + tr * 16 + tc)
                            local shift = (qr * 2 + qc) * 2
                            local pal = (attrByte >> shift) & 3
                            if (mt == 0x42 or mt == 0x43 or mt == 0x44) and pal ~= 3 then
                                return false, string.format('col=%d tr=%d mt=%02X pal=%d', col, tr, mt, pal)
                            elseif mt == 0x4B and pal ~= 1 then
                                return false, string.format('col=%d tr=%d mt=%02X pal=%d', col, tr, mt, pal)
                            end
                        end
                    end
                    return true, 'ok'
                end
                _G.sdCheckUnlitAttrs = checkUnlitAttrs
                local attrOk, attrMsg = checkUnlitAttrs()
                check(attrOk, 'FL-6 unlit PPU attributes put back wall/columns on BG3 (black) and floor/walls on BG1 (' .. attrMsg .. ')')
                saveShot('sd_fl6_unlit_nocandle_idle.png')
                _G.pauseStage = 0
                phase = 'unlit_nocandle_pause'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'unlit_nocandle_pause' then
        waitFrames = waitFrames + 1
        curInput = {}
        if _G.pauseStage == 0 then
            if waitFrames <= 2 then curInput = { start = true } end
            if waitFrames > 4 and r(0x0524) == 5 then
                _G.pauseStage = 1
                waitFrames = 0
            elseif waitFrames >= 60 then
                check(false, string.format('FL-6 unlit Pause menu opened ($0524=%d)', r(0x0524)))
                phase = 'unlit_nocandle_fire'; waitFrames = 0
            end
        elseif _G.pauseStage == 1 then
            if waitFrames <= 2 then curInput = { b = true } end
            if waitFrames >= 30 and r(0x0524) == 5 then
                _G.pauseStage = 2
                waitFrames = 0
            end
        elseif _G.pauseStage == 2 then
            if waitFrames <= 2 then curInput = { start = true } end
            if waitFrames > 4 and r(0x0524) == 0 then
                _G.pauseStage = 3
                waitFrames = 0
            elseif waitFrames >= 80 then
                check(false, string.format('FL-6 unlit Pause/Options menu closed ($0524=%d)', r(0x0524)))
                phase = 'unlit_nocandle_fire'; waitFrames = 0
            end
        elseif waitFrames == 5 then
            local attrOk, attrMsg = _G.sdCheckUnlitAttrs()
            check(attrOk, 'FL-6 unlit Pause+Options close restores BG3 black attributes behind menu (' .. attrMsg .. ')')
            check(rpal(0x05) == 0x12 and rpal(0x06) == 0x01 and rpal(0x0D) == 0x0F and rpal(0x11) == 0x01,
                string.format('FL-6 unlit Pause+Options close keeps cold blue/black palette (BG1=%02X,%02X BG3=%02X Barba=%02X)',
                    rpal(0x05), rpal(0x06), rpal(0x0D), rpal(0x11)))
            _G.unlitSawLit = false
            _G.unlitSawPal1Bg3 = false
            _G.unlitSawEmph = false
            _G.unlitSawHalo = false
            phase = 'unlit_nocandle_fire'
            waitFrames = 0
        end
        return
    end

    if phase == 'unlit_nocandle_fire' then
        waitFrames = waitFrames + 1
        curInput = (waitFrames <= 40) and { b = (waitFrames % 8 < 3) } or {}
        if rpal(0x05) == 0x06 or rpal(0x05) == 0x16 or rpal(0x05) == 0x27 then
            _G.unlitSawLit = true
        end
        if rpal(0x05) == 0x06 and rpal(0x0D) ~= 0x0F and rpal(0x0E) ~= 0x0F then
            _G.unlitSawPal1Bg3 = true
        end
        if (r(0x6741) & 0xE0) ~= 0 then
            _G.unlitSawEmph = true
        end
        for off = 0x60, 0xFC, 4 do
            if r(0x6500 + off) < 0xF0 and r(0x6501 + off) == 0x79 and (r(0x6502 + off) % 64) == 0x22 then
                _G.unlitSawHalo = true
            end
        end
        if waitFrames == 36 then
            saveShot('sd_fl6_unlit_nocandle_fire.png')
        end
        if (waitFrames >= 120 and r(0x64FF) == 0 and r(0x635F) == 0) or waitFrames >= 220 then
            check(_G.unlitSawLit and _G.unlitSawPal1Bg3 and _G.unlitSawEmph and _G.unlitSawHalo,
                string.format('FL-6 unlit (no Candle) fireballs illuminate room & BG3 at Pal 1 (lit=%s pal1bg3=%s emph=%s halo=%s)',
                    tostring(_G.unlitSawLit), tostring(_G.unlitSawPal1Bg3), tostring(_G.unlitSawEmph), tostring(_G.unlitSawHalo)))
            check(rpal(0x05) == 0x12 and rpal(0x06) == 0x01 and rpal(0x11) == 0x01 and r(0x64FF) == 0,
                string.format('FL-6 unlit fades back to cold blue/black after fireballs (BG1=%02X,%02X Barba=%02X glow=%d)',
                    rpal(0x05), rpal(0x06), rpal(0x11), r(0x64FF)))
            -- Spawn an Orange Ironknuckle ($18, native SP1) in slot 5 + 200P Bag ($01/$14, native SP1) in slot 4 + Spell Flash ($074B=$86) in dark FL-6:
            -- enemy OAM must remap SP1->SP2 (black $0F), item ($01) keeps SP1, and Barba returns to cold blue ($01,$21,$11).
            local cam = r(0x072A) * 256 + r(0x072C)
            local barbaScreenX = r(0xCC)
            local ikOff = (barbaScreenX < 0x80) and 0xB0 or 0x30
            local jarOff = (barbaScreenX < 0x80) and 0xD0 or 0x50
            for _, s in ipairs({4, 5}) do
                w(0x20 + s, 0); w(0x71 + s, 0); w(0x81 + s, 0); w(0xA8 + s, 0)
                w(0xAF + s, 0); w(0xC2 + s, 0); w(0x040E + s, 0); w(0x0504 + s, 0); w(0x057E + s, 0)
            end
            local ikX = cam + ikOff
            w(0xB6 + 5, 1); w(0xA1 + 5, 0x18); w(0x1A + 5, 1); w(0x3C + 5, math.floor(ikX / 256)); w(0x4E + 5, ikX % 256); w(0x2A + 5, 0xA0); w(0xC2 + 5, 0x20)
            local jarX = cam + jarOff
            w(0xB6 + 4, 1); w(0xA1 + 4, 0x01); w(0x1A + 4, 1); w(0xAF + 4, 0x14); w(0xBC + 4, 0xFF); w(0xA8 + 4, 0x04)
            w(0x3C + 4, math.floor(jarX / 256)); w(0x4E + 4, jarX % 256); w(0x2A + 4, 0x90); w(0xC2 + 4, 0x01)
            w(0x074B, 0x86)
            _G.ikChecked = false; _G.jarChecked = false
            phase = 'unlit_dark_enemy_flash'
            waitFrames = 0
        end
        return
    end

    if phase == 'unlit_dark_enemy_flash' then
        curInput = {}
        waitFrames = waitFrames + 1
        if waitFrames >= 2 and waitFrames <= 10 and (not _G.ikChecked or not _G.jarChecked) then
            local ikBase = r(0x91 + 5)
            local ikVisible = false
            local ikAllSp2 = true
            for sub = 0, 20, 4 do
                local sy = r(0x6500 + ikBase + sub)
                if sy < 0xEF then
                    ikVisible = true
                    if (r(0x6502 + ikBase + sub) & 0x03) ~= 2 then ikAllSp2 = false end
                end
            end
            if not _G.ikChecked and (ikVisible or waitFrames == 10) then
                _G.ikChecked = true
                check(ikVisible and ikAllSp2 and rpal(0x19) == 0x0F,
                    string.format('FL-6 unlit remaps Orange Ironknuckle OAM SP1->SP2 black (vis=%s sp2=%s SP2=%02X B6=%d A1=%02X ikBase=%02X y0=%02X t0=%02X a0=%02X x0=%02X)',
                        tostring(ikVisible), tostring(ikAllSp2), rpal(0x19), r(0xB6 + 5), r(0xA1 + 5), ikBase,
                        r(0x6500+ikBase), r(0x6501+ikBase), r(0x6502+ikBase), r(0x6503+ikBase)))
            end
            local jarBase = r(0x91 + 4)
            local jarVisible = false
            local jarSp1 = false
            for sub = 0, 20, 4 do
                if r(0x6500 + jarBase + sub) < 0xEF then
                    jarVisible = true
                    if (r(0x6502 + jarBase + sub) & 0x03) == 1 then jarSp1 = true end
                end
            end
            if not _G.jarChecked and (jarVisible or waitFrames == 10) then
                _G.jarChecked = true
                check(jarSp1,
                    string.format('FL-6 unlit preserves 200P Bag ($01/$14) on visible SP1 (jar=%s B6=%d A1=%02X AF=%02X jarBase=%02X y0=%02X t0=%02X a0=%02X y1=%02X t1=%02X a1=%02X)',
                        tostring(jarSp1), r(0xB6 + 4), r(0xA1 + 4), r(0xAF + 4), jarBase,
                        r(0x6500+jarBase), r(0x6501+jarBase), r(0x6502+jarBase),
                        r(0x6504+jarBase), r(0x6505+jarBase), r(0x6506+jarBase)))
            end
        elseif waitFrames == 20 then
            check(r(0x074B) == 0 and rpal(0x11) == 0x01 and rpal(0x12) == 0x21 and rpal(0x13) == 0x11,
                string.format('FL-6 unlit spell flash ($074B) leaves Barba cold blue ($01,$21,$11, got %02X,%02X,%02X flash=%d)',
                    rpal(0x11), rpal(0x12), rpal(0x13), r(0x074B)))
            -- Verify Moa ($07, native SP1) stays hidden across all 6 OAM slots (incl. displaced $50),
            -- non-fire flying blade ($87=$05) never uses SP1 (even if displaced), and Moa dumped fire ($87=$07) lights room + halo.
            local cam = r(0x072A) * 256 + r(0x072C)
            local barbaScreenX = r(0xCC)
            for idx, s in ipairs({4, 5}) do
                local moaOff = (barbaScreenX < 0x80) and (0xB0 + idx * 8) or (0x30 + idx * 8)
                local moaX = cam + moaOff
                w(0x20 + s, 0); w(0x71 + s, 0); w(0x81 + s, 0); w(0xA8 + s, 0)
                w(0xAF + s, 1); w(0xC2 + s, 0x10); w(0x040E + s, 0); w(0x0504 + s, 0); w(0x057E + s, 0)
                w(0xB6 + s, 1); w(0xA1 + s, 0x07); w(0x1A + s, 1)
                w(0x3C + s, math.floor(moaX / 256)); w(0x4E + s, moaX % 256); w(0x2A + s, 0x80)
            end
            -- Non-fire projectile ($05 flying blade) in proj slot 2
            local bx = cam + ((barbaScreenX < 0x80) and 0xC8 or 0x48)
            w(0x87 + 2, 0x05); w(0x77 + 2, 0); w(0x0584 + 2, 0); w(0x54 + 2, bx % 256); w(0x42 + 2, math.floor(bx / 256)); w(0x30 + 2, 0x70); w(0x66 + 2, 1); w(0x20 + 2, 1)
            _G.moaSp1Seen = false
            _G.moa50OddChecked = false
            _G.bladeNoSp1 = true
            _G.moaFireLit = false
            _G.moaFireHalo = false
            _G.moaFireSp1 = false
            _G.moaFirePeakGlow = 0
            phase = 'unlit_moa_fire'
            waitFrames = 0
        end
        return
    end

    if phase == 'unlit_moa_fire' then
        curInput = {}
        waitFrames = waitFrames + 1
        if waitFrames <= 14 then
            -- Frames 1..14: unlit (no firelight). No Moa tile ($B7/$B9) or flying blade may use SP1, even when displaced from $50 on odd frames.
            for off = 0x50, 0xFC, 4 do
                local sy = r(0x6500 + off)
                local st = r(0x6501 + off)
                local sa = r(0x6502 + off) & 0x03
                if sy < 0xEF and (st == 0xB7 or st == 0xB9) and sa == 1 then
                    _G.moaSp1Seen = true
                end
            end
            if (r(0x91 + 4) == 0x50 or r(0x91 + 5) == 0x50) and (r(0x12) & 1) == 1 then
                _G.moa50OddChecked = true
            end
            local bpb = r(0x97 + 2)
            if r(0x87 + 2) == 0x05 and bpb ~= 0x50 and r(0x6500 + bpb) < 0xEF and (r(0x6502 + bpb) & 0x03) == 1 then
                _G.bladeNoSp1 = false
            end
            if waitFrames == 14 then
                check(not _G.moaSp1Seen and _G.moa50OddChecked and _G.bladeNoSp1 and r(0x64FF) == 0,
                    string.format('FL-6 unlit hides Moa across all slots incl. displaced $50 (sp1=%s odd50=%s bladeNoSp1=%s glow=%d)',
                        tostring(_G.moaSp1Seen), tostring(_G.moa50OddChecked), tostring(_G.bladeNoSp1), r(0x64FF)))
                w(0xB6 + 4, 0); w(0xB6 + 5, 0); w(0x87 + 2, 0)
                -- Spawn Moa dumped fire ($87=$07) in proj slot 0 near Barba's ground
                local cam = r(0x072A) * 256 + r(0x072C)
                local bsx = r(0xCC)
                local fx = cam + ((bsx < 0x80) and (bsx + 0x20) or (bsx - 0x20))
                w(0x87 + 0, 0x07); w(0x044C + 0, 0xFF); w(0x045E + 0, 0); w(0x77 + 0, 0); w(0x0584 + 0, 0)
                w(0x54 + 0, fx % 256); w(0x42 + 0, math.floor(fx / 256)); w(0x30 + 0, 0x90); w(0x66 + 0, 1); w(0x20 + 0, 1)
            end
        elseif waitFrames <= 34 then
            local fpb = r(0x97 + 0)
            if r(0x6500 + fpb) < 0xF0 and (r(0x6502 + fpb) & 0x03) == 1 then
                _G.moaFireSp1 = true
            end
            for off = 0x60, 0xFC, 4 do
                if r(0x6500 + off) < 0xF0 and r(0x6501 + off) == 0x79 and (r(0x6502 + off) & 0x3F) == 0x22 then
                    _G.moaFireHalo = true
                end
            end
            if rpal(0x05) == 0x06 or rpal(0x05) == 0x16 then
                _G.moaFireLit = true
            end
            local curGlow = r(0x64FF) & 0x0F
            if curGlow > _G.moaFirePeakGlow then _G.moaFirePeakGlow = curGlow end
            if waitFrames == 34 then
                check(_G.moaFireLit and _G.moaFireHalo and _G.moaFireSp1 and _G.moaFirePeakGlow >= 4,
                    string.format('FL-6 unlit Moa dumped fire ($87=7) lights room with halo & SP1 flame (lit=%s halo=%s sp1=%s peak=%d glow=%02X)',
                        tostring(_G.moaFireLit), tostring(_G.moaFireHalo), tostring(_G.moaFireSp1), _G.moaFirePeakGlow, r(0x64FF)))
                w(0x87 + 0, 0)
            end
        elseif (waitFrames >= 55 and r(0x64FF) == 0 and r(0x635F) == 0) or waitFrames >= 80 then
            check(rpal(0x05) == 0x12 and rpal(0x19) == 0x0F and r(0x64FF) == 0,
                string.format('FL-6 unlit fades back to dark after Moa fire expires (BG1=%02X SP2=%02X glow=%d)',
                    rpal(0x05), rpal(0x19), r(0x64FF)))
            -- Busy HUD + scrolling + Waldo Hat test: continuous $0302/$0363/$03A4 traffic must never starve lighting.
            _G.unlitBusySpawn = nil
            _G.unlitBusyLit = nil
            _G.unlitBusySkipSeen = false
            _G.unlitBusyHaloPalSeen = false
            w(0x648B, 0x57) -- equip Waldo Hat
            w(0x0774, 0x80) -- trigger multi-frame HUD HP refill ($0302)
            phase = 'unlit_nocandle_busy'
            waitFrames = 0
        end
        return
    end

    if phase == 'unlit_nocandle_busy' then
        waitFrames = waitFrames + 1
        if waitFrames <= 40 then
            curInput = { right = true, a = (waitFrames >= 10 and waitFrames < 26), b = ((waitFrames % 8) < 3) }
            if waitFrames % 2 == 0 then w(0x0775, 1) end -- continuous XP HUD updates ($0302)
            if r(0x63A0) < 0x80 then _G.unlitBusySkipSeen = true end
            local hasFb = (r(0x6538) < 0xF0 and r(0x6539) == 0x85) or (r(0x6540) < 0xF0 and r(0x6541) == 0x85)
            if hasFb and not _G.unlitBusySpawn then _G.unlitBusySpawn = waitFrames end
            if _G.unlitBusySpawn and rpal(0x05) ~= 0x12 and not _G.unlitBusyLit then
                _G.unlitBusyLit = waitFrames
            end
            if rpal(0x19) ~= 0x0F and rpal(0x1B) ~= 0x0F then _G.unlitBusyHaloPalSeen = true end
        elseif (waitFrames >= 120 and r(0x64FF) == 0 and r(0x635F) == 0) or waitFrames >= 200 then
            curInput = {}
            local delay = (_G.unlitBusyLit and _G.unlitBusySpawn) and (_G.unlitBusyLit - _G.unlitBusySpawn) or 99
            check(_G.unlitBusySkipSeen and delay <= 2 and _G.unlitBusyHaloPalSeen and unlitBusyVblankOk,
                string.format('FL-6 unlit lights immediately under HUD+scroll traffic (skipSeen=%s delay=%d haloPal=%s vbOk=%s)',
                    tostring(_G.unlitBusySkipSeen), delay, tostring(_G.unlitBusyHaloPalSeen), tostring(unlitBusyVblankOk)))
            check(rpal(0x05) == 0x12 and rpal(0x11) == 0x01 and rpal(0x19) == 0x0F and r(0x64FF) == 0 and r(0x6741) == 0,
                string.format('FL-6 unlit fades completely back to dark after busy HUD+scroll (BG1=%02X Barba=%02X SP2=%02X glow=%d disp=%d)',
                    rpal(0x05), rpal(0x11), rpal(0x19), r(0x64FF), r(0x6741)))
            -- Enter lit R1 on the same floor without Candle: must restore normal Stratum 1 Emerald palette
            w(0x648B, 0x00)
            w(0x0774, 0xFF)
            w(0x6793, 1)
            w(0x0561, 1)
            w(0x0704, 0)
            w(0x0705, 0)
            w(0x0736, 0)
            phase = 'unlit_to_lit_r1'
            waitFrames = 0
        else
            curInput = {}
        end
        return
    end

    if phase == 'unlit_to_lit_r1' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 6 and r(0x0561) == 1 then
            waitFrames = waitFrames + 1
            if waitFrames == 15 then
                local b0, b1, b2 = r(0x791E), r(0x791F), r(0x7920)
                check((r(0x6792) & 0x10) == 0 and r(0x67BF) == 0, 'FL-6 R1 is lit room (SD_DARK_ROOM=0)')
                check(rpal(0x05) == b0 and rpal(0x06) == b1 and rpal(0x07) == b2,
                    string.format('FL-6 R1 restores floor BG1 after unlit R0 (got %02X,%02X,%02X vs %02X,%02X,%02X)',
                        rpal(0x05), rpal(0x06), rpal(0x07), b0, b1, b2))
                -- Reload same FLAG_UNLIT R0 WITH Candle ($0785=1): must stay completely normal floor palette
                w(0x6793, 1)
                w(0x0561, 0)
                w(0x0704, 1)
                w(0x0705, 1)
                w(0x0785, 1)
                w(0x0736, 0)
                phase = 'unlit_candle'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'unlit_candle' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 6 and r(0x0561) == 0 then
            waitFrames = waitFrames + 1
            if waitFrames == 15 then
                curInput = { b = true } -- verify fireballs don't trigger dark-cave override
            end
            if waitFrames == 25 then
                local b0, b1, b2 = r(0x791E), r(0x791F), r(0x7920)
                local c0, c1, c2 = r(0x7926), r(0x7927), r(0x7928)
                check((r(0x6792) & 0x10) ~= 0 and r(0x67BF) == 0,
                    string.format('FL-6 R0 with Candle keeps SD_DARK_ROOM=0 despite FLAG_UNLIT (flags=$%02X dark=%d)',
                        r(0x6792), r(0x67BF)))
                check(rpal(0x05) == b0 and rpal(0x06) == b1 and rpal(0x07) == b2
                    and rpal(0x0D) == c0 and rpal(0x0E) == c1 and rpal(0x0F) == c2
                    and rpal(0x11) == 0x16 and rpal(0x12) == 0x27 and rpal(0x13) == 0x30,
                    string.format('FL-6 FLAG_UNLIT with Candle renders normal floor + Barba palette (BG1=%02X,%02X,%02X BG3=%02X,%02X,%02X Barba=%02X,%02X,%02X)',
                        rpal(0x05), rpal(0x06), rpal(0x07), rpal(0x0D), rpal(0x0E), rpal(0x0F),
                        rpal(0x11), rpal(0x12), rpal(0x13)))
                check(r(0x64FF) == 0 and r(0x6741) == 0, 'FL-6 with Candle keeps CAVE_GLOW_ON=0 and CAVE_LIGHT_DISP=0')
                saveShot('sd_fl6_unlit_candle.png')
                -- Replayability & randomness checks
                _G.randCases = {
                    {0xA5, 0x5A, 1, 0, 'pal_seed1'},
                    {0x37, 0x91, 1, 0, 'pal_seed2'},
                    {0xC2, 0x4E, 1, 0, 'pal_seed3'},
                    {0x12, 0x34, 1, 0, 'seq_fl1'},
                    {0x12, 0x34, 2, 0, 'seq_fl2'},
                    {0x12, 0x34, 3, 0, 'seq_fl3'},
                    {0x12, 0x34, 4, 0, 'seq_fl4'},
                    {0x12, 0x34, 5, 0, 'seq_fl5'},
                    {0x12, 0x34, 6, 0, 'seq_fl6'},
                    {0x12, 0x34, 7, 0, 'seq_fl7'},
                    {0x12, 0x34, 8, 0, 'seq_fl8'},
                    {0x12, 0x34, 9, 0, 'seq_fl9'},
                    {0x12, 0x34, 10, 0, 'seq_fl10'},
                    {0x12, 0x34, 40, 0, 'boss40_a'},
                    {0x12, 0x34, 45, 0, 'boss45_a'},
                    {0x77, 0x21, 40, 0, 'boss40_b'},
                    {0xA5, 0x5A, 4, 2, 'wing_cache_1'},
                    {0x37, 0x91, 4, 2, 'wing_cache_2'},
                    {0x14, 0xFD, 4, 2, 'wing_cache_3'},
                    {0x12, 0x34, 4, 2, 'wing_cache_4'},
                }
                _G.randIdx = 1
                _G.fl1Pals = {}
                _G.seqPals = {}
                _G.midWorlds = {}
                _G.bossShuf = {}
                _G.sawWingCache = false
                local rc = _G.randCases[1]
                w(0x679A, rc[1]); w(0x679B, rc[2]); w(0x6791, rc[3]); w(0x6793, 1)
                w(0x0561, rc[4]); w(0x0704, (rc[4] == 0) and 1 or 0); w(0x0705, (rc[4] == 0) and 1 or 0)
                w(0x0736, 0)
                phase = 'randomness_sweep'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'randomness_sweep' then
        curInput = {}
        local rc = _G.randCases[_G.randIdx]
        if r(0x0736) == 0x0B and r(0x6791) == rc[3] and r(0x0561) == rc[4] then
            waitFrames = waitFrames + 1
            if waitFrames == 3 then
                local palKey = string.format('%02X%02X%02X-%02X%02X%02X',
                    r(0x791D), r(0x791E), r(0x791F), r(0x7925), r(0x7926), r(0x7927))
                local tag = rc[5]
                if tag:sub(1, 8) == 'pal_seed' or tag == 'seq_fl1' then
                    _G.fl1Pals[palKey] = true
                end
                if tag:sub(1, 6) == 'seq_fl' then
                    _G.seqPals[rc[3]] = palKey
                    if rc[3] >= 6 and rc[3] <= 9 then
                        _G.midWorlds[r(0x0707)] = true
                    end
                elseif tag == 'boss40_a' or tag == 'boss45_a' or tag == 'boss40_b' then
                    _G.bossShuf[tag] = r(0x679F)
                elseif tag:sub(1, 10) == 'wing_cache' and r(0x67BC) == 1 then
                    local len = r(0x7000)
                    for i = 1, len - 1, 2 do
                        local eid = r(0x7000 + i + 1) & 0x3F
                        if eid == 0x00 or eid == 0x01 then
                            _G.sawWingCache = true
                        end
                    end
                end
                _G.randIdx = _G.randIdx + 1
                if _G.randIdx > #_G.randCases then
                    local nFl1 = 0
                    for _ in pairs(_G.fl1Pals) do nFl1 = nFl1 + 1 end
                    check(nFl1 >= 3, string.format('FL-1 color schemes vary across seeds (%d/4 distinct palettes)', nFl1))
                    local noRepeat = true
                    for fl = 2, 10 do
                        if _G.seqPals[fl] == _G.seqPals[fl - 1] then noRepeat = false end
                        if fl >= 3 and _G.seqPals[fl] == _G.seqPals[fl - 2] then noRepeat = false end
                    end
                    check(noRepeat, 'FL-1..FL-10 never repeat color schemes within 2 consecutive floors')
                    local nMidW = 0
                    for _ in pairs(_G.midWorlds) do nMidW = nMidW + 1 end
                    check(nMidW >= 2, string.format('FL-6..FL-9 mix multiple palace worlds (%d worlds seen)', nMidW))
                    check(_G.bossShuf['boss40_a'] ~= _G.bossShuf['boss45_a']
                        and _G.bossShuf['boss40_a'] ~= nil and _G.bossShuf['boss40_b'] ~= nil,
                        string.format('FL-40+ boss shuffling valid and avoids FL-40==FL-45 (%d vs %d, alt=%d)',
                            _G.bossShuf['boss40_a'] or -1, _G.bossShuf['boss45_a'] or -1, _G.bossShuf['boss40_b'] or -1))
                    check(_G.sawWingCache, 'Wing dead-end R2 spawns secret cache (Fairy/Jar/P-Bag)')
                    -- Verify side-transition R0->R1 (Mode 7 without Mode 0 $7C00 wipe) pads $7C00[len..$FF]=$FF and keeps right wall solid
                    w(0x679A, 0x37); w(0x679B, 0x91); w(0x6791, 7); w(0x6793, 1)
                    w(0x0561, 0); w(0x0704, 1); w(0x0705, 1); w(0x0736, 0)
                    phase = 'wall_pad_r0'
                    waitFrames = 0
                    return
                end
                local nrc = _G.randCases[_G.randIdx]
                w(0x679A, nrc[1]); w(0x679B, nrc[2]); w(0x6791, nrc[3]); w(0x6793, 1)
                w(0x0561, nrc[4]); w(0x0704, (nrc[4] == 0) and 1 or 0); w(0x0705, (nrc[4] == 0) and 1 or 0)
                w(0x0736, 0)
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'wall_pad_r0' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 7 and r(0x0561) == 0 then
            waitFrames = waitFrames + 1
            if waitFrames == 3 then
                w(0x0561, 1); w(0x0704, 0); w(0x0705, 0); w(0x075C, 0); w(0x0736, 7)
                phase = 'wall_pad_r1'
                waitFrames = 0
            end
        end
        return
    end

    if phase == 'wall_pad_r1' then
        curInput = {}
        if r(0x0736) == 0x0B and r(0x6791) == 7 and r(0x0561) == 1 then
            waitFrames = waitFrames + 1
            if waitFrames == 3 then
                local pageBase = { [0] = 0x6000, [1] = 0x60D0, [2] = 0x61A0, [3] = 0x6270 }
                local len = r(0x7C00)
                local width = (((r(0x7C01) >> 5) & 3) + 1) * 16
                local padOk = true
                for off = len, 255 do
                    if r(0x7C00 + off) ~= 0xFF then padOk = false; break end
                end
                local wallOk = true
                for col = width - 7, width - 1 do
                    local base = pageBase[math.floor(col / 16)]
                    local x = col % 16
                    for row = 0, 12 do
                        if not isSolidTile(r(base + row * 16 + x)) then
                            wallOk = false; break
                        end
                    end
                end
                check(padOk and wallOk,
                    string.format('FL-7 R0->R1 side load pads $7C00[%d..255]=$FF and keeps cols %d..%d solid (pad=%s wall=%s)',
                        len, width - 7, width - 1, tostring(padOk), tostring(wallOk)))
                finish(true)
            end
        end
        return
    end
end, emu.eventType.endFrame)
