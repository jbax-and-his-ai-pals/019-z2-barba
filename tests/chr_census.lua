-- Vanilla sprite-tile census, loaded by tools/emulator_test.py before every Z2 scenario.
-- Writes build/<scenario>-chrcensus.txt; tools/run_suite.py fails the scenario on any FAIL line.
--
-- Every sprite the ORIGINAL game code draws must show original art. A sprite is "vanilla" when
-- the instruction that wrote its tile byte into $0200-$02FF sits at an unchanged PRG offset
-- (Zelda II PRG keeps its original offsets in the combined ROM). For each vanilla sprite on
-- screen (below the HUD split), the 8x16 pair the PPU fetches is compared with the original
-- CHR of its source bank (CENSUS_EXT_SRC maps Barba's extra 1 KB banks to the vanilla bank
-- they were cloned from). Any difference that is not listed as intentional in
-- tools/vanilla_sprite_tiles.json fails: a Barba glyph or art patch on a tile the game draws
-- (b1234 Wise Man "34", the town P-bag "4", the #1064 candle-flame "3").
-- Every (bank, pair) seen is listed as CENSUS lines; tools/chr_census.py --update records them
-- in tools/vanilla_sprite_tiles.json, which tools/build.py then keeps vanilla at build time.
do
    local mem=emu.memType.nesMemory
    local function rd(a) return emu.read(a,mem) end
    local name=CENSUS_NAME or 'scenario'
    local path=OUTPUT_DIR..'/'..name..'-chrcensus.txt'
    local vanillaPath=CENSUS_VANILLA or 'roms/z2.nes'
    local f=io.open(vanillaPath,'rb')
    if not f then return end
    local vanilla=f:read('*a');f:close()
    local PRG0,CHR0=16,16+131072
    local extSrc=CENSUS_EXT_SRC or {}
    local intentional=CENSUS_INTENTIONAL or {}
    local prgMem,chrMem,ppuMem=emu.memType.nesPrgRom,emu.memType.nesChrRom,emu.memType.nesPpuMemory
    local sprMem=emu.memType.nesSpriteRam

    local writer={}       -- $0200 slot -> true when vanilla code wrote its tile byte last
    -- Scenarios that poke $0200 with emu.write (no CPU write, so no writer update) mark the slot as
    -- not vanilla-owned; the next CPU write to its tile byte sets the owner again.
    CENSUS_MARK_FOREIGN=function(slot) writer[slot]=false end
    local shown={}        -- content key of the OAM DMA'd last -> writer class
    local codeClass={}    -- prg offset -> true (vanilla) / false (Barba)
    local pairs_={}       -- 'bank:pair' -> {ok=bool, where=string}
    local reviews={}      -- changed pairs parked for a producer decision
    local fails,failCount,frame,vanillaSprites,barbaSprites,unmatched,moved={},0,0,0,0,0,0

    local function flush()
        local out=io.open(path,'w')
        if not out then return end
        out:write(string.format('INFO frames=%d vanilla_sprites=%d barba_sprites=%d shadow_only=%d vanilla_moved=%d\n',
            frame,vanillaSprites,barbaSprites,unmatched,moved))
        for _,m in ipairs(fails) do out:write('FAIL '..m..'\n') end
        for _,m in ipairs(reviews) do out:write('INFO REVIEW (awaiting producer) '..m..'\n') end
        if failCount>#fails then out:write(string.format('FAIL ... %d more\n',failCount-#fails)) end
        local list={}
        for k,v in pairs(pairs_) do list[#list+1]=k..'='..v.where end
        table.sort(list)
        for _,line in ipairs(list) do out:write('CENSUS '..line..'\n') end
        out:write('RESULT '..(failCount==0 and 'PASS' or 'FAIL')..' chr census\n')
        out:close()
    end
    local function fail(msg)
        failCount=failCount+1
        if #fails<20 then fails[#fails+1]=msg end
        if failCount<=3 then
            local s=io.open(OUTPUT_DIR..'/'..name..'-chrcensus-'..failCount..'.png','wb')
            if s then s:write(emu.takeScreenshot());s:close() end
        end
        flush()
    end

    local function isVanillaCode(pc)
        local c=emu.convertAddress(pc,mem)
        if not c or c.memType~=prgMem then return false end
        local off=c.address
        local known=codeClass[off]
        if known~=nil then return known end
        local vo=off  -- offset of the same byte in the original PRG
        local remap=CENSUS_PRG_REMAP
        if remap and off>=remap.from and off<remap.from+remap.size then vo=off-remap.from+remap.to end
        local v=vo>=3 and vo+3<=131072
        if v then
            -- Mesen reports the PC after the store: check the store's own bytes.
            for i=-3,-1 do
                if emu.read(off+i,prgMem)~=vanilla:byte(PRG0+vo+i+1) then v=false;break end
            end
        end
        codeClass[off]=v
        return v
    end

    local writerPcs={}
    emu.addMemoryCallback(function(addr,val)
        if addr%4~=1 then return end
        local pc=emu.getState()['cpu.pc']
        local v=isVanillaCode(pc)
        writer[(addr-0x201)//4]=v
        if CENSUS_DEBUG then
            local c=emu.convertAddress(pc,mem)
            local k=string.format('%s pc=%04X off=%05X',v and 'V' or 'B',pc,c and c.address or -1)
            local e=writerPcs[k] or {n=0,t={}}
            e.n=e.n+1;e.t[val]=true;writerPcs[k]=e
        end
    end,emu.callbackType.write,0x0201,0x02FD)
    if CENSUS_DEBUG then
        emu.addEventCallback(function()
            local o=io.open(OUTPUT_DIR..'/'..name..'-chrcensus-pcs.txt','w')
            for k,e in pairs(writerPcs) do
                local ts={}
                for v in pairs(e.t) do ts[#ts+1]=string.format('%02X',v) end
                table.sort(ts)
                o:write(e.n..' '..k..' '..table.concat(ts,',')..string.char(10))
            end
            o:close()
        end,emu.eventType.endFrame)
    end

    -- The NMI tail copies $0200 into the rebased OAM shadow at $6500 (tile bit 0 flipped,
    -- slots reordered, Barba sprites added); the NEXT NMI DMAs that shadow. So ownership is
    -- snapshotted when the copy starts and used for sprites of the following DMA, matched
    -- back by content.
    -- Exact (y,tile,attr,x) match first; the palace/lava shake then moves sprites a few
    -- pixels after the copy, so fall back to the same tile+attr within 4 px.
    local function contentKey(y,t,a,x) return y*16777216+t*65536+a*256+x end
    local function snapshot(flip)
        local snap={exact={},near={}}
        for s=0,63 do
            local b=0x200+s*4
            local y,t,a,x=rd(b),rd(b+1),rd(b+2),rd(b+3)
            if y<0xEF then
                local w=writer[s] or false
                t=t~flip
                snap.exact[contentKey(y,t,a,x)]=w
                local k=t*256+a
                local list=snap.near[k] or {}
                list[#list+1]={y=y,x=x,w=w}
                snap.near[k]=list
            end
        end
        return snap
    end
    local function owner(snap,y,t,a,x)
        local w=snap.exact[contentKey(y,t,a,x)]
        if w~=nil then return w end
        for _,e in ipairs(snap.near[t*256+a] or {}) do
            if math.abs(e.y-y)<=4 and math.abs(e.x-x)<=4 then return e.w end
        end
        return nil
    end
    local pending={exact={},near={}}
    shown=pending
    if CENSUS_COPY then
        emu.addMemoryCallback(function()
            local c=emu.convertAddress(CENSUS_COPY.addr,mem)
            if c and c.address==CENSUS_COPY.off then pending=snapshot(1) end
        end,emu.callbackType.exec,CENSUS_COPY.addr,CENSUS_COPY.addr)
    end
    emu.addMemoryCallback(function()
        -- no shadow copy (standalone builds without it): the DMA reads $0200 directly
        shown=CENSUS_COPY and pending or snapshot(0)
    end,emu.callbackType.write,0x4014,0x4014)

    -- CHR mapping per scanline band: start of frame, then after every IRQ split.
    local snaps={}
    local function snapBanks(line)
        local base={}
        for w=0,7 do
            local c=emu.convertAddress(w*1024,ppuMem)
            base[w]=(c and c.memType==chrMem) and c.address or false
        end
        snaps[#snaps+1]={line=line,base=base}
    end
    -- Real PPUMASK per scanline ($FE is only the game's shadow). A sprite on a line with
    -- sprite rendering off is not drawn, e.g. a booth launch that blanks the screen and
    -- then swaps CHR mid-frame while the old OAM is still in place.
    local maskNow,maskStart,maskChanges=0x1E,0x1E,{}
    emu.addMemoryCallback(function(_,v)
        maskNow=v
        local sl=emu.getState()['ppu.scanline']
        if sl>=0 and sl<240 then maskChanges[#maskChanges+1]={line=sl,v=v} else maskStart=v end
    end,emu.callbackType.write,0x2001,0x2001)
    local function spritesOn(y)
        local m=maskStart
        for _,c in ipairs(maskChanges) do if c.line<=y+1 then m=c.v end end
        return m&0x10~=0
    end
    emu.addEventCallback(function() snaps={};snapBanks(-1);maskStart=maskNow;maskChanges={} end,emu.eventType.startFrame)
    emu.addEventCallback(function() snapBanks(emu.getState()['ppu.scanline']) end,emu.eventType.irq)
    local function chrOffset(addr,y)
        local snap=snaps[1]
        for i=2,#snaps do if snaps[i].line<=y+1 then snap=snaps[i] end end
        if not snap then
            local c=emu.convertAddress(addr,ppuMem)
            return c and c.memType==chrMem and c.address or nil
        end
        local b=snap.base[addr//1024]
        return b and b+addr%1024 or nil
    end

    local function where()
        return string.format('w%d a%d r%02X v%02X',rd(0x707),rd(0x561),rd(0x76E),rd(0x736))
    end
    local function checkPair(top,y,spr)
        local off=chrOffset(top,y)
        if not off then return end
        local bank,inBank=off//1024,off%1024
        inBank=inBank-inBank%32
        local key=string.format('%d:%02X',bank,inBank//16)
        if pairs_[key] then return end
        local src=extSrc[bank] or (bank<128 and bank or nil)
        local ok=true
        if src==nil then
            -- composite bank (e.g. the Souls boss R5 banks): original art if the pair matches
            -- the same position of any original bank
            ok=false
            for vb=0,127 do
                local base=CHR0+vb*1024+inBank
                local same=true
                for i=0,31 do
                    if emu.read(bank*1024+inBank+i,chrMem)~=vanilla:byte(base+i+1) then same=false;break end
                end
                if same then ok=true;break end
            end
        else
            local base=CHR0+src*1024+inBank
            for i=0,31 do
                if emu.read(bank*1024+inBank+i,chrMem)~=vanilla:byte(base+i+1) then ok=false;break end
            end
        end
        local w=where()
        pairs_[key]={ok=ok,where=w}
        if not ok and intentional[key]=='review' then
            reviews[#reviews+1]=string.format('%s drawn at frame %d (%s; %s)',key,frame,w,spr)
            flush()
        elseif not ok and not intentional[key] then
            fail(string.format('vanilla sprite draws changed CHR pair %s%s at frame %d (%s; %s)',key,
                src==nil and ' (bank has no known vanilla source)' or '',frame,w,spr))
        end
    end

    emu.addEventCallback(function()
        frame=frame+1
        for o=0,252,4 do
            local y=emu.read(o,sprMem)
            if y>=31 and y<0xEF and spritesOn(y) then
                local t,a,x=emu.read(o+1,sprMem),emu.read(o+2,sprMem),emu.read(o+3,sprMem)
                local w=owner(shown,y,t,a,x)
                if w then
                    vanillaSprites=vanillaSprites+1
                    checkPair((t&1)*0x1000+(t&0xFE)*16,y,string.format('OAM $%02X tile $%02X attr $%02X x%d y%d',o,t,a,x,y))
                elseif w==false then barbaSprites=barbaSprites+1
                else
                    unmatched=unmatched+1
                    for _,e in ipairs(shown.near[t*256+a] or {}) do
                        if e.w then moved=moved+1;break end
                    end
                end
            end
        end
        if frame%120==0 then flush() end
    end,emu.eventType.endFrame)
    flush()
end
