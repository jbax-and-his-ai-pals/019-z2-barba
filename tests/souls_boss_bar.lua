-- Dark Souls bottom boss health bar regression (build with --boss-meter souls).
dofile(TEST_DIR..'/newgame.lua')
local mem = emu.memType.nesMemory
local ppu = emu.memType.nesPpuMemory
local function r(a) return emu.read(a, mem) end
local function readFile(path)
    local f = assert(io.open(path, 'rb'))
    local d = f:read('*a')
    f:close()
    return d
end

local digest = assert(readFile(OUTPUT_DIR..'/build-report.json'):match('"output_sha256"%s*:%s*"(%x+)"'))
local pack = OUTPUT_DIR..'/test-pack/'..digest:sub(1,12)..'/bosses/'
local cases = {
    {name='horsehead', target=390},
    {name='gooma', target=430},
    {name='dark-link', target=405},
}
local out = assert(io.open(OUTPUT_DIR..'/souls_boss_bar.txt', 'w'))
local idx, age, errors = 0, 0, 0
local pending = true
local sawActive, sawHit, sawWhiteDrain = false, false, false
local irqBadSl, gapErrors, rightBarErrors = 0, 0, 0
local fightStartAge, activeDelay = nil, nil

local function check(ok, msg)
    out:write((ok and 'PASS ' or 'FAIL ')..msg..'\n')
    if not ok then errors = errors + 1 end
end

emu.addMemoryCallback(function()
    local c = cases[idx]
    if not c or r(0x6352) ~= 1 then return end
    local cnt = r(0x64D7)
    if cnt >= 2 and r(0x64D6) == cnt - 1 then
        local st = emu.getState()
        local sl = st['ppu.scanline'] or st.ppu and st.ppu.scanline or -1
        if sl < 210 or sl > 213 then irqBadSl = irqBadSl + 1 end
    end
end, emu.callbackType.exec, 0xD4AE)

emu.addMemoryCallback(function()
    if not pending then return end
    pending = false
    idx = idx + 1
    local c = cases[idx]
    if not c then
        out:write('RESULT '..(errors==0 and 'PASS' or 'FAIL')..'\n')
        out:close()
        stopScenario(errors==0 and 0 or 1)
        return
    end
    assert(emu.loadSavestate(readFile(pack..'boss-'..c.name..'.mss')), c.name)
    age, sawActive, sawHit, sawWhiteDrain, irqBadSl, gapErrors, rightBarErrors = 0, false, false, false, 0, 0, 0
    fightStartAge, activeDelay = nil, nil
end, emu.callbackType.exec, 0xC07B)

