-- Arcade spell menu opening keeps every PPU attribute access inside VBlank
-- (audit 2026-12-02: a per-row $2006/$2007 capture on scanlines 0-2 tore the marquee).
-- Requires the current-hash 'arcade_hub' test pack (create_test_pack.py --set arcade_hub).
-- Checks, per case: no $2006/$2007 access on visible scanlines while the menu opens/closes,
-- the six captured attribute rows match the pre-pause nametable, closing restores every
-- attribute byte, and the menu still opens.
dofile(TEST_DIR..'/newgame.lua')
local mem=emu.memType.nesMemory
local ppu=emu.memType.nesPpuMemory
local function r(a) return emu.read(a,mem) end
local function readFile(path)
    local f=assert(io.open(path,'rb'))
    local d=f:read('*a')
    f:close()
    return d
end
local NL=string.char(10)
local digest=assert(readFile(OUTPUT_DIR..'/build-report.json'):match('"output_sha256"%s*:%s*"(%x+)"'))
local pack=OUTPUT_DIR..'/test-pack/'..digest:sub(1,12)..'/arcade_hub/'
local report=assert(io.open(OUTPUT_DIR..'/arcade_pause_vblank.txt','w'))
local failures=0
local function check(ok,text)
    report:write((ok and 'PASS ' or 'FAIL ')..text..NL);report:flush()
    if not ok then failures=failures+1 end
end

-- walk = frames of Right before pausing; pauses = ages that press Start (open, close, ...)
local CASES={
    {name='fresh-still',state='hub-fresh.mss',walk=0,pauses={40,80,150,190}},
    {name='clear-still',state='hub-all-clear.mss',walk=0,pauses={40,80}},
    {name='clear-scrolled',state='hub-all-clear.mss',walk=140,pauses={158,198}},
    -- Select flips card -> spells -> card -> spells, then Start closes from the spells view.
    {name='clear-views',state='hub-all-clear.mss',walk=0,pauses={40,200},selects={75,105,135}},
}
local SPELL_ATTR_NEXT=0x66FF
local SPELL_ATTR_BUF=0x6710

local index=0
local case=nil
local age=0
local pending=false
local frame=0
local mask=0
local snap={}
local visible=0
local captures=0
local captureOk=true
local opened=false
local lastAge=0

local function startCase()
    index=index+1
    case=CASES[index]
    if not case then
        report:write('RESULT '..(failures==0 and 'PASS' or 'FAIL')..NL);report:close()
        stopScenario(failures==0 and 0 or 1);return
    end
    check(emu.loadSavestate(readFile(pack..case.state)),case.name..' loads '..case.state)
    age=0;visible=0;captures=0;captureOk=true;opened=false;snap={}
    lastAge=case.pauses[#case.pauses]+60
end

local function pressing(a)
    for _,p in ipairs(case.pauses) do if a==p then return true end end
    return false
end

emu.addMemoryCallback(function()
    if pending then pending=false;startCase() end
end,emu.callbackType.exec,0xC07B)

emu.addEventCallback(function()
    local b={start=false,select=false,a=false,b=false,up=false,down=false,left=false,right=false}
    if case then
        b.start=pressing(age)
        for _,p in ipairs(case.selects or {}) do if age==p then b.select=true end end
        b.right=age>=8 and age<8+case.walk
    end
    emu.setInput(b,0)
end,emu.eventType.inputPolled)

emu.addMemoryCallback(function(_,v) mask=v end,emu.callbackType.write,0x2001)
local function ppuAccess(kind,address)
    if not case or age<case.pauses[1]-1 or (mask&0x18)==0 then return end
    local s=emu.getState()
    local sl=s['ppu.scanline']
    if sl<0 or sl>=240 then return end
    visible=visible+1
    if visible<=4 then
        report:write(string.format('INFO %s visible %s $%04X sl=%d pc=$%04X pause=%d/%d',
            case.name,kind,address,sl,s['cpu.pc'],r(0x524),r(0x525))..NL)
    end
end
emu.addMemoryCallback(function(a) ppuAccess('W',a) end,emu.callbackType.write,0x2006)
emu.addMemoryCallback(function(a) ppuAccess('W',a) end,emu.callbackType.write,0x2007)
emu.addMemoryCallback(function(a) ppuAccess('R',a) end,emu.callbackType.read,0x2007)

-- All six rows read: compare SPELL_ATTR_BUF with the attribute bytes saved before the pause.
emu.addMemoryCallback(function(_,v)
    if not case or v~=6 then return end
    captures=captures+1
    local x=r(0x72C)+0x28
    local page=r(0x72A)+(x>255 and 1 or 0)
    x=x&0xFF
    local nt=0x23+(page&1)*4
    local c0=x>>5
    for ar=0,5 do
        for i=0,6 do
            local col=c0+i
            local n=nt
            if col>7 then col=col-8;n=n~4 end
            local want=snap[n*256+0xC8+ar*8+col]
            local got=r(SPELL_ATTR_BUF+ar*7+i)
            if want~=got then
                captureOk=false
                report:write(string.format('INFO %s row %d col %d want %s got %02X',
                    case.name,ar,i,want and string.format('%02X',want) or '--',got)..NL)
            end
        end
    end
end,emu.callbackType.write,SPELL_ATTR_NEXT)

emu.addEventCallback(function()
    frame=frame+1
    if index==0 then
        if frame==20 then pending=true end
        return
    end
    if pending or not case then return end
    age=age+1
    if age==case.pauses[1]-1 then
        for _,base in ipairs({0x23C0,0x27C0}) do
            for a=base,base+63 do snap[a]=emu.read(a,ppu) end
        end
        report:write(string.format('INFO %s camera %d before pause',case.name,r(0x72A)*256+r(0x72C))..NL)
    end
    if age==case.pauses[1]+30 then opened=r(0x524)==5 end
    if age==lastAge then
        local diffs=0
        for a,v in pairs(snap) do if emu.read(a,ppu)~=v then diffs=diffs+1 end end
        local opens=#case.pauses//2
        check(opened,case.name..' spell menu finishes drawing within 30 frames')
        check(visible==0,string.format('%s no $2006/$2007 access on visible scanlines (%d)',case.name,visible))
        check(captures==opens and captureOk,
            string.format('%s captured attribute rows match the room (%d of %d opens)',case.name,captures,opens))
        check(diffs==0 and r(0x524)==0,
            string.format('%s closing restores every attribute byte (%d differ)',case.name,diffs))
        pending=true
    end
end,emu.eventType.endFrame)
