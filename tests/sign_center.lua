-- Verify that intact town signs are centered horizontally (stripping leading
-- spaces) and vertically, while burned signs remain top-left aligned.
dofile(TEST_DIR..'/newgame.lua')
local m=emu.memType.nesMemory
local function r(a)return emu.read(a,m)end
local function w(a,v)emu.write(a,v,m)end

local frame,age,phase,errors=0,0,0,0
local pending,done=false,false
local want=nil
local f=assert(io.open(OUTPUT_DIR..'/sign-center.txt','w'))
local function check(ok,msg)
    f:write((ok and 'PASS ' or 'FAIL ')..msg..'\n');f:flush()
    if not ok then errors=errors+1 end
end
local function idle()return {start=false,select=false,a=false,b=false,up=false,down=false,left=false,right=false}end
local function px()return r(0x4D)end
local function talking()return r(0x74C)~=0 end

-- Capture each letter written by bank3_Load_a_letter ($B743: STA $0301).
local letters={}
emu.addMemoryCallback(function()
    if phase~=1 and phase~=3 then return end
    if not talking() then return end
    -- Other PRG banks (grown portal code) also execute at $B743; keep only bank 3 (PRG offset $F743).
    local rom=emu.convertAddress(0xB743,emu.memType.nesMemory)
    if not rom or rom.address~=0xF743 then return end
    local addr=r(0x0302)*256+r(0x0303)
    local tile=r(0x0306)
    -- Convert PPU nametable address to (row, col) in 0..31 / 0..63 across $2000/$2400
    local nt=math.floor((addr-0x2000)/0x400)
    local off=addr%0x400
    local row=math.floor(off/32)+1      -- $0302/$0303 points to the accent row; letter is +1 row below
    local col=(off%32)+nt*32
    letters[#letters+1]={row=row,col=col,tile=tile}
end,emu.callbackType.exec,0xB743)

emu.addEventCallback(function()
    local b=newGameInput(frame)
    if frame>=1000 then
        b=idle()
        if want then for k,v in pairs(want) do b[k]=v end end
    end
    emu.setInput(b,0)
end,emu.eventType.inputPolled)

emu.addMemoryCallback(function()
    if not pending then return end
    pending=false
    phase=1;age=0
end,emu.callbackType.exec,0xC07B)

local talkStep,lastPtr,stable=0,0,0
local function ptr()return r(0x569)+r(0x56A)*256 end
local function boxTextLeftCol()
    -- DLG_TEXT_OFFSET_X ($68) + ScrollX ($072C + $072A*256), rounded to 16px metatile, /8
    local scrollX=r(0x072C)+r(0x072A)*256
    local x=(scrollX+0x68)-( (scrollX+0x68)%16 )
    return math.floor(x/8)%64
end

local function verifyAndClose(tag, expectCentered)
    local baseCol=boxTextLeftCol()
    -- Group letters by row
    local byRow={}
    local rows={}
    for _,l in ipairs(letters) do
        if not byRow[l.row] then byRow[l.row]={}; rows[#rows+1]=l.row end
        byRow[l.row][#byRow[l.row]+1]=l.col
    end
    table.sort(rows)
    if expectCentered then
        -- Rauru: WELCOME (7) / TO (2) / RAURU (5) -> 3 lines at rows 7, 9, 11
        check(#rows==3,tag..': 3 lines rendered ('..#rows..')')
        check(rows[1]==7 and rows[2]==9 and rows[3]==11,
            string.format('%s: vertically centered at rows 7,9,11 (got %s)',tag,table.concat(rows,',')))
        local c1=byRow[7][1]-baseCol
        local c2=byRow[9][1]-baseCol
        local c3=byRow[11][1]-baseCol
        check(c1==3 and c2==6 and c3==4,
            string.format('%s: horizontally centered cols 3,6,4 (got %d,%d,%d)',tag,c1,c2,c3))
    else
        -- Burned sign: top-left aligned, line 1 starts at row 6, col+0
        check(#rows>=2,tag..': burned sign rendered ('..#rows..' lines)')
        check(rows[1]==6,string.format('%s: burned sign starts at row 6 (got %d)',tag,rows[1] or -1))
        local c1=byRow[6][1]-baseCol
        check(c1==0,string.format('%s: burned sign line 1 starts at col+0 (got %d)',tag,c1))
    end
end

local function talkOnce(target, tag, expectCentered)
    if talkStep==0 then
        if px()<target-12 then want={right=true}
        elseif px()>target+4 then want={left=true}
        else want=nil;talkStep=1;age=0;letters={} end
    elseif talkStep==1 then
        want=(age%20<3) and {up=true} or nil
        if talking() then talkStep=2;want=nil;lastPtr=0;stable=0 end
        if age>400 then check(false,tag..': talk timeout');talkStep=3 end
    elseif talkStep==2 then
        if ptr()~=lastPtr then lastPtr=ptr();stable=0 else stable=stable+1 end
        if stable==40 then
            screenshot(expectCentered and 'sign-center-rauru' or 'sign-center-burned')
            verifyAndClose(tag, expectCentered)
        end
        want=(stable>=40 and age%6<2) and {b=true} or nil
        if not talking() then talkStep=3;want=nil end
    elseif talkStep==3 then
        want=nil;talkStep=0;return true
    end
    return false
end

emu.addEventCallback(function()
    frame=frame+1
    if frame==1000 then
        w(0x707,1);w(0x706,0);w(0x769,3);w(0x561,0)
        w(0x701,0);w(0x75C,0);w(0x704,0);w(0x736,0);w(0x73D,0);w(0x726,1)
    end
    if phase==0 then
        if frame>1150 and r(0x736)==11 then pending=true end
        if frame==1800 then check(false,'Rauru loaded');f:close();stopScenario(1) end
        return
    end
    if done then return end
    age=age+1
    for x=0,5 do if r(0xA1+x)<0x21 then w(0xB6+x,0) end end
    if phase==1 then
        if talkOnce(0x98, 'Rauru intact sign', true) then
            phase=2;age=0
        end
    elseif phase==2 then
        if age<40 then want={left=true}
        elseif age<46 then want={right=true}
        else
            local t=(age-46)%60
            want={b=(t%8)<3}
        end
        local slot
        for x=0,5 do if r(0xB6+x)==1 and r(0xA1+x)==0x22 then slot=x end end
        if slot and r(0x4A0+slot)~=0 then
            want=nil;phase=3;age=0
        elseif age>600 then
            check(false,'burn sign timeout');f:close();stopScenario(1)
        end
    elseif phase==3 then
        if age<20 then want=nil return end
        if talkOnce(0x98, 'Rauru burned sign', false) then
            done=true
            f:write('RESULT '..(errors==0 and 'PASS' or 'FAIL')..'\n');f:close()
            stopScenario(errors==0 and 0 or 1)
        end
    end
    if frame>10000 and not done then
        done=true
        check(false,'timed out in phase '..phase)
        f:close();stopScenario(1)
    end
end,emu.eventType.endFrame)
