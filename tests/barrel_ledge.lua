-- Verify BARREL continues its upward bounce arc when launching over a ledge.
dofile(TEST_DIR..'/newgame.lua')
local m=emu.memType.nesMemory
local function r(a) return emu.read(a,m) end
local function w(a,v) emu.write(a,v,m) end
local frame,warped,t0,settled,errors=0,false,nil,nil,0
local f=assert(io.open(OUTPUT_DIR..'/barrel-ledge.txt','w'))
local function check(ok,msg)
    f:write((ok and 'PASS ' or 'FAIL ')..msg..'\n'); f:flush()
    if not ok then errors=errors+1 end
end

local prevFall,prevDrawY=nil,nil
local sawLedgeLaunch=false
local noTeleport=false
local peakedAndFell=false

local function input()
    local b=newGameInput(frame)
    if t0 then
        local dt=frame-t0
        b.select=(dt>=2 and dt<5)
    end
    emu.setInput(b,0)
end

local function tick()
    frame=frame+1
    if not warped and frame>=900 and r(0x736)==0x0B then
        warped=true
        w(0x707,4); w(0x706,2); w(0x70A,2); w(0x769,4)
        w(0x561,40); w(0x568,5); w(0x56B,6); w(0x56C,1)
        w(0x748,0x35)
        w(0x701,0); w(0x75C,1); w(0x704,0); w(0x736,0); w(0x73D,0); w(0x726,1)
        return
    end
    if warped and not t0 and r(0x736)==0x0B and r(0x524)==0 then
        if not settled then settled=frame+15 end
        if frame<settled then return end
        t0=frame
        for s=0,5 do w(0xB6+s,0) end
        -- Position Barba at Palace 6 room 40 page 1 (p6-drop-shaft: X=300, Y=176)
        w(0x4D,44); w(0x3B,1); w(0x29,176); w(0x9F,1); w(0x5F,1)
        w(0x773,0xFF); w(0x778,7)
        w(0x648B,0x57); w(0x63B3,1); w(0x63B5,1)
        w(0x749,11); w(0x74A,0)
        return
    end
    if not t0 then return end
    local dt=frame-t0
    if dt==10 then
        f:write(string.format('INFO dt=10 6680=%02x 6688=%02x 749=%02x 773=%02x 3B=%02x 4D=%02x 29=%02x\n',
            r(0x6680),r(0x6688),r(0x749),r(0x773),r(0x3B),r(0x4D),r(0x29)))
    end
    if dt==44 then w(0x668D, 0x05) end
    if dt>=6 and dt<=185 then
        local tmr=r(0x6688)
        local xlo=r(0x6689)
        local xhi=r(0x668A)
        local y=r(0x668B)
        local vy=r(0x668D)
        local drawY=r(0x669B)
        local fall=r(0x669D)
        local stage=r(0x66D5)
        if tmr>0 then
            -- Detect transition from on-floor bounce (fall==0) to rising/apex airborne (fall>=0x80)
            if prevFall==0 and fall>=0x80 then
                sawLedgeLaunch=true
                noTeleport=(prevDrawY~=nil and drawY<=prevDrawY)
            end
            if sawLedgeLaunch and not peakedAndFell then
                if fall>0 and fall<0x80 then
                    peakedAndFell=true
                end
            end
            prevFall=fall
            prevDrawY=drawY
        end
    end
    if dt==190 then
        check(sawLedgeLaunch,'BARREL preserves upward/apex arc when launching off ledge')
        check(noTeleport,'BARREL does not teleport down to floor Y on ledge launch')
        check(peakedAndFell,'BARREL peaks and falls naturally after ledge launch')
        f:write('RESULT '..(errors==0 and 'PASS' or 'FAIL')..'\n'); f:close()
        emu.stop(errors==0 and 0 or 1)
    end
end

emu.addEventCallback(input,emu.eventType.inputPolled)
emu.addEventCallback(tick,emu.eventType.endFrame)
