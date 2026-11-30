-- Verify BARREL ground alignment and 16x16 outside-border block breaking without overbreaking.
dofile(TEST_DIR..'/newgame.lua')
local m=emu.memType.nesMemory
local function r(a) return emu.read(a,m) end
local function w(a,v) emu.write(a,v,m) end
local frame,warped,t0,settled,errors=0,false,nil,nil,0
local f=assert(io.open(OUTPUT_DIR..'/barrel_blocks.txt','w'))
local function check(ok,msg)
    f:write((ok and 'PASS ' or 'FAIL ')..msg..'\n'); f:flush()
    if not ok then errors=errors+1 end
end

local phase=0
local barrelYOk=false

local function input()
    local b=newGameInput(frame)
    if t0 then
        local dt=frame-t0
        b.select=(dt>=2 and dt<5) or (dt>=32 and dt<35)
    end
    emu.setInput(b,0)
end

local function setupBlocks(glove)
    for s=0,5 do w(0xB6+s,0) end
    w(0x6680,0); w(0x6688,0)
    w(0x769,4); w(0x707,4)
    w(0x786,glove)
    w(0x4D,0x48); w(0x3B,0); w(0x29,0xB0); w(0x9F,1); w(0x5F,1)
    w(0x72C,0); w(0x72A,0)
    w(0x773,0xFF); w(0x778,7)
    w(0x63B3,1); w(0x749,11); w(0x74A,0)
    -- Column 9 (X=$90..$9F): rows 8 ($A0), 9 ($B0), 10 ($C0), and floor row 11 ($D0)
    -- $6000 + row*16 + col (row 0 = $20, so $A0=row8, $B0=row9, $C0=row10, $D0=row11)
    w(0x6097,0x40) -- air above Barba's spawn col 7
    w(0x6098,0x40) -- air at col 8 row 9
    w(0x60A7,0x40) -- air at Barba's spawn col 7
    w(0x60A8,0x40) -- air at col 8 row 10
    w(0x6079,0x4C) -- 4th row above floor (above Barba's head: must NOT break)
    w(0x6089,0x4C) -- 3rd row above floor (head height: breaks from head-height arc)
    w(0x6099,0x4C) -- 2nd row above floor (MUST break)
    w(0x60A9,0x4C) -- 1st row above floor (MUST break)
    w(0x60B5,0x4C); w(0x60B6,0x4C); w(0x60B7,0x4C) -- floor from Barba to col 8
    w(0x60B8,0x4C) -- floor under barrel (must NOT break)
    w(0x60B9,0x4C) -- floor under block (must NOT break)
end

local function tick()
    frame=frame+1
    if not warped and frame>=900 and r(0x736)==0x0B then
        warped=true
        w(0x707,4); w(0x706,0); w(0x769,4); w(0x561,5)
        w(0x701,0); w(0x75C,0); w(0x704,0); w(0x736,0); w(0x73D,0); w(0x726,1)
        return
    end
    if warped and not t0 and r(0x736)==0x0B and r(0x524)==0 then
        if not settled then settled=frame+15 end
        if frame<settled then return end
        t0=frame
        setupBlocks(0) -- Phase 1: without Glove
        phase=1
    end
    if not t0 then
        if frame>1800 then check(false,'reached Palace'); f:write('RESULT FAIL\n'); f:close(); emu.stop(1) end
        return
    end
    local dt=frame-t0
    if dt==25 and phase==1 then
        check(r(0x60A9)==0x4C and r(0x6099)==0x4C,'BARREL does not break blocks without Glove')
        -- Phase 2: with Glove
        setupBlocks(1)
        phase=2
    end
    if dt==55 and phase==2 then
        barrelYOk=(r(0x668B)==0xC0)
        barrelYVal=r(0x668B)
    end
    if dt==68 and phase==2 then
        check(barrelYOk,string.format('BARREL lands at base Y $C0, flush with ground (got %02X)',barrelYVal or 0))
        check(r(0x60A9)==0x42,'BARREL breaks ground-row block ($60A9)')
        check(r(0x6099)==0x42,'BARREL breaks 2nd-row block while bouncing ($6099)')
        check(r(0x6079)==0x4C,string.format('BARREL does not overbreak 4th row above head ($6079=%02X tmr=%02X x=%02X y=%02X dy=%02X fall=%02X stg=%02X)',
            r(0x6079),r(0x6688),r(0x6689),r(0x668B),r(0x669B),r(0x669D),r(0x66D5)))
        check(r(0x60B8)==0x4C and r(0x60B9)==0x4C,'BARREL does not overbreak floor underneath ($60B8/$60B9)')
        f:write('RESULT '..(errors==0 and 'PASS' or 'FAIL')..'\n'); f:close()
        emu.stop(errors==0 and 0 or 1)
    end
end

emu.addEventCallback(input,emu.eventType.inputPolled)
emu.addEventCallback(tick,emu.eventType.endFrame)
