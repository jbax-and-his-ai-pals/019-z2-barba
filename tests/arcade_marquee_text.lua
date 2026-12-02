-- Barba's Arcade status-bar marquee: the ticker row (NT0 row 1) must always show 32
-- consecutive letters of the ad text, and the ticker must keep stepping.
-- Requires the current-hash 'arcade_hub' test pack (create_test_pack.py --set arcade_hub).
-- Each case loads a checkpoint, then walks/jumps/breathes for a while; at the end of
-- every frame the probe compares NT0 row 1 with ArcadeAdScrollStr at ARCADE_AD_PTR.
local mem=emu.memType.nesMemory
local ppu=emu.memType.nesPpuMemory
local prg=emu.memType.nesPrgRom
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
local report=assert(io.open(OUTPUT_DIR..'/arcade_marquee_text.txt','w'))
local failures=0
local function check(ok,text)
    report:write((ok and 'PASS ' or 'FAIL ')..text..NL);report:flush()
    if not ok then failures=failures+1 end
end

local STR=assert(LABELS.ArcadeAdScrollStr)
local STR_END=assert(LABELS.ArcadeAdScrollEnd)
local TEXT_BANK_BASE=8*0x4000            -- PORTAL_BANK (bank 8) at $8000
local AD_STEP,AD_PTR_LO,AD_PTR_HI=0x6385,0x6386,0x6387

local function textAt(addr)
    while addr>=STR_END do addr=addr-(STR_END-STR) end
    while addr<STR do addr=addr+(STR_END-STR) end
    return emu.read(TEXT_BANK_BASE+addr-0x8000,prg)
end

-- input(age) -> pad
local function walk(dir,frames,extra)
    return function(age)
        local pad={}
        if age<frames then pad[dir]=true end
        if extra then extra(age,pad) end
        return pad
    end
end
local function hop(age,pad) if age%40<6 then pad.a=true end end
local function breathe(age,pad) if age%24<3 then pad.b=true end end
local function zigzag(age)
    local pad={}
    local seg=math.floor(age/50)%2
    if seg==0 then pad.right=true else pad.left=true end
    if age%32<4 then pad.b=true end
    return pad
end

local CASES={
    {name='fresh-still',state='hub-fresh.mss',frames=300,input=walk('right',0)},
    {name='fresh-right',state='hub-fresh.mss',frames=420,input=walk('right',420)},
    {name='fresh-right-left',state='hub-fresh.mss',frames=480,input=function(age)
        if age<240 then return {right=true} end
        return {left=true}
    end},
    {name='clear-right-hop',state='hub-all-clear.mss',frames=420,input=walk('right',420,hop)},
    {name='clear-right-breath',state='hub-all-clear.mss',frames=420,input=walk('right',420,breathe)},
    {name='clear-zigzag',state='hub-all-clear.mss',frames=600,input=zigzag},
}

local index=0
local case=nil
local age=0
local bad=0
local badFrames=0
local checked=0
local firstBad=nil
local lastPtr=nil
local steps=0

local function startCase()
    index=index+1
    case=CASES[index]
    if not case then
        report:write('RESULT '..(failures==0 and 'PASS' or 'FAIL')..NL);report:close()
        local stop=emu.exit or emu.stop
        stop(failures==0 and 0 or 1);return
    end
    check(emu.loadSavestate(readFile(pack..case.state)),case.name..' loads '..case.state)
    age=0;bad=0;badFrames=0;checked=0;firstBad=nil;lastPtr=nil;steps=0
end

local pending=false
local boot=0
local function finishCase()
    check(checked>case.frames/2,string.format('%s checked %d frames',case.name,checked))
    check(badFrames==0,string.format('%s marquee row off the text: %d frames%s',
        case.name,badFrames,firstBad and (' first: '..firstBad) or ''))
    -- 12 frames per letter: expect at least half the nominal rate after the ~4-frame draw-in
    check(steps>=math.floor(case.frames/24),string.format('%s ticker stepped %d letters in %d frames',case.name,steps,case.frames))
    case=nil;pending=true
end

local function inArcade()
    return r(0x0736)==0x0B and r(0x0707)==1 and r(0x056B)==0 and r(0x0561)==0x1C
end

local function rowMatches(ptr)
    for k=0,31 do
        if emu.read(0x2020+k,ppu)~=textAt(ptr+k) then return k end
    end
    return nil
end
-- Status-bar marquee: NT0 row 1 holds 32 letters from ARCADE_AD_PTR. At the end of a frame
-- the newest step may still be queued, so the row on screen is at ptr or ptr-1.
local function checkFrame()
    if not inArcade() or r(AD_STEP)~=3 or r(0x0524)~=0 or r(0x074C)~=0 then return end
    local ptr=r(AD_PTR_LO)+256*r(AD_PTR_HI)
    if lastPtr and ptr~=lastPtr then steps=steps+1 end
    lastPtr=ptr
    checked=checked+1
    local k=rowMatches(ptr)
    if k and rowMatches(ptr-1) then
        bad=bad+1;badFrames=badFrames+1
        if not firstBad then
            firstBad=string.format('age %d col %d nt=%02X want=%02X',age,k,emu.read(0x2020+k,ppu),textAt(ptr+k))
        end
    end
end

emu.addMemoryCallback(function()
    if pending then pending=false;startCase() end
end,emu.callbackType.exec,0xC07B)

emu.addEventCallback(function()
    if not case then
        boot=boot+1
        if boot==20 and index==0 then pending=true end
        return
    end
    age=age+1
    if age>case.frames then finishCase();return end
    checkFrame()
end,emu.eventType.endFrame)

emu.addEventCallback(function()
    if not case then return end
    emu.setInput(case.input(age),0)
end,emu.eventType.inputPolled)
