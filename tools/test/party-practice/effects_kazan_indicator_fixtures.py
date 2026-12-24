"""Kazan's closed Strike indicator: actual Lua route and native lifetime contract."""
import json
from effects_helper_fixtures import run_cases
from effects_wall_fixtures import WALL_SETUP

SETUP = WALL_SETUP + r'''
BOX='/Game/Prometheus/Characters/UmbrellaUser/Abilities/Strike_Umbrella_Closed/HV_Box_Strike.HV_Box_Strike_C'
BOX_EVENT=BOX..':ForceInitialOffset_Multicast'
registry[BOX]=object(5000,'BlueprintGeneratedClass',BOX)
INDICATOR=object(5001,'Class','/Script/Prometheus.PMHitIndicator');registry[INDICATOR.path]=INDICATOR
MATH=object(5002,'KismetMathLibrary','/Script/Engine.Default__KismetMathLibrary');registry[MATH.path]=MATH
function PAWN:IsFullyInitialized()return true end
function GAMEPLAY:IsValid()return true end
indicatorSpawns={};indicatorFinishes={};indicatorAttaches={};indicatorDestroys=0
function step(stage,actor)if boundary then boundary(stage,actor)end end
function MATH:MakeTransform(location,rotation,scale)
 step('transform');return {Translation=location,Rotation=rotation,Scale3D=scale}
end
function GAMEPLAY:BeginDeferredActorSpawnFromClass(context,cls,transform,collision,owner)
 assert(cls==INDICATOR)
 local i=object(5100+#indicatorSpawns,'PMHitIndicator','/Test/Indicator'..#indicatorSpawns,'/Script/Prometheus.PMHitIndicator')
 i.owner=wrongOwner and PAWN or owner;i.Size={X=0,Y=0,Z=0}
 function i:K2_AttachToActor(parent,socket,locationRule,rotationRule,scaleRule,weld)
  indicatorAttaches[#indicatorAttaches+1]={self=self,parent=parent,socket=socket:ToString(),rules={locationRule,rotationRule,scaleRule},weld=weld}
  step('attach',self)
 end
 function i:K2_DestroyActor()indicatorDestroys=indicatorDestroys+1;self.alive=false end
 indicatorSpawns[#indicatorSpawns+1]={context=context,cls=cls,transform=transform,collision=collision,owner=owner,result=i}
 step('spawn',i);if emptySpawn then return nil end;return i
end
function GAMEPLAY:FinishSpawningActor(indicator,transform)
 indicatorFinishes[#indicatorFinishes+1]={self=indicator,transform=transform,size={X=indicator.Size.X,Y=indicator.Size.Y,Z=indicator.Size.Z}}
 step('finish',indicator);if wrongFinish then return PAWN end;return indicator
end
function box(id,ps,pawn)
 local a=object(id or 5200,'HV_Box_Strike_C','/Test/Box'..(id or 5200),BOX)
 a.owner=ps or PS;a.instigator=pawn or PAWN;a.VolumeSize={X=337.25,Y=133.5,Z=80}
 function a:GetOwnerPlayerState()return self.owner end
 function a:K2_GetActorLocation()step('location');return {X=7,Y=11,Z=13}end
 function a:K2_GetActorRotation()step('rotation');return {Pitch=2,Yaw=17,Roll=3}end
 function a:ReceiveBeginPlay()error('must not replay gameplay')end
 function a:ForceInitialOffset_Multicast()error('must not replay native offset')end
 function a:K2_AttachToActor()error('must not alter hit volume attachment')end
 function a:K2_DestroyActor()error('must not destroy hit volume')end
 return a
end
function indicatorFire(a)hooks[BOX_EVENT](a or box())end
function okay(n)
 local s=M.status();assert(s.active and s.visualErrors==0,s.visualError)
 assert(s.kazanStrikeIndicators==n and #indicatorSpawns==n)
 assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
end
'''

