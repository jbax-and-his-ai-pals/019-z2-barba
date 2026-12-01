-- LOCK targeting over the current Lock Spell pack (python tools/create_test_pack.py --set lock).
-- Per checkpoint: cast LOCK, walk right then left while breathing, and check every frame that
--   * the locked slot is a live, on-screen enemy that fire can destroy (no drips, spawners,
--     bubbles, items, villagers);
--   * it never stays invalid for more than 2 frames (off screen -> reacquire);
--   * a clearly closer enemy takes over within 40 frames (periodic rescan);
--   * with no target, captured shots never sit still (X speed restored).
dofile(TEST_DIR..'/newgame.lua')
local mem=emu.memType.nesMemory
local function r(a)return emu.read(a,mem)end
local NL=string.char(10)
local file=assert(io.open(OUTPUT_DIR..'/build-report.json','r'))
local report=file:read('*a');file:close()
local digest=report:match('"output_sha256"%s*:%s*"(%x+)"')
local PACK=OUTPUT_DIR..'/test-pack/'..digest:sub(1,12)..'/lock/'
local STATES={
    {'lock-p2-drip',true},{'lock-p5-spawner',true},{'lock-p6-wizzrobe',true},
    {'lock-p3-ironknuckle',true},{'lock-gp-corridor',false},{'lock-p6-no-target',false},
    {'lock-water-bridge',false},{'lock-valley',false},{'lock-old-kasuto',true},{'lock-rauru',false},
}
-- second field: a lock is required at some point (fish/Lizalfos may stay hidden)
local NO_TARGET={['lock-p6-no-target']=true,['lock-rauru']=true}
local DENY={
    [1]={[0x01]=1,[0x09]=1,[0x21]=1,[0x23]=1},
    [2]={[0x01]=1,[0x09]=1},
    [4]={[0x01]=1,[0x05]=1,[0x06]=1,[0x09]=1,[0x0B]=1,[0x0E]=1,[0x1B]=1},
    [5]={[0x01]=1,[0x05]=1,[0x08]=1,[0x09]=1,[0x14]=1,[0x15]=1,[0x17]=1,[0x1B]=1,[0x1C]=1,[0x1F]=1,[0x21]=1,[0x23]=1},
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

local idx,age,pending=0,0,true
local lockedAtEnd=false
local cur
local function finish()
    if not cur then return end
    local n=cur.name
    check(cur.cast,n..': LOCK cast')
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
    cur={name=STATES[idx][1],need=STATES[idx][2],cast=false,badStreak=0,badStreakMax=0,stale=0,staleMax=0,
         stuck={},stuckMax=0,endStuckMax=0,lockedFrames=0,codes={},seen={}}
    age=0
end
emu.addMemoryCallback(function() if pending then pending=false;load() end end,emu.callbackType.exec,0xC07B)

emu.addEventCallback(function()
    if not cur then return end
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
