"""Focused production Lua goal lifecycle fixtures; does not simulate Unreal BP execution."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE_PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice.lua'
if '--source' in sys.argv:
    SOURCE_PATH = Path(sys.argv[sys.argv.index('--source') + 1])
SOURCE = SOURCE_PATH.read_text(encoding='utf-8')
SETUP = r'''
local serial=0
OBJECTS={};MARKERS={};WALLS={};BARRIERS={};COUNT={spawn=0,finish=0,timer=0,close=0,destroy=0,cacheReset=0}
function obj(name)
 serial=serial+1
 local o={name=name,address=serial,alive=true,authority=true}
 function o:IsValid()return self.alive end
 function o:GetAddress()return self.address end
 function o:GetFName()return {ToString=function()return self.name end}end
 function o:GetClass()return self.class end
 function o:IsA(c)return self.class==c or self.class and self.class.parent==c end
 function o:HasAuthority()return self.authority end
 function o:IsActorBeingDestroyed()return false end
 function o:GetLevel()return self.level end
 OBJECTS[name]=o;return o
end
function valid(o)return type(o)=='table'and o.alive==true end
function path(o)return valid(o)and o.name or nil end
POINT=obj('/Game/Prometheus/Blueprints/Gameplay/TP_GoalGateSpawnPoint.TP_GoalGateSpawnPoint_C')
WALL=obj('/Game/Prometheus/Blueprints/Gameplay/Terrain_MovingGoalWall.Terrain_MovingGoalWall_C')
BARRIER=obj('/Game/Prometheus/Blueprints/Gameplay/Terrain_Breakout_Base.Terrain_Breakout_Base_C')
CORNER_BARRIER=obj('/Game/Prometheus/Blueprints/Gameplay/Terrain_Breakout_CornerGoal.Terrain_Breakout_CornerGoal_C');CORNER_BARRIER.parent=BARRIER
EXISTING_CLASSES={obj('PMCharacter'),obj('PMRockCharacter'),obj('HV_Familiar'),obj('PMPlayerControllerGame'),obj('PMAIController')}
function array(values)
 local a={};for i,v in ipairs(values)do a[i]=v end
 function a:GetArrayNum()return #self end
 return a
end
CHILD=obj('/Game/Native/ChildGate.ChildGate_C');CHILD.parent=WALL
ROTATED=obj('/Game/Prometheus/Blueprints/Gameplay/Terrain_MovingGoalWall_RotatedMovement.Terrain_MovingGoalWall_RotatedMovement_C');ROTATED.parent=WALL
MATH=obj('/Script/Engine.Default__KismetMathLibrary')
function MATH:ClassIsChildOf(a,b)return a==b or a.parent==b end
function newWorld(name)
 WORLD=obj(name);LEVEL=obj(name..':PersistentLevel');LEVEL.OwningWorld=WORLD
 GM=obj(name..':GM');GM.level=LEVEL
 GS=obj(name..':GS');GS.level=LEVEL;GS.CurrentMatchPhase=5
 GS.CachedActorClasses=array(EXISTING_CLASSES)
 GS.cache={}
 GS.CachedActorsByClass={ForEach=function(_,fn)
  for c,actors in pairs(GS.cache)do
   local n=#actors+(CACHE_COUNT_DELTA or 0)
   local weak=setmetatable({GetArrayNum=function()return n end},
    {__index=function()error('Fixture forbids weak actor dereference')end})
   fn(c,{ActorArray=weak})
  end
 end}
 function GS:ResetCachedActorMaps()
  COUNT.cacheReset=COUNT.cacheReset+1;self.cache={}
  for _,c in ipairs(self.CachedActorClasses)do
   local actors={}
   for _,a in ipairs(BARRIERS)do
    if a.alive and a.level.OwningWorld==WORLD and a:IsA(c)then actors[#actors+1]=a end
   end
   self.cache[c]=actors
  end
 end
 for n=1,4 do
  local a=obj(name..':Barrier'..n);a.class=BARRIER;a.level=LEVEL
  a.AssignedTeam=n%2+1;a.TerrainBreakoutState=0
  BARRIERS[#BARRIERS+1]=a
 end
end
newWorld('PracticeWorld')
function marker(n,override,gateClass,level)
 local a=obj('Marker'..n..'_'..serial);a.level=level or LEVEL;a.class=POINT
 a.GoalGateClass=gateClass or WALL;a.TeamAffiliation=n%2+1;a.MoveDirection=n%2==0 and -1 or 1
 a.location={X=n*100,Y=n*20,Z=0};a.override=override
 function a:ActorHasTag(t)assert(t=='GoalGateSpawnOverride');return self.override==true end
 function a:K2_GetActorLocation()return self.location end
 function a:GetTransform()return {Translation={X=self.location.X,Y=self.location.Y,Z=self.location.Z},
  Scale3D={X=1,Y=1,Z=1},Rotation={X=0,Y=0,Z=0,W=1}}end
 MARKERS[#MARKERS+1]=a;return a
end
for n=1,4 do marker(n)end
function wall(c,transform,owner)
 local a=obj('Gate_'..serial);a.class=c;a.level=LEVEL;a.Owner=owner
 a['Ak Gate Open']='authored-open';a['Ak Gate Close']='authored-close'
 function a:SetTimerToTryOpenGates()COUNT.timer=COUNT.timer+1;self.armed=true end
 function a:CloseGate()COUNT.close=COUNT.close+1;self.closed=true end
 function a:K2_DestroyActor()COUNT.destroy=COUNT.destroy+1;self.alive=false end
 WALLS[#WALLS+1]=a;return a
end
-- Independent model of the decoded native gate predicate: the native query
-- uses its class cache, then tests matching team and state != 2.
function nativeAllows(team)
 for _,barrier in ipairs(GS.cache[BARRIER]or{})do
  if barrier.AssignedTeam==team and barrier.TerrainBreakoutState~=2 then return false end
 end
 return true
end
GAMEPLAY={}
function GAMEPLAY:BeginDeferredActorSpawnFromClass(w,c,t,collision,owner)
 assert(w==WORLD and collision==1 and owner==GM)
 COUNT.spawn=COUNT.spawn+1
 return wall(c,t,owner)
end
function GAMEPLAY:FinishSpawningActor(a,t)
 COUNT.finish=COUNT.finish+1
 if FAIL_FINISH==COUNT.finish then error('fixture finish failed')end
 -- Simulated native BeginPlay boundary: copies initial position/direction.
 a.InitialLocation={X=t.Translation.X,Y=t.Translation.Y,Z=t.Translation.Z}
 a.DefaultMoveDirection=a.MoveDirection
 assert(a['Ak Gate Open']=='authored-open'and a['Ak Gate Close']=='authored-close')
 return a
end
function adopt(source)
 local a=wall(source.GoalGateClass,source:GetTransform(),GM)
 a.InitialLocation=source:K2_GetActorLocation();a.MoveDirection=source.MoveDirection
 a.DefaultMoveDirection=source.MoveDirection;a.GateTeam=source.TeamAffiliation
 return a
end
function StaticFindObject(p)
 if BAD_LOOKUP==p then error('fixture stale lookup')end
 return OBJECTS[p]
end
function FindAllOf(kind)
 if kind=='TP_GoalGateSpawnPoint_C'then return MARKERS end
 if kind=='Terrain_Breakout_Base_C'then return BARRIERS end
 assert(kind=='Terrain_MovingGoalWall_C');return WALLS
end
package.loaded.UEHelpers={FindOrAddFName=function(x)return x end,GetGameplayStatics=function()return GAMEPLAY end}
local function functions(module)
 local found,seen={},{}
 local function visit(f)
  if seen[f]then return end;seen[f]=true
  for i=1,200 do
   local n,v=debug.getupvalue(f,i);if not n then break end
   if type(v)=='function'then found[n]=v;visit(v)end
  end
 end
 for _,f in pairs(module)do if type(f)=='function'then visit(f)end end
 return found
end
function cell(f,name,value)
 for i=1,200 do
  local n=debug.getupvalue(f,i);if not n then break end
  if n==name then debug.setupvalue(f,i,value);return end
 end
 error('Missing upvalue '..name)
end
M=assert(load(SOURCE,'party_practice.lua','t'))();P=functions(M)
cell(P.goalActorInWorld,'valid',valid)
cell(P.currentGoalSources,'path',path)
cell(P.currentGoalSources,'loadAsset',function(p)return assert(OBJECTS[p],p)end)
TERRAIN_READY=true
cell(P.currentGoalSources,'terrainReady',function(w,t)
 assert(w==WORLD and t==GS.CurrentTerrainData);return TERRAIN_READY
end)
function corner()
 MARKERS={}
 WORLD.name='GameMapRGM'
 GS.CurrentMapData=obj('/Game/Prometheus/DataAssets/GameMapData/GMD_RGM.GMD_RGM')
 GS.CurrentTerrainData=obj('/Game/Prometheus/DataAssets/GameTerrainData/RGMTerrains/GTD_CornerGoalXL.GTD_CornerGoalXL')
 for _,a in ipairs(BARRIERS)do a.class=CORNER_BARRIER;a.AssignedTeam=0 end
end
function rgm(name,one,two,gateClass)
 MARKERS={}
 GS.CurrentMapData=obj('/Game/Prometheus/DataAssets/GameMapData/GMD_RGM.GMD_RGM')
 GS.CurrentTerrainData=obj('/Game/Prometheus/DataAssets/GameTerrainData/RGMTerrains/'..name..'.'..name)
 for n=1,4 do local a=marker(n,true,gateClass);a.MoveDirection=a.TeamAffiliation==1 and one or two end
end

cell(P.initializeGoalWalls,'log',function()end)
ENTRY={};cell(P.initializeGoalWalls,'entry',ENTRY)
function init()return P.initializeGoalWalls(WORLD,GM,GS)end
function prepareReceiver()
 for i=1,200 do
  local k,v=debug.getupvalue(P.progress,i)
  if k=='arenaServices'then ENSURE=v.ensureGoalSaveReceiver;break end
 end
 assert(ENSURE)
 ENTRY.role='host';ENTRY.world=WORLD.address
 BASE=obj('/Script/Prometheus.PMMedalsComponent')
 MODE=obj('GameMode_Practice_C')
 ADD,FINISH=0,0
 function component(owner,kind)
  local c=obj('component');c.class=kind or BASE;c.owner=owner;c.bReplicates=false
  function c:GetOwner()return self.owner end
  return c
 end
 function install(g)
  g.class=MODE
  function g:GetComponentByClass(kind)assert(kind==BASE);return self.attached end
  function g:AddComponentByClass(kind,manual,transform,defer)
   assert(self==GM and kind==BASE and manual and defer and not self.Medals)
   assert(transform.Scale3D.X==1 and transform.Rotation.W==1 and transform.Translation.Z==0)
   ADD=ADD+1;self.attached=component(self);return self.attached
  end
  function g:FinishAddComponent(c,manual,transform)
   assert(manual and transform.Scale3D.Z==1 and c==self.Medals and c==self.attached)
   FINISH=FINISH+1;c.finished=true
  end
  function g:GetPMMedalsComponent()if BAD_GETTER then return nil end;return self.Medals end
 end
 install(GM)
 function guard()ENSURE(WORLD,GM)end
end
function reject(fn,fragment)
 local ok,err=pcall(fn)
 assert(not ok and tostring(err):find(fragment,1,true),tostring(err))
end
'''

CASES = {
    'empty Practice has an owned receiver before registration and rechecking never adds another': '''
      prepareReceiver();GS.CurrentMatchPhase=0;guard()
      assert(ENTRY.goalSaveReady and GM.Medals.finished and GM.Medals.class==BASE)
      GS.CurrentMatchPhase=5;guard();init();init()
      assert(ADD==1 and FINISH==1 and COUNT.spawn==4)
    ''',
    'already assigned native receiver stays untouched': '''
      prepareReceiver();local child=obj('native');child.parent=BASE
      local original=component(GM,child);GM.Medals=original;guard()
      assert(GM.Medals==original and ADD==0 and FINISH==0)
    ''',
    'field cleared but same base component still owned is rebound without duplication': '''
      prepareReceiver();guard();local original=GM.Medals;GM.Medals=nil;guard()
      assert(GM.Medals==original and ADD==1 and FINISH==1)
    ''',
    'fresh GameMode after travel receives its own receiver': '''
      prepareReceiver();guard();local original=GM.Medals
      newWorld('GameMapOniVillage');install(GM);ENTRY.world=WORLD.address;ENTRY.goalSaveReady=nil;guard()
      assert(GM.Medals~=original and GM.Medals.owner==GM and ADD==2 and FINISH==2)
    ''',
    'guest has no GameMode and cannot create or bind medals': '''
      prepareReceiver();ENTRY.role='guest';ENSURE(WORLD,nil)
      assert(ADD==0 and not ENTRY.goalSaveReady)
    ''',
    'unadmitted mode, authority loss and stale world cannot create a component': '''
      prepareReceiver();GM.class=obj('GameMode_Game_C');reject(guard,'owner changed')
      GM.class=MODE;GM.authority=false;reject(guard,'owner changed')
      GM.authority=true;ENTRY.world=-1;reject(guard,'owner changed')
      assert(ADD==0 and not ENTRY.goalSaveReady)
    ''',
    'foreign receiver rejected without overwriting': '''
      prepareReceiver();local foreign=component(obj('another GM'));GM.Medals=foreign
      reject(guard,'receiver owner changed');assert(GM.Medals==foreign and ADD==0)
    ''',
    'never connect an unassigned award blueprint or replicated component': '''
      prepareReceiver();local child=obj('Medal_Game_C');child.parent=BASE
      GM.attached=component(GM,child);reject(guard,'configuration')
      GM.attached=component(GM);GM.attached.bReplicates=true;reject(guard,'configuration')
      assert(not GM.Medals and ADD==0 and not ENTRY.goalSaveReady)
    ''',
    'unavailable receiver or failed native construction halts admission': '''
      prepareReceiver();OBJECTS[BASE.name]=nil;reject(guard,'class unavailable')
      OBJECTS[BASE.name]=BASE;function GM:AddComponentByClass()return nil end
      reject(guard,'Invalid Practice goal receiver');assert(not ENTRY.goalSaveReady and FINISH==0)
    ''',
    'getter disagreement prevents activation': '''
      prepareReceiver();BAD_GETTER=true;reject(guard,'readback failed')
      assert(not ENTRY.goalSaveReady)
    ''',
    'authored four-gate startup retains native transforms teams directions and audio': '''
      init();assert(ENTRY.goals.status=='ready'and #ENTRY.goals.actors==4)
      assert(COUNT.spawn==4 and COUNT.finish==4 and COUNT.timer==4)
      for _,a in ipairs(WALLS)do assert(a.Owner==GM and a.armed and a['Ak Gate Open']=='authored-open')end
    ''',
    'repeated admitted readiness cannot spawn or rearm twice': '''
      init();init();init();assert(COUNT.spawn==4 and COUNT.timer==4 and COUNT.cacheReset==1)
    ''',
    'authored override markers supersede ordinary markers and retain class selection': '''
      marker(5,true,CHILD);marker(6,true,CHILD);init()
      assert(COUNT.spawn==2 and #ENTRY.goals.actors==2)
      for _,a in ipairs(WALLS)do assert(a.class==CHILD)end
    ''',
    'complete preexisting native set is adopted without additional actors': '''
      for _,s in ipairs(MARKERS)do adopt(s)end
      init();init();assert(COUNT.spawn==0 and COUNT.timer==4 and COUNT.destroy==0)
    ''',
    'partial population is rejected and never supplemented or destroyed': '''
      local old=adopt(MARKERS[1]);reject(init,'Partial or duplicate')
      assert(ENTRY.goals.status=='failed'and COUNT.spawn==0 and COUNT.destroy==0 and old.alive)
      reject(init,'startup failed');assert(COUNT.spawn==0)
    ''',
    'duplicate native population fails before any timer or mutation': '''
      for _,s in ipairs(MARKERS)do adopt(s)end;adopt(MARKERS[1])
      reject(init,'Partial or duplicate');assert(COUNT.timer==0 and COUNT.destroy==0)
    ''',
    'wrong native gate owner cannot be adopted': '''
      for _,s in ipairs(MARKERS)do adopt(s)end;WALLS[1].Owner=obj('OtherGM')
      reject(init,'owner changed');assert(COUNT.spawn==0 and COUNT.destroy==0)
    ''',
    'foreign class and unready phase fail before deferred spawn': '''
      GS.CurrentMatchPhase=0;reject(init,'active authority world');assert(COUNT.spawn==0)
      GS.CurrentMatchPhase=5;MARKERS[1].GoalGateClass=obj('UnrelatedClass')
      reject(init,'moving goal-wall class');assert(COUNT.spawn==0)
    ''',
    'partial creation failure cleans only newly created actors and retains failed receipt': '''
      FAIL_FINISH=2;reject(init,'fixture finish failed')
      assert(COUNT.spawn==2 and COUNT.destroy==2 and ENTRY.goals.status=='failed')
      FAIL_FINISH=nil;reject(init,'startup failed');assert(COUNT.spawn==2)
    ''',
    'one cleanup lookup failure does not skip the remaining owned actor': '''
      local oldFinish=GAMEPLAY.FinishSpawningActor
      function GAMEPLAY:FinishSpawningActor(a,t)
       if COUNT.finish==1 then BAD_LOOKUP=WALLS[1].name end
       return oldFinish(self,a,t)
      end
      FAIL_FINISH=2;reject(init,'fixture finish failed')
      assert(ENTRY.goals.status=='failed'and COUNT.destroy==1 and not WALLS[2].alive)
    ''',
    'fresh admitted world creates its own set and ignores old actors': '''
      init();local old=WALLS[1];newWorld('SecondWorld')
      for n=1,4 do marker(n)end
      ENTRY={};cell(P.initializeGoalWalls,'entry',ENTRY);init();init()
      assert(COUNT.spawn==8 and COUNT.timer==8 and COUNT.cacheReset==2 and old.alive)
      assert(ENTRY.goals.barriers.count==4 and #GS.cache[BARRIER]==4)
    ''',
    'receipt detects an actor replaced at the same path': '''
      init();WALLS[1].address=WALLS[1].address+10000
      reject(init,'replaced after setup');assert(COUNT.spawn==4 and COUNT.timer==4)
    ''',
    'native reset closes and rearms the existing set without spawn': '''
      init();P.resetGoalWalls(WORLD,GM,GS)
      assert(COUNT.close==4 and COUNT.timer==8 and COUNT.spawn==4 and COUNT.cacheReset==1)
      for _,a in ipairs(WALLS)do assert(a.closed)end
    ''',
    'reset refuses a stale world receipt before touching old gates': '''
      init();newWorld('NextWorld')
      reject(function()P.resetGoalWalls(WORLD,GM,GS)end,'active native gates')
      assert(COUNT.close==0 and COUNT.timer==4)
    ''',
    'Practice cache omission reproduces early opening and correction preserves all prior classes': '''
      GS:ResetCachedActorMaps();assert(nativeAllows(1)and nativeAllows(2))
      local classes=GS.CachedActorClasses;local original={}
      for i,c in ipairs(classes)do original[i]=c end
      init();assert(GS.CachedActorClasses==classes and #classes==6 and classes[6]==BARRIER)
      for i,c in ipairs(original)do assert(classes[i]==c)end
      assert(not nativeAllows(1)and not nativeAllows(2))
      assert(ENTRY.goals.barriers.classAppended and COUNT.cacheReset==2)
      for _,a in ipairs(BARRIERS)do assert(a.TerrainBreakoutState==0)end
    ''',
    'existing barrier class is retained without duplication while a stale cache is rebuilt': '''
      GS.CachedActorClasses[6]=BARRIER;GS.CachedActorClasses[7]=obj('OtherNativeClass')
      local extra=GS.CachedActorClasses[7];init();init()
      assert(#GS.CachedActorClasses==7 and GS.CachedActorClasses[7]==extra)
      assert(not ENTRY.goals.barriers.classAppended and COUNT.cacheReset==1)
      assert(not nativeAllows(1)and not nativeAllows(2))
    ''',
    'native opening requires every same-team barrier to reach state two and native reset closes it again': '''
      init();BARRIERS[2].TerrainBreakoutState=2
      assert(not nativeAllows(1)and not nativeAllows(2))
      BARRIERS[4].TerrainBreakoutState=1;assert(not nativeAllows(1))
      BARRIERS[4].TerrainBreakoutState=2;assert(nativeAllows(1)and not nativeAllows(2))
      -- The game owns barrier reset before our post-hook closes/rearms gates.
      for _,a in ipairs(BARRIERS)do a.TerrainBreakoutState=0 end
      P.resetGoalWalls(WORLD,GM,GS)
      assert(not nativeAllows(1)and not nativeAllows(2)and COUNT.cacheReset==1)
    ''',
    'missing authored team barriers fails before class append reset or gate spawn': '''
      for _,a in ipairs(BARRIERS)do a.AssignedTeam=1 end
      reject(init,'barriers unavailable for both teams')
      assert(ENTRY.goals.status=='failed'and #GS.CachedActorClasses==5)
      assert(COUNT.cacheReset==0 and COUNT.spawn==0 and COUNT.timer==0)
    ''',
    'native cache count mismatch stops before spawn and cannot retry this entry': '''
      CACHE_COUNT_DELTA=-1;reject(init,'cache does not match current world actors')
      assert(ENTRY.goals.status=='failed'and COUNT.cacheReset==1 and COUNT.spawn==0 and COUNT.timer==0)
      CACHE_COUNT_DELTA=nil;reject(init,'startup failed');assert(COUNT.cacheReset==1)
    ''',
    'foreign world and unrelated class actors do not enter barrier count or team proof': '''
      local child=obj('NativeTerrainBarrierChild');child.parent=BARRIER;BARRIERS[1].class=child
      local foreign=obj('ForeignLevel');foreign.OwningWorld=obj('ForeignWorld')
      local a=obj('ForeignBarrier');a.level=foreign;a.class=BARRIER
      a.AssignedTeam=0;a.TerrainBreakoutState=2;BARRIERS[#BARRIERS+1]=a
      local b=obj('WrongClass');b.level=LEVEL;b.class=obj('NotABarrier')
      BARRIERS[#BARRIERS+1]=b
      init();assert(ENTRY.goals.barriers.count==4 and #GS.cache[BARRIER]==4)
    ''',
}


CASES.update({
 'About Face preserves exact authored fractional magnitude and rotated gate class': """
  rgm('GTD_AboutFaceXL',0.17,-0.17,ROTATED);init();init();P.resetGoalWalls(WORLD,GM,GS)
  assert(COUNT.spawn==4 and COUNT.timer==8 and COUNT.close==4)
  for _,a in ipairs(WALLS)do
   assert(a.class==ROTATED and a.MoveDirection==(a.GateTeam==1 and 0.17 or -0.17))
   assert(a.DefaultMoveDirection==a.MoveDirection)
  end
 """,
 'Back to Back preserves exact authored fractional magnitude': """
  rgm('GTD_BackToBackXL',0.6,-0.6,WALL);init()
  assert(COUNT.spawn==4 and COUNT.timer==4)
  for _,a in ipairs(WALLS)do assert(a.class==WALL and a.DefaultMoveDirection==(a.GateTeam==1 and 0.6 or -0.6))end
 """,
 'Flipped preserves reversed authored team direction when adopting native gates': """
  rgm('GTD_FlippedXL',-0.7,0.7,WALL);for _,s in ipairs(MARKERS)do adopt(s)end
  init();init();assert(COUNT.spawn==0 and COUNT.timer==4)
  for _,a in ipairs(WALLS)do assert(a.DefaultMoveDirection==(a.GateTeam==1 and -0.7 or 0.7))end
 """,
 'native override selection ignores malformed unused base spawn fields': """
  for _,a in ipairs(MARKERS)do
   a.GoalGateClass=nil;a.TeamAffiliation=0;a.MoveDirection=0/0;a.authority=false
   function a:K2_GetActorLocation()error('unused base transform read')end
  end
  marker(5,true,CHILD);marker(6,true,CHILD);init();assert(COUNT.spawn==2 and COUNT.timer==2)
 """,
 'selected malformed override never falls back to valid ordinary markers': """
  marker(5,true,CHILD).MoveDirection=0
  reject(init,'unsupported direction');assert(COUNT.spawn==0 and COUNT.cacheReset==0)
 """,
 'fractional RGM magnitude requires exact current map asset': """
  rgm('GTD_AboutFaceXL',0.17,-0.17,ROTATED);GS.CurrentMapData=obj('OtherMap')
  reject(init,'unsupported direction');assert(COUNT.spawn==0 and COUNT.cacheReset==0)
 """,
 'fractional magnitude cannot cross RGM terrain contracts': """
  rgm('GTD_BackToBackXL',0.17,-0.17,ROTATED)
  reject(init,'unsupported direction');assert(COUNT.spawn==0)
 """,
 'fractional rotated movement requires its exact authored gate class': """
  rgm('GTD_AboutFaceXL',0.17,-0.17,WALL)
  reject(init,'unsupported direction');assert(COUNT.spawn==0)
 """,
 'fractional RGM sign must match the authored team': """
  rgm('GTD_FlippedXL',0.7,-0.7,WALL)
  reject(init,'unsupported direction');assert(COUNT.spawn==0)
 """,
 'fractional RGM admission requires override markers': """
  rgm('GTD_BackToBackXL',0.6,-0.6,WALL);for _,a in ipairs(MARKERS)do a.override=false end
  reject(init,'unsupported direction');assert(COUNT.spawn==0)
 """,
 'normal map cannot use fractional movement': """
  MARKERS[1].MoveDirection=0.6
  reject(init,'unsupported direction');assert(COUNT.spawn==0)
 """,
 'Corner Pocket admits authored zero moving gates and retains native barrier cache': """
  corner();init();assert(ENTRY.goals.status=='ready'and #ENTRY.goals.actors==0)
  assert(COUNT.spawn==0 and COUNT.finish==0 and COUNT.timer==0 and COUNT.destroy==0)
  assert(COUNT.cacheReset==1 and ENTRY.goals.barriers.count==4 and #GS.cache[BARRIER]==4)
  assert(ENTRY.goals.barriers.teamOne==0 and ENTRY.goals.barriers.teamTwo==0)
  for _,a in ipairs(BARRIERS)do assert(a.class==CORNER_BARRIER and a.AssignedTeam==0 and a.TerrainBreakoutState==0)end
 """,
 'Corner Pocket repeated readiness and reset do not synthesize gates or replay cache': """
  corner();init();init();P.resetGoalWalls(WORLD,GM,GS)
  assert(COUNT.spawn==0 and COUNT.timer==0 and COUNT.close==0 and COUNT.cacheReset==1)
 """,
 'missing markers remain a failure on every other RGM layout': """
  corner();GS.CurrentTerrainData=obj('/Game/Prometheus/DataAssets/GameTerrainData/RGMTerrains/GTD_AboutFaceXL.GTD_AboutFaceXL')
  reject(init,'markers unavailable');assert(COUNT.cacheReset==0 and COUNT.spawn==0)
 """,
 'matching terrain name does not admit a wrong map asset': """
  corner();GS.CurrentMapData=obj('/Game/Prometheus/DataAssets/GameMapData/GMD_Practice.GMD_Practice')
  reject(init,'markers unavailable');assert(COUNT.cacheReset==0)
 """,
 'Corner Pocket must finish loading its admitted terrain before empty gate acceptance': """
  corner();TERRAIN_READY=false;reject(init,'markers unavailable');assert(COUNT.cacheReset==0)
 """,
 'Corner Pocket rejects unexpected preexisting moving gates before any mutation': """
  local old=adopt(MARKERS[1]);corner();reject(init,'unexpected moving goal walls')
  assert(old.alive and COUNT.destroy==0 and COUNT.cacheReset==0 and COUNT.timer==0)
 """,
 'Corner Pocket rejects playable-team barriers instead of rewriting their team': """
  corner();for _,a in ipairs(BARRIERS)do a.AssignedTeam=1 end
  reject(init,'requires four neutral CornerGoal barriers')
  assert(ENTRY.goals.status=='failed'and COUNT.cacheReset==0 and COUNT.spawn==0)
  for _,a in ipairs(BARRIERS)do assert(a.AssignedTeam==1)end
 """,
 'Corner Pocket rejects three barriers before cache mutation': """
  corner();table.remove(BARRIERS)
  reject(init,'requires four neutral CornerGoal barriers');assert(COUNT.cacheReset==0 and COUNT.spawn==0)
 """,
 'Corner Pocket rejects a fifth exact neutral barrier before cache mutation': """
  corner();local extra=obj('ExtraCornerBarrier');extra.class=CORNER_BARRIER;extra.level=LEVEL
  extra.AssignedTeam=0;extra.TerrainBreakoutState=0;BARRIERS[#BARRIERS+1]=extra
  reject(init,'requires four neutral CornerGoal barriers');assert(COUNT.cacheReset==0 and COUNT.spawn==0)
 """,
 'Corner Pocket rejects four neutral barriers of a different class': """
  corner();BARRIERS[1].class=BARRIER
  reject(init,'requires four neutral CornerGoal barriers');assert(COUNT.cacheReset==0 and COUNT.spawn==0)
 """,
 'Corner Pocket rejects one playable team among the exact neutral class': """
  corner();BARRIERS[1].AssignedTeam=2
  reject(init,'requires four neutral CornerGoal barriers');assert(COUNT.cacheReset==0 and COUNT.spawn==0)
 """,
 'Corner Pocket rejects an actor from a foreign world': """
  corner();local other=obj('OtherLevel');other.OwningWorld=obj('OtherWorld');BARRIERS[1].level=other
  reject(init,'requires four neutral CornerGoal barriers');assert(COUNT.cacheReset==0 and COUNT.spawn==0)
 """,
 'Corner Pocket rejects zero barriers': """
  corner();BARRIERS={}
  reject(init,'requires four neutral CornerGoal barriers');assert(COUNT.cacheReset==0 and COUNT.spawn==0)
 """,
 'Corner Pocket rejects its terrain selection in another persistent wrapper': """
  corner();WORLD.name='GameMapPractice'
  reject(init,'markers unavailable');assert(COUNT.cacheReset==0 and COUNT.spawn==0)
 """,
 'Corner Pocket native cache must retain all four exact neutral barriers': """
  corner();CACHE_COUNT_DELTA=1
  reject(init,'cache does not match current world actors');assert(COUNT.cacheReset==1 and COUNT.spawn==0)
 """,
 'Corner Pocket native barrier state is preserved during cache setup': """
  corner();BARRIERS[1].TerrainBreakoutState=1;BARRIERS[2].TerrainBreakoutState=2
  init();assert(BARRIERS[1].TerrainBreakoutState==1 and BARRIERS[2].TerrainBreakoutState==2)
  assert(COUNT.cacheReset==1 and #GS.cache[BARRIER]==4 and COUNT.spawn==0 and COUNT.timer==0)
 """,
 'neutral Corner barriers do not relax other terrain barrier requirements': """
  corner();rgm('GTD_BackToBackXL',0.6,-0.6,WALL)
  reject(init,'barriers unavailable for both teams');assert(COUNT.cacheReset==0 and COUNT.spawn==0)
 """,
 'empty receipt cannot silently survive a change to a terrain requiring gates': """
  corner();init();GS.CurrentTerrainData=obj('/Game/Prometheus/DataAssets/GameTerrainData/RGMTerrains/GTD_FlippedXL.GTD_FlippedXL')
  reject(init,'markers unavailable');assert(COUNT.cacheReset==1)
 """,
 'foreign-world moving gates are not mistaken for Corner Pocket actors': """
  local old=adopt(MARKERS[1]);local foreign=obj('ForeignLevel');foreign.OwningWorld=obj('ForeignWorld');old.level=foreign
  corner();init();assert(#ENTRY.goals.actors==0 and old.alive and COUNT.destroy==0)
 """,
 'empty reset receipt still rejects stale authority world': """
  corner();init();newWorld('NextWorld')
  reject(function()P.resetGoalWalls(WORLD,GM,GS)end,'active native gates')
  assert(COUNT.spawn==0 and COUNT.close==0 and COUNT.timer==0)
 """,
})

for invalid in ('0/0', 'math.huge', '-math.huge', '0', '1.01', '0.171'):
    CASES['selected RGM rejects unsupported direction ' + invalid] = f"""
      rgm('GTD_AboutFaceXL',0.17,-0.17,ROTATED);MARKERS[1].MoveDirection={invalid}
      reject(init,'unsupported direction');assert(COUNT.spawn==0 and COUNT.cacheReset==0)
    """

results = []
for name, body in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().SOURCE = SOURCE
    try:
        lua.execute(SETUP)
        lua.execute(body)
    except Exception as exc:
        results.append({'case': name, 'passed': False, 'error': str(exc)})
    else:
        results.append({'case': name, 'passed': True})
result = {'source_sha256': hashlib.sha256(SOURCE.encode()).hexdigest(),
          'passed': sum(row['passed'] for row in results), 'total': len(results), 'cases': results}
if '--output' in sys.argv:
    Path(sys.argv[sys.argv.index('--output')+1]).write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
print(json.dumps(result, indent=2))
raise SystemExit(0 if result['passed'] == result['total'] else 1)
