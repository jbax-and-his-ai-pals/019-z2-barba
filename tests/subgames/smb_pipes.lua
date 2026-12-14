-- Verify Super Barba Bros. vertical and horizontal pipe transitions (enter, exit, and graceful slither/uncoil).
local mem = emu.memType.nesMemory
local oam = emu.memType.nesSpriteRam
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end

local report = assert(io.open(OUTPUT_DIR .. '/smb-pipes.txt', 'w'))
local errors = 0
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not cond then errors = errors + 1 end
end

local function oamStats()
    local minX, maxX, minY, maxY, cnt = 255, -1, 255, -1, 0
    local tiles = {}
    for i = 4, 252, 4 do
        local y = emu.read(i, oam)
        local t = emu.read(i + 1, oam)
        local a = emu.read(i + 2, oam)
        local x = emu.read(i + 3, oam)
        if y < 0xF0 and (a & 0x03) == 0 and t <= 0x4F then
            cnt = cnt + 1
            if x < minX then minX = x end
            if x > maxX then maxX = x end
            if y < minY then minY = y end
            if y > maxY then maxY = y end
            tiles[t] = (tiles[t] or 0) + 1
        end
    end
    return cnt, minX, maxX + 8, minY, maxY + 8, tiles
end

local frame = 0
local phase = 'boot'
local pStart = 0
local inp = {}
local done = false

local vpMidTuckSeen = false
local vpVertSliceSeen = false
local vpNoCrouch = true
local vpCentered = false
local hpScrunchOk = true
local hpFullBodyWalked = false
local hpCleanHide = false
local hpFailReason = ''
local exitVertSliceOk = true
local exitNoTrailInPipe = true
local uncoilMidSeen = false
local uncoilFullSeen = false

local function setPhase(p)
    phase = p
    pStart = frame
end

local function finish()
    done = true
    report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
    report:close()
    emu.stop(errors == 0 and 0 or 1)
end

