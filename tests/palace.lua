-- Controlled room entry into the original Palace 6 lava arena. The test skips
-- the overworld journey; room construction, gravity and collision are real.
dofile(TEST_DIR..'/newgame.lua')
local frame=0
local mem=emu.memType.nesMemory
local function r(a)return emu.read(a,mem)end
local function w(a,v)emu.write(a,v,mem)end
local report=assert(io.open(OUTPUT_DIR..'/palace.txt','w'))
local contacts=0
local standingY=nil
local stable=true
local jumped=false
local airCleared=false
local decoyY=nil
local blastFrames=0
local blastRowsOk=true
local errors=0
local function check(ok,message)
    report:write((ok and 'PASS ' or 'FAIL ')..message..'\n')
    if not ok then errors=errors+1 end
end
emu.addMemoryCallback(function()if frame>1000 then contacts=contacts+1 end end,emu.callbackType.exec,0xE0A4)
emu.addEventCallback(function()
    local buttons=newGameInput(frame)
    buttons.right=(frame>=1300 and frame<1430)
    buttons.select=buttons.select or frame==1451
    buttons.down=(frame>=1486 and frame<1490)
    buttons.a=buttons.a or (frame>=1490 and frame<1510)
    emu.setInput(buttons,0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
    frame=frame+1
    if frame==1000 then
        w(0x707,4);w(0x706,2);w(0x769,4);w(0x561,0x33)
        w(0x568,5);w(0x56B,6);w(0x56C,1);w(0x701,0);w(0x75C,0);w(0x704,0)
        w(0x736,0);w(0x73D,0);w(0x726,1)
        w(0x774,255);w(0x784,8)
    end
    if frame>=1000 and frame%100==0 then
        report:write(string.format('%d mode %d world %d room %d bank %d y %d state %d\n',
            frame,r(0x736),r(0x707),r(0x561),r(0x769),r(0x29),r(0xB5)));report:flush()
    end
    if frame==1300 then
        screenshot('palace-lava-room')
        for page=0,3 do
            local count=0
            for offset=0,0xCF do if r(0x6000+page*0xD0+offset)==0x83 then count=count+1 end end
            report:write('lava page '..page..' count '..count..'\n')
        end
        check(r(0x736)==11 and r(0x76E)==24,'original Palace 6 room and graphics load')
    end
    if frame>=1450 and frame<1485 then
        if not standingY then standingY=r(0x29) end
        if math.abs(r(0x29)-standingY)>1 then stable=false end
    end
    if frame==1450 then
        w(0x648B,0x57); w(0x648F,0x81)
        w(0x749,8); w(0x74A,0); w(0x773,255); w(0x778,7)
    end
    if frame==1460 then
        decoyY=r(0x6687)
        check((r(0x6680)&1)~=0 and r(0x669E)==16,'casting DECOY on real lava snapshots the submerged pose')
        check(r(0x2E4)==decoyY+16 and r(0x2E8)==decoyY+16 and r(0x2EC)>=0xF0 and r(0x2F0)>=0xF0,
            'submerged DECOY keeps its neck visible and hides its bottom row')
        w(0x6684,62)
    end
    if frame==1465 then
        check(r(0x2F4)==decoyY-25,'submerged DECOY countdown follows its lowered head')
        screenshot('decoy-on-lava')
    end
    if frame==1485 then
        screenshot('barba-on-lava')
        check(contacts>10 and r(0xB5)==1,'repeated lava contact leaves player alive')
        check(stable and r(0x479)==0,'dragon settles on lava surface without sinking')
        check((r(0x5F6)&4)~=0,'standing on lava sets submerged geometry bit')
        check((r(0x20E)&0x20)==0,'standing lava neck stays in front of background bricks')
    end
    if frame==1489 then
        screenshot('barba-lava-crouch')
        check((r(0x5F6)&6)==0 and r(0x20C)<0xF8,'crouching on lava keeps full head row above lava')
        check(r(0x6487)==0,'crouching on lava hides encounter trail')
    end
    if frame>=1490 and frame<1530 and r(0x29)<standingY-4 then
        jumped=true
        if (r(0x5F6)&4)==0 then airCleared=true end
    end
    if frame==1502 then
        check(r(0x479)~=0 and (r(0x6680)&1)~=0 and r(0x2EC)>=0xF0 and r(0x2F0)>=0xF0,
            'DECOY stays submerged at the cast point when Barba jumps')
        w(0x6684,1)
    end
    local pop=r(0x66D4)
    if frame>1502 and pop>=1 and pop<=11 then
        local age=11-pop
        blastFrames=blastFrames+1
        blastRowsOk=blastRowsOk and r(0x2D8)==decoyY+16-2*age and r(0x2E0)==decoyY+16-2*age
            and r(0x2E4)==decoyY+16 and r(0x2E8)==decoyY+16 and r(0x2EC)==0xF8 and r(0x2F0)==0xF8
        if age==5 then screenshot('decoy-lava-blast') end
    end
    if frame==1580 then
        screenshot('barba-lava-after-jump')
        check(jumped and airCleared,'jump lifts dragon out of lava and clears submerged pose')
        check(r(0xB5)==1 and r(0x736)==11,'player survives jump and return to lava')
        check(blastFrames>=11 and blastRowsOk,'lava DECOY shockwaves spread from chest height with both downward pieces hidden')
        report:write('hazard contacts '..contacts..'\nRESULT '..(errors==0 and 'PASS' or 'FAIL')..'\n')
        report:close();stopScenario(errors==0 and 0 or 1)
    end
end,emu.eventType.endFrame)
