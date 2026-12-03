-- Census tour: loads every test-pack checkpoint and plays it for a few seconds so the
-- vanilla sprite census (tests/chr_census.lua) sees rooms no scenario visits.
-- Run through tools/pack_tour.py, which writes build/pack-tour-list.txt (one .mss path per
-- line) for the current build's test packs. Each checkpoint: walk right, then left, with
-- fireball taps and a jump, so enemies wake up and native projectiles/items get drawn.
local list={}
local f=assert(io.open(OUTPUT_DIR..'/pack-tour-list.txt','r'),'Run python tools/pack_tour.py')
for line in f:lines() do if line~='' then list[#list+1]=line end end
f:close()
local FRAMES=PACK_TOUR_FRAMES or 420
local idx,age,loaded=0,0,0
local want=true
local report=assert(io.open(OUTPUT_DIR..'/pack_tour.txt','w'))
report:write('INFO checkpoints '..#list..string.char(10))
report:flush()

local function finish()
    report:write(string.format('INFO loaded %d of %d checkpoints',loaded,#list)..string.char(10))
    report:write((loaded==#list and 'RESULT PASS' or 'RESULT FAIL')..' pack tour'..string.char(10))
    report:close()
    local stop=emu.exit or emu.stop
    stop(0)
end

emu.addMemoryCallback(function()
    if not want then return end
    want=false
    idx=idx+1
    if idx>#list then finish();return end
    local s=io.open(list[idx],'rb')
    if not s then
        report:write('FAIL missing '..list[idx]..string.char(10))
        want=true
        return
    end
    local data=s:read('*a');s:close()
    if emu.loadSavestate(data) then
        loaded=loaded+1
        report:write('INFO '..list[idx]..string.char(10))
        report:flush()
    else
        report:write('FAIL could not load '..list[idx]..string.char(10))
    end
    age=0
end,emu.callbackType.exec,0xC010)

emu.addEventCallback(function()
    local phase=age%210
    local b={start=false,select=false,up=false,down=false,
        right=age<FRAMES//2 and phase<150,left=age>=FRAMES//2 and phase<150,
        b=(age%24)<3,a=(age%90)>=60 and (age%90)<72}
    emu.setInput(b,0)
end,emu.eventType.inputPolled)

emu.addEventCallback(function()
    age=age+1
    if age>=FRAMES and not want then want=true end
end,emu.eventType.endFrame)
