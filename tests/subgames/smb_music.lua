-- Verify SMB1 area & event music selection across Overworld, Underground, Underwater, Castle, Cloud, Starman, Death, and Hurry Up.
local mem = emu.memType.nesMemory
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end

local report = assert(io.open(OUTPUT_DIR .. '/smb-music.txt', 'w'))
local errors = 0
local function check(cond, msg)
    report:write((cond and 'PASS ' or 'FAIL ') .. msg .. '\n')
    if not cond then errors = errors + 1 end
end

local function musicPtr()
    return r(0x00F5) + r(0x00F6) * 256
end

local frame = 0
local phase = 'boot'
local pStart = 0
local task3Frames = 0
local inp = {}
local done = false

local function setPhase(p)
    phase = p
    pStart = frame
    task3Frames = 0
end

local function finish()
    done = true
    report:write(errors == 0 and 'RESULT PASS\n' or 'RESULT FAIL\n')
    report:close()
    emu.stop(errors == 0 and 0 or 1)
end

-- Load a world/level/area through SMB1's own area loader ($0770=1, $0772=0)
local function loadLevel(world, level, area, areaPtr, areaType)
    w(0x075F, world)
    w(0x075C, level)
    w(0x0760, area)
    w(0x0750, areaPtr)
    w(0x074E, areaType)
    w(0x0743, 0x00) -- CloudTypeOverride = 0
    w(0x0710, 0x00) -- PlayerEntranceCtrl = normal
    w(0x0752, 0x00) -- AltEntranceControl = 0
    w(0x07A0, 0x01) -- fast ScreenTimer
    w(0x0772, 0x00)
    w(0x0770, 0x01)
end

