"""Native-phase snapshot fixtures; no claim of live replication or particle rewind."""
from pathlib import Path
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
PATH=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice_scenario_hazards.lua'
SETUP=r'''
NEXT=0;TIMERS={};CALLS={};ACTORS={};OBJECTS={};PAUSED=false;MISSING=nil;FAIL_PAUSE=false
function object(n)
 NEXT=NEXT+1;local a={name=n,id=NEXT,alive=true}
 function a:GetAddress()return self.id end
 function a:GetFullName()return 'Object '..self.name end
 function a:IsActorBeingDestroyed()return not self.alive end
 function a:HasAuthority()return self.authority~=false end
 function a:GetLevel()return self.level or LEVEL end
 function a:GetOwner()return self.owner end
 function a:GetClass()return self.class end
 function a:FlushNetDormancy()table.insert(CALLS,'flush')end
 function a:ForceNetUpdate()table.insert(CALLS,'net')end
 OBJECTS[n]=a;return a
end
function valid(a)return type(a)=='table'and a.alive==true end
function array(a)a=a or {};function a:GetArrayNum()return #self end;return a end
WORLD=object('world');LEVEL=object('level');LEVEL.OwningWorld=WORLD;PERSISTENT=object('persistent');PERSISTENT.OwningWorld=WORLD
WORLD.PersistentLevel=PERSISTENT;PC=object('pc');GM=object('gm');GS=object('gs');WORLD.NetDriver=object('driver');GS.CurrentMatchPhase=5
PC.Player=object('localPlayer');PC.Player.PlayerController=PC
function PC:IsLocalController()return true end
function PC:IsInPracticeGameMode()return true end
LIB=object('lib');STREAM=object('stream')
function STREAM:IsLevelLoaded()return true end
function STREAM:IsLevelVisible()return true end
function STREAM:IsStreamingStatePending()return self.pending==true end
function STREAM:GetLoadedLevel()return LEVEL end
function selectMap(n,category)
 GS.CurrentTerrainData=object('/Game/Prometheus/DataAssets/GameTerrainData/'..(category or 'CompetitiveTerrains')..'/'..n..'.'..n)
 GS.CurrentTerrainData.StreamingId=n
end
selectMap('GTD_Lab')
local root='/Game/Prometheus/Maps/GameMap/LevelActors/'
function makeActor(n,scan)
 local a=object(n);a.class=object(root..n..'.'..n..'_C');a.scan=scan or n..'_C'
 a.Enabled=true;a.CurrentLifeTime=0;a.ServerRechargeTimeRemaining=0
 a.RechargeTime=20;a.TimeBeforeExplode=.5;a.GateRechargeTime=10;a.Cooldown=4
 a.RechargeTimerHandle=0;a.ExplodeAfterDelayTimerHandle=0;a.RechargeTimeHandler=0
 a.ModifiedActors=array();a.OnCooldown=false;a.UseCooldownVFX=true;a.IsActivating=false;a.ActivationDelay=2;a.WaterBlasterDuration=3
 a.DelayedActivationTimer=0;a.TeamColorTimer=0;a.WarningTme=1;a.KnockBackTime=.1
 a.CurrentActivationDuration=3;a.WaterJetWarningHandle=0;a.WaterJetDurationHandle=0;a.IgnoredCores=array()
 function a:OnRep_Enabled()
  table.insert(CALLS,'enabled:'..tostring(self.Enabled));self.collision=self.Enabled
  if not self.Enabled then self.CurrentLifeTime=self.RechargeTime or self.GateRechargeTime end
  if ON_NOTIFY then ON_NOTIFY(self)end
 end
 function a:OnRep_ServerRechargeTimeRemaining()self.CurrentLifeTime=self.ServerRechargeTimeRemaining;self.display=self.CurrentLifeTime;table.insert(CALLS,'countdown:'..self.display)end
 function a:OnRep_OnCooldown()table.insert(CALLS,'cooldown:'..tostring(self.OnCooldown))end
 function a:OnRep_IsActivating()end
 ACTORS[#ACTORS+1]=a;return a
end
A=makeActor('GTV_UnstableAnomaly_AtlasLab','GTV_UnstableAnomaly_C')
function timer(a,n)for _,t in pairs(TIMERS)do if t.exists and t.a==a and t.n==n then return t end end end
function add(a,n,r,paused,rate)
 NEXT=NEXT+1;TIMERS[NEXT]={exists=true,a=a,n=n,remaining=r,paused=paused or false,rate=rate or r};return NEXT
end
function popAtlas(r)A.Enabled=false;A.CurrentLifeTime=r;A.ServerRechargeTimeRemaining=r;A.RechargeTimerHandle=add(A,'ExplodeEventHandler',r)end
function advance(s)if PAUSED then return end;for _,t in pairs(TIMERS)do if t.exists and not t.paused then t.remaining=t.remaining-s end end end
function invoke(p,lib,a,b,...)
 local n=p:match(':([^:]+)$')
 if n=='GetStreamingLevel'then return STREAM end
 if n=='IsGamePaused'then return PAUSED end
 if n=='MarkPropertyDirtyFromRepIndex'then local name=select(1,...);assert(type(name)=='table'and name.isFName);table.insert(CALLS,'dirty:'..b..':'..name.value);return end
 if n=='K2_InvalidateTimerHandle'then
  assert(type(a)=='table','Out parameter requires a table')
  if FAIL_PREPARE then error('temporary handle preparation failed')end
  return {Handle=0}
 end
 if n=='K2_IsValidTimerHandle'then return type(a)=='table'and a.Handle~=0 or type(a)~='table'and a~=0 end
 local t=timer(a,b)
 if n=='K2_TimerExists'then return t~=nil end
 if n=='K2_TimerExistsHandle'then return TIMERS[b]~=nil and TIMERS[b].exists end
 if n=='K2_GetTimerRemainingTime'then return assert(t).remaining end
 if n=='K2_GetTimerRemainingTimeHandle'then return assert(TIMERS[b]).remaining end
 if n=='K2_IsTimerPaused'then return t and t.paused or false end
 if n=='K2_IsTimerActive'then return t and not t.paused or false end
 if n=='K2_ClearTimer'then if t then t.exists=false end;table.insert(CALLS,'clear:'..b);return end
 if n=='K2_SetTimer'then
  if FAIL_SET then error('timer setup failed')end
  local rate,loop,delay=...;if t then t.exists=false end;table.insert(CALLS,'set:'..b)
  local handle=add(a,b,rate+delay,false,rate)
  if FAIL_SET_AFTER_ONCE then FAIL_SET_AFTER_ONCE=false;error('timer setup failed after dispatch')end
  return handle
 end
 if n=='K2_PauseTimer'then assert(t).paused=true;table.insert(CALLS,'pause:'..b);if FAIL_PAUSE then error('pause failed after dispatch')end;return end
 if n=='K2_UnPauseTimer'then if FAIL_RESUME then error('resume failed')end;assert(t).paused=false;table.insert(CALLS,'resume:'..b);return end
 error('unknown API '..p)
end
function deps()
 return {context=function()assert(not FAIL_CONTEXT,'active context unavailable');return WORLD,PC,GM,GS end,valid=valid,
  findObject=function(p)
   if p==MISSING then return nil end
   if p:find('/Script/',1,true)==1 and p:find(':',1,true)then return {alive=true,path=p}end
   return OBJECTS[p]or LIB
  end,
  findAll=function(n,w,path)
    assert(w==WORLD and path==root..n:sub(1,-3)..'.'..n)
    local a={};for _,v in ipairs(ACTORS)do if v.scan==n then a[#a+1]=v end end;return a
  end,
  invoke=function(fn,...)return invoke(assert(fn.path),...)end,
  name=function(s)return {isFName=true,value=s}end,
  drumPhase=function(mode,a,r,p)
   assert(not DRUM_UNAVAILABLE,'Drum phase restoration is unavailable')
   assert(not MULTIPLAYER or r==0 and not a.OnCooldown,'Drum cooldown rewind is not available in multiplayer')
   if mode=='restore'then table.insert(CALLS,'drum:'..r);a.effectRemaining=r;a.effectPaused=p end
   return true
  end}
end
function fails(fn,s)local ok,e=pcall(fn);assert(not ok and tostring(e):find(s,1,true),tostring(e))end
function night()
 ACTORS={};selectMap('GTD_NightMarket');A=makeActor('GTV_TemporarySplitGateSpeedZone');A.RechargeTime=nil
end
function inky()
 ACTORS={};selectMap('GTD_SummerSplash');A=makeActor('GTV_ActivationPad');B=makeActor('GTV_SummerSplashBlast');B.Enabled=false
 add(B,'OnKnockBackTimer',.04,false,.1)
end
'''
CASES={
 'empty hazard inventories skip all timer APIs and keep pause and streaming checks':r'''
   for _,map in ipairs({'GTD_AhtenCity','GTD_DigitalWorld'})do
     ACTORS={};selectMap(map);local d=deps();local lookup=d.findObject
     d.findObject=function(path)
       assert(not path:find('Timer',1,true)and not path:find('NetPushModelHelpers',1,true),path)
       return lookup(path)
     end
     m=module.new(d);s=m:capture();m:validate(s);PAUSED=false
     fails(function()m:restore(s,true)end,'Pause the restored setup')
     PAUSED=true;m:restore(s,true);m:start(s);assert(#CALLS==0)
     STREAM.pending=true;fails(function()m:restore(s,true)end,'finish loading');STREAM.pending=false
   end
 ''',
 'detached Atlas countdown snapshot':"popAtlas(7);s=m:capture();assert(s.requiresStart);A.CurrentLifeTime=1;advance(2);assert(s.actors[1].state.timers[1].remaining==7)",
 'Atlas phase restores and stays held':"popAtlas(7);s=m:capture();A.Enabled=true;TIMERS[A.RechargeTimerHandle].exists=false;PAUSED=true;m:restore(s,true);assert(not A.Enabled and A.display==7 and timer(A,'ExplodeEventHandler').paused);advance(100);m:start(s);PAUSED=false;advance(2);assert(timer(A,'ExplodeEventHandler').remaining==5)",
 'enabled Atlas cancels attempt cooldown and invalidates handle':"s=m:capture();popAtlas(6);PAUSED=true;m:restore(s,true);assert(A.Enabled and A.RechargeTimerHandle.Handle==0 and A.ExplodeAfterDelayTimerHandle.Handle==0 and not timer(A,'ExplodeEventHandler'))",
 'out struct preparation failure occurs before any arena mutation':"popAtlas(7);s=m:capture();PAUSED=true;FAIL_PREPARE=true;fails(function()m:restore(s,true)end,'temporary handle');assert(#CALLS==0 and timer(A,'ExplodeEventHandler').remaining==7)",
 'notification failure recovers original disabled anomaly and recharge':"s=m:capture();popAtlas(6);PAUSED=true;ON_NOTIFY=function()ON_NOTIFY=nil;error('cosmetic notification failed')end;fails(function()m:restore(s,true)end,'cosmetic notification');assert(not A.Enabled and timer(A,'ExplodeEventHandler').remaining==6 and not timer(A,'ExplodeEventHandler').paused);assert(m:stop())",
 'same world cancellation recovers without active action context':"s=m:capture();popAtlas(6);PAUSED=true;ON_NOTIFY=function()ON_NOTIFY=nil;FAIL_CONTEXT=true end;fails(function()m:restore(s,true)end,'active context unavailable');assert(not A.Enabled and A.display==6 and timer(A,'ExplodeEventHandler').remaining==6 and not timer(A,'ExplodeEventHandler').paused);assert(m:stop())",
 'phase exit during notification recovers original countdown':"s=m:capture();popAtlas(6);PAUSED=true;ON_NOTIFY=function()ON_NOTIFY=nil;GS.CurrentMatchPhase=7;error('phase exit')end;fails(function()m:restore(s,true)end,'phase exit');assert(not A.Enabled and A.display==6 and timer(A,'ExplodeEventHandler').remaining==6);assert(m:stop())",
 'pending recovery can finish after phase exit with context unavailable':"popAtlas(7);s=m:capture();PAUSED=true;FAIL_SET=true;fails(function()m:restore(s,true)end,'recovery pending');GS.CurrentMatchPhase=7;FAIL_CONTEXT=true;FAIL_SET=false;assert(m:stop());assert(not A.Enabled and timer(A,'ExplodeEventHandler').remaining==7 and not timer(A,'ExplodeEventHandler').paused)",
 'pending recovery cannot write through replaced local player controller':"s=m:capture();popAtlas(6);PAUSED=true;ON_NOTIFY=function()ON_NOTIFY=nil;PC.Player.PlayerController=object('replacement');error('controller replaced')end;fails(function()m:restore(s,true)end,'recovery pending');local n=#CALLS;assert(not m:stop());assert(#CALLS==n and not timer(A,'ExplodeEventHandler'))",
 'pending recovery cannot write through replaced driver':"s=m:capture();popAtlas(6);PAUSED=true;ON_NOTIFY=function()ON_NOTIFY=nil;WORLD.NetDriver=object('replacementDriver');error('driver replaced')end;fails(function()m:restore(s,true)end,'recovery pending');local n=#CALLS;assert(not m:stop());assert(#CALLS==n and not timer(A,'ExplodeEventHandler'))",
 'recovery ownership change during notification blocks trailing field writes':"s=m:capture();popAtlas(6);PAUSED=true;local calls=0;ON_NOTIFY=function()calls=calls+1;if calls==1 then error('initial notification failed')end;PC.Player.PlayerController=object('replacement');A.CurrentLifeTime=123;A.ServerRechargeTimeRemaining=123 end;fails(function()m:restore(s,true)end,'recovery pending');assert(A.CurrentLifeTime==123 and A.ServerRechargeTimeRemaining==123);local n=#CALLS;assert(not m:stop());assert(#CALLS==n)",
 'destroyed original world retires pending recovery without native writes':"popAtlas(7);s=m:capture();PAUSED=true;FAIL_SET=true;fails(function()m:restore(s,true)end,'recovery pending');WORLD.alive=false;local n=#CALLS;assert(m:stop()and m:stop());assert(#CALLS==n)",
 'replaced original world retires pending recovery without replacement writes':"popAtlas(7);s=m:capture();PAUSED=true;FAIL_SET=true;fails(function()m:restore(s,true)end,'recovery pending');WORLD=object('world');local n=#CALLS;assert(m:stop());assert(#CALLS==n)",
 'timer dispatch failure recovers original phase before returning error':"popAtlas(7);s=m:capture();advance(2);A.CurrentLifeTime=5;A.ServerRechargeTimeRemaining=5;PAUSED=true;FAIL_SET_AFTER_ONCE=true;fails(function()m:restore(s,true)end,'after dispatch');assert(not A.Enabled and A.display==5 and timer(A,'ExplodeEventHandler').remaining==5 and not timer(A,'ExplodeEventHandler').paused)",
 'recovery failure retains retry receipt until timer binding recovers':"popAtlas(7);s=m:capture();PAUSED=true;FAIL_SET=true;fails(function()m:restore(s,true)end,'recovery pending');assert(not m:stop());FAIL_SET=false;assert(m:stop());assert(not A.Enabled and timer(A,'ExplodeEventHandler').remaining==7 and not timer(A,'ExplodeEventHandler').paused)",
 'repeated cosmetic cleanup preserves advancing repaired clock':"s=m:capture();popAtlas(6);PAUSED=true;ON_NOTIFY=function()error('persistent cosmetic failure')end;fails(function()m:restore(s,true)end,'recovery pending');local t=timer(A,'ExplodeEventHandler');PAUSED=false;advance(2);assert(not m:stop());assert(timer(A,'ExplodeEventHandler')==t and t.remaining==4 and A.display==4);advance(1);ON_NOTIFY=nil;assert(m:stop());assert(timer(A,'ExplodeEventHandler')==t and t.remaining==3 and A.display==3)",
 'late cosmetic cleanup never resurrects an expired repaired phase':"s=m:capture();popAtlas(1);PAUSED=true;ON_NOTIFY=function()error('persistent cosmetic failure')end;fails(function()m:restore(s,true)end,'recovery pending');PAUSED=false;timer(A,'ExplodeEventHandler').exists=false;A.Enabled=true;A.CurrentLifeTime=0;A.ServerRechargeTimeRemaining=0;ON_NOTIFY=nil;assert(m:stop());assert(A.Enabled and not timer(A,'ExplodeEventHandler')and A.display==0)",
 'failed dormancy flush cannot defer gameplay fields past clock expiration':"s=m:capture();popAtlas(1);PAUSED=true;local n=0;function A:FlushNetDormancy()n=n+1;if n<=2 then error('flush failed')end end;fails(function()m:restore(s,true)end,'recovery pending');assert(not A.Enabled and timer(A,'ExplodeEventHandler').remaining==1);PAUSED=false;timer(A,'ExplodeEventHandler').exists=false;A.Enabled=true;A.CurrentLifeTime=0;A.ServerRechargeTimeRemaining=0;assert(m:stop());assert(A.Enabled and not timer(A,'ExplodeEventHandler')and A.display==0)",
 'completed recovery actors are not replayed for another actor failure':"B=makeActor('GTV_UnstableAnomaly_RGM','GTV_UnstableAnomaly_C');s=m:capture();popAtlas(6);PAUSED=true;local aNotifications=0;ON_NOTIFY=function(a)if a==B then error('second actor cosmetics')end;aNotifications=aNotifications+1 end;fails(function()m:restore(s,true)end,'recovery pending');local n=aNotifications;local t=timer(A,'ExplodeEventHandler');PAUSED=false;advance(2);assert(not m:stop());assert(aNotifications==n and timer(A,'ExplodeEventHandler')==t and t.remaining==4);ON_NOTIFY=nil;assert(m:stop());assert(timer(A,'ExplodeEventHandler')==t and t.remaining==4)",
 'later failed clock cleanup never recreates earlier repaired clock':"night();A.Enabled=false;A.RechargeTimeHandler=add(A,'ResetSpeedGate',4);add(A,'Set RTPC',3);s=m:capture();advance(1);local d=deps();local original=d.invoke;local broken=true;d.invoke=function(fn,lib,a,b,...)if broken and fn.path:find(':K2_SetTimer',1,true)and b=='Set RTPC'then error('second timer unavailable')end;return original(fn,lib,a,b,...)end;m=module.new(d);PAUSED=true;fails(function()m:restore(s,true)end,'recovery pending');local t=timer(A,'ResetSpeedGate');assert(t.remaining==3);PAUSED=false;advance(1);broken=false;assert(m:stop());assert(timer(A,'ResetSpeedGate')==t and t.remaining==2 and timer(A,'Set RTPC').remaining==2)",
 'later actor failure rolls back earlier actors too':"s=m:capture();B=makeActor('GTV_UnstableAnomaly_RGM','GTV_UnstableAnomaly_C');s=m:capture();popAtlas(4);PAUSED=true;ON_NOTIFY=function(a)if a==B then ON_NOTIFY=nil;error('later actor failed')end end;fails(function()m:restore(s,true)end,'later actor');assert(not A.Enabled and timer(A,'ExplodeEventHandler').remaining==4 and B.Enabled)",
 'failed retry of held phase retains previous pause ownership for cleanup':"popAtlas(7);s=m:capture();PAUSED=true;m:restore(s,true);ON_NOTIFY=function()ON_NOTIFY=nil;error('held retry failed')end;fails(function()m:restore(s,true)end,'held retry');assert(timer(A,'ExplodeEventHandler').paused);assert(m:stop());assert(not timer(A,'ExplodeEventHandler').paused)",
 'restore requires global pause before writes':"s=m:capture();fails(function()m:restore(s,true)end,'Pause the restored');assert(#CALLS==0)",
 'start requires global pause':"popAtlas(7);s=m:capture();PAUSED=true;m:restore(s,true);PAUSED=false;fails(function()m:start(s)end,'Pause the restored');assert(timer(A,'ExplodeEventHandler').paused)",
 'original paused phase stays paused':"popAtlas(7);timer(A,'ExplodeEventHandler').paused=true;s=m:capture();assert(not s.requiresStart);PAUSED=true;m:restore(s,true);m:start(s);assert(timer(A,'ExplodeEventHandler').paused)",
 'Atlas live pull refused at capture':"A.ModifiedActors=array({PC});fails(function()m:capture()end,'black hole');assert(#CALLS==0)",
 'Atlas live pull refused at retry':"s=m:capture();A.ModifiedActors=array({PC});PAUSED=true;fails(function()m:restore(s,true)end,'black hole');assert(#CALLS==0)",
 'Atlas pending explosion refused':"A.ExplodeAfterDelayTimerHandle=add(A,'DoExplodeAuthority',.2);fails(function()m:capture()end,'explosion');assert(#CALLS==0)",
 'night both timers preserve independent remaining':"night();A.Enabled=false;A.RechargeTimeHandler=add(A,'ResetSpeedGate',4);add(A,'Set RTPC',3);s=m:capture();PAUSED=true;m:restore(s,true);assert(timer(A,'ResetSpeedGate').remaining==4 and timer(A,'Set RTPC').remaining==3);m:start(s);assert(not timer(A,'Set RTPC').paused)",
 'night pending overlap refused':"night();add(A,'WaitToCollectOverlappers',.01);fails(function()m:capture()end,'activation');assert(#CALLS==0)",
 'night late cooldown has no RTPC timer':"night();A.Enabled=false;A.RechargeTimeHandler=add(A,'ResetSpeedGate',.5);s=m:capture();PAUSED=true;m:restore(s,true);assert(A.display==.5 and not timer(A,'Set RTPC'))",
 'ready Taiko validates persistent placement':"ACTORS={};selectMap('GTD_Drums');A=makeActor('Terrain_Map_Drum');A.level=PERSISTENT;s=m:capture();PAUSED=true;m:restore(s,true);assert(not A.OnCooldown)",
 'Taiko saved cooldown restores phase rather than restarting full duration':"ACTORS={};selectMap('GTD_Drums');A=makeActor('Terrain_Map_Drum');A.level=PERSISTENT;A.OnCooldown=true;add(A,'DrumCooldownFinished',1);s=m:capture();timer(A,'DrumCooldownFinished').remaining=.25;PAUSED=true;m:restore(s,true);assert(A.OnCooldown and A.effectRemaining==1 and timer(A,'DrumCooldownFinished').remaining==1);m:start(s);assert(not timer(A,'DrumCooldownFinished').paused)",
 'Taiko ready snapshot cleans later cooldown':"ACTORS={};selectMap('GTD_Drums');A=makeActor('Terrain_Map_Drum');A.level=PERSISTENT;s=m:capture();A.OnCooldown=true;add(A,'DrumCooldownFinished',1);PAUSED=true;m:restore(s,true);assert(not A.OnCooldown and A.effectRemaining==0 and not timer(A,'DrumCooldownFinished'))",
 'Taiko unsupported multiplayer current cooldown rejected before mutation':"ACTORS={};selectMap('GTD_Drums');A=makeActor('Terrain_Map_Drum');A.level=PERSISTENT;s=m:capture();MULTIPLAYER=true;A.OnCooldown=true;add(A,'DrumCooldownFinished',1);PAUSED=true;fails(function()m:restore(s,true)end,'not available in multiplayer');assert(#CALLS==0)",
 'Taiko unsupported multiplayer saved cooldown rejected before mutation':"ACTORS={};selectMap('GTD_Drums');A=makeActor('Terrain_Map_Drum');A.level=PERSISTENT;A.OnCooldown=true;add(A,'DrumCooldownFinished',1);s=m:capture();MULTIPLAYER=true;timer(A,'DrumCooldownFinished').exists=false;A.OnCooldown=false;PAUSED=true;fails(function()m:restore(s,true)end,'not available in multiplayer');assert(#CALLS==0)",
 'Taiko missing phase owner rejects before timer mutation':"ACTORS={};selectMap('GTD_Drums');A=makeActor('Terrain_Map_Drum');A.level=PERSISTENT;s=m:capture();DRUM_UNAVAILABLE=true;PAUSED=true;fails(function()m:restore(s,true)end,'restoration is unavailable');assert(#CALLS==0)",
 'inactive Inky preserves recurring timer offset':"inky();s=m:capture();PAUSED=true;m:restore(s,true);assert(math.abs(timer(B,'OnKnockBackTimer').remaining-.04)<1e-8);m:start(s);assert(not timer(B,'OnKnockBackTimer').paused and not B.Enabled)",
 'Inky active jet refused':"inky();B.Enabled=true;B.WaterJetDurationHandle=add(B,'DisableAfterDuration',1);fails(function()m:capture()end,'water cannons')",
 'Inky warning refused':"inky();B.WaterJetWarningHandle=add(B,'FireAfterWarning',.5);fails(function()m:capture()end,'water cannons')",
 'Inky Core binding refused':"inky();B.IgnoredCores=array({PC});fails(function()m:capture()end,'water cannons')",
 'Inky inactive cannon permits saved pad cooldown':"inky();A.Enabled=false;A.OnCooldown=true;A.RechargeTimeHandler=add(A,'CooldownEnded',1);s=m:capture();PAUSED=true;m:restore(s,true);assert(A.OnCooldown and A.display==1 and timer(A,'CooldownEnded').remaining==1 and not B.Enabled)",
 'Inky ready pad snapshot cancels attempt cooldown without replaying cannon':"inky();s=m:capture();A.Enabled=false;A.OnCooldown=true;A.RechargeTimeHandler=add(A,'CooldownEnded',1);PAUSED=true;m:restore(s,true);assert(A.Enabled and not A.OnCooldown and A.display==0 and not timer(A,'CooldownEnded')and not B.Enabled)",
 'Inky pad activation delay remains unsupported':"inky();A.IsActivating=true;A.DelayedActivationTimer=add(A,'ActivationDelayEnded',1);fails(function()m:capture()end,'pad activation');assert(#CALLS==0)",
 'unknown arena refused':"selectMap('GTD_Unknown');fails(function()m:capture()end,'not supported');assert(#CALLS==0)",
 **{f'{name} preserves current hazards while retrying the drill': f"selectMap('{name}','{category}');" + r"""
     assert(module.keepsLive(GS.CurrentTerrainData.name))
     s=m:capture();assert(s.keepsLive and #s.actors==0 and not s.requiresStart)
     PAUSED=true;FAIL_PREPARE=true;assert(m:validate(s) and m:restore(s,true) and m:start(s) and m:stop())
     assert(#CALLS==0)
 """ for category,names in [
    ('CompetitiveTerrains',['GTD_Obscura','GTD_OniVillage','GTD_ClarionCorpProjectObscura','GTD_ClarionCorpProjectExpanse',
       'GTD_ClarionCorpProjectXeno','GTD_ClarionCorpProjectThunderstruck','GTD_ClarionCorpProjectMaelstrom']),
    ('RGMTerrains',['GTD_AboutFaceXL','GTD_FlippedXL'])] for name in names},
 'keep live requires the reviewed map package':"selectMap('GTD_Obscura','RGMTerrains');fails(function()m:capture()end,'not supported');assert(#CALLS==0)",
 'keep live requires completed streaming':"selectMap('GTD_Obscura');STREAM.pending=true;fails(function()m:capture()end,'finish loading');assert(#CALLS==0)",
 'keep live cannot cross a terrain change':"selectMap('GTD_Obscura');s=m:capture();selectMap('GTD_OniVillage');PAUSED=true;fails(function()m:restore(s,true)end,'session changed');assert(#CALLS==0)",
 'keep live cannot replace a supported phase':"s=m:capture();assert(not s.keepsLive);s.keepsLive=true;PAUSED=true;fails(function()m:restore(s,true)end,'hazard mode changed');assert(#CALLS==0)",
 'supported map with lost actors cannot fall back to keeping hazards live':"s=m:capture();ACTORS={};PAUSED=true;fails(function()m:restore(s,true)end,'hazards are not ready');assert(#CALLS==0)",
 'Ahten has empty hazard inventory':"selectMap('GTD_AhtenCity');s=m:capture();assert(#s.actors==0 and not s.requiresStart);PAUSED=true;m:restore(s,true);assert(#CALLS==0)",
 'DigitalWorld pit has no mutable gameplay phase':"ACTORS={};selectMap('GTD_DigitalWorld');s=m:capture();assert(#s.actors==0 and not s.requiresStart);PAUSED=true;m:restore(s,true);assert(#CALLS==0)",
 'Back to Back restores independent anomaly phases':"ACTORS={};selectMap('GTD_BackToBackXL','RGMTerrains');A=makeActor('GTV_UnstableAnomaly_RGM','GTV_UnstableAnomaly_C');B=makeActor('GTV_UnstableAnomaly_RGM','GTV_UnstableAnomaly_C');popAtlas(6);s=m:capture();assert(#s.actors==2);PAUSED=true;m:restore(s,true);assert(not A.Enabled and B.Enabled and A.display==6)",
 'Corner Pocket reuses grounded speed gate phase':"night();selectMap('GTD_CornerGoalXL','RGMTerrains');A.Enabled=false;A.RechargeTimeHandler=add(A,'ResetSpeedGate',2);s=m:capture();PAUSED=true;m:restore(s,true);assert(A.display==2)",
 'Demon Dais linked sonic buffers are not Atlas recharge':"ACTORS={};selectMap('GTD_MusicStage');A=makeActor('GTV_UnstableAnomaly_Child_SonicBuffer','GTV_UnstableAnomaly_C');A.Enabled=false;fails(function()m:capture()end,'not supported');assert(#CALLS==0)",
 'foreign level refused':"A.level=PERSISTENT;fails(function()m:capture()end,'selected terrain');assert(#CALLS==0)",
 'pending streaming refused':"STREAM.pending=true;fails(function()m:capture()end,'finish loading');assert(#CALLS==0)",
 'all functions preflight before any writes':"popAtlas(7);s=m:capture();MISSING='/Script/Engine.KismetSystemLibrary:K2_InvalidateTimerHandle';PAUSED=true;fails(function()m:restore(s,true)end,'API unavailable');assert(#CALLS==0)",
 'missing callback refused before writes':"s=m:capture();MISSING='/Game/Prometheus/Maps/GameMap/LevelActors/GTV_UnstableAnomaly.GTV_UnstableAnomaly_C:DoExplodeAuthority';PAUSED=true;fails(function()m:restore(s,true)end,'callback unavailable');assert(#CALLS==0)",
 'configuration drift refused':"s=m:capture();A.RechargeTime=30;PAUSED=true;fails(function()m:restore(s,true)end,'configuration changed');assert(#CALLS==0)",
 'timer handle wrong callback refused':"popAtlas(7);A.RechargeTimerHandle=0;fails(function()m:capture()end,'timer owner');assert(#CALLS==0)",
 'guest refused':"PC.authority=false;fails(function()m:capture()end,'active Practice host');assert(#CALLS==0)",
 'world travel with local controller replacement stops writes':"popAtlas(7);s=m:capture();PAUSED=true;ON_NOTIFY=function()WORLD=object('new');PC.Player.PlayerController=object('newPC')end;fails(function()m:restore(s,true)end,'active Practice host');assert(not table.concat(CALLS,','):find('set:',1,true))",
 'stop releases only owned pause':"popAtlas(7);s=m:capture();PAUSED=true;m:restore(s,true);m:stop();assert(not timer(A,'ExplodeEventHandler').paused)",
 'phase exit cleanup bypasses unavailable active context':"popAtlas(7);s=m:capture();PAUSED=true;m:restore(s,true);GS.CurrentMatchPhase=7;FAIL_CONTEXT=true;assert(m:stop());assert(not timer(A,'ExplodeEventHandler').paused)",
 'failed cleanup preserves receipt for retry':"popAtlas(7);s=m:capture();PAUSED=true;m:restore(s,true);FAIL_RESUME=true;assert(not m:stop());assert(timer(A,'ExplodeEventHandler').paused);FAIL_RESUME=false;assert(m:stop());assert(not timer(A,'ExplodeEventHandler').paused)",
 'controller replacement blocks detached cleanup':"popAtlas(7);s=m:capture();PAUSED=true;m:restore(s,true);PC.Player.PlayerController=object('replacement');local before=#CALLS;assert(not m:stop());assert(#CALLS==before and timer(A,'ExplodeEventHandler').paused)",
 'destroyed world retires obsolete pause receipts without native writes':"popAtlas(7);s=m:capture();PAUSED=true;m:restore(s,true);WORLD.alive=false;local before=#CALLS;assert(m:stop());assert(m:stop());assert(#CALLS==before)",
 'replaced world at same path retires old receipts without touching replacement':"popAtlas(7);s=m:capture();PAUSED=true;m:restore(s,true);WORLD=object('world');local before=#CALLS;assert(m:stop());assert(#CALLS==before)",
 'uncertain pause retains release receipt':"popAtlas(7);s=m:capture();PAUSED=true;FAIL_PAUSE=true;fails(function()m:restore(s,true)end,'pause failed');FAIL_PAUSE=false;m:stop();assert(not timer(A,'ExplodeEventHandler').paused)",
 'cleanup does not depend on complete arena phase':"popAtlas(7);s=m:capture();PAUSED=true;m:restore(s,true);A.Enabled=true;assert(m:stop());assert(not timer(A,'ExplodeEventHandler').paused)",
 'cleanup never resumes a replaced actor':"popAtlas(7);s=m:capture();PAUSED=true;m:restore(s,true);A.alive=false;local before=#CALLS;local ok=m:stop();assert(not ok and #CALLS==before)",
 'twenty retries preserve countdown phase':"popAtlas(7);s=m:capture();for i=1,20 do PAUSED=true;m:restore(s,true);m:start(s);PAUSED=false;advance(1)end;assert(timer(A,'ExplodeEventHandler').remaining==6)",
}
results=[]
for name,body in CASES.items():
    lua=LuaRuntime(unpack_returned_tuples=True)
    try:
        lua.execute(SETUP);lua.globals().module=lua.execute(PATH.read_text(encoding='utf-8'));lua.execute('m=module.new(deps())');lua.execute(body)
        results.append({'name':name,'passed':True})
    except Exception as error:results.append({'name':name,'passed':False,'error':str(error)})
report={'passed':sum(r['passed']for r in results),'total':len(results),'sourceSha256':hashlib.sha256(PATH.read_bytes()).hexdigest(),'results':results}
print(json.dumps(report,indent=2));raise SystemExit(0 if report['passed']==report['total']else 1)
