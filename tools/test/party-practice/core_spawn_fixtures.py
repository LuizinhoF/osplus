"""Exercise the real Core serve adapter; mocks validate Lua scope/order, not UE ABI.

Pinned UE4SS array/struct implementations and shipping native/BP selector flow
are separately retained in terrain-r32/core-spawn. Live serves remain required.
"""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
SOURCE = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_core_spawn.lua'
SETUP = r'''
nextID=0; INVS=0; WRITES=0; EMPTIES=0; SELECTS=0; SPAWNS=0; REV=1
function obj(name)
 nextID=nextID+1
 local o={name=name,id=nextID,live=true,authority=true,localPC=true,practice=true}
 function o:IsValid() return self.live end
 function o:GetAddress() return self.id end
 function o:GetFullName() return self.full or self.name end
 function o:GetFName() return {ToString=function()return self.name end} end
 function o:GetClass() return self.class or self end
 function o:GetLevel() return self.level end
 function o:IsActorBeingDestroyed() return self.destroying==true end
 function o:HasAuthority() return self.authority end
 function o:IsLocalController() return self.localPC end
 function o:IsInPracticeGameMode() return self.practice end
 function o:get() error('Tried calling a member function but UObject nullptr') end
 return o
end
function arr(initial)
 local data=initial or {}
 local a={}
 function a:GetArrayNum() return #data end
 function a:Empty() EMPTIES=EMPTIES+1;data={} end
 return setmetatable(a,{
 __index=function(_,k)
  if type(k)=='number' then assert(k>=1 and k<=#data,'out-of-range read'); return data[k] end
 end,
 __newindex=function(_,k,v)
  if type(k)=='number' then
   assert(k==#data+1,'must append sequentially');WRITES=WRITES+1
   if FAIL_APPEND then return end
   data[k]={X=v.X,Y=v.Y,Z=v.Z}
  else rawset(a,k,v) end
 end})
end
W=obj('GameMapAtlasLab'); LEVEL=obj('MapLab'); LEVEL.OwningWorld=W
PERSIST=obj('PersistentLevel');PERSIST.OwningWorld=W
DRIVER=obj('Driver');DRIVER.ClientConnections=arr({});W.NetDriver=DRIVER
PC=obj('PC');GM=obj('GM');GS=obj('GS')
PC.level=PERSIST;GM.level=PERSIST;GS.level=PERSIST
GM.class=obj('GameMode_Practice_C');GS.class=obj('GameState_Tutorial_C')
TERRAIN=obj('GTD_Lab');TERRAIN.StreamingId='MapLab';GS.CurrentTerrainData=TERRAIN
GS.CurrentMatchPhase=0;GM.RockSpawnPointTag='RockSpawn'
GM.RockSpawnLocations=arr({{X=0,Y=0,Z=0}});GM.NextRockSpawnPoint={X=0,Y=0,Z=0}
STREAM=obj('Stream');STREAM.loaded=true;STREAM.visible=true
function STREAM:IsLevelLoaded()return self.loaded end
function STREAM:IsLevelVisible()return self.visible end
function STREAM:IsStreamingStatePending()return self.pending==true end
function STREAM:GetLoadedLevel()return LEVEL end
function marker(x)
 local m=obj('marker'..x);m.level=LEVEL;m.position={X=x,Y=0,Z=0};m.tag=true
 m.class=obj('RockSpawn_Blueprint_C');m.class.full='BlueprintGeneratedClass /Game/Prometheus/Maps/GameMap/LevelActors/RockSpawn_Blueprint.RockSpawn_Blueprint_C'
 function m:ActorHasTag()return self.tag end
 function m:K2_GetActorLocation()return self.position end
 -- Simulate pinned actor GetWorld's vestigial streamed world; it is not admission.
 function m:GetWorld()return obj('VestigialAssetWorld')end
 return m
end
MARKERS={marker(600),marker(-600)}
function FindAllOf(name)assert(name=='RockSpawn_Blueprint_C');INVS=INVS+1;return MARKERS end
function GM:SelectNextRockSpawnPoint()
 SELECTS=SELECTS+1
 if CALLBACK then CALLBACK() end
 local i=1+(SELECTS-1)%self.RockSpawnLocations:GetArrayNum()
 local p=self.RockSpawnLocations[i]
 self.NextRockSpawnPoint=BAD_SELECTION and {X=0,Y=0,Z=0} or {X=p.X,Y=p.Y,Z=p.Z}
end
STATICS={GetStreamingLevel=function(_,w,id)assert(w==W and id==TERRAIN.StreamingId);return STREAM end}
package.preload.UEHelpers=function()return {GetKismetSystemLibrary=function()return{}end,GetGameplayStatics=function()return STATICS end}end
SPEC={persistent_level='GameMapAtlasLab',streaming_id='MapLab'}
package.preload.game_content_catalog=function()return {resolveMap=function(id)if id=='GTD_Lab' or id=='GTD_AhtenCity'then return SPEC end end}end
function StaticFindObject(path)
 assert(path=='/Script/Engine.KismetSystemLibrary:IsValid')
 return function(_,o)return o.live and not o.pendingKill end
end
function provider()return W,PC,GM,GS,REV end
function prepare()A=M.new(provider,REV);assert(A:prepare());return A end
function manual()GS.CurrentMatchPhase=5;A:beforeSpawn(PC);SPAWNS=SPAWNS+1 end
'''

