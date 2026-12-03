-- Driven by tools/frame_diff.py; recipes only, no original game art.
local idx,age,want=0,0,true
local done=false
local log=assert(io.open(FRAME_DIR..'/trace.tsv','w'))
local function read(a) return emu.read(a,emu.memType.nesMemory) end
local function finish()
    done=true
    log:write('RESULT PASS'..string.char(10));log:close()
    local stop=emu.exit or emu.stop;stop(0)
end
emu.addMemoryCallback(function()
    if done or not want then return end
    want=false;idx=idx+1
    if idx>#FRAME_STATES then finish();return end
    local f=assert(io.open(FRAME_STATES[idx],'rb'))
    local data=f:read('*a');f:close()
    assert(emu.loadSavestate(data),'checkpoint rejected: '..FRAME_STATES[idx])
    age=0
end,emu.callbackType.exec,0xC010)
emu.addEventCallback(function()
    local phase=age%210
    emu.setInput({start=false,select=false,up=false,down=false,
        right=age<210 and phase<150,left=age>=210 and phase<150,
        b=age%24<3,a=age%90>=60 and age%90<72},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
    if done or idx==0 or want then return end
    age=age+1
    -- World, region, room, player world X/page/Y, overworld X/Y, screen X.
    local values={idx,age,read(0x707),read(0x706),read(0x561),
        read(0x4D),read(0x3B),read(0x29),read(0x73),read(0x74),read(0xCC)}
    log:write(table.concat(values,'	')..string.char(10))
    if FRAME_CAPTURES[age] then
        local stem=FRAME_DIR..'/'..idx..'-'..age
        local f=assert(io.open(stem..'.png','wb'));f:write(emu.takeScreenshot());f:close()
        local px=emu.getScreenBuffer();local rows={}
        for y=0,239 do
            local row={}
            for x=0,255 do
                local v=px[y*256+x+1]
                row[#row+1]=string.char((v>>16)&255,(v>>8)&255,v&255)
            end
            rows[#rows+1]=table.concat(row)
        end
        f=assert(io.open(stem..'.rgb','wb'));f:write(table.concat(rows));f:close()
    end
    if age>=420 then want=true;log:flush() end
end,emu.eventType.endFrame)
