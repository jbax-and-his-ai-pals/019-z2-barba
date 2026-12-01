-- Verify Phase 3 Active Arcade Spells: DECOY, BARREL, LOCK + single-active exclusivity.
dofile(TEST_DIR..'/newgame.lua')
local m=emu.memType.nesMemory
local function r(a) return emu.read(a,m) end
local function w(a,v) emu.write(a,v,m) end
local frame,warped,t0,settled,errors=0,false,nil,nil,0
local f=assert(io.open(OUTPUT_DIR..'/arcade-spells-p3.txt','w'))
local function check(ok,msg)
    f:write((ok and 'PASS ' or 'FAIL ')..msg..'\n'); f:flush()
    if not ok then errors=errors+1 end
end

local decoySpriteSeen,decoyAggroLeft,decoyQuietSurvive,decoyCount3,decoyCount2,decoyCount1,decoyPopAnim,decoyKilled=false,false,false,false,false,false,false,false
local barrelMoved,barrelKilled=false,false
local lockClearedBarrel=false
local lockCrosshairSeen=false
local lockSteered=false
local lockY0=nil
local decoyPopFlipBad=false
local blastAttackFrame,blastTailFrame,blastTailPitch,emptyBlastCastSound=nil,nil,false,false
local crowdPhases={}
local trailPhases={}
local crowdFrame=false
local function checkCrowdOrder()
    local y=r(0x6687)-16
    local earlyFace,earlyBody,lateRoom,roomCount=0,0,0,0
    for slot=0x6550,0x65FC,4 do
        local tile,x=r(slot+1),r(slot+3)
        if slot<0x65D0 and r(slot+2)==0x42 and ((r(slot)==y+16 and (tile==7 or tile==9))
            or (r(slot)==y+32 and (tile==13 or tile==15))) then earlyBody=earlyBody+1 end
        if r(slot)==y then
            if slot<0x65D0 and tile<=5 and r(slot+2)==0x42 then earlyFace=earlyFace+1 end
            if x>=200 and x<=232 and (x-200)%8==0 and tile==0xC1+((x-200)//8)*2 then
                roomCount=roomCount+1
                if slot>=0x65D0 then lateRoom=lateRoom+1 end
            end
        end
    end
    local phase=r(0x12)&1
    local ok=roomCount==5 and ((phase==0 and earlyFace==3 and earlyBody==4 and lateRoom==5)
        or (phase==1 and earlyFace==0 and earlyBody==0))
    crowdPhases[phase]=ok and crowdPhases[phase]~=false
    local trail=trailSlots()
    local fullTrail=trail.near and trail.outer and trail.tip and trail.far
    trailPhases[phase]=fullTrail and trailPhases[phase]~=false and true or false
end
local function decoyHatPart(tile,dx)
    local head,lastHead=nil,0
    for slot=0x2D0,0x2E0,4 do
        if r(slot)<0xF0 and r(slot+1)<=0x04 then
            lastHead=slot
            if r(slot+1)==0x02 then head=slot end
        end
    end
    if not head then return false end
    for slot=lastHead+4,0x2FC,4 do
        if r(slot)==r(head)-5 and r(slot+1)==tile
            and r(slot+2)==r(head+2) and r(slot+3)==r(head+3)+dx then return true end
    end
    return false
end
-- DECOY digit lives only in a 1 KB R4 variant bank over the XP popup '7' pair $A6.
local ppu=emu.memType.nesPpuMemory
local DECOY_BASE={[0]=104,[2]=107,[4]=107,[8]=107,[10]=107,[12]=107,[16]=110,[18]=107,[20]=107,[22]=113,[24]=107}
local sevenVanilla,digitMapped,popupHidesDigit,popupSevenIntact,r4Restored=nil,false,false,false,false
local function pairBytes()
    local t={}
    for i=0,31 do t[#t+1]=emu.read(0x1A60+i,ppu) end
    return table.concat(t,',')
end
local function r4Bank() return math.floor(emu.getState()['mapper.chrMemoryOffset24']/1024) end
local function decoyBase() return DECOY_BASE[r(0x76E)&0xFE] end

local function input()
    local b=newGameInput(frame)
    if t0 then
        local dt=frame-t0
        b.select=(dt>=2 and dt<5) or (dt>=85 and dt<88) or (dt>=110 and dt<113) or dt==142
        b.b=(dt>=114 and dt<117)
    end
    emu.setInput(b,0)
end

local function tick()
    frame=frame+1
    if not warped and frame>=900 and r(0x736)==0x0B then
        warped=true
        w(0x707,3); w(0x706,0); w(0x769,3); w(0x561,5)
        w(0x701,0); w(0x75C,0); w(0x704,0); w(0x736,0); w(0x73D,0); w(0x726,1)
        return
    end
    if warped and not t0 and r(0x736)==0x0B and r(0x524)==0 then
        if not settled then settled=frame+15 end
        if frame<settled then return end
        t0=frame
        for s=0,5 do w(0xB6+s,0) end
        w(0x4D,120); w(0x3B,0); w(0x29,176); w(0x9F,1); w(0x5F,1)
        w(0x773,0xFF); w(0x778,7)
        w(0x648B,0x57); w(0x63B3,1); w(0x63B5,1)
        -- 1) DECOY (slot 8): Bot starts at 170 so decoy sprite is visible first, then moves onto 120
        w(0x749,8); w(0x74A,0)
        w(0xB6+1,1); w(0xA1+1,4); w(0xC2+1,4); w(0x4E+1,170); w(0x3C+1,0); w(0x2A+1,176); w(0x040E+1,0)
    end
    if not t0 then
        if frame>1800 then check(false,'reached Palace 3'); f:write('RESULT FAIL\n'); f:close(); emu.stop(1) end
        return
    end
    local dt=frame-t0
    if crowdFrame then
        checkCrowdOrder()
        crowdFrame=false
    end
    if dt==1 then sevenVanilla=pairBytes() end
    if dt==6 then
        -- Move Barba right of Bot (X=160, no camera scroll) while Decoy is left of Bot (X=120)
        w(0x4D,160); w(0x4E+1,140); w(0x60+1,1); w(0xA8+1,4); w(0x051B+1,0)
    end
    if dt>=7 and dt<12 then
        -- Bot (X=140) should face LEFT (2) toward Decoy at 120 rather than RIGHT (1) toward Barba at 160
        if r(0x60+1)==2 then decoyAggroLeft=true end
    end
    if dt==12 then w(0x4E+1,120); w(0x2A+1,176); w(0x71+1,0); w(0x057E+1,0) end
    if dt==14 then
        check(decoyHatPart(0x1C,-4) and decoyHatPart(0x5E,-11),'DECOY copies both Waldo Hat pieces facing right, behind all three head columns in OAM')
        w(0x669A,0)
    end
    if dt==15 then
        check(decoyHatPart(0x1C,4) and decoyHatPart(0x5E,11),'DECOY mirrors both Waldo Hat pieces facing left')
        w(0x648F,0x80)
    end
    if dt==16 then
        check(not decoyHatPart(0x1C,4) and not decoyHatPart(0x5E,11),'DECOY respects the unequipped Waldo Hat')
        w(0x648F,0x81); w(0x669A,0x40)
    end
    if dt==20 then
        -- Overlapping Bot during initial quiet second does NOT pop Decoy, and digit $02F4 is hidden
        if (r(0x6680)&0x01)~=0 and r(0x6684)>180 and r(0x2F4)>=0xF0 and r(0xB6+1)==1 then
            decoyQuietSurvive=true
        end
        w(0x6684,182)
    end
    local base=decoyBase()
    if dt==24 then
        if r(0x2F4)==r(0x6687)-41 and r(0x2F5)==0xA6 and base and r(0x6757)==base+2 then decoyCount3=true end
        f:write(string.format('INFO $076E=%02X base=%s cur=%d r4=%d\n',r(0x76E),tostring(base),r(0x6757),r4Bank()))
        w(0x6684,122)
    end
    if dt==25 then
        digitMapped=base~=nil and r4Bank()==r(0x6757) and pairBytes()~=sevenVanilla
    end
    if dt==28 then
        if r(0x2F4)<=140 and r(0x2F5)==0xA6 and base and r(0x6757)==base+1 then decoyCount2=true end
        -- A 70 XP score popup (index 8: '7','0') in slot 4 needs the real '7' glyph.
        w(0xB6+4,3); w(0x0414+4,8); w(0x0504+4,0x20); w(0x91+4,0x90); w(0x2A+4,100)
    end
    if dt==30 then popupHidesDigit=r(0x2F4)>=0xF0 and r(0x6757)==0 end
    if dt==31 then
        popupSevenIntact=r4Bank()~=nil and pairBytes()==sevenVanilla
        w(0xB6+4,0); w(0x6684,62)
    end
    if dt==34 then
        if r(0x2F4)<=140 and r(0x2F5)==0xA6 and base and r(0x6757)==base then decoyCount1=true end
        w(0x6684,2)
    end
    if dt==36 then w(0x4E+1,120); w(0x2A+1,176); w(0x71+1,0); w(0x057E+1,0) end
    if dt==78 then r4Restored=r(0x6757)==0 and pairBytes()==sevenVanilla end
    if dt>=5 and dt<82 then
        if r(0x2E0)<0xF0 then decoySpriteSeen=true end
        -- Up-right shockwave piece ($02E0): diagonal crescent with H-flip while the pop bank is
        -- mapped, else the $88 crescent facing right; never the old H+V strobe.
        if r(0x66D4)>0 and r(0x2E0)<0xF0 then
            local popBank=r(0x6757)>=116
            local tileOk=(popBank and r(0x2E1)==0xA6) or (not popBank and r(0x2E1)==0x88)
            if tileOk and (r(0x2E2)&0xC0)==0x40 then decoyPopAnim=true end
            if (r(0x2E2)&0x80)~=0 then decoyPopFlipBad=true end
        end
        if r(0xB6+1)~=1 then decoyKilled=true end
    end
    if dt==82 then
        check(decoySpriteSeen,'DECOY draws sprite in OAM $02E0')
        check(decoyAggroLeft,'DECOY redirects enemy facing ($DC91) toward Decoy instead of Barba')
        check(decoyQuietSurvive,'DECOY survives overlap during initial quiet second ($02F4 hidden)')
        check(crowdPhases[0] and crowdPhases[1],'DECOY face and torso share priority with five room sprites and preserve all entries')
        check(trailPhases[0] and trailPhases[1],'crowded frames keep both player torso columns and both tail-tip columns in OAM')
        check(decoyCount3 and decoyCount2 and decoyCount1,'DECOY displays the raised 3, 2, 1 countdown in OAM $02F4 ($A6 + digit R4 variant)')
        check(digitMapped,'DECOY digit R4 variant is mapped at $1800 while the digit shows')
        check(popupHidesDigit,'DECOY digit sits out while a 70 XP popup uses the $A6 glyph')
        check(popupSevenIntact,'XP popup $A6 glyph stays vanilla during the countdown')
        check(r4Restored,'DECOY restores the area R4 bank after the countdown')
        check(decoyPopAnim and not decoyPopFlipBad,'DECOY parting pop burst points its up-right shockwave along its motion (no V-flip strobe)')
        check(decoyKilled,'DECOY parting pop kills overlapping Bot on zero')
        -- 2) BARREL (slot 11)
        w(0x4D,120); w(0x3B,0); w(0x29,176); w(0x9F,1); w(0x5F,1)
        w(0x749,11); w(0x74A,0)
        w(0xB6+1,1); w(0xA1+1,4); w(0xC2+1,4); w(0x4E+1,136); w(0x3C+1,0); w(0x2A+1,196); w(0x040E+1,0)
    end
    if dt==88 then w(0x4E+1,136); w(0x2A+1,196) end
    if dt>=89 and dt<108 then
        if r(0x6689)>120 then barrelMoved=true end
        if r(0xB6+1)~=1 then barrelKilled=true end
    end
    if dt==108 then
        check(barrelMoved,'BARREL rolls forward across room')
        check(barrelKilled,'BARREL crushes Bot in path')
        check(r(0x6688)==0x80,'BARREL active flag stays 0x80 while rolling (no timeout)')
        -- 3) LOCK (slot 13): cast while BARREL is still active -> must clear BARREL (single-active exclusivity)
        w(0x749,13); w(0x74A,0)
        w(0xB6+1,1); w(0xA1+1,4); w(0xC2+1,4); w(0x4E+1,190); w(0x3C+1,0); w(0x2A+1,130); w(0x040E+1,0)
    end
    if dt==114 then
        lockClearedBarrel=((r(0x6680)&0x08)==0) and r(0x6688)==0 and r(0x2DC)>=0xF0 and ((r(0x6680)&0x20)~=0)
    end
    if dt==128 then w(0x4E+1,190); w(0x2A+1,130) end
    if dt>=114 and dt<136 then
        if r(0x6500)<0xF0 and r(0x6500)==r(0x6504) and r(0x6501)==0x93 and r(0x6505)==0x93 and r(0x6506)==0x41 then
            lockCrosshairSeen=true
        end
    end
    if dt>=116 and dt<136 then
        if r(0x8D)==1 then
            if not lockY0 then lockY0=r(0x36) end
            if r(0x36)<lockY0 then lockSteered=true end
        end
    end
    if dt==138 then
        check(lockClearedBarrel,'LOCK clears active BARREL on cast (single-active exclusivity)')
        check(r(0x668E)>0,'LOCK acquires active enemy slot')
        check(lockCrosshairSeen,'LOCK draws both crosshair halves ahead of enemy sprites')
        check(lockSteered,'LOCK steers fireball toward locked enemy Y')
        for s=0,5 do w(0xB6+s,0) end
        w(0x749,8); w(0x74A,0)
    end
    if dt==148 then
        check((r(0x6680)&1)~=0,'DECOY casts again in the empty room')
        w(0x6684,2)
    end
    if dt==190 then
        check(blastAttackFrame and blastTailFrame and blastTailFrame-blastAttackFrame==31
            and blastTailPitch and not emptyBlastCastSound and r(0x635E)==0,
            'Empty DECOY detonation plays 32 frames of noise with a fading low tail')
        f:write('RESULT '..(errors==0 and 'PASS' or 'FAIL')..'\n'); f:close()
        emu.stop(errors==0 and 0 or 1)
    end
