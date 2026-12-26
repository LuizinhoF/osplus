"""Goal snapshot ownership, phase and failure fixtures using the actual Lua adapter.

The fake native timer uses UE 5.1's additive first-delay semantics. These tests
do not claim a live replication or visual result.
"""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_scenario_goals.lua'
SETUP = r'''
NEXT=0;CALLS={};TIMERS={};NEXT_TIMER=0;SUPPORTED=false;FAIL_PAUSE=false;OBJECTS={};FAIL_RESUME=false
function object(name)
 NEXT=NEXT+1;local o={alive=true,id=NEXT,name=name};OBJECTS[#OBJECTS+1]=o
 function o:GetAddress()return self.id end
 function o:GetFullName()return 'Object '..self.name end
 function o:GetFName()local text=self.name;return {ToString=function()return text end}end
 function o:GetLevel()return LEVEL end
 function o:GetOwner()return self.owner end
 function o:GetClass()return self.class end
 function o:IsActorBeingDestroyed()return not self.alive end
 function o:HasAuthority()return self.authority~=false end
 function o:FlushNetDormancy()table.insert(CALLS,'flush')end
 function o:ForceNetUpdate()table.insert(CALLS,'net')end
 return o
end
function valid(o)return type(o)=='table'and o.alive==true end
function vec(x,y,z)return {X=x,Y=y,Z=z}end
function clone(t)local x={};for k,v in pairs(t)do x[k]=v end;return x end
WORLD=object('world');LEVEL=object('level');LEVEL.OwningWorld=WORLD;WORLD.PersistentLevel=LEVEL
STREAM=object('stream');function STREAM:IsLevelLoaded()return true end;function STREAM:IsLevelVisible()return true end
function STREAM:IsStreamingStatePending()return self.pending==true end;function STREAM:GetLoadedLevel()return LEVEL end
PC=object('pc');GM=object('gm');GS=object('gs');DRIVER=object('driver');WORLD.NetDriver=DRIVER
LOCALPLAYER=object('localPlayer');PC.Player=LOCALPLAYER;LOCALPLAYER.PlayerController=PC
GS.CurrentMatchPhase=5;GS.CurrentTerrainData=object('terrain');LIB=object('library')
function PC:IsLocalController()return true end
function PC:IsInPracticeGameMode()return true end
local root='/Game/Prometheus/Blueprints/Gameplay/'
function makeBarrier(name,team,state,class)
 local a=object(name);local stem=class or 'Terrain_Breakout_AhtenCity'
 a.class=object(root..stem..'.'..stem..'_C');a.AssignedTeam=team;a.TerrainBreakoutState=state;a.TimerHandle_DisableAfterDelay=0
 function a:SetTerrainBreakoutState(v)table.insert(CALLS,'barrier:'..v);self.TerrainBreakoutState=v end
 return a
end
function makeGate(name,team)
 local a=object(name);a.owner=GM;a.class=object(root..'Terrain_MovingGoalWall.Terrain_MovingGoalWall_C')
 a.GateTeam=team;a.position=vec(team*100,200,0);a.rotation={Pitch=0,Yaw=0,Roll=0}
 a.InitialLocation=clone(a.position);a.StartingLocation=clone(a.position);a.FinalLocation=vec(a.position.X+600,200,0);a.NextLocation=clone(a.position)
 a.IsCurrentlyOpening=false;a.GameHidden=false;a.CollisionEnabled=true;a.KeepGateVisibleForTutorial=true
 a.OvertimeActive=false;a.ShouldOpenAlongYAxis=false;a.MoveDirection=1;a.DefaultMoveDirection=1
 a.TotalMoveDistance=600;a.OpeningMoveSpeed=300;a.TimeToFullyOpen=2;a.TryOpenGatesCheckLoopTime=.1;a.TryOpenGatesInitialDelayTime=1
 a.TryOpenGatesTimer=0;a.CloseGatesDelayTimer=0
 function a:K2_GetActorLocation()return self.position end
 function a:K2_GetActorRotation()return self.rotation end
 function a:K2_SetActorLocation(p)self.position=clone(p);table.insert(CALLS,'position');return true end
 function a:K2_SetActorRotation(p)self.rotation=clone(p);return true end
 function a:OnRep_IsCurrentlyOpening()self.wrapperCollision=not self.IsCurrentlyOpening;table.insert(CALLS,'rep:movement')end
 function a:OnRep_GameHidden()table.insert(CALLS,'rep:hidden')end
 function a:OnRep_CollisionEnabled()table.insert(CALLS,'rep:collision')end
 return a
end
B1=makeBarrier('barrier1',1,0);B2=makeBarrier('barrier2',2,0);G1=makeGate('gate1',1);G2=makeGate('gate2',2)
BARRIERS={B1,B2};GATES={G1,G2}
function timer(a,name)
 for _,t in pairs(TIMERS)do if t.exists and t.owner==a and t.name==name then return t end end
end
function addTimer(a,name,remaining,paused,rate)
 NEXT_TIMER=NEXT_TIMER+1;local t={exists=true,id=NEXT_TIMER,owner=a,name=name,remaining=remaining,paused=paused or false,rate=rate or .1}
 TIMERS[t.id]=t;return t.id
end
G1.TryOpenGatesTimer=addTimer(G1,'TryStartOpeningGates',.07)
G2.TryOpenGatesTimer=addTimer(G2,'TryStartOpeningGates',.04)
function advance(seconds)
 for _,t in pairs(TIMERS)do if t.exists and not t.paused then t.remaining=t.remaining-seconds end end
end
function invoke(p,lib,a,arg,...)
 if p=='/Script/Engine.GameplayStatics:GetStreamingLevel'then return STREAM end
 if p:find('NetPushModelHelpers',1,true)then local name=select(1,...);assert(type(name)=='table'and name.fname);table.insert(CALLS,'dirty:'..arg..':'..name.fname);return end
 local method=p:match(':([^:]+)$');local t=timer(a,arg)
 if method=='K2_TimerExistsHandle' then t=TIMERS[arg];return t~=nil and t.exists end
 if method=='K2_GetTimerRemainingTimeHandle'then return assert(TIMERS[arg]).remaining end
 if method=='K2_TimerExists'then return t~=nil end
 if method=='K2_IsTimerPaused'then return t and t.paused or false end
 if method=='K2_IsTimerActive'then return t and not t.paused or false end
 if method=='K2_GetTimerRemainingTime'then return assert(t).remaining end
 if method=='K2_ClearTimer'then if t then t.exists=false end;table.insert(CALLS,'clear:'..arg);return end
 if method=='K2_SetTimer'then
  local rate,loop,delay=...;assert(loop);table.insert(CALLS,'set:'..arg);return addTimer(a,arg,rate+delay,false,rate)
 end
 if method=='K2_PauseTimer'then assert(t);t.paused=true;table.insert(CALLS,'pause');if FAIL_PAUSE then error('native pause failed after dispatch')end;return end
 if method=='K2_UnPauseTimer'then assert(t);if FAIL_RESUME==a then error('resume unavailable')end;t.paused=false;table.insert(CALLS,'resume');if ON_RESUME then ON_RESUME(a)end;return end
 error('unknown native function '..method)
end
function deps()
 return {context=function()assert(not CANCELLED,'setup reset cancelled');return WORLD,PC,GM,GS end,valid=valid,findObject=function(p)if p==MISSING then return nil end;for _,o in ipairs(OBJECTS)do if o.name==p then return o end end;return LIB end,
 findAll=function(n,w,path)
   assert(w==WORLD)
   if n=='Terrain_Breakout_Base_C'then
     assert(path==root..'Terrain_Breakout_Base.Terrain_Breakout_Base_C');return BARRIERS
   end
   assert(n=='Terrain_MovingGoalWall_C' and path==root..'Terrain_MovingGoalWall.Terrain_MovingGoalWall_C')
   return GATES
 end,
 invoke=invoke,name=function(s)return {fname=s}end,supportsLinkedFamily=function()return SUPPORTED end}
end
function fails(fn,part)local ok,e=pcall(fn);assert(not ok and tostring(e):find(part,1,true),tostring(e))end
function persistentArena(map,terrain,barrierClass)
 WORLD.name=map;GS.CurrentTerrainData.name='/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/'..terrain..'.'..terrain
 STREAMLEVEL=object('streamedTerrain');STREAMLEVEL.OwningWorld=WORLD
 function STREAM:GetLoadedLevel()return STREAMLEVEL end
 for _,a in ipairs(BARRIERS)do a.class.name='/Game/Prometheus/Blueprints/Gameplay/'..barrierClass..'.'..barrierClass..'_C' end
end
'''

