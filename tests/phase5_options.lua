-- Phase 5A: Pause Options Menu, Manual Barba Palette Picker, Run Stats & Live Telemetry.
dofile(TEST_DIR .. '/newgame.lua')
local mem = emu.memType.nesMemory
local ppu = emu.memType.nesPpuMemory
local function r(a) return emu.read(a, mem) end
local function rp(a) return emu.read(a, ppu) end
local report = assert(io.open(OUTPUT_DIR .. '/phase5_options.txt', 'w'))
local errors = 0
local function check(ok, msg)
    report:write((ok and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not ok then errors = errors + 1 end
end

local frame = 0
local phase = 'boot'
local age = 0
local held = {}
local srBeforePause, srAfterPause
local savedAttrs = {}

local function countMatches(seq)
    local n = 0
    for _, base in ipairs({0x2000, 0x2400}) do
        for a = base, base + 0x3BF - #seq do
            local hit = true
            for i, v in ipairs(seq) do
                if rp(a + i - 1) ~= v then hit = false; break end
            end
            if hit then n = n + 1 end
        end
    end
    return n
end

local function contains(seq)
    return countMatches(seq) > 0
end

local function countJarCursors()
    return countMatches({0xFA})
end

emu.addEventCallback(function()
    local b = newGameInput(frame)
    if phase ~= 'boot' then
        b = {start=false,select=false,a=false,b=false,up=false,down=false,left=false,right=false}
        if held.start then b.start = true end
        if held.b then b.b = true end
        if held.a then b.a = true end
        if held.down then b.down = true end
        if held.select then b.select = true end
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
            check(r(0x6844) == 0x0D, string.format('OPT_FLAGS default $0D (got $%02X)', r(0x6844)))
            check(r(0x6845) == 0x00, string.format('PALETTE_SEL default $00 (got $%02X)', r(0x6845)))
            check(r(0x6846) == 0xFF, string.format('PALETTE_UNLOCK_MASK $FF (got $%02X)', r(0x6846)))
            phase = 'tick_check'; age = 0
            srBeforePause = r(0x6856) + r(0x6857) * 60
        end
    elseif phase == 'tick_check' then
        if age == 30 then
            local srNow = r(0x6856) + r(0x6857) * 60
            check(srNow > srBeforePause, string.format('SPEEDRUN_FRAMES advances in active play (%d -> %d)', srBeforePause, srNow))
            held.start = true
            phase = 'wait_pause'; age = 0
        end
    elseif phase == 'wait_pause' then
        if r(0x0524) == 5 and r(0x6697) == 2 then
            srBeforePause = r(0x6856) + r(0x6857) * 60
            for _, base in ipairs({0x23C0, 0x27C0}) do
                for i = 0, 63 do
                    savedAttrs[base + i] = rp(base + i)
                end
            end
            held.b = true
            phase = 'wait_opt'; age = 0
        elseif age > 120 then
            check(false, 'Pause menu opened'); report:close(); stopScenario(1); return
        end
    elseif phase == 'wait_opt' then
        if r(0x0524) == 5 and r(0x6697) == 4 and r(0x6781) == 0 then
            srAfterPause = r(0x6856) + r(0x6857) * 60
            check(srAfterPause == srBeforePause, string.format('SPEEDRUN_FRAMES frozen while paused (%d == %d)', srBeforePause, srAfterPause))
            -- Attribute tables must be 100% identical to Pause Spells (zero palette bleed outside box)
            local attrDiffs = 0
            for a, v in pairs(savedAttrs) do
                if rp(a) ~= v then attrDiffs = attrDiffs + 1 end
            end
            check(attrDiffs == 0, string.format('Zero attribute bleed outside Options box (diffs=%d)', attrDiffs))
            -- Key-item sprites ($0204..$0220) hidden
            check(r(0x0204) >= 0xF0 and r(0x0220) >= 0xF0, 'Key-item sprites hidden in Options')
            -- "OPTIONS" ($E8,$E9,$ED,$E2,$E8,$E7,$EC) + all 5 distinct option labels visible once each
            check(contains({0xE8,0xE9,0xED,0xE2,0xE8,0xE7,0xEC}), 'OPTIONS header rendered')
            check(countMatches({0xE9,0xDA,0xE5,0xDA,0xDC,0xDE,0xF4,0xDC,0xE8,0xE7,0xED,0xCF}) == 1, 'PALACE CONT. rendered once')
            check(countMatches({0xEC,0xE9,0xDE,0xDE,0xDD,0xF4,0xED,0xE2,0xE6,0xDE,0xEB}) == 1, 'SPEED TIMER rendered once')
            check(countMatches({0xEA,0xEE,0xE2,0xDC,0xE4,0xF6,0xEC,0xF0,0xDA,0xE9}) == 1, 'QUICK-SWAP rendered once')
            check(countMatches({0xEC,0xDA,0xE6,0xE9,0xE5,0xDE,0xDD,0xF4,0xEB,0xE8,0xDA,0xEB}) == 1, 'SAMPLED ROAR rendered once')
            check(countMatches({0xDD,0xEB,0xDA,0xE0,0xE8,0xE7,0xF4,0xDC,0xE8,0xE5,0xE8,0xEB}) == 1, 'DRAGON COLOR rendered once')
            check(countJarCursors() == 1, string.format('Single jar cursor on row 0 (count=%d)', countJarCursors()))
            local png = emu.takeScreenshot()
            if png then
                local f = io.open(OUTPUT_DIR .. '/phase5-options-menu.png', 'wb')
                if f then f:write(png); f:close() end
            end
            -- Toggle row 0 (PALACE CONT.) with A
            held.a = true
            phase = 'toggled_opt0'; age = 0
        elseif age > 120 then
            check(false, 'Options menu opened via B'); report:close(); stopScenario(1); return
        end
    elseif phase == 'toggled_opt0' then
        if age == 25 and r(0x0524) == 5 then
            check((r(0x6844) & 0x01) == 0x00, string.format('OPT_FLAGS bit 0 toggled OFF ($%02X)', r(0x6844)))
            -- Step down 4 times to DRAGON COLOR (row 4)
            held.down = true
            phase = 'step_down_1'; age = 0
        end
    elseif phase == 'step_down_1' or phase == 'step_down_2' or phase == 'step_down_3' or phase == 'step_down_4' then
        if age == 3 and r(0x0524) == 5 then
            local want = ({step_down_1=1, step_down_2=2, step_down_3=3, step_down_4=4})[phase]
            check(r(0x6699) == want, string.format('Cursor moved to row %d (slot=%d)', want, r(0x6699)))
            check(countJarCursors() == 1, string.format('Single jar cursor on row %d (count=%d)', want, countJarCursors()))
            if phase == 'step_down_4' then
                held.a = true
                phase = 'cycle_pal'; age = 0
            else
                held.down = true
                local nextMap = {step_down_1='step_down_2', step_down_2='step_down_3', step_down_3='step_down_4'}
                phase = nextMap[phase]; age = 0
            end
        end
    elseif phase == 'cycle_pal' then
        if age == 25 and r(0x0524) == 5 then
            check(r(0x6845) == 1, string.format('PALETTE_SEL cycled to 1 (EMBER), got %d', r(0x6845)))
            check(r(0x69D2) == 0x06 and r(0x69D8) == 0x16 and r(0x69DE) == 0x28,
                string.format('Ember palette in $69D2/$69D8/$69DE ($%02X/$%02X/$%02X)', r(0x69D2), r(0x69D8), r(0x69DE)))
            check(rp(0x3F11) == 0x06 and rp(0x3F12) == 0x16 and rp(0x3F13) == 0x28,
                string.format('Ember palette live in PPU $3F11..$3F13 ($%02X/$%02X/$%02X)', rp(0x3F11), rp(0x3F12), rp(0x3F13)))
            -- Press Select to flip to RUN STATS
            held.select = true
            phase = 'wait_stats'; age = 0
        end
    elseif phase == 'wait_stats' then
        if age > 5 and r(0x0524) == 5 and r(0x6781) == 1 then
            check(contains({0xEB,0xEE,0xE7,0xF4,0xEC,0xED,0xDA,0xED,0xEC}) ~= nil, 'RUN STATS header rendered')
            check(contains({0xDD,0xDE,0xDA,0xED,0xE1,0xEC}) ~= nil, 'DEATHS row rendered')
            check(contains({0xE9,0xDA,0xE5,0xDA,0xDC,0xDE,0xF4,0xD1}) ~= nil, 'PALACE 1 split row rendered')
            -- Press B to return to Spells
            held.b = true
            phase = 'wait_spells'; age = 0
        elseif age > 120 then
            check(false, 'Select flipped to RUN STATS'); report:close(); stopScenario(1); return
        end
    elseif phase == 'wait_spells' then
        if age > 5 and r(0x0524) == 5 and r(0x6697) == 2 then
            check(true, 'B returned to 2-column Spells menu')
            held.start = true
            phase = 'wait_close'; age = 0
        elseif age > 120 then
            check(false, 'B returned to Spells menu'); report:close(); stopScenario(1); return
        end
    elseif phase == 'wait_close' then
        if r(0x0524) == 0 and r(0x6697) == 0 then
            check(true, 'Start closed Pause cleanly back to side-view')
            report:write('RESULT ' .. (errors == 0 and 'PASS' or 'FAIL') .. '\n')
            phase = 'done'; report:close(); stopScenario(errors == 0 and 0 or 1); return
        elseif age > 120 then
            check(false, 'Start closed Pause cleanly'); report:close(); stopScenario(1); return
        end
    end
end, emu.eventType.endFrame)
