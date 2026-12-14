-- Procedural Superdungeon Non-Jump & Glove-Free Bidirectional Traversal Sweep.
-- Verifies actual 6502 SdGenRoom13 + vanilla map-decoder output in $6000..$633F
-- across multiple seeds, floors (FL-1..FL-24), archetypes, and rooms (R0..R2).
local outDir = OUTPUT_DIR
local report = assert(io.open(outDir .. '/superdungeon-traversal.txt', 'w'))
local fails = 0

local function log(msg) report:write(msg .. '\n'); report:flush() end
local function check(ok, msg)
    if ok then log('PASS ' .. msg)
    else fails = fails + 1; log('FAIL ' .. msg) end
end
local function r(a) return emu.read(a, emu.memType.nesMemory) end
local function w(a, v) emu.write(a, v, emu.memType.nesMemory) end

dofile(TEST_DIR .. '/newgame.lua')

local SOLID = {
    [0x45] = true, [0x48] = true, [0x4B] = true,
    [0x4C] = true, [0x4D] = true, [0x4E] = true, [0x4F] = true,
    [0x50] = true, [0xC6] = true, [0xD1] = true,
}

local PAGE_BASE = { [0] = 0x6000, [1] = 0x60D0, [2] = 0x61A0, [3] = 0x6270 }

local loggedGrid = 0
local function dumpGrid(tag, width)
    if loggedGrid >= 2 then return end
    loggedGrid = loggedGrid + 1
    log('--- DUMP ' .. tag .. ' width=' .. width .. ' ---')
    for row = 0, 12 do
        local s = string.format('r%02d:', row)
        for col = 0, width - 1 do
            local page = math.floor(col / 16)
            local x = col % 16
            s = s .. string.format(' %02X', r(PAGE_BASE[page] + row * 16 + x))
        end
        log(s)
    end
end

local function readGrid()
    local width = (((r(0x7C01) >> 5) & 3) + 1) * 16
    local gateCol = r(0x67AE)
    local grid = {}
    local raw = {}
    for row = 0, 12 do
        grid[row] = {}
        raw[row] = {}
        for col = 0, width - 1 do
            local page = math.floor(col / 16)
            local x = col % 16
            local tile = r(PAGE_BASE[page] + row * 16 + x)
            raw[row][col] = tile
            -- Shatterable Arena gate is cleared by defeating arena enemies
            if gateCol ~= 0 and col == gateCol and row >= 8 and row <= 10 then
                grid[row][col] = false
            else
                grid[row][col] = (SOLID[tile] == true)
            end
        end
    end
    return grid, width, raw
end

local function isStandable(grid, c, row)
    if row < 2 or row > 12 then return false end
    if not grid[row][c] then return false end
    return (not grid[row - 1][c]) and (not grid[row - 2][c])
end

