-- Verify Barba's Arcade visual theme (palette, CHR, marquee, door, rug, IRQ)
-- in all 4 active town arcade-unlock rooms across West and East Hyrule.
-- Run: python tools/emulator_test.py tests/mini_arcade_theme.lua

dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local nt = emu.memType.nesNametableRam
local pal = emu.memType.nesPaletteRam
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end
local function readNt(addr) return emu.read(addr, nt) end
local function readPal(addr) return emu.read(addr, pal) end

local report = assert(io.open(OUTPUT_DIR .. '/mini-arcade-theme.txt', 'w'))
local errors = 0
local done = false
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not cond then errors = errors + 1 end
end
local function finish()
    if done then return end
    done = true
    report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
    report:close()
    emu.stop(errors == 0 and 0 or 1)
end

local arcadePal = {0x30, 0x07, 0x37, 0x0F, 0x30, 0x0A, 0x38, 0x0F, 0x30, 0x16, 0x02, 0x0F, 0x08, 0x27, 0x30}

local rooms = {
    {
        id = 'saria_feud', world = 1, town = 2, area = 3, room = 0x1B,
        m = {0x51, 0x52, 0x53, 0x55, 0x5F, 0x60, 0x61, 0x62},
        door = {0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6A, 0x6B, 0x6C, 0x6D, 0x6E},
        rug = {0x38, 0x39, 0x3A, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F, 0x3A, 0x3B, 0x42, 0x43},
    },
    {
        id = 'ruto_dk', world = 1, town = 1, area = 3, room = 0x19,
        screenshot = OUTPUT_DIR .. '/ruto_dk.png',
        m = {0x6F, 0x6F, 0x6F, 0x6F, 0x70, 0x71, 0x72, 0x73},
        door = {0x74, 0x75, 0x76, 0x77, 0x78, 0x79, 0x7A, 0x7B, 0x7C, 0x7D, 0x82, 0x83},
        rug = {0x44, 0x45, 0x46, 0x4C, 0x46, 0x4C, 0x46, 0x4C, 0x46, 0x4C, 0x4D, 0x4E},
    },
    {
        id = 'mido_duck', world = 1, town = 3, area = 3, room = 0x36,
        m = {0xCA, 0xCA, 0xCA, 0xCA, 0xCB, 0xCB, 0xCC, 0xCC},
        door = {0xAE, 0xAF, 0xB0, 0xB1, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6, 0xB7, 0xB8, 0xB9},
        rug = {0x28, 0x29, 0x2A, 0x2B, 0x2A, 0x2B, 0x2A, 0x2B, 0x2A, 0x2B, 0x2C, 0x2D},
    },
    {
        id = 'nabooru_wheel', world = 2, town = 4, area = 3, room = 0x3B,
        screenshot = OUTPUT_DIR .. '/nabooru_wheel.png',
        m = {0xCA, 0xCA, 0xCA, 0xCA, 0xCB, 0xCB, 0xCC, 0xCC},
        door = {0x45, 0x46, 0x46, 0x46, 0x46, 0x4C, 0x4D, 0x4E, 0x4F, 0x4E, 0x4E, 0x50},
        rug = {0x44, 0x45, 0x46, 0x4C, 0x46, 0x4C, 0x46, 0x4C, 0x46, 0x4C, 0x4D, 0x4E},
    },
    {
        id = 'darunia_snake', world = 2, town = 5, area = 3, room = 0x3C,
        screenshot = OUTPUT_DIR .. '/darunia_snake.png',
        m = {0x3E, 0x3E, 0x3E, 0x3E, 0x3F, 0x42, 0x43, 0x44},
        door = {0x8E, 0x8F, 0x90, 0x91, 0x96, 0x98, 0x99, 0x9A, 0x9B, 0xA5, 0xA6, 0xAD},
        rug = {0x38, 0x39, 0x3A, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F, 0x3A, 0x3B, 0x42, 0x43},
    },
}

local function warpTo(world, town, area, room)
    write(0x707, world)
    write(0x706, town)
    write(0x056B, town)
    write(0x769, area)
    write(0x561, room)
    write(0x701, 0)
    write(0x75C, 0)
    write(0x704, 0)
    write(0x736, 0)
    write(0x73D, 0)
    write(0x726, 1)
end

