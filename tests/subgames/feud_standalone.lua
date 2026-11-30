-- Standalone Family Feud (NES 2.0 Mapper 176) adapter verification.
local mem = emu.memType.nesMemory
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end

local report = assert(io.open(OUTPUT_DIR .. '/feud_standalone.txt', 'w'))
local errors = 0
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not cond then errors = errors + 1 end
end

local done = false
local function finish()
    if done then return end
    done = true
    report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
    report:close()
    local stop = emu.exit or emu.stop
    stop(errors == 0 and 0 or 1)
end

local frame = 0
local phase = 'boot'
local nmiHookCount = 0
local origNmiCount = 0
local chr0Count = 0
local chr1Count = 0
local ctrlCount = 0
local phaseStart = 0
local triggerBoot = false
local inp = {}

emu.addMemoryCallback(function()
    if triggerBoot then
        triggerBoot = false
        write(0xA001, 0xA3)
        emu.setState({['cpu.pc'] = 0x7A00})
    end
end, emu.callbackType.exec, 0x8000, 0xFFFF)

emu.addMemoryCallback(function() chr0Count = chr0Count + 1 end, emu.callbackType.exec, 0x7800)
emu.addMemoryCallback(function() chr1Count = chr1Count + 1 end, emu.callbackType.exec, 0x7820)
emu.addMemoryCallback(function() ctrlCount = ctrlCount + 1 end, emu.callbackType.exec, 0x7860)
emu.addMemoryCallback(function() nmiHookCount = nmiHookCount + 1 end, emu.callbackType.exec, 0x7880)
emu.addMemoryCallback(function() origNmiCount = origNmiCount + 1 end, emu.callbackType.exec, 0xCA5E)

emu.addEventCallback(function() emu.setInput(inp, 0) end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    inp = {}

    if phase == 'boot' then
        if frame == 120 then
            check(nmiHookCount >= 60, 'FEUD_NMI_HOOK ticked (' .. nmiHookCount .. ')')
            check(origNmiCount >= 60, 'Feud original NMI ticked (' .. origNmiCount .. ')')
            check(chr0Count >= 1 and chr1Count >= 1,
                string.format('MMC1 CHR0/CHR1 virtualized (chr0=%d, chr1=%d)', chr0Count, chr1Count))
            check(ctrlCount >= 1, string.format('MMC1 CTRL virtualized (ctrl=%d)', ctrlCount))
            check(read(0x0345) == 0x00 or read(0x0345) == 0x01,
                string.format('Booted into intro/title (scr=$%02X)', read(0x0345)))
            phase = 'start_title'
            phaseStart = frame
        end

    elseif phase == 'start_title' then
        if read(0x0345) == 0x05 then
            check(true, 'Start advanced Title Screen to Name Setup (scr=$05)')
            nmiHookCount = 0
            origNmiCount = 0
            phase = 'reboot'
            phaseStart = frame
            triggerBoot = true
        elseif (frame - phaseStart) % 25 == 0 then
            inp = {start = true}
        elseif frame - phaseStart > 480 then
            check(false, string.format('Title did not advance to scr=$05 (scr=$%02X)', read(0x0345)))
            finish()
        end

    elseif phase == 'reboot' then
        if frame - phaseStart == 120 then
            check(nmiHookCount >= 60 and origNmiCount >= 60,
                string.format('Post-FEUD_BOOT NMI ticked (hook=%d orig=%d)', nmiHookCount, origNmiCount))
            finish()
        end
    end

    if frame >= 900 then
        check(false, 'Timed out in phase ' .. phase)
        finish()
    end
end, emu.eventType.endFrame)
