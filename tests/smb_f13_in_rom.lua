-- End-to-end in-ROM portal round-trip and title-screen CHR test for SMB and F13.
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end

local booths = {
    {id='smb', town=0, room=0x2A, page=1, x=0x80, nmi=0x7800, shot='smb_in_rom_title.png'},
    {id='f13', town=0, room=0x2A, page=3, x=0x80, nmi=0x7852, shot='f13_in_rom_title.png'},
}

local report = assert(io.open(OUTPUT_DIR .. '/smb-f13-in-rom.txt', 'w'))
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

local function countUniqueColors(px, x0, x1, y0, y1)
    local seen = {}
    local n = 0
    for y = y0, y1 do
        for x = x0, x1 do
            local c = px[y * 256 + x + 1]
            if not seen[c] then
                seen[c] = true
                n = n + 1
            end
        end
    end
    return n
end

local frame = 0
local idx = 1
local phase = 'boot'
local phaseStart = 0
local captured = false

emu.addEventCallback(function()
    if phase == 'boot' and frame < 1000 then
        emu.setInput(newGameInput(frame), 0)
    elseif phase == 'enter_arcade' then
        local ef = frame - phaseStart
        emu.setInput({up = (ef >= 10 and ef < 14)}, 0)
    elseif phase == 'walk_booth' then
        local b = booths[idx]
        local curRoom = read(0x561)
        local curPage = read(0x3B)
        local curX = read(0x4D)
        if curRoom < b.room or (curRoom == b.room and (curPage < b.page or (curPage == b.page and curX < b.x - 4))) then
            emu.setInput({right = true}, 0)
        elseif curRoom > b.room or (curRoom == b.room and (curPage > b.page or (curPage == b.page and curX > b.x + 4))) then
            emu.setInput({left = true}, 0)
        else
            emu.setInput({}, 0)
        end
    elseif phase == 'enter_game' then
        local ef = frame - phaseStart
        emu.setInput({up = (ef >= 10 and ef < 14), b = (ef >= 240 and ef < 244)}, 0)
    elseif phase == 'guest' then
        local gf = frame - phaseStart
        emu.setInput({start = (gf >= 120), select = (gf >= 120)}, 0)
    else
        emu.setInput({}, 0)
    end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    local b = booths[idx]
    if phase == 'boot' then
        if frame == 1000 then
            write(0x6806, 0xFF); write(0x6807, 0x07)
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
            phase = 'walk_booth'
            phaseStart = frame
        elseif ef > 180 then
            check(false, 'Timed out entering Arcade')
            finish()
        end
    elseif phase == 'walk_booth' then
        if read(0x561) == b.room and read(0x3B) == b.page and math.abs(read(0x4D) - b.x) <= 4 and read(0x29) == 0xB0 then
            write(0x70, 0)
            phase = 'enter_game'
            phaseStart = frame
        elseif frame - phaseStart > 1800 then
            check(false, string.format('%s: timed out walking to booth (room=$%02X page=%d x=%d)', b.id, read(0x561), read(0x3B), read(0x4D)))
            finish()
        end
    elseif phase == 'enter_game' then
        local ef = frame - phaseStart
        local nmi = read(0xFFFA) + read(0xFFFB) * 256
        if ef == 16 then
            check(read(0x74C) == 0x02, b.id .. ': booth opened INSERT COIN dialogue')
        elseif ef > 240 and nmi == b.nmi then
            check(true, string.format('%s: entered guest ($FFFA=$%04X)', b.id, nmi))
            phase = 'guest'
            phaseStart = frame
            captured = false
        elseif ef > 380 then
            check(false, string.format('%s: timed out entering guest (nmi=$%04X)', b.id, nmi))
            finish()
        end
    elseif phase == 'guest' then
        local gf = frame - phaseStart
        if not captured and gf == 100 then
            captured = true
            local f = assert(io.open(OUTPUT_DIR .. '/' .. b.shot, 'wb'))
            f:write(emu.takeScreenshot())
            f:close()
            local px = emu.getScreenBuffer()
            if b.id == 'smb' then
                local skyColors = countUniqueColors(px, 8, 31, 56, 71)
                local signColors = countUniqueColors(px, 48, 207, 32, 87)
                check(skyColors == 1, string.format('smb: sky left of sign is uniform (colors=%d)', skyColors))
                check(signColors >= 2, string.format('smb: title banner rendered (colors=%d)', signColors))
            else
                local totalColors = countUniqueColors(px, 16, 239, 32, 207)
                check(totalColors >= 3, string.format('f13: title art rendered (colors=%d)', totalColors))
            end
        end
        local nmi = read(0xFFFA) + read(0xFFFB) * 256
        if gf > 120 and nmi == 0xC07B then
            check(true, b.id .. ': Start+Select returned to Barba ($FFFA=$C07B)')
            phase = 'return'
            phaseStart = frame
        elseif gf > 540 then
            local st = emu.getState()
            check(false, string.format('%s: timed out returning to Barba (nmi=$%04X pc=$%04X 7fff=$%02X)',
                b.id, nmi, st['cpu.pc'] or 0, read(0x7FFF)))
            finish()
        end
    elseif phase == 'return' then
        local rf = frame - phaseStart
        if rf > 50 and read(0x74C) == 0 and read(0xDE) == 0 then
            check(read(0x056B) == b.town and read(0x0561) == b.room and read(0x3B) == b.page,
                b.id .. ': Barba restored to exact town/room/page')
            idx = idx + 1
            if idx > #booths then
                finish()
            else
                phase = 'walk_booth'
                phaseStart = frame
            end
        elseif rf > 380 then
            check(false, b.id .. ': timed out dismissing return dialogue')
            finish()
        end
    end
end, emu.eventType.endFrame)