CASES = [
 ('loaded streamed markers replace origin before native selector', "prepare();assert(EMPTIES==1 and WRITES==2 and SELECTS==1 and GM.NextRockSpawnPoint.X==600)"),
 ('manual request uses native selection before one caller spawn', "prepare();manual();assert(SPAWNS==1 and SELECTS==2 and GM.NextRockSpawnPoint.X==-600)"),
 ('repeat manual request has no inventory or array rebuild', "prepare();manual();manual();assert(INVS==1 and EMPTIES==1 and WRITES==2 and SELECTS==3)"),
 ('repeat prepare only verifies prior preparation', "prepare();A:prepare();assert(INVS==1 and EMPTIES==1 and SELECTS==1)"),
 ('auto respawn native selection sees repaired list', "prepare();GM:SelectNextRockSpawnPoint();assert(GM.NextRockSpawnPoint.X==-600 and INVS==1)"),
 ('stale prior array shrinks exactly', "GM.RockSpawnLocations=arr({{X=1,Y=2,Z=3},{X=4,Y=5,Z=6},{X=7,Y=8,Z=9}});prepare();assert(GM.RockSpawnLocations:GetArrayNum()==2)"),
 ('empty prior native array safely grows from first slot', "GM.RockSpawnLocations=arr();prepare();assert(WRITES==2 and GM.RockSpawnLocations:GetArrayNum()==2)"),
 ('double fractional coordinates preserved', "MARKERS[1].position={X=650.125,Y=-0.0625,Z=1.0000000001};prepare();assert(GM.NextRockSpawnPoint.Z==1.0000000001 and GM.NextRockSpawnPoint.X==650.125)"),
 ('foreign loaded terrain markers excluded', "local other=marker(42);other.level=obj('OtherLevel');other.level.OwningWorld=W;MARKERS[3]=other;prepare();assert(A.count==2)"),
 ('dead unrelated marker ignored', "MARKERS[3]=marker(42);MARKERS[3].live=false;prepare();assert(A.count==2)"),
 ('pending kill unrelated marker ignored', "MARKERS[3]=marker(42);MARKERS[3].pendingKill=true;prepare();assert(A.count==2)"),
 ('no spawn action during preparation', "prepare();assert(SPAWNS==0)"),
 ('native array append failure latches no retry', "FAIL_APPEND=true;A=M.new(provider,REV);assert(not pcall(function()A:prepare()end));assert(not pcall(function()A:prepare()end));assert(EMPTIES==1 and SELECTS==0)"),
 ('selection outside authored points rejected and latched', "BAD_SELECTION=true;A=M.new(provider,REV);assert(not pcall(function()A:prepare()end));assert(not pcall(function()A:prepare()end));assert(SELECTS==1)"),
 ('native selector context replacement rejected', "CALLBACK=function()REV=2 end;A=M.new(provider,REV);assert(not pcall(function()A:prepare()end));assert(A.prepared==false)"),
 ('native selector reentry rejected', "prepare();CALLBACK=function()assert(not pcall(function()A:beforeSpawn(PC)end))end;manual();assert(SELECTS==2)"),
 ('stop does not mutate native state and revokes callbacks', "prepare();A:stop();assert(EMPTIES==1 and GM.RockSpawnLocations:GetArrayNum()==2);assert(not pcall(function()A:prepare()end));assert(not pcall(function()A:beforeSpawn(PC)end));assert(A:status().stopped and SELECTS==1)"),
 ('status after destroyed world is scalar only', "prepare();W.live=false;GM.live=false;A:stop();local s=A:status();assert(s.stopped and s.count==2 and s.selections==1)"),
 ('status records native selection and preparation', "prepare();manual();local s=A:status();assert(s.prepared and s.count==2 and s.terrain=='GTD_Lab' and s.x==-600 and not s.failed)"),
 ('native initial Practice Ahten wrapper admitted', "W.name='GameMapPractice';TERRAIN.name='GTD_AhtenCity';TERRAIN.StreamingId='MapAhtenCity';SPEC={persistent_level='GameMapAhtenCity',streaming_id='MapAhtenCity'};MARKERS[3]=marker(0);prepare();assert(A.prepared)"),
 ('authored duplicate positions retain native weight', "MARKERS[2].position.X=600;prepare();assert(A.count==2 and GM.RockSpawnLocations[1].X==GM.RockSpawnLocations[2].X)"),
]

