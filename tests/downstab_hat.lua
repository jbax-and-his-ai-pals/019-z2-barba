-- Waldo hat on the downstab head (pose $51). DownstabHat8 remaps the turned
-- head's crown/eye tiles ($4B/$4D -> $39/$3B), adds the floppy cone tip ($3D)
-- 16px above the crown with the crown's attributes, and asks the next VBlank
-- for R2 bank 254. Checks, from real jumps + Down in the opening palace:
--   * every downstab frame with the hat gets the remap and the tip;
--   * PPU $1380-$13DF shows bank 254 exactly on the frames whose OAM carries
--     the remapped head (never a frame early or late);
--   * with the hat unequipped, downstab keeps the native tiles and bank 155.
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local ppu = emu.memType.nesPpuMemory
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end

local report = assert(io.open(OUTPUT_DIR .. '/downstab-hat.txt', 'w'))
local errors, stopped = 0, false
local function check(cond, msg)
    if stopped then return end
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    report:flush()
    if not cond then errors = errors + 1 end
end
local function finish()
    if stopped then return end
    report:write('RESULT ' .. (errors == 0 and 'PASS' or 'FAIL') .. '\n')
    report:close()
    stopped = true
    stopScenario(errors == 0 and 0 or 1)
end

local SLOTS = {0x00, 0x04, 0x08, 0x0C, 0x10, 0x28, 0x38, 0x3C, 0x4C, 0xC4}
local function headTiles()
    local t = {}
    for _, s in ipairs(SLOTS) do
        if r(0x6500 + s) < 0xF0 then t[r(0x6501 + s)] = s end
    end
    return t
end
local function findTip()
    for s = 0x20, 0xFC, 4 do
        if r(0x6501 + s) == 0x3D and r(0x6500 + s) < 0xF0 then return s end
    end
end
local function ppuWindow()
    local b = {}
    for a = 0x1380, 0x13DF do b[#b + 1] = emu.read(a, ppu) end
    return table.concat(b, ',')
end

local frame, phase, phaseStart = 0, 'boot', 0
local input = {}
local base155
local prevHad = false
local stats = {hat = {down = 0, remap = 0, tip = 0, tipok = 0, sync = 0, desync = 0, b254 = 0},
               off = {down = 0, remap = 0, b254 = 0}}
local shot = false

emu.addEventCallback(function()
    if phase == 'boot' then emu.setInput(newGameInput(frame), 0) else emu.setInput(input, 0) end
end, emu.eventType.inputPolled)

local function jumpInput(dt)
    local t = dt % 70
    return {a = t < 12, down = t >= 10 and t < 60}
end

emu.addEventCallback(function()
    if stopped then return end
    frame = frame + 1
    if phase == 'boot' then
        if frame >= 900 and r(0x0736) == 0x0B and r(0x0524) == 0 then
            w(0x648B, 0x57)                 -- Waldo hat won
            w(0x648F, 0x81)                 -- explicitly equipped (head = 1)
            w(0x0796, r(0x0796) | 0x10)     -- downward thrust technique
            phase, phaseStart = 'settle', frame
        elseif frame > 1600 then
            check(false, 'reached side-view play'); finish()
        end
        return
    end
    local dt = frame - phaseStart
    local window = ppuWindow()
    local is254 = base155 ~= nil and window ~= base155
    local tiles = headTiles()
    local down = r(0x05FA) == 0x51
    local had = tiles[0x39] ~= nil or tiles[0x3B] ~= nil

    if phase == 'settle' then
        input = {}
        if dt == 30 then
            base155 = window
            check(not down and not had, 'standing with hat: no downstab remap')
            phase, phaseStart = 'hat', frame
        end
    elseif phase == 'hat' then
        input = jumpInput(dt)
        local s = stats.hat
        if is254 then s.b254 = s.b254 + 1; win254 = window end
        if is254 == prevHad then s.sync = s.sync + 1 else s.desync = s.desync + 1 end
        if down then
            s.down = s.down + 1
            if had and tiles[0x4B] == nil and tiles[0x4D] == nil then s.remap = s.remap + 1 end
            local tip = findTip()
            local crown = tiles[0x39]
            if tip and crown then
                s.tip = s.tip + 1
                if r(0x6500 + tip) == r(0x6500 + crown) - 16 and r(0x6503 + tip) == r(0x6503 + crown)
                        and r(0x6502 + tip) == r(0x6502 + crown) then
                    s.tipok = s.tipok + 1
                elseif not s.logged then
                    s.logged = true
                    report:write(string.format('INFO tip slot %02X y=%02X x=%02X a=%02X; crown slot %02X y=%02X x=%02X a=%02X\n',
                        tip, r(0x6500 + tip), r(0x6503 + tip), r(0x6502 + tip),
                        crown, r(0x6500 + crown), r(0x6503 + crown), r(0x6502 + crown)))
                end
                streak = (streak or 0) + 1
                if not shot and streak == 8 then
                    shot = true
                    screenshot('downstab-hat')
                end
            end
        end
        if not down then streak = 0 end
        if dt >= 360 then
            check(s.down >= 20, 'hat: performed downstabs (' .. s.down .. ' frames)')
            check(s.remap == s.down, 'hat: every downstab frame remaps crown/eye to $39/$3B (' .. s.remap .. '/' .. s.down .. ')')
            check(s.tip == s.down, 'hat: cone tip $3D drawn on every downstab frame (' .. s.tip .. '/' .. s.down .. ')')
            check(s.tipok == s.tip, 'hat: tip sits 16px above the crown with its X and attributes (' .. s.tipok .. '/' .. s.tip .. ')')
            check(s.b254 > 0, 'hat: R2 bank 254 mapped during downstab (' .. s.b254 .. ' frames)')
            check(s.desync == 0, 'hat: bank 254 mapped exactly with the remapped OAM (' .. s.desync .. ' mismatched frames)')
            w(0x648F, 0x80)                 -- explicitly unequip the hat
            phase, phaseStart = 'off', frame
        end
    elseif phase == 'off' then
        input = jumpInput(dt)
        local s = stats.off
        if dt > 2 then
            if win254 and window == win254 then s.b254 = s.b254 + 1 end
            if down then
                s.down = s.down + 1
                if had or findTip() then s.remap = s.remap + 1 end
            end
        end
        if dt >= 300 then
            check(s.down >= 20, 'no hat: performed downstabs (' .. s.down .. ' frames)')
            check(s.remap == 0, 'no hat: downstab keeps native head tiles and no tip')
            check(s.b254 == 0, 'no hat: bank 254 never mapped')
            finish()
        end
    end
    prevHad = had
end, emu.eventType.endFrame)
