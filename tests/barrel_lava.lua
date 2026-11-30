-- Verify BARREL spell plunges into palace lava, sets behind-BG priority ($20),
-- triggers splash droplets ($669C), bobs back up slightly, and sinks/despawns.
dofile(TEST_DIR..'/newgame.lua')
local frame=0
local warped,settled,t0=false,nil,nil
local mem=emu.memType.nesMemory
local function r(a)return emu.read(a,mem)end
local function w(a,v)emu.write(a,v,mem)end
local report=assert(io.open(OUTPUT_DIR..'/barrel-lava.txt','w'))
local errors=0
local function check(ok,message)
    report:write((ok and 'PASS ' or 'FAIL ')..message..'\n')
    if not ok then errors=errors+1 end
end

local enteredSink=false
local sinkFrame=0
local splashSeen=false
local behindBgSeen=false
local maxPlungeY=0
local bobbedUp=false
local sankDeep=false
local despawned=false

emu.addEventCallback(function()
    local buttons=newGameInput(frame)
    if t0 then
        local dt=frame-t0
        buttons.right=(dt>=1 and dt<45)
        buttons.select=(dt>=48 and dt<51)
    end
    emu.setInput(buttons,0)
end,emu.eventType.inputPolled)

emu.addEventCallback(function()
    frame=frame+1
    if not warped and frame>=900 and r(0x736)==0x0B then
        warped=true
        w(0x707,4);w(0x706,2);w(0x769,4);w(0x561,0x33)
        w(0x568,5);w(0x56B,6);w(0x56C,1);w(0x701,0);w(0x75C,0);w(0x704,0)
        w(0x736,0);w(0x73D,0);w(0x726,1)
        return
    end
    if warped and not t0 and r(0x736)==0x0B and r(0x524)==0 then
        if not settled then settled=frame+15 end
        if frame<settled then return end
        t0=frame
        for s=0,5 do w(0xB6+s,0) end
        w(0x773,0xFF);w(0x774,0xFF);w(0x778,7)
        w(0x648B,0x57);w(0x63B3,1);w(0x63B5,1)
        w(0x749,11);w(0x74A,0)
    end
    if not t0 then
        if frame>1800 then
            check(false,'reached Palace 6 lava room')
            report:write('RESULT FAIL\n'); report:close(); emu.stop(1)
        end
        return
    end
    local dt=frame-t0
    if dt==46 then
        w(0x9F,1)
        w(0x749,11);w(0x74A,0)
    end
    if dt>=48 and dt<180 then
        local st=r(0x66D5)
        local tmr=r(0x6688)
        local dy=r(0x669B)
        if st==0x80 and tmr>0 then
            if not enteredSink then
                enteredSink=true
                sinkFrame=dt
            end
            if dt==sinkFrame+3 then screenshot('barrel-lava-splash') end
            if dt==sinkFrame+7 then screenshot('barrel-lava-bob') end
            if r(0x669C)>=0x80 and r(0x2F1)==0x8A and r(0x2D1)==0x8C then splashSeen=true end
            if (r(0x2DA)&0x20)~=0 and (r(0x2DE)&0x20)~=0 then behindBgSeen=true end
            if dy>maxPlungeY then maxPlungeY=dy end
            if maxPlungeY>=0xC6 and dy<maxPlungeY and not sankDeep then bobbedUp=true end
            if dy>=0xC8 and bobbedUp and not sankDeep then
                sankDeep=true
                screenshot('barrel-lava-sinking')
            end
        elseif enteredSink and tmr==0 then
            despawned=true
        end
    end
    if dt==180 then
        check(enteredSink,'BARREL enters lava sink state ($66D5=$80)')
        check(splashSeen,'BARREL triggers splash droplet burst ($669C>0)')
        check(behindBgSeen,'BARREL OAM sprites use behind-BG priority ($20)')
        check(bobbedUp,'BARREL splashes/bobs back up slightly after plunge')
        check(sankDeep,'BARREL sinks deep behind solid lava (>= $C8)')
        check(despawned,'BARREL despawns cleanly after submerging')
        report:write('RESULT '..(errors==0 and 'PASS' or 'FAIL')..'\n')
        report:close()
        emu.stop(errors==0 and 0 or 1)
    end
end,emu.eventType.endFrame)
