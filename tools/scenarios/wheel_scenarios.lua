-- Save-state generator for standalone Wheel of Barba (play/standalone/wheel-barba.nes).
local mem = emu.memType.nesMemory
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end

local pendingSave = nil
local pendingStop = false
local pendingJump = nil
local pendingLoad = nil
local boardSavestate = nil
local function saveState(name)
    pendingSave = name
end

emu.addMemoryCallback(function()
    if pendingSave then
        local name = pendingSave
        pendingSave = nil
        local data = emu.createSavestate()
        if name == 'board' then boardSavestate = data end
        local f = assert(io.open(PACK_DIR .. '/' .. name .. '.mss', 'wb'))
        f:write(data)
        f:close()
    elseif pendingLoad then
        local data = pendingLoad
        pendingLoad = nil
        emu.loadSavestate(data)
    elseif pendingJump and (read(0x7FFD) & 0x03) == 0 and emu.getState()['cpu.pc'] == 0x927A then
        local target = pendingJump
        pendingJump = nil
        write(0x2000, 0x00)
        write(0x2001, 0x00)
        write(0x000E, 0x16)
        write(0x000F, 0xC2)
        emu.setState({['cpu.sp'] = 0xFF, ['cpu.pc'] = target})
    end
end, emu.callbackType.exec, 0x8000, 0xFFFF)

local frame = 0
local phase = 'title'
local phaseStart = 0
local savedMenu = false
local inp = {}

emu.addEventCallback(function()
    emu.setInput(inp, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if pendingStop and not pendingSave then emu.stop(0) return end
    frame = frame + 1
    inp = {}

    local nmi = read(0x000E) + read(0x000F) * 256
    local s52 = read(0x0052)

    if phase == 'title' then
        if frame == 60 then
            saveState('title')
            phase = 'nav_to_board'
            phaseStart = frame
        end

    elseif phase == 'nav_to_board' then
        if nmi ~= 0xB67C and nmi ~= 0xC216 and nmi ~= 0x917C then
            if frame >= 700 and (frame % 30) < 2 then inp = {start = true} end
        elseif nmi == 0xB67C then
            if s52 == 0x00 and not savedMenu then
                if phaseStart == 0 then phaseStart = frame end
                if frame >= phaseStart + 25 then
                    savedMenu = true
                    saveState('menu')
                end
            elseif s52 == 0x00 or s52 == 0x01 or s52 == 0x02 then
                if (frame % 30) < 2 then inp = {a = true} end
            elseif s52 == 0x03 or s52 == 0x04 or s52 == 0x05 then
                local step = math.floor(frame / 16) % 4
                if (frame % 16) < 2 then
                    if step == 0 or step == 2 then inp = {a = true} else inp = {left = true} end
                end
            end
        elseif nmi == 0x917C then
            phase = 'board'
            phaseStart = frame
        end

    elseif phase == 'board' then
        if frame == phaseStart + 40 then
            saveState('board')
        elseif frame >= phaseStart + 45 and not pendingSave then
            -- Trigger Barba walking across stage to unveil a letter
            write(0x009D, 0x12)
            write(0x00AC, 0x00)
            write(0x00B3, 0xA0)
            write(0x00B4, 0x09)
            write(0x00B0, 0x05)
            phase = 'barba_walk'
            phaseStart = frame
        end

    elseif phase == 'barba_walk' then
        if frame == phaseStart + 15 then
            saveState('barba_walk')
            -- Enter Bonus Round Prize Selection ($C0F3 with $BF=3) from clean Bank 0
            write(0x0000, 0x00)
            write(0x0006, 0x00)
            write(0x00BF, 0x03)
            write(0x0013, 0x00)
            pendingJump = 0xC0F3
            phase = 'to_bonus_prize'
            phaseStart = frame
        end

    elseif phase == 'to_bonus_prize' then
        if nmi == 0xC216 and frame >= phaseStart + 35 then
            saveState('bonus_prize')
            phase = 'to_bonus_puzzle'
            phaseStart = frame
        end

    elseif phase == 'to_bonus_puzzle' then
        if not pendingSave then
            local s4c = read(0x004C)
            if nmi == 0xC216 and (s4c == 0x02 or s4c == 0x03) then
                if read(0x004E) ~= 0xD0 then
                    if (frame % 16) < 2 then inp = {left = true} end
                else
                    if (frame % 16) < 2 then inp = {a = true} end
                end
            elseif nmi == 0xB67C and s52 == 0x0A and frame >= phaseStart + 250 then
                saveState('bonus_puzzle')
                phase = 'reload_for_spin'
                phaseStart = frame
            end
        end

    elseif phase == 'reload_for_spin' then
        if not pendingSave and boardSavestate then
            pendingLoad = boardSavestate
            boardSavestate = nil
            phase = 'to_spin'
            phaseStart = frame
        end

    elseif phase == 'to_spin' then
        if nmi == 0x917C then
            if (frame % 20) < 2 then inp = {a = true} end
        elseif nmi ~= 0xB67C and frame >= phaseStart + 25 then
            saveState('spin_wheel')
            -- Also capture barba_walk from bonus_puzzle/board? No, reload or jump? We'll trigger barba_walk on next
            phase = 'done_spin'
            phaseStart = frame
        end

    elseif phase == 'done_spin' then
        if not pendingSave then
            pendingStop = true
        end
    end

    if frame > 4000 then
        local ef = io.open(PACK_DIR .. '/error_debug.txt', 'w')
        if ef then
            ef:write(string.format('timeout phase=%s nmi=%04X pc=%04X 7FFD=%02X 4C=%02X 4E=%02X 0A=%02X CA=%d CB=%d\n',
                phase, nmi, emu.getState()['cpu.pc'], read(0x7FFD), read(0x004C), read(0x004E), read(0x000A), read(0x00CA), read(0x00CB)))
            ef:close()
        end
        emu.stop(1)
    end
end, emu.eventType.endFrame)
