-- End-to-end Barba's Arcade win-to-unlock & Phase 3 discovery/transition verification in build/barba.nes:
--   1. Verifies RA Telemetry Header ($6800-$6802), ACTIVE_GAME_ID=0, and initial discovery ($6806=$01, $6807=$00).
--   2. Verifies undiscovered Booth 2 (feud) in Rauru's Arcade ($1C) shows "OUT OF ORDER!" and does not launch.
--   3. Visits all 4 remaining active Hyrule discovery spots and verifies full discovery bitmask ($6806=$AD, $6807=$00).
--   4. Tests the in-portal Start+Select negative case for feud, dk, duck and wheel (silent clean return:
--      $074C==0, $DE==0, $6804==0, $4015==0, reward flag still 0).
--   5. Enters all 5 active booths in Barba's Arcade, triggers each patched win hook, asserts >=25f melt-out,
--      verifies ACTIVE_GAME_ID (1/3/4/6/8 -> 0) and RA_LAST_WIN_GAME ($6804 == gameId), unlocks all rewards,
--      and verifies the Arcade pause: player card header, the spells view (all 5 spells with the game
--      that gave each), Select back to the card, and Start closing it.
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end
local ppu = emu.memType.nesPpuMemory

-- Tile at pause-box row/col (same origin math as BoxOrigin2).
local function readBoxTile(row, col)
    local sum = read(0x72C) + 0x28
    local carry = (sum >= 256) and 1 or 0
    local absCol = ((sum & 0xF0) >> 3) + col
    local ntBase = (((read(0x72A) + carry) & 1) == 0) and 0x2000 or 0x2400
    if absCol >= 32 then
        absCol = absCol - 32
        ntBase = (ntBase == 0x2000) and 0x2400 or 0x2000
    end
    return emu.read(ntBase + (6 + row) * 32 + absCol, ppu)
