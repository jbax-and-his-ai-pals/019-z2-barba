-- Comprehensive verification of Zelda II Vanilla + QoL (--link) build.
dofile(TEST_DIR..'/newgame.lua')
local frame=0
local mem=emu.memType.nesMemory
local nt=emu.memType.nesNametableRam
local pal=emu.memType.nesPaletteRam
local ppu=emu.memType.nesPpuMemory
local prg=emu.memType.nesPrgRom
local function r(a) return emu.read(a,mem) end
local function w(a,v) emu.write(a,v,mem) end
local function rnt(a) return emu.read(a,nt) end
local function rpal(a) return emu.read(a,pal) end

local report=assert(io.open(OUTPUT_DIR..'/link-qol.txt','w'))
local fails=0
local function check(ok,msg)
    report:write((ok and 'PASS ' or 'FAIL ')..msg..'\n')
    if not ok then fails=fails+1 end
end

local function readNtText()
    local chars={}
    for a=0,0x7FF do
        local b=rnt(a)
        if b>=0xDA and b<=0xF3 then
            chars[#chars+1]=string.char(65+b-0xDA)
        elseif b>=0xD0 and b<=0xD9 then
            chars[#chars+1]=string.char(48+b-0xD0)
        elseif b==0xCF then chars[#chars+1]='.'
        elseif b==0xF6 then chars[#chars+1]='-'
        else chars[#chars+1]=' ' end
    end
    return table.concat(chars)
end

local function readSoulsTitle(base)
    local out={}
    local map={}
    local baseChars='ABCDEGHIKLMNORSTU'
    for i=1,#baseChars do map[0x80+i]=baseChars:sub(i,i) end
    map[0x80]=' '; map[0xA3]=','; map[0xA4]='F'; map[0xA5]='P'; map[0xA6]='Q'
    map[0xA7]='W'; map[0xA8]='X'; map[0xA9]='Y'; map[0xAA]='Z'; map[0xAB]='V'
    local off=base-0x2000
    for i=0,29 do
        local t=rnt(off+i)
        out[#out+1]=map[t] or ''
    end
    return table.concat(out)
end

local dustSeen=false
local livesFrames=0
local livesMaxTimer=0
local livesDigit=0
local livesNtOk=false
local bgmStates={}
local bgmSamples=0
local owWaterSeen={}
local owWaterCount=0
local owFoliageSeen=false
local btn={}
local holdA,holdRight,holdLeft,holdUp=false,false,false,false

emu.addEventCallback(function()
    if frame<950 then
        emu.setInput(newGameInput(frame),0)
    else
        local b={a=holdA,b=false,select=false,start=false,up=holdUp,down=false,left=holdLeft,right=holdRight}
        for k,v in pairs(btn) do if v then b[k]=true end end
        emu.setInput(b,0)
    end
end,emu.eventType.inputPolled)

emu.addEventCallback(function()
    frame=frame+1
    btn={}

    if frame<1000 and r(0x0736)==0x11 then
        livesFrames=livesFrames+1
        local t=r(0x0501)
        if t>livesMaxTimer then livesMaxTimer=t end
        if r(0x0738)>=3 and r(0x0314)==0xD3 then livesDigit=0xD3 end
        if livesFrames==20 then
            local ntTxt=readNtText()
            if ntTxt:find('-3',1,true) or ntTxt:find(' 3',1,true) then livesNtOk=true end
        end
    end
    if frame>=866 and frame<=1015 and r(0x0736)==0x0B then
        bgmSamples=bgmSamples+1
        local k=string.format('%02X:%02X:%02X:%02X',r(0x00E0),r(0x00E6),r(0x00E7),r(0x00E8))
        bgmStates[k]=true
    end

    -- Phase 1: Side-view Link defaults, green tunic, ROM vanilla checks, no dust
    if frame==1000 then
        local uniqueBgm=0
        for _ in pairs(bgmStates) do uniqueBgm=uniqueBgm+1 end
        check(emu.read(0x1C3C9,prg)==0xA0 and emu.read(0x1C3CA,prg)==0x07,
            string.format('Phase 0: PRG $C3C9 intact vanilla LDY #$07 ($%02X %02X)',emu.read(0x1C3C9,prg),emu.read(0x1C3CA,prg)))
        check(livesFrames>=100 and livesMaxTimer==0x70,
            string.format('Phase 0: Lives Remaining screen runs full duration (frames=%d maxTimer=$%02X)',livesFrames,livesMaxTimer))
        check(livesDigit==0xD3 and livesNtOk,
            string.format('Phase 0: Lives Remaining buffer/nametable shows 3 lives ($0314=$%02X nt=%s)',livesDigit,tostring(livesNtOk)))
        check(r(0x00E0)~=0 and bgmSamples>=100 and uniqueBgm>=4,
            string.format('Phase 0: North Palace BGM active ($E0=$%02X samples=%d uniqueNotes=%d)',r(0x00E0),bgmSamples,uniqueBgm))
        check(r(0x0736)==0x0B,'Phase 1: new game reaches side-view Castle')
        check(r(0x6844)==0x09,'Phase 1: OPT_FLAGS default $09 (Palace Cont ON, Souls ON, Quick-Swap bit cleared)')
        check(r(0x6845)==0x00,'Phase 1: PALETTE_SEL default $00 (Classic)')
        check(r(0x69D2)==0x18 and r(0x69D8)==0x36 and r(0x69DE)==0x2A,
            string.format('Phase 1: Classic Green tunic in $69D2/$69D8/$69DE ($%02X/$%02X/$%02X)',r(0x69D2),r(0x69D8),r(0x69DE)))
        check(rpal(0x11)==0x18 and rpal(0x12)==0x36 and rpal(0x13)==0x2A,
            string.format('Phase 1: Classic Green tunic live in PPU ($%02X/$%02X/$%02X)',rpal(0x11),rpal(0x12),rpal(0x13)))
        check(emu.read(0x1E9A1,prg)==0x03 and emu.read(0x1E9B5,prg)==0x0E,'Phase 1: vanilla Downstab hitbox (14x3)')
        for a=0x077B,0x0782 do w(a,1) end
        w(0x0773,0x80); w(0x0774,0x80); w(0x0749,0)
    end
    if frame>=1020 and frame<1130 then
        if frame<1055 then holdRight=true else holdRight=false end
        if frame>=1055 and frame<1085 then holdLeft=true else holdLeft=false end
        if frame==1090 or frame==1091 then holdA=true else holdA=false end
        for i=0,7 do
            if r(0x68A0+i)~=0 then dustSeen=true end
        end
    end
    if frame==1135 then
        check(not dustSeen,'Phase 1: zero jump/land/turnaround/walking dust spawned')
        holdRight=false; holdLeft=false; holdA=false
    end

    -- Phase 2: Pause Menu + Options / Run Stats (test BEFORE casting Shield so $070F == 0)
    if frame==1150 then btn.start=true end
    if frame==1200 then
        local txt=readNtText()
        check(txt:find('SPELLS',1,true)~=nil and txt:find('STATUS',1,true)~=nil,'Phase 2: Pause header shows SPELLS / STATUS')
        check(txt:find('SHIELD.',1,true)~=nil and txt:find('THUNDER',1,true)~=nil,'Phase 2: Pause left lists Link SHIELD..THUNDER')
        check(txt:find('ATK LV.',1,true)~=nil and txt:find('B-OPTIONS',1,true)~=nil,'Phase 2: Pause right shows ATK LV. and B-OPTIONS')
        check(txt:find('SCALES',1,true)==nil and txt:find('ARCADE',1,true)==nil and txt:find('WYRMLNG',1,true)==nil,'Phase 2: Pause omits Barba/Arcade spells')
        btn.b=true
    end
    if frame==1250 then
        local txt=readNtText()
        check(txt:find('OPTIONS',1,true)~=nil,'Phase 2: B opens OPTIONS menu')
        check(txt:find('PALACE CONT.',1,true)~=nil and txt:find('SPEED TIMER',1,true)~=nil,'Phase 2: Options shows PALACE CONT. and SPEED TIMER')
        check(txt:find('BOSS BAR',1,true)~=nil and txt:find('SOULS',1,true)~=nil,'Phase 2: Options shows BOSS BAR SOULS')
        check(txt:find('TUNIC COLOR',1,true)~=nil and txt:find('CLASSIC',1,true)~=nil,'Phase 2: Options shows TUNIC COLOR CLASSIC')
        check(txt:find('QUICK-SWAP',1,true)==nil and txt:find('DRAGON COLOR',1,true)==nil,'Phase 2: Options omits Quick-Swap and Dragon Color')
        btn.down=true
    end
    if frame==1254 or frame==1258 or frame==1262 then btn.down=true end
    if frame==1266 then
        check(r(0x6780)==0,'Phase 2: Options cursor wraps over 4 rows (3 -> 0)')
        btn.down=true
    end
    if frame==1270 then btn.down=true end
    if frame==1274 then btn.a=true end
    if frame==1285 then
        check((r(0x6844)&0x08)==0,'Phase 2: BOSS BAR toggled OFF ($08 clear = VANILLA)')
        local txt=readNtText()
        check(txt:find('VANILLA',1,true)~=nil,'Phase 2: Options displays VANILLA for Boss Bar')
        btn.a=true
    end
    if frame==1290 then btn.down=true end
    if frame==1294 then btn.right=true end
    if frame==1306 then
        check(r(0x6845)==1,'Phase 2: TUNIC COLOR cycled to 1 (BLUE)')
        check(r(0x69DE)==0x21 and rpal(0x13)==0x21,
            string.format('Phase 2: Blue tunic color 3 in $69DE ($%02X) & PPU ($%02X)',r(0x69DE),rpal(0x13)))
        btn.select=true
    end
    if frame==1350 then
        local txt=readNtText()
        check(txt:find('RUN STATS',1,true)~=nil and txt:find('DEATHS',1,true)~=nil,'Phase 2: Run Stats opens')
        check(txt:find('BURNS',1,true)==nil,'Phase 2: Run Stats omits BURNS')
        btn.b=true
    end
    if frame==1395 then btn.start=true end
    if frame==1430 then
        check(r(0x0524)==0,'Phase 2: Start closed Pause cleanly back to side-view')
        w(0x0749,0); w(0x0773,0x80)
        btn.select=true; btn.a=true
    end
    if frame==1445 then
        check(r(0x070F)==0x16 and r(0x69DE)==0x16,
            string.format('Phase 2b: vanilla Shield keeps red $16 over custom tunic ($070F=$%02X $69DE=$%02X)',r(0x070F),r(0x69DE)))
        w(0x6845,0)
    end

    -- Phase 3: Town Rauru Up-to-talk & non-fleeing/non-burning (from North Castle)
    if frame==1470 then
        w(0x0524,0); w(0x0700,9); w(0x070F,0); w(0x074B,0)
        w(0x707,1); w(0x706,0); w(0x769,3); w(0x561,0x01)
        w(0x568,0); w(0x56B,0); w(0x56C,0); w(0x701,0); w(0x75C,0); w(0x704,0)
        w(0x736,0); w(0x73D,0); w(0x726,1)
        w(0x74C,0); w(0x728,0)
    end
    if frame==1540 then
        check(r(0x0736)==0x0B,string.format('Phase 3: Rauru street loads cleanly in Link mode (mode=%d)',r(0x0736)))
        local burnNpc=false
        for i=0,5 do if r(0xB6+i)==1 and r(0xAF+i)>=0xA0 then burnNpc=true end end
        check(not burnNpc,'Phase 3: Town NPCs have zero Barba panic/burn states')
        holdUp=true; holdRight=true
    end
    if frame==1600 then
        holdUp=false; holdRight=false
        check(r(0x0736)==0x0B or r(0x074C)==2,string.format('Phase 3: Town remains stable under Up+walk (mode=%d dlg=%d)',r(0x0736),r(0x074C)))
    end

    -- Phase 4: Palace 6 Dragon Barba ($21) + Souls vs Vanilla Boss Bar + vanilla Saria check
    if frame==1610 then
        w(0x0524,0); w(0x0700,9); w(0x070F,0); w(0x074B,0); w(0x074C,0)
        w(0x707,4); w(0x706,2); w(0x769,4)
        w(0x561,0x3A); w(0x568,5); w(0x56B,6); w(0x56C,1)
        w(0x701,0); w(0x75C,1); w(0x704,0)
        w(0x736,0); w(0x73D,0); w(0x726,1)
        w(0x774,255); w(0x779,8); w(0x777,8)
        w(0x6844,0x09)
    end
    if frame>=1680 and frame<1890 then
        w(0x0774,255)
        w(0x0700,9)
        if r(0x0736)==0x0B then
            w(0x29,0x80); w(0x70,0)
            holdRight=(r(0x0728)==0)
        end
    end
    if frame==1895 then
        holdRight=false
        check(r(0x0728)~=0,string.format('Phase 4: P6 Dragon Barba locked scroll ($0728=%d $0736=%d X=$%02X:%02X)',r(0x0728),r(0x0736),r(0x3B),r(0x4D)))
        check(r(0x6352)==1 and r(0x6354)==5,string.format('Phase 4: P6 Dragon Barba activates Souls bar (active=%d idx=%d)',r(0x6352),r(0x6354)))
        local title=readSoulsTitle(0x2403)
        check(title:find('BARBA, WYRM OF LAVA',1,true)~=nil,'Phase 4: P6 Souls title is BARBA, WYRM OF LAVA ('..title..')')
        -- Toggle BOSS BAR to VANILLA at runtime -> Souls clears and left pips appear
        w(0x6844,0x01)
    end
    if frame==1900 then
        check(r(0x6352)==0,'Phase 4: Toggling BOSS BAR to VANILLA clears SOULS_ACTIVE')
        local foundPip=false
        for slot=0x6500,0x65FC,4 do
            if r(slot)<0xF0 and r(slot+3)==0x10 and (r(slot+1)==0x6F or r(slot+1)==0x71) then
                foundPip=true; break
            end
        end
        check(foundPip,string.format('Phase 4: Vanilla 8-pip boss meter renders at X=$10 (mode=%d lock=%d)',r(0x0736),r(0x0728)))
        -- Verify Saria West Hyrule map river tile at bank 1 $92D4 stays vanilla ($7C, not foul water $7A)
        check(emu.read(0x52D4,prg)==0x7C,'Phase 4: Saria river tile stays vanilla ($7C)')
        check(emu.read(0x014F,prg)==0x1E,string.format('Phase 5: Bank 0 $814F uses dedicated overworld CHR pair $1E (got $%02X)',emu.read(0x014F,prg)))
    end

    -- Phase 5: Overworld dedicated CHR 30/31 ($9E-$AF foliage + $6E water ripple)
    if frame==1910 then
        w(0x0524,0); w(0x0728,0); w(0x074C,0); w(0x074B,0); w(0x070F,0)
        w(0x0707,0); w(0x0706,0); w(0x0769,1); w(0x0701,0); w(0x076C,1)
        w(0x0561,0); w(0x0568,0); w(0x056B,0); w(0x056C,0)
        w(0x73,0x2F); w(0x74,0x1E); w(0x86,0); w(0x87,0); w(0x88,0); w(0x89,0)
        w(0x736,2); w(0x73D,0); w(0x726,1)
    end
    if frame>=1940 and frame<2120 and r(0x0736)==5 and r(0x0726)==0 then
        local wt={}
        for i=0,15 do wt[#wt+1]=string.char(emu.read(0x6E*16+i,ppu)) end
        local wk=table.concat(wt)
        if not owWaterSeen[wk] then owWaterSeen[wk]=true; owWaterCount=owWaterCount+1 end
        if not owFoliageSeen then
            for off=0,0x7FF do
                local t=rnt(off)
                if t>=0x9E and t<=0xAF then owFoliageSeen=true; break end
            end
        end
    end
    if frame==2125 then
        local blankFoliage=0
        local zeroTile=string.rep(string.char(0),16)
        for tid=0x9E,0xAF do
            local tt={}
            for i=0,15 do tt[#tt+1]=string.char(emu.read(tid*16+i,ppu)) end
            if table.concat(tt)==zeroTile then blankFoliage=blankFoliage+1 end
        end
        check(r(0x0736)==5 and r(0x0726)==0,string.format('Phase 5: Overworld active ($0736=%d $0726=%d)',r(0x0736),r(0x0726)))
        check(blankFoliage==0,'Phase 5: Overworld R1 foliage tiles $9E-$AF populated (blank='..blankFoliage..')')
        check(owWaterCount>=3,'Phase 5: Overworld water $6E ripples across CHR phases (phases='..owWaterCount..')')
        check(owFoliageSeen,'Phase 5: Overworld nametable animates grass/forest tiles ($9E-$AF)')
        report:write('RESULT '..(fails==0 and 'PASS' or 'FAIL')..'\n')
        report:close()
        stopScenario(fails==0 and 0 or 1)
    end
end,emu.eventType.endFrame)
