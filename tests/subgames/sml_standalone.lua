-- Super Mario Land (GB -> NES) standalone boot & Title Screen check
local results = {}
local function check(name, cond, detail)
  if cond then
    table.insert(results, "PASS: " .. name)
  else
    table.insert(results, "FAIL: " .. name .. (detail and (" (" .. detail .. ")") or ""))
  end
end

local frames = 0
local ring = {}
local function push_ring(s)
  table.insert(ring, s)
  if #ring > 10 then table.remove(ring, 1) end
end
local hit38 = false
emu.addMemoryCallback(function()
  if hit38 then return end
  hit38 = true
  local sp = emu.getState()["cpu.sp"]
  local stk = {}
  for i = sp + 1, math.min(0xFF, sp + 16) do
    table.insert(stk, string.format("%02X", emu.read(0x0100 + i, emu.memType.nesMemory)))
  end
  print(string.format("FIRST HIT 0038 at frame=%d sp=%02X stack=%s", frames, sp, table.concat(stk, " ")))
end, emu.callbackType.exec, 0xC003)

emu.addMemoryCallback(function()
  local sp = emu.getState()["cpu.sp"]
  local lo = emu.read(0x0100 + sp + 1, emu.memType.nesMemory)
  local hi = emu.read(0x0100 + sp + 2, emu.memType.nesMemory)
  local ret = (hi << 8) | lo
  local b = emu.read(ret + 1, emu.memType.nesMemory)
  local alo = emu.read(ret + 2, emu.memType.nesMemory)
  local ahi = emu.read(ret + 3, emu.memType.nesMemory)
  push_ring(string.format("F%d CALL b%d:%04X from %04X", frames, b, (ahi<<8)|alo, ret))
end, emu.callbackType.exec, 0xE162)

local hit38 = false
emu.addMemoryCallback(function()
  if hit38 then return end
  hit38 = true
  local sp = emu.getState()["cpu.sp"]
  local stk = {}
  for i = sp + 1, math.min(0xFF, sp + 16) do
    table.insert(stk, string.format("%02X", emu.read(0x0100 + i, emu.memType.nesMemory)))
  end
  print(string.format("FIRST HIT 0038 at frame=%d sp=%02X stack=%s", frames, sp, table.concat(stk, " ")))
end, emu.callbackType.exec, 0xC003)

emu.addMemoryCallback(function()
  local sp = emu.getState()["cpu.sp"]
  local stk = {}
  for i = sp + 1, 0xFF do
    table.insert(stk, string.format("%02X", emu.read(0x0100 + i, emu.memType.nesMemory)))
  end
  print("RING: " .. table.concat(ring, " | "))
  print(string.format("HIT 0185 at frame=%d sp=%02X cur_bank=%d h80=%02X A=%02X F=%02X stack=%s",
    frames, sp, emu.read(0x001F, emu.memType.nesMemory), emu.read(0x0380, emu.memType.nesMemory),
    emu.read(0x0000, emu.memType.nesMemory), emu.read(0x0001, emu.memType.nesMemory), table.concat(stk, " ")))
end, emu.callbackType.exec, 0xC3C9)

emu.addMemoryCallback(function(addr, val)
  local pc = emu.getState()["cpu.pc"]
  if (val & 0x0F) == 0x0F then
    print(string.format("WRITE 0380 val=%02X at frame=%d pc=%04X", val, frames, pc))
  end
end, emu.callbackType.write, 0x0380)

emu.addMemoryCallback(function(addr, val)
  if frames >= 240 then
    local pc = emu.getState()["cpu.pc"]
    print(string.format("WRITE %04X=%02X at F%d pc=%04X", addr, val, frames, pc))
  end
end, emu.callbackType.write, 0x6200, 0x620A)

emu.addMemoryCallback(function(addr, val)
  if frames >= 240 then
    local pc = emu.getState()["cpu.pc"]
    print(string.format("STATE=%02X at F%d pc=%04X", val, frames, pc))
  end
end, emu.callbackType.write, 0x03B3)

local btn = {}
emu.addEventCallback(function()
  emu.setInput(btn, 0)
end, emu.eventType.inputPolled)

