-- Passive tile & PPU watchdog attached to subgame scenarios via tools/watchers.py.
-- Checks:
--   1. No mid-frame $2007 writes while rendering is active (scanline 0..239, PPUMASK & $18 != 0).
--   2. Active BG CHR pattern table ($0000 or $1000) is non-blank when BG rendering is enabled.
--   3. Active SPR CHR pattern table is non-blank when sprites are enabled and visible in OAM.
do
    local name = SUBTILE_NAME or 'subgame'
    local ppuDebug = emu.memType.nesPpuDebug
    local oamMem = emu.memType.nesSpriteRam

    local ppuCtrl = 0
    local ppuMask = 0
    local frame = 0
    local fails = {}
    local bgChecked = 0
    local sprChecked = 0
    local midFrameWrites = 0

    local function fail(msg)
        if #fails < 20 then
            fails[#fails + 1] = 'FAIL ' .. msg
        end
    end

    local function flush()
        local f = io.open(OUTPUT_DIR .. '/' .. name .. '-subtile.txt', 'w')
        if not f then return end
        f:write(string.format('PASS subtile watchdog (%d BG samples, %d SPR samples)\n', bgChecked, sprChecked))
        for _, line in ipairs(fails) do
            f:write(line .. '\n')
        end
        f:write((#fails == 0) and 'RESULT PASS\n' or 'RESULT FAIL\n')
        f:close()
    end

    local function wrapExit(orig)
        if not orig then return nil end
        return function(code)
            flush()
            if #fails > 0 and (code == nil or code == 0) then
                orig(1)
            else
                orig(code)
            end
        end
    end
    emu.exit = wrapExit(emu.exit)
    emu.stop = wrapExit(emu.stop)

    local function tableHasPixels(base)
        for off = 0, 4095 do
            if emu.read(base + off, ppuDebug) ~= 0 then
                return true
            end
        end
        return false
    end

    local function anyVisibleSprite()
        for o = 0, 252, 4 do
            local y = emu.read(o, oamMem)
            local t = emu.read(o + 1, oamMem)
            if y < 0xEF and t ~= 0x00 then
                return true
            end
        end
        return false
    end

    emu.addMemoryCallback(function(addr, val)
        if addr == 0x2000 then
            ppuCtrl = val
        elseif addr == 0x2001 then
            ppuMask = val
        end
    end, emu.callbackType.write, 0x2000, 0x2001)

    emu.addMemoryCallback(function(addr, val)
        if not SUBTILE_IGNORE_2007 and (ppuMask & 0x18) ~= 0 then
            local st = emu.getState()
            local sl = st['ppu.scanline'] or -1
            if sl >= 0 and sl <= 239 then
                midFrameWrites = midFrameWrites + 1
                if midFrameWrites <= 10 then
                    fail(string.format('Mid-frame $2007 write at frame %d sl=%d mask=$%02X val=$%02X',
                        frame, sl, ppuMask, val))
                end
            end
        end
    end, emu.callbackType.write, 0x2007, 0x2007)

    emu.addEventCallback(function()
        frame = frame + 1
        if frame > 60 and (frame % 30 == 0) then
            local st = emu.getState()
            local ctrl = st['ppu.control'] or ppuCtrl
            local mask = st['ppu.mask'] or ppuMask
            if (mask & 0x08) ~= 0 then
                bgChecked = bgChecked + 1
                local bgBase = ((ctrl & 0x10) ~= 0) and 0x1000 or 0x0000
                if not tableHasPixels(bgBase) then
                    fail(string.format('Active BG CHR table $%04X is all zero at frame %d', bgBase, frame))
                end
            end
            if (mask & 0x10) ~= 0 and anyVisibleSprite() then
                sprChecked = sprChecked + 1
                if (ctrl & 0x20) ~= 0 then
                    if not (tableHasPixels(0x0000) or tableHasPixels(0x1000)) then
                        fail(string.format('Active 8x16 SPR CHR tables are all zero at frame %d', frame))
                    end
                else
                    local sprBase = ((ctrl & 0x08) ~= 0) and 0x1000 or 0x0000
                    if not tableHasPixels(sprBase) then
                        fail(string.format('Active SPR CHR table $%04X is all zero at frame %d', sprBase, frame))
                    end
                end
            end
        end
        if frame % 60 == 0 then flush() end
    end, emu.eventType.endFrame)

    flush()
end
