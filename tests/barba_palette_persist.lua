-- Verify Barba's chosen Dragon Color (PALETTE_SEL = 1: Ember $06/$16/$28)
-- persists across Options, Overworld, Side-View, Spell Flash, Lives Remaining, and File Select.
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local ppu = emu.memType.nesPpuMemory
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end
local function rp(a) return emu.read(a, ppu) end

local report = assert(io.open(OUTPUT_DIR .. '/barba_palette_persist.txt', 'w'))
local errors = 0
local function check(ok, msg)
    report:write((ok and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not ok then errors = errors + 1 end
end

local function checkEmberPpu(label)
    local c1, c2, c3 = rp(0x3F11), rp(0x3F12), rp(0x3F13)
    check(c1 == 0x06 and c2 == 0x16 and c3 == 0x28,
        string.format('%s PPU $3F11..$3F13 ($%02X/$%02X/$%02X)', label, c1, c2, c3))
end

local function checkEmberWram(label)
    local c1, c2, c3 = r(0x69D2), r(0x69D8), r(0x69DE)
    check(c1 == 0x06 and c2 == 0x16 and c3 == 0x28,
        string.format('%s WRAM $69D2/$69D8/$69DE ($%02X/$%02X/$%02X)', label, c1, c2, c3))
end

local frame = 0
local phase = 'boot'
local age = 0
local held = {}

emu.addEventCallback(function()
    local b = newGameInput(frame)
    if phase ~= 'boot' then
        b = {start=false,select=false,a=false,b=false,up=false,down=false,left=false,right=false}
        if held.start then b.start = true end
        if held.b then b.b = true end
        if held.a then b.a = true end
        if held.down then b.down = true end
        if held.left then b.left = true end
        if held.right then b.right = true end
    end
    emu.setInput(b, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if phase == 'done' then return end
    frame = frame + 1
    age = age + 1
    held = {}

    if phase == 'boot' then
        if frame >= 1000 and r(0x0736) == 0x0B and r(0x074C) == 0 then
            held.start = true
            phase = 'wait_pause'; age = 0
        end
    elseif phase == 'wait_pause' then
        if r(0x0524) == 5 and r(0x6697) == 2 then
            held.b = true
            phase = 'wait_opt'; age = 0
        elseif age > 120 then
            check(false, 'Pause menu opened'); report:close(); stopScenario(1); return
        end
    elseif phase == 'wait_opt' then
        if r(0x0524) == 5 and r(0x6697) == 4 then
            held.down = true
            phase = 'step_1'; age = 0
        elseif age > 120 then
            check(false, 'Options menu opened'); report:close(); stopScenario(1); return
        end
    elseif phase == 'step_1' or phase == 'step_2' or phase == 'step_3' or phase == 'step_4' then
        if age == 3 and r(0x0524) == 5 then
            if phase == 'step_4' then
                held.a = true
                phase = 'set_ember'; age = 0
            else
                held.down = true
                local nextMap = {step_1='step_2', step_2='step_3', step_3='step_4'}
                phase = nextMap[phase]; age = 0
            end
        end
    elseif phase == 'set_ember' then
        if age == 15 then
            check(r(0x6845) == 1, 'PALETTE_SEL set to 1 (Ember)')
            checkEmberPpu('Options live')
            checkEmberWram('Options live')
            held.start = true
            phase = 'close_pause'; age = 0
        end
    elseif phase == 'close_pause' then
        if r(0x0524) == 0 and r(0x6697) == 0 then
            phase = 'exit_castle'; age = 0
        elseif age > 120 then
            check(false, 'Pause closed'); report:close(); stopScenario(1); return
        end
    elseif phase == 'exit_castle' then
        held.left = true
        if r(0x0736) == 0x05 and r(0x0726) == 0 then
            phase = 'check_ow'; age = 0
        elseif age > 400 then
            check(false, 'Exited North Castle to Overworld'); phase = 'done'; report:close(); stopScenario(1); return
        end
    elseif phase == 'check_ow' then
        if age == 2 then
            checkEmberPpu('Overworld unblank')
            phase = 'walk_ow'; age = 0
        end
    elseif phase == 'walk_ow' then
        -- Walk right back into North Castle (or an encounter) to test side-view entry
        held.right = true
        if r(0x0736) == 0x0B and r(0x0726) == 0 and age > 10 then
            checkEmberPpu('Side-view entry')
            checkEmberWram('Side-view entry')
            -- Trigger a spell flash ($074B = 4) and verify restore
            w(0x074B, 4)
            phase = 'wait_flash'; age = 0
        elseif age > 400 then
            check(false, 'Re-entered side-view room'); report:close(); stopScenario(1); return
        end
    elseif phase == 'wait_flash' then
        if age == 12 then
            checkEmberPpu('Post-flash restore')
            -- Trigger death -> Lives Remaining screen ($076C = 6)
            w(0x0774, 0)
            w(0x0494, 1)
            phase = 'wait_lives'; age = 0
        end
    elseif phase == 'wait_lives' then
        if r(0x076C) == 6 and r(0x0726) == 0 and r(0x0501) > 0 and r(0x0501) < 0x68 then
            checkEmberPpu('Lives Remaining screen')
            -- Reset and check File Select screen with saved Ember palette
            emu.reset()
            phase = 'wait_title'; age = 0
        elseif age > 300 then
            check(false, 'Reached Lives Remaining screen'); report:close(); stopScenario(1); return
        end
    elseif phase == 'wait_title' then
        if age == 100 then
            held.start = true
            phase = 'wait_fileselect'; age = 0
        end
    elseif phase == 'wait_fileselect' then
        if age > 20 and r(0x0726) == 0 and r(0x073B) == 2 then
            checkEmberPpu('File Select screen')
            report:write('RESULT ' .. (errors == 0 and 'PASS' or 'FAIL') .. '\n')
            phase = 'done'; report:close(); stopScenario(errors == 0 and 0 or 1); return
        elseif age > 240 then
            check(false, 'Reached File Select screen'); phase = 'done'; report:close(); stopScenario(1); return
        end
    end
end, emu.eventType.endFrame)