emu.addEventCallback(function()
    local c = cases[idx]
    if not c then return end
    local x = r(0x3B)*256 + r(0x4D)
    emu.setInput({
        right = x < c.target,
        left = x > c.target + 16,
        a = age > 260 and age % 40 < 20,
        b = age > 260 and age % 10 < 3,
    }, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    local c = cases[idx]
    if not c then return end
    age = age + 1
    if c.name == 'dark-link' and not fightStartAge and r(0x63) == 3 and r(0x505) == 0 then
        fightStartAge = age
    end
    local active = r(0x6352)
    local red = r(0x6355)
    local wht = r(0x6356)
    if active == 1 then
        if not sawActive and r(0x64D7) >= 2 then
            sawActive = true
            if fightStartAge then activeDelay = age - fightStartAge end
            -- Verify outer caps ($92/$93 at cols 2,28), center 2px gap ($DE at col 15 when >50% HP), blank row 2 ($2440..$245F=$80), cleared row 3 ($2460=$80, sl 239 solid black).
            local capsOk = emu.read(0x2422, ppu) == 0x92
                and emu.read(0x242F, ppu) == (red > 48 and 0xDE or 0x94)
                and emu.read(0x243C, ppu) == 0x93
            check(capsOk, c.name..' outer caps & center gap in $2422/$242F/$243C')
            local row2Ok = true
            for col = 0, 31 do
                if emu.read(0x2440 + col, ppu) ~= 0x80 then row2Ok = false break end
            end
            check(row2Ok, c.name..' row 2 blank (no second row/notch)')
            check(emu.read(0x2460, ppu) == 0x80, c.name..' row 3 cleared in $2460')
            local px = emu.getScreenBuffer()
            local bg0 = px[214*256 + 1]
            local sl239Bad, visiblePx = 0, 0
            for y = 215, 230 do
                for x = 0, 255 do
                    if px[y*256 + x + 1] ~= bg0 then visiblePx = visiblePx + 1 end
                end
            end
            for x = 0, 255 do
                if px[239*256 + x + 1] ~= bg0 then sl239Bad = sl239Bad + 1 end
            end
            check(visiblePx > 0, c.name..' nameplate and bar visible on screen ('..visiblePx..' px)')
            check(sl239Bad == 0, c.name..' scanline 239 solid black ('..sl239Bad..' non-black px)')
            if c.name == 'dark-link' then
                local row0Ok = emu.read(0x2400, ppu) == 0x80
                    and emu.read(0x2402, ppu) == 0x80
                    and emu.read(0x2403, ppu) == 0x84
                    and emu.read(0x241C, ppu) == 0xA9
                    and emu.read(0x241D, ppu) == 0x80
                    and emu.read(0x241F, ppu) == 0x80
                check(row0Ok, 'dark-link title aligned col 3..28 with blank margins')
                check(activeDelay ~= nil and activeDelay <= 10,
                    'dark-link bar appears when fighting starts (delay='..tostring(activeDelay)..' frames)')
            else
            if r(0x6358) == red and r(0x6359) == wht then
                local expGap = 0x94
                if wht > 48 then
                    expGap = red > 48 and 0xDE or (red == 48 and 0xDF or 0xE0)
                elseif wht == 48 then
                    expGap = red >= 48 and 0xE1 or 0xE4
                end
                if emu.read(0x242F, ppu) ~= expGap then
                    gapErrors = gapErrors + 1
                end
            end
            if red <= 48 and wht == red then
                for col = 0x2430, 0x243B do
                    if emu.read(col, ppu) ~= 0x94 then rightBarErrors = rightBarErrors + 1 end
                end
            end
        end
        else
            if r(0x6358) == red and r(0x6359) == wht then
                local expGap = 0x94
                if wht > 48 then
                    expGap = red > 48 and 0xDE or (red == 48 and 0xDF or 0xE0)
                elseif wht == 48 then
                    expGap = red >= 48 and 0xE1 or 0xE4
                end
                if emu.read(0x242F, ppu) ~= expGap then
                    gapErrors = gapErrors + 1
                end
            end
            if red <= 48 and wht == red then
                for col = 0x2430, 0x243B do
                    if emu.read(col, ppu) ~= 0x94 then rightBarErrors = rightBarErrors + 1 end
                end
            end
        end
        if wht > red and not sawHit then
            sawHit = true
        elseif sawHit and wht == red and not sawWhiteDrain then
            sawWhiteDrain = true
        else
            if r(0x6358) == red and r(0x6359) == wht then
                local expGap = 0x94
                if wht > 48 then
                    expGap = red > 48 and 0xDE or (red == 48 and 0xDF or 0xE0)
                elseif wht == 48 then
                    expGap = red >= 48 and 0xE1 or 0xE4
                end
                if emu.read(0x242F, ppu) ~= expGap then
                    gapErrors = gapErrors + 1
                end
            end
            if red <= 48 and wht == red then
                for col = 0x2430, 0x243B do
                    if emu.read(col, ppu) ~= 0x94 then rightBarErrors = rightBarErrors + 1 end
                end
            end
        end
    end
    if age >= 450 or (sawWhiteDrain and age > 250) then
        check(sawActive, c.name..' bar became active')
        check(sawHit, c.name..' white hit-flash triggered')
        check(sawWhiteDrain, c.name..' white chunk drained right-to-left')
        check(irqBadSl == 0, c.name..' Souls IRQ scanline stayed at 210..213 ('..irqBadSl..' bad)')
        check(gapErrors == 0, c.name..' center gap intact ('..gapErrors..' bad)')
        check(rightBarErrors == 0, c.name..' right bar empty at <= 50% HP ('..rightBarErrors..' bad)')
        pending = true
    end
end, emu.eventType.endFrame)
