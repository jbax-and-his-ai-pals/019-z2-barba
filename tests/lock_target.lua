-- LOCK targeting over the current Lock Spell pack (python tools/create_test_pack.py --set lock).
-- Per checkpoint: cast LOCK, walk right then left while breathing, and check every frame that
--   * the locked slot is a live, on-screen enemy that fire can destroy (no drips, spawners,
--     the fire-immune Big Bubble, items, or villagers);
--   * it never stays invalid for more than 2 frames (off screen -> reacquire);
--   * a clearly closer enemy takes over within 40 frames (periodic rescan);
--   * with no target, captured shots never sit still (X speed restored).
dofile(TEST_DIR..'/newgame.lua')
local mem=emu.memType.nesMemory
local function r(a)return emu.read(a,mem)end
local function w(a,v)emu.write(a,v,mem)end
local NL=string.char(10)
local file=assert(io.open(OUTPUT_DIR..'/build-report.json','r'))
local report=file:read('*a');file:close()
local digest=report:match('"output_sha256"%s*:%s*"(%x+)"')
local PACK=OUTPUT_DIR..'/test-pack/'..digest:sub(1,12)..'/lock/'
local STATES={
    {'lock-p2-drip',true},{'lock-p5-spawner',true},{'lock-p6-wizzrobe',true},
    {'lock-p3-ironknuckle',true},{'lock-gp-bubbles',true},{'lock-p6-bubble',true},
    {'lock-water-bridge',false},{'lock-valley',false},{'lock-old-kasuto',true},{'lock-rauru',false},
    {'lock-p6-bubble',true,true}, -- repeat with fixed enemy positions for Select cycling
}
-- second field: a lock is required at some point (fish/Lizalfos may stay hidden)
local NO_TARGET={['lock-rauru']=true}
local BUBBLES={
    ['lock-gp-bubbles']={['14']=true,['15']=true},
    ['lock-p6-bubble']={['06']=true,['0E']=true},
}
local DENY={
    [1]={[0x01]=1,[0x09]=1,[0x21]=1,[0x23]=1},
    [2]={[0x01]=1,[0x09]=1},
    [4]={[0x01]=1,[0x05]=1,[0x09]=1,[0x0B]=1,[0x1B]=1},
    [5]={[0x01]=1,[0x05]=1,[0x08]=1,[0x09]=1,[0x17]=1,[0x1B]=1,[0x1C]=1,[0x1F]=1,[0x21]=1,[0x23]=1},
}
local out=assert(io.open(OUTPUT_DIR..'/lock-target.txt','w'))
local errors=0
local function check(ok,msg)
    out:write((ok and 'PASS ' or 'FAIL ')..msg..NL);out:flush()
    if not ok then errors=errors+1 end
end

-- Mirror of LockValid8: returns screen x, y when slot s is a valid LOCK target.
local function valid(s)
    if r(0xB6+s)~=1 then return nil end
    local sx=r(0x4E+s)+256*r(0x3C+s)-(r(0x72C)+256*r(0x72A))
    if sx<0 or sx>=0xF0 then return nil end
    local y=r(0x2A+s)
    if y<0x10 or y>=0xE0 then return nil end
    local c=r(0xA1+s)
    if c>=0x28 or (r(0x6E41+c)&0x10)~=0 then return nil end
    local bank=r(0x769)
    if bank==3 then
        if r(0xC2+s)==0 then return nil end
    elseif DENY[bank] then
        if DENY[bank][c] then return nil end
    else
        return nil
    end
    return sx,y
end
local function dist(sx,y)
    local bx=(r(0x4D)-r(0x72C))&0xFF
    return math.abs(sx-bx)//2+math.abs(y-r(0x29))//2
end

