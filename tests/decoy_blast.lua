-- Detonate in Palace 2, whose enemy table supports both Bot and Bit.
dofile(TEST_DIR..'/newgame.lua')
local mem=emu.memType.nesMemory
local function r(addr) return emu.read(addr,mem) end
local function w(addr,value) emu.write(addr,value,mem) end
local report=assert(io.open(OUTPUT_DIR..'/decoy_blast.txt','w'))
local frame,castAt,detonated,finished,failures=0,nil,false,false,0

local function check(ok,message)
    report:write((ok and 'PASS ' or 'FAIL ')..message..'\n')
    if not ok then failures=failures+1 end
end

local function finish()
    finished=true
    report:write('RESULT '..(failures==0 and 'PASS' or 'FAIL')..'\n')
    report:close()
    stopScenario(failures==0 and 0 or 1)
end

emu.addEventCallback(function()
    local buttons=newGameInput(frame)
    if castAt then buttons.select=frame==castAt end
    emu.setInput(buttons,0)
end,emu.eventType.inputPolled)

emu.addMemoryCallback(function()
    if not castAt or detonated or r(0x66D4)~=16 then return end
    -- Put the floor targets on opposite sides of a world-page boundary.
    -- Freeze their placement at detonation so AI cannot change the result.
    local x,y=0x108,r(0x6687)
    w(0x6685,x%256); w(0x6686,x//256)
    local function place(slot,kind,dx,dy)
        local enemyX=x+dx
        w(0xB6+slot,1); w(0xA1+slot,kind); w(0xC2+slot,4); w(0x040E+slot,0)
        w(0x4E+slot,enemyX%256); w(0x3C+slot,enemyX//256); w(0x2A+slot,y+dy)
    end
    place(1,4,-12,24) -- Bot below the chest row, across the page boundary
    place(2,5,44,24)  -- Bit at the 50% wider reach (old half-width was 32)
    place(3,4,70,24)  -- Bot farther across the same floor
    place(4,4,0,0)    -- Bot overlapping the decoy
    detonated=true
end,emu.callbackType.exec,assert(LABELS.CheckDecoyBlast2))

emu.addEventCallback(function()
    if finished then return end
    frame=frame+1
    if frame==1000 then
        w(0x707,3); w(0x706,0); w(0x769,3); w(0x561,0x14)
        w(0x568,1); w(0x56B,2); w(0x56C,0); w(0x748,0x35)
        w(0x701,0); w(0x75C,1); w(0x704,0); w(0x736,0); w(0x73D,0); w(0x726,1)
    end
    if frame==1080 then
        check(r(0x736)==0x0B and r(0x707)==3 and r(0x561)==0x14,
            string.format('Reached Palace 2 (mode $%02X, world %d, room $%02X)',r(0x736),r(0x707),r(0x561)))
        for slot=0,5 do w(0xB6+slot,0) end
        w(0x4D,0x08); w(0x3B,1); w(0x29,176)
        w(0x773,0xFF); w(0x778,7); w(0x648B,0x57)
        w(0x749,8); w(0x74A,0)
        castAt=frame+1
    end
    if r(0x6684)>2 and castAt then w(0x6684,2) end
    if detonated then
        check(r(0xC2+1)==0,'Ground-level Bot across the page boundary takes blast damage')
        check(r(0xC2+2)==0,'Ground-level Bit takes blast damage at the wider reach')
        check(r(0xC2+3)==4,'Bot farther down the floor stays out of range')
        check(r(0xC2+4)==0,'Bot overlapping the decoy still takes blast damage')
        finish()
    elseif frame==1120 then
        check(false,'DECOY detonated')
        finish()
    end
end,emu.eventType.endFrame)
