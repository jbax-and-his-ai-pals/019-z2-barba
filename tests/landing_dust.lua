-- Jump landing dust: verify silent, symmetric left/right $7B dust on landing
-- in Palace 1 entrance and West Hyrule grass encounter, plus town suppression
-- and turnaround dust intact.
dofile(TEST_DIR..'/newgame.lua')
local mem=emu.memType.nesMemory
local function r(a)return emu.read(a,mem)end
local function w(a,v)emu.write(a,v,mem)end
local report=assert(io.open(OUTPUT_DIR..'/landing-dust.txt','w'))
local fails=0
local function check(ok,msg)
    report:write((ok and 'PASS ' or 'FAIL ')..msg..'\n')
    if not ok then fails=fails+1 end
end

local cases={
    {name='p1-entrance',world=3,region=0,num=1,code=0,room=0,jumpFrames=3,expectDust=true,checkTurn=true,shot='landing-dust-p1'},
    {name='west-grass',world=0,region=0,terrain=5,jumpFrames=12,expectDust=true,checkTurn=false},
    {name='rauru-town',world=1,region=0,num=0,code=0,room=0,entry=0x00,jumpFrames=8,expectDust=false,checkTurn=false},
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
local sawAir,sawLand,landFrame=false,false,0
local dustLeft2,dustLeft1,dustRight2,dustRight1=false,false,false,false
local oamLeft,oamRight,oamLeftSlot,oamRightSlot=false,false,nil,nil
local sawExpire,shotTaken=false,false
local turnDustCount=0
local turnOuterSeen=false

local function countKind2()
    local n=0
    for i=0,7 do
        if r(0x68A0+i)==2 then n=n+1 end
    end
    return n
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
        check(bank10AudioWrites==0,'zero Bank 10 APU noise writes ($400C/$400E/$400F) across all landings ('..bank10AudioWrites..')')
        report:write('RESULT '..(fails==0 and 'PASS' or 'FAIL')..'\n')
        report:close()
        stopScenario(fails==0 and 0 or 1)
        return
    end
    assert(emu.loadSavestate(base))
    curInput={}
    subphase='wait_load'
    phaseAge=0
    sawAir,sawLand,landFrame=false,false,0
    dustLeft2,dustLeft1,dustRight2,dustRight1=false,false,false,false
    oamLeft,oamRight,oamLeftSlot,oamRightSlot=false,false,nil,nil
    sawExpire,shotTaken=false,false
    turnDustCount=0
    turnOuterSeen=false
    w(0x707,c.world); w(0x706,c.region)
    w(0x769,c.world==0 and 1 or 4)
    w(0x561,c.room or 0); w(0x568,(c.num or 1)-1); w(0x56B,c.num or 0); w(0x56C,c.code or 0)
    w(0x701,0); w(0x75C,0); w(0x704,0); w(0x736,0); w(0x73D,0); w(0x726,1)
    if c.world==0 then
        w(0x748,0xFF); w(0x563,c.terrain or 5)
    elseif c.entry then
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
            subphase='jump'
            phaseAge=0
            curInput={a=true}
        end
    elseif subphase=='jump' then
        if phaseAge>=c.jumpFrames then
            curInput={}
        end
        if r(0x0479)~=0 then sawAir=true end
        if sawAir and r(0x0479)==0 and not sawLand then
            sawLand=true
            landFrame=phaseAge
        end
        if sawLand then
            for i=0,7 do
                if r(0x68A0+i)==2 and r(0x68D8+i)==0x7B then
                    local vx=r(0x68C8+i)
                    if vx==0xFE then dustLeft2=true
                    elseif vx==0xFF then dustLeft1=true
                    elseif vx==0x02 then dustRight2=true
                    elseif vx==0x01 then dustRight1=true end
                end
            end
            for o=0x68,0xF4,4 do
                local oy=r(0x6500+o)
                local ot=r(0x6501+o)
                local oa=r(0x6502+o)
                if oy<0xF0 and ot==0x7B then
                    if oa==0x01 then oamLeft=true; oamLeftSlot=o end
                    if oa==0x41 then oamRight=true; oamRightSlot=o end
                end
            end
            if c.shot and not shotTaken and phaseAge>=landFrame+5 then
                local png=emu.takeScreenshot()
                local f=assert(io.open(OUTPUT_DIR..'/'..c.shot..'.png','wb'))
                f:write(png); f:close()
                shotTaken=true
            end
            if phaseAge>=landFrame+45 then
                if countKind2()==0 then sawExpire=true end
                if c.expectDust then
                    check(not dustLeft2 and dustLeft1 and not dustRight2 and dustRight1,
                        c.name..' spawned 2 symmetric inner $7B landing puffs without outer puffs (L2='..tostring(dustLeft2)..' L1='..tostring(dustLeft1)..' R2='..tostring(dustRight2)..' R1='..tostring(dustRight1)..')')
                    check(oamLeft and oamRight,
                        c.name..' emitted both left ($01) and right ($41) $7B OAM sprites')
                    check(sawExpire,c.name..' landing dust expired cleanly')
                else
                    check(not dustLeft2 and not dustLeft1 and not dustRight2 and not dustRight1,
                        c.name..' suppressed landing dust in town')
                end
                if c.checkTurn then
                    subphase='turn_left'
                    phaseAge=0
                    curInput={left=true}
                else
                    age=0
                end
            end
        elseif phaseAge>140 then
            check(false,c.name..' timed out waiting for landing')
            age=0
        end
    elseif subphase=='turn_left' then
        if phaseAge>=2 then curInput={} end
        for i=0,7 do
            if r(0x68A0+i)==2 and r(0x68D8+i)==0x7B then
                local vx=r(0x68C8+i)
                if vx==0xFE or vx==0x02 then turnOuterSeen=true end
            end
        end
        if phaseAge>=10 then
            subphase='turn_right'
            phaseAge=0
            curInput={right=true}
        end
    elseif subphase=='turn_right' then
        if phaseAge>=2 then curInput={} end
        local n=countKind2()
        if n>turnDustCount then turnDustCount=n end
        for i=0,7 do
            if r(0x68A0+i)==2 and r(0x68D8+i)==0x7B then
                local vx=r(0x68C8+i)
                if vx==0xFE or vx==0x02 then turnOuterSeen=true end
            end
        end
        if phaseAge>=12 then
            curInput={}
            check(turnDustCount>=1 and turnDustCount<=2 and not turnOuterSeen,
                c.name..' turnaround dust reduced to inner puff only ('..turnDustCount..' puffs, outer='..tostring(turnOuterSeen)..')')
            age=0
        end
    end
end,emu.eventType.endFrame)
