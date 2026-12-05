-- Passive CPU-bus timing monitor. No writes or changes to emulated state.
do
    local mem=emu.memType.nesDebug
    local function rd(a) return emu.read(a,mem) end
    local name=PPU_NAME or 'scenario'
    local base=OUTPUT_DIR..'/'..name..'-ppu'
    local trace=assert(io.open(base..'.csv','w'))
    trace:write('frame,scanline,cycle,pc,address,value\n')
    local frame,writes,fails,late=0,0,0,0
    local messages,seen,rows={},{},{}
    local select,pending,interrupted,irq=0,nil,nil,false
    local target=nil
    local z2=LABELS and LABELS.IrqSetup6~=nil
    local flush
    local function fail(kind,s,a,v,detail)
        fails=fails+1
        local key=kind..':'..s['cpu.pc']..':'..s['ppu.scanline']
        if not seen[key] and #messages<40 then
            seen[key]=true
            local shot=base..'-'..(#messages+1)..'.png'
            messages[#messages+1]=string.format(
                '%s frame=%d scanline=%d cycle=%d pc=$%04X address=$%04X value=$%02X %s png=%s',
                kind,frame,s['ppu.scanline'],s['ppu.cycle'],s['cpu.pc'],a,v,detail or '',shot)
            local f=assert(io.open(shot,'wb'));f:write(emu.takeScreenshot());f:close()
            flush()
        end
    end
    flush=function()
        local f=assert(io.open(base..'.txt','w'))
        f:write(string.format('INFO frames=%d writes=%d failures=%d late=%d z2=%s mmc3=%s\n',
            frame,writes,fails,late,tostring(z2),tostring(PPU_MMC3)))
        for _,m in ipairs(messages) do f:write('FAIL '..m..'\n') end
        f:write('RESULT '..(fails==0 and 'PASS' or 'FAIL')..' ppu watchdog\n');f:close()
    end
    local function allowed(kind,pc,line)
        if not z2 then return false end
        for _,e in ipairs(PPU_EXCEPTIONS or {}) do
            local testLine=e.relative and target and line-target or line
            if kind==e.kind and pc==e.pc and testLine>=e.lo and testLine<=e.hi then return true end
        end
        return false
    end
    local function observe(a,v)
        local s=emu.getState()
        z2=LABELS and LABELS.IrqSetup6~=nil and rd(0xFFFE)==0xAE and rd(0xFFFF)==0xD4
        local line,pc=s['ppu.scanline'],s['cpu.pc']
        writes=writes+1
        rows[#rows+1]=string.format('%d,%d,%d,%04X,%04X,%02X\n',
            frame,line,s['ppu.cycle'],pc,a,v)
        if a>=0x2000 and a<=0x3FFF then a=0x2000+(a&7) end
        local visible=line>=0 and line<=239
        -- PPUMASK in emulator state survives savestate loads (a cached last write does not).
        local rendering=s['ppu.mask']
        if rendering==nil then
            rendering=(s['ppu.mask.backgroundEnabled'] and 8 or 0)|(s['ppu.mask.spritesEnabled'] and 16 or 0)
        end
        if (a==0x2006 or a==0x2007) and visible and rendering&0x18~=0
                and not allowed('ppu',pc,line) then
            fail('visible-ppu',s,a,v)
        elseif a==0x4014 and (line<241 or line>260) then
            fail('oam-outside-vblank',s,a,v)
        end
        if not PPU_MMC3 or a<0x8000 or a>=0xA000 then return end
        if a&1==0 then
            select=v&7
            if not irq then pending={pc=pc,select=select};interrupted=nil end
        else
            if not irq and interrupted and select~=interrupted.select then
                fail('torn-pair',s,a,v,string.format('select_pc=$%04X irq_between=true',interrupted.pc))
            end
            if visible and rendering&0x18~=0 and select<=5 and not allowed('chr',pc,line) then
                fail('visible-chr',s,a,v,'R'..select)
            end
            if not irq then pending=nil;interrupted=nil end
        end
    end
    emu.addMemoryCallback(observe,emu.callbackType.write,0x2000,0x3FFF)
    emu.addMemoryCallback(observe,emu.callbackType.write,0x4014)
    emu.addMemoryCallback(observe,emu.callbackType.write,0x8000,0xFFFF)
    -- Canonicalize mirrored PPU registers before checking, but retain bus address in trace.
    -- IRQ entry/exit preserves a mainline pending select even when the handler writes its own pairs.
    if z2 then
        emu.addMemoryCallback(function()
            local s=emu.getState()
            if target and s['ppu.scanline']~=target then
                fail('irq-drift',s,0x2000,rd(0x64D6),'target='..target)
            end
        end,emu.callbackType.exec,0xD4C0)
        emu.addEventCallback(function()
            if rd(0xFFFE)~=0xAE or rd(0xFFFF)~=0xD4 then return end
            irq=true
            if pending then interrupted=pending end
            local s=emu.getState()
            local stage,count=rd(0x64D6),rd(0x64D7)
            if stage<count and count<=4 then
                target=rd(0x64D8)
                for i=1,stage do target=target+rd(0x64D8+i)+1 end

            end
        end,emu.eventType.irq)
        emu.addMemoryCallback(function() irq=false end,emu.callbackType.exec,0xFF99)
        if LABELS.VblankOverrun6 then
            emu.addMemoryCallback(function() late=late+1 end,emu.callbackType.exec,LABELS.VblankOverrun6)
        end
    end
    emu.addEventCallback(function()
        frame=frame+1
        if #rows>0 then trace:write(table.concat(rows));rows={} end
        trace:flush()
        flush()
    end,emu.eventType.endFrame)
    flush()
end
