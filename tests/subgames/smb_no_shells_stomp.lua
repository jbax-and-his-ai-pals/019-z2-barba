-- Verify Super Barba Bros.: no enemies produce shells, all regular enemies are jumpable, and 1-2 runs cleanly.
local mem = emu.memType.nesMemory
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end

local report = assert(io.open(OUTPUT_DIR .. '/smb-no-shells-stomp.txt', 'w'))
local errors = 0
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not cond then errors = errors + 1 end
end

local frame = 0
local phase = 'boot'
local pStart = 0
local inp = {}
local done = false

local lateNmi, midFramePpu, lateSpr0 = 0, 0, 0
emu.addMemoryCallback(function()
    if done or phase ~= 'walk_1_2' then return end
    local sl = emu.getState()['ppu.scanline']
    if sl ~= 241 then lateNmi = lateNmi + 1 end
end, emu.callbackType.exec, 0x7800)

for _, addr in ipairs({0x2006, 0x2007, 0x4014}) do
    emu.addMemoryCallback(function()
        if done or phase ~= 'walk_1_2' then return end
        local sl = emu.getState()['ppu.scanline']
        if sl >= 0 and sl < 240 then midFramePpu = midFramePpu + 1 end
    end, emu.callbackType.write, addr)
end

emu.addMemoryCallback(function()
    if done or phase ~= 'walk_1_2' then return end
    if emu.getState()['ppu.scanline'] > 33 then lateSpr0 = lateSpr0 + 1 end
end, emu.callbackType.exec, 0x815C)

emu.addEventCallback(function()
    emu.setInput(inp, 0)
end, emu.eventType.inputPolled)

local stompTargets = {
    {id = 0x00, name = 'Stalfos ($00)', expectState = 0x20},
    {id = 0x01, name = 'Red Ironknuckle ($01)', expectState = 0x20},
    {id = 0x02, name = 'Dark Ironknuckle ($02)', expectState = 0x20},
    {id = 0x0D, name = 'Geldarm ($0D)', expectState = 0x20},
    {id = 0x12, name = 'Bubble/Spiny ($12)', expectState = 0x20},
    {id = 0x0C, name = 'Podoboo ($0C)', expectState = 0x20},
    {id = 0x06, name = 'Bot ($06)', expectState = 0x04},
}
local targetIdx = 1
local stompBounce = false
local stompState = nil
local wingStep = 0
local bumpSawKill = false
local bumpSawShell = false

local function spawnSlot0(id)
    for s = 0, 4 do w(0x000F + s, 0) end
    w(0x000F, 1)
    w(0x0016, id)
    w(0x001E, 0)
    w(0x006E, r(0x006D))
    w(0x0087, r(0x0086))
    w(0x00B6, 1)
    w(0x00CF, 0xB0)
    w(0x0046, 2)
    w(0x0058, id == 0x0D and 0x80 or 0)
    w(0x00A0, 0)
    w(0x03C5, 1)
    w(0x078A, 0)
    w(0x03D8, 0)
    w(0x0491, 0)
end

local function finish()
    done = true
    report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
    report:close()
    emu.stop(errors == 0 and 0 or 1)
