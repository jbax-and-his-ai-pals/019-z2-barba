-- Passive perf watcher. PERF_WATCH=0 disables it in emulator_test.py.
-- NMI distributions are measured by busy_rooms; here only sustained starvation fails.
do
 local mem=emu.memType.nesMemory
 local function r(a)return emu.read(a,mem)end
 local name=PERF_NAME or 'scenario'
 local frame,failCount=0,0
 local runs,peaks,failures={},{},{}
 local lastRoom,stable=nil,0
 PERF_ROOM_MAX=0
 function PERF_RESET()runs={};stable=0;PERF_ROOM_MAX=0 end
 local loadState=emu.loadSavestate
 emu.loadSavestate=function(...)PERF_RESET();return loadState(...)end
 local NL=string.char(10)
 local function flush()
  local f=assert(io.open(OUTPUT_DIR..'/'..name..'-perfwatch.txt','w'))
  local keys={};for k in pairs(peaks)do keys[#keys+1]=k end;table.sort(keys)
  for _,k in ipairs(keys)do f:write('INFO '..k..' starvationMax='..peaks[k]..NL)end
  for _,s in ipairs(failures)do f:write('FAIL '..s..NL)end
  f:write('RESULT '..(failCount==0 and 'PASS' or 'FAIL')..' perf watcher'..NL);f:close()
 end
 local function room()return string.format('%d:%d:%d',r(0x707),r(0x706),r(0x561))end
 -- First-eight scanline arbitration, not a mere count of shadow OAM candidates.
 local function sprites()
  local lines,out={},{}
  for o=0,252,4 do
   local y=r(0x6500+o)+1;local x=r(0x6503+o)
   if y<240 then
    local visible=false
    for line=y,math.min(239,y+15)do
     lines[line]=(lines[line] or 0)+1
     if line>=32 and lines[line]<=8 then visible=true end
    end
    if visible then out[#out+1]={x=x,y=y}end
   end
  end
  return out
 end
 local function sample(key,identity,active,x,y,width,height,oam)
  local old=runs[key]
  if not active or x+width<=0 or x>=256 or y+height<=32 or y>=240 then runs[key]=nil;return end
  local drawn=false
  for _,s in ipairs(oam)do
   if s.x+7>=x and s.x<x+width and s.y+15>=y and s.y<y+height then drawn=true;break end
  end
  local n=0
  if not drawn then n=(old and old.id==identity and old.n or 0)+1 end
  runs[key]={id=identity,n=n}
  PERF_ROOM_MAX=math.max(PERF_ROOM_MAX,n)
  local pk=lastRoom..'/'..key;peaks[pk]=math.max(peaks[pk] or 0,n)
  if n==121 then
   failCount=failCount+1
   local msg=string.format('room=%s frame=%d object=%s identity=%s invisible=%d box=%d,%d,%d,%d RAM=$B6/$A1/$2A/$3C/$4E or $8D/$6400 OAM=$6500',lastRoom,frame,key,identity,n,x,y,width,height)
   local slot=tonumber(key:match('^enemy(%d)$'))
   if slot then msg=msg..string.format(' hp=$%02X state=$%02X timer=$%02X condition=$%02X phase=$%02X',r(0xC2+slot),r(0xA8+slot),r(0xAF+slot),r(0x20+slot),r(0x1A+slot))end
   if #failures<30 then
    failures[#failures+1]=msg
    local f=io.open(OUTPUT_DIR..'/'..name..'-perfwatch-'..#failures..'.png','wb')
    if f then f:write(emu.takeScreenshot());f:close()end
   end
   flush()
  end
 end
 emu.addEventCallback(function()
  frame=frame+1
  local rm=room()
  if rm~=lastRoom then lastRoom=rm;stable=0;runs={} end
  local gate=r(0x736)==0x0B and r(0x74C)<2 and r(0x726)==0 and r(0x524)==0
  if not gate then stable=0;runs={};return end
  stable=stable+1
  if stable<=20 then return end
  local scroll=r(0x72A)*256+r(0x72C)
  local oam=sprites()
  for k=0,5 do
   local rule=PERF_EXCEPTIONS and PERF_EXCEPTIONS[r(0x707)..':'..r(0xA1+k)]
   local excluded=rule==true
   if type(rule)=='table' and (rule.region<0 or rule.region==r(0x706)) then
    local timer=r(0xAF+k);excluded=timer<rule.timerMin or timer>rule.timerMax or r(0xC2+k)<rule.minHp
   end
   local ex=r(0x3C+k)*256+r(0x4E+k)-scroll
   -- $1A+k is the vertical screen page (1 = on-screen); page 0 sets $C9|=$F0 in $F27D, skipping draw ($F23F) and collision ($DE54).
   sample('enemy'..k,tostring(r(0xA1+k)),r(0xB6+k)==1 and r(0x1A+k)==1 and not excluded and ex>=0 and ex<256 and r(0x2A+k)>=32 and r(0x2A+k)<240,
    ex-8,r(0x2A+k)-8,32,40,oam)
  end
  for k=0,1 do
   local v=r(0x8D+k)
   sample('native'..k,tostring(v),v>0 and v<128,
    r(0x48+k)*256+r(0x5A+k)-scroll,r(0x36+k),8,16,oam)
  end
  for k,b in ipairs({0x6400,0x6410,0x6420})do
   local v=r(b)
   sample('extra'..k,tostring(v),v>0 and v<128,
    r(b+3)*256+r(b+2)-scroll,r(b+1),8,16,oam)
  end
  if frame%120==0 then flush()end
 end,emu.eventType.endFrame)
 -- Final sample must not be lost when a scenario exits between periodic flushes.
 local exit=emu.exit
 if exit then emu.exit=function(...)flush();return exit(...)end end
 local stop=emu.stop
 if stop then emu.stop=function(...)flush();return stop(...)end end
 flush()
end
