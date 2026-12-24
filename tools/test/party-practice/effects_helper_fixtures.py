"""Actual effects module: exact helper receipts and event-path work counts, no UE."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE_PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/local_practice_effects.lua'
SOURCE = SOURCE_PATH.read_text(encoding='utf-8')
SETUP = r'''
function name(s)return {ToString=function()return s end}end
function object(id,kind,path,classPath)
 local o={id=id,kind=kind,path=path,alive=true,nativeAlive=true,authority=true,world=WORLD}
 function o:IsValid()return self.alive end
 function o:GetAddress()return self.id end
 function o:GetFullName()return self.kind..' '..self.path end
 function o:GetFName()return name(self.fname or self.kind)end
 function o:GetClass()
  local c={}
  function c:IsValid()return true end
  function c:GetFullName()return 'Class '..(o.classPath or classPath or '/Test/'..o.kind)end
  function c:GetFName()return name(o.kind)end
  return c
 end
 function o:GetWorld()return self.world end
 function o:HasAuthority()return self.authority end
 function o:IsActorBeingDestroyed()return self.destroying==true end
 function o:GetOwner()return self.owner end
 function o:GetInstigator()return self.instigator end
 function o:GetInstigatorCharacter()return self.instigator end
 function o:K2_GetActorRotation()return {Pitch=0,Yaw=0,Roll=0}end
 return o
end
function fn(path,body)
 return setmetatable(object(10000,'Function',path),{__call=function(_,...)return body(...)end})
end
HELPER_CLASS='/Game/Mods/OSPlusDebugPracticeEffects/ModActor.ModActor_C'
VOLLEY_CLASS='/Game/Prometheus/Characters/TempoSniper/Abilities/Volley/Proj_Volley.Proj_Volley_C'
OWNER_HOOK='/Script/Prometheus.PMPredictedActor:GetOwnerPlayerState'
registry={};hooks={};inventory={};scans=0;prints=0;fileOpens=0;restores=0;stops=0;spawns=0
WORLD=object(1,'World','/Test/GameMapPractice.GameMapPractice');WORLD.fname='GameMapPractice';WORLD.world=WORLD
PC=object(2,'PlayerController_Practice_C','/Test/PC')
function PC:IsLocalController()return true end
GM=object(3,'GameMode_Practice_C','/Test/GM')
GS=object(4,'GameState_Tutorial_C','/Test/GS')
PS=object(5,'PlayerState_Game_C','/Test/PS');PS.owner=PC
function PS:IsLocalPlayer()return true end
PAWN=object(6,'Character_Base_C','/Test/Pawn');PAWN.PlayerState=PS;PC.Pawn=PAWN;PC.PlayerState=PS
function PAWN:IsDead()return false end
function PAWN:IsLocallyControlled()return true end
KEEPER=object(7,'PMNiagaraKeeper','/Test/Keeper');KEEPER.owner=GS;GS.NiagaraKeeper=KEEPER
LIB=object(8,'KismetSystemLibrary','/Test/Kismet')
function LIB:IsStandalone()return true end
VIEW=object(9,'GameViewportClient','/Test/Viewport')
VALID=fn('/Script/Engine.KismetSystemLibrary:IsValid',function(_,o)
 return o~=nil and o:IsValid() and o.nativeAlive~=false
end)
function newHelper(id,path)
 local h=object(id,'ModActor_C',path,HELPER_CLASS)
 h.LastSucceeded=false;h.LastResult=0;h.AttemptCount=0;h.SuccessCount=0;h.owner=PC
 h.OSPlusDebug_ConfigureEffects=fn('/Test/Configure',function(self,pc)
  assert(pc==PC);self.LastSucceeded=false;self.LastResult=0
 end)
 h.OSPlusDebug_StopEffects=fn('/Test/Stop',function(self)
  stops=stops+1;self.LastSucceeded=false
 end)
 h.OSPlusDebug_RestoreFollowingEffect=fn('/Test/Restore',function(self,actor,ps,id,angle,scale)
  assert(ps==(EXPECTED_PS or PS) and id:ToString()==(EXPECTED_ID or 'VolleyProjectile') and scale.X==1)
  lastRestore={actor=actor,ps=ps,id=id:ToString(),angle=angle,scale=scale}
  restores=restores+1;self.AttemptCount=self.AttemptCount+1;self.SuccessCount=self.SuccessCount+1
  self.LastSucceeded=true;self.LastResult=1
 end)
 return h
end
HELPER=newHelper(10,'/Test/GameMapPractice.GameMapPractice:PersistentLevel.ModActor_10')
registry[HELPER.path]=HELPER;inventory={HELPER}
GAMEPLAY={GetPlayerController=function()return PC end,GetGameMode=function()return GM end,
 GetGameState=function()return GS end,
 BeginDeferredActorSpawnFromClass=function()spawns=spawns+1;return HELPER end,
 FinishSpawningActor=function()inventory={HELPER};if afterSpawn then afterSpawn()end end}
H={GetKismetSystemLibrary=function()return LIB end,GetGameplayStatics=function()return GAMEPLAY end,
 GetGameViewportClient=function()return VIEW end,FindOrAddFName=name}
function require(key)if key=='UEHelpers'then return H end;error('no standalone '..key)end
function StaticFindObject(path)
 if path=='/Script/Engine.KismetSystemLibrary:IsValid'then return VALID end
 if registry[path]then return registry[path]end
 if path:find(':OSPlus_RefreshTeamMaterials',1,true)or path:find(':OSPlus_SetProjectileTeamColor',1,true)then return nil end
 if path==HELPER_CLASS then return object(20,'BlueprintGeneratedClass',path)end
 if path:find(':',1,true)then return fn(path,function()end)end
 if path:find('HV_SlowArea_C',1,true)then return object(21,'BlueprintGeneratedClass',path)end
 return nil
end
function FindAllOf(kind)assert(kind=='Actor');scans=scans+1;return inventory end
function RegisterHook(path,hook)hooks[path]=hook end
print=function()prints=prints+1 end
io={open=function()fileOpens=fileOpens+1;return {write=function()end,close=function()end}end}
function provider()return WORLD,PC,GM,GS end
function fire(id)
 local actor=object(id,'Proj_Volley_C','/Test/Volley_'..id,VOLLEY_CLASS)
 actor.owner=PS;actor.instigator=PAWN;actor.NiagaraId=name('VolleyProjectile')
 actor.RootComponent=object(id+100000,'SceneComponent',actor.path..'.Root');actor.RootComponent.owner=actor
 hooks[OWNER_HOOK](actor)
 return actor
end
function started()
 local ok,err=M.start(provider,{})
 assert(ok,err);scanBaseline=scans;printBaseline=prints;fileBaseline=fileOpens
end
function rejected()
 fire(100);assert(restores==0);assert(M.status().failed==true)
end
'''

CASES = {
    '100 unique repairs retain exact success counters without actor inventories or logging': r'''
        started();for i=1,100 do fire(100+i)end
        local s=M.status();assert(restores==100 and s.calls==100 and s.successes==100)
        assert(s.bpAttempts==100 and s.bpSuccesses==100 and s.lastResult==1 and s.active)
        assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
    ''',
    'repeat actor is deduplicated without extra lookup inventory or file writes': r'''
        started();local a=fire(100);for i=1,30 do hooks[OWNER_HOOK](a)end
        assert(restores==1 and M.status().duplicates==30)
        assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
    ''',
    'missing helper is rejected without global fallback': r'''
        started();registry[HELPER.path]=nil;rejected();assert(scans==scanBaseline)
    ''',
    'invalid helper is rejected': r'''started();HELPER.alive=false;rejected()''',
    'native invalid helper is rejected despite wrapper validity': r'''started();HELPER.nativeAlive=false;rejected()''',
    'same path replacement address is rejected': r'''
        started();registry[HELPER.path]=newHelper(11,HELPER.path);rejected()
    ''',
    'same address replacement full name is rejected': r'''
        started();local key=HELPER.path;HELPER.path=key..'_Reused';rejected()
    ''',
    'same address and full name different exact class is rejected': r'''
        started();HELPER.classPath='/Other/ModActor.ModActor_C';rejected()
    ''',
    'foreign helper world is rejected': r'''
        started();HELPER.world=object(11,'World','/Other/World');rejected()
    ''',
    'same helper world address different full name is rejected': r'''
        started();HELPER.world=object(1,'World','/Other/World');rejected()
    ''',
    'same current world address different full name is rejected': r'''
        started();WORLD.path='/Replaced/GameMapPractice.GameMapPractice';rejected()
    ''',
    'current world address changed is rejected by admission': r'''
        started();WORLD.id=50;rejected()
    ''',
    'destroying helper is rejected': r'''started();HELPER.destroying=true;rejected()''',
    'non-authority helper is rejected': r'''started();HELPER.authority=false;rejected()''',
    'startup rejects duplicate helpers': r'''
        inventory[2]=newHelper(11,'/Test/OtherHelper');local ok=M.start(provider,{})
        assert(not ok and restores==0)
    ''',
    'startup spawns absent helper and records identity after finishing': r'''
        inventory={};started();assert(spawns==1 and scanBaseline==2)
        fire(100);assert(restores==1 and scans==scanBaseline and fileOpens==fileBaseline)
    ''',
    'post-spawn inventory rejects duplicates': r'''
        inventory={};afterSpawn=function()inventory[2]=newHelper(11,'/Test/Duplicate')end
        local ok=M.start(provider,{});assert(not ok and restores==0)
    ''',
    'post-spawn inventory rejects replacement': r'''
        inventory={};afterSpawn=function()inventory={newHelper(11,HELPER.path)}end
        local ok=M.start(provider,{});assert(not ok and restores==0)
    ''',
    'stop uses fresh helper receipt without actor inventory': r'''
        started();assert(M.stop('fixture'));assert(stops==1 and scans==scanBaseline)
        fire(100);assert(restores==0 and not M.status().active)
    ''',
    'stop rejects stale helper rather than touching replacement': r'''
        started();registry[HELPER.path]=newHelper(11,HELPER.path)
        local ok=M.stop('fixture');assert(not ok and stops==0 and scans==scanBaseline)
    ''',
    'world change skips old helper stop': r'''
        started();VIEW.world=object(99,'World','/Next/World')
        assert(M.stop('travel'));assert(stops==0 and scans==scanBaseline)
    ''',
}

def run_cases(setup=SETUP, cases=CASES):
    results = []
    for title, case in cases.items():
        lua = LuaRuntime(unpack_returned_tuples=True)
        try:
            lua.execute(setup)
            lua.globals().M = lua.execute(SOURCE)
            lua.execute(case)
            results.append({'case': title, 'pass': True})
        except Exception as exc:
            results.append({'case': title, 'pass': False, 'error': str(exc)})
    return {
        'source': str(SOURCE_PATH), 'sha256': hashlib.sha256(SOURCE.encode()).hexdigest(),
        'passed': sum(item['pass'] for item in results), 'total': len(results), 'cases': results,
    }


if __name__ == '__main__':
    output = run_cases()
    print(json.dumps(output, indent=2))
    sys.exit(0 if output['passed'] == output['total'] else 1)
