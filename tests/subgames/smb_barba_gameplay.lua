-- Comprehensive Mesen verification of Super Barba Bros. (build/subgames/smb.nes).
local mem = emu.memType.nesMemory
local oam = emu.memType.nesSpriteRam
local ppu = emu.memType.nesPpuDebug
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end
local function rp(a) return emu.read(a, ppu) end

local report = assert(io.open(OUTPUT_DIR .. '/smb-barba-gameplay.txt', 'w'))
local errors = 0
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not cond then errors = errors + 1 end
end

local function saveShot(name)
    local png = emu.takeScreenshot()
    local f = assert(io.open(OUTPUT_DIR .. '/' .. name, 'wb'))
    f:write(png)
    f:close()
end

local mmc3Sel = 0
local chrBanks = {[0]=0, [1]=0, [2]=0, [3]=0}
local r6Val, r7Val = 28, 29
local dmcPlays = 0
local dmcDisable4015 = 0
local f5ff0, f5ff1, f5ff2 = nil, nil, nil
local a001Val = nil
local restoreHit = false
local winHookHits = 0
local powerupRoarHits = 0
local axeRoarHits = 0
local bossHitRoarHits = 0
local fireShootHits = 0
local r0Saw = {}
local r1Saw = {}
local r2Saw = {}
local r3Saw = {}

emu.addMemoryCallback(function(_, v)
    mmc3Sel = v & 0x07
end, emu.callbackType.write, 0x8000)

emu.addMemoryCallback(function(_, v)
    if mmc3Sel <= 3 then
        chrBanks[mmc3Sel] = v
        if mmc3Sel == 0 then r0Saw[v] = true
        elseif mmc3Sel == 1 then r1Saw[v] = true
        elseif mmc3Sel == 2 then r2Saw[v] = true
        elseif mmc3Sel == 3 then r3Saw[v] = true
        end
    elseif mmc3Sel == 6 then r6Val = v
    elseif mmc3Sel == 7 then r7Val = v
    end
end, emu.callbackType.write, 0x8001)

emu.addMemoryCallback(function(_, v)
    if (v & 0x10) ~= 0 then
        dmcPlays = dmcPlays + 1
    elseif r(0x7C00) > 0 then
        dmcDisable4015 = dmcDisable4015 + 1
    end
end, emu.callbackType.write, 0x4015)

emu.addMemoryCallback(function(_, v) f5ff0 = v end, emu.callbackType.write, 0x5FF0)
emu.addMemoryCallback(function(_, v) f5ff1 = v end, emu.callbackType.write, 0x5FF1)
emu.addMemoryCallback(function(_, v) f5ff2 = v end, emu.callbackType.write, 0x5FF2)
emu.addMemoryCallback(function(_, v) a001Val = v end, emu.callbackType.write, 0xA001)
emu.addMemoryCallback(function() winHookHits = winHookHits + 1 end, emu.callbackType.exec, 0x7850)
emu.addMemoryCallback(function() powerupRoarHits = powerupRoarHits + 1 end, emu.callbackType.exec, 0xD849)
emu.addMemoryCallback(function() axeRoarHits = axeRoarHits + 1 end, emu.callbackType.exec, 0xDE0E)
emu.addMemoryCallback(function() bossHitRoarHits = bossHitRoarHits + 1 end, emu.callbackType.exec, 0xD75C)
emu.addMemoryCallback(function() fireShootHits = fireShootHits + 1 end, emu.callbackType.exec, 0xB64F)

local phase = 'title'
local triggerWin = false
local startSelHits = 0
emu.addMemoryCallback(function()
    if triggerWin and r(0x7C01) == 28 then
        triggerWin = false
        emu.setState({['cpu.pc'] = 0x8466})
    end
end, emu.callbackType.exec, 0x8000, 0xFFFF)

emu.addMemoryCallback(function()
    if phase == 'start_select' then
        restoreHit = true
    elseif phase == 'exit_wait' then
        restoreHit = true
    end
end, emu.callbackType.exec, 0xE000)

emu.addMemoryCallback(function()
    if phase == 'start_select' then
        startSelHits = startSelHits + 1
    end
end, emu.callbackType.exec, 0x7880)

local function oamTilesInRange(lo, hi, palFilter)
    local found = {}
    for i = 0, 252, 4 do
        local y = emu.read(i, oam)
        local t = emu.read(i + 1, oam)
        local a = emu.read(i + 2, oam)
        if y > 0x08 and y < 0xEC and t >= lo and t <= hi then
            if palFilter == nil or (a & 0x03) == palFilter then
                found[t] = (found[t] or 0) + 1
            end
        end
    end
    return found
end

local function countMap(m)
    local n = 0
    for _ in pairs(m) do n = n + 1 end
    return n
end

local frame = 0
local pStart = 0
local inp = {}
local done = false
local bossHitVerified = false
local sawSwordBeam = false
local sawBomb = false
local sawLinkBoss = false
local savedBossShot = false
local savedLivesShot = false
local headRightOk = false
local headLeftOk = false
local blockBumpY = nil
local mushroomSpawnY = nil
local mushroomMinY = 255
local sawCoinSpin = false
local sawBounceBlock = false
local sawBrickChunks = false
local savedCoinShot = false
local blockPhaseStep = 0
local shrinkStarted = false
local shrinkBigFrames = 0
local shrinkSmallFrames = 0
local shrinkMarioFrames = 0
local prevShrinkOam = nil
local savedShrinkShot = false
local axeStart = nil
local lastCastlePos = -1
local castleStuck = 0
local lastFlagPos = -1
local flagStuck = 0
local flagSnapWait = nil

local castleActive = false

local function setPhase(p)
    phase = p
    pStart = frame
    castleActive = false
end

local function finish()
    done = true
    report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
    report:close()
    emu.stop(errors == 0 and 0 or 1)
end

