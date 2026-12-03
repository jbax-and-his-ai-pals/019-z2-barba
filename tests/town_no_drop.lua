-- Towns never drop items (tile $72 of a town P-bag is the combo "4" glyph in R3 bank 182).
-- Needs the World pack for the current build (python tools/create_test_pack.py --set world):
-- loads Ruto (World F2), primes the vanilla 6th-kill drop counters and touch-kills villagers
-- and guards with STAR, then reloads Ruto and repeats with 3 LUCKY charges. No kill may reach the drop spawn ($DE20),
-- LUCKY must keep its charges and the vanilla kill counters must not move. LUCKY outside towns is
-- covered by arcade_spells_p2.lua.
local folder=assert(emu.getRomInfo().path:match('^(.*)[/\\][^/\\]+$'))
local stateFile=io.open(folder..'/ruto.mss','rb')
if not stateFile then  -- build/barba.nes: use this build's World pack (build/test-pack/<digest>/world)
    local reportFile=assert(io.open(OUTPUT_DIR..'/build-report.json','r'))
    local digest=assert(reportFile:read('*a'):match('"output_sha256": "(%x+)"'));reportFile:close()
    stateFile=assert(io.open(OUTPUT_DIR..'/test-pack/'..digest:sub(1,12)..'/world/ruto.mss','rb'),
        'Generate the World pack first: python tools/create_test_pack.py --set world')
end
local state=stateFile:read('*a')
stateFile:close()

local mem=emu.memType.nesMemory
local function r(a) return emu.read(a,mem) end
local function w(a,v) emu.write(a,v,mem) end
local NL=string.char(10)
local report=assert(io.open(OUTPUT_DIR..'/town_no_drop.txt','w'))
local loaded,frame,spawns,done,reload=false,0,0,false,false
local deaths,eligible={0,0},{0,0}  -- per phase: 1 = vanilla counters, 2 = LUCKY
local function dropBits(code) return r(0x6DF9+code)&0xC0 end
local codes={}

local function finish()
    if done then return end
    done=true
    local ok=true
    local function check(pass,message)
        report:write((pass and 'PASS ' or 'FAIL ')..message..NL)
        if not pass then ok=false end
    end
    check(r(0x0707)==1 and r(0x0736)==0x0B,string.format('Ruto side view (world %d mode $%02X)',r(0x0707),r(0x0736)))
    check(eligible[1]>=1,string.format('drop-eligible kills before LUCKY (%d of %d)',eligible[1],deaths[1]))
    check(eligible[2]>=1,string.format('drop-eligible kills with LUCKY on (%d of %d; all: %s)',eligible[2],deaths[2],table.concat(codes,' ')))
    check(spawns==0,'no kill spawned an item drop ('..spawns..' spawns)')
    check(r(0x6683)==3,'LUCKY kept its 3 charges in town (count '..r(0x6683)..')')
    check(r(0x05DE)==5 and r(0x05DF)==5 and r(0x05E0)==5,
        string.format('vanilla 6th-kill counters untouched ($05DE-$05E0 = %d %d %d)',r(0x05DE),r(0x05DF),r(0x05E0)))
    report:write('RESULT '..(ok and 'PASS' or 'FAIL')..NL)
    report:close()
    emu.stop(ok and 0 or 1)
end

emu.addMemoryCallback(function()
    if loaded and not reload then return end
    loaded,reload=true,false
    assert(emu.loadSavestate(state))
    w(0x05DE,5);w(0x05DF,5);w(0x05E0,5)          -- next kill of any class is the vanilla 6th
    if frame>=750 then w(0x6683,3) end            -- phase 2: 3 LUCKY forced drops pending
end,emu.callbackType.exec,0xC07B)
emu.addMemoryCallback(function()
    if not loaded then return end
    local phase=frame<750 and 1 or 2
    local code=r(0xA1+r(0x10))
    deaths[phase]=deaths[phase]+1
    if dropBits(code)~=0 then eligible[phase]=eligible[phase]+1 end
    codes[#codes+1]=string.format('$%02X',code)
end,emu.callbackType.exec,0xE880)
emu.addMemoryCallback(function()
    if loaded then spawns=spawns+1 end
end,emu.callbackType.exec,0xDE20)
emu.addEventCallback(function()
    local right=(frame//400)%2==0
    emu.setInput({right=right,left=not right},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
    if not loaded or done then return end
    frame=frame+1
    if frame==750 then reload=true end            -- phase 2: fresh Ruto (one guard per load)
    w(0x6680,r(0x6680)|0x90);w(0x668F,200)        -- keep STAR (bit 4) and LUCKY (bit 7) on
    if frame%30==0 then                           -- pull one live actor onto Barba for a STAR touch,
        local pick                                -- drop-eligible guards/villagers first
        for x=0,5 do
            if r(0xB6+x)==1 and r(0xA1+x)>=2 and (not pick or dropBits(r(0xA1+x))~=0) then pick=x end
        end
        if pick then w(0x4E+pick,r(0x4D));w(0x3C+pick,r(0x3B));w(0x2A+pick,r(0x29)) end
    end
    if frame==1500 then finish() end
end,emu.eventType.endFrame)
