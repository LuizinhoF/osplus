"""Read-only current-mesh diagnostics and bounded coordinator edge controls."""
from pathlib import Path
import ast
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

FILES = {
    'mesh': ROOT / 'mod/OmegaStrikersExplorer/scripts/local_practice_presentation.lua',
    'parity': ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_presentation.lua',
    'admission': ROOT / 'mod/OmegaStrikersExplorer/scripts/practice_adapter_context.lua',
}
SOURCES = {key: path.read_text(encoding='utf-8') for key, path in FILES.items()}
SETUP = r'''
local id=0
local function name(v)return {ToString=function()return v end}end
function obj(kind,full)
 id=id+1;local o={kind=kind,full=full or '/Test.'..kind..id,id=id,alive=true}
 function o:IsValid()return self.alive end
 function o:GetAddress()return self.id end
 function o:GetFullName()return self.kind..' '..self.full end
 function o:GetFName()return name(self.kind)end
 function o:GetClass()return self.class or CLASSES[self.kind]end
 function o:GetWorld()return self.world or WORLD end
 function o:GetOwner()return self.owner end
 function o:IsA(c)return c==CLASSES[self.kind]or self.kind=='Anim'and c==CLASSES.PMAnimInstance end
 function o:HasAuthority()return true end
 function o:IsActorBeingDestroyed()return self.destroying==true end
 return o
end
CLASSES={}
for _,kind in ipairs({'Function','Kismet','World','Viewport','PlayerController_Practice_C','GameState_Tutorial_C',
 'Character','PlayerState','Skin','SkeletalMeshComponent','PMAnimInstance','Anim','Asset','Material','Montage','Math','CharacterBase'})do
 CLASSES[kind]=obj('Class','/Class.'..kind)
 CLASSES[kind].GetFName=function()return name(kind)end
end
CLASSES.Class=obj('Class','/Class.Class')
WORLD=obj('World');PC=obj('PlayerController_Practice_C');GS=obj('GameState_Tutorial_C');GS.CurrentMatchPhase=5
PAWN=obj('Character');PS=obj('PlayerState');SKIN=obj('Skin');MESH=obj('SkeletalMeshComponent');ANIM=obj('Anim')
PC.Pawn=PAWN;PC.PlayerState=PS;PAWN.PlayerState=PS;PAWN.Mesh=MESH;PS.ChosenSkinData=SKIN
function PC:IsLocalController()return true end
function PC:IsInPracticeGameMode()return true end
function PAWN:IsLocallyControlled()return true end
function PAWN:GetSkinData()return SKIN end
function PS:IsLocalPlayer()return true end
function PS:GetPawn()return PAWN end
PAWN.bHidden=false;MESH.owner=PAWN
MESH.AnimClass=CLASSES.Anim;MESH.bHiddenInGame=false;MESH.bPauseAnims=false
MESH.bNoSkeletonUpdate=false;MESH.bOnlyAllowAutonomousTickPose=false;MESH.GlobalAnimRateScale=1
MESH.VisibilityBasedAnimTickOption=0;MESH.bEnableUpdateRateOptimizations=false
MESH.asset=obj('Asset');MESH.materials={obj('Material'),obj('Material'),obj('Material')};materialReads=0
function MESH:GetSkeletalMeshAsset()return self.asset end
function MESH:GetAnimInstance()return ANIM end
function MESH:GetAnimationMode()return 0 end
function MESH:IsVisible()return true end
function MESH:IsComponentTickEnabled()return true end
function MESH:GetNumMaterials()return #self.materials end
function MESH:GetMaterial(i)materialReads=materialReads+1;return self.materials[i+1]end
ANIM.Speed=123;ANIM.bSpecialMovementEnabled=false
function ANIM:GetOwningComponent()return MESH end
function ANIM:GetOwningActor()return PAWN end
function ANIM:GetCurrentActiveMontage()return nil end
local viewport=obj('Viewport');local mathlib=obj('Math');local kismet=obj('Kismet')
function mathlib:ClassIsChildOf(a,b)return a==CLASSES.Character and b==CLASSES.CharacterBase end
local validity=obj('Function')
setmetatable(validity,{__call=function(_,lib,o)return o~=nil and o:IsValid()end})
local paths={['/Script/Engine.KismetSystemLibrary:IsValid']=validity,
 ['/Script/Engine.Default__KismetMathLibrary']=mathlib,
 ['/Game/Prometheus/Blueprints/Core/Character_Base.Character_Base_C']=CLASSES.CharacterBase,
 ['/Script/Engine.SkeletalMeshComponent']=CLASSES.SkeletalMeshComponent,
 ['/Script/Prometheus.PMAnimInstance']=CLASSES.PMAnimInstance}
function StaticFindObject(p)assert(paths[p],'unexpected lookup '..p);return paths[p]end
local gameplay={GetPlayerController=function()return PC end,GetGameState=function()return GS end}
H={GetKismetSystemLibrary=function()return kismet end,GetGameViewportClient=function()return viewport end,
 GetGameplayStatics=function()return gameplay end}
admitted=true;hostChecks=0;soloChecks=0
function require(module)
 if module=='UEHelpers'then return H end
 if module=='local_practice_reactions'then return {}end
 if module=='practice_adapter_context'then return {
  validate=function()soloChecks=soloChecks+1;return admitted end,
  validateHost=function()hostChecks=hostChecks+1;return admitted end}end
 error('unexpected module '..module)
end
function inspect(host)return M.inspectMesh(WORLD,PC,host)end
'''

