-- Save-state generator for standalone Super Barba Bros. (play/nes/smb.nes).
-- Places Barba right at the flagpole (1-1, 1-2, 1-3, 2-2, 2-3, 3-1, 4-1) or right before Villainous Link (1-4).
local mem = emu.memType.nesMemory
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end

local pendingSave = nil
local pendingStop = false
local function saveState(name)
    pendingSave = name
end

emu.addMemoryCallback(function()
    if pendingSave then
        local name = pendingSave
        pendingSave = nil
        local data = emu.createSavestate()
        local f = assert(io.open(PACK_DIR .. '/' .. name .. '.mss', 'wb'))
        f:write(data)
        f:close()
        local png = emu.takeScreenshot()
        local pf = assert(io.open(PACK_DIR .. '/' .. name .. '.png', 'wb'))
        pf:write(png)
        pf:close()
    end
end, emu.callbackType.exec, 0x8000, 0xFFFF)

local mmc3Sel = 0
local chrBanks = {[0]=0, [1]=0, [2]=0, [3]=0}
emu.addMemoryCallback(function(_, v) mmc3Sel = v & 0x07 end, emu.callbackType.write, 0x8000)
emu.addMemoryCallback(function(_, v)
    if mmc3Sel <= 3 then chrBanks[mmc3Sel] = v end
end, emu.callbackType.write, 0x8001)

local levels = {
    {id='end_1_1', world=0, level=0, area=0, ptr=0x25, typ=1, status=1, mode='fly',    targetPage=0x0C, targetX=0x18, dropY=0x30},
    {id='end_1_2', world=0, level=1, area=2, ptr=0xC0, typ=2, status=2, mode='ug_ext', targetPage=0x01, targetX=0x08, dropY=0x80},
    {id='end_1_3', world=0, level=2, area=3, ptr=0x26, typ=1, status=1, mode='fly',    targetPage=0x09, targetX=0x70, dropY=0x80},
    {id='end_1_4', world=0, level=3, area=4, ptr=0x60, typ=3, status=2, mode='castle', targetPage=0x07, targetX=0x20, dropY=0x80},
    {id='end_2_2', world=1, level=1, area=2, ptr=0x01, typ=0, status=1, mode='sw_ext', targetPage=0x01, targetX=0x08, dropY=0x80},
    {id='end_2_3', world=1, level=2, area=3, ptr=0x27, typ=1, status=2, mode='fly',    targetPage=0x0D, targetX=0xC8, dropY=0x80},
    {id='end_3_1', world=2, level=0, area=0, ptr=0x24, typ=1, status=1, mode='fly',    targetPage=0x0C, targetX=0x38, dropY=0x30},
    {id='end_4_1', world=3, level=0, area=0, ptr=0x22, typ=1, status=2, mode='fly',    targetPage=0x0D, targetX=0xC8, dropY=0x80},
}

local frame = 0
local phase = 'boot'
local pStart = 0
local idx = 0
local inp = {}
local lastPos = -1
local stuck = 0
local yIdx = 1
local yTable = {0x38, 0x50, 0x70, 0x90, 0xB0}
local exitedPipe = false
local pipeStartX = 0

local function loadNext()
    idx = idx + 1
    if idx > #levels then
        pendingStop = true
        phase = 'done'
        return
    end
    local lv = levels[idx]
    w(0x075F, lv.world)
    w(0x075C, lv.level)
    w(0x0760, lv.area)
    w(0x0750, lv.ptr)
    w(0x074E, lv.typ)
    w(0x0743, 0x00)
    w(0x0710, 0x00)
    w(0x0752, 0x00)
    w(0x07A0, 0x01)
    w(0x0772, 0x00)
    w(0x0770, 0x01)
    phase = 'wait_load'
    pStart = frame
    lastPos = -1
    stuck = 0
    yIdx = 1
    exitedPipe = false
end

