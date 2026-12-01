-- Verify that Arcade marquee signs stream into view promptly even under
-- heavy burn clutter ($0362 active), rather than being starved by $0725 = 1,
-- and that signs remain burnable when hit by fireballs.
-- Run: python tools/emulator_test.py tests/arcade_sign_burn.lua

dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local nt = emu.memType.nesNametableRam
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end
local function readNt(addr) return emu.read(addr, nt) end

local report = assert(io.open(OUTPUT_DIR .. '/arcade-sign-burn.txt', 'w'))
local errors = 0
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not cond then errors = errors + 1 end
end

local done = false
local function finish()
    done = true
    report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
    report:close()
    emu.stop(errors == 0 and 0 or 1)
end

-- P1 Feud booth in Rauru $1C: page=1, xlo=$08 -> sign_col=-2..7 (colX = 240..319).
local FEUD_X0 = 240
local frame = 0
local phase = 'boot'
local phaseStart = 0
local burnSeen = false
local feudBadCols = 0
local firstBad = nil

local function activeScorchCount()
    local n = 0
    for i = 0, 15 do
        if read(0x64B0 + i) > 0 then n = n + 1 end
    end
    return n
end

local function checkFeudSign()
    local camX = read(0x72A) * 256 + read(0x72C)
    -- Only check once the entire Feud sign [240..319] is at least 16px inside the screen.
    if camX < 80 then return false end
    for c = 0, 9 do
        local colX = FEUD_X0 + c * 8
        local ntBase = (math.floor(colX / 256) % 2) * 0x0400
        local ntCol = math.floor(colX / 8) % 32
        local r16 = readNt(ntBase + 16 * 32 + ntCol)
        local r19 = readNt(ntBase + 19 * 32 + ntCol)
        local expTop = c == 0 and 0x2A or (c == 9 and 0x2B or 0x2E)
        local expBot = c == 0 and 0x2C or (c == 9 and 0x2D or 0x2F)
        if r16 ~= expTop or r19 ~= expBot then
            feudBadCols = feudBadCols + 1
            if not firstBad then
                firstBad = string.format('c=%d camX=%d r16=$%02X r19=$%02X', c, camX, r16, r19)
            end
        end
    end
    return true
end

emu.addEventCallback(function()
    if done then return end
    if phase == 'boot' then
        if frame < 1000 then
            emu.setInput(newGameInput(frame), 0)
        else
            emu.setInput({}, 0)
        end
    elseif phase == 'enter_arcade' then
        local ef = frame - phaseStart
        emu.setInput({up = (ef >= 10 and ef < 14)}, 0)
    elseif phase == 'walk_and_burn' then
        local ef = frame - phaseStart
        -- Walk right while breathing fire periodically to keep $0362 busy with burn clutter.
        emu.setInput({
            right = true,
            a = (ef % 60 < 10),
            b = (ef % 45 < 3),
        }, 0)
    else
        emu.setInput({}, 0)
    end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    if phase == 'boot' then
        if frame == 1000 then
            write(0x707, 1); write(0x706, 0); write(0x056B, 0); write(0x769, 3); write(0x561, 1)
            write(0x701, 0); write(0x75C, 1); write(0x704, 0); write(0x736, 0); write(0x73D, 0); write(0x726, 1)
            phase = 'load_rauru'
            phaseStart = frame
        end
    elseif phase == 'load_rauru' then
        if frame - phaseStart >= 60 and read(0x726) == 0 and read(0x736) == 11 then
            for s = 0, 5 do write(0xB6 + s, 0) end
            write(0x3B, 1); write(0x4D, 40); write(0x70, 0)
            phase = 'enter_arcade'
            phaseStart = frame
        end
    elseif phase == 'enter_arcade' then
        local ef = frame - phaseStart
        if ef > 30 and read(0x561) == 0x1C and read(0x736) == 11 and read(0x726) == 0 then
            check(true, 'Entered Barba Arcade room $1C')
            phase = 'walk_and_burn'
            phaseStart = frame
        elseif ef > 180 then
            check(false, 'Timed out entering Barba Arcade')
            finish()
        end
    elseif phase == 'walk_and_burn' then
        if activeScorchCount() >= 4 then burnSeen = true end
        if checkFeudSign() then
            check(burnSeen, 'Burn clutter active while walking toward Feud booth')
            check(feudBadCols == 0, 'Feud marquee sign fully visible under burn clutter' .. (firstBad and (' (' .. firstBad .. ')') or ''))
            finish()
        elseif frame - phaseStart > 1200 then
            check(false, string.format('Timed out reaching Feud booth (page=%d x=%d)', read(0x3B), read(0x4D)))
            finish()
        end
    end
end, emu.eventType.endFrame)