local cb_id
cb_id = emu.addEventCallback(function()
  frames = frames + 1
  if frames >= 245 and frames <= 260 then
    btn = {start = true}
  elseif frames >= 450 and frames <= 650 then
    btn = {right = true}
  else
    btn = {}
  end
  if frames <= 5 or frames == 20 or frames == 40 or frames == 80 or frames == 120 or frames == 180 or (frames >= 210 and frames <= 240 and frames % 10 == 0) then
    local gh = emu.read(0x0006, emu.memType.nesMemory)
    local gl = emu.read(0x0007, emu.memType.nesMemory)
    local pc = emu.getState()["cpu.pc"]
    print(string.format("F%d pc=%04X HL=%02X%02X", frames, pc, gh, gl))
  end
  if frames == 240 then
    -- Check that NMI/GB_DIV is ticking (ZP $19 = GB_DIV)
    local div = emu.read(0x0019, emu.memType.nesMemory)
    local lcdc = emu.read(0x000D, emu.memType.nesMemory)
    local ppumask = emu.read(0x001B, emu.memType.nesMemory)
    local qlen = emu.read(0x001E, emu.memType.nesMemory)
    local pc = emu.getState()["cpu.pc"]
    local ga = emu.read(0x0000, emu.memType.nesMemory)
    local gf = emu.read(0x0001, emu.memType.nesMemory)
    local gb = emu.read(0x0002, emu.memType.nesMemory)
    local gc = emu.read(0x0003, emu.memType.nesMemory)
    local gd = emu.read(0x0004, emu.memType.nesMemory)
    local ge = emu.read(0x0005, emu.memType.nesMemory)
    local gh = emu.read(0x0006, emu.memType.nesMemory)
    local gl = emu.read(0x0007, emu.memType.nesMemory)
    local ptr_l = emu.read(0x0013, emu.memType.nesMemory)
    local ptr_h = emu.read(0x0014, emu.memType.nesMemory)
    local sp = emu.getState()["cpu.sp"]
    print(string.format("DEBUG pc=%04X div=%d lcdc=%02X ppumask=%02X qlen=%d A=%02X F=%02X BC=%02X%02X DE=%02X%02X HL=%02X%02X PTR=%02X%02X SP=%02X C0A2=%02X C0C2=%02X",
      pc, div, lcdc, ppumask, qlen, ga, gf, gb, gc, gd, ge, gh, gl, ptr_h, ptr_l, sp,
      emu.read(0x60A2, emu.memType.nesMemory), emu.read(0x60C2, emu.memType.nesMemory)))

    -- Check non-zero tiles in NES Nametable 0 ($2000..$23BF)
    local nz = 0
    for addr = 0x2000, 0x23BF do
      if emu.read(addr, emu.memType.nesPpuDebug) ~= 0 then
        nz = nz + 1
      end
    end

    -- Check DMG palette ($3F00..$3F03)
    local p0 = emu.read(0x3F00, emu.memType.nesPpuDebug)
    local p1 = emu.read(0x3F01, emu.memType.nesPpuDebug)
    local p2 = emu.read(0x3F02, emu.memType.nesPpuDebug)
    local p3 = emu.read(0x3F03, emu.memType.nesPpuDebug)

    check("NMI/GB_DIV ticked over 120 frames", div > 0, "div=" .. div)
    check("DMG olive palette loaded", p0 == 0x39 and p1 == 0x29 and p2 == 0x19 and p3 == 0x0F,
          string.format("%02X %02X %02X %02X", p0, p1, p2, p3))
    check("Nametable 0 has non-zero tiles", nz > 20, "nz=" .. nz)

    local png = emu.takeScreenshot()
    local f = assert(io.open(OUTPUT_DIR .. '/sml_title.png', 'wb'))
    f:write(png)
    f:close()
  end

  if frames == 450 or frames == 500 or frames == 550 then
    local pc = emu.getState()["cpu.pc"]
    local h80 = emu.read(0x0380, emu.memType.nesMemory)
    local hac = emu.read(0x03AC, emu.memType.nesMemory)
    local scx = emu.read(0x0010, emu.memType.nesMemory)
    local m = {}
    for i = 0, 15 do table.insert(m, string.format("%02X", emu.read(0x6200 + i, emu.memType.nesMemory))) end
    print(string.format("F%d pc=%04X h80=%02X hac=%02X scx=%d C200=%s", frames, pc, h80, hac, scx, table.concat(m, " ")))
  end
  if frames == 660 then
    local pc = emu.getState()["cpu.pc"]
    local lcdc = emu.read(0x000D, emu.memType.nesMemory)
    local bank = emu.read(0x0009, emu.memType.nesMemory)
    local st = emu.read(0x03B3, emu.memType.nesMemory)
    local scx = emu.read(0x0010, emu.memType.nesMemory)
    print(string.format("F600 pc=%04X lcdc=%02X bank=%d state=%02X scx=%d", pc, lcdc, bank, st, scx))
    local oam_gb = {}
    for i = 0, 15 do
      table.insert(oam_gb, string.format("%02X", emu.read(0x6000 + i, emu.memType.nesMemory)))
    end
    print("GB_OAM: " .. table.concat(oam_gb, " "))
    for s = 0, 39 do
      local sy = emu.read(0x0200 + s*4, emu.memType.nesMemory)
      if sy < 0xE0 then
        local st_t = emu.read(0x0201 + s*4, emu.memType.nesMemory)
        local sa = emu.read(0x0202 + s*4, emu.memType.nesMemory)
        local sx = emu.read(0x0203 + s*4, emu.memType.nesMemory)
        print(string.format("OAM%d: Y=%02X T=%02X A=%02X X=%02X", s, sy, st_t, sa, sx))
      end
    end
    local png2 = emu.takeScreenshot()
    local f2 = assert(io.open(OUTPUT_DIR .. '/sml_play.png', 'wb'))
    f2:write(png2)
    f2:close()

    local scx_play = emu.read(0x03A4, emu.memType.nesMemory)
    local mario_y = emu.read(0x6201, emu.memType.nesMemory)
    local mario_x = emu.read(0x6202, emu.memType.nesMemory)
    local oam3_y = emu.read(0x020C, emu.memType.nesMemory)
    local aud_1l = emu.read(0x0026, emu.memType.nesMemory)
    local aud_2l = emu.read(0x002A, emu.memType.nesMemory)
    local aud_3l = emu.read(0x002C, emu.memType.nesMemory)
    check("Entered World 1-1 gameplay (STATE=00)", st == 0x00, string.format("state=%02X", st))
    check("Mario standing on ground (Y=$86)", mario_y == 0x86, string.format("Y=%02X", mario_y))
    check("Mario walked right", mario_x > 0x32, string.format("X=%02X", mario_x))
    check("Playfield scrolled right (FFA4 > 0)", scx_play > 0, string.format("FFA4=%d", scx_play))
    check("Mario OAM sprites active", oam3_y < 0xE0, string.format("OAM3_Y=%02X", oam3_y))
    check("2A03 audio bridge active", aud_1l > 0 or aud_2l > 0 or aud_3l > 0, string.format("1L=%02X 2L=%02X 3L=%02X", aud_1l, aud_2l, aud_3l))

    local report = assert(io.open(OUTPUT_DIR .. '/sml_standalone.txt', 'w'))
    local pass_cnt, fail_cnt = 0, 0
    for _, line in ipairs(results) do
      print(line)
      report:write(line .. '\n')
      if line:sub(1, 4) == "FAIL" then fail_cnt = fail_cnt + 1 else pass_cnt = pass_cnt + 1 end
    end
    local summary = string.format("RESULT %s (%d/%d)", fail_cnt == 0 and "PASS" or "FAIL", pass_cnt, pass_cnt + fail_cnt)
    print(summary)
    report:write(summary .. '\n')
    report:close()
    emu.removeEventCallback(cb_id, emu.eventType.endFrame)
    emu.stop(fail_cnt == 0 and 0 or 1)
  end
end, emu.eventType.endFrame)