local function reticlePosition(s)
    local first=r(0x91+s)
    local minX,minY,maxX,maxY=255,255,0,0
    local pal
    for o=first,first+20,4 do
        local y,t,x=r(0x200+o),r(0x201+o),r(0x203+o)
        if o~=0xC4 and y<0xF0 and t~=0xF5 then
            pal=pal or (r(0x202+o)&3)
            minY,maxY=math.min(minY,y),math.max(maxY,y)
            minX,maxX=math.min(minX,x),math.max(maxX,x)
        end
    end
    if minY==255 then return nil end
    local x=(minX+maxX)//2-4
    if r(0x728)==2 then
        local shake=r(0x64FA)
        x=math.max(0,x)-(shake<128 and shake or shake-256)
    end
    -- Palette 3 targets (blue/purple) get the red-outlined palette 1; others palette 3.
    return math.max(0,math.min(240,x)),math.max(31,(minY+maxY)//2),pal==3 and 1 or 3
end

local idx,age,pending=0,0,true
local lockedAtEnd=false
local cur

local function cycleInput()
    local press=(age>=20 and age<23) or (age>=42 and age<55) or age==84 or age==94
        or age==108 or age==146 or (age>=162 and age<165)
    if age<15 or age>=160 then
        if age==160 then w(0x749,8) end
        return {select=press}
    end
    -- Three small bubbles in slots 0, 3, 5, with an ineligible drip in slot 1.
    -- Keep them still so the ordering, automatic fallback and MP are deterministic.
    local x=r(0x4D)+256*r(0x3B)
    for s=0,5 do
        local active=s==0 or s==1 or (s==3 and age<120) or (s==5 and age<140)
        w(0xB6+s,active and 1 or 0)
        if active then
            local px=x+32+12*s
            w(0xA1+s,s==1 and 0x0D or 0x06)
            w(0x4E+s,px%256);w(0x3C+s,px//256);w(0x2A+s,r(0x29)-48)
            w(0x71+s,0);w(0x57E+s,0);w(0xA8+s,0)
            if age==15 then w(0xC2+s,0x10);w(0x040E+s,0) end
        end
    end
    return {select=press}
end

local function checkCycle()
    local s=r(0x668E)
    if age==35 then
        cur.castMP=r(0x773)
        check(s==1,'Select initially casts LOCK on the closest bubble')
    elseif age>=44 and age<=82 then
        cur.heldTarget=(cur.heldTarget~=false and s==4)
    elseif age==83 then
        check(cur.heldTarget,'Holding Select advances once and keeps the farther bubble through a rescan')
    elseif age==90 then
        check(s==6,'A fresh Select press skips ineligible and empty slots')
    elseif age==100 then
        check(s==1,'Select wraps from the last target to the first')
    elseif age==115 then
        check(s==4,'Select cycles again after wrapping')
    elseif age==130 then
        check(s==1 and r(0x669F)==0,'Losing a manual target resumes closest-enemy selection')
    elseif age==153 then
        check(s==1 and r(0x669F)==0,'Select keeps a lone target in automatic mode')
        check(r(0x773)==cur.castMP,'Cycling is free')
    elseif age==170 then
        check((r(0x6680)&0x21)==1 and r(0x669F)==0,'Select casts DECOY when DECOY is selected')
        pending=true
    end
end

emu.addMemoryCallback(function()
    local bubbles=cur and BUBBLES[cur.name]
    if not bubbles or r(0x0B)~=1 then return end
    local enemy=emu.getState()['cpu.x']
    local fire=r(0x11)
    if r(0x668E)==enemy+1 and bubbles[string.format('%02X',r(0xA1+enemy))]
        and r(0x7D+fire)==0 and (r(0x5FC+fire)&0xC0)==0xC0 then
        cur.bubbleHit=true
    end
end,emu.callbackType.exec,0xE726)

-- Sample the completed DMA shadow. endFrame may run mid-NMI on a lag frame,
-- after the game has changed native OAM but before it has finished the copy.
emu.addMemoryCallback(function()
    if not cur or age<26 or (r(0x6680)&0x20)==0 or r(0x736)~=0x0B or r(0x726)~=0 or r(0x524)~=0 then return end
    local s=r(0x668E)-1
    if s<0 or not valid(s) then return end
    local rx,ry,rpal=reticlePosition(s)
    if not rx then return end
    if cur.name=='lock-p6-bubble' and r(0x91+s)==0xB0 and r(0x2C4)<0xF0
        and r(0x2B0)<0xF0 and r(0x2B4)<0xF0 then
        -- The bubble is the first two columns. Barba's head occupies the
        -- last entry of this rotating enemy block.
        cur.sharedOamFrames=cur.sharedOamFrames+1
        local bubbleX=math.min(r(0x2B3),r(0x2B7))
        if r(0x6503)~=bubbleX or r(0x6500)~=math.max(31,r(0x2B0)) then
            cur.sharedOamJumps=cur.sharedOamJumps+1
        end
    end
    local world=r(0x707)
    local tile=(world>=1 and world<3) and 0x9B or 0x93
    -- The drawn pair must hold the crosshair art (first row of each tile plane).
    local base=0x1000+(tile&0xFE)*16
    local ppu=emu.memType.nesPpuMemory
    if emu.read(base,ppu)~=0xFC or emu.read(base+8,ppu)~=0x00 or emu.read(base+16,ppu)~=0x03 then
        cur.badChr=(cur.badChr or 0)+1
    end
    if r(0x6500)==ry and r(0x6504)==ry and r(0x6501)==tile and r(0x6505)==tile
        and r(0x6502)==rpal and r(0x6506)==0x40+rpal and r(0x6503)==rx and r(0x6507)==rx+8 then
        cur.reticleFrames=cur.reticleFrames+1
    else
        cur.badReticle=cur.badReticle+1
    end
end,emu.callbackType.exec,0xC1A5)

local function finish()
    if not cur then return end
    local n=cur.name
    check(cur.cast,n..': LOCK cast')
    if cur.cycle then
        check(cur.reticleFrames>0 and cur.badReticle==0,
            'The reticle follows the manually selected enemy')
        return
    end
    check(cur.badStreakMax<=2,n..string.format(': invalid target never held >2 frames (max %d, last code %s)',cur.badStreakMax,cur.badCode or '-'))
    check(cur.staleMax<=40,n..string.format(': closer enemy takes the lock within 40 frames (max %d)',cur.staleMax))
    check(cur.stuckMax<=2,n..string.format(': shots never stall without a target (max %d)',cur.stuckMax))
    if cur.endTest then
        check(cur.ended,n..': casting DECOY ends LOCK')
        check(cur.endStuckMax<=2,n..string.format(': shots fly on after another spell ends LOCK (max stall %d)',cur.endStuckMax))
    end
    if NO_TARGET[n] then
        check(cur.lockedFrames==0,n..string.format(': no valid target, so no lock (%d locked frames)',cur.lockedFrames))
    elseif cur.need then
        check(cur.lockedFrames>0,n..string.format(': locks a target (%d locked frames)',cur.lockedFrames))
        check((cur.badChr or 0)==0,n..string.format(': reticle tile holds the crosshair art (%d frames wrong)',cur.badChr or 0))
        check(cur.reticleFrames>0 and cur.badReticle==0,
            n..string.format(': reticle centered in front on every drawn frame (%d matched, %d mismatched)',
                cur.reticleFrames,cur.badReticle))
    end
    if BUBBLES[n] then
        local targetedBubble=false
        for code in pairs(BUBBLES[n]) do
            targetedBubble=targetedBubble or cur.seen[code]
        end
        check(targetedBubble,n..': locks onto a small bubble')
        check(cur.bubbleHit,n..': a guided shot damages the locked bubble')
    end
    if n=='lock-p6-bubble' then
        check(cur.sharedOamFrames>0 and cur.sharedOamJumps==0,
            string.format('Palace 6 bubble remains centered when its OAM block shares Barba\'s head (%d frames, %d jumps)',
                cur.sharedOamFrames,cur.sharedOamJumps))
    end
    out:write(string.format('  %s locked=%d codes=%s'..NL,n,cur.lockedFrames,table.concat(cur.codes,',')))
end
local function load()
    finish()
    idx=idx+1
    if not STATES[idx] then
        out:write('RESULT '..(errors==0 and 'PASS' or 'FAIL')..NL);out:close()
        stopScenario(errors==0 and 0 or 1);return
    end
    local f=assert(io.open(PACK..STATES[idx][1]..'.mss','rb'),'missing '..PACK..STATES[idx][1]..'.mss (run create_test_pack.py --set lock)')
    assert(emu.loadSavestate(f:read('*a')));f:close()
    local cycle=STATES[idx][3]
    cur={name=cycle and 'lock-select-cycle' or STATES[idx][1],cycle=cycle,need=STATES[idx][2],
         cast=false,badStreak=0,badStreakMax=0,stale=0,staleMax=0,
         stuck={},stuckMax=0,endStuckMax=0,lockedFrames=0,codes={},seen={},reticleFrames=0,badReticle=0,
         sharedOamFrames=0,sharedOamJumps=0}
    age=0
end
emu.addMemoryCallback(function() if pending then pending=false;load() end end,emu.callbackType.exec,0xC07B)

emu.addEventCallback(function()
    if not cur then return end
    if cur.cycle then emu.setInput(cycleInput(),0);return end
    local b={}
    if age>=20 and age<23 then b.select=true end            -- cast LOCK
    if age==298 and lockedAtEnd then emu.write(0x749,8,mem) end -- then DECOY ends LOCK
    if age>=300 and age<303 and lockedAtEnd then b.select=true end
    if age>=60 and age<200 then b.right=true end
    if age>=200 and age<340 then b.left=true end
    if age>=40 and age%10<2 then b.b=true end
    emu.setInput(b,0)
end,emu.eventType.inputPolled)

emu.addEventCallback(function()
    if pending or not cur then return end
    age=age+1
    if (r(0x6680)&0x20)~=0 then cur.cast=true end
    if cur.cycle then
        checkCycle()
        return
    end
    if age==297 then lockedAtEnd=(r(0x668E)~=0) and (r(0x6680)&0x20)~=0;cur.endTest=lockedAtEnd end
    if age>=304 and cur.endTest then
        if (r(0x6680)&0x20)==0 then cur.ended=true end
        for y=0,1 do
            local k='e'..y
            if r(0x8D+y)==1 and r(0x7D+y)==0 and (r(0x5FC+y)&0xC0)==0xC0 then
                cur.stuck[k]=(cur.stuck[k] or 0)+1
            else cur.stuck[k]=0 end
            cur.endStuckMax=math.max(cur.endStuckMax,cur.stuck[k])
        end
    end
    if age<26 or (r(0x6680)&0x20)==0 then
        if age>=360 then pending=true end
        return
    end
    local slot=r(0x668E)
    if slot~=0 then
        cur.lockedFrames=cur.lockedFrames+1
        local s=slot-1
        local c=string.format('%02X',r(0xA1+s))
        if not cur.seen[c] then cur.seen[c]=true;cur.codes[#cur.codes+1]=c end
        local sx,y=valid(s)
        if sx then
            cur.badStreak=0
            local mine=dist(sx,y)
            local best=mine
            for o=0,5 do
                local ox,oy=valid(o)
                if ox then best=math.min(best,dist(ox,oy)) end
            end
            if mine>best+12 then cur.stale=cur.stale+1 else cur.stale=0 end
            cur.staleMax=math.max(cur.staleMax,cur.stale)
        else
            cur.badStreak=cur.badStreak+1;cur.badCode=c
            cur.badStreakMax=math.max(cur.badStreakMax,cur.badStreak)
        end
    else
        cur.badStreak=0;cur.stale=0
        -- no target: a live flat shot with zero X speed is stalled
        for y=0,1 do
            local k='n'..y
            if r(0x8D+y)==1 and r(0x7D+y)==0 and (r(0x5FC+y)&0xC0)==0xC0 then
                cur.stuck[k]=(cur.stuck[k] or 0)+1
            else cur.stuck[k]=0 end
            cur.stuckMax=math.max(cur.stuckMax,cur.stuck[k])
        end
    end
    if age>=360 then pending=true end
end,emu.eventType.endFrame)