CASES = {
    'retry validates held phase once per gate and keeps replication notifications': r'''
      local d=deps();local contexts,reads=0,0
      local context,invoke=d.context,d.invoke
      d.context=function()contexts=contexts+1;return context()end
      d.invoke=function(path,...)
        if path:find(':K2_GetTimerRemainingTimeHandle',1,true)then reads=reads+1 end
        return invoke(path,...)
      end
      m=module.new(d);s=m:capture();contexts=0
      m:validate(s,'retry');m:restore(s,true);reads=0;m:start(s)
      assert(contexts<=51 and reads==2)
      for _,name in ipairs({'rep:movement','rep:hidden','rep:collision','net','resume'})do
        local count=0
        for _,call in ipairs(CALLS)do if call==name then count=count+1 end end
        assert(count==2,name)
      end
    ''',
    'rapid retries only move changed gates and always restore both timer phases': r'''
      local s=m:capture(true);advance(.02)
      G1.GameHidden=true;G1.CollisionEnabled=false
      m:restore(s,true,true)
      local moved,notified=0,0
      for _,call in ipairs(CALLS)do
        if call=='position'then moved=moved+1 end
        if call=='rep:collision'then notified=notified+1 end
      end
      assert(moved==1 and notified==1 and G1.CollisionEnabled and not G1.GameHidden)
      assert(timer(G2,'TryStartOpeningGates').paused and timer(G2,'TryStartOpeningGates').remaining==.04)
      m:start(s);CALLS={};m:restore(s,true,true)
      assert(not table.concat(CALLS,','):find('position',1,true))
      m:start(s);assert(not timer(G2,'TryStartOpeningGates').paused)
    ''',
    'replication callback cancellation prevents next gate field write': r'''
      s=m:capture();G1.GameHidden=true
      function G1:OnRep_IsCurrentlyOpening()CANCELLED=true end
      fails(function()m:restore(s,true)end,'setup reset cancelled')
      assert(G1.GameHidden and not table.concat(CALLS,','):find('dirty:12:',1,true))
    ''',
    'Atlas Lab final breaks before Start and repeated Retry restore both goals': r'''
      WORLD.name='GameMapAtlasLab';GS.CurrentTerrainData.name='/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/GTD_Lab.GTD_Lab'
      local terrain=object('terrainLevel');terrain.OwningWorld=WORLD
      function STREAM:GetLoadedLevel()return terrain end
      BARRIERS={};GATES={}
      for i=1,4 do
        local team=i<=2 and 1 or 2
        local b=makeBarrier('atlas'..i,team,0,'Terrain_Breakout_Sphere_AtlasLab')
        function b:GetLevel()return terrain end
        BARRIERS[i]=b
        local g=makeGate('atlasGate'..i,team)
        g.DefaultMoveDirection=i%2==0 and -1 or 1
        g.InitialLocation=vec(g.DefaultMoveDirection*225,team==1 and 1437.5 or -1437.5,0)
        GATES[i]=g
      end
      local function open(moving)
        for i,g in ipairs(GATES)do
          BARRIERS[i].TerrainBreakoutState=2
          local t=timer(g,'TryStartOpeningGates');if t then t.exists=false end
          g.IsCurrentlyOpening=moving;g.GameHidden=not moving;g.CollisionEnabled=false
          g.position=vec(900,700,0);g.StartingLocation=clone(g.position)
        end
      end
      local function check(paused)
        for i,g in ipairs(GATES)do
          assert(BARRIERS[i].TerrainBreakoutState==0 and g.position.X==g.InitialLocation.X and g.position.Y==g.InitialLocation.Y)
          assert(not g.IsCurrentlyOpening and g.CollisionEnabled and not g.GameHidden and g.wrapperCollision)
          assert(g.StartingLocation.X==g.InitialLocation.X and g.MoveDirection==g.DefaultMoveDirection)
          local t=assert(timer(g,'TryStartOpeningGates'))
          assert(t.id==g.TryOpenGatesTimer and t.paused==paused and math.abs(t.remaining-1.1)<.00001)
        end
      end
      for _,moving in ipairs({true,false})do
        open(moving);local count=#CALLS;local s=m:capture(true)
        assert(s.resetForRun and not s.keepsLive and s.requiresStart and #CALLS==count)
        m:restore(s,false);check(false)
        for i=1,3 do
          open(i==2);m:restore(s,true,true);check(true);advance(10);m:start(s);check(false)
        end
      end
    ''',
    'Start retires pending barrier disable and gate close without replaying the transition': r'''
      B1.TerrainBreakoutState=1;B1.TimerHandle_DisableAfterDelay=addTimer(B1,'TryDisableAfterDelay',.15)
      G1.CloseGatesDelayTimer=addTimer(G1,'CloseGate',.4)
      G1.MoveDirection=-1;G1.position.X=350
      s=m:capture(true);assert(s.resetForRun and #CALLS==0);m:restore(s,false)
      assert(B1.TerrainBreakoutState==0 and not timer(B1,'TryDisableAfterDelay') and not timer(G1,'CloseGate'))
      assert(G1.position.X==100 and G1.MoveDirection==1 and timer(G2,'TryStartOpeningGates').remaining==.04)
    ''',
    'Start with a broken barrier still validates ownership before any write': r'''
      B1.TerrainBreakoutState=2;s=m:capture(true);assert(s.resetForRun and s.barriers[1].state==0)
      G2.owner=PC;fails(function()m:restore(s,false)end,'changed owner');assert(#CALLS==0)
    ''',
    'a closing gate uses its authored axis and preserves overtime on the next break': r'''
      G1.ShouldOpenAlongYAxis=true;G1.DefaultMoveDirection=-1;G1.OvertimeActive=true
      G1.IsCurrentlyOpening=true;G1.position.Y=120
      local s=m:capture(true);m:restore(s,false)
      assert(G1.position.Y==200 and G1.FinalLocation.Y==-400 and G1.FinalLocation.X==100 and G1.OvertimeActive)
    ''',
    'invalid derived gate destination refused before touching barriers': r'''
      B1.TerrainBreakoutState=2;G1.IsCurrentlyOpening=true;G1.TotalMoveDistance=100000
      fails(function()m:capture(true)end,'gate destination');assert(#CALLS==0 and B1.TerrainBreakoutState==2)
    ''',
    'stable implicit capture still restores barriers and gate timers': r'''
      s=m:capture(true);assert(not s.keepsLive and not s.resetForRun and s.requiresStart)
      B1.TerrainBreakoutState=2;m:restore(s,true);assert(B1.TerrainBreakoutState==0)
      m:start(s);assert(not timer(G1,'TryStartOpeningGates').paused)
    ''',
    'implicit capture cannot detach linked goal and hazard state': r'''
      B1.class.name='/Game/Prometheus/Blueprints/Gameplay/Terrain_Breakout_SummerSplash.Terrain_Breakout_SummerSplash_C'
      SUPPORTED=true;G1.IsCurrentlyOpening=true;fails(function()m:capture(true)end,'stop moving');assert(#CALLS==0)
    ''',
    'detached captured timer phase': "s=m:capture();assert(s.requiresStart);G1.position.X=900;advance(.01);assert(s.gates[1].state.position.X==100 and math.abs(s.gates[1].state.openTimer.remaining-.07)<1e-8)",
    'captured scope cannot alter internal admission': "s=m:capture();s.scope.world='changed';fails(function()m:validate(s)end,'another session');assert(m:capture())",
    'restore stable barrier and replicated gate state': "s=m:capture();B1.TerrainBreakoutState=2;G1.position.X=700;G1.IsCurrentlyOpening=true;assert(m:restore(s,true));assert(B1.TerrainBreakoutState==0 and G1.position.X==100 and not G1.IsCurrentlyOpening and G1.wrapperCollision);assert(table.concat(CALLS,','):find('dirty:11:IsCurrentlyOpening',1,true))",
    'open saved gate remains open': "B1.TerrainBreakoutState=2;TIMERS[G1.TryOpenGatesTimer].exists=false;G1.position.X=700;s=m:capture();B1.TerrainBreakoutState=0;G1.position.X=100;m:restore(s,true);assert(B1.TerrainBreakoutState==2 and G1.position.X==700 and not timer(G1,'TryStartOpeningGates'))",
    'all gate timers stopped before barrier mutation': "s=m:capture();B1.TerrainBreakoutState=2;m:restore(s,true);local log=table.concat(CALLS,',');assert(log:find('clear:TryDisableAfterDelay',1,true)<log:find('barrier:0',1,true))",
    'restored phase waits for Start': "s=m:capture();m:restore(s,true);advance(10);assert(math.abs(timer(G1,'TryStartOpeningGates').remaining-.07)<1e-8);m:start(s);advance(.02);assert(math.abs(timer(G1,'TryStartOpeningGates').remaining-.05)<1e-8)",
    'Start cancellation stops before the next gate and retains cleanup': "s=m:capture();m:restore(s,true);ON_RESUME=function()CANCELLED=true;ON_RESUME=nil end;fails(function()m:start(s)end,'setup reset cancelled');assert(not timer(G1,'TryStartOpeningGates').paused and timer(G2,'TryStartOpeningGates').paused);assert(m:stop());assert(not timer(G2,'TryStartOpeningGates').paused)",
    'original paused timer stays paused on Start': "TIMERS[G1.TryOpenGatesTimer].paused=true;s=m:capture();m:restore(s,true);m:start(s);assert(timer(G1,'TryStartOpeningGates').paused and not timer(G2,'TryStartOpeningGates').paused)",
    'nonheld restore resumes exact phase': "s=m:capture();m:restore(s,false);assert(not timer(G1,'TryStartOpeningGates').paused);assert(math.abs(timer(G1,'TryStartOpeningGates').remaining-.07)<1e-8)",
    'paused only setup needs no Start': "TIMERS[G1.TryOpenGatesTimer].paused=true;TIMERS[G2.TryOpenGatesTimer].paused=true;s=m:capture();assert(not s.requiresStart)",
    'pending barrier Save refused': "B1.TerrainBreakoutState=1;B1.TimerHandle_DisableAfterDelay=addTimer(B1,'TryDisableAfterDelay',.15);fails(function()m:capture()end,'finish breaking');assert(#CALLS==0)",
    'moving gate Save refused': "G1.IsCurrentlyOpening=true;fails(function()m:capture()end,'stop moving');assert(#CALLS==0)",
    'imminent open Save refused': "B1.TerrainBreakoutState=2;fails(function()m:capture()end,'finish opening');assert(#CALLS==0)",
    'pending close Save refused': "G1.CloseGatesDelayTimer=addTimer(G1,'CloseGate',.4);fails(function()m:capture()end,'stop moving')",
    'linked family refused by default': "B1.class.name='/Game/Prometheus/Blueprints/Gameplay/Terrain_Breakout_SummerSplash.Terrain_Breakout_SummerSplash_C';fails(function()m:capture()end,'linked arena hazards');assert(#CALLS==0)",
    'linked family accepted only with companion support': "B1.class.name='/Game/Prometheus/Blueprints/Gameplay/Terrain_Breakout_SummerSplash.Terrain_Breakout_SummerSplash_C';SUPPORTED=true;assert(m:capture())",
    'all actors preflight before any mutation': "s=m:capture();G2.owner=PC;fails(function()m:restore(s,true)end,'changed owner');assert(#CALLS==0)",
    'roster identity replacement refused': "s=m:capture();BARRIERS[2]=makeBarrier('replacement',2,0);fails(function()m:restore(s,true)end,'ownership changed');assert(#CALLS==0)",
    'team mismatch refused': "s=m:capture();B2.AssignedTeam=1;fails(function()m:restore(s,true)end,'team changed');assert(#CALLS==0)",
    'gate config mismatch refused': "s=m:capture();G1.TotalMoveDistance=700;fails(function()m:restore(s,true)end,'configuration changed');assert(#CALLS==0)",
    'unexpected timer owner refused': "s=m:capture();G1.TryOpenGatesTimer=0;fails(function()m:restore(s,true)end,'unexpected owner');assert(#CALLS==0)",
    'retry clears current break callback': "s=m:capture();B1.TerrainBreakoutState=1;B1.TimerHandle_DisableAfterDelay=addTimer(B1,'TryDisableAfterDelay',.2);m:restore(s,true);assert(B1.TerrainBreakoutState==0 and not timer(B1,'TryDisableAfterDelay'))",
    'Start refuses modified held phase': "s=m:capture();m:restore(s,true);timer(G1,'TryStartOpeningGates').remaining=.02;local n=#CALLS;fails(function()m:start(s)end,'timer changed');assert(#CALLS==n)",
    'Start refuses broken barrier after restore': "s=m:capture();m:restore(s,true);B1.TerrainBreakoutState=2;local n=#CALLS;fails(function()m:start(s)end,'barrier changed');assert(#CALLS==n)",
    'Start refuses moved gate after restore': "s=m:capture();m:restore(s,true);G1.position.X=888;local n=#CALLS;fails(function()m:start(s)end,'gate changed');assert(#CALLS==n)",
    'terrain change in same world refused': "s=m:capture();GS.CurrentTerrainData=object('terrain2');fails(function()m:restore(s,true)end,'session changed');assert(#CALLS==0)",
    'pending streaming refused before writes': "s=m:capture();STREAM.pending=true;fails(function()m:restore(s,true)end,'finish loading');assert(#CALLS==0)",
    'departing terrain barrier refused': "OLDLEVEL=object('oldlevel');OLDLEVEL.OwningWorld=WORLD;function B1:GetLevel()return OLDLEVEL end;fails(function()m:capture()end,'between arena layers');assert(#CALLS==0)",
    'Taiko authored persistent barriers restore': "persistentArena('GameMapDrums','GTD_Drums','Terrain_Breakout_Drums');s=m:capture();B1.TerrainBreakoutState=2;m:restore(s,true);assert(B1.TerrainBreakoutState==0 and s.barriers[1].level==s.scope.persistentLevel)",
    'all five Clarion authored persistent barriers': "for _,suffix in ipairs({'Obscura','Expanse','Xeno','Thunderstruck','Maelstrom'})do persistentArena('GameMapClarionCorp','GTD_ClarionCorpProject'..suffix,'Terrain_Breakout_ClarionCorp');m=module.new(deps());s=m:capture();B1.TerrainBreakoutState=2;m:restore(s,true);assert(B1.TerrainBreakoutState==0);m:stop()end",
    'persistent exception rejects wrong wrapper': "persistentArena('GameMapAhtenCity','GTD_Drums','Terrain_Breakout_Drums');fails(function()m:capture()end,'between arena layers');assert(#CALLS==0)",
    'persistent exception rejects wrong selected terrain': "persistentArena('GameMapDrums','GTD_AhtenCity','Terrain_Breakout_Drums');fails(function()m:capture()end,'between arena layers');assert(#CALLS==0)",
    'persistent exception does not admit unrelated barrier class': "persistentArena('GameMapDrums','GTD_Drums','Terrain_Breakout_AhtenCity');fails(function()m:capture()end,'between arena layers');assert(#CALLS==0)",
    'persistent exception does not admit departing streamed barrier': "persistentArena('GameMapDrums','GTD_Drums','Terrain_Breakout_Drums');OLDLEVEL=object('departingTerrain');OLDLEVEL.OwningWorld=WORLD;function B1:GetLevel()return OLDLEVEL end;fails(function()m:capture()end,'between arena layers');assert(#CALLS==0)",
    'missing late mutation function refused before writes': "s=m:capture();MISSING='/Script/Engine.KismetSystemLibrary:K2_SetTimer';B1.TerrainBreakoutState=2;fails(function()m:restore(s,true)end,'function is unavailable');assert(#CALLS==0 and B1.TerrainBreakoutState==2)",
    'stop resumes only owned pauses': "s=m:capture();m:restore(s,true);m:stop();assert(not timer(G1,'TryStartOpeningGates').paused)",
    'stop releases clocks after phase exit without active context': "s=m:capture();m:restore(s,true);GS.CurrentMatchPhase=7;assert(m:stop());assert(not timer(G1,'TryStartOpeningGates').paused and not timer(G2,'TryStartOpeningGates').paused)",
    'unrelated changed barrier cannot strand gate clocks': "s=m:capture();m:restore(s,true);BARRIERS[2]=makeBarrier('newBarrier',2,0);assert(m:stop());assert(not timer(G1,'TryStartOpeningGates').paused and not timer(G2,'TryStartOpeningGates').paused)",
    'stop releases independent clocks after one actor changes': "s=m:capture();m:restore(s,true);G1.owner=PC;assert(m:stop()==false);assert(timer(G1,'TryStartOpeningGates').paused and not timer(G2,'TryStartOpeningGates').paused)",
    'failed resume preserves cleanup receipt': "s=m:capture();m:restore(s,true);FAIL_RESUME=G1;assert(m:stop()==false);assert(timer(G1,'TryStartOpeningGates').paused and not timer(G2,'TryStartOpeningGates').paused);FAIL_RESUME=false;assert(m:stop());assert(not timer(G1,'TryStartOpeningGates').paused)",
    'stop never touches departing world after local controller replacement': "s=m:capture();m:restore(s,true);WORLD=object('newworld');LOCALPLAYER.PlayerController=object('newController');local n=#CALLS;assert(m:stop()==false);assert(#CALLS==n)",
    'stop never touches changed net driver': "s=m:capture();m:restore(s,true);WORLD.NetDriver=object('newdriver');local n=#CALLS;assert(m:stop()==false);assert(#CALLS==n)",
    'destroyed original world retires held clocks without native calls': "s=m:capture();m:restore(s,true);WORLD.alive=false;local n=#CALLS;assert(m:stop());assert(#CALLS==n);assert(m:stop() and #CALLS==n)",
    'stop cannot resume changed paused timer': "s=m:capture();m:restore(s,true);timer(G1,'TryStartOpeningGates').remaining=.02;m:stop();assert(timer(G1,'TryStartOpeningGates').paused)",
    'pause error retains cleanup receipt': "s=m:capture();FAIL_PAUSE=true;fails(function()m:restore(s,true)end,'native pause failed');FAIL_PAUSE=false;m:stop();assert(not timer(G1,'TryStartOpeningGates').paused)",
    'native callback travel halts remaining writes': "s=m:capture();B1.TerrainBreakoutState=2;function B1:SetTerrainBreakoutState(v)self.TerrainBreakoutState=v;WORLD=object('travelled')end;fails(function()m:restore(s,true)end,'active Practice host');assert(not table.concat(CALLS,','):find('position',1,true))",
    'twenty retries do not drift timer phase': "s=m:capture();for i=1,20 do m:restore(s,true);advance(8);m:start(s);assert(math.abs(timer(G1,'TryStartOpeningGates').remaining-.07)<1e-8);advance(.03)end",
    'guest authority refused': "PC.authority=false;fails(function()m:capture()end,'active Practice host');assert(#CALLS==0)",
    'Corner Pocket works with no moving gates': "GATES={};B1.AssignedTeam=0;B2.AssignedTeam=0;B1.class.name='/Game/Prometheus/Blueprints/Gameplay/Terrain_Breakout_CornerGoal.Terrain_Breakout_CornerGoal_C';s=m:capture();assert(not s.requiresStart);B1.TerrainBreakoutState=2;m:restore(s,true);assert(B1.TerrainBreakoutState==0)",
}

results=[]
for name,body in CASES.items():
    lua=LuaRuntime(unpack_returned_tuples=True)
    try:
        lua.execute(SETUP)
        lua.globals().module=lua.execute(PATH.read_text(encoding='utf-8'))
        lua.execute('m=module.new(deps())')
        lua.execute(body)
        results.append({'name':name,'passed':True})
    except Exception as error:
        results.append({'name':name,'passed':False,'error':str(error)})
report={'passed':sum(r['passed']for r in results),'total':len(results),
        'sourceSha256':hashlib.sha256(PATH.read_bytes()).hexdigest(),'results':results}
print(json.dumps(report,indent=2))
raise SystemExit(0 if report['passed']==report['total']else 1)