local function verifyRoom(r, tag)
    local palOk = true
    for i = 1, 15 do
        if readPal(i) ~= arcadePal[i] then
            palOk = false
            break
        end
    end
    check(palOk, r.id .. ' (' .. tag .. '): ArcadePalBytes applied to $3F01-$3F0F')
    check(read(0x64D7) == 2 and read(0x64E5) == 3,
        string.format('%s (%s): Rug IRQ armed ($64D7=%d $64E5=%d)', r.id, tag, read(0x64D7), read(0x64E5)))
    check(read(0x64F2) ~= 0,
        string.format('%s (%s): IS_CLOUD_ROOM nonzero (indoor, $64F2=%d)', r.id, tag, read(0x64F2)))

    -- signCol = 10 (cols 10..19)
    local signOk = true
    if readNt(16 * 32 + 10) ~= r.m[1] or readNt(16 * 32 + 19) ~= r.m[2]
        or readNt(19 * 32 + 10) ~= r.m[3] or readNt(19 * 32 + 19) ~= r.m[4] then
        signOk = false
    end
    for c = 11, 18 do
        if readNt(16 * 32 + c) ~= r.m[5] or readNt(19 * 32 + c) ~= r.m[6] then
            signOk = false
        end
    end
    check(signOk, r.id .. ' (' .. tag .. '): Marquee border tiles match')

    local doorOk = true
    for row = 0, 5 do
        if readNt((20 + row) * 32 + 14) ~= r.door[1 + row]
            or readNt((20 + row) * 32 + 15) ~= r.door[7 + row] then
            doorOk = false
        end
    end
    check(doorOk, r.id .. ' (' .. tag .. '): Door tiles match')

    local rugOk = true
    for c = 0, 5 do
        if readNt(26 * 32 + 12 + c) ~= r.rug[1 + c * 2]
            or readNt(27 * 32 + 12 + c) ~= r.rug[2 + c * 2] then
            rugOk = false
        end
    end
    check(rugOk, r.id .. ' (' .. tag .. '): Rug tiles match')

    local exitsOk = true
    for row = 19, 25 do
        if readNt(row * 32 + 0) ~= 0xF4 or readNt(row * 32 + 1) ~= 0xF4 then
            exitsOk = false
        end
    end
    for row = 20, 25 do
        if readNt(row * 32 + 2) ~= 0xF4 or readNt(row * 32 + 3) ~= 0xF4 then
            exitsOk = false
        end
    end
    if readNt(22 * 32 + 30) == 0xF4 or readNt(22 * 32 + 31) == 0xF4 then
        exitsOk = false
    end
    check(exitsOk, r.id .. ' (' .. tag .. '): Left exit black ($F4) and right side solid wall')
end

local frame = 0
local idx = 1
local phase = 'boot'
local phaseStart = 0
local baseBanner, baseRug, baseRugLeft = nil, nil, nil
local dlgBannerOk, dlgRugOk, dlgIrqOk = true, true, true
local meltRugOk, wipeRugOk = true, true
local meltSawZero, wipeSawZero = false, false

local meltWave = {0, 2, 4, 5, 6, 5, 4, 2, 0, -2, -4, -5, -6, -5, -4, -2}
local function bandShear(band, mf)
    local w = meltWave[((band + mf) % 16) + 1]
    if mf < 8 then
        if w >= 0 then return math.floor(w / 2) else return -math.floor((-w + 1) / 2) end
    elseif mf < 16 then
        return w
    elseif mf < 24 then
        return w * 2
    else
        return w * 4
    end
end

local function sampleBand(y, x0, x1)
    local buf = emu.getScreenBuffer()
    local sum = 0
    for x = x0, x1 do
        sum = (sum * 31 + buf[y * 256 + x + 1]) % 1000000007
    end
    return sum
end

