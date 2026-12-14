-- Verify palace lava rising ambience specks (#7 in src/particles.inc):
-- 1) No kind-6 specks spawn when the current screen has no lava, even if ROOM_HAS_LAVA ($64E8) == 1.
-- 2) Specks spawn at varied screen X coordinates using subtle 2-px ember tile $AB (not $53 fireball).
-- 3) Every spawned speck column in $6000-$633F actually contains palace lava ($83 in P1-6/GP).
dofile(TEST_DIR..'/newgame.lua')
local mem=emu.memType.nesMemory
local function r(a)return emu.read(a,mem)end
local function w(a,v)emu.write(a,v,mem)end
local report=assert(io.open(OUTPUT_DIR..'/lava-sparks.txt','w'))
local fails=0
local function check(ok,msg)
    report:write((ok and 'PASS ' or 'FAIL ')..msg..'\n')
    if not ok then fails=fails+1 end
end

local pageBase={0x6000,0x60D0,0x61A0,0x6270}
local function hasLavaAtWorldX(wx,world)
    local page=math.floor(wx/256)
    if page<0 or page>3 then return false end
    local col=math.floor((wx%256)/16)
    local lavaId=0x83
    local base=pageBase[page+1]+col
    local r9=r(base+0x90)
    local r10=r(base+0xA0)
    local r11=r(base+0xB0)
    local r12=r(base+0xC0)
    if world==5 then
        if r10==lavaId and r9<0x80 then return true end
        if r10==0x40 and r11==lavaId then return true end
        return false
    end
    if r11==lavaId and r10<0x80 then return true end
    if r11==0x40 and r12==lavaId then return true end
    return false
end

local cases={
    -- Page 0 of Palace 6 Lava Link room (0x3A): solid floor on screen, lava only on page 1 -> ROOM_HAS_LAVA=1, 0 sparks
    {name='p6-dry-screen-lava-room',world=4,region=2,num=6,code=1,room=0x3A,page=0,expectSparks=false},
    -- Page 1 of Palace 6 Lava Link room (0x3A): lava basin on screen -> sparks at varied X, all on $83 cols
    {name='p6-lavalink-lair',world=4,region=2,num=6,code=1,room=0x3A,page=1,expectSparks=true},
    -- Page 0 of Palace 6 room 0x33: left ledge + right lava -> sparks only on $83 cols
    {name='p6-mixed-ledge-lava',world=4,region=2,num=6,code=1,room=0x33,page=0,expectSparks=true},
}

local frame,idx,age,base,done=0,0,0,nil,false
local sparkCount,badTileCount,badColCount=0,0,0
local xs={}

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
    sparkCount,badTileCount,badColCount=0,0,0
    xs={}
    w(0x707,c.world); w(0x706,c.region)
    w(0x769,c.world)
    w(0x561,c.room); w(0x568,c.num-1); w(0x56B,c.num); w(0x56C,c.code)
    w(0x701,0); w(0x75C,c.page); w(0x704,0); w(0x736,0); w(0x73D,0); w(0x726,1)
    w(0x748,0x34+c.code)
    age=1
end,emu.callbackType.exec,0xC07B)

emu.addEventCallback(function()
    frame=frame+1
    if done or age==0 then return end
    age=age+1
    local c=cases[idx]
    if age==90 then
        check(r(0x736)==0x0B and r(0x707)==c.world and r(0x561)==c.room,
            string.format('%s loaded (mode=%02X world=%d room=%02X page=%d hasLava=%d)',
                c.name,r(0x736),r(0x707),r(0x561),r(0x72A),r(0x64E8)))
    elseif age>90 and age<=500 then
        local camX=r(0x72A)*256+r(0x72C)
        for i=0,7 do
            if r(0x68A0+i)==6 then
                sparkCount=sparkCount+1
                local tile=r(0x68D8+i)
                local wx=r(0x68B8+i)*256+r(0x68B0+i)
                local sx=wx-camX
                xs[sx]=true
                if tile~=0xAB then badTileCount=badTileCount+1 end
                if not (hasLavaAtWorldX(wx,c.world) and hasLavaAtWorldX(wx+3,c.world) and hasLavaAtWorldX(wx+4,c.world)) then
                    badColCount=badColCount+1
                end
            end
        end
    elseif age==501 then
        local uniqueX=0
        for _ in pairs(xs) do uniqueX=uniqueX+1 end
        if c.expectSparks then
            check(sparkCount>0 and uniqueX>=4 and badTileCount==0 and badColCount==0,
                string.format('%s sparks=%d uniqueX=%d badTile=%d badCol=%d',
                    c.name,sparkCount,uniqueX,badTileCount,badColCount))
        else
            check(sparkCount==0,
                string.format('%s spawned 0 lava sparks on non-lava screen (got %d, hasLava=%d)',
                    c.name,sparkCount,r(0x64E8)))
        end
        age=0
    end
end,emu.eventType.endFrame)