emu.addEventCallback(function()
    emu.setInput(inp, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    local elapsed = frame - pStart
    inp = {}

    if phase == 'boot' then
        if frame == 45 then
            setPhase('start_1_1')
        end

    elseif phase == 'start_1_1' then
        if elapsed < 4 then inp = {start = true} end
        if r(0x0770) == 1 and r(0x0772) == 3 then
            task3Frames = task3Frames + 1
            if task3Frames == 10 then
                local f4, ptr = r(0x00F4), musicPtr()
                check(r(0x074E) == 1, '1-1 Overworld AreaType=1 (got ' .. r(0x074E) .. ')')
                check(f4 == 0x01, string.format('1-1 Overworld AreaMusicBuffer=$01 (got %02X)', f4))
                check(ptr == 0xFAF9, string.format('1-1 Overworld MusicDataPtr=$FAF9 (got %04X)', ptr))
                -- Load World 1-2 (Underground: AreaPointer=$C0, AreaType=2)
                loadLevel(0, 1, 2, 0xC0, 2)
                setPhase('wait_1_2')
            end
        elseif elapsed > 360 then
            check(false, 'Entered 1-1 gameplay')
            finish()
        end

    elseif phase == 'wait_1_2' then
        if r(0x0770) == 1 and r(0x0772) == 3 then
            task3Frames = task3Frames + 1
            if task3Frames == 10 then
                local f4, ptr = r(0x00F4), musicPtr()
                check(r(0x074E) == 2, '1-2 Underground AreaType=2 (got ' .. r(0x074E) .. ')')
                check(f4 == 0x04, string.format('1-2 Underground AreaMusicBuffer=$04 (got %02X)', f4))
                check(ptr == 0xFD11, string.format('1-2 Underground MusicDataPtr=$FD11 (got %04X)', ptr))
                -- Trigger Hurry Up ($FC = $40) while Underground and verify Underground resumes afterwards
                w(0x00FC, 0x40)
                setPhase('wait_hurry_start')
            end
        elseif elapsed > 360 then
            check(false, 'Entered 1-2 Underground gameplay')
            finish()
        end

    elseif phase == 'wait_hurry_start' then
        if r(0x07B1) == 0x40 and elapsed > 5 then
            check(musicPtr() == 0xFC72, string.format('Hurry Up MusicDataPtr=$FC72 (got %04X)', musicPtr()))
            check(r(0x07C5) == 0x04, string.format('Hurry Up saved Underground $07C5=$04 (got %02X)', r(0x07C5)))
            setPhase('wait_hurry_resume')
        elseif elapsed > 60 then
            check(false, 'Hurry Up started')
            finish()
        end

    elseif phase == 'wait_hurry_resume' then
        if r(0x07B1) == 0x00 and r(0x00F4) ~= 0x00 then
            local f4, ptr = r(0x00F4), musicPtr()
            check(f4 == 0x04, string.format('Post-Hurry Underground AreaMusicBuffer=$04 (got %02X)', f4))
            check(ptr == 0xFD11, string.format('Post-Hurry Underground MusicDataPtr=$FD11 (got %04X)', ptr))
            -- Load World 2-2 (Underwater: AreaPointer=$01, AreaType=0)
            loadLevel(1, 1, 2, 0x01, 0)
            setPhase('wait_2_2')
        elseif elapsed > 600 then
            check(false, string.format('Resumed Underground after Hurry Up ($07B1=%02X $F4=%02X)', r(0x07B1), r(0x00F4)))
            finish()
        end

    elseif phase == 'wait_2_2' then
        if r(0x0770) == 1 and r(0x0772) == 3 then
            task3Frames = task3Frames + 1
            if task3Frames == 10 then
                local f4, ptr = r(0x00F4), musicPtr()
                check(r(0x074E) == 0, '2-2 Underwater AreaType=0 (got ' .. r(0x074E) .. ')')
                check(f4 == 0x02, string.format('2-2 Underwater AreaMusicBuffer=$02 (got %02X)', f4))
                check(ptr == 0xFD52, string.format('2-2 Underwater MusicDataPtr=$FD52 (got %04X)', ptr))
                -- Load World 1-4 (Castle: AreaPointer=$60, AreaType=3)
                loadLevel(0, 3, 4, 0x60, 3)
                setPhase('wait_1_4')
            end
        elseif elapsed > 360 then
            check(false, 'Entered 2-2 Underwater gameplay')
            finish()
        end

    elseif phase == 'wait_1_4' then
        if r(0x0770) == 1 and r(0x0772) == 3 then
            task3Frames = task3Frames + 1
            if task3Frames == 10 then
                local f4, ptr = r(0x00F4), musicPtr()
                check(r(0x074E) == 3, '1-4 Castle AreaType=3 (got ' .. r(0x074E) .. ')')
                check(f4 == 0x08, string.format('1-4 Castle AreaMusicBuffer=$08 (got %02X)', f4))
                check(ptr == 0xFBA4, string.format('1-4 Castle MusicDataPtr=$FBA4 (got %04X)', ptr))
                -- Test Cloud / Coin Heaven ($0743 != 0 -> $10) via GetAreaMusic ($0743=1, queue via $FB=$10)
                w(0x00FB, 0x10)
                setPhase('wait_cloud')
            end
        elseif elapsed > 360 then
            check(false, 'Entered 1-4 Castle gameplay')
            finish()
        end

    elseif phase == 'wait_cloud' then
        if elapsed == 10 then
            check(r(0x00F4) == 0x10, string.format('Cloud AreaMusicBuffer=$10 (got %02X)', r(0x00F4)))
            check(musicPtr() == 0xF9B8, string.format('Cloud MusicDataPtr=$F9B8 (got %04X)', musicPtr()))
            -- Test Starman ($FB = $40)
            w(0x00FB, 0x40)
            setPhase('wait_starman')
        end

    elseif phase == 'wait_starman' then
        if elapsed == 10 then
            check(r(0x00F4) == 0x40, string.format('Starman AreaMusicBuffer=$40 (got %02X)', r(0x00F4)))
            check(musicPtr() == 0xF9B8, string.format('Starman MusicDataPtr=$F9B8 (got %04X)', musicPtr()))
            -- Test Death music ($FC = $01, calls $F4A7 + $F571)
            w(0x00FC, 0x01)
            setPhase('wait_death')
        end

    elseif phase == 'wait_death' then
        if elapsed == 10 then
            check(r(0x07B1) == 0x01, string.format('Death EventMusicBuffer=$01 (got %02X)', r(0x07B1)))
            check(musicPtr() == 0xFB72, string.format('Death MusicDataPtr=$FB72 (got %04X)', musicPtr()))
            -- Test Flagpole / End of Level ($FC = $20), WinCastle ($FC = $08), GameOver ($FC = $02), Victory ($FC = $04)
            w(0x00FC, 0x20)
            setPhase('wait_flagpole')
        end

    elseif phase == 'wait_flagpole' then
        if elapsed == 10 then
            check(r(0x07B1) == 0x20, string.format('Flagpole EventMusicBuffer=$20 (got %02X)', r(0x07B1)))
            check(musicPtr() == 0xFCB0, string.format('Flagpole MusicDataPtr=$FCB0 (got %04X)', musicPtr()))
            w(0x00FC, 0x08)
            setPhase('wait_wincastle')
        end

    elseif phase == 'wait_wincastle' then
        if elapsed == 10 then
            check(r(0x07B1) == 0x08, string.format('WinCastle EventMusicBuffer=$08 (got %02X)', r(0x07B1)))
            check(musicPtr() == 0xFE51, string.format('WinCastle MusicDataPtr=$FE51 (got %04X)', musicPtr()))
            w(0x00FC, 0x02)
            setPhase('wait_gameover')
        end

    elseif phase == 'wait_gameover' then
        if elapsed == 10 then
            check(r(0x07B1) == 0x02, string.format('GameOver EventMusicBuffer=$02 (got %02X)', r(0x07B1)))
            check(musicPtr() == 0xFC45, string.format('GameOver MusicDataPtr=$FC45 (got %04X)', musicPtr()))
            w(0x00FC, 0x04)
            setPhase('wait_victory')
        end

    elseif phase == 'wait_victory' then
        if elapsed == 10 then
            check(r(0x07B1) == 0x04, string.format('Victory EventMusicBuffer=$04 (got %02X)', r(0x07B1)))
            check(musicPtr() == 0xFEC8, string.format('Victory MusicDataPtr=$FEC8 (got %04X)', musicPtr()))
            -- Test Pipe Intro ($FB = $20)
            w(0x00FB, 0x20)
            setPhase('wait_pipeintro')
        end

    elseif phase == 'wait_pipeintro' then
        if elapsed == 10 then
            check(r(0x00F4) == 0x20, string.format('PipeIntro AreaMusicBuffer=$20 (got %02X)', r(0x00F4)))
            check(musicPtr() == 0xFAF9, string.format('PipeIntro MusicDataPtr=$FAF9 (got %04X)', musicPtr()))
            -- Test Underground ($FB = $04) while roar timer active (SfxWrite4015X DMC bit preservation + A preservation)
            w(0x7C00, 30)
            w(0x00FB, 0x04)
            setPhase('wait_underground_roar')
        end

    elseif phase == 'wait_underground_roar' then
        if elapsed == 10 then
            check(r(0x00F4) == 0x04, string.format('Underground-during-roar AreaMusicBuffer=$04 (got %02X)', r(0x00F4)))
            check(musicPtr() == 0xFD11, string.format('Underground-during-roar MusicDataPtr=$FD11 (got %04X)', musicPtr()))
            finish()
        end
    end
end, emu.eventType.endFrame)
