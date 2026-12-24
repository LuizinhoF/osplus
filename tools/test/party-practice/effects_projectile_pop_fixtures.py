"""Source-proven AiMi destruction pop and Rasmus relative lasso attachment."""
import json
from effects_helper_fixtures import run_cases
from effects_lifecycle_visuals_fixtures import SETUP as BASE

SETUP=BASE+r'''
AIMI='/Game/Prometheus/Characters/MagicalPlaymaker/Abilities/PowerOrb/Proj_PowerOrb.Proj_PowerOrb_C'
RASMUS='/Game/Prometheus/Characters/WhipFighter/Abilities/Lasso/Proj_Lasso.Proj_Lasso_C'
for _,p in ipairs({AIMI,RASMUS})do registry[p]=object(6600,'BlueprintGeneratedClass',p)end
function PS:GetHitIndicatorColor(kind)assert(kind==1);return {R=0.1,G=0.2,B=0.3,A=1}end
registry['/Script/Engine.FXSystemComponent:SetColorParameter']=fn('SetColorParameter',function(component,key,color)
 assert(key:ToString()=='TeamColor');tailColors[#tailColors+1]={component=component,color=color}
end)
function orb(id,ps,pawn)
 local a=impact('luna',id or 6601,ps,pawn,AIMI);a.PowerOrbVFXId=name('CurrentOrbPop')
 a.HitCollision=object(6700,'SphereComponent',a.path..'/HitCollision');a.HitCollision.owner=a
 function a.HitCollision:K2_GetComponentLocation()impactBoundaryAt('collision');return {X=31,Y=32,Z=33}end
 function a.HitCollision:K2_GetComponentRotation()return {Pitch=4,Yaw=5,Roll=6}end
 function a.HitCollision:K2_GetComponentScale()return {X=2,Y=3,Z=4}end
 return a
end
function pop(a)hooks[AIMI..':ReceiveBeginPlay'](a);a.destroying=true;hooks[AIMI..':ReceiveDestroyed'](a)end
function lasso(id,ps,pawn)
 local a=tail('octavia_bassdrop',id or 6800,ps,pawn);a.classPath=RASMUS
 a.VFXRoot=a.VFXSpawn;a.LassoVFXId=name('CurrentLasso');return a
end
function cast(a)hooks[RASMUS..':ReceiveBeginPlay'](a)end
'''

