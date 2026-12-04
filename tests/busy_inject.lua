-- Opt-in load envelope; RAM only, no code/ROM edits. Native six-slot fixture
-- follows perf_upward. Only clone already observed initialized enemy records.
BUSY_INJECT={}
do
 local mem=emu.memType.nesMemory
 local function r(a)return emu.read(a,mem)end
 local function w(a,v)emu.write(a,v&255,mem)end
 local ticks,templates=0,{}
 local origin=nil
 local function room()return r(0x707)..':'..r(0x706)..':'..r(0x561)end
 local fields={0x20,0x2A,0x3C,0x4E,0x60,0x71,0x81,0xA1,0xA8,0xAF,0xBC,0xC2,
  0x40E,0x444,0x504,0x57E}
 BUSY_INJECT.stats={enemies=0,shots=0,meteor=0}
 function BUSY_INJECT.reset()ticks=0;templates={};origin=room();BUSY_INJECT.stats={enemies=0,shots=0,meteor=0}end
 emu.addMemoryCallback(function()
  ticks=ticks+1
  if ticks<=20 or room()~=origin or r(0x736)~=0x0B or r(0x726)~=0 then return end
  for k=0,5 do
   local code=r(0xA1+k)
   local hidden=PERF_EXCEPTIONS and PERF_EXCEPTIONS[r(0x707)..':'..code]
   if r(0xB6+k)==1 and code>2 and code~=0x13 and not hidden and not templates[code] then
    local t={};for _,a in ipairs(fields)do t[a]=r(a+k)end;templates[code]=t
   end
  end
  local types={};for code in pairs(templates)do types[#types+1]=code end;table.sort(types)
  if #types>0 then
   local scroll=r(0x72A)*256+r(0x72C)
   for k=0,5 do
    if r(0xB6+k)~=1 then
     local t=templates[types[(k%#types)+1]]
     for _,a in ipairs(fields)do w(a+k,t[a])end
     local x=scroll+64+k*24
     w(0x4E+k,x%256);w(0x3C+k,x//256);w(0xB6+k,1);w(0xC2+k,127)
    end
   end
  end
  local n=0;for k=0,5 do if r(0xB6+k)==1 then n=n+1 end end
  BUSY_INJECT.stats.enemies=math.max(BUSY_INJECT.stats.enemies,n)
  -- METEOR is side-view combat only, never a town NPC state.
  if r(0x707)~=1 and r(0x707)~=2 then w(0x76F,r(0x76F)|0x10)end
 end,emu.callbackType.exec,0xD4FE)
 -- Refill the existing five record pool from a real emitted projectile.
 -- This is an upper-envelope stress fixture: bypasses the queued-shot governor,
 -- not a claim that six enemies plus five shots is normally attainable.
 emu.addMemoryCallback(function()
  if ticks<=20 or room()~=origin or r(0x736)~=0x0B then return end
  local source=nil
  for k=0,1 do if r(0x8D+k)>0 and r(0x8D+k)<128 then source=k;break end end
  if not source then return end
  local s=source
  local fieldsN={0x8D,0x36,0x5A,0x48,0x7D,0x6D,0x26,0x5CA,0x3E3,0x5FC}
  local t={};for j,a in ipairs(fieldsN)do t[j]=r(a+s)end
  for k=0,1 do if r(0x8D+k)==0 then
   for j,a in ipairs(fieldsN)do w(a+k,t[j])end;w(0x5FC+k,63)
  end end
  for i,b in ipairs({0x6400,0x6410,0x6420})do if r(b)==0 then
   for j=1,10 do w(b+j-1,t[j])end
   local x=t[4]*256+t[3]+i*8
   w(b+2,x%256);w(b+3,x//256);w(b+9,63);w(b+10,({0x3C,0x44,0x48})[i])
  end end
  w(0x645C,1)
  local n=0
  for k=0,1 do if r(0x8D+k)>0 and r(0x8D+k)<128 then n=n+1 end end
  for _,b in ipairs({0x6400,0x6410,0x6420})do if r(b)>0 and r(b)<128 then n=n+1 end end
  BUSY_INJECT.stats.shots=math.max(BUSY_INJECT.stats.shots,n)
 end,emu.callbackType.exec,0xD50D)
 emu.addMemoryCallback(function()
  local s=emu.getState();local k=s['cpu.x']
  if k<=1 and (r(0x5FC+k)&0xC0)==0xC0 then BUSY_INJECT.stats.meteor=BUSY_INJECT.stats.meteor+1 end
 end,emu.callbackType.exec,LABELS.BarbaVolleyPlaced)
end