emu.addEventCallback(function()
    emu.setInput(inp, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if pendingStop and not pendingSave then emu.stop(0) return end
    if phase == 'done' then return end
    frame = frame + 1
    local elapsed = frame - pStart
    inp = {}

    if phase == 'boot' then
        if frame >= 40 and frame < 44 then inp = {start = true} end
        if r(0x0770) == 1 and r(0x0772) == 3 and r(0x000E) == 8 and elapsed > 50 then
            idx = 1
            w(0x0754, 0x00)
            w(0x0756, levels[1].status)
            w(0x07F8, 0x04); w(0x07F9, 0x00); w(0x07FA, 0x00)
            w(0x7C00, 0x00)
            w(0x7C05, 0x00)
            phase = 'run'
            pStart = frame
            lastPos = -1
            stuck = 0
            exitedPipe = false
        elseif elapsed > 240 then
            emu.stop(1)
        end

    elseif phase == 'wait_load' then
        local lv = levels[idx]
        local chrOk = (lv.typ ~= 3) or (chrBanks[1] == 18)
        if r(0x0770) == 1 and r(0x0772) == 3 and r(0x000E) == 8 and chrOk and elapsed > 20 then
            w(0x0754, 0x00)
            w(0x0756, lv.status)
            w(0x07F8, 0x04); w(0x07F9, 0x00); w(0x07FA, 0x00)
            w(0x7C00, 0x00)
            w(0x7C05, 0x00)
            phase = 'run'
            pStart = frame
        elseif elapsed > 240 then
            emu.stop(1)
        end

    elseif phase == 'run' then
        local lv = levels[idx]
        w(0x079E, 0x10)

        if lv.mode == 'fly' or (exitedPipe and (lv.mode == 'ug_ext' or lv.mode == 'sw_ext')) then
            local curPos = r(0x006D) * 256 + r(0x0086)
            local fy = 0x28
            if curPos == lastPos then
                stuck = stuck + 1
                if stuck >= 10 then fy = 0x40 end
                if stuck >= 20 then fy = 0x18; stuck = 0 end
            else
                lastPos = curPos
                stuck = 0
            end
            w(0x00B5, 0x01)
            w(0x00CE, fy)
            w(0x009F, 0x00)
            w(0x0057, 0x28)
            inp = {right = true, b = true}
        elseif lv.mode == 'ug_ext' then
            if r(0x074E) == 1 then
                if r(0x0770) == 1 and r(0x0772) == 3 and r(0x000E) == 8 then
                    exitedPipe = true
                    pipeStartX = r(0x006D) * 256 + r(0x0086)
                    w(0x0754, 0x00)
                    w(0x0756, lv.status)
                    lastPos = -1; stuck = 0
                end
            else
                if r(0x00CE) > 0xC4 then w(0x00CE, 0x80); w(0x009F, 0x00) end
                if r(0x006D) >= 0x0A then
                    inp = {right = true}
                else
                    local curPos = r(0x006D) * 256 + r(0x0086)
                    if curPos == lastPos then
                        stuck = stuck + 1
                        if stuck >= 12 then
                            yIdx = (yIdx % #yTable) + 1
                            w(0x00CE, yTable[yIdx])
                            w(0x009F, 0x00)
                            stuck = 0
                        end
                    else
                        lastPos = curPos
                        stuck = 0
                    end
                    inp = {right = true, b = true}
                    if (elapsed % 24) < 10 then inp.a = true end
                end
            end
        elseif lv.mode == 'sw_ext' then
            if r(0x074E) == 1 then
                if r(0x0770) == 1 and r(0x0772) == 3 and r(0x000E) == 8 then
                    exitedPipe = true
                    pipeStartX = r(0x006D) * 256 + r(0x0086)
                    w(0x0754, 0x00)
                    w(0x0756, lv.status)
                    lastPos = -1; stuck = 0
                end
            elseif r(0x0770) == 1 and r(0x0772) == 3 and r(0x000E) == 8 then
                if r(0x0723) ~= 0 and r(0x006D) >= 0x0B then
                    if r(0x0086) > 0xA8 then w(0x0086, 0x70) end
                    local curPos = r(0x006D) * 256 + r(0x0086)
                    if curPos == lastPos then
                        stuck = stuck + 1
                        if stuck >= 15 then
                            local pipeYs = {0x88, 0x70, 0x58, 0xA0}
                            yIdx = (yIdx % #pipeYs) + 1
                            w(0x00CE, pipeYs[yIdx])
                            w(0x009F, 0x00)
                            stuck = 0
                        end
                    else
                        lastPos = curPos
                        stuck = 0
                    end
                    inp = {right = true}
                else
                    if r(0x00CE) > 0xC4 then w(0x00CE, 0x70); w(0x009F, 0x00) end
                    local curPos = r(0x006D) * 256 + r(0x0086)
                    if curPos == lastPos then
                        stuck = stuck + 1
                        if stuck >= 12 then
                            yIdx = (yIdx % #yTable) + 1
                            w(0x00CE, yTable[yIdx])
                            w(0x009F, 0x00)
                            stuck = 0
                        end
                    else
                        lastPos = curPos
                        stuck = 0
                    end
                    inp = {right = true, b = true}
                    w(0x0057, 0x38)
                    if (elapsed % 16) < 8 then inp.a = true end
                end
            end
        elseif lv.mode == 'castle' then
            if r(0x00CE) > 0xC4 then w(0x00CE, 0x70); w(0x009F, 0x00) end
            local curPos = r(0x071A) * 256 + r(0x0086)
            if curPos == lastPos then
                stuck = stuck + 1
                if stuck == 20 then
                    local ny = r(0x00CE) - 28
                    if ny < 0x48 then ny = 0xB0 end
                    w(0x00CE, ny); w(0x009F, 0x00); stuck = 0
                end
            else
                lastPos = curPos; stuck = 0
            end
            inp = {right = true, b = true}
            if (elapsed % 28) < 12 then inp.a = true end
        end

        local curPage = r(0x006D)
        local curX = r(0x0086)
        local reached = false
        if lv.mode == 'castle' then
            local foundBowser = false
            for s = 0, 4 do
                if r(0x000F + s) ~= 0 and r(0x0016 + s) == 0x2D then foundBowser = true break end
            end
            reached = (curPage > lv.targetPage or (curPage == lv.targetPage and curX >= lv.targetX))
                and foundBowser and (r(0x071A) >= 0x07)
        elseif exitedPipe then
            local curPos = curPage * 256 + curX
            reached = (curPos >= pipeStartX + 200)
        elseif lv.mode == 'fly' then
            reached = (curPage > lv.targetPage) or (curPage == lv.targetPage and curX >= lv.targetX)
        end

        if reached then
            w(0x7C00, 0x00)
            w(0x7C05, 0x00)
            if lv.mode ~= 'castle' then
                w(0x0057, 0x00)
                w(0x00CE, lv.dropY)
                w(0x009F, 0x00)
            end
            phase = 'settle'
            pStart = frame
        elseif elapsed > 3600 then
            local ef = assert(io.open(PACK_DIR .. '/error.txt', 'w'))
            ef:write(string.format('Run timeout on %s: page=%02X x=%02X areaType=%d $0E=%02X $1D=%02X $CE=%02X $0723=%02X\n',
                lv.id, r(0x006D), r(0x0086), r(0x074E), r(0x000E), r(0x001D), r(0x00CE), r(0x0723)))
            ef:close()
            emu.stop(1)
        end

    elseif phase == 'settle' then
        local lv = levels[idx]
        if elapsed < 25 then
            w(0x079E, 0x10)
            if r(0x00CE) > 0xC4 then
                w(0x00CE, 0x80)
                w(0x009F, 0x00)
            end
        elseif elapsed == 25 then
            w(0x079E, 0x00)
            w(0x0714, 0x00)
        end
        if elapsed == 55 then
            if r(0x000E) ~= 0x08 or r(0x00CE) >= 0xD8 then
                local ef = assert(io.open(PACK_DIR .. '/error.txt', 'w'))
                ef:write(string.format('Failed settle on %s: $0E=%02X $CE=%02X page=%02X x=%02X\n', lv.id, r(0x000E), r(0x00CE), r(0x006D), r(0x0086)))
                ef:close()
                local png = emu.takeScreenshot()
                local pf = assert(io.open(PACK_DIR .. '/' .. lv.id .. '_err.png', 'wb'))
                pf:write(png)
                pf:close()
                emu.stop(1)
                return
            end
            saveState(lv.id)
            loadNext()
        end
    end
end, emu.eventType.endFrame)