CASES={
 'AiMi pop uses collision world transform and current skin, preserves damage':r'''
  wallStarted();local a=orb();pop(a);assert(#impactSpawns==1 and #floorCalls==0)
  local c=impactSpawns[1];assert(c.ps==PS and c.template==PAWN.template and c.location.X==31 and c.location.Z==33)
  assert(c.rotation.Pitch==4 and c.rotation.Yaw==5 and c.rotation.Roll==6)
  assert(c.scale.X==2 and c.scale.Y==3 and c.scale.Z==4 and c.flags[1]and c.flags[2]and c.flags[3]and not c.flags[4])
  assert(tailTemplates[1].id=='CurrentOrbPop' and a.OverlapLocation.X==41);completed('aimi_orb_impact',1)
 ''',
 'AiMi repeated destruction cannot replay and missing spawn receipt cannot pop':r'''
  wallStarted();local a=orb();pop(a);hooks[AIMI..':ReceiveDestroyed'](a)
  local b=orb(6602);b.destroying=true;hooks[AIMI..':ReceiveDestroyed'](b);assert(#impactSpawns==1)
 ''',
 'AiMi guest foreign component stale pawn and unknown child are excluded':r'''
  wallStarted();local a=orb();a.authority=false;pop(a)
  a=orb(6602);a.HitCollision.owner=PAWN;pop(a)
  a=orb(6603);a.instigator=object(6999,'Character_Base_C','/Old');pop(a)
  a=orb(6604);a.classPath=AIMI..'_Unknown';pop(a);assert(#impactSpawns==0)
 ''',
 'AiMi component replacement during transform read cancels before render':r'''
  wallStarted();local a=orb();impactBoundary=function(stage)if stage=='collision'then a.HitCollision=object(6777,'SphereComponent','/Replacement');a.HitCollision.owner=a end end
  pop(a);assert(#impactSpawns==0 and M.status().projectileImpactErrors==0)
 ''',
 'AiMi missing skin template or stop during lookup cannot pop':r'''
  wallStarted();tailMissing=true;pop(orb());assert(#impactSpawns==0)
  tailMissing=false;tailBoundary=function(stage)if stage=='template'then M.stop('exit')end end
  pop(orb(6602));assert(#impactSpawns==0)
 ''',
 'Rasmus lasso attaches at relative zero with authored flags and team color':r'''
  wallStarted();local a=lasso();cast(a);assert(#tailSpawns==1 and #tailColors==1 and #tailScales==0)
  local c=tailSpawns[1];assert(c.target==a.VFXRoot and c.template==PAWN.template and c.socket=='None')
  assert(c.mode==0 and not c.destroy and c.activate and c.pool==0 and c.preCull and c.location.X==0 and c.location.Z==0)
  assert(tailColors[1].color.B==0.3 and tailTemplates[1].id=='CurrentLasso')
 ''',
 'Rasmus repeat event deduplicates but next cast resolves current skin':r'''
  wallStarted();local a=lasso();cast(a);cast(a);PAWN.template=object(6990,'NiagaraSystem','/OtherSkin');cast(lasso(6801))
  assert(#tailSpawns==2 and tailSpawns[2].template==PAWN.template)
 ''',
 'Rasmus guest missing template and cancelled session do not attach':r'''
  wallStarted();local a=lasso();a.authority=false;cast(a);tailMissing=true;cast(lasso(6801));tailMissing=false
  tailBoundary=function(stage)if stage=='template'then M.stop('exit')end end;cast(lasso(6802));assert(#tailSpawns==0)
 ''',
 'Rasmus source replacement or pawn change during lookup cancels attachment':r'''
  wallStarted();local a=lasso();tailBoundary=function(stage)if stage=='template'then a.VFXRoot=object(6899,'SceneComponent','/Replacement');a.VFXRoot.owner=a end end;cast(a)
  local b=lasso(6801);tailBoundary=function(stage)if stage=='template'then PC.Pawn=object(6999,'Character_Base_C','/Next');PC.Pawn.PlayerState=PS end end;cast(b)
  assert(#tailSpawns==0)
 ''',
 'new projectile cosmetics do no idle scans or tick callbacks':r'''
  wallStarted();pop(orb());cast(lasso());assert(not hooks[AIMI..':ReceiveTick']and not hooks[RASMUS..':ReceiveTick'])
  assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
 ''',
}

HOST_CASES={
 'AiMi and Rasmus use admitted remote pawn skin and team':r'''
  wallStarted();pop(orb(6601,RPS,RPAWN));cast(lasso(6800,RPS,RPAWN))
  assert(#impactSpawns==1 and impactSpawns[1].ps==RPS and impactSpawns[1].template==RPAWN.template)
  assert(#tailSpawns==1 and tailSpawns[1].template==RPAWN.template and tailColors[1].color.B==0.3)
 ''',
 'remote disconnect retires AiMi receipt without late rendering':r'''
  wallStarted();local a=orb(6601,RPS,RPAWN);hooks[AIMI..':ReceiveBeginPlay'](a);REMOTE.NetConnection=nil
  a.destroying=true;hooks[AIMI..':ReceiveDestroyed'](a);assert(#impactSpawns==0)
 ''',
}

if __name__=='__main__':
 result=run_cases(SETUP,CASES)
 host=run_cases(SETUP+'\nhostSetup();RPAWN.GetNiagaraTemplate=tailTemplate;RPS.GetHitIndicatorColor=PS.GetHitIndicatorColor\n',HOST_CASES)
 result['cases']+=host['cases'];result['passed']+=host['passed'];result['total']+=host['total']
 print(json.dumps(result,indent=2));raise SystemExit(result['passed']!=result['total'])
