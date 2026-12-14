-- Verify Parapa Palace end-of-level structure, auto-jumps, offscreen right walk, and level advance in Super Barba Bros.
local mem = emu.memType.nesMemory
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end

local report = assert(io.open(OUTPUT_DIR .. '/smb-palace-end.txt', 'w'))
local errors = 0
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not cond then errors = errors + 1 end
end

local function saveShot(name)
    local png = emu.takeScreenshot()
    local f = assert(io.open(OUTPUT_DIR .. '/' .. name, 'wb'))
    f:write(png)
    f:close()
end

local frame = 0
local phase = 'boot'
local curInput = {}
local sawFlagSlide = false
local sawEndLevel = false
local jumpCount = 0
local minY = 255
local prevY = 255
local jumpingUp = false
local sawOffscreen = false
local shotPalace = false
local shotJump = false

emu.addEventCallback(function()
    emu.setInput(curInput, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    frame = frame + 1
    if phase == 'boot' then
        if frame >= 90 and frame < 100 then
            curInput = {start = true}
        elseif frame >= 100 then
            curInput = {}
            phase = 'wait_play'
        end
    elseif phase == 'wait_play' then
        if r(0x0770) == 1 and r(0x0772) == 3 and r(0x000E) == 8 then
            phase = 'run_to_flag'
        elseif frame > 400 then
            check(false, 'Timed out waiting for 1-1 start')
            phase = 'done'
        end
    elseif phase == 'run_to_flag' then
        w(0x079E, 0x10) -- star invincibility while gliding to flagpole
        local sub = r(0x000E)
        if sub == 4 then
            sawFlagSlide = true
            curInput = {}
            phase = 'end_walk'
        else
            local curPos = r(0x006D) * 256 + r(0x0086)
            local snapped = false
            for s = 0, 4 do
                if r(0x000F + s) ~= 0 and r(0x0016 + s) == 0x31 then
                    local fx = r(0x006E + s) * 256 + r(0x0087 + s)
                    if curPos >= fx - 24 then
                        local tx = fx - 2
                        w(0x006D, math.floor(tx / 256))
                        w(0x0086, tx % 256)
                        w(0x00B5, 0x01)
                        w(0x00CE, 0x10)
                        w(0x009F, 0x00)
                        w(0x0057, 0x08)
                        curInput = {right = true}
                        snapped = true
                    end
                    break
                end
            end
            if not snapped then
                w(0x00B5, 0x01)
                w(0x00CE, 0x28)
                w(0x009F, 0x00)
                w(0x0057, 0x28)
                curInput = {right = true, b = true}
            end
            if frame > 2400 then
                saveShot('smb-palace-flag-timeout.png')
                check(false, 'Timed out reaching flagpole (sub=' .. sub .. ', page=' .. r(0x006D) .. ', x=' .. r(0x0086) .. ')')
                phase = 'done'
            end
        end
    elseif phase == 'end_walk' then
        local sub = r(0x000E)
        local y = r(0x00CE)
        local relX = r(0x03AD)
        local task = r(0x0746)
        if sub == 5 then
            if not sawEndLevel then
                sawEndLevel = true
                prevY = y
            end
            if y < minY then minY = y end
            if not shotPalace and relX > 0x58 then
                saveShot('smb-palace-1.png')
                shotPalace = true
            end
            if y < prevY - 1 then
                if not jumpingUp then
                    jumpingUp = true
                    jumpCount = jumpCount + 1
                end
            elseif y >= prevY then
                jumpingUp = false
            end
            if not shotJump and jumpCount >= 1 and minY <= 0x80 then
                saveShot('smb-palace-jump.png')
                shotJump = true
            end
            prevY = y
            if task >= 2 then
                sawOffscreen = true
            end
        end
        if r(0x0760) == 1 or r(0x074E) == 2 then
            check(sawFlagSlide, 'Reached flagpole slide ($0E=4)')
            check(sawEndLevel, 'Entered PlayerEndLevel ($0E=5)')
            check(jumpCount >= 1 and minY <= 0x80, 'Barba jumped onto palace top platform (jumps=' .. jumpCount .. ', minY=' .. minY .. ')')
            check(sawOffscreen, 'Barba walked offscreen right and triggered timer countdown ($0746>=2)')
            check(true, 'Level advanced to 1-2')
            phase = 'done'
        elseif frame > 3400 then
            saveShot('smb-palace-timeout.png')
            check(sawFlagSlide, 'Reached flagpole slide ($0E=4)')
            check(sawEndLevel, 'Entered PlayerEndLevel ($0E=5)')
            check(jumpCount >= 1 and minY <= 0x80, 'Barba jumped onto palace top platform (jumps=' .. jumpCount .. ', minY=' .. minY .. ')')
            check(sawOffscreen, 'Barba walked offscreen right (relX=' .. relX .. ', task=' .. task .. ')')
            check(false, string.format('Timed out waiting for 1-2 (lvl=%d area=%d sub=%d task=%d 6D=%02X 071A=%02X 071C=%02X 03C4=%02X 0490=%02X 1D=%d 06FC=%02X jtmr=%d 0747=%02X B5=%02X 070B=%02X fc=%02X)', r(0x0760), r(0x074E), sub, task, r(0x006D), r(0x071A), r(0x071C), r(0x03C4), r(0x0490), r(0x001D), r(0x06FC), r(0x7C1F), r(0x0747), r(0x00B5), r(0x070B), r(0x0009)))
            phase = 'done'
        end
    elseif phase == 'done' then
        phase = 'stopped'
        report:write('RESULT ' .. (errors == 0 and 'PASS' or 'FAIL') .. '\n')
        report:close()
        emu.stop(errors == 0 and 0 or 1)
    end
end, emu.eventType.endFrame)