local function canReach(grid, width, sc, sr, tc, tr)
    local visited = {}
    local q = {}
    local head, tail = 1, 0
    local function push(c, row)
        local key = c * 16 + row
        if not visited[key] then
            visited[key] = true
            tail = tail + 1
            q[tail] = {c, row}
        end
    end
    if not isStandable(grid, sc, sr) then return false end
    push(sc, sr)
    while head <= tail do
        local cur = q[head]
        head = head + 1
        local c, row = cur[1], cur[2]
        if c == tc and row == tr then return true end
        -- Adjacent step / drop / +1 / +2 jump
        for _, dc in ipairs({-1, 1}) do
            local nc = c + dc
            if nc >= 0 and nc < width then
                if (not grid[row - 1][nc]) and (not grid[row - 2][nc]) then
                    for nr = row, 12 do
                        if grid[nr][nc] then
                            if isStandable(grid, nc, nr) then push(nc, nr) end
                            break
                        end
                    end
                end
                local nr1 = row - 1
                if nr1 >= 2 and isStandable(grid, nc, nr1) then
                    if (not grid[row - 3][c]) and (not grid[row - 3][nc]) then
                        push(nc, nr1)
                    end
                end
                local nr2 = row - 2
                if nr2 >= 2 and isStandable(grid, nc, nr2) then
                    if (not grid[row - 3][c]) and (not grid[row - 4][c]) and
                       (not grid[row - 3][nc]) and (not grid[row - 4][nc]) then
                        push(nc, nr2)
                    end
                end
            end
        end
        -- 1-col gap jump
        for _, dc in ipairs({-1, 1}) do
            local mc = c + dc
            local nc = c + 2 * dc
            if nc >= 0 and nc < width then
                for nr = math.max(2, row - 2), 12 do
                    if isStandable(grid, nc, nr) then
                        local ok = true
                        if nr <= row - 2 then
                            for _, cc in ipairs({c, mc, nc}) do
                                for _, rr in ipairs({row - 3, row - 4}) do
                                    if rr >= 0 and grid[rr][cc] then ok = false end
                                end
                            end
                            if grid[row - 2][mc] or grid[row - 1][mc] then ok = false end
                        elseif nr == row - 1 then
                            for _, cc in ipairs({c, mc, nc}) do
                                if row - 3 >= 0 and grid[row - 3][cc] then ok = false end
                            end
                            if grid[row - 2][mc] or grid[row - 1][mc] then ok = false end
                        else
                            if grid[row - 2][mc] or grid[row - 1][mc] or
                               grid[row - 3][c] or grid[row - 3][mc] then
                                ok = false
                            end
                            for rr = row - 2, nr - 1 do
                                if grid[rr][nc] then ok = false end
                            end
                        end
                        if ok then push(nc, nr) end
                    end
                end
            end
        end
        -- 2-col or 3-col gap jump (pit/lava)
        for _, gap in ipairs({2, 3}) do
            for _, dc in ipairs({-1, 1}) do
                local nc = c + (gap + 1) * dc
                if nc >= 0 and nc < width then
                    for nr = math.max(2, row - 1), math.min(12, row + 2) do
                        if isStandable(grid, nc, nr) and not (gap == 3 and nr < row) then
                            local topR = math.max(0, math.min(row, nr) - 3)
                            local botR = math.min(row, nr) - 1
                            local ok = true
                            for k = 0, gap + 1 do
                                local cc = c + k * dc
                                for rr = topR, botR do
                                    if grid[rr][cc] then ok = false end
                                end
                            end
                            if ok then push(nc, nr) end
                        end
                    end
                end
            end
        end
    end
    return false
end

