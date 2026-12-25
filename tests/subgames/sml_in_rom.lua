-- End-to-end in-ROM test for Super Mario Land (GB -> NES) inside barba.nes:
--   1. Warp to New Kasuto Mini-Arcade (R$3E, world=2, sub_id=6), trigger portal prompt & press B
--   2. Verify SML boots in Mapper 176 CHR-RAM mode (PORTAL_MODE=1, DMG palette, Title -> World 1-1)
--   3. Hold Start+Select to return cleanly to Barba in R$3E without reward
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end

local report = assert(io.open(OUTPUT_DIR .. '/sml_in_rom.txt', 'w'))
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
local btn = {}

emu.addEventCallback(function()
    if phase == 'boot' and frame < 1000 then
        emu.setInput(newGameInput(frame), 0)
    else
        emu.setInput(btn, 0)
    end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    btn = {}

    if phase == 'boot' then
        if frame == 720 then
            -- Warp to New Kasuto Mini-Arcade R$3E page 0 (world=2, sub=6, room=0x3E)
            write(0x707, 2); write(0x706, 0); write(0x056B, 6); write(0x769, 3); write(0x561, 0x3E)
            write(0x701, 0); write(0x75C, 0); write(0x704, 0); write(0x736, 0); write(0x73D, 0); write(0x726, 1)
            phase = 'load_kasuto'
            phaseStart = frame
        end

    elseif phase == 'load_kasuto' then
        if frame - phaseStart >= 35 and read(0x726) == 0 and read(0x736) == 11 and read(0x29) ~= 0 then
            write(0x3B, 0); write(0x4D, 0x70); write(0x70, 0)
            phase = 'open_prompt'
            phaseStart = frame
        elseif frame - phaseStart > 180 then
            check(false, string.format('Timed out loading New Kasuto R$3E (mode=%d 726=%d)', read(0x736), read(0x726)))
            finish()
        end

    elseif phase == 'open_prompt' then
        local dt = frame - phaseStart
        if dt >= 4 and dt < 8 then btn = {up = true} end
        if dt == 12 then
            check(read(0x074C) == 0x02, string.format('New Kasuto R$3E portal door opened INSERT COIN box (74C=%02X)', read(0x074C)))
        end
        if dt >= 45 and read(0x074C) == 0x02 and (dt % 8) < 2 then
            btn = {b = true}
        end
        if dt > 50 and read(0x7FFD) == 1 then
            phase = 'wait_sml_boot'
            phaseStart = frame
        elseif dt > 420 then
            check(false, string.format('SML portal did not launch (74C=%02X 648A=%02X 7FFD=%02X)', read(0x074C), read(0x648A), read(0x7FFD)))
            finish()
        end

    elseif phase == 'wait_sml_boot' then
        if frame - phaseStart == 250 then
            local pmode = read(0x7FFD)
            local div = read(0x0019)
            local p0 = emu.read(0x3F00, emu.memType.nesPpuDebug)
            local p1 = emu.read(0x3F01, emu.memType.nesPpuDebug)
            local p2 = emu.read(0x3F02, emu.memType.nesPpuDebug)
            local p3 = emu.read(0x3F03, emu.memType.nesPpuDebug)
            check(pmode == 1, string.format('SML booted in portal mode (PORTAL_MODE=%d)', pmode))
            check(div > 0, string.format('SML NMI/GB_DIV ticking (div=%d)', div))
            check(p0 == 0x39 and p1 == 0x29 and p2 == 0x19 and p3 == 0x0F,
                string.format('SML DMG palette active (%02X %02X %02X %02X)', p0, p1, p2, p3))
            phase = 'start_world_1_1'
            phaseStart = frame
        end

    elseif phase == 'start_world_1_1' then
        if frame - phaseStart <= 15 then
            btn = {start = true}
        elseif frame - phaseStart == 210 then
            local st = read(0x03B3)
            local my = read(0x6201)
            check(st == 0x00, string.format('SML entered World 1-1 gameplay (STATE=%02X)', st))
            check(my == 0x86, string.format('Mario standing on ground in World 1-1 (Y=%02X)', my))
            phase = 'exit_portal'
            phaseStart = frame
        end

    elseif phase == 'exit_portal' then
        local dt = frame - phaseStart
        if dt >= 65 then btn = {start = true, select = true} end
        local nmi = read(0xFFFA) + read(0xFFFB) * 256
        if dt > 65 and nmi == 0xC07B then
            check(true, 'Start+Select returned cleanly to Barba ($FFFA=$C07B)')
            check(read(0x63BC) == 0, string.format('No SML reward granted on abort (63BC=%02X)', read(0x63BC)))
            phase = 'wait_z2_ready'
            phaseStart = frame
        elseif dt > 400 then
            check(false, string.format('Timed out returning to Barba (nmi=%04X room=%02X mode=%d)', nmi, read(0x0561), read(0x0736)))
            finish()
        end

    elseif phase == 'wait_z2_ready' then
        local dt = frame - phaseStart
        if dt >= 35 and read(0x0726) == 0 and read(0x0736) == 11 and read(0x29) ~= 0 then
            write(0x3B, 0); write(0x4D, 0x70); write(0x70, 0)
            phase = 'reenter_for_win'
            phaseStart = frame
        elseif dt > 180 then
            check(false, 'Timed out waiting for Barba ready after return')
            finish()
        end

    elseif phase == 'reenter_for_win' then
        local dt = frame - phaseStart
        if dt >= 4 and dt < 8 then btn = {up = true} end
        if dt >= 45 and read(0x074C) == 0x02 and (dt % 8) < 2 then btn = {b = true} end
        if dt > 50 and read(0x7FFD) == 1 then
            phase = 'trigger_1_1_clear'
            phaseStart = frame
        elseif dt > 420 then
            check(false, 'Timed out re-entering SML for 1-1 win test')
            finish()
        end

    elseif phase == 'trigger_1_1_clear' then
        local dt = frame - phaseStart
        if dt == 100 then
            write(0x03B3, 0x05) -- enter 1-1 stage clear
        elseif dt == 110 then
            check(read(0x7FFE) == 1, string.format('1-1 clear latched PORTAL_WIN_FLAG=1 (7FFE=%02X)', read(0x7FFE)))
            write(0x03B3, 0x12) -- finish clear -> trigger auto-return
        elseif dt > 115 then
            local nmi = read(0xFFFA) + read(0xFFFB) * 256
            if nmi == 0xC07B then
                check(read(0x63BC) == 1, string.format('Beating 1-1 auto-returned with reward 63BC=%02X', read(0x63BC)))
                finish()
            elseif dt > 250 then
                check(false, string.format('Timed out on 1-1 win auto-return (nmi=%04X)', nmi))
                finish()
            end
        end
    end
end, emu.eventType.endFrame)
