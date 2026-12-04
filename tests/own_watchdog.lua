-- Passive ownership pilot. Policy and all intentional exceptions: tools/ownership_map.json.
do
    local mem,prg=emu.memType.nesMemory,emu.memType.nesPrgRom
    local function rd(a) return emu.read(a,mem) end
    local f=assert(io.open(OWN_VANILLA,'rb'))
    local vanilla=f:read('*a');f:close()
    local policy=OWN_MAP
    local name=OWN_NAME or 'scenario'
    local path=OUTPUT_DIR..'/'..name..'-own.txt'
    local frame,writes,failCount,guestWrites,snapshotWrites=0,0,0,0,0
    local classes,failures,seen,dedupe,last,slots={},{},{},{},{},{}
    local function context()
        if rd(0x100)&0x40==0 then return 'title' end
        if rd(0x736)==5 then return 'overworld' end
        local world=rd(0x707)
        if world==1 or world==2 then
            if world==1 and rd(0x561)==0x1C and rd(0x56B)==0 then return 'arcade' end
            return 'town'
        end
        if rd(0x6353)~=0 then return 'boss' end
        return 'side'
    end
    local function flush()
        local out=assert(io.open(path,'w'))
        out:write(string.format('INFO frames=%d writes=%d unique_failures=%d guest_writes=%d snapshot_writes=%d\n',frame,writes,failCount,guestWrites,snapshotWrites))
        for _,line in ipairs(failures) do out:write('FAIL '..line..'\n') end
        local list={}
        for key in pairs(seen) do list[#list+1]=key end
        table.sort(list)
        for _,key in ipairs(list) do out:write('INFO OAM '..key..'\n') end
        out:write('RESULT '..(failCount==0 and 'PASS' or 'FAIL')..' ownership watchdog\n')
        out:close()
    end
    local function fail(key,message)
        if dedupe[key] then return end
        dedupe[key]=true;failCount=failCount+1
        failures[#failures+1]=message
        if failCount<=3 then
            local shot=io.open(OUTPUT_DIR..'/'..name..'-own-'..failCount..'.png','wb')
            if shot then shot:write(emu.takeScreenshot());shot:close() end
        end
        -- Keep failure evidence durable even if the scenario exits inside an endFrame handler.
        if failCount<=3 then flush() end
    end
    local function classify(pc)
        local c=emu.convertAddress(pc,mem)
        if not c or c.memType~=prg then
            -- Executed RAM helpers are Barba too; Lua setup pokes do not fetch opcodes.
            return {pc=pc,bank=-1,v=false,id=string.format('RAM:%04X',pc)}
        end
        local off=c.address
        local v=classes[off]
        if v==nil then
            local vo=off
            if #OWN_REMAP>0 and off>=OWN_REMAP[1] and off<OWN_REMAP[1]+16384 then
                vo=off-OWN_REMAP[1]+OWN_REMAP[2]
            end
            v=vo>=3 and vo+3<=131072
            if v then
                for i=-3,-1 do
                    if emu.read(off+i,prg)~=vanilla:byte(16+vo+i+1) then v=false;break end
                end
            end
            classes[off]=v
        end
        return {pc=pc,bank=off//16384,v=v,id=string.format('%02X:%04X',off//16384,pc)}
    end
    -- Track the post-store PC from opcode-fetch callbacks instead of serializing the entire
    -- emulator state on every RAM write. The byte comparison is identical to chr_census.
    local storeLength={}
    for _,op in ipairs({0x81,0x85,0x86,0x84,0x91,0x95,0x96,0x94,0x06,0x16,0x26,0x36,0x46,0x56,0x66,0x76,0xC6,0xD6,0xE6,0xF6}) do storeLength[op]=2 end
    for _,op in ipairs({0x8D,0x8E,0x8C,0x99,0x9D,0x0E,0x1E,0x2E,0x3E,0x4E,0x5E,0x6E,0x7E,0xCE,0xDE,0xEE,0xFE}) do storeLength[op]=3 end
    local current
    emu.addMemoryCallback(function(addr,op)
        local length=storeLength[op]
        if length then current=classify((addr+length)&0xFFFF) else current=nil end
    end,emu.callbackType.exec,0x0000,0xFFFF)
    local function writer() return current end
    local function ignored(w,addr,kind)
        for _,r in ipairs(policy.ignored) do
            if (not r.vanilla_only or w.v) and r.kind==kind and w.bank==r.bank and w.pc>=r.lo and w.pc<r.hi
                and addr>=r.start and addr<=r['end'] then return true end
        end
        return false
    end
    local function granted(ctx,slot,w)
        if (policy.oam[ctx] or {})[slot] then return true end
        for _,r in ipairs(policy.delegates) do
            if r.context==ctx and r.addr==slot and r.bank==w.bank and w.pc>=r.lo and w.pc<r.hi then return true end
        end
        return false
    end
    local function write(addr,val)
        if policy.shared[addr] then return end
        local w=writer()
        if not w then return end
        if w.bank>=policy.guest_bank then guestWrites=guestWrites+1;return end
        if addr>=0x6000 then
            local physical=emu.convertAddress(addr,mem)
            if physical and policy.excluded_wram[physical.address//8192] then
                snapshotWrites=snapshotWrites+1;return
            end
        end
        writes=writes+1
        local oam=(addr>=0x200 and addr<=0x2FF) or (addr>=0x6500 and addr<=0x65FF)
        if ignored(w,addr,oam and 'oam' or 'ram') then return end
        local ctx=context()
        if oam then
            local slot=addr-addr%4
            local owner=w.v and 'vanilla' or 'Barba'
            seen[string.format('context=%s slot=$%04X owner=%s',ctx,slot,owner)]=true
            local key=ctx..':'..slot
            local pair=slots[key] or {};slots[key]=pair
            local other=pair[w.v and 'B' or 'V']
            pair[w.v and 'V' or 'B']=w
            local b=w.v and other or w
            if other and not granted(ctx,slot,b) then
                local v=w.v and w or other
                fail('OAM:'..key..':'..b.id..':'..v.id,
                    string.format('OAM address=$%04X slot=$%04X writer=%s other=%s frame=%d context=%s Barba=%s vanilla=%s',
                        addr,slot,w.id,other.id,frame,ctx,b.id,v.id))
            end
            return
        end
        local bad=(w.v and policy.owned[addr]) or (not w.v and not policy.owned[addr] and not policy.allowed[addr])
        if bad then
            fail('RAM:'..addr..':'..w.id,
                string.format('RAM address=$%04X writer=%s owner=%s other=%s frame=%d context=%s value=$%02X',
                    addr,w.id,w.v and 'vanilla' or 'Barba',last[addr] or (policy.owned[addr] and 'Barba allocation' or 'vanilla allocation'),frame,ctx,val))
        end
        last[addr]=w.id
    end
    emu.addMemoryCallback(write,emu.callbackType.write,0x0010,0x00FF)
    emu.addMemoryCallback(write,emu.callbackType.write,0x0200,0x07FF)
    emu.addMemoryCallback(write,emu.callbackType.write,0x6000,0x7FFF)
    emu.addEventCallback(function()
        frame=frame+1;slots={}
        if frame%120==0 then flush() end
    end,emu.eventType.endFrame)
    -- Scenario exits are commonly inside endFrame, not emulator shutdown. Flush immediately
    -- before exit as well, so the final <120 frames and late collisions are always graded.
    local exit=emu.exit
    if exit then emu.exit=function(...) flush();return exit(...) end end
    local stop=emu.stop
    if stop then emu.stop=function(...) flush();return stop(...) end end
    flush()
end