local SEEDS = { {0xA5, 0x5A}, {0x01, 0xFD}, {0x37, 0x91}, {0xC2, 0x4E}, {0x88, 0x13} }
local FLOORS = { 1, 2, 3, 4, 6, 7, 8, 9, 11, 14, 16, 21 }
local targets = {}
for _, s in ipairs(SEEDS) do
    for _, fl in ipairs(FLOORS) do
        for rm = 0, 2 do
            targets[#targets + 1] = { s[1], s[2], fl, rm }
        end
    end
end

local frame = 0
local done = false
local phase = 'boot'
local waitFrames = 0
local curInput = {}
local idx = 1
local roomsChecked = 0
local groundedChecked = 0

local function finish(ok)
    if done then return end
    done = true
    log(string.format('RESULT %s', (ok and fails == 0) and 'PASS' or 'FAIL'))
    report:close()
    stopScenario((ok and fails == 0) and 0 or 1)
end

local function loadTarget(t)
    w(0x679A, t[1])
    w(0x679B, t[2])
    w(0x6791, t[3])
    w(0x6793, 1)
    w(0x0561, t[4])
    w(0x0704, (t[4] == 0) and 1 or 0)
    w(0x0705, (t[4] == 0) and 1 or 0)
    w(0x075C, 0)
    w(0x0736, (t[4] == 0) and 0 or 7)
end

emu.addEventCallback(function()
    if not done then emu.setInput(curInput, 0) end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
    if done then return end
    frame = frame + 1
    if frame > 15000 then
        check(false, string.format('Timeout in phase=%s idx=%d/%d', phase, idx, #targets))
        finish(false)
        return
    end
    if r(0x6790) == 1 then
        w(0x0774, 0x80)
        w(0x077C, 0) -- no Jump spell
        w(0x00D0, 0)
    end

    if phase == 'boot' then
        curInput = newGameInput(frame)
        if frame > 720 and r(0x0736) == 0x0B then
            curInput = {}
            phase = 'exit_castle'
        end
        return
    end
    if phase == 'exit_castle' then
        curInput = {left = true}
        if r(0x0736) == 0x05 then
            curInput = {}
            phase = 'ow_wait'
            waitFrames = 0
        end
        return
    end
    if phase == 'ow_wait' then
        curInput = {}
        waitFrames = waitFrames + 1
        if waitFrames >= 10 then phase = 'enter_sd' end
        return
    end
    if phase == 'enter_sd' then
        curInput = {left = true}
        if r(0x0736) == 0x0B and r(0x6790) == 1 then
            curInput = {}
            idx = 1
            loadTarget(targets[idx])
            phase = 'sweep'
            waitFrames = 0
        end
        return
    end
    if phase == 'sweep' then
        curInput = {}
        local t = targets[idx]
        if r(0x0736) == 0x0B and r(0x6791) == t[3] and r(0x0561) == t[4] then
            waitFrames = waitFrames + 1
            if waitFrames == 3 then
                local grid, width, raw = readGrid()
                local flags = r(0x6792)
                local connL = r(0x6AFC + t[4] * 4)
                local connR = r(0x6AFC + t[4] * 4 + 3)
                local sc, ec
                if t[4] == 0 then
                    if connR == 0xFC then
                        -- Left-going R0: open left doorway (col 3) <-> elev_up landing (col 21)
                        sc = 3
                        ec = width - 11
                    else
                        sc = (connL ~= 0xFC) and 3 or 10
                        ec = width - 3
                    end
                elseif (flags & 0x04) ~= 0 and connL == 0xFC then
                    -- Left-side elev_down at cols 7..8: landing at col 9 <-> right exit
                    sc = 9
                    ec = width - 3
                    local clearLanding = (not grid[8][sc]) and (not grid[9][sc]) and (not grid[10][sc]) and grid[11][sc]
                    if not clearLanding then
                        check(false, string.format('seed=%02X%02X FL-%d R%d left elev_down landing col %d blocked',
                            t[1], t[2], t[3], t[4], sc))
                    end
                elseif (flags & 0x04) ~= 0 then
                    -- Right-side elev_down at cols width-9..width-8: landing at width-10
                    sc = 3
                    ec = width - 10
                    local clearLanding = (not grid[8][ec]) and (not grid[9][ec]) and (not grid[10][ec]) and grid[11][ec]
                    if not clearLanding then
                        check(false, string.format('seed=%02X%02X FL-%d R%d right elev_down landing col %d blocked',
                            t[1], t[2], t[3], t[4], ec))
                    end
                else
                    sc = (connL == 0xFC) and 2 or 3
                    ec = width - 3
                end
                local lr = canReach(grid, width, sc, 11, ec, 11)
                local rl = canReach(grid, width, ec, 11, sc, 11)
                if not (lr and rl) then
                    check(false, string.format('seed=%02X%02X FL-%d R%d (%d..%d/%d) non-Jump L->R=%s R->L=%s',
                        t[1], t[2], t[3], t[4], sc, ec, width, tostring(lr), tostring(rl)))
                    dumpGrid(string.format('seed=%02X%02X FL-%d R%d', t[1], t[2], t[3], t[4]), width)
                end
                -- Verify $7C00 tail padding and sealed left/right walls (preventing prior-room bleed past length)
                local areaLen = r(0x7C00)
                for aOff = areaLen, 255 do
                    if r(0x7C00 + aOff) ~= 0xFF then
                        check(false, string.format('seed=%02X%02X FL-%d R%d $7C00+$%02X=$%02X (expected $FF pad after len=$%02X)',
                            t[1], t[2], t[3], t[4], aOff, r(0x7C00 + aOff), areaLen))
                        break
                    end
                end
                if connR == 0xFC then
                    local rWallStart = (t[4] == 0 or (flags & 0x04) ~= 0) and (width - 7) or (width - 2)
                    for c = rWallStart, width - 1 do
                        for rr = 0, 12 do
                            if not grid[rr][c] then
                                check(false, string.format('seed=%02X%02X FL-%d R%d sealed right wall gap at col %d row %d (tile=$%02X)',
                                    t[1], t[2], t[3], t[4], c, rr, raw[rr][c]))
                                break
                            end
                        end
                    end
                else
                    for c = width - 2, width - 1 do
                        for rr = 7, 10 do
                            if grid[rr][c] then
                                check(false, string.format('seed=%02X%02X FL-%d R%d right doorway blocked at col %d row %d (tile=$%02X)',
                                    t[1], t[2], t[3], t[4], c, rr, raw[rr][c]))
                                break
                            end
                        end
                    end
                end
                if connL == 0xFC then
                    local lWallEnd = (t[4] == 0 or (flags & 0x04) ~= 0) and 6 or 1
                    for c = 0, lWallEnd do
                        for rr = 0, 12 do
                            if not grid[rr][c] then
                                check(false, string.format('seed=%02X%02X FL-%d R%d sealed left wall gap at col %d row %d (tile=$%02X)',
                                    t[1], t[2], t[3], t[4], c, rr, raw[rr][c]))
                                break
                            end
                        end
                    end
                end
                -- Verify zero isolated 1-column ground blocks (rows 9..10), whole columns, and ceiling-flush curtains in [sc..ec]
                for c = sc, ec do
                    for rr = 1, 11 do
                        if (raw[rr][c] == 0xCF or raw[rr][c] == 0xC0) and not grid[rr - 1][c] then
                            check(false, string.format('seed=%02X%02X FL-%d R%d floating curtain at col %d row %d (above=$%02X)',
                                t[1], t[2], t[3], t[4], c, rr, raw[rr - 1][c]))
                        end
                    end
                    if raw[2][c] == 0x43 or raw[2][c] == 0x46 then
                        local wantBody = (raw[2][c] == 0x43) and 0x44 or 0x47
                        for rr = 3, 10 do
                            if raw[rr][c] ~= wantBody then
                                check(false, string.format('seed=%02X%02X FL-%d R%d broken column at col %d row %d (tile=$%02X)',
                                    t[1], t[2], t[3], t[4], c, rr, raw[rr][c]))
                            end
                        end
                    end
                    if grid[9][c] or grid[10][c] then
                        local hasLeft = (c > 0) and (grid[9][c - 1] or grid[10][c - 1])
                        local hasRight = (c + 1 < width) and (grid[9][c + 1] or grid[10][c + 1])
                        if not (hasLeft or hasRight) then
                            check(false, string.format('seed=%02X%02X FL-%d R%d isolated 1-col block at col %d',
                                t[1], t[2], t[3], t[4], c))
                            dumpGrid(string.format('seed=%02X%02X FL-%d R%d', t[1], t[2], t[3], t[4]), width)
                        end
                    end
                end
                -- Verify grounded enemies spawn >= 4 cols away from lava or non-elevator pits
                local elevDownCol = -1
                if (flags & 0x04) ~= 0 then
                    elevDownCol = (connL == 0xFC) and 7 or (width - 9)
                end
                local enLen = r(0x7000)
                if enLen < 3 then
                    check(false, string.format('seed=%02X%02X FL-%d R%d spawned 0 enemies', t[1], t[2], t[3], t[4]))
                end
                for i = 1, enLen - 1, 2 do
                    local b1 = r(0x7000 + i)
                    local b2 = r(0x7000 + i + 1)
                    local yIdx = (b1 >> 4) & 7
                    local ecol = ((b2 >> 6) & 3) * 16 + (b1 & 0x0F)
                    if yIdx == 7 then
                        groundedChecked = groundedChecked + 1
                        for dc = -4, 4 do
                            local hc = ecol + dc
                            if hc >= 0 and hc < width then
                                local isElev = (elevDownCol >= 0 and (hc == elevDownCol or hc == elevDownCol + 1))
                                local isLava = (raw[11][hc] == 0x83 or raw[11][hc] == 0x92 or raw[10][hc] == 0x83)
                                local isPit = (not grid[11][hc]) and (not isElev)
                                if isLava or isPit then
                                    check(false, string.format('seed=%02X%02X FL-%d R%d grounded enemy at col %d within %d cols of hazard at %d',
                                        t[1], t[2], t[3], t[4], ecol, math.abs(dc), hc))
                                end
                            end
                        end
                    end
                end
                roomsChecked = roomsChecked + 1
                idx = idx + 1
                -- Skip R2 on floors with only 2 rooms
                while idx <= #targets do
                    local nt = targets[idx]
                    if nt[4] == 2 and nt[1] == t[1] and nt[2] == t[2] and nt[3] == t[3] and r(0x67B8) < 3 then
                        idx = idx + 1
                    else
                        break
                    end
                end
                if idx > #targets then
                    check(roomsChecked >= 120, string.format('Swept %d procedural rooms (%d grounded spawns): 100%% bidirectional, 0 single blocks, 0 near-lava grounded spawns', roomsChecked, groundedChecked))
                    finish(true)
                    return
                end
                loadTarget(targets[idx])
                waitFrames = 0
            end
        end
    end
end, emu.eventType.endFrame)
