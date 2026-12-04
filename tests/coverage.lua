-- Passive, opt-in native CDL export. No exec callback on the hot path.
do
    local mem=emu.memType.nesMemory
    local name=COVERAGE_NAME
    local base=OUTPUT_DIR..'/coverage/'..name
    local enemies,frame={},0
    local function rd(a) return emu.read(a,mem) end
    local function flush(final)
        local out=assert(io.open(base..'-coverage.txt','w'))
        out:write('INFO complete='..(final and '1' or '0')..string.char(10))
        out:write('INFO method=native-CDL code-bit=1 zero-based PRG bytes frames='..frame..string.char(10))
        local ok,data=pcall(emu.getCdlData,emu.memType.nesPrgRom)
        if not ok or type(data)~='table' then
            out:write('FAIL native CDL unavailable'..string.char(10)..'RESULT FAIL coverage'..string.char(10))
            local png=assert(io.open(base..'-failure.png','wb'));png:write(emu.takeScreenshot());png:close()
        else
            local binary=assert(io.open(base..'.cdl','wb'))
            local count=0
            for start=0,COVERAGE_PRG_SIZE-1,4096 do
                local chunk={}
                for i=start,math.min(start+4095,COVERAGE_PRG_SIZE-1) do
                    local flag=data[i] or 0
                    if (flag&1)~=0 then count=count+1 end
                    chunk[#chunk+1]=string.char(flag)
                end
                binary:write(table.concat(chunk))
            end
            binary:close()
            for key,_ in pairs(enemies) do out:write('ENEMY '..key..string.char(10)) end
            out:write('INFO executed_bytes='..count..string.char(10))
            if count==0 and frame>0 then
                out:write('FAIL empty native CDL'..string.char(10))
                local png=assert(io.open(base..'-failure.png','wb'));png:write(emu.takeScreenshot());png:close()
            end
            out:write('RESULT '..((count>0 or frame==0) and 'PASS' or 'FAIL')..' coverage'..string.char(10))
        end
        out:close()
    end
    emu.addEventCallback(function()
        frame=frame+1
        -- Same six live slots the boss/scenario helpers use. IDs are area-local.
        if rd(0x736)==0x0B then
            for slot=0,5 do
                if rd(0xB6+slot)~=0 then
                    enemies[string.format('w%d:o%d:a%d:r%02X:p%d:id%02X',rd(0x707),rd(0x706),rd(0x561),rd(0x76E),rd(0x56B),rd(0xA1+slot))]=true
                end
            end
        end
        if frame%600==0 then flush() end
    end,emu.eventType.endFrame)
    -- Export at the actual scenario stop, including short scenarios (<600 frames).
    local stop=emu.stop
    emu.stop=function(...) flush(true);return stop(...) end
    if emu.exit then
        local exit=emu.exit
        emu.exit=function(...) flush(true);return exit(...) end
    end
end
