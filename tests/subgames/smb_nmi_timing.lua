-- Verify Super Barba Bros. never triggers late mid-VBlank NMIs or mid-frame PPU writes under heavy World 1-1 load.
local mem = emu.memType.nesMemory
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end

local report = assert(io.open(OUTPUT_DIR .. '/smb-nmi-timing.txt', 'w'))
local errors = 0
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not cond then errors = errors + 1 end
end

local frame = 0
local phase = 'boot'
local pStart = 0
local inp = {}
local done = false

local lateNmi = 0
local midFramePpu = 0
local lateSpr0 = 0
local nmiExitCount = 0

emu.addMemoryCallback(function()
    if done then return end
    if r(0x0770) == 1 and r(0x0772) == 3 then
        local st = emu.getState()
        local sl = st['ppu.scanline']
        if sl ~= 241 then
            lateNmi = lateNmi + 1
            if lateNmi <= 5 then
                report:write(string.format('DIAG late_nmi phase=%s frame=%d sl=%d cyc=%d\n', phase, frame, sl, st['ppu.cycle']))
            end
        end
    end
end, emu.callbackType.exec, 0x7800)

emu.addMemoryCallback(function()
    if done then return end
    if r(0x0770) == 1 and r(0x0772) == 3 then
        nmiExitCount = nmiExitCount + 1
    end
end, emu.callbackType.exec, 0x7A80)

for _, addr in ipairs({0x2006, 0x2007, 0x4014}) do
    emu.addMemoryCallback(function(a, v)
        if done then return end
        if r(0x0770) == 1 and r(0x0772) == 3 then
            local st = emu.getState()
            local sl = st['ppu.scanline']
            if sl >= 0 and sl < 240 then
                midFramePpu = midFramePpu + 1
                if midFramePpu <= 5 then
                    report:write(string.format('DIAG midframe_ppu phase=%s frame=%d addr=$%04X sl=%d pc=$%04X\n', phase, frame, a, sl, st['cpu.pc']))
                end
            end
        end
    end, emu.callbackType.write, addr)
end

emu.addMemoryCallback(function()
    if done then return end
    if r(0x0770) == 1 and r(0x0772) == 3 then
        local st = emu.getState()
        if st['ppu.scanline'] > 33 then
            lateSpr0 = lateSpr0 + 1
        end
    end
end, emu.callbackType.exec, 0x815C)

emu.addEventCallback(function()
    emu.setInput(inp, 0)
end, emu.eventType.inputPolled)

local function spawnBusyBots()
    local wxBase = r(0x006D) * 256 + r(0x0086)
    for s = 0, 4 do
        w(0x000F + s, 1)
        w(0x0016 + s, 0x06)
        w(0x001E + s, 0)
        local wx = wxBase + 20 + s * 22
        w(0x006E + s, math.floor(wx / 256))
        w(0x0087 + s, wx % 256)
        w(0x00B6 + s, 1)
        w(0x00CF + s, 0xB0)
        w(0x0046 + s, 2)
        w(0x03C5 + s, 1)
    end
end

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    local elapsed = frame - pStart
    inp = {}

    if phase == 'boot' then
        if frame >= 35 and frame <= 38 then inp = {start = true} end
        if r(0x0770) == 1 and r(0x0772) == 3 then
            phase = 'small_busy'
            pStart = frame
        elseif frame > 240 then
            check(false, 'Entered 1-1 gameplay')
            done = true
            report:write('RESULT FAIL\n')
            report:close()
            emu.stop(1)
        end

    elseif phase == 'small_busy' then
        w(0x079E, 0x10)
        inp = {right = true, b = true}
        if (elapsed % 40) < 12 then inp.a = true end
        if elapsed == 30 or elapsed == 180 then spawnBusyBots() end
        if elapsed >= 320 then
            check(nmiExitCount >= 240, 'Small Wyrmling 1-1 ran >=240 NMI exits (got ' .. nmiExitCount .. ')')
            check(lateNmi == 0, 'Small Wyrmling busy 1-1 triggered 0 late NMIs (got ' .. lateNmi .. ')')
            check(midFramePpu == 0, 'Small Wyrmling busy 1-1 had 0 mid-frame $2006/$2007/$4014 writes (got ' .. midFramePpu .. ')')
            check(lateSpr0 == 0, 'Small Wyrmling busy 1-1 had 0 late Sprite 0 splits (got ' .. lateSpr0 .. ')')
            lateNmi, midFramePpu, lateSpr0, nmiExitCount = 0, 0, 0, 0
            w(0x0754, 0)
            w(0x0756, 2)
            phase = 'inferno_busy'
            pStart = frame
        end

    elseif phase == 'inferno_busy' then
        w(0x079E, 0x10)
        inp = {right = true}
        if (elapsed % 6) < 3 then inp.b = true end
        if (elapsed % 40) < 12 then inp.a = true end
        if elapsed == 30 or elapsed == 180 then spawnBusyBots() end
        if elapsed >= 320 then
            check(nmiExitCount >= 180, 'Inferno Barba 1-1 ran >=180 NMI exits (got ' .. nmiExitCount .. ')')
            check(lateNmi == 0, 'Inferno Barba busy 1-1 triggered 0 late NMIs (got ' .. lateNmi .. ')')
            check(midFramePpu == 0, 'Inferno Barba busy 1-1 had 0 mid-frame $2006/$2007/$4014 writes (got ' .. midFramePpu .. ')')
            check(lateSpr0 == 0, 'Inferno Barba busy 1-1 had 0 late Sprite 0 splits (got ' .. lateSpr0 .. ')')
            done = true
            report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
            report:close()
            emu.stop(errors == 0 and 0 or 1)
        end
    end
end, emu.eventType.endFrame)