end

emu.addMemoryCallback(function()
    if not t0 or frame-t0<16 or frame-t0>=20 or r(0x0728)~=0 then return end
    crowdFrame=true
    for i=0,4 do
        local slot=0x6550+i*4
        w(slot,r(0x6687)-16); w(slot+1,0xC1+i*2); w(slot+2,0); w(slot+3,200+i*8)
    end
    for slot=0x6538,0x6540,4 do
        w(slot,r(0x6518)); w(slot+1,0x89); w(slot+2,0); w(slot+3,240)
    end
end,emu.callbackType.exec,assert(LABELS.DrawSceneSprites2))
emu.addMemoryCallback(function(_,v)
    if not t0 or frame-t0<148 or (r(0x635E)&0x80)==0 then return end
    if v==0x3F then blastAttackFrame=blastAttackFrame or frame end
    if v==0x31 then blastTailFrame=frame end
end,emu.callbackType.write,0x400C)
emu.addMemoryCallback(function(_,v)
    if t0 and frame-t0>=148 and r(0x635E)==0x80 and v==15 then blastTailPitch=true end
end,emu.callbackType.write,0x400E)
emu.addMemoryCallback(function(_,v)
    if t0 and frame-t0>=148 and r(0x66D4)>0 and v==0x04 then emptyBlastCastSound=true end
end,emu.callbackType.write,0xEC)
emu.addEventCallback(input,emu.eventType.inputPolled)
emu.addEventCallback(tick,emu.eventType.endFrame)