MESH_CASES = {
    'owned_mesh_readonly_false_preserved': '''local ok,r=inspect();assert(ok and r.pause==false and r.hidden==false and r.actor_hidden==false and r.speed==123 and r.anim_owned==true and r.montage=='none');assert(materialReads==2 and r.material_count==3 and r.material2==nil);for _,v in pairs(r)do assert(type(v)=='string'or type(v)=='number'or type(v)=='boolean')end''',
    'host_uses_host_admission': '''local ok=inspect(true);assert(ok and hostChecks==2 and soloChecks==0)''',
    'missing_anim_still_reports_mesh': '''ANIM=nil;local ok,r=inspect();assert(ok and r.anim_instance=='none'and r.anim_owned=='unavailable'and r.tick==true)''',
    'missing_optional_property_isolated': '''MESH.bPauseAnims=nil;setmetatable(MESH,{__index=function(_,k)if k=='bPauseAnims'then error('unavailable')end end});local ok,r=inspect();assert(ok and r.pause=='unavailable'and r.speed==123 and r.tick==true)''',
    'foreign_anim_never_reads_montage': '''ANIM.GetOwningComponent=function()return obj('SkeletalMeshComponent')end;ANIM.GetCurrentActiveMontage=function()error('must not read')end;local ok,r=inspect();assert(ok and r.anim_owned=='unavailable'and r.montage=='unavailable'and r.speed=='unavailable')''',
    'foreign_mesh_rejected_before_getters': '''MESH.owner=obj('Character');MESH.GetAnimInstance=function()error('must not read')end;assert(not inspect()and materialReads==0)''',
    'foreign_mesh_world_rejected': '''MESH.world=obj('World');assert(not inspect()and materialReads==0)''',
    'native_invalid_mesh_rejected': '''MESH.alive=false;assert(not inspect()and materialReads==0)''',
    'destroying_pawn_rejected': '''PAWN.destroying=true;assert(not inspect()and materialReads==0)''',
    'revoked_admission_rejected': '''admitted=false;assert(not inspect()and materialReads==0)''',
    'material_count_bounded': '''MESH.GetNumMaterials=function()return 99999 end;local ok,r=inspect();assert(ok and r.material_count=='unavailable'and materialReads==0)''',
    'mesh_replaced_mid_observation_discarded': '''MESH.GetMaterial=function()PAWN.Mesh=obj('SkeletalMeshComponent');return nil end;assert(not inspect())''',
    'skin_replaced_mid_observation_discarded': '''MESH.GetMaterial=function()SKIN=obj('Skin');return nil end;assert(not inspect())''',
    'admission_revoked_mid_observation_discarded': '''MESH.GetMaterial=function()admitted=false;return nil end;assert(not inspect())''',
}

