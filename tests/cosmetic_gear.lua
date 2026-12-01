-- Cross-game cosmetic trophies & Gear Bar test (2.0 subgame set):
-- 2.0 ships HAT (Waldo -> DECOY) and TIE (DK -> BARREL). The cut subgames' gear
-- (MASK/F13 AXE, HELM/MM2 BLADE, BELT/MTPO HEAVY) is inactive in
-- ArcadeSpellActiveTbl, so their slots and spells must stay unavailable even when
-- the legacy trophy bytes are set. Verifies Select -> Gear Bar focus, cursor
-- skipping of cut gear, A toggles, the $7B necktie sprite, and HAT unequip.
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end
local function writeFile(name, data)
    local f = assert(io.open(OUTPUT_DIR .. '/' .. name, 'wb'))
    f:write(data)
    f:close()
end

local frame = 0
local phase = 'boot'
local phaseStart = 0
local currentInput = {}
local report = assert(io.open(OUTPUT_DIR .. '/cosmetic-gear.txt', 'w'))
local errors = 0
local stopped = false
local function check(cond, msg)
    if stopped then return end
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    report:flush()
    if not cond then errors = errors + 1 end
end
local function finish(code)
    if stopped then return end
    stopped = true
    report:write('RESULT ' .. (code == 0 and 'PASS' or 'FAIL') .. '\n')
    report:close()
    emu.stop(code)
end

local function findGearOam(tile)
    for i = 0x20, 0xFC, 4 do
        if read(0x6500 + i + 1) == tile and read(0x6500 + i) < 0xF0 then
            return read(0x6500 + i), read(0x6500 + i + 2), read(0x6500 + i + 3)
        end
    end
    return nil
end

emu.addEventCallback(function()
    if phase == 'boot' then
        emu.setInput(newGameInput(frame), 0)
    else
        emu.setInput(currentInput, 0)
    end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if stopped then return end
    frame = frame + 1
    currentInput = {}
    if phase == 'boot' then
        if frame >= 900 and read(0x0736) == 0x0B and read(0x0524) == 0 then
            -- Unlock all trophies, including the cut subgames' legacy bytes
            write(0x648B, 0x57) -- Waldo Hat / DECOY
            write(0x63B1, 1)    -- F13 Hockey Mask / AXE
            write(0x63B3, 1)    -- DK Red Necktie / BARREL
            write(0x63B7, 1)    -- MM2 Mega Helmet / BLADE
            write(0x63BA, 1)    -- MTPO Champ Belt / HEAVY
            write(0x0773, 0x80)
            write(0x0778, 8)
            write(0x0749, 8)    -- select DECOY
            phase = 'open1'
            phaseStart = frame
        elseif frame > 1600 then
            check(false, 'reached side-view play')
            finish(1)
        end
    elseif phase == 'open1' then
        local dt = frame - phaseStart
        if dt >= 4 and dt < 7 then currentInput = {start = true} end
        if dt == 32 then
            check(read(0x0524) == 5, 'menu opened to input state')
            writeFile('gear-menu-open.png', emu.takeScreenshot())
            phase = 'equip_tie'
            phaseStart = frame
        end
    elseif phase == 'equip_tie' then
        local dt = frame - phaseStart
        if dt >= 2 and dt < 5 then currentInput = {select = true} end -- focus Gear
        if dt == 8 then
            check(read(0x6699) == 1, string.format('Gear focus starts on HAT (SPELL_GEAR_SEL=%d)', read(0x6699)))
        end
        if dt >= 10 and dt < 13 then currentInput = {right = true} end -- next owned slot
        if dt == 18 then
            check(read(0x6699) == 4, string.format('Right skips cut MASK/HELM to TIE (SPELL_GEAR_SEL=%d)', read(0x6699)))
        end
        if dt >= 20 and dt < 23 then currentInput = {a = true} end -- toggle TIE on
        if dt >= 28 and dt < 31 then currentInput = {right = true} end -- wraps past cut BELT
        if dt == 36 then
            check(read(0x6699) == 1, string.format('Right skips cut BELT and wraps to HAT (SPELL_GEAR_SEL=%d)', read(0x6699)))
        end
        if dt >= 40 and dt < 43 then currentInput = {start = true} end -- close menu
        if dt == 76 then
            local g = read(0x648F)
            check(read(0x0524) == 0, 'menu closed after toggling the Red Necktie')
            check(g == 0x91, string.format('BARBA_GEAR=$%02X has HAT+TIE ($91)', g))
            check(findGearOam(0x7B) ~= nil, 'Red Necktie ($7B) drawn in OAM')
            check(findGearOam(0x79) == nil and findGearOam(0x7D) == nil, 'No cut HELM crest ($79) or BELT ($7D) sprites')
            writeFile('gear-hat-tie.png', emu.takeScreenshot())
            phase = 'open2'
            phaseStart = frame
        end
    elseif phase == 'open2' then
        local dt = frame - phaseStart
        if dt >= 4 and dt < 7 then currentInput = {start = true} end
        if dt == 32 then
            phase = 'unequip_hat'
            phaseStart = frame
        end
    elseif phase == 'unequip_hat' then
        local dt = frame - phaseStart
        if dt >= 2 and dt < 5 then currentInput = {select = true} end -- focus HAT
        if dt >= 8 and dt < 11 then currentInput = {a = true} end -- unequip HAT
        if dt >= 16 and dt < 19 then currentInput = {start = true} end -- close menu
        if dt == 50 then
            local g = read(0x648F)
            check(g == 0x90, string.format('A on equipped HAT removes it, TIE stays (BARBA_GEAR=$%02X)', g))
            check(findGearOam(0x7B) ~= nil, 'Red Necktie still drawn without the hat')
            write(0x0749, 14) -- legacy BLADE selection
            phase = 'cast_blade'
            phaseStart = frame
        end
    elseif phase == 'cast_blade' then
        local dt = frame - phaseStart
        if dt >= 2 and dt < 5 then currentInput = {select = true} end -- try to cast BLADE
        if dt == 12 then
            check((read(0x6680) & 0x40) == 0, 'Cut BLADE spell does not cast')
            finish(errors == 0 and 0 or 1)
        end
    end
end, emu.eventType.endFrame)
