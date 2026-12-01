-- Requires a current Edge Scenarios pack. Observe actual GAME OVER DMC writes.
dofile(TEST_DIR..'/newgame.lua')
local mem=emu.memType.nesMemory
local function r(a)return emu.read(a,mem)end
local frame, loaded, loadFrame, sawScreen = 0, false, 0, false
local starts, lengths, addresses, rates = {}, {}, {}, {}
local requestFrame=nil
local file=assert(io.open(OUTPUT_DIR..'/build-report.json','r'))
local buildReport=file:read('*a');file:close()
local digest=buildReport:match('"output_sha256"%s*:%s*"(%x+)"')
local compact=buildReport:find('"game_over_shared_laugh"',1,true)~=nil
local banked=LABELS.RoarRestoreBank~=nil
local statePath=OUTPUT_DIR..'/test-pack/'..digest:sub(1,12)..'/edges/game-over-danger.mss'
local rom, bankModes, restores = nil, {}, {}
local fetches, enableWrites = {}, {}
if banked then
    local romFile=assert(io.open(OUTPUT_DIR..'/barba.nes','rb'))
    rom=romFile:read('*a');romFile:close()
end
local function matchesBank(page,address,count)
    local offset=16+page*0x2000+address-0xE000
    for i=1,count do
        if r(address+i-1)~=rom:byte(offset+i) then return false end
    end
    return true
end
emu.addMemoryCallback(function(addr,value)
    if loaded and value==2 and requestFrame==nil then requestFrame=frame end
end,emu.callbackType.write,0xE9)
emu.addMemoryCallback(function()
    if loaded then sawScreen=true end
end,emu.callbackType.exec,0xCA72)
emu.addMemoryCallback(function(addr,value)
    if not loaded or r(0x07FA)~=2 then return end
    if addr==0x4012 then addresses[#addresses+1]=value end
    if addr==0x4010 then rates[#rates+1]=value end
    if addr==0x4013 then
        starts[#starts+1]=frame;lengths[#lengths+1]=value
    end
end,emu.callbackType.write,0x4010,0x4013)
if banked then
    emu.addMemoryCallback(function(_,value)
        if not loaded then return end
        bankModes[#bankModes+1]=value
        if value==1 then restores[#restores+1]=frame end
    end,emu.callbackType.write,0x5FF0)
    emu.addMemoryCallback(function(_,value)
        local i=#starts
        if not loaded or value~=0x1F or r(0x07FA)~=2 or i==0 then return end
        enableWrites[i]=(enableWrites[i] or 0)+1
    end,emu.callbackType.write,0x4015)
    -- This address range contains only sample data. Inspect the actual APU
    -- fetches, including any repeat fetches caused by late $4015 writes.
    emu.addMemoryCallback(function(address,value)
        local i=#starts
        if not loaded or r(0x07FA)~=2 or i==0 then return end
        local physical=emu.convertAddress(address,mem).address
        local sampleStart=0xC000+addresses[i]*64
        local sampleRead=fetches[i] or {count=0,correct=true}
        sampleRead.correct=sampleRead.correct and address==sampleStart+sampleRead.count
            and physical//0x2000==15 and value==rom:byte(16+physical+1)
        sampleRead.count=sampleRead.count+1
        fetches[i]=sampleRead
    end,emu.callbackType.read,0xF400,0xFD70)
end
emu.addMemoryCallback(function()
    if frame>=120 and not loaded then
        local f=assert(io.open(statePath,'rb'));local state=f:read('*a');f:close()
        assert(emu.loadSavestate(state),'Cannot load danger state')
        loaded=true;loadFrame=frame
    end
end,emu.callbackType.exec,0xC07B)
emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
    frame=frame+1
    if loaded and frame-loadFrame==600 then
        local report=assert(io.open(OUTPUT_DIR..'/game_over_audio.txt','w'))
        local errors=0
        local function check(ok,msg)
            report:write((ok and 'PASS ' or 'FAIL ')..msg..'\n')
            if not ok then errors=errors+1 end
        end
        check(sawScreen,'natural death reaches native GAME OVER')
        check(#starts==5,'exactly five laughs ('..#starts..')')
        if compact or banked then
            report:write('INFO initial request frame='..tostring(requestFrame)..'\n')
            -- Native requests reach the audio driver one frame later; add 36.
            check(requestFrame~=nil and starts[1]~=nil and starts[1]-requestFrame==37,
                'initial laugh adds 36 frames after the native one-frame handoff')
        end
        for i=1,#starts do report:write(string.format('INFO %d frame=%d address=%02X length=%02X\n',i,starts[i],addresses[i],lengths[i])) end
        local expectedAddress={0xD0,0xDC,0xE1,0xE7,0xEA}
        local expectedLength={14,10,12,8,8}
        if compact then
            -- No-portal Souls builds trim the roar to $FC40; compact laughs at $FC40/$FC80/$FCC0/$FD00.
            expectedAddress={0xF1,0xF1,0xF2,0xF3,0xF4}
            expectedLength={4,3,3,3,3}
        end
        local expectedRate=compact and {6,6,6,10,10} or {15,15,15,15,15}
        for i=1,5 do
            check(addresses[i]==expectedAddress[i] and lengths[i]==expectedLength[i],
                'laugh '..i..' uses its octave-up sample and shortened length')
            check(rates[i]==expectedRate[i],'laugh '..i..' follows the original descending contour one octave up')
            if i>1 then
                check(starts[i]~=nil and starts[i-1]~=nil and starts[i]-starts[i-1]==23,
                    'laugh '..i..' preserves native 23-frame spacing')
            end
            if banked then
                check(enableWrites[i]==1, 'laugh '..i..' enables DMC exactly once')
                local sampleRead=fetches[i]
                check(sampleRead~=nil and sampleRead.correct and sampleRead.count==lengths[i]*16+1,
                    'laugh '..i..' fetches only its complete waveform ('..(sampleRead and sampleRead.count or 0)..' bytes)')
                check(bankModes[i*2-1]==2 and bankModes[i*2]==1 and restores[i]~=nil
                    and starts[i]~=nil and restores[i]-starts[i]<=5,
                    'laugh '..i..' switches banks only for its DMA window')
            end
        end
        if banked then
            check(#bankModes==10 and matchesBank(31,0xF400,128),
                'the normal roar bank is restored after all five laughs')
        end
        report:write('RESULT '..(errors==0 and 'PASS' or 'FAIL')..'\n');report:close()
        stopScenario(errors==0 and 0 or 1)
    end
    if frame>2000 then error('game-over audio scenario timed out') end
end,emu.eventType.endFrame)
