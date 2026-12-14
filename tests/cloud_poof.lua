-- Fireball-vs-cloud collision and poof FX across outdoor towns (West & East),
-- outdoor palaces, and overworld encounters, plus room-transition reset.
dofile(TEST_DIR..'/newgame.lua')
local mem=emu.memType.nesMemory
local ppu=emu.memType.nesPpuMemory
local function r(a)return emu.read(a,mem)end
local function w(a,v)emu.write(a,v,mem)end
local report=assert(io.open(OUTPUT_DIR..'/cloud-poof.txt','w'))
local fails=0
local function check(ok,msg)
    report:write((ok and 'PASS ' or 'FAIL ')..msg..'\n')
    if not ok then fails=fails+1 end
end

local cases={
    {name='rauru-street',world=1,region=0,num=1,code=0,room=0,town=true,cloudIdx=2,skyX=224,y=89,wantTile=0xB5},
    {name='nabooru-street',world=2,region=2,num=1,code=0,room=0,town=true,cloudIdx=2,skyX=224,y=89,wantTile=0xB5},
    {name='p1-entrance',world=3,region=0,num=1,code=0,room=0,cloudIdx=1,skyX=128,y=39,wantTile=0x7B},
    {name='west-grass',world=0,region=0,terrain=5,enc=true,cloudIdx=1,skyX=0xB0,y=0x30,wantTile=0x7B},
}

local frame,idx,age,base,done=0,0,0,nil,false
local hitPoof,hitParticles,hitTileOk,hitBgErased=false,false,false,false
local beforeCount,holdFire=0,false

local function countCloudSprites(c)
    local n=0
    local t0=c.town and 0x8D or 0xC1
    local t1,t2=t0+2,t0+4
    for o=0x68,0xFC,4 do
        local y=r(0x6500+o)
        local t=r(0x6501+o)
        if y<0xF0 and (t==t0 or t==t1 or t==t2) then n=n+1 end
    end
    return n
end

local function placeBarbaForShot(c)
    local camX=r(0x72A)*256+r(0xFD)
    local drift=(r(0x64FD)&1)*256+r(0x64FC)
    local skyScroll=(camX//2+drift)%512
    local cloudScrX=(c.skyX-skyScroll)%512
    local bx=camX+cloudScrX-12
    if bx<camX+16 then bx=camX+16 end
    w(0x4D,bx%256)
    w(0x3B,bx//256)
    w(0x29,c.y)
    w(0x9F,1) -- face right
    w(0x0479,0)
    holdFire=true
end

emu.addEventCallback(function()
    if frame<1050 then emu.setInput(newGameInput(frame),0)
    else emu.setInput({b=holdFire},0) end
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
    hitPoof=false; hitParticles=false; hitTileOk=false; hitBgErased=false; holdFire=false
    w(0x707,c.world); w(0x706,c.region)
    w(0x769,c.town and 3 or (c.enc and 1 or 4))
    w(0x561,c.room or 0); w(0x568,(c.num or 1)-1); w(0x56B,c.num or 0); w(0x56C,c.code or 0)
    w(0x701,0); w(0x75C,c.town and 1 or 0); w(0x704,0); w(0x736,0); w(0x73D,0); w(0x726,1)
    if c.enc then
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
        check(r(0x694C)==0,c.name..' reset FX_CLOUD_POOF on room entry')
        if not c.enc then
            beforeCount=countCloudSprites(c)
            check(beforeCount>=4,c.name..' drew on-screen clouds before hit ('..beforeCount..')')
        else
            check(r(0x6002)==0xC2 and r(0x6003)==0xC4,c.name..' placed BG cloud 0 at $6002/$6003')
        end
        placeBarbaForShot(c)
    elseif age>90 and age<=125 then
        if age>=93 then holdFire=false end
        local bit=1<<c.cloudIdx
        if (r(0x694C)&bit)~=0 then hitPoof=true end
        if r(0x6906)>0 then
            hitParticles=true
            for i=0,7 do
                if r(0x68A0+i)~=0 and r(0x68D8+i)==c.wantTile then hitTileOk=true end
            end
        end
        if c.enc and r(0x601B)==0x40 and r(0x601C)==0x40
            and emu.read(0x20D6,ppu)==0xF5 and emu.read(0x20F6,ppu)==0xF5 then
            hitBgErased=true
        end
        if age==125 then
            check(hitPoof,c.name..' set FX_CLOUD_POOF bit on fireball contact')
            check(hitParticles and hitTileOk,c.name..' spawned cloud poof particles')
            if not c.enc then
                local afterCount=countCloudSprites(c)
                check(afterCount<beforeCount,c.name..' hid popped cloud ('..beforeCount..' -> '..afterCount..')')
            else
                check(hitBgErased,c.name..' erased encounter BG cloud from $6000 and PPU')
            end
            age=0
        end
    end
end,emu.eventType.endFrame)
