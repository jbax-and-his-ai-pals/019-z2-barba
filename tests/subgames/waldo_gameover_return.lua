-- Single-ROM Rauru -> Waldo Game Over -> skip main menu -> wave out -> wave in -> Rauru return.
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end

local frame = 0
local phase = 'setup'
local enterStart = 0
local waldoStart = 0
local returnStart = 0
local triggeredGameOver = false
local sawGameOver = false
local sawGameOverWait = false
local sawMainMenu = false
local sawMeltOut = false
local wipeScrollX = {}
local departure = ''
local report = assert(io.open(OUTPUT_DIR .. '/waldo-gameover-return.txt', 'w'))
local errors = 0
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not cond then errors = errors + 1 end
end

local function location()
    return string.format('world=%02X room=%02X page=%02X x=%02X y=%02X scroll=%02X%02X hp=%02X magic=%02X',
        read(0x707), read(0x561), read(0x3B), read(0x4D), read(0x29),
        read(0x72A), read(0x72C), read(0x774), read(0x773))
end

-- Reach Game Over the way a player does: start a search level, then let Waldo's
-- 16-bit frame clock ($12/$13) run out. Jumping the PC to $E1BA from an
-- arbitrary instruction (often inside NMI or with another bank mapped) crashed.
local levelFrame = nil
emu.addEventCallback(function()
    if phase == 'waldo' and not triggeredGameOver and read(0x7F00) == 1 then
        levelFrame = levelFrame or frame
        if frame - levelFrame == 60 then
            triggeredGameOver = true
            write(0x12, 0x30); write(0x13, 0x00)
        end
    end
end, emu.eventType.endFrame)

emu.addMemoryCallback(function()
    if phase == 'waldo' and triggeredGameOver then
        sawGameOver = true
    end
end, emu.callbackType.exec, 0xF50E)

emu.addMemoryCallback(function()
    if phase == 'waldo' and sawGameOver then
        sawGameOverWait = true
    end
end, emu.callbackType.exec, 0xF56C)

emu.addMemoryCallback(function()
    if phase == 'waldo' and triggeredGameOver then
        sawMainMenu = true
    end
end, emu.callbackType.exec, 0xE0F2)

emu.addMemoryCallback(function()
    if phase == 'waldo' and triggeredGameOver and not sawMeltOut then
        sawMeltOut = true
    end
end, emu.callbackType.exec, 0x8F10)

emu.addMemoryCallback(function(_, value)
    if phase == 'return' and (frame - returnStart) < 31 then
        wipeScrollX[value] = true
    end
end, emu.callbackType.write, 0x2005)

emu.addEventCallback(function()
    if phase == 'setup' then
        if frame < 1000 then
            emu.setInput(newGameInput(frame), 0)
        elseif frame >= 1100 and (read(0x3B) < 1 or read(0x4D) < 0x26) then
            emu.setInput({right = true}, 0)
        else
            emu.setInput({}, 0)
        end
    elseif phase == 'enter_arcade' then
        local ef = frame - enterStart
        emu.setInput({up = (ef >= 10 and ef < 15)}, 0)
    elseif phase == 'walk_booth' then
        local curX = read(0x4D)
        if curX < 0x64 then
            emu.setInput({right = true}, 0)
        elseif curX > 0x6C then
            emu.setInput({left = true}, 0)
        else
            emu.setInput({}, 0)
        end
    elseif phase == 'enter' then
        local ef = frame - enterStart
        emu.setInput({
            up = (ef >= 10 and ef < 15),
            b = (ef >= 250 and ef < 254),
        }, 0)
    elseif phase == 'waldo' then
        local wf = frame - waldoStart
        if (not triggeredGameOver and (wf == 120 or wf == 180 or wf == 240 or wf == 300 or wf == 400))
            or (sawGameOverWait and not sawMeltOut) then
            emu.setInput({start = true}, 0)
        else
            emu.setInput({}, 0)
        end
    elseif phase == 'return' then
        local rf = frame - returnStart
        emu.setInput({b = (rf >= 250 and rf < 254)}, 0)
    else
        emu.setInput({}, 0)
    end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if phase == 'done' then return end
    frame = frame + 1
    if phase == 'setup' then
        if frame == 1000 then
            write(0x707, 1); write(0x706, 0); write(0x769, 3); write(0x561, 1)
            write(0x701, 0); write(0x75C, 0); write(0x704, 0); write(0x736, 0)
            write(0x73D, 0); write(0x726, 1)
        elseif frame > 1100 and read(0x3B) == 1 and read(0x4D) >= 0x26 then
            for slot = 0, 5 do write(0xB6 + slot, 0) end
            write(0x4D, 40); write(0x70, 0)
            phase = 'enter_arcade'
            enterStart = frame
        end
    elseif phase == 'enter_arcade' then
        local af = frame - enterStart
        if af > 30 and read(0x561) == 0x1C and read(0x726) == 0 and read(0x736) == 0x0B then
            phase = 'walk_booth'
            enterStart = frame
        end
    elseif phase == 'walk_booth' then
        if read(0x3B) == 0 and math.abs(read(0x4D) - 0x68) <= 4 and read(0x29) == 0xB0 then
            write(0x70, 0)
            departure = location()
            phase = 'enter'
            enterStart = frame
        end
    elseif phase == 'enter' then
        local ef = frame - enterStart
        if ef > 250 and read(0xFFFA) == 0xFB and read(0xFFFB) == 0xF8 then
            phase = 'waldo'
            waldoStart = frame
        elseif ef > 350 then
            check(false, 'Timed out entering Waldo')
            report:write('RESULT FAIL\n'); report:close(); phase = 'done'; emu.stop(1)
        end
    elseif phase == 'waldo' then
        local wf = frame - waldoStart
        if read(0xFFFA) ~= 0xFB or read(0xFFFB) ~= 0xF8 then
            check(sawGameOver, 'Game Over entered summary screen ($F50E)')
            check(not sawMainMenu, 'Game Over skipped Waldo main menu ($E0F2)')
            check(sawMeltOut, 'Game Over ran WaldoMeltOut ($8F10) before restoring Barba')
            phase = 'return'
            returnStart = frame
        elseif wf > 1500 then
            check(false, string.format('Timed out waiting for Game Over return transition (level=%s timeout=%s summary=%s)',
                tostring(levelFrame ~= nil), tostring(triggeredGameOver), tostring(sawGameOver)))
            report:write('RESULT FAIL\n'); report:close(); phase = 'done'; emu.stop(1)
        end
    elseif phase == 'return' then
        local rf = frame - returnStart
        if rf == 35 then
            local wipeCount = 0
            for _ in pairs(wipeScrollX) do wipeCount = wipeCount + 1 end
            check(wipeCount >= 5, 'Wave-in varied horizontal scroll across scanlines (' .. wipeCount .. ' values)')
            local arrival = location()
            check(arrival == departure, 'Exact Rauru return: ' .. arrival .. ' == ' .. departure)
            check(read(0x74C) == 0x00 and read(0xDE) == 0x00, 'Game Over return is silent ($074C=0, $DE=0)')
            report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
            report:close()
            phase = 'done'
            emu.stop(errors == 0 and 0 or 1)
        end
    end
end, emu.eventType.endFrame)