end
-- Arcade text tiles: 0-9 $D0.., A-Z $DA.., ' $35, ! $36, space $F4.
local function boxText(row, col, len)
    local out = {}
    for i = 0, len - 1 do
        local t = readBoxTile(row, col + i)
        if t >= 0xD0 and t <= 0xD9 then out[#out + 1] = string.char(t - 0xD0 + 48)
        elseif t >= 0xDA and t <= 0xF3 then out[#out + 1] = string.char(t - 0xDA + 65)
        elseif t == 0x35 then out[#out + 1] = "'"
        elseif t == 0x36 then out[#out + 1] = '!'
        elseif t == 0x34 then out[#out + 1] = '?'
        elseif t == 0xF4 then out[#out + 1] = ' '
        else out[#out + 1] = '#' end
    end
    return table.concat(out)
end
local spellRows = {
    {name='DECOY ', game="FROM THERE'S BARBA!"},
    {name='AXE   ', game='FROM FRIDAY THE 13TH'},
    {name='DOUBLE', game="FROM BARBA'S BEEF"},
    {name='BARREL', game='FROM BARBA KONG'},
    {name='STAR  ', game='FROM SUPER BARBA BROS'},
    {name='LOCK  ', game="FROM BARBA'S HUNT"},
    {name='LUCKY ', game='FROM WHEEL OF BARBA'},
}

local booths = {
    {id='waldo', slot=0, gameId=1, room=0x1C, page=0, x=0x80, nmi=0xF8FB, rewardAddr=0x648B, expected=0x57, winPc=0xF941, bankR6=16},
    {id='feud',  slot=2, gameId=3, room=0x1C, page=2, x=0x80, nmi=0xCA5E, rewardAddr=0x63B2, expected=0x01, winPc=0xA964, bankR6=0, bankR7=1},
    {id='dk',    slot=3, gameId=4, room=0x1C, page=3, x=0x80, nmi=0x7840, rewardAddr=0x63B3, expected=0x01, winPc=0xC8B3},
    {id='duck',  slot=5, gameId=6, room=0x1D, page=0, x=0x80, nmi=0x7840, rewardAddr=0x63B5, expected=0x01, winPc=0xD39B},
    {id='smb',   slot=4, gameId=5, room=0x1D, page=1, x=0x80, nmi=0x7800, rewardAddr=0x63B4, expected=0x01, winPc=0x8487, bankR6=28},
    {id='wheel', slot=6, gameId=8, room=0x1D, page=2, x=0x80, nmi=0x7850, rewardAddr=0x63B8, expected=0x01, winPc=0xC988},
    {id='f13',   slot=1, gameId=2, room=0x1D, page=3, x=0x80, nmi=0x7852, rewardAddr=0x63B1, expected=0x01, winPc=0x8E40, f13Day3=true},
}

local hyruleSpots = {
    {id='f13_bagu',       world=1, reg=0, town=3, area=3, room=0x18, page=0, x=0xB0, y=0xB0},
    {id='feud_saria',     world=1, reg=0, town=2, area=1, room=0x1B, page=0, x=0x70, y=0xB0},
    {id='dk_ruto',        world=1, reg=0, town=1, area=3, room=0x19, page=0, x=0x70, y=0xB0},
    {id='smb_ocean',      world=0, reg=2, town=0, area=2, room=0x07, page=1, x=0x70, y=0xB0, f748=0x0A, owY=56, owX=63},
    {id='duck_mido',      world=1, reg=0, town=3, area=3, room=0x36, page=0, x=0x70, y=0xB0},
    {id='wheel_nabooru',  world=2, reg=2, town=4, area=3, room=0x3B, page=0, x=0x70, y=0xB0},
}

local report = assert(io.open(OUTPUT_DIR .. '/subgame-rewards-e2e.txt', 'w'))
local errors = 0
local done = false
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    report:flush()
    if not cond then errors = errors + 1 end
end
local function finish()
    if done then return end
    done = true
    report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
    report:close()
    emu.stop(errors == 0 and 0 or 1)
end

local frame = 0
local phase = 'boot'
local phaseStart = 0
local lockedTest = true
local negTest = false
local negList = {2, 3, 4, 5, 6, 7} -- feud, dk, duck, smb, wheel, f13 (Waldo return is in tests/subgames/waldo_*)
local negIdx = 1
local idx = 1
local discIdx = 1
local winTriggerPending = false
local winTriggerFrame = 0
local lastLaunchedGameId = 0
local last4011 = 0xFF
local unlocked = {}

local function activeBooth()
    if lockedTest then return booths[2] end
    if negTest then return booths[negList[negIdx]] end
    return booths[idx]
end

local function warpRoom(w)
    write(0x707, w.world); write(0x706, w.reg); write(0x056B, w.town)
    write(0x769, w.area); write(0x561, w.room)
    if w.f748 then write(0x0748, w.f748) end
    if w.owY then write(0x73, w.owY) end
    if w.owX then write(0x74, w.owX) end
    write(0x701, 0); write(0x75C, w.page); write(0x704, 0)
    write(0x736, 0); write(0x73D, 0); write(0x726, 1)
end

-- Capture ACTIVE_GAME_ID writes while in WRAM bank 0 (before $A001 switches to bank 1/2/3).
emu.addMemoryCallback(function(_, val)
    if phase == 'enter_game' and lastLaunchedGameId == 0 and val ~= 0 then
        lastLaunchedGameId = val
    end
end, emu.callbackType.write, 0x6803)

emu.addMemoryCallback(function(_, val)
    last4011 = val
end, emu.callbackType.write, 0x4011)

-- Execute guest win triggers cleanly inside an exec callback in ROM space.
emu.addMemoryCallback(function()
    if not winTriggerPending then return end
    local b = activeBooth()
    local nmi = read(0xFFFA) + read(0xFFFB) * 256
    if nmi ~= b.nmi then return end
    winTriggerPending = false
    if b.bankR6 then
        write(0x8000, 0x06); write(0x8001, b.bankR6)
    end
    if b.bankR7 then
        write(0x8000, 0x07); write(0x8001, b.bankR7)
    end
    if b.f13Day3 then
        write(0x0522, 2)
    end
    emu.setState({['cpu.pc'] = b.winPc})
end, emu.callbackType.exec, 0x8000, 0xFFFF)

local currentInput = {}
emu.addEventCallback(function()
    if phase == 'boot' and frame < 1000 then
        emu.setInput(newGameInput(frame), 0)
    elseif phase == 'enter_arcade' then
        local ef = frame - phaseStart
        emu.setInput({up = (ef >= 10 and ef < 14)}, 0)
    elseif phase == 'walk_booth' then
        local b = activeBooth()
        local curPage = read(0x3B)
        local curX = read(0x4D)
        if curPage < b.page or (curPage == b.page and curX < b.x - 4) then
            emu.setInput({right = true}, 0)
        elseif curPage > b.page or (curPage == b.page and curX > b.x + 4) then
            emu.setInput({left = true}, 0)
        else
            emu.setInput({}, 0)
        end
    elseif phase == 'enter_game' then
        local ef = frame - phaseStart
        if lockedTest then
            emu.setInput({up = (ef >= 10 and ef < 14), b = (ef >= 160 and ef < 164)}, 0)
        else
            emu.setInput({up = (ef >= 10 and ef < 14), b = (ef >= 240 and ef < 244)}, 0)
        end
    elseif phase == 'guest_neg' then
        local gf = frame - phaseStart
        emu.setInput({
            start = (gf >= 80),
            select = (gf >= 80),
        }, 0)
    elseif phase == 'guest_win' then
        emu.setInput({}, 0)
    elseif phase == 'return' then
        local rf = frame - phaseStart
        if negTest then
            emu.setInput({}, 0)
        elseif owWinTest then
            emu.setInput({b = (rf >= 70 and rf < 80)}, 0)
        else
            emu.setInput({b = (rf >= 240 and rf < 244)}, 0)
        end
    elseif phase == 'cast_heavy_palace' or phase == 'card_verify' then
        emu.setInput(currentInput, 0)
    else
        emu.setInput({}, 0)
    end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    currentInput = {}

    if phase == 'boot' then
        if frame == 1000 then
            check(read(0x6800) == 0x42 and read(0x6801) == 0x32 and read(0x6802) == 0x01,
                string.format('RA Telemetry header valid ($6800=%02X $6801=%02X $6802=%02X)',
                    read(0x6800), read(0x6801), read(0x6802)))
            check(read(0x6803) == 0, string.format('ACTIVE_GAME_ID starts at 0 (got %d)', read(0x6803)))
            check(read(0x6806) == 0x01 and read(0x6807) == 0x00,
                string.format('Discovery starts at $0001 ($6806=%02X $6807=%02X)', read(0x6806), read(0x6807)))
            -- Warp to Rauru ($01) page 1 in front of Barba's Arcade door (x=40)
            warpRoom({world=1, reg=0, town=0, area=3, room=0x1C, page=1})
            write(0x561, 1)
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
            if discIdx > #hyruleSpots then
                check(read(0x6806) == 0xBF and read(0x6807) == 0x00,
                    string.format('All 7 active spots discovered ($6806=%02X $6807=%02X)', read(0x6806), read(0x6807)))
            else
                check(true, 'Entered Barba Arcade room $1C')
            end
            phase = 'walk_booth'
            phaseStart = frame
        elseif ef > 180 then
            check(false, 'Timed out entering Arcade')
            finish()
        end
    elseif phase == 'discover_load' then
        local sf = frame - phaseStart
        local sp = hyruleSpots[discIdx]
        if sf >= 30 and read(0x726) == 0 and read(0x736) == 11 and read(0x561) == sp.room then
            for s = 0, 5 do write(0xB6 + s, 0) end
            write(0x3B, sp.page); write(0x4D, sp.x); write(0x29, sp.y); write(0x70, 0)
            phase = 'discover_settle'
            phaseStart = frame
        elseif sf > 240 then
            check(false, string.format('Timed out loading discovery spot %s', sp.id))
            finish()
        end
    elseif phase == 'discover_settle' then
        if frame - phaseStart >= 15 then
            discIdx = discIdx + 1
            if discIdx <= #hyruleSpots then
                warpRoom(hyruleSpots[discIdx])
                phase = 'discover_load'
                phaseStart = frame
            else
                check(read(0x6806) == 0xBF and read(0x6807) == 0x00,
                    string.format('Hyrule discovery bitmask complete ($6806=%02X $6807=%02X)',
                        read(0x6806), read(0x6807)))
                negTest = true
                warpRoom({world=1, reg=0, town=0, area=3, room=1, page=1})
                phase = 'load_rauru'
                phaseStart = frame
            end
        end
    elseif phase == 'walk_booth' then
        local b = activeBooth()
        if read(0x3B) == b.page and math.abs(read(0x4D) - b.x) <= 4 and read(0x29) == 0xB0 then
            write(0x70, 0)
            if not lockedTest and not negTest then
                check(read(b.rewardAddr) == 0,
                    string.format('%s: reward $%04X starts locked (0)', b.id, b.rewardAddr))
            end
            lastLaunchedGameId = 0
            last4011 = 0xFF
            phase = 'enter_game'
            phaseStart = frame
        elseif frame - phaseStart > 1500 then
            check(false, string.format('%s: timed out walking to booth (world=%02X room=%02X pg=%d x=%02X y=%02X vx=%02X f7=%02X 74F=%02X DE=%02X 74C=%02X 524=%02X)',
                b.id, read(0x0707), read(0x0561), read(0x3B), read(0x4D), read(0x29), read(0x70), read(0xF7), read(0x074F), read(0xDE), read(0x074C), read(0x0524)))
            finish()
        end
    elseif phase == 'enter_game' then
        local b = activeBooth()
        local ef = frame - phaseStart
        local nmi = read(0xFFFA) + read(0xFFFB) * 256
        if lockedTest then
            if ef == 40 then
                check(read(0x074C) ~= 0 or read(0xDE) ~= 0, 'Undiscovered booth feud opened OUT OF ORDER dialogue')
            end
            if ef == 200 then
                check(nmi == 0xC07B and read(0x6803) == 0 and read(0x074C) == 0,
                    'Undiscovered booth feud did not launch and dismissed cleanly')
                lockedTest = false
                discIdx = 1
                warpRoom(hyruleSpots[discIdx])
                phase = 'discover_load'
                phaseStart = frame
            end
        elseif ef > 240 and nmi == b.nmi then
            check(lastLaunchedGameId == b.gameId,
                string.format('%s: ACTIVE_GAME_ID set to %d on launch (got %d)', b.id, b.gameId, lastLaunchedGameId))
            phase = negTest and 'guest_neg' or 'guest_win'
            phaseStart = frame
        elseif ef > 450 then
            check(false, string.format('%s: timed out entering guest (nmi=$%04X)', b.id, nmi))
            finish()
        end
    elseif phase == 'guest_neg' then
        local gf = frame - phaseStart
        local nmi = read(0xFFFA) + read(0xFFFB) * 256
        if gf > 80 and nmi == 0xC07B then
            check((read(0x4015) & 0x1F) == 0 and last4011 == 0,
                string.format(activeBooth().id .. ' negative clean APU mute ($4015=%02X $4011=%02X)', read(0x4015), last4011))
            phase = 'return'
            phaseStart = frame
        elseif gf > 650 then
            local st = emu.getState()
            check(false, string.format(activeBooth().id .. ' negative Start+Select timed out (pc=%04X nmi=%04X 2D=%02X 7FFF=%02X 7FFA=%02X)',
                st['cpu.pc'], nmi, read(0x2D), read(0x7FFF), read(0x7FFA)))
            finish()
        end
    elseif phase == 'guest_win' then
        local b = activeBooth()
        local gf = frame - phaseStart
        local nmi = read(0xFFFA) + read(0xFFFB) * 256
        local triggerFrame = 120
        if gf == triggerFrame then
            winTriggerPending = true
            winTriggerFrame = frame
        end
        if gf > triggerFrame and nmi == 0xC07B then
            local meltFrames = frame - winTriggerFrame
            local minMelt = (b.id == 'waldo') and 22 or 25
            check(meltFrames >= minMelt,
                string.format('%s: melt-out transition ran >=%d frames (%df)', b.id, minMelt, meltFrames))
            check((read(0x4015) & 0x1F) == 0 and last4011 == 0,
                string.format('%s: win exit clean APU mute ($4015=%02X $4011=%02X)', b.id, read(0x4015), last4011))
            phase = 'return'
            phaseStart = frame
        elseif gf > 550 then
            check(false, string.format('%s: win hook timed out waiting for return (nmi=$%04X)', b.id, nmi))
            finish()
        end
    elseif phase == 'return' then
        local b = activeBooth()
        local rf = frame - phaseStart
        if not negTest and rf == 60 then
            check(read(0x6804) == b.gameId,
                string.format('%s: RA_LAST_WIN_GAME ($6804) == %d (got %d)', b.id, b.gameId, read(0x6804)))
            check(read(0x74C) ~= 0, string.format('%s: context-aware win dialogue active', b.id))
        end
        if (negTest and rf > 50 or (not negTest and rf > 245))
            and read(0x74C) == 0 and read(0xDE) == 0 then
            check(read(0x6803) == 0, string.format('%s: ACTIVE_GAME_ID restored to 0 (got %d)', b.id, read(0x6803)))
            if negTest then
                check(read(0x6804) == 0, string.format('%s Start+Select left $6804=0 (got %d)', b.id, read(0x6804)))
                check(read(b.rewardAddr) == 0, string.format('%s Start+Select left $%04X=0 (got $%02X)',
                    b.id, b.rewardAddr, read(b.rewardAddr)))
                negIdx = negIdx + 1
                if negIdx > #negList then
                    negTest = false
                    idx = 1
                end
                phase = 'walk_booth'
                phaseStart = frame
            else
                local got = read(b.rewardAddr)
                check(got == b.expected,
                    string.format('%s: win unlocked $%04X=$%02X (got $%02X)', b.id, b.rewardAddr, b.expected, got))
                unlocked[b.id] = {addr = b.rewardAddr, expected = b.expected}
                local persistOk = true
                for _, prev in pairs(unlocked) do
                    if read(prev.addr) ~= prev.expected then
                        persistOk = false
                    end
                end
                check(persistOk, string.format('%s: all %d unlocked rewards persisted', b.id, idx))
                idx = idx + 1
                if idx <= #booths then
                    phase = 'walk_booth'
                    phaseStart = frame
                else
                    -- Prepare for pause menu & Gear Bar verification inside Rauru Arcade
                    write(0x0773, 0xFF)
                    write(0x0778, 8)
                    write(0x0749, 0)
                    phase = 'card_verify'
                    phaseStart = frame
                end
            end
        elseif rf > 360 then
            check(false, b.id .. ': return dialogue did not clear')
            finish()
        end
    elseif phase == 'card_verify' then
        -- In Barba's Arcade, Start opens the player card; Select flips to the spells view and back.
        local dt = frame - phaseStart
        if dt >= 4 and dt < 7 then currentInput = {start = true} end
        if dt == 32 then
            check(read(0x0524) == 5 and read(0x6697) == 3,
                string.format('Arcade pause opens the player card ($0524=%d $6697=%d room $%02X/%d/%d)',
                    read(0x0524), read(0x6697), read(0x561), read(0x707), read(0x56B)))
            check((read(0x6761) & 0xC0) == 0xC0, 'Player card snapshot: slot 0 found and cleared')
            check(read(0x6781) == 0, 'Pause opens on the card view')
            local top, head = boxText(0, 5, 16), boxText(2, 9, 11)
            check(top == " BARBA'S ARCADE " and head == 'PLAYER CARD',
                string.format('Card header reads [%s] [%s]', top, head))
        elseif dt >= 36 and dt < 39 then
            currentInput = {select = true}
        elseif dt == 70 then
            check(read(0x0524) == 5 and read(0x6697) == 3 and read(0x6781) == 1,
                string.format('Select flips to the spells view without the casting menu ($0524=%d $6697=%d view=%d)',
                    read(0x0524), read(0x6697), read(0x6781)))
            local top, bot = boxText(0, 5, 15), boxText(19, 4, 17)
            check(top == ' ARCADE SPELLS ' and bot == ' SELECT FOR CARD ',
                string.format('Spells view rails read [%s] [%s]', top, bot))
            for k, sp in ipairs(spellRows) do
                local row = 2 + (k - 1) * 2
                local name, game = boxText(row, 2, 6), boxText(row + 1, 3, #sp.game)
                check(name == sp.name and game == sp.game,
                    string.format('Spells view %d: [%s] [%s]', k, name, game))
            end
        elseif dt >= 74 and dt < 77 then
            currentInput = {select = true}
        elseif dt == 108 then
            check(read(0x0524) == 5 and read(0x6697) == 3 and read(0x6781) == 0,
                'Select flips back to the card')
            check(boxText(2, 9, 11) == 'PLAYER CARD', 'Card view redrawn after the spells view')
        elseif dt >= 120 and dt < 123 then
            currentInput = {start = true}
        elseif dt == 160 then
            check(read(0x0524) == 0 and read(0x6697) == 0, 'Start closes the card')
            finish()
        end
    end
end, emu.eventType.endFrame)
