-- Save-state generator for standalone Super Mario Land (play/nes/sml.nes).
local mem = emu.memType.nesMemory

local pendingSave = nil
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
end, emu.callbackType.exec, 0xE000, 0xFFFF)

local frame = 0
local inp = {}

emu.addEventCallback(function()
  emu.setInput(inp, 0)
end, emu.eventType.inputPolled)

local cb
cb = emu.addEventCallback(function()
  frame = frame + 1
  if frame >= 245 and frame <= 260 then
    inp = {start = true}
  else
    inp = {}
  end

  if frame == 240 then
    saveState('title')
  elseif frame == 445 then
    saveState('world_1_1')
  elseif frame == 450 then
    emu.removeEventCallback(cb, emu.eventType.endFrame)
    emu.stop(0)
  end
end, emu.eventType.endFrame)
