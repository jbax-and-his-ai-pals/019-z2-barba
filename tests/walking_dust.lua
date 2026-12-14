-- Random walking trailing dust: verify ~10% $7B foot dust behind Barba
-- when walking left/right in Palace 1 entrance, clean expiry, Rauru town
-- suppression, and zero Bank 10 APU noise writes.
dofile(TEST_DIR..'/newgame.lua')
local mem=emu.memType.nesMemory
local function r(a)return emu.read(a,mem)end
local function w(a,v)emu.write(a,v,mem)end
local report=assert(io.open(OUTPUT_DIR..'/walking-dust.txt','w'))
local fails=0
local function check(ok,msg)
    report:write((ok and 'PASS ' or 'FAIL ')..msg..'\n')
    if not ok then fails=fails+1 end
end

local cases={
    {name='p1-entrance',world=3,region=0,num=1,code=0,room=0,isTown=false,shot='walking-dust-p1'},
    {name='rauru-town',world=1,region=0,num=0,code=0,room=0,entry=0x00,isTown=true},
}

local frame,idx,age,base,done=0,0,0,nil,false
local bank10AudioWrites=0
local curInput={}

-- Track any APU noise writes ($400C/$400E/$400F) while Bank 10 is active.
for _,addr in ipairs({0x400C,0x400E,0x400F}) do
    emu.addMemoryCallback(function()
        if age>0 and r(0x675A)==0x0A then
            bank10AudioWrites=bank10AudioWrites+1
        end
    end,emu.callbackType.write,addr)
end

local subphase='idle'
local phaseAge=0
local prevKind={}
local prevTmr={}
local rightSpawns,leftSpawns,townSpawns=0,0,0
local oamRightWalk,oamLeftWalk=false,false
local shotTaken=false

local function resetSlotTrack()
    for i=0,7 do
        prevKind[i]=r(0x68A0+i)
        prevTmr[i]=r(0x68A8+i)
    end
end

local function countKind2()
    local n=0
    for i=0,7 do
        if r(0x68A0+i)==2 then n=n+1 end
    end
    return n
end

local function scanNewDust(wantVx)
    local spawned=0
    for i=0,7 do
        local k=r(0x68A0+i)
        local t=r(0x68A8+i)
        if k==2 and (prevKind[i]~=2 or t>prevTmr[i]) then
            if r(0x68D8+i)==0x7B and r(0x68C8+i)==wantVx then
                spawned=spawned+1
            end
        end
        prevKind[i]=k
        prevTmr[i]=t
    end
    return spawned
end

emu.addEventCallback(function()
    if frame<1050 then
        emu.setInput(newGameInput(frame),0)
    else
        emu.setInput(curInput,0)
    end
end,emu.eventType.inputPolled)

emu.addMemoryCallback(function()
    if done or frame<1050 or age~=0 then return end
    if not base then base=emu.createSavestate() end
    idx=idx+1
    local c=cases[idx]
    if not c then
        done=true
        check(bank10AudioWrites==0,'zero Bank 10 APU noise writes ($400C/$400E/$400F) across all walks ('..bank10AudioWrites..')')
        report:write('RESULT '..(fails==0 and 'PASS' or 'FAIL')..'\n')
        report:close()
        stopScenario(fails==0 and 0 or 1)
        return
    end
    assert(emu.loadSavestate(base))
    curInput={}
    subphase='wait_load'
    phaseAge=0
    rightSpawns,leftSpawns,townSpawns=0,0,0
    oamRightWalk,oamLeftWalk=false,false
    shotTaken=false
    w(0x707,c.world); w(0x706,c.region)
    w(0x769,c.world==0 and 1 or 4)
    w(0x561,c.room or 0); w(0x568,(c.num or 1)-1); w(0x56B,c.num or 0); w(0x56C,c.code or 0)
    w(0x701,0); w(0x75C,0); w(0x704,0); w(0x736,0); w(0x73D,0); w(0x726,1)
    if c.entry then
        w(0x748,c.entry)
    else
        w(0x748,0x34+(c.code or 0))
    end
    age=1
end,emu.callbackType.exec,0xC07B)

emu.addEventCallback(function()
    frame=frame+1
    if done or age==0 then return end
    age=age+1
    phaseAge=phaseAge+1
    local c=cases[idx]

    if subphase=='wait_load' then
        if phaseAge==90 then
            check(r(0x736)==0x0B and r(0x707)==c.world,c.name..' loaded into gameplay')
            check(countKind2()==0,c.name..' has 0 dust particles when idle')
            resetSlotTrack()
            if c.isTown then
                subphase='walk_town'
                phaseAge=0
                curInput={right=true}
            else
                subphase='walk_right'
                phaseAge=0
                curInput={right=true}
            end
        end
    elseif subphase=='walk_right' then
        rightSpawns=rightSpawns+scanNewDust(0xFF)
        for o=0x68,0xF4,4 do
            local oy=r(0x6500+o)
            local ot=r(0x6501+o)
            local oa=r(0x6502+o)
            if oy<0xF0 and ot==0x7B and oa==0x01 then
                oamRightWalk=true
                if c.shot and not shotTaken then
                    local png=emu.takeScreenshot()
                    local f=assert(io.open(OUTPUT_DIR..'/'..c.shot..'.png','wb'))
                    f:write(png); f:close()
                    shotTaken=true
                end
            end
        end
        if phaseAge>=220 then
            curInput={}
            check(rightSpawns>=1 and rightSpawns<=12,
                c.name..' walking right spawned random $7B dust ('..rightSpawns..' in 220f)')
            check(oamRightWalk,c.name..' emitted $7B OAM sprite (attr $01) while walking right')
            subphase='idle_after_right'
            phaseAge=0
        end
    elseif subphase=='idle_after_right' then
        if phaseAge>=35 then
            check(countKind2()==0,c.name..' walking-right dust expired cleanly')
            subphase='turn_left_tap'
            phaseAge=0
            curInput={left=true}
        end
    elseif subphase=='turn_left_tap' then
        if phaseAge>=2 then
            curInput={}
            subphase='wait_turn_expire'
            phaseAge=0
        end
    elseif subphase=='wait_turn_expire' then
        if phaseAge>=40 then
            check(countKind2()==0,c.name..' turn dust expired before walking left')
            resetSlotTrack()
            subphase='walk_left'
            phaseAge=0
            curInput={left=true}
        end
    elseif subphase=='walk_left' then
        leftSpawns=leftSpawns+scanNewDust(0x01)
        for o=0x68,0xF4,4 do
            local oy=r(0x6500+o)
            local ot=r(0x6501+o)
            local oa=r(0x6502+o)
            if oy<0xF0 and ot==0x7B and oa==0x41 then
                oamLeftWalk=true
            end
        end
        if phaseAge>=200 then
            curInput={}
            check(leftSpawns>=1 and leftSpawns<=12,
                c.name..' walking left spawned random $7B dust ('..leftSpawns..' in 200f)')
            check(oamLeftWalk,c.name..' emitted H-flipped $7B OAM sprite (attr $41) while walking left')
            subphase='idle_after_left'
            phaseAge=0
        end
    elseif subphase=='idle_after_left' then
        if phaseAge>=35 then
            check(countKind2()==0,c.name..' walking-left dust expired cleanly')
            age=0
        end
    elseif subphase=='walk_town' then
        townSpawns=townSpawns+scanNewDust(0xFF)
        if phaseAge>=150 then
            curInput={}
            check(townSpawns==0 and countKind2()==0,c.name..' suppressed walking dust in town ('..townSpawns..')')
            age=0
        end
    end
end,emu.eventType.endFrame)