local function placePowerupOnPlayer(kind)
    w(0x0014, 1)                 -- Enemy_Flag[5] = active
    w(0x001B, 0x2E)              -- Enemy_ID[5] = Powerup
    w(0x0039, kind)              -- 0=Mushroom, 1=Fire Flower
    w(0x0023, 0x06)              -- Enemy_State[5] = active/moving
    w(0x0073, r(0x006D))         -- Enemy_PageLoc[5] = Player_PageLoc
    w(0x008C, r(0x0086))         -- Enemy_X_Position[5] = Player_X
    w(0x00BB, 0x01)              -- Enemy_Y_HighPos[5] = 1 (onscreen!)
    w(0x00D4, r(0x00CE))         -- Enemy_Y_Position[5] = Player_Y
    w(0x03D6, 0x00)              -- Enemy_OffscreenBits[5] = visible
    w(0x06C3, 0x00)              -- $06BE+5 collision bit clear
end

emu.addEventCallback(function()
    emu.setInput(inp, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    inp = {}

    if phase == 'title' then
        if frame == 45 then
            local p0c1, p0c2, p0c3 = rp(0x3F11), rp(0x3F12), rp(0x3F13)
            check(p0c1 == 0x16 and p0c2 == 0x27 and p0c3 == 0x30,
                string.format('Title sprite pal 0 is Barba ($16/$27/$30), got %02X/%02X/%02X', p0c1, p0c2, p0c3))
            check(rp(0x3F00) == 0x21, string.format('Overworld sky is Z2 grass blue ($21), got $%02X', rp(0x3F00)))
            check(rp(0x3F09) == 0x30 and rp(0x3F0A) == 0x10 and rp(0x3F0B) == 0x0F,
                string.format('Overworld BG pal 2 is Z2 cloud ($30/$10/$0F), got %02X/%02X/%02X', rp(0x3F09), rp(0x3F0A), rp(0x3F0B)))
            check(rp(0x3F1D) == 0x0F and rp(0x3F1E) == 0x36 and rp(0x3F1F) == 0x27,
                string.format('Overworld sprite pal 3 is Orange Moblin ($0F/$36/$27), got %02X/%02X/%02X', rp(0x3F1D), rp(0x3F1E), rp(0x3F1F)))
            check(chrBanks[0] == 0, 'Title uses Wyrmling R0=0 (got ' .. chrBanks[0] .. ')')
            check(chrBanks[1] == 38, 'Title/Overworld uses Overworld Enemies R1=38 (got ' .. chrBanks[1] .. ')')
            check(chrBanks[2] == 4, 'Title/Overworld uses R2=4 (got ' .. chrBanks[2] .. ')')
            saveShot('smb_barba_01_title.png')
            setPhase('press_start')
        end

    elseif phase == 'press_start' then
        local elapsed = frame - pStart
        if elapsed < 4 then inp = {start = true} end
        if r(0x0770) == 1 and r(0x0772) < 3 and emu.read(0x021D, oam) == 0x34 and not savedLivesShot then
            savedLivesShot = true
            local blAttr = emu.read(0x021E, oam)
            check((blAttr & 0x40) == 0, string.format('Lives screen Small Barba bottom-left unflipped (attr=%02X)', blAttr))
            saveShot('smb_barba_01b_lives.png')
        end
        if r(0x0770) == 1 and r(0x0772) == 3 and elapsed > 20 then
            setPhase('w1_wyrmling')
        elseif elapsed > 360 then
            check(false, 'Entered 1-1 gameplay (OperMode=' .. r(0x0770) .. ' Task=' .. r(0x0772) .. ')')
            finish()
        end

    elseif phase == 'w1_wyrmling' then
        local elapsed = frame - pStart
        -- Walk right until first Z2 Bot slime is fully onscreen before snapping screenshot
        if elapsed < 120 then inp = {right = true} end
        local bot = oamTilesInRange(0x70, 0x73)
        if (countMap(bot) >= 4 and elapsed >= 60) or elapsed >= 220 then
            local wyrm = oamTilesInRange(0x32, 0x43, 0)
            check(countMap(wyrm) >= 2, 'Wyrmling OAM tiles $32-$43 active (' .. countMap(wyrm) .. ' distinct)')
            check(countMap(bot) >= 2, 'Z2 Bot OAM tiles $70-$73 active (' .. countMap(bot) .. ' distinct)')
            saveShot('smb_barba_02_wyrmling_bot.png')
            setPhase('collect_mushroom')
        end

    elseif phase == 'collect_mushroom' then
        local elapsed = frame - pStart
        if elapsed == 1 then
            placePowerupOnPlayer(0)
        elseif r(0x0756) == 0 then
            w(0x0073, r(0x006D)); w(0x008C, r(0x0086)); w(0x00BB, 1); w(0x00D4, r(0x00CE))
        end
        if r(0x0756) == 1 and r(0x7C00) > 0 then
            if chrBanks[0] == 14 then
                check(powerupRoarHits >= 1, 'Mushroom collection triggered OnPowerupRoar')
                check(dmcPlays >= 1, 'Sampled Barba roar started APU DMC ($4015 bit 4)')
                check(chrBanks[0] == 14, 'Roar uses open-jaw Barba R0=14 (got ' .. chrBanks[0] .. ')')
                saveShot('smb_barba_03_super_roar.png')
                setPhase('wait_super_calm')
            end
        elseif elapsed > 120 then
            check(false, 'Collected Mushroom for Super Barba ($0756=' .. r(0x0756) .. ', roar=' .. r(0x7C00) .. ', R0=' .. chrBanks[0] .. ')')
            setPhase('wait_super_calm')
        end

    elseif phase == 'wait_super_calm' then
        local elapsed = frame - pStart
        if elapsed == 110 then
            check(chrBanks[0] == 2, 'Super Barba idle returns to R0=2 (got ' .. chrBanks[0] .. ')')
            check(dmcDisable4015 == 0, 'SoundEngine preserved DMC bit 4 while roaring (0 cuts)')
            local barba = oamTilesInRange(0x00, 0x2F, 0)
            local trail = oamTilesInRange(0x30, 0x3B, 0)
            local boxW = r(0x04AE) - r(0x04AC)
            local boxH = r(0x04AF) - r(0x04AD)
            check(countMap(barba) >= 4, 'Super Barba 24x32 OAM tiles present (' .. countMap(barba) .. ')')
            check(countMap(trail) >= 8, 'Full Body Barba bend/torso/tail OAM tiles present (' .. countMap(trail) .. ')')
            check(boxW >= 30 and boxH >= 28, string.format('Full Body Barba collision widened & raised (%dx%d)', boxW, boxH))
            saveShot('smb_barba_04_super_barba.png')
            setPhase('test_crouch')
        end

    elseif phase == 'test_crouch' then
        local elapsed = frame - pStart
        inp = {down = true}
        if elapsed == 12 then
            local crouchTiles = oamTilesInRange(0x3C, 0x3D, 0)
            local trail = oamTilesInRange(0x30, 0x3B, 0)
            local boxW = r(0x04AE) - r(0x04AC)
            local boxH = r(0x04AF) - r(0x04AD)
            check(r(0x0714) ~= 0, 'Crouch flag set ($0714=' .. r(0x0714) .. ')')
            check(countMap(crouchTiles) == 2, 'Crouched Barba uses corridor bend $3C/$3D (' .. countMap(crouchTiles) .. ')')
            check(countMap(trail) >= 8, 'Crouched Barba keeps bend/torso/tail (' .. countMap(trail) .. ')')
            check(boxH <= 16 and boxW >= 30, string.format('Crouched hitbox compact vertically & wide (%dx%d)', boxW, boxH))
            saveShot('smb_barba_04a_crouch.png')
            setPhase('test_head_align')
        end

    elseif phase == 'test_head_align' then
        local elapsed = frame - pStart
        local function headTileBounds()
            local minX, maxX = 999, -1
            for i = 0, 252, 4 do
                local y = emu.read(i, oam)
                local t = emu.read(i + 1, oam)
                local x = emu.read(i + 3, oam)
                if y > 0x08 and y < 0xEC and t <= 0x05 then
                    if x < minX then minX = x end
                    if x > maxX then maxX = x end
                end
            end
            return minX, maxX
        end
        if elapsed == 6 then
            local px = r(0x03AD)
            local minX, maxX = headTileBounds()
            headRightOk = (r(0x0033) == 1) and (minX == px - 4) and (maxX == px + 12)
            check(headRightOk, string.format('Facing right 24px head centered on X+8 (px=%d, tiles=[%d..%d])', px, minX, maxX + 8))
            local bL, bR = r(0x04AC), r(0x04AE)
            check(bL == px - 20 and bR == px + 12,
                string.format('Facing right hitbox anchored to main trunk/torso (px=%d, box=[%d..%d])', px, bL, bR))
        elseif elapsed >= 8 and elapsed <= 10 then
            inp = {left = true}
        elseif elapsed == 14 then
            local px = r(0x03AD)
            local minX, maxX = headTileBounds()
            headLeftOk = (r(0x0033) == 2) and (minX == px - 4) and (maxX == px + 12)
            check(headLeftOk, string.format('Facing left 24px head centered on X+8 (px=%d, tiles=[%d..%d])', px, minX, maxX + 8))
            local bL, bR = r(0x04AC), r(0x04AE)
            check(bL == px + 4 and bR == px + 36,
                string.format('Facing left hitbox anchored to main trunk/torso (px=%d, box=[%d..%d])', px, bL, bR))
            w(0x0014, 0)
            setPhase('test_vertical_clip')
        end

    elseif phase == 'test_vertical_clip' then
        local elapsed = frame - pStart
        w(0x079E, 0x00) -- ensure PlayerGfxHandler runs every frame
        local function scanBarbaY()
            local minY, maxY, count, wrappedBottom, wrappedTop = 255, -1, 0, 0, 0
            for i = 4, 252, 4 do
                local y = r(0x0200 + i)
                local t = r(0x0200 + i + 1)
                local a = r(0x0200 + i + 2)
                if y < 0xF0 and (a & 0x03) == 0 and t <= 0x4F then
                    count = count + 1
                    if y < minY then minY = y end
                    if y > maxY then maxY = y end
                    if y >= 0xC0 then wrappedBottom = wrappedBottom + 1 end
                    if y < 0x30 then wrappedTop = wrappedTop + 1 end
                end
            end
            return count, minY, maxY, wrappedBottom, wrappedTop
        end
        if elapsed == 1 then
            -- Case 1: Upright Big Barba above top of screen ($B5=0, $CE=$F0 -> y16=-16)
            w(0x0754, 0); w(0x0756, 1); w(0x0714, 0)
            w(0x00B5, 0); w(0x00CE, 0xF0); w(0x009F, 0); w(0x0433, 0)
        elseif elapsed == 2 then
            local c, minY, maxY, wb = scanBarbaY()
            check(wb == 0 and c > 0 and maxY <= 0x18,
                string.format('Top clip upright y16=-16: no bottom wrap (wb=%d count=%d y=[%d..%d])', wb, c, minY, maxY))
            -- Case 2: Upright Big Barba far above top ($B5=0, $CE=$D0 -> y16=-48)
            w(0x00B5, 0); w(0x00CE, 0xD0); w(0x009F, 0); w(0x0433, 0)
        elseif elapsed == 3 then
            local c = scanBarbaY()
            check(c == 0, string.format('Top clip upright y16=-48: completely hidden (count=%d)', c))
            -- Case 3: Upright Big Barba straddling top edge ($B5=1, $CE=$08 -> y16=+8)
            w(0x00B5, 1); w(0x00CE, 0x08); w(0x009F, 0); w(0x0433, 0)
        elseif elapsed == 4 then
            local c, minY, maxY, wb = scanBarbaY()
            check(wb == 0 and c > 0 and minY <= 8 and maxY <= 0x28,
                string.format('Top clip upright y16=+8: head top hidden, body at top (wb=%d count=%d y=[%d..%d])', wb, c, minY, maxY))
            -- Case 4: Crouched Barba above top ($B5=0, $CE=$EC -> y16=-20)
            w(0x0714, 4)
            w(0x00B5, 0); w(0x00CE, 0xEC); w(0x009F, 0); w(0x0433, 0)
            inp = {down = true}
        elseif elapsed == 5 then
            local c, minY, maxY, wb = scanBarbaY()
            check(wb == 0 and maxY <= 0x10,
                string.format('Top clip crouched y16=-20: no bottom wrap (wb=%d count=%d y=[%d..%d])', wb, c, minY, maxY))
            -- Case 5: Upright Big Barba below bottom of screen ($B5=2, $CE=$08 -> y16=+264)
            w(0x0714, 0)
            w(0x00B5, 2); w(0x00CE, 0x08); w(0x009F, 0); w(0x0433, 0)
        elseif elapsed == 6 then
            local c, _, _, _, wt = scanBarbaY()
            check(c == 0 and wt == 0, string.format('Bottom clip upright y16=+264: no top wrap (count=%d wt=%d)', c, wt))
            -- Clear pit-fall state triggered by $B5=2
            w(0x0723, 0); w(0x0712, 0); w(0x000E, 8); w(0x00FC, 0)
            -- Case 6: Small Wyrmling far above top ($0754=1, $B5=0, $CE=$D8 -> y16=-40)
            w(0x0754, 1); w(0x0756, 0)
            w(0x00B5, 0); w(0x00CE, 0xD8); w(0x009F, 0); w(0x0433, 0)
        elseif elapsed == 7 then
            local c, _, _, wb = scanBarbaY()
            check(c == 0 and wb == 0, string.format('Top clip Small Wyrmling y16=-40: no bottom wrap (count=%d wb=%d)', c, wb))
            -- Restore Big Barba on ground for next phase
            w(0x0754, 0); w(0x0756, 1); w(0x0714, 0)
            w(0x0723, 0); w(0x0712, 0); w(0x000E, 8)
            w(0x00B5, 1); w(0x00CE, 0xB0); w(0x009F, 0); w(0x0433, 0)
            setPhase('test_powerup_top_spawn')
        end

    elseif phase == 'test_powerup_top_spawn' then
        local elapsed = frame - pStart
        local wx = r(0x006D) * 256 + r(0x0086)
        w(0x079E, 0x10) -- prevent stray Bot slime from shrinking Barba before hitting the block
        if not blockBumpY then
            if wx < 0x150 then
                inp = {right = true}
                if elapsed > 240 then
                    check(false, 'Reached 1-1 Mushroom ? block at $0150 (wx=' .. wx .. ')')
                    w(0x079E, 0x00)
                    setPhase('collect_flower')
                end
            else
                -- Snap directly under the $0150 ? block at $CE=$9E ($CE&$0F=$0E), where old $BCEB[0]=4 spawned at $A0
                w(0x006D, 0x01); w(0x0086, 0x50)
                w(0x00B5, 0x01); w(0x00CE, 0x9E)
                w(0x009F, 0xFC); w(0x0714, 0x00)
                blockBumpY = true
            end
        else
            if r(0x0014) == 1 and r(0x001B) == 0x2E then
                local py = r(0x00D4)
                if not mushroomSpawnY then
                    mushroomSpawnY = py
                    local b0, b1 = r(0x00D7), r(0x00D8)
                    blockBumpY = (b0 >= 0x88 and b0 <= 0x92) and b0 or b1
                end
                if py < mushroomMinY then mushroomMinY = py end
            end
            if mushroomSpawnY and mushroomMinY <= 0x7A then
                check(blockBumpY >= 0x88 and blockBumpY <= 0x92, string.format('Head bump at $CE=$9E locked Block_Y near $90 (got $%02X)', blockBumpY or 0))
                check(mushroomSpawnY == 0x88, string.format('Powerup spawned at $88 ($90-8, got $%02X)', mushroomSpawnY))
                check(mushroomMinY <= 0x7A, string.format('Powerup rose cleanly out the top (minY=$%02X)', mushroomMinY))
                saveShot('smb_barba_04c_mushroom_top.png')
                w(0x0014, 0); w(0x079E, 0x00)
                w(0x00CE, 0xB0); w(0x009F, 0x00)
                setPhase('test_coin_and_brick')
            elseif elapsed > 360 then
                check(false, string.format('Powerup emerged out top (blockY=%s spawnY=%s minY=%d)', tostring(blockBumpY), tostring(mushroomSpawnY), mushroomMinY))
                w(0x0014, 0); w(0x079E, 0x00)
                w(0x00CE, 0xB0); w(0x009F, 0x00)
                setPhase('collect_flower')
            end
        end

    elseif phase == 'test_coin_and_brick' then
        local elapsed = frame - pStart
        w(0x079E, 0x10)
        if blockPhaseStep == 0 then
            -- Bump 1-1 brick at $0140 as Super Barba to trigger vanilla brick-break chunks ($84 pal 3)
            if elapsed == 1 then
                w(0x006D, 0x01); w(0x0086, 0x40)
                w(0x00B5, 0x01); w(0x00CE, 0x9E)
                w(0x009F, 0xFC); w(0x0714, 0x00)
            end
            if countMap(oamTilesInRange(0x84, 0x84, 3)) >= 1 then
                sawBrickChunks = true
            end
            if elapsed >= 18 then
                blockPhaseStep = 1
            end
        elseif blockPhaseStep == 1 then
            -- Bump 1-1 ? coin block at $0170 to trigger green shimmering Rupee ($60..$63 pal 3, $29/$39) & bouncing block ($87 pal 3)
            if elapsed == 19 then
                w(0x006D, 0x01); w(0x0086, 0x70)
                w(0x00B5, 0x01); w(0x00CE, 0x9E)
                w(0x009F, 0xFC); w(0x0714, 0x00)
            end
            if countMap(oamTilesInRange(0x60, 0x63, 3)) >= 1 then
                local c1 = rp(0x3F1D)
                if c1 == 0x29 or c1 == 0x39 then
                    sawCoinSpin = true
                end
            end
            if countMap(oamTilesInRange(0x87, 0x87, 3)) >= 1 then
                sawBounceBlock = true
            end
            if sawCoinSpin and sawBounceBlock and not savedCoinShot then
                saveShot('smb_barba_04d_coin_block.png')
                savedCoinShot = true
            end
            if (sawCoinSpin and sawBounceBlock and elapsed >= 28) or elapsed >= 60 then
                check(sawBrickChunks, 'Broken brick uses vanilla chunk tiles ($84 pal 3)')
                check(sawCoinSpin, 'Bumped ? block spawns green shimmering Rupee ($60-$63 pal 3, $29/$39)')
                check(sawBounceBlock, 'Bumped ? block uses vanilla bounce palette ($87 pal 3)')
                check(rp(0x206B) == 0x2E and rp(0x23C2) == 0x2A and rp(0x12E0) == 0x10 and rp(0x12E8) == 0x10,
                    string.format('HUD Rupee icon ($2E) active in Pal 0 green (nt=%02X attr=%02X p0=%02X p1=%02X)', rp(0x206B), rp(0x23C2), rp(0x12E0), rp(0x12E8)))
                check(rp(0x1A51) == 0x03 and rp(0x1A61) == 0xC0 and rp(0x1C21) == 0x03 and rp(0x1C31) == 0xC0,
                    string.format('BG Rupee ($A5-$A8) & Underwater Rupee ($C2-$C5) CHR active (%02X/%02X/%02X/%02X)', rp(0x1A51), rp(0x1A61), rp(0x1C21), rp(0x1C31)))
                w(0x00CE, 0xB0); w(0x009F, 0x00); w(0x079E, 0x00)
                setPhase('collect_flower')
            end
        end

    elseif phase == 'collect_flower' then
        local elapsed = frame - pStart
        if elapsed == 1 then
            placePowerupOnPlayer(1)
            w(0x008C, r(0x0086) + 24)  -- offset 24px right for 4 frames to inspect OAM
        elseif elapsed == 4 then
            local fi = oamTilesInRange(0xEB, 0xEE)
            check(countMap(fi) == 4, 'Z2 Fireball powerup item uses 4 distinct tiles ($EB-$EE, got ' .. countMap(fi) .. ')')
            saveShot('smb_barba_04b_fire_item.png')
            w(0x008C, r(0x0086))       -- move onto Barba to collect
        elseif elapsed > 4 and r(0x0756) < 2 then
            w(0x0073, r(0x006D)); w(0x008C, r(0x0086)); w(0x00BB, 1); w(0x00D4, r(0x00CE))
        end
        if r(0x0756) == 2 and not sawFlowerShake and r(0x7C05) > 0 then
            sawFlowerShake = true
            check(true, 'Fireball pickup started screen shake (W_SHAKE_TIMER=' .. r(0x7C05) .. ')')
        end
        if r(0x0756) == 2 and elapsed > 10 then
            if chrBanks[0] == 12 then
                local p0c1, p0c2, p0c3 = rp(0x3F11), rp(0x3F12), rp(0x3F13)
                check(p0c1 == 0x06 and p0c2 == 0x16 and p0c3 == 0x30,
                    string.format('Inferno Barba palette ($06/$16/$30), got %02X/%02X/%02X', p0c1, p0c2, p0c3))
                check(chrBanks[0] == 12, 'Inferno Barba uses R0=12 (got ' .. chrBanks[0] .. ')')
                check(sawFlowerShake == true, 'Fireball pickup triggered screen shake')
                w(0x7C00, 0); w(0x7C05, 0)
                setPhase('shoot_fireball')
            end
        elseif elapsed > 140 then
            check(false, 'Became Inferno Barba ($0756=' .. r(0x0756) .. ', R0=' .. chrBanks[0] .. ')')
            setPhase('shoot_fireball')
        end

    elseif phase == 'shoot_fireball' then
        local elapsed = frame - pStart
        if elapsed >= 2 and elapsed <= 6 then inp = {b = true} end
        if elapsed >= 2 and elapsed <= 7 and not sawMouthSpawn then
            for i = 0, 252, 4 do
                local y = emu.read(i, oam)
                local t = emu.read(i + 1, oam)
                local x = emu.read(i + 3, oam)
                if y > 0x08 and y < 0xEC and (t == 0x64 or t == 0x65) then
                    local dx = x - r(0x03AD)
                    local dy = y - r(0x03B8)
                    sawMouthSpawn = true
                    check(dx >= 12 and dx <= 20 and dy < 0 and dy >= -14,
                        string.format('Fireball emitted from right-facing mouth (dx=%d, dy=%d)', dx, dy))
                    saveShot('smb_barba_05a_mouth_spawn.png')
                    break
                end
            end
        end
        if elapsed == 8 then
            check(fireShootHits >= 1, 'Fire button triggered OnFireballShoot')
            check(sawMouthSpawn == true, 'Observed fireball emission at mouth coordinates')
            local fb = oamTilesInRange(0x64, 0x65)
            check(countMap(fb) >= 1, 'Flame-crowned Barba fireball OAM ($64/$65) visible')
            saveShot('smb_barba_05_inferno_fireball.png')
            w(0x0024, 0); w(0x0025, 0)
            setPhase('shoot_fireball_left')
        end

    elseif phase == 'shoot_fireball_left' then
        local elapsed = frame - pStart
        if elapsed <= 3 then inp = {left = true}
        elseif elapsed >= 8 and elapsed <= 12 then inp = {b = true} end
        if elapsed >= 8 and elapsed <= 13 and not sawLeftMouthSpawn then
            for i = 0, 252, 4 do
                local y = emu.read(i, oam)
                local t = emu.read(i + 1, oam)
                local x = emu.read(i + 3, oam)
                if y > 0x08 and y < 0xEC and (t == 0x64 or t == 0x65) then
                    local dx = x - r(0x03AD)
                    local dy = y - r(0x03B8)
                    sawLeftMouthSpawn = true
                    check(dx >= -12 and dx <= -4 and dy < 0 and dy >= -14,
                        string.format('Fireball emitted from left-facing mouth (dx=%d, dy=%d)', dx, dy))
                    break
                end
            end
        end
        if elapsed == 14 then
            check(sawLeftMouthSpawn == true, 'Observed left-facing fireball emission at mouth coordinates')
            w(0x0024, 0); w(0x0025, 0)
            w(0x079E, 0x00)
            setPhase('test_shrink_no_mario')
        end

    elseif phase == 'test_shrink_no_mario' then
        local elapsed = frame - pStart
        if elapsed == 1 then
            -- Spawn a Bot slime ($06) overlapping Barba to trigger real damage shrinking ($0E=$0A)
            w(0x000F, 1); w(0x0016, 0x06); w(0x001E, 0)
            w(0x006E, r(0x006D)); w(0x0087, r(0x0086))
            w(0x00B6, 1); w(0x00CF, r(0x00CE) + 16)
            w(0x0046, 2); w(0x03C5, 1)
        end
        if r(0x070B) ~= 0 then
            w(0x000F, 0) -- clear Bot slime once shrink begins so screenshot is unobstructed
            shrinkStarted = true
            local r0 = chrBanks[0]
            if prevShrinkOam then
                local marioCount, wyrmCount, barbaCount = 0, 0, 0
                for _, t in ipairs(prevShrinkOam) do
                    if (t >= 0x00 and t <= 0x31) or (t >= 0x4A and t <= 0x4E) then
                        if r0 == 0 or r0 == 24 then marioCount = marioCount + 1 end
                    end
                    if t >= 0x32 and t <= 0x35 then wyrmCount = wyrmCount + 1 end
                    if t <= 0x2F then barbaCount = barbaCount + 1 end
                end
                if marioCount > 0 then shrinkMarioFrames = shrinkMarioFrames + 1 end
                if (r0 == 0 or r0 == 24) and wyrmCount >= 2 then
                    shrinkSmallFrames = shrinkSmallFrames + 1
                    if not savedShrinkShot then
                        saveShot('smb_barba_05b_shrink.png')
                        savedShrinkShot = true
                    end
                elseif (r0 == 2 or r0 == 14) and barbaCount >= 4 then
                    shrinkBigFrames = shrinkBigFrames + 1
                end
            end
            local cur = {}
            for i = 0, 252, 4 do
                local y = emu.read(i, oam)
                local t = emu.read(i + 1, oam)
                if y > 0x08 and y < 0xEC then cur[#cur + 1] = t end
            end
            prevShrinkOam = cur
        elseif shrinkStarted and r(0x0E) == 0x08 then
            check(shrinkMarioFrames == 0, 'Zero Mario tiles rendered during shrink animation (bad frames=' .. shrinkMarioFrames .. ')')
            check(shrinkBigFrames >= 1 and shrinkSmallFrames >= 1,
                string.format('Shrink alternated Full Barba (%d) and Small Wyrmling (%d)', shrinkBigFrames, shrinkSmallFrames))
            check(r(0x0754) == 1, 'Post-shrink PlayerSize is Small ($0754=1)')
            -- Restore Inferno Barba for enemy showcase & castle run
            w(0x000F, 0)
            w(0x079E, 0x00); w(0x0756, 0x02); w(0x0754, 0x00)
            setPhase('showcase_enemies')
        elseif elapsed > 200 then
            check(false, string.format('Shrink animation completed ($0E=%02X $070B=%d $0754=%d)', r(0x0E), r(0x070B), r(0x0754)))
            w(0x000F, 0)
            w(0x079E, 0x00); w(0x0756, 0x02); w(0x0754, 0x00)
            setPhase('showcase_enemies')
        end

    elseif phase == 'showcase_enemies' then
        local elapsed = frame - pStart
        if elapsed <= 4 then
            w(0x0024, 0); w(0x0025, 0)  -- clear player fireballs before enemy showcase
            local baseX = r(0x006D) * 256 + r(0x0086)
            local function setX(slot, dx)
                local wx = baseX + dx
                w(0x006E + slot, math.floor(wx / 256))
                w(0x0087 + slot, wx % 256)
            end
            -- Slot 0: Orange Moblin (0x00 in Overworld)
            w(0x000F, 1); w(0x0016, 0x00); w(0x001E, 0); setX(0, 24);  w(0x00B6, 1); w(0x00CF, 0xB0); w(0x0046, 2); w(0x03C5, 1)
            -- Slot 1: Red Ironknuckle (0x01)
            w(0x0010, 1); w(0x0017, 0x01); w(0x001F, 0); setX(1, 48);  w(0x00B7, 1); w(0x00D0, 0xB0); w(0x0047, 2); w(0x03C6, 2)
            -- Slot 2: Wizzrobe (0x11)
            w(0x0011, 1); w(0x0018, 0x11); w(0x0020, 0); setX(2, 74);  w(0x00B8, 1); w(0x00D1, 0x70); w(0x0048, 2); w(0x03C7, 1)
            -- Slot 3: Geldarm (0x0D) — $0058+3 = 0x80 sets emerged bit
            w(0x0012, 1); w(0x0019, 0x0D); w(0x0021, 0); setX(3, 100); w(0x00B9, 1); w(0x00D2, 0xB0); w(0x005B, 0x80); w(0x03C8, 1)
            -- Slot 4: Bubble (0x12)
            w(0x0013, 1); w(0x001A, 0x12); w(0x0022, 0); setX(4, 126); w(0x00BA, 1); w(0x00D3, 0x90); w(0x004A, 2); w(0x03C9, 2)
        elseif elapsed == 6 then
            local moblin = oamTilesInRange(0xA0, 0xAB, 3)
            local ik = oamTilesInRange(0xC0, 0xCB)
            local wiz = oamTilesInRange(0xB0, 0xBB)
            local geld = oamTilesInRange(0x90, 0x93)
            for k, v in pairs(oamTilesInRange(0xBC, 0xBF)) do geld[k] = (geld[k] or 0) + v end
            for k, v in pairs(oamTilesInRange(0xE5, 0xE6)) do geld[k] = (geld[k] or 0) + v end
            local bub = oamTilesInRange(0x96, 0x9D)
            check(countMap(moblin) >= 2, 'Orange Moblin OAM tiles ($A0-$AB pal 3) rendered (' .. countMap(moblin) .. ')')
            check(countMap(ik) >= 2, 'Ironknuckle OAM tiles ($C0-$CB) rendered (' .. countMap(ik) .. ')')
            check(countMap(wiz) >= 2, 'Wizzrobe OAM tiles ($B0-$BB) rendered (' .. countMap(wiz) .. ')')
            check(countMap(geld) >= 2, 'Geldarm OAM tiles ($90-$93/$BC-$BF/$E5-$E6) rendered (' .. countMap(geld) .. ')')
            check(countMap(bub) >= 2, 'Bubble OAM tiles ($96-$9D) rendered (' .. countMap(bub) .. ')')
            saveShot('smb_barba_06_z2_enemies.png')
            check(chrBanks[2] == 4, 'Overworld BG uses vanilla R2=4 (got ' .. chrBanks[2] .. ')')
            for s = 0, 5 do w(0x000F + s, 0); w(0x0016 + s, 0) end
            w(0x0754, 1); w(0x0756, 0); w(0x0714, 0)
            lastFlagPos = -1; flagStuck = 0; flagSnapWait = nil
            setPhase('flagpole_1_1')
        end

    elseif phase == 'flagpole_1_1' then
        local elapsed = frame - pStart
        w(0x079E, 0x10)
        if r(0x070F) == 0 then
            local curPos = r(0x006D) * 256 + r(0x0086)
            local snapped = false
            for s = 0, 4 do
                if r(0x000F + s) ~= 0 and r(0x0016 + s) == 0x31 then
                    local fx = r(0x006E + s) * 256 + r(0x0087 + s)
                    if curPos >= fx - 24 then
                        local tx = fx - 2
                        w(0x006D, math.floor(tx / 256))
                        w(0x0086, tx % 256)
                        w(0x00B5, 0x01)
                        w(0x00CE, 0x10)
                        w(0x009F, 0x00)
                        w(0x0057, 0x08)
                        inp = {right = true}
                        snapped = true
                    end
                    break
                end
            end
            if not snapped then
                -- Glide cleanly above all pipes/bricks across 1-1 until the flagpole ($31) spawns
                w(0x00B5, 0x01)
                w(0x00CE, 0x28)
                w(0x009F, 0x00)
                w(0x0057, 0x28)
                inp = {right = true, b = true}
            end
            if elapsed > 2000 then
                check(false, string.format('Reached 1-1 flagpole (Page=%d X=%02X)', r(0x006D), r(0x0086)))
                w(0x075F, 0x00); w(0x075C, 0x03); w(0x0760, 0x00)
                w(0x0750, 0x60); w(0x074E, 0x03); w(0x07A0, 0x01)
                w(0x0772, 0x00); w(0x0770, 0x01)
                setPhase('castle_1_4_run')
            end
        else
            if not flagSnapWait then
                flagSnapWait = frame
            elseif frame - flagSnapWait == 12 then
                local flagTiles = oamTilesInRange(0x7E, 0x7F, 1)
                local scorePairOk = false
                for i = 0, 252, 4 do
                    local y5 = emu.read(i, oam)
                    local t5 = emu.read(i + 1, oam)
                    local a5 = emu.read(i + 2, oam)
                    local x5 = emu.read(i + 3, oam)
                    if y5 > 0x08 and y5 < 0xEC and (t5 == 0xF9 or t5 == 0xF7) and (a5 & 0x03) == 1 then
                        for j = 0, 252, 4 do
                            if emu.read(j, oam) == y5 and emu.read(j + 1, oam) == 0x50 and (emu.read(j + 2, oam) & 0x03) == 1 and emu.read(j + 3, oam) == x5 + 8 then
                                scorePairOk = true
                                break
                            end
                        end
                    end
                end
                check(countMap(flagTiles) == 2, '1-1 flagpole uses vanilla $7E/$7F flag tiles in Pal 1 (' .. countMap(flagTiles) .. ')')
                check(scorePairOk, '1-1 flagpole score renders vanilla ($F9/$F7)+$50 adjacent in Pal 1')
                local flagX = nil
                for i = 0, 252, 4 do
                    local t = emu.read(i + 1, oam)
                    if emu.read(i, oam) < 0xEC and (t == 0x7E or t == 0x7F) and (emu.read(i + 2, oam) & 0x03) == 1 then
                        local fx = emu.read(i + 3, oam)
                        if not flagX or fx < flagX then flagX = fx end
                    end
                end
                local cloudBehindFlag = 0
                if flagX then
                    local wxScroll = (r(0x0778) & 1) * 256 + r(0x073F)
                    for sx = flagX - 8, flagX + 23, 8 do
                        local ntx = math.floor((wxScroll + sx) / 8) % 64
                        local ntBase = (ntx < 32) and 0x2000 or 0x2400
                        local ntCol = ntx % 32
                        for row = 4, 23 do
                            local nt = rp(ntBase + row * 32 + ntCol)
                            if nt >= 0xB8 and nt <= 0xBD then cloudBehindFlag = cloudBehindFlag + 1 end
                        end
                    end
                end
                check(flagX ~= nil and cloudBehindFlag == 0,
                    string.format('1-1 flagpole/flag area has zero clouds behind it (flagX=%s, clouds=%d)', tostring(flagX), cloudBehindFlag))
                saveShot('smb_barba_06b_flagpole.png')
                -- Enter Castle 1-4 (World 0, Level 3, AreaPointer $60, AreaType 3)
                w(0x075F, 0x00)
                w(0x075C, 0x03)
                w(0x0760, 0x00)
                w(0x0750, 0x60)
                w(0x074E, 0x03)
                w(0x07A0, 0x01)  -- fast ScreenTimer for lives card
                w(0x0772, 0x00)
                w(0x0770, 0x01)
                setPhase('castle_1_4_run')
            end
        end

    elseif phase == 'castle_1_4_run' then
        local elapsed = frame - pStart
        if r(0x0772) == 3 and chrBanks[1] == 18 then
            if not castleActive then
                castleActive = true
                pStart = frame
                elapsed = 0
            end
            -- Keep Barba invincible & rescue from lava pits/ledges while sprinting to Villainous Link's bridge
            w(0x079E, 0x10)
            if r(0x00CE) > 0xC4 then
                w(0x00CE, 0x70)
                w(0x009F, 0x00)
            end
            local curPos = r(0x071A) * 256 + r(0x0086)
            if curPos == lastCastlePos then
                castleStuck = castleStuck + 1
                if castleStuck == 20 then
                    local ny = r(0x00CE) - 28
                    if ny < 0x48 then ny = 0xB0 end
                    w(0x00CE, ny)
                    w(0x009F, 0x00)
                    castleStuck = 0
                end
            else
                lastCastlePos = curPos
                castleStuck = 0
            end
            inp = {right = true, b = true}
            if (elapsed % 28) < 12 then inp.a = true end
            local foundBowser = false
            for s = 0, 4 do
                if r(0x000F + s) ~= 0 and r(0x0016 + s) == 0x2D then
                    foundBowser = true
                    break
                end
            end
            if foundBowser and r(0x071A) >= 0x07 then
                w(0x7C00, 0)
                setPhase('fight_villainous_link')
            elseif elapsed > 2000 then
                check(false, string.format('Reached Villainous Link in Castle 1-4 (Page=%d X=%02X Y=%02X R1=%d)', r(0x071A), r(0x0086), r(0x00CE), chrBanks[1]))
                setPhase('verify_win_hook')
            end
        elseif elapsed > 360 then
            check(false, 'Castle 1-4 loaded (Task=' .. r(0x0772) .. ' R1=' .. chrBanks[1] .. ')')
            setPhase('verify_win_hook')
        end

    elseif phase == 'fight_villainous_link' then
        local elapsed = frame - pStart
        w(0x079E, 0x10)
        w(0x0756, 0x02)
        w(0x0754, 0x00)
        w(0x0714, 0x00)
        if r(0x00CE) > 0xC4 then w(0x00CE, 0x80); w(0x009F, 0x00) end
        inp = {}
        -- Walk onto the bridge (Page 8, X < $18) so Barba, Villainous Link, Sword Beam, and Bombs are all in frame
        if r(0x006D) < 8 or r(0x0086) < 0x18 then inp.right = true end
        if (elapsed % 8) < 4 then inp.b = true end
        local vl = oamTilesInRange(0xBF, 0xCA, 1)
        if countMap(vl) >= 2 then sawLinkBoss = true end
        local sb = oamTilesInRange(0x80, 0x83)
        if countMap(sb) >= 1 then sawSwordBeam = true end
        local bm = oamTilesInRange(0x84, 0x85)
        if countMap(bm) >= 1 then sawBomb = true end
        if bossHitRoarHits > 0 then bossHitVerified = true end

        if not savedBossShot and sawLinkBoss and sawBomb and sawSwordBeam and elapsed >= 60 then
            saveShot('smb_barba_07_villainous_link.png')
            savedBossShot = true
        end

        if (bossHitVerified and r(0x0483) == 0 and sawBomb and sawSwordBeam and savedBossShot) or elapsed > 360 then
            if not savedBossShot then saveShot('smb_barba_07_villainous_link.png'); savedBossShot = true end
            check(chrBanks[1] == 18, 'Castle uses Villainous Link/Bosses bank R1=18')
            check(r3Saw[10] and r3Saw[11], 'Castle Triforce Axe shimmer toggled R3 between 10 and 11')
            check(sawLinkBoss, 'Villainous Link OAM tiles ($BF-$CA pal 1) rendered')
            check(bossHitVerified, 'Fireball hitting Villainous Link triggered OnBossHitRoar (hits=' .. bossHitRoarHits .. ')')
            check(sawSwordBeam, 'Villainous Link fired Sword Beam ($80-$83)')
            check(sawBomb, 'Villainous Link threw Bombs ($84-$85) in World 1-4')
            setPhase('grab_axe')
        end

    elseif phase == 'grab_axe' then
        local elapsed = frame - pStart
        w(0x079E, 0x10)
        w(0x0754, 0x00)
        if axeRoarHits > 0 and not axeStart then axeStart = frame end
        if not axeStart then
            inp = {right = true}
            if r(0x00CE) > 0xB8 then w(0x00CE, 0x80); w(0x009F, 0x00) end
            if (elapsed % 30) < 10 then inp.a = true end
        end
        local fairy = oamTilesInRange(0xA0, 0xAB, 3)
        if axeStart and ((countMap(fairy) >= 6 and (frame - axeStart) > 120) or (frame - axeStart) > 220) then
            check(axeRoarHits >= 1, 'Triforce Axe triggered OnAxeRoar')
            check(countMap(fairy) >= 2, 'Caged Fairy OAM tiles ($A0-$AB pal 3) rendered (' .. countMap(fairy) .. ')')
            saveShot('smb_barba_08_caged_fairy.png')
            -- Ensure debounce expired ($7FFF == $3C) then verify Start+Select exit trampoline
            w(0x7FFF, 0x3C)
            f5ff0, f5ff1, f5ff2, r6Val, r7Val, a001Val = nil, nil, nil, nil, nil, nil
            restoreHit = false
            setPhase('start_select')
        elseif elapsed > 480 then
            check(false, string.format('Touched Triforce Axe in Castle 1-4 (axeRoarHits=%d pg=%d x=%02X y=%02X)', axeRoarHits, r(0x006D), r(0x0086), r(0x00CE)))
            setPhase('verify_win_hook')
        end

    elseif phase == 'start_select' then
        inp = {start = true, select = true}
        local elapsed = frame - pStart
        if restoreHit or elapsed > 60 then
            check(startSelHits >= 1, 'Start+Select triggered SMB_RETURN ($7880)')
            check(f5ff0 == 1 and f5ff1 == 0 and f5ff2 == 0, 'Start+Select restored outer banks ($5FF0=1, $5FF1=0, $5FF2=0)')
            check(r6Val == 0x0C and r7Val == 0x0D, 'Start+Select restored R6=$0C, R7=$0D')
            check(a001Val == 0x80, 'Start+Select unlocked $A001=$80')
            check(restoreHit, 'Start+Select trampoline reached $E000')
            -- Re-enter SMB_BOOT ($7900) in WRAM bank 3 ($A3) to verify win hook cleanly
            w(0xA001, 0xA3)
            emu.setState({['cpu.pc'] = 0x7900})
            restoreHit = false
            f5ff0, f5ff1, f5ff2, r6Val, r7Val = nil, nil, nil, nil, nil
            setPhase('win_reenter')
        end

    elseif phase == 'win_reenter' then
        if frame - pStart == 30 then
            setPhase('verify_win_hook')
        end

    elseif phase == 'verify_win_hook' then
        if frame - pStart == 1 then
            triggerWin = true
            setPhase('exit_wait')
        end

    elseif phase == 'exit_wait' then
        local elapsed = frame - pStart
        if restoreHit or elapsed > 60 then
            check(winHookHits >= 1, 'SMB_WIN_HOOK ($7850) executed at $8466 (World 1 castle clear)')
            check(r(0x648F) == 0x4D, string.format('$648F == $4D win magic (got %02X)', r(0x648F)))
            check(f5ff0 == 1 and f5ff1 == 0 and f5ff2 == 0, 'SMB_RETURN restored outer banks ($5FF0=1, $5FF1=0, $5FF2=0)')
            check(r6Val == 0x0C and r7Val == 0x0D, 'SMB_RETURN restored R6=$0C, R7=$0D')
            check(restoreHit, 'Clean exit trampoline reached $E000')
            finish()
        end
    end
end, emu.eventType.endFrame)
