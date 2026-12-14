-- Verify proximity-gated false-wall / false-floor / false-ceiling R1 waving
-- on dedicated $9C/$9D tiles in the false_walls test pack.
dofile(TEST_DIR..'/newgame.lua')
local mem=emu.memType.nesMemory
local chr=emu.memType.nesChrRom
local function r(address)return emu.read(address,mem) end
local function readFile(path)
    local file=assert(io.open(path,'rb'))
    local data=file:read('*a')
    file:close()
    return data
end

local buildReport=readFile(OUTPUT_DIR..'/build-report.json')
local digest=assert(buildReport:match('"output_sha256"%s*:%s*"(%x+)"'))
local pack=OUTPUT_DIR..'/test-pack/'..digest:sub(1,12)..'/false_walls/'
local cases={
    {name='fw-p5-46',expectWave=false},
    {name='fw-p5-56',expectWave=true,walkAway=true},
    {name='fw-p6-43',expectWave=true},
    {name='fw-gp-1',expectWave=true},
    {name='fw-gp-11',expectWave=true},
    {name='fw-gp-16',expectWave=true},
    {name='fw-gp-41',expectWave=true},
    {name='fw-gp-45',expectWave=true},
}
local report=assert(io.open(OUTPUT_DIR..'/false_wall_shimmer.txt','w'))
local index,age,errors=0,0,0
local pending=true
local phase='observe'
local stats={}

local function check(ok,message)
    report:write((ok and 'PASS ' or 'FAIL ')..message..'\n')
    if not ok then errors=errors+1 end
end

local function resetStats()
    stats={nearMax=0,nearMin=1,banks={},baseFrames=0,baseBank=nil,ptcl79=0,solidSigs={},falseSigs={}}
end

local function tileSig(bank1k,tileInR1)
    local base=bank1k*1024+tileInR1*16
    local s={}
    for i=0,15 do s[#s+1]=string.format('%02X',emu.read(base+i,chr)) end
    return table.concat(s)
end

emu.addMemoryCallback(function()
    if not pending then return end
    pending=false
    index=index+1
    local case=cases[index]
    if not case then
        report:write('RESULT '..(errors==0 and 'PASS' or 'FAIL')..'\n')
        report:close()
        stopScenario(errors==0 and 0 or 1)
        return
    end
    assert(emu.loadSavestate(readFile(pack..case.name..'.mss')),case.name)
    age=0
    phase='observe'
    resetStats()
end,emu.callbackType.exec,0xC07B)

emu.addEventCallback(function()
    local case=cases[index]
    if not case or pending or phase~='walk_away' then return end
    emu.setInput({left=true},0)
end,emu.eventType.inputPolled)

emu.addEventCallback(function()
    local case=cases[index]
    if not case or pending then return end
    age=age+1
    local near=r(0x694B)
    local bank=r(0x64EF)
    if near>stats.nearMax then stats.nearMax=near end
    if near<stats.nearMin then stats.nearMin=near end
    stats.banks[bank]=true
    if phase=='observe' then
        for i=0,7 do
            if r(0x68A0+i)~=0 and r(0x68D8+i)==0x79 then stats.ptcl79=stats.ptcl79+1 end
        end
        if not stats.baseBank and (bank % 8)==6 then stats.baseBank=bank end
        if bank==stats.baseBank then stats.baseFrames=stats.baseFrames+1 end
        stats.solidSigs[tileSig(bank-1,0x64)]=true
        stats.falseSigs[tileSig(bank,0x1C)]=true
        if age>=260 then
            local bankCount,solidCount,falseCount=0,0,0
            for _ in pairs(stats.banks) do bankCount=bankCount+1 end
            for _ in pairs(stats.solidSigs) do solidCount=solidCount+1 end
            for _ in pairs(stats.falseSigs) do falseCount=falseCount+1 end
            check(stats.ptcl79==0,string.format('%s: no $79 shimmer particles (%d)',case.name,stats.ptcl79))
            if case.expectWave then
                check(stats.nearMax==1,string.format('%s: FX_FALSE_NEAR == 1 near false wall',case.name))
                check(bankCount==4,string.format('%s: R1 cycles through 4 CHR banks (got %d)',case.name,bankCount))
                check(stats.baseFrames>=180,string.format('%s: R1 rests on base bank most of cycle (%d/260)',case.name,stats.baseFrames))
                check(solidCount==1,string.format('%s: solid brick $64 stays identical across banks (%d)',case.name,solidCount))
                check(falseCount==4,string.format('%s: false brick $9C has 4 distinct ripple frames (%d)',case.name,falseCount))
            else
                check(stats.nearMax==0,string.format('%s: FX_FALSE_NEAR == 0 with no false wall',case.name))
                check(bankCount==1,string.format('%s: R1 stays on 1 static base bank (got %d)',case.name,bankCount))
            end
            if case.walkAway then
                phase='walk_away'
                age=0
            else
                pending=true
            end
        end
    elseif phase=='walk_away' then
        if age==48 then
            resetStats()
        elseif age>=88 then
            local bankCount=0
            for _ in pairs(stats.banks) do bankCount=bankCount+1 end
            check(stats.nearMax==0,string.format('%s: FX_FALSE_NEAR drops to 0 after walking away',case.name))
            check(bankCount==1,string.format('%s: R1 returns to 1 static base bank after walking away (got %d)',case.name,bankCount))
            pending=true
        end
    end
end,emu.eventType.endFrame)
