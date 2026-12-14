-- Cross-game cosmetic trophies & Gear Bar test:
-- Ships HAT (Waldo -> DECOY) and MASK (F13 -> AXE). The remaining archived/removed gear
-- (HELM/MM2 BLADE, TIE/DK, BELT/MTPO HEAVY) stays unavailable even when legacy trophy
-- bytes ($63B3/$63B7/$63BA) are set. Verifies Select -> Gear Bar focus, Right moving from
-- HAT -> MASK and wrapping back to HAT (skipping cut slots), equipping MASK ($82), A toggle
-- off on HAT, no $79/$7B/$7D OAM even on legacy saves, and BLADE blocked.
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local ppu = emu.memType.nesPpuMemory
local function read(a) return emu.read(a, mem) end
local function readPpu(a) return emu.read(a, ppu) end
local function write(a, v) emu.write(a, v, mem) end
local function hatBadgeTile()
    local nt = 0x2000 + ((read(0x0746) & 1) * 0x400)
    for c = 0, 31 do
        if readPpu(nt + 20 * 32 + c) == 0xF8 then return 0xF8 end
    end
    return 0xF4
end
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
        if dt >= 10 and dt < 13 then currentInput = {right = true} end -- HAT (1) -> MASK (2)
        if dt == 18 then
            check(read(0x6699) == 2, string.format('Right advances HAT -> MASK (SPELL_GEAR_SEL=%d)', read(0x6699)))
        end
        if dt >= 20 and dt < 23 then currentInput = {right = true} end -- skip cut HELM/TIE/BELT, wrap to HAT (1)
        if dt == 28 then
            check(read(0x6699) == 1, string.format('Right skips cut HELM/TIE/BELT and wraps to HAT (SPELL_GEAR_SEL=%d)', read(0x6699)))
        end
        if dt >= 30 and dt < 33 then currentInput = {right = true} end -- focus MASK (2) again
        if dt >= 35 and dt < 38 then currentInput = {a = true} end     -- equip MASK
        if dt == 42 then
            check((read(0x648F) & 0x83) == 0x82, string.format('A on MASK equips Hockey Mask (BARBA_GEAR=$%02X)', read(0x648F)))
        end
        if dt >= 44 and dt < 47 then currentInput = {left = true} end  -- back to HAT (1)
        if dt >= 49 and dt < 52 then currentInput = {a = true} end     -- equip HAT again for unequip_hat phase
        if dt >= 54 and dt < 57 then currentInput = {start = true} end -- close menu
        if dt == 90 then
            local g = read(0x648F)
            check(read(0x0524) == 0, 'menu closed cleanly')
            check(g == 0x81, string.format('BARBA_GEAR=$%02X has HAT equipped ($81)', g))
            check(findGearOam(0x7B) == nil and findGearOam(0x79) == nil and findGearOam(0x7D) == nil,
                'No cut HELM ($79), TIE ($7B), or BELT ($7D) sprites')
            writeFile('gear-hat-only.png', emu.takeScreenshot())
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
        if dt == 6 then
            check(hatBadgeTile() == 0xF8, string.format('HAT heart badge ($F8) visible before toggle (got $%02X)', hatBadgeTile()))
        end
        if dt >= 8 and dt < 11 then currentInput = {a = true} end -- unequip HAT
        if dt == 14 then
            check(hatBadgeTile() == 0xF4, string.format('HAT heart badge cleared ($F4) after unequip (got $%02X)', hatBadgeTile()))
        end
        if dt >= 16 and dt < 19 then currentInput = {a = true} end -- re-equip HAT
        if dt == 22 then
            check(hatBadgeTile() == 0xF8, string.format('HAT heart badge restored ($F8) after re-equip (got $%02X)', hatBadgeTile()))
        end
        if dt >= 24 and dt < 27 then currentInput = {a = true} end -- unequip HAT again
        if dt == 30 then
            check(hatBadgeTile() == 0xF4, string.format('HAT heart badge cleared ($F4) again (got $%02X)', hatBadgeTile()))
        end
        if dt >= 32 and dt < 35 then currentInput = {start = true} end -- close menu
        if dt == 66 then
            local g = read(0x648F)
            check(g == 0x80, string.format('A on equipped HAT removes it (BARBA_GEAR=$%02X)', g))
            write(0x648F, 0xB3) -- simulate legacy save with Mega Helmet + Tie + Belt set
            phase = 'legacy_tie_check'
            phaseStart = frame
        end
    elseif phase == 'legacy_tie_check' then
        local dt = frame - phaseStart
        if dt == 4 then
            check(findGearOam(0x79) == nil and findGearOam(0x7B) == nil and findGearOam(0x7D) == nil,
                'Legacy BARBA_GEAR=$B3 does not draw Mega Helmet ($79), Red Necktie ($7B), or Championship Belt ($7D)')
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