end

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    local elapsed = frame - pStart
    inp = {}

    if phase == 'boot' then
        if frame >= 35 and frame <= 38 then inp = {start = true} end
        if r(0x0770) == 1 and r(0x0772) == 3 and frame > 60 then
            -- Become Big Barba and move to flat clear spot in 1-1
            w(0x0756, 0x01); w(0x0754, 0x00); w(0x0714, 0x00)
            w(0x079E, 0x00); w(0x079F, 0x00)
            phase = 'stomp_loop'
            pStart = frame
        elseif frame > 240 then
            check(false, 'Entered 1-1 gameplay')
            finish()
        end

    elseif phase == 'stomp_loop' then
        local t = stompTargets[targetIdx]
        if elapsed == 1 then
            stompBounce = false
            stompState = nil
            w(0x000E, 8); w(0x0756, 1); w(0x0754, 0); w(0x079E, 0)
            w(0x00B5, 1); w(0x00CE, 0x92); w(0x009F, 0x02) -- falling onto enemy at $B0
            spawnSlot0(t.id)
        else
            local st = r(0x001E)
            if st == t.expectState and r(0x009F) >= 0xFA then
                stompBounce = true
                stompState = st
            end
            if (stompBounce and elapsed >= 15) or elapsed > 40 then
                check(stompBounce and stompState == t.expectState and r(0x000E) == 8 and r(0x0756) == 1,
                    string.format('Stomp %s: bounce=%s state=$%02X mode=$%02X size=$%02X',
                        t.name, tostring(stompBounce), stompState or r(0x001E), r(0x000E), r(0x0756)))
                targetIdx = targetIdx + 1
                if targetIdx > #stompTargets then
                    phase = 'stomp_paratroopa'
                end
                pStart = frame
            end
        end

    elseif phase == 'stomp_paratroopa' then
        if elapsed == 1 then
            wingStep = 0
            w(0x000E, 8); w(0x0756, 1); w(0x0754, 0); w(0x079E, 0)
            w(0x00B5, 1); w(0x00CE, 0x92); w(0x009F, 0x02)
            spawnSlot0(0x0E) -- Winged Stalfos
        elseif wingStep == 0 and r(0x0016) == 0x00 and r(0x001E) == 0x00 and r(0x009F) >= 0xFA then
            wingStep = 1
            -- Position Barba above the now-wingless Stalfos to stomp a second time
            w(0x00B5, 1); w(0x00CE, r(0x00CF) - 0x1E); w(0x009F, 0x02)
            w(0x0491, 0)
        elseif wingStep == 1 and r(0x001E) == 0x20 and r(0x009F) >= 0xFA then
            wingStep = 2
        elseif elapsed > 90 or wingStep == 2 then
            check(wingStep == 2, 'Winged Stalfos ($0E): 1st stomp strips wings ($00), 2nd stomp defeats ($20, no shell)')
            phase = 'block_bump'
            pStart = frame
        end

    elseif phase == 'block_bump' then
        -- Walk right to 1-1 $0150 ? block so level metatile buffer streams cleanly, then bump Red Ironknuckle ($01) on top
        w(0x079E, 0x10)
        local wx = r(0x006D) * 256 + r(0x0086)
        if not bumpSawKill and not bumpSawShell and wx < 0x150 and elapsed < 240 then
            if elapsed == 1 then for s = 0, 4 do w(0x000F + s, 0) end end
            inp = {right = true}
            pStart = frame - 1 -- keep elapsed=2 once we arrive
        elseif elapsed == 2 then
            bumpSawKill = false
            bumpSawShell = false
            w(0x006D, 0x01); w(0x0086, 0x50)
            w(0x00B5, 0x01); w(0x00CE, 0x9E); w(0x009F, 0xFC)
            spawnSlot0(0x01)
            w(0x006E, 0x01); w(0x0087, 0x50); w(0x00CF, 0x78); w(0x0058, 0x00)
        else
            local st = r(0x001E)
            if (st & 0x20) ~= 0 then bumpSawKill = true end
            if st == 0x02 or st == 0x03 or st == 0x04 then bumpSawShell = true end
            if elapsed >= 28 then
                w(0x079E, 0x00)
                check(bumpSawKill and not bumpSawShell,
                    string.format('Block bump under Red Ironknuckle: flipped kill=%s shell=%s (st=$%02X)',
                        tostring(bumpSawKill), tostring(bumpSawShell), st))
                -- Enter 1-2 for NMI/gameplay check
                w(0x075F, 0x00); w(0x075C, 0x01); w(0x0760, 0x02)
                w(0x0750, 0x40); w(0x074E, 0x01)
                w(0x0756, 0x02); w(0x0754, 0x00)
                w(0x07A0, 0x01); w(0x0772, 0x00); w(0x0770, 0x01)
                phase = 'enter_1_2'
                pStart = frame
            end
        end

    elseif phase == 'enter_1_2' then
        if r(0x0772) == 3 and r(0x075C) == 1 then
            lateNmi, midFramePpu, lateSpr0 = 0, 0, 0
            phase = 'walk_1_2'
            pStart = frame
        elseif elapsed > 240 then
            check(false, 'Entered 1-2')
            finish()
        end

    elseif phase == 'walk_1_2' then
        w(0x079E, 0x10)
        if r(0x00CE) > 0xC4 then w(0x00CE, 0x80); w(0x009F, 0x00) end
        inp = {right = true, b = true}
        if (elapsed % 45) < 12 then inp.a = true end
        if elapsed >= 450 then
            check(lateNmi == 0, '1-2 walk triggered 0 late NMIs (got ' .. lateNmi .. ')')
            check(midFramePpu == 0, '1-2 walk had 0 mid-frame PPU writes (got ' .. midFramePpu .. ')')
            check(lateSpr0 == 0, '1-2 walk had 0 late Sprite 0 splits (got ' .. lateSpr0 .. ')')
            finish()
        end
    end
end, emu.eventType.endFrame)
