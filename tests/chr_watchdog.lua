-- Passive CHR/HUD watchdog, loaded by tools/emulator_test.py before every Z2 scenario.
-- Writes build/<scenario>-chrwatch.txt; tools/run_suite.py fails the scenario on any FAIL line.
-- Active only in side view ($0736 = $0B) while the vanilla HUD meter sprites ($6F/$71) are drawn.
--
-- (a) Reference: at the HUD split IRQ, the meter tiles the PPU fetches ($16E0-$171F) must equal
--     the original ROM's (CHRWATCH_HUD_CHR from roms/z2.nes). Catches b1234's "4"/"3" bars.
-- (b) The meter sprites present must follow from magic/life/containers/levels (b1236: the combo
--     banner took OAM $FC and the life segment vanished).
-- (c) Purity: the same HUD nametable tiles, palette and HUD-band sprites must draw the same
--     pixels. A look counts once it repeats on the next sample (room-load blanking is ignored).
-- (d) R3 allow-list: banks written to sprite slot R3 must be ones the build HUD-checks
--     (native even-sprite-bank windows + assets.R3_EXTENDED_BANKS, as CHRWATCH_R3_ALLOWED).
-- (e) Town glyph census: in a town, only the shout/combo/DECOY OAM slots may draw a glyph
--     pair (catches b1234's Wise Man "34").
-- Coverage: every (slot, bank) written in side view is listed for tools/chr_coverage.py.
do
    local mem=emu.memType.nesMemory
    local function rd(a) return emu.read(a,mem) end
    local name=CHRWATCH_NAME or 'scenario'
    local path=OUTPUT_DIR..'/'..name..'-chrwatch.txt'
    local fails,failCount,samples,keys,mismatchShots={},0,0,0,0
    local hudSeen={}
    local seenSlots={}
    local allowed={}
    for _,b in ipairs(CHRWATCH_R3_ALLOWED or {}) do allowed[b]=true end
    local badR3={}
    local frame,lastKey,stable=0,nil,0
    local meterSeen={}
    local lastSample=nil
    local select=0
    local r3Bank,r4Bank=nil,nil
    local HUD_TOP,HUD_BOTTOM=8,29 -- line 31 is the IRQ split; 30 can show playfield jitter
    local KEY_ADDRS={0x773,0x774,0x783,0x784,0x777,0x778,0x779,0x775,0x776,0x700}

    local function sideView() return rd(0x736)==0x0B end
    local flush
    local function fail(msg)
        failCount=failCount+1
        if #fails<20 then fails[#fails+1]=msg end
        flush()
    end
    flush=function()
        local f=io.open(path,'w')
        if not f then return end
        f:write(string.format('INFO frames=%d hud_samples=%d hud_tile_states=%d\n',frame,samples,keys))
        for _,m in ipairs(fails) do f:write('FAIL '..m..'\n') end
        if failCount>#fails then f:write(string.format('FAIL ... %d more\n',failCount-#fails)) end
        local list={}
        for k in pairs(seenSlots) do list[#list+1]=k end
        table.sort(list)
        f:write('INFO sideview_chr '..table.concat(list,' ')..'\n')
        f:write('RESULT '..(failCount==0 and 'PASS' or 'FAIL')..' chr watchdog\n')
        f:close()
    end

    local function hudDrawn() -- vanilla meter fill sprites present (not e.g. the Arcade marquee room)
        for o=0,252,4 do
            local t=emu.read(o+1,emu.memType.nesSpriteRam)
            if (t==0x6F or t==0x71) and emu.read(o,emu.memType.nesSpriteRam)<0x20 then return true end
        end
        return false
    end
    emu.addMemoryCallback(function(addr,val)
        if addr%2==0 then select=val&7;return end
        if select==4 then r4Bank=val end
        if select>5 or not sideView() then return end
        if select==3 then r3Bank=val end
        local key='R'..select..':'..val
        if not seenSlots[key] then seenSlots[key]=true end
        if select==3 and next(allowed) and not allowed[val] and not badR3[val] and hudDrawn() then
            badR3[val]=true
            fail(string.format('R3 bank %d mapped in side view (world %d area %d room $%02X) is not HUD-checked by the build',
                val,rd(0x707),rd(0x561),rd(0x76E)))
        end
    end,emu.callbackType.write,0x8000,0x9FFF)

    -- 1b. Reference check: at the HUD split IRQ, the meter fill tiles the PPU fetches
    --     ($1000 table, pairs $6E/$70 = bytes $16E0-$171F) must equal the original ROM's.
    local hudChr=CHRWATCH_HUD_CHR
    local irqFrame,badChrBanks=-1,{}
    if hudChr then
        emu.addEventCallback(function()
            if irqFrame==frame or not sideView() or not hudDrawn() then return end
            irqFrame=frame
            local ppu=emu.memType.nesPpuMemory
            for i=1,#hudChr do
                if emu.read(0x16DF+i,ppu)~=hudChr[i] then
                    local b=tostring(r3Bank)
                    if not badChrBanks[b] then
                        badChrBanks[b]=true
                        fail(string.format('HUD meter tile $%02X is not the original art at frame %d (R3 bank %s; world %d area %d room $%02X)',
                            0x6E+((i-1)//16),frame,b,rd(0x707),rd(0x561),rd(0x76E)))
                        local shot=io.open(OUTPUT_DIR..'/'..name..'-chrwatch-meter.png','wb')
                        if shot then shot:write(emu.takeScreenshot());shot:close() end
                    end
                    return
                end
            end
        end,emu.eventType.irq)
    end
    -- (e) Town glyph census: shout/combo glyphs share town CHR pairs with art the game
    --     must never draw in towns. Owner by OAM slot: Barba's glyphs live only in the
    --     shout/combo/DECOY slots (native page $0200: shout $00,$28-$34,$40,$DC; combo
    --     $D8-$F4,$34,$64,$AC,$94 + counter $00,$28,$2C,$30; DECOY $D8-$F4). Any other slot
    --     drawing a glyph pair in a town (R3 = 182) is a collision (b1234: Wise Man "34").
    --     Native tile bytes: even = bank-6 pair T, odd = bank-7 pair T&$FE. Bank-6 glyphs
    --     exist only in the town banks: pairs $40-$7F in R3 182, $80-$BF in R4 183/229
    --     (the Arcade pause card maps its own R4 art over $94-$98).
    local glyphTile,glyphR4={},{[183]=true,[229]=true}
    for _,p in ipairs(CHRWATCH_GLYPHS6 or {}) do glyphTile[p]=string.format('6:%02X',p) end
    for _,p in ipairs(CHRWATCH_GLYPHS7 or {}) do glyphTile[p|1]=string.format('7:%02X',p) end
    local glyphSlot={}
    for _,o in ipairs({0x00,0x28,0x2C,0x30,0x34,0x40,0x64,0x94,0xAC}) do glyphSlot[o]=true end
    for o=0xD8,0xF4,4 do glyphSlot[o]=true end
    local glyphHits={}
    local comboTierPrev=0
    local function townGlyphCensus()
        -- r3Bank is tracked from mapper writes, so it goes stale across a savestate load (pack tour):
        -- only trust it inside towns (world $0707 = 1 or 2).
        local world=rd(0x707)
        if r3Bank~=182 or (world~=1 and world~=2) then return end
        -- ComboOamFirst6 (b1244) moves visible banner letters into free slots from $68 up so the
        -- banner sorts ahead of the clouds; accept those only while a banner is up (COMBO_TIER $646E),
        -- or was up last frame: the $6500 shadow reaches $0200 one NMI later.
        local tier=rd(0x646E)
        local comboMoved=tier~=0 or comboTierPrev~=0
        comboTierPrev=tier
        for o=0,252,4 do
            local y=rd(0x200+o)
            local t=rd(0x201+o)
            local g=not glyphSlot[o] and not (comboMoved and o>=0x68) and y<0xEF and glyphTile[t]
            if g and t&1==0 and t>=0x80 and not glyphR4[r4Bank] then g=nil end
            if g and not glyphHits[g] then
                glyphHits[g]=true
                fail(string.format('Town sprite outside the glyph slots draws glyph pair %s at frame %d (OAM $%02X x%d y%d attr $%02X; world %d area %d room $%02X)',
                    g,frame,o,rd(0x203+o),y,rd(0x202+o),rd(0x707),rd(0x561),rd(0x76E)))
                local shot=io.open(OUTPUT_DIR..'/'..name..'-chrwatch-glyph.png','wb')
                if shot then shot:write(emu.takeScreenshot());shot:close() end
            end
        end
    end
    local function meterKey()
        local parts={}
        for _,a in ipairs(KEY_ADDRS) do parts[#parts+1]=rd(a) end
        return table.concat(parts,',')
    end
    -- What the game asked the PPU to draw in the HUD band: nametable rows 0-3 of both
    -- nametables, the palette, and the sprites over the band. Pixels must follow from it.
    local function hudKey()
        local parts={}
        local nt=emu.memType.nesNametableRam
        for i=0,127 do parts[#parts+1]=emu.read(i,nt) end
        for i=0x400,0x47F do parts[#parts+1]=emu.read(i,nt) end
        parts[#parts+1]=emu.read(0x3C0,nt);parts[#parts+1]=emu.read(0x7C0,nt)
        for i=0,31 do parts[#parts+1]=emu.read(i,emu.memType.nesPaletteRam) end
        for o=0,252,4 do
            local y=emu.read(o,emu.memType.nesSpriteRam)
            if y<0xEF and y+16>=HUD_TOP and y+1<=HUD_BOTTOM then
                for k=0,3 do parts[#parts+1]=emu.read(o+k,emu.memType.nesSpriteRam) end
            end
        end
        return table.concat(parts,',')
    end
    local function hudClear()
        if rd(0x64FA)~=0 then return false end -- Lava Link HUD shake
        local meters=0
        for o=0,252,4 do
            local y=emu.read(o,emu.memType.nesSpriteRam)
            if y<0xEF and y+16>=HUD_TOP and y+1<=HUD_BOTTOM then
                local t=emu.read(o+1,emu.memType.nesSpriteRam)
                if t~=0x6F and t~=0x71 then return false end
                meters=meters+1
            end
        end
        return meters>0 -- no meter sprite at all: no vanilla HUD (Arcade marquee room)
    end
    local function meterSprites()
        local list={}
        for o=0,252,4 do
            local y=emu.read(o,emu.memType.nesSpriteRam)
            local t=emu.read(o+1,emu.memType.nesSpriteRam)
            if y<0xEF and (t==0x6F or t==0x71) then
                list[#list+1]=string.format('%02X@%d,%d',t,emu.read(o+3,emu.memType.nesSpriteRam),y)
            end
        end
        return table.concat(list,'/')
    end
    local function hudPixels()
        local px=emu.getScreenBuffer()
        local out,h1,h2={},0,0
        for y=HUD_TOP,HUD_BOTTOM do
            local base=y*256
            for x=0,255 do
                local v=px[base+x+1]&0xFFFFFF
                out[#out+1]=v
                h1=(h1*31+v)%2147483647
                h2=(h2*131+v+x)%2147483629
            end
        end
        return h1..':'..h2,out
    end
    local function firstDiff(a,b)
        local n,x0,y0,x1,y1=0,999,999,-1,-1
        for i=1,#a do
            if a[i]~=b[i] then
                n=n+1
                local x,y=(i-1)%256,HUD_TOP+(i-1)//256
                x0=math.min(x0,x);x1=math.max(x1,x);y0=math.min(y0,y);y1=math.max(y1,y)
            end
        end
        return string.format('%d px differ in x %d-%d, y %d-%d',n,x0,x1,y0,y1)
    end

    emu.addEventCallback(function()
        frame=frame+1
        if sideView() then townGlyphCensus() end
        if sideView() and rd(0x74C)==0 then
            local mkey=meterKey()
            if mkey==lastKey then stable=stable+1 else stable=0;lastKey=mkey end
            if stable>=3 and frame%4==0 and hudClear() then
                samples=samples+1
                -- 2a. The meter fill sprites must follow from the meter values (b1236: the
                --     combo banner took OAM $FC and the life segment vanished).
                -- Compare which meter sprites exist (tile list), not their X: shakes move them.
                local m=meterSprites()
                local mtiles=m:gsub('@[%d,]+','')
                local mprev=meterSeen[mkey]
                if not mprev then
                    meterSeen[mkey]={meter=m,tiles=mtiles,frame=frame}
                elseif mprev.tiles~=mtiles then
                    fail(string.format('HUD meter sprites changed for the same magic/life at frame %d (%s at frame %d -> %s; world %d area %d room $%02X)',
                        frame,mprev.meter,mprev.frame,m,rd(0x707),rd(0x561),rd(0x76E)))
                    mprev.meter=m;mprev.tiles=mtiles;mprev.frame=frame
                end
                -- 2b. The same HUD tiles, palette and sprites must draw the same pixels
                --     (b1234: a swapped CHR bank repainted the meter tiles as "4"/"3").
                --     A look counts only once it repeats on the next sample, so one-frame
                --     transients (room-load blanking mid-frame) are not compared.
                local key=hudKey()
                local h,pix=hudPixels()
                local confirmed=lastSample and lastSample.key==key and lastSample.hash==h
                lastSample={key=key,hash=h}
                local prev=confirmed and hudSeen[key] or nil
                if not confirmed then
                    -- wait for a repeat
                elseif not prev then
                    hudSeen[key]={hash=h,frame=frame,pix=pix};keys=keys+1
                elseif prev.hash~=h then
                    fail(string.format('HUD tiles drew different pixels at frame %d (first seen frame %d; %s; meter sprites %s; R3 bank %s; world %d area %d room $%02X)',
                        frame,prev.frame,firstDiff(prev.pix,pix),m,tostring(r3Bank),rd(0x707),rd(0x561),rd(0x76E)))
                    if mismatchShots<3 then
                        mismatchShots=mismatchShots+1
                        local s=io.open(OUTPUT_DIR..'/'..name..'-chrwatch-'..mismatchShots..'.png','wb')
                        if s then s:write(emu.takeScreenshot());s:close() end
                        -- Before (top) / after (bottom) HUD band as a binary PPM.
                        local ppm=io.open(OUTPUT_DIR..'/'..name..'-chrwatch-'..mismatchShots..'-hud.ppm','wb')
                        if ppm then
                            local rows=HUD_BOTTOM-HUD_TOP+1
                            ppm:write('P6'..string.char(10)..'256 '..(rows*2)..string.char(10)..'255'..string.char(10))
                            for _,img in ipairs({prev.pix,pix}) do
                                local bytes={}
                                for i=1,#img do
                                    local v=img[i]
                                    bytes[#bytes+1]=string.char((v>>16)&255,(v>>8)&255,v&255)
                                end
                                ppm:write(table.concat(bytes))
                            end
                            ppm:close()
                        end
                    end
                    prev.hash=h;prev.frame=frame;prev.pix=pix
                end
            end
        else
            stable=0;lastKey=nil
        end
        if frame%120==0 then flush() end
    end,emu.eventType.endFrame)
    flush()
end
