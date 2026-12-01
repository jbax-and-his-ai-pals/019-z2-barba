-- Verify BARREL obeys gravity: falls off step-down ledges, lands flush on lower floors,
-- and clears cleanly when falling into a bottomless pit.
dofile(TEST_DIR..'/newgame.lua')
local m=emu.memType.nesMemory
local function r(a) return emu.read(a,m) end
local function w(a,v) emu.write(a,v,m) end
local frame,warped,t0,settled,errors=0,false,nil,nil,0
local f=assert(io.open(OUTPUT_DIR..'/barrel_gravity.txt','w'))
local function check(ok,msg)
    f:write((ok and 'PASS ' or 'FAIL ')..msg..'\n'); f:flush()
    if not ok then errors=errors+1 end
end

local phase=0
local startYOk=false
local sawUpwardArc=false
local sawMultiCast=false
local sawFalling=false
local landedOk=false
local pitCleared=false
local bouncePeaks={0,0,0}
local lastSecondY=nil
local secondSmooth=true
local firstCastActive,secondCastActive,secondCastOam

local function input()
    local b=newGameInput(frame)
    if t0 then
        local dt=frame-t0
        b.select=(dt>=2 and dt<5) or (phase==2 and dt>=10 and dt<13)
    end
    emu.setInput(b,0)
end

local function setupLedge()
    for s=0,5 do w(0xB6+s,0) end
    w(0x769,4); w(0x707,4)
    w(0x786,0)
    w(0x4D,0x48); w(0x3B,0); w(0x29,0xA0); w(0x9F,1); w(0x5F,1)
    w(0x72C,0); w(0x72A,0)
    w(0x773,0xFF); w(0x778,7)
    w(0x63B3,1); w(0x749,11); w(0x74A,0)
    for col=0,15 do
        w(0x6080+col,0x40)
        w(0x6090+col,0x40)
        w(0x60A0+col, col<=7 and 0x4C or 0x40) -- upper floor ends at col 7 ($7F)
        w(0x60B0+col,0x4C)                      -- lower floor across room
        w(0x60C0+col,0x4C)
    end
end

local function setupPit()
    for s=0,5 do w(0xB6+s,0) end
    w(0x6680,0); w(0x6688,0)
    w(0x769,4); w(0x707,4)
    w(0x786,0)
    w(0x4D,0x70); w(0x3B,0); w(0x29,0xB0); w(0x9F,1); w(0x5F,1)
    w(0x72C,0); w(0x72A,0)
    w(0x773,0xFF); w(0x778,7)
    w(0x63B3,1); w(0x749,11); w(0x74A,0)
    for col=0,15 do
        w(0x60A0+col,0x40)
        w(0x60B0+col, col<=7 and 0x4C or 0x40) -- ledge ends at col 7
        w(0x60C0+col, col<=7 and 0x4C or 0x40) -- open pit below col 8+
    end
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
        setupLedge()
        phase=1
    end
    if not t0 then
        if frame>1800 then check(false,'reached Palace'); f:write('RESULT FAIL\n'); f:close(); emu.stop(1) end
        return
    end
    local dt=frame-t0
    if phase==1 then
        local stage=r(0x66D5)
        local floorY=r(0x668B)
        if r(0x6688)>0 and r(0x669D)==0 and (floorY==0xC0 or (floorY==0xB0 and stage==3)) and stage>=1 and stage<=3 then
            local drawY=r(0x669B)
            bouncePeaks[stage]=math.max(bouncePeaks[stage],floorY-drawY)
            if stage==2 then
                if lastSecondY and math.abs(drawY-lastSecondY)>2 then secondSmooth=false end
                lastSecondY=drawY
            end
        end
        if dt>0 and dt<50 then
            if r(0x668B)<0x90 and r(0x6688)>0 then
                sawUpwardArc=true
            end
            if r(0x668B)==0xB0 and r(0x669D)==0 then
                startYOk=true
            end
            if r(0x669D)>0 and r(0x668B)>0xB0 and r(0x668B)<0xC0 then
                sawFalling=true
            end
        end
        if dt==50 then
            landedOk=(r(0x668B)==0xC0 and r(0x669D)==0 and r(0x6688)>0 and r(0x6689)>0x88)
            check(sawUpwardArc,'BARREL rises upward from head on initial throw arc (< $90)')
            check(startYOk,'BARREL lands on upper ledge ($B0) with FALL=0')
            check(sawFalling,'BARREL enters gravity fall after rolling off ledge')
            check(landedOk,string.format('BARREL lands flush on lower floor ($C0) with FALL=0 and keeps rolling (y=%02X fall=%02X tmr=%02X x=%02X)',
                r(0x668B),r(0x669D),r(0x6688),r(0x6689)))
        end
        if dt==103 then
            check(bouncePeaks[3]==10 and bouncePeaks[2]==8 and bouncePeaks[1]==4,
                string.format('BARREL bounce peaks decay 10 -> 8 -> 4 px across the step-down (observed %d -> %d -> %d)',
                    bouncePeaks[3],bouncePeaks[2],bouncePeaks[1]))
            check(lastSecondY and secondSmooth,'BARREL second bounce moves at most 2 px per frame on the lower floor')
            setupPit()
            phase=2
            t0=frame
        end
    elseif phase==2 then
        if dt==13 then
            firstCastActive,secondCastActive,secondCastOam=r(0x6688),r(0x66D6),r(0x02E0)
        end
        if dt>=13 and dt<30 then
            if r(0x6688)>0 and r(0x66D6)>0 and r(0x02E0)<0xF0 then
                sawMultiCast=true
            end
        end
        if dt==50 then
            pitCleared=(r(0x6688)==0 and r(0x66D6)==0 and (r(0x6680)&0x08)==0 and r(0x02D8)>=0xF0 and r(0x02E0)>=0xF0)
            check(sawMultiCast,string.format('BARREL allows simultaneous multi-cast on repeated Select presses (t0=%x t1=%x oam=%x)',
                firstCastActive or 0,secondCastActive or 0,secondCastOam or 0))
            check(pitCleared,string.format('BARREL clears cleanly when falling into a pit (tmr=%d x=%d y=%d fall=%d act=%02X oam=%02X)',
                r(0x6688),r(0x6689),r(0x668B),r(0x669D),r(0x6680),r(0x02D8)))
            f:write('RESULT '..(errors==0 and 'PASS' or 'FAIL')..'\n'); f:close()
            emu.stop(errors==0 and 0 or 1)
        end
    end
end

emu.addEventCallback(input,emu.eventType.inputPolled)
emu.addEventCallback(tick,emu.eventType.endFrame)