PRE_REJECT = {
 'guest cannot construct adapter': 'PC.authority=false',
 'remote controller cannot construct adapter': 'PC.localPC=false',
 'ordinary gameplay cannot construct adapter': 'PC.practice=false',
 'foreign GameMode rejected': "GM.class.name='GameMode_Game_C'",
 'foreign GameState rejected': "GS.class.name='GameState_Game_C'",
 'client driver rejected': "DRIVER.ServerConnection=obj('Server')",
 'too many connections rejected': 'DRIVER.ClientConnections=arr({1,2,3})',
 'wrong PC owning level world rejected': "PC.level=obj('WrongLevel');PC.level.OwningWorld=obj('OtherWorld')",
 'wrong persistent wrapper rejected': "W.name='Home'",
 'Practice wrapper does not admit other terrains': "W.name='GameMapPractice'",
 'Practice alias requires authored Ahten stream': "W.name='GameMapPractice';TERRAIN.name='GTD_AhtenCity';SPEC={persistent_level='GameMapAhtenCity',streaming_id='MapLab'}",
 'unknown terrain rejected': "TERRAIN.name='GTD_Unknown'",
 'stream pending rejected': 'STREAM.pending=true',
 'invisible stream rejected': 'STREAM.visible=false',
 'unloaded stream rejected': 'STREAM.loaded=false',
 'wrong loaded level world rejected': "LEVEL.OwningWorld=obj('OtherWorld')",
 'unexpected native tag rejected': "GM.RockSpawnPointTag='Other'",
 'no authored markers rejected before write': 'MARKERS={}',
 'missing authored marker rejected before write': 'MARKERS[2]=nil',
 'dead authored marker rejected before write': 'MARKERS[2].live=false',
 'extra current terrain marker rejected before write': 'MARKERS[3]=marker(42)',
 'wrong marker class rejected before write': "MARKERS[1].class.full='OtherClass'",
 'missing inherited tag rejected before write': 'MARKERS[1].tag=false',
 'destroying current marker rejected before write': 'MARKERS[1].destroying=true',
 'NaN coordinate rejected before write': 'MARKERS[1].position.X=0/0',
 'infinite coordinate rejected before write': 'MARKERS[1].position.Z=math.huge',
 'too many current markers rejected before write': 'for i=3,9 do MARKERS[i]=marker(i)end',
 'unexpected phase rejected before write': 'GS.CurrentMatchPhase=4',
 'unbounded prior array rejected before write': 'local t={};for i=1,9 do t[i]={X=i,Y=0,Z=0}end;GM.RockSpawnLocations=arr(t)',
}
for name, arrange in PRE_REJECT.items():
    CASES.append((name, arrange + ';assert(not pcall(prepare));assert(EMPTIES==0 and WRITES==0 and SELECTS==0)'))

POST_REJECT = {
 'revision changed': 'REV=2',
 'same-world terrain replaced': "TERRAIN.id=TERRAIN.id+100",
 'loaded level replaced': 'LEVEL.id=LEVEL.id+100',
 'GameMode replaced': 'GM.id=GM.id+100',
 'controller replaced': 'PC.id=PC.id+100',
 'GameState replaced': 'GS.id=GS.id+100',
 'driver replaced': 'DRIVER.id=DRIVER.id+100',
 'native array changed': 'GM.RockSpawnLocations=arr({{X=0,Y=0,Z=0}})',
 'phase no longer active': 'GS.CurrentMatchPhase=0',
}
for name, arrange in POST_REJECT.items():
    CASES.append(('manual rejects '+name, 'prepare();GS.CurrentMatchPhase=5;'+arrange+';assert(not pcall(function()A:beforeSpawn(PC)end));assert(SELECTS==1 and EMPTIES==1)'))
CASES.append(('manual rejects other requesting PC', "prepare();GS.CurrentMatchPhase=5;assert(not pcall(function()A:beforeSpawn(obj('OtherPC'))end));assert(SELECTS==1)"))

results=[]
for name, code in CASES:
    lua=LuaRuntime(unpack_returned_tuples=True)
    lua.execute(SETUP)
    lua.globals().M=lua.execute(SOURCE.read_text(encoding='utf-8-sig'))
    try:
        lua.execute(code)
        results.append({'name':name,'passed':True})
    except Exception as e:
        results.append({'name':name,'passed':False,'error':str(e)})
report={'source':str(SOURCE),'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'passed':sum(x['passed'] for x in results),'total':len(results),'cases':results}
print(json.dumps(report,indent=2))
raise SystemExit(0 if report['passed']==report['total'] else 1)
