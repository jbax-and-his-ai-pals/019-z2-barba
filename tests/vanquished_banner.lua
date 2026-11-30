-- Vanquished banner regression: Thunderbird name fix, P6 "LINK EVICTED", random words, and centering.
dofile(TEST_DIR..'/newgame.lua')
local mem = emu.memType.nesMemory
local ppu = emu.memType.nesPpuMemory
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end
local function readFile(path)
    local f = assert(io.open(path, 'rb'))
    local d = f:read('*a')
    f:close()
    return d
end

local digest = assert(readFile(OUTPUT_DIR..'/build-report.json'):match('"output_sha256"%s*:%s*"(%x+)"'))
local pack = OUTPUT_DIR..'/test-pack/'..digest:sub(1,12)..'/bosses/'

local TILE_TO_CHAR = {
    [0x80] = ' ',
    [0xAD] = 'A', [0xAF] = 'B', [0xB1] = 'C', [0xB3] = 'D', [0xB5] = 'E',
    [0xB7] = 'G', [0xB9] = 'H', [0xBB] = 'I', [0xBD] = 'K', [0xBF] = 'L',
    [0xC1] = 'M', [0xC3] = 'N', [0xC5] = 'O', [0xC7] = 'Q', [0xC9] = 'R',
    [0xCB] = 'S', [0xCD] = 'T', [0xCF] = 'U', [0xD1] = 'V',
    [0xD8] = 'F', [0xDA] = 'J', [0xDC] = 'P', [0xDE] = 'W',
    [0xE0] = 'X', [0xE2] = 'Y', [0xE4] = 'Z',
}

local VALID_WORDS = {
    VANQUISHED = true, FELLED = true, SLAIN = true, DEFEATED = true,
    DESTROYED = true, BANISHED = true, TOPPLED = true, CRUSHED = true,
}

local cases = {
    {name='thunderbird', id=0x22, target=375, boss='THUNDERBIRD'},
    {name='lava-link',   id=0x21, target=400, boss='LINK', exact='LINK EVICTED'},
    {name='horsehead',   id=0x20, target=390, boss='HORSEHEAD'},
}

local out = assert(io.open(OUTPUT_DIR..'/vanquished_banner.txt', 'w'))
local idx, age, errors = 0, 0, 0
local pending = true
local sawBanner, sawRelease, hpDropped = false, false, false

local function check(ok, msg)
    out:write((ok and 'PASS ' or 'FAIL ')..msg..'\n')
    if not ok then errors = errors + 1 end
end

local function findBossSlot(id)
    for slot = 0, 5 do
        if r(0xB6 + slot) == 1 and r(0xA1 + slot) == id then
            return slot
        end
    end
    return nil
end

local function decodeBanner()
    local borderOk = (emu.read(0x2422, ppu) == 0xD3) and (emu.read(0x243D, ppu) == 0xD3)
        and (emu.read(0x2442, ppu) == 0xD3) and (emu.read(0x245D, ppu) == 0xD3)
    local chars = {}
    local halvesOk = true
    for col = 3, 28 do
        local top = emu.read(0x2420 + col, ppu)
        local bot = emu.read(0x2440 + col, ppu)
        local ch = TILE_TO_CHAR[top]
        if not ch then
            halvesOk = false
            chars[#chars + 1] = '?'
        else
            if top == 0x80 then
                if bot ~= 0x80 then halvesOk = false end
            else
                if bot ~= top + 1 then halvesOk = false end
            end
            chars[#chars + 1] = ch
        end
    end
    local raw = table.concat(chars)
    local lpad = #(raw:match('^( *)') or '')
    local trimmed = raw:match('^ *(.-) *$')
    return borderOk, halvesOk, trimmed, lpad
end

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
    age, sawBanner, sawRelease, hpDropped = 0, false, false, false
end, emu.callbackType.exec, 0xC07B)

emu.addEventCallback(function()
    local c = cases[idx]
    if not c then return end
    local x = r(0x3B)*256 + r(0x4D)
    local buttons = {
        right = x < c.target,
        left = x > c.target + 16,
        a = age > 80 and age % 35 < 15,
        b = age > 40 and age % 8 < 3,
    }
    local slot = findBossSlot(c.id)
    local castThunder = false
    if slot then
        local bx = r(0x3C + slot)*256 + r(0x4E + slot)
        local dx = bx - x
        buttons.left = dx < -24
        buttons.right = dx > 24
        if c.name == 'thunderbird' and r(0x504 + slot) == 0 and r(0x76F) == 0 and age % 60 == 0 then
            castThunder = true
        end
    end
    buttons.select = castThunder
    emu.setInput(buttons, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    local c = cases[idx]
    if not c then return end
    age = age + 1

    local slot = findBossSlot(c.id)
    if slot then
        local ready = true
        if c.name == 'thunderbird' and r(0x504 + slot) ~= 0 then ready = false end
        if c.name == 'lava-link' and r(0xAF + slot) < 0x80 then ready = false end
        if ready then
            if c.name == 'thunderbird' and r(0x76F) == 0 and age % 60 == 59 then
                w(0x749, 7)
                w(0x74A, 0)
                w(0x773, 255)
            end
            if r(0xC2 + slot) > 1 then
                w(0xC2 + slot, 1)
            end
        end
    end

    local state = r(0x6742)
    if state >= 2 and state <= 4 and not sawBanner then
        sawBanner = true
        local borderOk, halvesOk, text, lpad = decodeBanner()
        check(borderOk, c.name..' border tiles intact at cols 2 & 29')
        check(halvesOk, c.name..' top/bottom glyph halves match')
        if c.exact then
            check(text == c.exact, c.name..' banner text == "'..c.exact..'" (got "'..text..'")')
        else
            local b, word = text:match('^(%S+) (%S+)$')
            check(b == c.boss and VALID_WORDS[word] == true,
                c.name..' banner text valid (got "'..text..'")')
        end
        local expectedPad = math.floor((26 - #text) / 2)
        check(lpad == expectedPad, c.name..' centered (lpad='..lpad..', expected='..expectedPad..')')
    elseif sawBanner and state == 0 and not sawRelease then
        sawRelease = true
    end

    if (sawBanner and sawRelease) or age >= 1600 then
        check(sawBanner, c.name..' vanquished banner appeared')
        check(sawRelease, c.name..' vanquished banner released cleanly')
        pending = true
    end
end, emu.eventType.endFrame)
