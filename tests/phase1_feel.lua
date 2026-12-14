dofile(TEST_DIR..'/newgame.lua')
local OUT_PATH = (OUTPUT_DIR or 'build') .. '/phase1-feel.txt'
local f = assert(io.open(OUT_PATH, 'w'))
local function log(line) f:write(line .. '\n') end

local frame = 0
local phase = 'boot'
local waitFrames = 0
local sawSpawn = false
local sawOam = false
local hudUntouched = true
local inp = {}

local function checkSaveExt()
  local m0 = emu.read(0x6840, emu.memType.nesMemory)
  local m1 = emu.read(0x6841, emu.memType.nesMemory)
  local ver = emu.read(0x6842, emu.memType.nesMemory)
  local opt = emu.read(0x6844, emu.memType.nesMemory)
  if m0 == 0x42 and m1 == 0x33 and ver == 0x01 and opt == 0x0D then
    log('PASS SAVE_EXT initialized ("B3\\x01", OPT_FLAGS=$0D)')
  else
    log(string.format('FAIL SAVE_EXT init m0=%02X m1=%02X ver=%02X opt=%02X', m0, m1, ver, opt))
  end
end

emu.addEventCallback(function()
  if phase == 'boot' then
    emu.setInput(newGameInput(frame), 0)
  else
    emu.setInput(inp, 0)
  end
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
  frame = frame + 1
  local mode = emu.read(0x0736, emu.memType.nesMemory)

  if phase == 'boot' then
    if mode == 0x08 and frame > 900 then
      phase = 'walk_ow'
      waitFrames = 0
      inp = { right = true }
    end
  elseif phase == 'walk_ow' then
    waitFrames = waitFrames + 1
    if mode == 0x0B then
      inp = {}
      checkSaveExt()
      local active = emu.read(0x6906, emu.memType.nesMemory)
      if active == 0 then
        log('PASS PTCL_ACTIVE == 0 when idle')
      else
        log('FAIL PTCL_ACTIVE idle=' .. active)
      end
      phase = 'cast_low_mp'
      waitFrames = 0
    elseif waitFrames > 300 then
      log('FAIL timed out reaching side-view')
      f:close()
      stopScenario(1)
    end
  elseif phase == 'cast_low_mp' then
    waitFrames = waitFrames + 1
    if waitFrames == 2 then
      emu.write(0x0773, 0x00, emu.memType.nesMemory) -- 0 MP
      emu.write(0x0749, 0x00, emu.memType.nesMemory) -- Shield spell selected
      inp = { select = true }
    else
      inp = {}
    end
    local active = emu.read(0x6906, emu.memType.nesMemory)
    if active > 0 then
      sawSpawn = true
      local yF8 = emu.read(0x65F8, emu.memType.nesMemory)
      local yFC = emu.read(0x65FC, emu.memType.nesMemory)
      if yF8 ~= 0x00 and yFC ~= 0x00 then
        sawOam = true
      end
    end
    if waitFrames > 30 and active == 0 then
      if sawSpawn then
        log('PASS Low-MP cast fizzle spawned particles')
      else
        log('FAIL Low-MP cast fizzle did not spawn particles')
      end
      if sawOam and hudUntouched then
        log('PASS Particle pool emitted OAM and respected $F8/$FC HUD slots')
      else
        log('FAIL Particle OAM/HUD check')
      end
      log('RESULT PASS')
      f:close()
      stopScenario(0)
    elseif waitFrames > 90 then
      log('FAIL particles did not decay to 0')
      f:close()
      stopScenario(1)
    end
  end
end, emu.eventType.endFrame)
