-- Wind wisp motes: verify tile IDs, Palette 3, H-flip, X/Y spread above grass,
-- wind direction, and short lifetime across West/East Hyrule and Palace 1.
dofile(TEST_DIR..'/newgame.lua')
local mem=emu.memType.nesMemory
local function r(a)return emu.read(a,mem)end
local function w(a,v)emu.write(a,v,mem)end
local report=assert(io.open(OUTPUT_DIR..'/wind-motes.txt','w'))
local fails=0
local function check(ok,msg)
    report:write((ok and 'PASS ' or 'FAIL ')..msg..'\n')
    if not ok then fails=fails+1 end
end

local cases={
    {name='west-grass',world=0,region=0,terrain=5,wantTile=0xE5,wantVx=0xFF,wantAttr=0x03,shot='wind-motes-west'},
    {name='east-grass',world=0,region=2,terrain=5,wantTile=0x63,wantVx=0x01,wantAttr=0x43},
    {name='p1-entrance',world=3,region=0,num=1,code=0,room=0,wantTile=0xC7,wantVx=0xFF,wantAttr=0x03},
}

local frame,idx,age,base,done=0,0,0,nil,false
local xs,ys={},{}
local seenTile,seenBadTile,seenAttr,seenVx,seenMove,seenExpire,shotTaken=false,false,false,false,false,false,false
local trackedSlot,trackedX0,trackedTmr0,trackedAge0=nil,nil,nil,nil
local seenSlowSpeed=false

emu.addEventCallback(function()
    if frame<1050 then emu.setInput(newGameInput(frame),0)
    else emu.setInput({},0) end
end,emu.eventType.inputPolled)

emu.addMemoryCallback(function()
    if done or frame<1050 or age~=0 then return end
    if not base then base=emu.createSavestate() end
    idx=idx+1
    local c=cases[idx]
    if not c then
        done=true
        report:write('RESULT '..(fails==0 and 'PASS' or 'FAIL')..'\n')
        report:close()
        stopScenario(fails==0 and 0 or 1)
        return
    end
    assert(emu.loadSavestate(base))
    xs,ys={},{}
    seenTile,seenBadTile,seenAttr,seenVx,seenMove,seenExpire,shotTaken=false,false,false,false,false,false,false
    trackedSlot,trackedX0,trackedTmr0,trackedAge0=nil,nil,nil,nil
    seenSlowSpeed=false
    w(0x707,c.world); w(0x706,c.region)
    w(0x769,c.world==0 and 1 or 4)
    w(0x561,c.room or 0); w(0x568,(c.num or 1)-1); w(0x56B,c.num or 0); w(0x56C,c.code or 0)
    w(0x701,0); w(0x75C,0); w(0x704,0); w(0x736,0); w(0x73D,0); w(0x726,1)
    if c.world==0 then
        w(0x748,0xFF); w(0x563,c.terrain or 5)
    else
        w(0x748,0x34+(c.code or 0))
    end
    age=1
end,emu.callbackType.exec,0xC07B)

emu.addEventCallback(function()
    frame=frame+1
    if done or age==0 then return end
    age=age+1
    local c=cases[idx]
    if age==90 then
        check(r(0x736)==0x0B and r(0x707)==c.world,c.name..' loaded into gameplay')
    elseif age>90 and age<=420 then
        local camX=r(0x72A)*256+r(0xFD)
        for i=0,7 do
            local kind=r(0x68A0+i)
            if kind==4 then
                local tile=r(0x68D8+i)
                local tmr=r(0x68A8+i)
                local wx=r(0x68B8+i)*256+r(0x68B0+i)
                local sx=wx-camX
                local y=r(0x68C0+i)
                local vx=r(0x68C8+i)
                if tile==c.wantTile then seenTile=true else seenBadTile=true end
                if vx==c.wantVx then seenVx=true end
                if tmr>=1 and tmr<=111 then
                    xs[sx]=true; ys[y]=true
                else
                    seenBadTile=true
                end
                if y<0x24 or y>0x93 then
                    seenBadTile=true
                end
                if not trackedSlot then
                    trackedSlot=i; trackedX0=wx; trackedTmr0=tmr; trackedAge0=age
                elseif trackedSlot==i then
                    local dx=wx-trackedX0
                    if (c.wantVx==0x01 and dx>0) or (c.wantVx==0xFF and dx<0) then
                        seenMove=true
                    end
                    if age-trackedAge0>=16 and not seenSlowSpeed then
                        local adx=math.abs(dx)
                        if adx>=1 and adx<=3 then seenSlowSpeed=true end
                    end
                    if c.shot and not shotTaken and tmr<trackedTmr0-4 then
                        local png=emu.takeScreenshot()
                        local f=assert(io.open(OUTPUT_DIR..'/'..c.shot..'.png','wb'))
                        f:write(png); f:close()
                        shotTaken=true
                    end
                end
            elseif trackedSlot==i then
                seenExpire=true
                trackedSlot=nil
            end
        end
        for o=0x68,0xFC,4 do
            local oy=r(0x6500+o)
            local ot=r(0x6501+o)
            local oa=r(0x6502+o)
            if oy<0xF0 and ot==c.wantTile and oa==c.wantAttr then
                seenAttr=true
            end
        end
        if age==420 then
            local nx,ny=0,0
            for _ in pairs(xs) do nx=nx+1 end
            for _ in pairs(ys) do ny=ny+1 end
            check(seenTile and not seenBadTile,c.name..' spawned only expected wind tile & bounds')
            check(seenVx,c.name..' matched wind direction')
            check(seenAttr,c.name..' emitted OAM with Palette 3 & expected H-flip')
            check(seenMove and seenExpire,c.name..' moved in wind direction and expired')
            check(seenSlowSpeed,c.name..' drifted at ~2x cloud speed (1-3 px in 16 frames)')
            check(nx>=2 and ny>=2,string.format('%s varied X (%d) and Y (%d)',c.name,nx,ny))
            age=0
        end
    end
end,emu.eventType.endFrame)