tree = ast.parse((ROOT / 'tools/test/party-practice/presentation_admission_fixtures.py').read_text(encoding='utf-8'))
PARITY_SETUP = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == 'SETUP' for t in n.targets))
PARITY_EXTRA = r'''
meshReads=0;meshFailed=false;meshTriggers={}
require('local_practice_presentation').inspectMesh=function(w,p,host)
 meshReads=meshReads+1;assert(w==WORLD and p==PC and host==(ROLE=='host'))
 if meshFailed then return false,'missing mesh'end
 return true,{pause=false,tick=true}
end
function prepare(role)
 setup(role);seedSteady()
 for i=1,100 do local k,s=debug.getupvalue(P.tick,i);if k=='session'then
  s.provider=provider;s.log=function(line)meshTriggers[#meshTriggers+1]=line end;return end end
 error('missing session')
end
function snapshot()P.snapshot(function()end)end
'''
PARITY_CASES = {
    'steady_tick_has_no_mesh_reads': '''prepare('solo');for i=1,20 do tick()end;assert(meshReads==0)''',
    'refresh_edge_once_even_repeated_request': '''prepare('solo');P.requestRefresh();tick();assert(meshReads==1);for i=1,4 do P.requestRefresh();tick()end;assert(meshReads==1)''',
    'skin_change_observed_once': '''prepare('solo');P.requestRefresh();tick();PS.ChosenSkinData=object(30,'Skin /Test.New','Skin');tick();tick();assert(meshReads==2)''',
    'f6_fresh_every_time': '''prepare('solo');snapshot();snapshot();assert(meshReads==2 and providerCalls==2)''',
    'failed_edge_not_polled_f6_retries': '''prepare('solo');meshFailed=true;P.requestRefresh();tick();for i=1,5 do P.requestRefresh();tick()end;assert(meshReads==1);snapshot();assert(meshReads==2)''',
    'host_edge_and_f6_supported': '''prepare('host');P.requestRefresh();tick();tick();snapshot();assert(meshReads==2)''',
    'guest_does_not_run_authority_diagnostic': '''prepare('guest');P.requestRefresh();tick();snapshot();assert(meshReads==0)''',
    'f6_revoked_provider_rejected': '''prepare('solo');providerAllowed=false;snapshot();assert(meshReads==0)''',
    'f6_world_epoch_rejected': '''prepare('solo');WORLD.id=90;snapshot();assert(meshReads==0)''',
    'stop_clears_diagnostic_receipt': '''prepare('solo');P.requestRefresh();tick();P.stop('fixture');prepare('solo');P.requestRefresh();tick();assert(meshReads==2)''',
}

results = []
for group, cases in (('mesh', MESH_CASES), ('parity', PARITY_CASES)):
    for name, case in cases.items():
        lua = LuaRuntime(unpack_returned_tuples=True)
        try:
            if group == 'mesh':
                lua.execute(SETUP)
                lua.globals().M = lua.execute(SOURCES['mesh'])
            else:
                lua.execute(PARITY_SETUP)
                lua.globals().A = lua.execute(SOURCES['admission'])
                lua.globals().P = lua.execute(SOURCES['parity'])
                lua.execute(PARITY_EXTRA)
            lua.execute(case)
            results.append({'group': group, 'case': name, 'passed': True})
        except Exception as exc:
            results.append({'group': group, 'case': name, 'passed': False, 'error': str(exc)})
report = {'passed': all(x['passed'] for x in results), 'count': len(results), 'cases': results,
          'sha256': {key: hashlib.sha256(path.read_bytes()).hexdigest() for key, path in FILES.items()}}
print(json.dumps(report, indent=2))
if len(sys.argv) > 1:
    Path(sys.argv[1]).write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
sys.exit(0 if report['passed'] else 1)