emu.addEventCallback(function()
    emu.setInput(inp, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    local elapsed = frame - pStart
    inp = {}

    if phase == 'boot' then
        if frame >= 40 and frame <= 44 then inp = {start = true} end
        if r(0x0770) == 1 and r(0x0772) == 3 and elapsed > 50 then
            w(0x0754, 0); w(0x0756, 1)
            setPhase('goto_vert_pipe')
        elseif elapsed > 360 then
            check(false, 'Booted into 1-1')
            finish()
        end

    elseif phase == 'goto_vert_pipe' then
        w(0x079E, 0x10)
        if r(0x00CE) > 0xC4 then w(0x00CE, 0x70); w(0x009F, 0x00) end
        local wx = r(0x006D) * 256 + r(0x0086)
        if wx < 0x370 then
            inp = {right = true, b = true}
            if (elapsed % 30) < 18 then inp.a = true end
        elseif wx < 0x396 then
            inp = {right = true}
            if r(0x00CE) > 0x70 and (elapsed % 36) < 20 then inp.a = true end
        elseif wx <= 0x39A then
            if r(0x001D) == 0 and r(0x00CE) < 0x90 then
                inp = {down = true}
            else
                inp = {left = true}
                if r(0x00CE) > 0x70 and (elapsed % 36) < 20 then inp.a = true end
            end
            if r(0x000E) == 3 then
                w(0x079E, 0x00)
                setPhase('in_vert_pipe')
            end
        else
            inp = {left = true}
            if r(0x00CE) > 0x70 and (elapsed % 36) < 20 then inp.a = true end
        end
        if elapsed > 800 then
            check(false, string.format('Reached 1-1 warp pipe #4 (wx=%03X py=%02X)', wx, r(0x00CE)))
            finish()
        end

    elseif phase == 'in_vert_pipe' then
        w(0x079E, 0x00)
        if r(0x000E) == 3 then
            local tuck = r(0x7C06)
            local cnt, minX, maxX, _, _, tiles = oamStats()
            if cnt > 0 then
                if tiles[0x3C] or tiles[0x3D] then vpNoCrouch = false end
                if tuck > 0 and tuck < 32 and cnt >= 15 and cnt <= 20 then
                    vpMidTuckSeen = true
                end
                if tuck == 32 and cnt == 14 and tiles[0x3E] and tiles[0x3F] and tiles[0x40] and tiles[0x41]
                   and not tiles[0x34] and not tiles[0x38] then
                    vpVertSliceSeen = true
                end
                if (r(0x0086) & 0x0F) == 0x08 and (maxX - minX) <= 24 then
                    vpCentered = true
                end
            end
        end
        if r(0x0772) == 3 and r(0x000E) == 8 and elapsed > 5 then
            check(vpNoCrouch, 'Vertical pipe entry stayed upright (never crouched into $3C/$3D)')
            check(vpMidTuckSeen, 'Vertical pipe entry smoothly slithered tail inward (0 < tuck < 32)')
            check(vpVertSliceSeen, 'Vertical pipe entry switched to head + vertical torso ($3E-$41, cnt=14)')
            check(vpCentered, 'Vertical pipe entry centered Barba inside pipe throat ($86&$0F==$08)')
            -- Verify bonus room ceiling drop restored full Barba (at X=$18 tail tip is off left screen edge)
            local cnt, _, _, minY, maxY, tiles = oamStats()
            check(r(0x7C06) == 0 and cnt == 18 and (maxY - minY) == 48 and tiles[0x30] and tiles[0x34],
                string.format('Bonus room drop restored full Barba (tuck=%d cnt=%d h=%d)', r(0x7C06), cnt, maxY - minY))
            local ppu = emu.memType.nesPpuDebug
            local a5Count = 0
            for addr = 0x2080, 0x23BF do
                if emu.read(addr, ppu) == 0xA5 then a5Count = a5Count + 1 end
            end
            check(a5Count >= 10, string.format('Bonus room renders BG Rupee tiles $A5..$A8 (found %d $A5 tiles)', a5Count))
            local png = emu.takeScreenshot()
            local sf = assert(io.open(OUTPUT_DIR .. '/smb-bonus-rupees.png', 'wb'))
            sf:write(png); sf:close()
            setPhase('in_bonus_walk')
        elseif elapsed > 200 then
            check(false, 'Transitioned into 1-1 bonus room')
            finish()
        end

    elseif phase == 'in_bonus_walk' then
        local wx = r(0x006D) * 256 + r(0x0086)
        inp = {right = true}
        if wx < 0x50 and (elapsed % 30) < 15 then inp.a = true end
        if r(0x000E) == 2 then
            setPhase('in_horiz_pipe')
        elseif elapsed > 400 then
            check(false, string.format('Reached 1-1 bonus horizontal pipe (wx=%03X)', wx))
            finish()
        end

    elseif phase == 'in_horiz_pipe' then
        if r(0x000E) == 2 and r(0x0772) == 3 then
            local cnt, minX, _, minY, maxY, tiles = oamStats()
            local scrunch = r(0x7C07)
            local rem = r(0x7C0F)
            if scrunch ~= 1 then hpScrunchOk = false; hpFailReason = hpFailReason .. string.format(' scrunch=%d', scrunch) end
            if cnt > 0 then
                -- Scrunched Barba must stay at [Y..Y+32] (height 32, minY >= $B0, never sticking above pipe)
                if minY < 0xB0 or (maxY - minY) > 32 then
                    hpScrunchOk = false
                    hpFailReason = hpFailReason .. string.format(' y=[%02X..%02X]', minY, maxY)
                end
                if tiles[0x18] or tiles[0x1C] or tiles[0x20] then
                    hpScrunchOk = false
                    hpFailReason = hpFailReason .. ' neck'
                end
            end
            if r(0x0086) >= 0xF8 and rem == 0 then
                hpFullBodyWalked = true
                if cnt == 0 then hpCleanHide = true end
            end
        end
        if r(0x0772) == 3 and r(0x000E) == 7 and elapsed > 5 then
            check(hpScrunchOk, 'Horizontal pipe entry scrunched Barba to 32px height (no head above pipe)' .. hpFailReason)
            check(hpFullBodyWalked, 'Horizontal pipe entry walked full 64px Barba past pipe rim ($86>=$F8)')
            check(hpCleanHide, 'Horizontal pipe entry cleanly hid Barba once inside (cnt=0)')
            setPhase('exit_vert_pipe')
        elseif elapsed > 240 then
            check(false, 'Exited bonus room into 1-1 exit pipe')
            finish()
        end

    elseif phase == 'exit_vert_pipe' then
        if r(0x000E) == 7 and r(0x0752) == 2 then
            local cnt, _, _, _, _, tiles = oamStats()
            if r(0x7C06) ~= 32 then exitVertSliceOk = false end
            if tiles[0x30] or tiles[0x34] or tiles[0x38] then exitNoTrailInPipe = false end
            if r(0x00CE) <= 0xB0 and cnt > 0 then
                if not (tiles[0x3E] and tiles[0x3F] and tiles[0x40] and tiles[0x41]) then
                    exitVertSliceOk = false
                end
            end
        end
        if r(0x000E) == 8 then
            check(exitVertSliceOk, 'Vertical pipe exit used head + vertical torso ($3E-$41)')
            check(exitNoTrailInPipe, 'Vertical pipe exit kept horizontal torso/tail hidden while rising')
            setPhase('exit_uncoil')
        elseif elapsed > 200 then
            check(false, 'Completed vertical pipe exit')
            finish()
        end

    elseif phase == 'exit_uncoil' then
        local tuck = r(0x7C06)
        local cnt, _, _, minY, maxY, tiles = oamStats()
        if tuck > 0 and tuck < 32 and cnt >= 15 and cnt <= 20 then
            uncoilMidSeen = true
        end
        if tuck == 0 and cnt == 22 and (maxY - minY) == 48 and tiles[0x30] and tiles[0x34] and tiles[0x38] then
            uncoilFullSeen = true
        end
        if elapsed >= 22 then
            check(uncoilMidSeen, 'Vertical pipe exit gracefully uncoiled tail (0 < tuck < 32)')
            check(uncoilFullSeen, 'Vertical pipe exit completed transition to full 22-sprite Barba')
            -- Verify Small Wyrmling vertical pipe keeps tuck=0, scrunch=0, 16x16
            w(0x0754, 1); w(0x0756, 0); w(0x000E, 3); w(0x06DE, 0x20); w(0x03C4, 0x20)
            setPhase('small_pipe_check')
        end

    elseif phase == 'small_pipe_check' then
        if elapsed == 6 then
            local cnt, _, _, minY, maxY = oamStats()
            check(r(0x7C06) == 0 and r(0x7C07) == 0 and cnt == 4 and (maxY - minY) == 16,
                string.format('Small Wyrmling pipe keeps tuck=0 scrunch=0 16x16 (tuck=%d scrunch=%d cnt=%d h=%d)',
                    r(0x7C06), r(0x7C07), cnt, maxY - minY))
            -- Verify Small Wyrmling enters World 1-2 intro horizontal pipe without hanging
            w(0x075F, 0); w(0x075C, 1); w(0x0760, 1); w(0x0750, 0x29)
            w(0x0754, 1); w(0x0756, 0); w(0x07A0, 0x01); w(0x0772, 0); w(0x0770, 1)
            setPhase('small_1_2_pipe')
        end

    elseif phase == 'small_1_2_pipe' then
        if r(0x074E) == 2 and r(0x0750) == 0xC0 and r(0x0772) == 3 and r(0x000E) == 8 then
            check(true, 'Small Wyrmling walked through 1-2 intro horizontal pipe into 1-2 underground ($C0)')
            finish()
        elseif elapsed > 600 then
            check(false, string.format('Small Wyrmling 1-2 intro pipe transition (area=%02X ptr=%02X sub=%02X x=%02X rem=%d)',
                r(0x074E), r(0x0750), r(0x000E), r(0x0086), r(0x7C0F)))
            finish()
        end
    end
end, emu.eventType.endFrame)
