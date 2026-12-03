-- Rauru sage basement regression:
-- 1) Learning Shield does not trigger any extra "WAIT." or 5-box dialogue when walking away or back.
-- 2) Wise Man (sage) Frame 2 head tiles ($74/$76) are intact (not overwritten by shout/combo glyphs).
dofile(TEST_DIR..'/newgame.lua')
local mem=emu.memType.nesMemory
local function r(a)return emu.read(a,mem)end
local function w(a,v)emu.write(a,v,mem)end
local frame,age,done,errors=0,0,false,0
local report=assert(io.open(OUTPUT_DIR..'/sage-basement.txt','w'))
local function check(ok,msg)
    report:write((ok and 'PASS ' or 'FAIL ')..msg..'\n');report:flush()
    if not ok then errors=errors+1 end
end
local function finish()
    if done then return end
    done=true
    report:write('RESULT '..(errors==0 and 'PASS' or 'FAIL')..'\n');report:close()
    stopScenario(errors==0 and 0 or 1)
end

local phase='approach_sage'
local startPulse=0
local shotCaptured=false

local function loadBasement(page)
    w(0x0783,1);w(0x0784,1);w(0x0773,255);w(0x0774,255)
    w(0x0707,1);w(0x0706,0);w(0x0769,3)
    w(0x0561,0x24);w(0x0568,0);w(0x056B,0);w(0x056C,0)
    w(0x0701,0);w(0x075C,page or 1);w(0x0704,0)
    w(0x0736,0);w(0x073D,0);w(0x0726,1)
    age=0
end

emu.addEventCallback(function()
    local b=newGameInput(frame)
    if frame>=1000 then
        b={start=false,select=false,a=false,b=false,up=false,down=false,left=false,right=false}
        if phase=='approach_sage' and age>=60 then
            b.right=true
        elseif phase=='wait_spell' then
            if startPulse>0 then b.start=true;startPulse=startPulse-1 end
        elseif phase=='walk_away' then
            b.left=true
        elseif phase=='walk_back' and age>=20 then
            b.right=true
        end
    end
    emu.setInput(b,0)
end,emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame=frame+1
    if frame==1000 then
        w(0x077B,0)
        loadBasement(1)
        return
    end
    if frame<=1000 then return end
    age=age+1

    if phase=='approach_sage' then
        if not shotCaptured and age>=30 then
            shotCaptured=true
            screenshot('sage-basement-clean')
        end
        if r(0x074C)==2 and r(0x077B)==1 then
            check(true,'Shield spell dialogue started')
            phase='wait_spell'
        end
    elseif phase=='wait_spell' then
        if r(0x074C)==0 and r(0x074B)==0 and r(0xDE)==0 then
            if r(0x0524)==5 and startPulse==0 then
                startPulse=3
            elseif r(0x0524)==0 then
                check(true,'Shield learned and spell menu closed')
                phase='walk_away'
                age=0
            end
        end
    elseif phase=='walk_away' then
        if r(0x074C)~=0 then
            check(false,'unexpected dialogue triggered while walking away (74C='..r(0x074C)..')')
            finish()
        elseif r(0x3B)==0 or (r(0x3B)==1 and r(0x4D)<=0x20) then
            check(true,'walked past halfway toward left exit with no WAIT. dialogue')
            phase='walk_back'
            age=0
        end
    elseif phase=='walk_back' then
        if r(0x074C)~=0 then
            check(false,'unexpected dialogue triggered when returning to sage (74C='..r(0x074C)..')')
            finish()
        elseif r(0x3B)==1 and r(0x4D)>=176 then
            check(true,'returned to sage with no extra 5-box dialogue')
            finish()
        end
    end

    if frame>3000 then
        check(false,'timeout in phase '..phase..' (74C='..r(0x074C)..' 524='..r(0x0524)..')')
        finish()
    end
end,emu.eventType.endFrame)