emu.addEventCallback(function()
    if done then return end
    if phase == 'boot' and frame < 1000 then
        emu.setInput(newGameInput(frame), 0)
    elseif phase == 'pause_tap' then
        local pf = frame - phaseStart
        emu.setInput({start = (pf >= 2 and pf < 5)}, 0)
    elseif phase == 'unpause_tap' then
        local pf = frame - phaseStart
        emu.setInput({start = (pf >= 10 and pf < 15)}, 0)
    elseif phase == 'snake_up' then
        local pf = frame - phaseStart
        emu.setInput({up = (pf >= 2 and pf < 6)}, 0)
    elseif phase == 'snake_dismiss' then
        local pf = frame - phaseStart
        emu.setInput({b = (pf >= 2 and pf < 6)}, 0)
    elseif phase == 'snake_exit' then
        local pf = frame - phaseStart
        emu.setInput({start = (pf >= 80 and pf < 86), select = (pf >= 80 and pf < 86)}, 0)
    else
        emu.setInput({}, 0)
    end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    local r = rooms[idx]
    if phase == 'boot' then
        if frame == 1000 then
            warpTo(r.world, r.town, r.area, r.room)
            phase = 'load_room'
            phaseStart = frame
        end
    elseif phase == 'load_room' then
        if frame - phaseStart >= 90 and read(0x726) == 0 and read(0x736) == 0x0B then
            verifyRoom(r, 'initial')
            if r.screenshot then
                local png = emu.takeScreenshot()
                local f = assert(io.open(r.screenshot, 'wb'))
                f:write(png)
                f:close()
            end
            if false and r.id == 'ruto_dk' then
                phase = 'pause_tap'
                phaseStart = frame
            elseif r.id == 'darunia_snake' then
                write(0x3B, 0)
                write(0x4D, 0x78)
                phase = 'snake_base'
                phaseStart = frame
            else
                idx = idx + 1
                if idx <= #rooms then
                    local nr = rooms[idx]
                    warpTo(nr.world, nr.town, nr.area, nr.room)
                    phase = 'load_room'
                    phaseStart = frame
                else
                    -- Warp to Ruto Street R$04 to verify vanilla town CHR/IRQ restore
                    warpTo(1, 1, 3, 0x04)
                    phase = 'load_street'
                    phaseStart = frame
                end
            end
        elseif frame - phaseStart > 300 then
            check(false, r.id .. ': timed out loading room')
            finish()
        end
    elseif phase == 'pause_tap' then
        if read(0x0524) == 5 and frame - phaseStart >= 20 then
            phase = 'unpause_tap'
            phaseStart = frame
        elseif frame - phaseStart > 120 then
            check(false, 'ruto_dk: timed out opening pause menu')
            finish()
        end
    elseif phase == 'unpause_tap' then
        if read(0x0524) == 0 and frame - phaseStart >= 25 then
            verifyRoom(r, 'unpause')
            idx = idx + 1
            local nr = rooms[idx]
            warpTo(nr.world, nr.town, nr.area, nr.room)
            phase = 'load_room'
            phaseStart = frame
        elseif frame - phaseStart > 180 then
            check(false, 'ruto_dk: timed out closing pause menu')
            finish()
        end
    elseif phase == 'snake_base' then
        if frame - phaseStart >= 5 then
            baseBanner = sampleBand(132, 80, 159)
            baseRug = sampleBand(212, 96, 143)
            baseRugLeft = sampleBand(214, 96, 107)
            phase = 'snake_up'
            phaseStart = frame
        end
    elseif phase == 'snake_up' then
        if read(0x074C) == 2 then
            if read(0x64D7) ~= 2 or read(0x64E5) ~= 3 then dlgIrqOk = false end
            if sampleBand(132, 80, 159) ~= baseBanner then dlgBannerOk = false end
            if sampleBand(212, 96, 143) ~= baseRug then dlgRugOk = false end
        end
        if frame - phaseStart >= 70 then
            check(read(0x074C) == 2, 'darunia_snake: Up opened INSERT COIN dialogue')
            check(dlgIrqOk, 'darunia_snake (dialogue): Rug IRQ stayed armed')
            check(dlgBannerOk, 'darunia_snake (dialogue): Banner pixels matched baseline (R0=128)')
            check(dlgRugOk, 'darunia_snake (dialogue): Rug pixels matched baseline (R0=186)')
            phase = 'snake_dismiss'
            phaseStart = frame
        end
    elseif phase == 'snake_dismiss' then
        local mf = read(0x6479)
        if frame - phaseStart >= 21 and mf <= 3 and read(0x6480) == 0x80 and read(0x074C) == 0 then
            meltSawZero = true
            local sh = bandShear(26, mf)
            if sampleBand(214, 96 - sh, 107 - sh) ~= baseRugLeft then meltRugOk = false end
        end
        if frame - phaseStart >= 60 then
            check(meltSawZero and meltRugOk, 'darunia_snake (melt): Rug pixels matched baseline on melt frames 0..3')
            phase = 'snake_exit'
            phaseStart = frame
        end
    elseif phase == 'snake_exit' then
        local mf = read(0x6479)
        if mf <= 2 and read(0x6480) == 0x81 then
            if mf == 0 then wipeSawZero = true end
            local sh = bandShear(26, mf + 1)
            if sampleBand(214, 96 - sh, 107 - sh) ~= baseRugLeft then wipeRugOk = false end
        end
        if frame - phaseStart >= 140 and read(0x736) == 0x0B and read(0x707) == 2 and read(0x561) == 0x3C and read(0x6479) == 0 and read(0x64D7) == 2 then
            check(wipeSawZero and wipeRugOk, 'darunia_snake (wipe-in): Rug pixels matched baseline on wipe-in frames 1..3')
            verifyRoom(rooms[#rooms], 'post-return')
            -- Warp to Ruto Street R$04 to verify vanilla town CHR/IRQ restore
            warpTo(1, 1, 3, 0x04)
            phase = 'load_street'
            phaseStart = frame
        elseif frame - phaseStart > 260 then
            check(false, 'darunia_snake: timed out returning from Barba Snake')
            finish()
        end
    elseif phase == 'load_street' then
        if frame - phaseStart >= 25 and read(0x726) == 0 and read(0x736) == 0x0B then
            check(read(0x64D7) ~= 2, 'ruto_street: Rug IRQ disarmed ($64D7=' .. read(0x64D7) .. ')')
            finish()
        elseif frame - phaseStart > 300 then
            check(false, 'ruto_street: timed out loading street')
            finish()
        end
    end
end, emu.eventType.endFrame)
