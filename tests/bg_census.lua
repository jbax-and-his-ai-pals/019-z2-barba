-- Passive background census. Actual PPU fetches resolve the bank AFTER IRQ writes.
-- Ownership follows physical nametable RAM, not guessed scrolling rectangles.
do
    local cpu,ppu,prg,chr=emu.memType.nesMemory,emu.memType.nesPpuMemory,emu.memType.nesPrgRom,emu.memType.nesChrRom
    local f=assert(io.open(BG_VANILLA,'rb'));local vanilla=f:read('*a');f:close()
    local path=OUTPUT_DIR..'/'..BG_NAME..'-bgcensus.txt'
    local owners,buffers,classes,seen,failed,pal={},{},{},{},{},{}
    local screenshots={}
    local frame,writes,fetches,unknown,resets=0,0,0,0,0
    local function rd(a) return emu.read(a,cpu) end
    local function originalOffset(off)
        if BG_REMAP and off>=0x3C000 and off<0x40000 then return off-0x20000 end
        return off
    end
    local function vanillaCode(pc)
        local c=emu.convertAddress(pc,cpu)
        if not c or c.memType~=prg then return false end
        if classes[c.address]~=nil then return classes[c.address] end
        local off=originalOffset(c.address)
        local same=off>=3 and off<=131072
        if same then for i=-3,-1 do
            if emu.read(c.address+i,prg)~=vanilla:byte(17+off+i) then same=false;break end
        end end
        classes[c.address]=same;return same
    end
    local ntMap,chrMap,rowVisible={},{},{}
    local function physical(a)
        if ntMap[a] then return ntMap[a] end
        local c=emu.convertAddress(a,ppu)
        local k=c and (tostring(c.memType)..':'..c.address) or tostring(a)
        ntMap[a]=k;return k
    end
    emu.addMemoryCallback(function() chrMap={};ntMap={} end,emu.callbackType.write,0x8000,0xFFFF)
    emu.addMemoryCallback(function() chrMap={};ntMap={} end,emu.callbackType.write,0x5000,0x5FFF)
    local function flush()
        local o=assert(io.open(path,'w'))
        o:write(string.format('INFO frames=%d writes=%d fetches=%d unknown=%d resets=%d\n',frame,writes,fetches,unknown,resets))
        local keys={};for k in pairs(seen) do keys[#keys+1]=k end;table.sort(keys)
        for _,k in ipairs(keys) do o:write('BGCENSUS '..k..'='..seen[k]..'\n') end
        keys={};for k in pairs(failed) do keys[#keys+1]=k end;table.sort(keys)
        for _,k in ipairs(keys) do o:write('FAIL '..failed[k]..'\n') end
        o:write('RESULT '..(#keys==0 and 'PASS' or 'FAIL')..' background census\n');o:close()
    end
    local function fail(key,msg)
        if failed[key] then return end
        failed[key]=msg
        local count=0;for _ in pairs(failed) do count=count+1 end
        if count<=3 then
            local image=BG_NAME..'-bgcensus-'..count..'.png'
            failed[key]=msg..' evidence='..image
            -- Immediate fallback if a scenario exits mid-frame; refresh after rendering.
            local s=assert(io.open(OUTPUT_DIR..'/'..image,'wb'))
            s:write(emu.takeScreenshot());s:close()
            screenshots[#screenshots+1]=image
        end
        flush()
    end
    -- Update packets ($0302/$0363/$03A4) and the direct palette staging bytes.
    local function bufferWrite(a,v)
        buffers[a]={v=v,owner=vanillaCode(emu.getState()['cpu.pc'])}
    end
    emu.addMemoryCallback(bufferWrite,emu.callbackType.write,0x0300,0x03FF)
    emu.addMemoryCallback(bufferWrite,emu.callbackType.write,0x0471,0x0477)
    local function paletteIndex(a)
        local i=a%32;if i>=16 and i%4==0 then i=i-16 end;return i
    end
    emu.addMemoryCallback(function(_,v)
        local st=emu.getState();local a=st['ppu.videoRamAddr']&0x3FFF
        local pc=st['cpu.pc'];local owner=vanillaCode(pc)
        -- Original NMI packet drain LDA ($00),Y / STA $2007 ($D330/$D332).
        -- RAM packet data belongs to the buffer writer, NOT to the drain.
        local source=nil
        if pc==0xD335 or pc==0xD332 then
            source=(rd(0)+256*rd(1)+st['cpu.y'])&0xFFFF
            if source<0x8000 then
                local b=buffers[source]
                if a>=0x3F00 and b and b.owner and b.v~=v then
                    fail('buffer:'..source,string.format('vanilla palette buffer changed RAM=$%04X PPU=$%04X expected=$%02X actual=$%02X frame=%d',source,a,b.v,v,frame))
                end
                owner=b and b.owner and b.v==v or false
            end
        elseif pc==0xFDBB or pc==0xFDB8 then
            local source=0x471+st['cpu.x'];local b=buffers[source]
            if a>=0x3F00 and b and b.owner and b.v~=v then
                fail('buffer:'..source,string.format('vanilla palette buffer changed RAM=$%04X PPU=$%04X expected=$%02X actual=$%02X frame=%d',source,a,b.v,v,frame))
            end
            owner=b and b.owner and b.v==v or false
        end
        if a>=0x2000 and a<0x3F00 then
            owners[physical(a)]={owner=owner,tile=v};writes=writes+1
        elseif a>=0x3F00 then
            pal[paletteIndex(a)]={v=v&0x3F,owner=owner}
            if source and source>=0x8000 and owner then
                local c=emu.convertAddress(source,cpu)
                if c and c.memType==prg then
                    local off=originalOffset(c.address)
                    if off<131072 then
                        local key=string.format('P:%05X',off)
                        seen[key]=string.format('palette $%04X frame %d',a,frame)
                        if v~=vanilla:byte(17+off) and not BG_APPROVED[key] then
                            fail(key,key..string.format(' palette table changed address=$%04X frame=%d',a,frame))
                        end
                    end
                end
            end
        end
    end,emu.callbackType.write,0x2007)
    local pending=nil
    emu.addMemoryCallback(function() rowVisible={} end,emu.callbackType.write,0x2000,0x2006)
    emu.addEventCallback(function() rowVisible={} end,emu.eventType.startFrame)
    local function clearOwnership()
        resets=resets+1
        owners={};buffers={};pal={};pending=nil;ntMap={};chrMap={};rowVisible={}
    end
    emu.addEventCallback(clearOwnership,emu.eventType.stateLoaded)
    emu.addEventCallback(clearOwnership,emu.eventType.reset)
    -- Mesen Lua LoadState(stream) does NOT emit StateLoaded (only GUI/file loads
    -- do). Preserve its return value while resetting provenance after a successful load.
    local loadState=emu.loadSavestate
    emu.loadSavestate=function(...)
        local ok=loadState(...)
        if ok then clearOwnership() end
        return ok
    end
    -- Attribute reads do not replace the pending tile from a nametable fetch.
    emu.addMemoryCallback(function(a,v)
        if a%1024>=960 then return end
        local row=a//32
        local visible=rowVisible[row]
        if visible==nil then
            local s=emu.getState();local line=s['ppu.scanline']
            visible=line>=31 and line<240 and s['ppu.mask.backgroundEnabled']
            rowVisible[row]=visible
        end
        if not visible then pending=nil;return end
        local o=owners[physical(a)]
        if o and o.owner and o.tile==v then pending={a=a,t=v} else pending=nil;unknown=unknown+1 end
    end,emu.callbackType.read,0x2000,0x2FFF,emu.cpuType.nes,ppu)
    local checked={}
    emu.addMemoryCallback(function(a)
        local p=pending;if not p then return end
        pending=nil
        if (a%4096)//16~=p.t then return end
        local window=a//1024
        local base=chrMap[window]
        if base==nil then
            local c=emu.convertAddress(window*1024,ppu)
            base=c and c.memType==chr and c.address or false;chrMap[window]=base
        end
        if not base then return end
        local off=base+(a%1024)//16*16
        if checked[off] then return end
        local bank,tile=off//1024,(off%1024)//16
        local key=string.format('%d:%02X',bank,tile)
        local st=emu.getState();local line,cycle=st['ppu.scanline'],st['ppu.cycle']
        -- Exclude sprite fetch interval, blanking and HUD scanlines.
        if line<32 or line>=240 or not st['ppu.mask.backgroundEnabled'] then return end
        if not ((cycle>=1 and cycle<=256) or (cycle>=321 and cycle<=336)) then return end
        checked[off]=true;fetches=fetches+1
        seen[key]=string.format('frame %d line %d NT $%04X tile $%02X',frame,line,p.a,p.t)
        local src=BG_SOURCES[bank] or (bank<128 and bank or nil)
        local same=src~=nil
        if same then for i=0,15 do
            if emu.read(bank*1024+tile*16+i,chr)~=vanilla:byte(16+131072+src*1024+tile*16+i+1) then same=false;break end
        end end
        if not same and not BG_APPROVED[key] then
            fail(key,string.format('vanilla background changed %s source=%s frame=%d scanline=%d NT=$%04X pattern=$%04X',key,tostring(src),frame,line,p.a,a))
        end
    end,emu.callbackType.read,0,0x1FFF,emu.cpuType.nes,ppu)
    emu.addEventCallback(function()
        frame=frame+1
        for _,image in ipairs(screenshots) do
            local s=assert(io.open(OUTPUT_DIR..'/'..image,'wb'))
            s:write(emu.takeScreenshot());s:close()
        end
        screenshots={}
        for i,e in pairs(pal) do if e.owner then
            local actual=emu.read(0x3F00+i,ppu)&0x3F
            if actual~=e.v then fail('palette:'..i,string.format('vanilla palette changed address=$%04X expected=$%02X actual=$%02X frame=%d',0x3F00+i,e.v,actual,frame)) end
        end end
        if frame%60==0 then flush() end
    end,emu.eventType.endFrame)
    flush()
end
