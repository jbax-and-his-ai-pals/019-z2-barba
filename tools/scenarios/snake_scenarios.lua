-- Save-state generator for standalone Barba Snake (play/nes/snake.nes).
local mem = emu.memType.nesMemory
local function read(a) return emu.read(a, mem) end
local function write(a, v) emu.write(a, v, mem) end

local ZP_MODE      = 0x15
local ZP_STAGE     = 0x17
local ZP_CUR_DIR   = 0x19
local ZP_EATEN     = 0x21
local ZP_GOAL      = 0x22
local ZP_HEAD_X    = 0x23
local ZP_HEAD_Y    = 0x24
local ZP_FOOD_X    = 0x25
local ZP_FOOD_Y    = 0x26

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
    end
end, emu.callbackType.exec, 0x8000, 0xFFFF)

local frame = 0
local phase = 'title'
local phaseStart = 0
local inp = {}

emu.addEventCallback(function()
    emu.setInput(inp, 0)
end, emu.eventType.inputPolled)

local function feedGoalNextStep()
    write(ZP_EATEN, read(ZP_GOAL) - 1)
    local hx, hy = read(ZP_HEAD_X), read(ZP_HEAD_Y)
    local d = read(ZP_CUR_DIR)
    local dx = {[0]=0, [1]=1, [2]=0, [3]=-1}
    local dy = {[0]=-1, [1]=0, [2]=1, [3]=0}
    local fx, fy = hx + dx[d], hy + dy[d]
    local oldFx, oldFy = read(ZP_FOOD_X), read(ZP_FOOD_Y)
    write(0x6000 + oldFy * 14 + oldFx, 0)
    write(0x6000 + fy * 14 + fx, 3)
    write(ZP_FOOD_X, fx)
    write(ZP_FOOD_Y, fy)
end

emu.addEventCallback(function()
    if pendingStop and not pendingSave then emu.stop(0) return end
    frame = frame + 1
    inp = {}

    if phase == 'title' then
        if frame == 65 then
            saveState('title')
            phase = 'start_quest'
            phaseStart = frame
        end

    elseif phase == 'start_quest' then
        if frame - phaseStart < 5 then
            inp = {start = true}
        elseif read(ZP_MODE) == 2 and read(ZP_STAGE) == 0 then
            phase = 'save_s1'
            phaseStart = frame
        end

    elseif phase == 'save_s1' then
        if frame - phaseStart == 20 then
            saveState('stage1_grass')
            feedGoalNextStep()
            phase = 'wait_s2'
            phaseStart = frame
        end

    elseif phase == 'wait_s2' then
        if read(ZP_MODE) == 2 and read(ZP_STAGE) == 1 then
            phase = 'save_s2'
            phaseStart = frame
        elseif frame - phaseStart > 300 then
            emu.stop(1)
        end

    elseif phase == 'save_s2' then
        if frame - phaseStart == 20 then
            saveState('stage2_mountain')
            feedGoalNextStep()
            phase = 'wait_s3'
            phaseStart = frame
        end

    elseif phase == 'wait_s3' then
        if read(ZP_MODE) == 2 and read(ZP_STAGE) == 2 then
            phase = 'save_s3'
            phaseStart = frame
        elseif frame - phaseStart > 300 then
            emu.stop(1)
        end

    elseif phase == 'save_s3' then
        if frame - phaseStart == 20 then
            saveState('stage3_palace')
            feedGoalNextStep()
            phase = 'wait_s4'
            phaseStart = frame
        end

    elseif phase == 'wait_s4' then
        if read(ZP_MODE) == 2 and read(ZP_STAGE) == 3 then
            phase = 'save_s4'
            phaseStart = frame
        elseif frame - phaseStart > 300 then
            emu.stop(1)
        end

    elseif phase == 'save_s4' then
        if frame - phaseStart == 20 then
            saveState('stage4_lava')
            -- Trigger Game Over or reset cleanly via Title? Jump to Endless via soft reset!
            write(0x16, 1) -- play_mode = Endless
            write(ZP_STAGE, 0)
            phase = 'restart_endless'
            phaseStart = frame
        end

    elseif phase == 'restart_endless' then
        local dt = frame - phaseStart
        -- Crash into top wall to reach Game Over -> Title -> Endless
        if read(ZP_MODE) == 2 then
            write(0x18, 1) -- lives = 1
            write(ZP_HEAD_Y, 0)
            write(ZP_CUR_DIR, 0)
            write(0x1A, 0)
        elseif read(ZP_MODE) == 6 then
            if (dt % 16) < 4 then inp = {start = true} end
        elseif read(ZP_MODE) == 0 then
            phase = 'pick_endless'
            phaseStart = frame
        end
        if dt > 600 then
            emu.stop(1)
        end

    elseif phase == 'pick_endless' then
        local dt = frame - phaseStart
        if dt >= 4 and dt < 8 then inp = {down = true} end
        if dt >= 14 and dt < 18 then inp = {start = true} end
        if read(ZP_MODE) == 2 and read(0x16) == 1 then
            phase = 'save_endless'
            phaseStart = frame
        elseif dt > 200 then
            emu.stop(1)
        end

    elseif phase == 'save_endless' then
        if frame - phaseStart == 20 then
            saveState('endless')
            pendingStop = true
        end
    end
end, emu.eventType.endFrame)
