"""Shipping strike variants reuse the managed renderer with authored transforms."""
import json
from effects_helper_fixtures import run_cases
from effects_wall_fixtures import WALL_SETUP

SETUP=WALL_SETUP+r'''
VARIANTS={
 {'HV_Clever_Summoner_Sphere_Strike_C','/Game/Prometheus/Blueprints/Gameplay/HV_Clever_Summoner_Sphere_Strike.HV_Clever_Summoner_Sphere_Strike_C','Strike'},
 {'HV_Box_Strike_C','/Game/Prometheus/Characters/UmbrellaUser/Abilities/Strike_Umbrella_Closed/HV_Box_Strike.HV_Box_Strike_C','Strike'},
 {'Proj_StrikeProjectile_C','/Game/Prometheus/Characters/FlashySwordsman/Abilities/EnergyStrike/Proj_StrikeProjectile.Proj_StrikeProjectile_C','StrikePassive'},
 {'HV_Sphere_Strike_FlashySwordsman_C','/Game/Prometheus/Blueprints/Gameplay/HV_Sphere_Strike_FlashySwordsman.HV_Sphere_Strike_FlashySwordsman_C','Strike'},
 {'HV_XBrawl_Sphere_Strike_C','/Game/Prometheus/Blueprints/Gameplay/HV_XBrawl_Sphere_Strike.HV_XBrawl_Sphere_Strike_C','Strike'},
}
for _,spec in ipairs(VARIANTS)do registry[spec[2]]=object(900,'BlueprintGeneratedClass',spec[2])end
MATH=object(640,'KismetMathLibrary','/Script/Engine.Default__KismetMathLibrary');registry[MATH.path]=MATH
function MATH:Conv_VectorToRotator(value)
 assert(value.X==0 and value.Y==1 and value.Z==0);return {Pitch=0,Yaw=90,Roll=0}
end
HELPER.OSPlusDebug_RestoreFollowingEffect=fn('/Test/FollowingVariant',function(self,actor,ps,id,angle,scale)
 lastRestore={actor=actor,ps=ps,id=id:ToString(),angle=angle,scale=scale};restores=restores+1
 self.AttemptCount=self.AttemptCount+1;self.SuccessCount=self.SuccessCount+1;self.LastSucceeded=true;self.LastResult=1
end)
function variant(i,address,ps,pawn)
 local spec=VARIANTS[i];local a=object(address or 600,spec[1],'/Test/Variant/'..(address or 600),spec[2])
 a.owner=ps or PS;a.instigator=pawn or PAWN;a.NiagaraId=name(spec[3])
 a.HitData={NormalizedDirection={X=0,Y=1,Z=0}};a.VolumeSize={X=325,Y=999,Z=999}
 a.RootComponent=object(700+i,'SceneComponent',a.path..'.Root');a.RootComponent.owner=a
 function a:K2_GetActorRotation()return {Pitch=10,Yaw=35,Roll=2}end
 return a
end
function vfire(a)hooks[OWNER_HOOK](a)end
'''

CASES={
 'inherited Zentaro and X sphere strikes retain parent rotation scale and ID':r'''
  wallStarted();for i=4,5 do local a=variant(i,600+i);vfire(a);local r=lastRestore
   assert(r.id=='Strike'and r.angle.Yaw==90 and r.scale.X==1.3 and r.scale.Y==1.3 and r.scale.Z==1.3)
   vfire(a)
  end;assert(restores==2 and M.status().duplicates==2)
 ''',
 'Juno and Kazan use direction rotation and VolumeSize X divided by250':r'''
  wallStarted();for i=1,2 do vfire(variant(i,600+i));local r=lastRestore
   assert(r.id=='Strike'and r.angle.Yaw==90 and r.scale.X==1.3 and r.scale.Y==1.3 and r.scale.Z==1.3)
  end;assert(restores==2)
 ''',
 'Zentaro following remains actor rotation unit scale with no invented offset':r'''
  wallStarted();vfire(variant(3));assert(restores==1 and lastRestore.id=='StrikePassive')
  assert(lastRestore.angle.Pitch==10 and lastRestore.angle.Yaw==35 and lastRestore.scale.X==1)
 ''',
 'same actor notification does not duplicate managed component':r'''
  wallStarted();local a=variant(1);vfire(a);vfire(a);assert(restores==1 and M.status().duplicates==1)
 ''',
 'Kazan Begin event creates following before any overlap owner query':r'''
  wallStarted();local a=variant(2);local hook=hooks[VARIANTS[2][2]..':ReceiveBeginPlay'];assert(hook)
  hook(a);assert(restores==1);vfire(a);assert(restores==1 and M.status().duplicates==1)
 ''',
 'foreign namesake exact class is rejected':r'''
  wallStarted();local a=variant(1);a.classPath='/Game/Other/HV_Clever_Summoner_Sphere_Strike.HV_Clever_Summoner_Sphere_Strike_C'
  vfire(a);assert(restores==0 and not M.status().failed)
 ''',
 'crossed Niagara ID fails before renderer':r'''
  wallStarted();local a=variant(1);a.NiagaraId=name('StrikePassive');vfire(a)
  assert(restores==0 and M.status().failed)
 ''',
 'nonfinite or zero size cannot reach typed renderer':r'''
  wallStarted();local a=variant(2);a.VolumeSize.X=0/0;vfire(a);assert(restores==0 and M.status().failed)
 ''',
 'zero direction cannot create unorientated visual':r'''
  wallStarted();local a=variant(1);a.HitData.NormalizedDirection.Y=0;vfire(a);assert(restores==0 and M.status().failed)
 ''',
 'previous pawn and foreign world excluded':r'''
  wallStarted();vfire(variant(1,601,PS,object(99,'Character_Base_C','/Old')))
  local a=variant(2,602);a.world=object(98,'World','/Other');vfire(a);assert(restores==0)
 ''',
 'all three repeated casts add no inventories or file work':r'''
  wallStarted();for i=1,30 do vfire(variant(i%3+1,700+i))end
  assert(restores==30 and scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
 ''',
}
HOST_CASES={
 'connected remote human variants preserve authority and use its PlayerState':r'''
  wallStarted();for i=1,3 do vfire(variant(i,600+i,RPS,RPAWN));assert(lastRestore.ps==RPS)end
  assert(restores==3 and RPAWN:HasAuthority() and not RPAWN:IsLocallyControlled())
 ''',
 'disconnected remote owner is rejected':r'''
  wallStarted();REMOTE.NetConnection=nil;vfire(variant(1,600,RPS,RPAWN));assert(restores==0)
 ''',
}

if __name__=='__main__':
    report=run_cases(SETUP,CASES)
    host=run_cases(SETUP+'\nhostSetup()\n',HOST_CASES)
    report['cases'].extend(host['cases']);report['passed']+=host['passed'];report['total']+=host['total']
    print(json.dumps(report,indent=2));raise SystemExit(int(report['passed']!=report['total']))