CASES = {
    'closed Strike uses native rectangle defaults current size transform owner and exact attach rules': r'''
      wallStarted();local a=box();indicatorFire(a);okay(1)
      local call=indicatorSpawns[1];assert(call.context==a and call.owner==PS and call.collision==1)
      assert(call.transform.Translation.X==7 and call.transform.Rotation.Yaw==17 and call.transform.Scale3D.Z==1)
      assert(indicatorFinishes[1].size.X==337.25 and indicatorFinishes[1].size.Y==133.5 and indicatorFinishes[1].size.Z==80)
      assert(a.SpawnedIndicator==call.result and a.VolumeSize.X==337.25)
      local attach=indicatorAttaches[1];assert(attach.self==a.SpawnedIndicator and attach.parent==a and attach.socket=='None')
      assert(attach.rules[1]==2 and attach.rules[2]==1 and attach.rules[3]==1 and not attach.weld)
      assert(indicatorDestroys==0 and M.status().kazanStrikeIndicatorOutcome=='created')
    ''',
    'repeated offset callbacks do not duplicate native indicator': r'''
      wallStarted();local a=box();indicatorFire(a);for i=1,20 do indicatorFire(a)end;okay(1)
      assert(#indicatorFinishes==1 and #indicatorAttaches==1 and M.status().visualDuplicates==20)
    ''',
    'existing native indicator is preserved': r'''
      wallStarted();local a=box();a.SpawnedIndicator=object(5300,'PMHitIndicator','/Existing');indicatorFire(a)
      okay(0);assert(a.SpawnedIndicator.id==5300 and M.status().kazanStrikeIndicatorOutcome=='already_present')
    ''',
    'distinct casts use independently authored sizes': r'''
      wallStarted();indicatorFire(box());local a=box(5201);a.VolumeSize={X=700,Y=300,Z=100};indicatorFire(a);okay(2)
      assert(indicatorFinishes[2].size.X==700 and indicatorFinishes[1].size.X==337.25)
    ''',
    'guest proxy never supplements replicated native indicator': r'''
      wallStarted();local a=box();a.authority=false;indicatorFire(a);okay(0)
    ''',
    'unrelated open Strike does not enter closed rectangle recipe': r'''
      wallStarted();local a=box();a.classPath='/Game/Prometheus/Blueprints/Gameplay/HV_Sphere_Strike.HV_Sphere_Strike_C';indicatorFire(a);okay(0)
    ''',
    'stale world owner pawn and disabled actor are rejected': r'''
      wallStarted();local a=box();a.world=object(5300,'World','/Other');indicatorFire(a)
      a=box(5201);a.owner=object(5301,'PlayerState_Game_C','/OtherPS');indicatorFire(a)
      a=box(5202);a.instigator=object(5302,'Character_Base_C','/OldPawn');indicatorFire(a)
      a=box(5203);a.bDisabledAndMarkedForDestruction=true;indicatorFire(a);okay(0)
    ''',
    'uninitialized current pawn cannot create indicator': r'''
      wallStarted();function PAWN:IsFullyInitialized()return false end;indicatorFire(box());okay(0)
    ''',
    'invalid size disables only rectangle repair before spawning': r'''
      wallStarted();local a=box();a.VolumeSize.X=0;indicatorFire(a)
      assert(#indicatorSpawns==0 and M.status().visualErrors==1 and M.status().active)
      indicatorFire(box(5201));assert(#indicatorSpawns==0);fire(6000);assert(restores==1)
    ''',
    'missing native class fails before spawning without asset reload': r'''
      wallStarted();registry[INDICATOR.path]=nil;indicatorFire(box());assert(#indicatorSpawns==0 and M.status().visualErrors==1)
    ''',
    'empty spawn is contained without finishing or retrying': r'''
      wallStarted();emptySpawn=true;local a=box();indicatorFire(a);indicatorFire(a)
      assert(#indicatorSpawns==1 and #indicatorFinishes==0 and indicatorDestroys==0 and M.status().visualErrors==1)
    ''',
    'wrong spawn owner is retired before construction finish': r'''
      wallStarted();wrongOwner=true;indicatorFire(box())
      assert(#indicatorSpawns==1 and #indicatorFinishes==0 and indicatorDestroys==1 and M.status().active)
    ''',
    'wrong finish identity never replaces native retained indicator': r'''
      wallStarted();wrongFinish=true;local a=box();indicatorFire(a)
      assert(#indicatorFinishes==1 and #indicatorAttaches==0 and indicatorDestroys==1 and a.SpawnedIndicator==nil)
    ''',
    'native destruction owns lifetime through retained SpawnedIndicator': r'''
      wallStarted();local a=box();indicatorFire(a);okay(1)
      a.SpawnedIndicator:K2_DestroyActor();assert(indicatorDestroys==1 and not a.SpawnedIndicator:IsValid())
      indicatorFire(a);assert(#indicatorSpawns==1)
    ''',
    'stop during transform prevents any actor creation': r'''
      wallStarted();boundary=function(stage)if stage=='transform'then M.stop('test')end end;indicatorFire(box())
      assert(#indicatorSpawns==0 and not M.status().active)
    ''',
    'stop during deferred spawn retires partial visual once': r'''
      wallStarted();boundary=function(stage)if stage=='spawn'then M.stop('test')end end;indicatorFire(box())
      assert(#indicatorSpawns==1 and #indicatorFinishes==0 and indicatorDestroys==1 and not M.status().active)
    ''',
    'pawn replacement during construction finish cancels attachment': r'''
      wallStarted();boundary=function(stage)if stage=='finish'then PC.Pawn=object(5400,'Character_Base_C','/NextPawn')end end
      indicatorFire(box());assert(#indicatorFinishes==1 and #indicatorAttaches==0 and indicatorDestroys==1)
    ''',
    'host also restores current connected remote human rectangle locally': r'''
      wallStarted();local a=box(5500,RPS,RPAWN);indicatorFire(a);okay(1)
      assert(indicatorSpawns[1].owner==RPS and a.SpawnedIndicator~=nil)
    ''',
    'disconnected remote owner is rejected': r'''
      wallStarted();DRIVER.ClientConnections={GetArrayNum=function()return 0 end};indicatorFire(box(5500,RPS,RPAWN));okay(0)
    ''',
}

if __name__ == '__main__':
    normal = {k: v for k, v in CASES.items() if not k.startswith(('host ', 'disconnected '))}
    host = {k: v for k, v in CASES.items() if k not in normal}
    output = run_cases(SETUP, normal)
    hosts = run_cases(SETUP + '\nhostSetup()\n', host)
    output['cases'].extend(hosts['cases'])
    output['passed'] += hosts['passed']
    output['total'] += hosts['total']
    print(json.dumps(output, indent=2))
    raise SystemExit(0 if output['passed'] == output['total'] else 1)
