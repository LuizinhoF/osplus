"""Real effects coordinator: native SetTeamColor arguments and exact event scope."""
import hashlib
import json
from effects_helper_fixtures import LuaRuntime, SOURCE
from effects_wall_fixtures import WALL_SETUP

SETUP=r'''
BASE='/Game/Prometheus/Blueprints/Core/Projectile_Base.Projectile_Base_C'
CANNON='/Game/Prometheus/Characters/MagicalPlaymaker/Abilities/CrystalCannon/Proj_CrystalCannon.Proj_CrystalCannon_C'
MATERIAL_ROOT='/Game/Prometheus/Materials/Shared/'
SCALAR={
 swarm='/Game/Prometheus/Characters/EmpoweringEnchanter/Abilities/Swarm/Proj_Swarm.Proj_Swarm_C',
 trap='/Game/Prometheus/Blueprints/Trainings/Passive/HV_TrapMasterTrap.HV_TrapMasterTrap_C',
 familiar='/Game/Prometheus/Characters/CleverSummoner/Abilities/HV_Familiar.HV_Familiar_C',
 seed='/Game/Prometheus/Characters/Healer/Abilities/Secondary/HV_Seed.HV_Seed_C',
 arc='/Game/Prometheus/Characters/Shieldz/Abilities/Beam/HV_ArcBeam.HV_ArcBeam_C',
}
for _,p in ipairs({BASE,CANNON})do registry[p]=object(710,'BlueprintGeneratedClass',p)end
for _,p in pairs(SCALAR)do registry[p]=object(710,'BlueprintGeneratedClass',p)end
for _,n in ipairs({'M_Team_Temp','M_Team_Temp_Checkered','M_Spirit_Temp','M_Team_Temp_2'})do
 local p=MATERIAL_ROOT..n..'.'..n;registry[p]=object(711,'Material',p)
end
for _,p in ipairs({'/Game/Prometheus/Rock/RockMain/Meshes/M_Fireball.M_Fireball',
 '/Game/Prometheus/Maps/EnvironmentArt/ArenaMain4/Arena/Materials/HealerSecondaryMaterial.HealerSecondaryMaterial',
 '/Game/Prometheus/Maps/EnvironmentArt/Debug_Materials/EnvironmentDebug_Red.EnvironmentDebug_Red'})do registry[p]=object(711,'Material',p)end
registry['/Script/Engine.PrimitiveComponent']=object(712,'Class','/Script/Engine.PrimitiveComponent')
function PS:GetHitIndicatorColor(kind)assert(kind==1);return {R=0.1,G=0.3,B=0.7,A=0.9}end
function PS:GetTeamColor()return {R=self.red or 0,G=1,B=1,A=1}end
function PS:GetRelationshipToLocalPlayer()return self.relationship or 1 end
function PAWN:IsFullyInitialized()return true end
materialCalls={}
MATERIAL_HELPER=HELPER_CLASS..':OSPlus_SetProjectileTeamColor'
registry[MATERIAL_HELPER]=fn(MATERIAL_HELPER,function(helper,actor,ps,material,alpha)
 assert(helper==HELPER)
 materialCalls[#materialCalls+1]={actor=actor,ps=ps,material=material,alpha=alpha}
 helper.ProjectileMaterialsSucceeded=not materialReject;helper.ProjectileMaterialsResult=materialReject and 19 or 1
 helper.ProjectileMaterialsCount=componentCount or 2
 if materialBoundary then materialBoundary()end
end)
function colored(id,path,ps,pawn)
 local a=object(id,'Projectile_C','/Test/Colored_'..id,path or '/Game/Derived/DifferentProjectile_C')
 a.owner=ps or PS;a.instigator=pawn or PAWN
 function a:IsA(cls)return self.unrelated~=true and(cls.path==BASE or cls.path==self.classPath or cls.path==path)end
 return a
end
function materialEvent(actor,alpha,checker,key)hooks[(key=='cannon' and CANNON or BASE)..':SetTeamColor'](actor,alpha,checker)end
function materialStarted()wallStarted();assert(hooks[BASE..':SetTeamColor'] and hooks[CANNON..':SetTeamColor'])end
function noMaterial()assert(#materialCalls==0 and M.status().active)end
scalarCalls={}
for _,row in ipairs({
 {'/Script/Engine.PrimitiveComponent:CreateDynamicMaterialInstance','create'},
 {'/Script/Engine.PrimitiveComponent:SetMaterial','set'},
 {'/Script/Engine.MaterialInstanceDynamic:SetVectorParameterValue','color'},
 {'/Script/Engine.MeshComponent:SetScalarParameterValueOnMaterials','tint'},
 {'/Script/Engine.SceneComponent:SetVisibility','show'},
})do registry[row[1]]=fn(row[1],function(receiver,...)
 local args={...};scalarCalls[#scalarCalls+1]={kind=row[2],receiver=receiver,args=args}
 if scalarBoundary then scalarBoundary(row[2],receiver)end
 if row[2]=='create'then return object(771,'MaterialInstanceDynamic','/Test/DynamicMaterial')end
end)end
function scalar(kind,ps,pawn)
 local a=colored(750,SCALAR[kind],ps,pawn)
 for _,field in ipairs({'TeamIndicator','ArcLarge','SK_CleverSummoner_Blob_Default','SkeletalMesh','ArrowMesh1','ArrowMesh2'})do
  local c=object(751,'StaticMeshComponent',a.path..'.'..field);c.owner=a
  function c:IsA(cls)return cls==registry['/Script/Engine.PrimitiveComponent']end;a[field]=c
 end
 return a
end
function scalarEvent(kind,actor,fn)hooks[SCALAR[kind]..':'..(fn or 'SetTeamColor')](actor)end
'''
CASES={
 'inherited native event passes alpha and authored default material':r'''
  materialStarted();local a=colored(730);materialEvent(a,0.375,false)
  assert(#materialCalls==1 and materialCalls[1].actor==a and materialCalls[1].ps==PS and materialCalls[1].alpha==0.375)
  assert(materialCalls[1].material.path==MATERIAL_ROOT..'M_Team_Temp.M_Team_Temp')
 ''',
 'checker flag selects exact alternate and repeat events preserve new payload':r'''
  materialStarted();local a=colored(730);materialEvent(a,0.5,true);materialEvent(a,0.25,false)
  assert(#materialCalls==2 and materialCalls[1].material.path:find('Checkered',1,true) and materialCalls[2].alpha==0.25)
 ''',
 'Cannon override preserves Spirit material and ignores inherited arguments':r'''
  materialStarted();local a=colored(730,CANNON);materialEvent(a,0.25,true,'cannon')
  assert(#materialCalls==1 and materialCalls[1].alpha==1 and materialCalls[1].material.path==MATERIAL_ROOT..'M_Spirit_Temp.M_Spirit_Temp')
 ''',
 'other class cannot use Cannon override recipe':r'''
  materialStarted();materialEvent(colored(730),0.25,true,'cannon');noMaterial()
 ''',
 'unrelated actor cannot use inherited recipe':r'''
  materialStarted();local a=colored(730);a.unrelated=true;materialEvent(a,1,false);noMaterial()
 ''',
 'non-authority guest execution remains native':r'''
  materialStarted();local a=colored(730);a.authority=false;materialEvent(a,1,false);noMaterial()
 ''',
 'old pawn and foreign world excluded':r'''
  materialStarted();local a=colored(730,nil,PS,object(800,'Character_Base_C','/Old/Pawn'));materialEvent(a,1,false)
  a.instigator=PAWN;a.world=object(900,'World','/Other');materialEvent(a,1,false);noMaterial()
 ''',
 'destroying disabled and natively invalid actors rejected':r'''
  materialStarted();local a=colored(730);a.destroying=true;materialEvent(a,1,false)
  a.destroying=false;a.bDisabledAndMarkedForDestruction=true;materialEvent(a,1,false)
  a.bDisabledAndMarkedForDestruction=false;a.nativeAlive=false;materialEvent(a,1,false);noMaterial()
 ''',
 'nonfinite and wrong typed source parameters rejected':r'''
  materialStarted();local a=colored(730);materialEvent(a,0/0,false);materialEvent(a,1/0,false);materialEvent(a,1,0);noMaterial()
 ''',
 'source class loading and helper reuse do not introduce per-event inventories or logging':r'''
  materialStarted();for i=1,40 do materialEvent(colored(730+i),1,false)end
  assert(#materialCalls==40 and scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
  assert(M.status().projectileMaterialCoverage:find('base:40/40/80/0/0',1,true))
 ''',
 'typed helper rejection isolates recipe and does not touch gameplay':r'''
  materialStarted();materialReject=true;local a=colored(730);materialEvent(a,1,false);materialEvent(a,1,false)
  assert(#materialCalls==1 and M.status().active and M.status().projectileMaterialCoverage:find('base:1/0/0/0/1:disabled',1,true))
 ''',
 'missing source material isolates only the exact failed recipe':r'''
  materialStarted();registry[MATERIAL_ROOT..'M_Team_Temp.M_Team_Temp']=nil;materialEvent(colored(730),1,false)
  materialEvent(colored(731,CANNON),1,false,'cannon');assert(#materialCalls==1 and M.status().active)
 ''',
 'Stop during native dispatch is not reported as a current successful repair':r'''
  materialStarted();materialBoundary=function()M.stop('reentrant')end;materialEvent(colored(730),1,false)
  assert(#materialCalls==1 and not M.status().active and M.status().projectileMaterialCoverage:find('base:1/0',1,true))
 ''',
 'callback recursion does not cause duplicate material reconstruction':r'''
  materialStarted();local a=colored(730);materialBoundary=function()materialEvent(a,1,false)end;materialEvent(a,1,false);assert(#materialCalls==1)
 ''',
 'events after Stop cannot mutate old materials':r'''
  materialStarted();M.stop('test');materialEvent(colored(730),1,false);assert(#materialCalls==0)
 ''',
 'uncertain native hook registration is not retried after restarting':r'''
  local reg=RegisterHook;function RegisterHook(p,f)if p==BASE..':SetTeamColor'then attempts=(attempts or 0)+1;error('unknown hook outcome')end;return reg(p,f)end
  wallStarted();assert(attempts==1);M.stop('test');wallStarted();assert(attempts==1)
 ''',
 'Era full charge uses the base material and full alpha through the typed loop':r'''
  materialStarted();scalarEvent('swarm',scalar('swarm'),'SetTeamColorFullCharge')
  assert(#materialCalls==1 and materialCalls[1].alpha==1 and materialCalls[1].material.path==MATERIAL_ROOT..'M_Team_Temp.M_Team_Temp')
 ''',
 'Era enemy arrows retain native relationship gate and two exact receivers':r'''
  materialStarted();local a=scalar('swarm');scalarEvent('swarm',a);assert(#scalarCalls==0)
  PS.relationship=3;scalarEvent('swarm',a);assert(#scalarCalls==4)
  assert(scalarCalls[1].receiver==a.ArrowMesh1 and scalarCalls[2].receiver==a.ArrowMesh2)
  assert(scalarCalls[1].args[1] and not scalarCalls[1].args[2] and scalarCalls[3].args[2].path:find('M_Fireball',1,true))
 ''',
 'Trap and Asher Arc use exact component and material source for hit color':r'''
  materialStarted();local trap=scalar('trap');scalarEvent('trap',trap);local arc=scalar('arc');scalarEvent('arc',arc)
  assert(#scalarCalls==6 and scalarCalls[1].receiver==trap.TeamIndicator and scalarCalls[4].receiver==arc.ArcLarge)
  assert(scalarCalls[1].args[2].path==MATERIAL_ROOT..'M_Team_Temp_2.M_Team_Temp_2')
  assert(scalarCalls[4].args[2].path==MATERIAL_ROOT..'M_Team_Temp.M_Team_Temp')
  assert(scalarCalls[2].args[1]:ToString()=='Color' and scalarCalls[2].args[2].B==0.7)
 ''',
 'Juno familiar retains skin mesh EnemyTint scalar from team color':r'''
  materialStarted();PS.red=0.45;local a=scalar('familiar');scalarEvent('familiar',a)
  assert(#scalarCalls==4 and scalarCalls[4].kind=='tint' and scalarCalls[4].receiver==a.SK_CleverSummoner_Blob_Default)
  assert(scalarCalls[4].args[1]:ToString()=='EnemyTint' and scalarCalls[4].args[2]==0.45)
 ''',
 'audited Juno data-only skin child uses inherited body without a second hook':r'''
  materialStarted();local a=scalar('familiar');a.classPath='/Game/Prometheus/Characters/CleverSummoner/Abilities/HV_Familiar_SummerSplash.HV_Familiar_SummerSplash_C'
  scalarEvent('familiar',a);assert(#scalarCalls==4 and scalarCalls[4].receiver==a.SK_CleverSummoner_Blob_Default)
 ''',
 'unreviewed Juno descendant remains outside exact source contract':r'''
  materialStarted();local a=scalar('familiar');a.classPath='/Game/Other/HV_Familiar_Different.HV_Familiar_Different_C'
  scalarEvent('familiar',a);assert(#scalarCalls==0)
 ''',
 'Healer seed source selects exact native ally/enemy material from red channel':r'''
  materialStarted();local a=scalar('seed');scalarEvent('seed',a);PS.red=1;scalarEvent('seed',a)
  assert(#scalarCalls==8 and scalarCalls[4].receiver==a.SkeletalMesh and scalarCalls[4].args[2].path:find('HealerSecondaryMaterial',1,true))
  assert(scalarCalls[8].args[2].path:find('EnvironmentDebug_Red',1,true))
 ''',
 'scalar source rejects foreign component without touching materials':r'''
  materialStarted();local a=scalar('trap');a.TeamIndicator.owner=PAWN;scalarEvent('trap',a)
  assert(#scalarCalls==0 and M.status().active and M.status().projectileMaterialCoverage:find('trap:1/0/0/0/1:disabled',1,true))
 ''',
 'Stop within scalar material creation prevents subsequent parameter or mesh writes':r'''
  materialStarted();scalarBoundary=function()M.stop('reentrant')end;scalarEvent('familiar',scalar('familiar'))
  assert(#scalarCalls==1 and not M.status().active and M.status().projectileMaterialCoverage:find('familiar:1/0/0/1/0',1,true))
 ''',
 'same-world pawn replacement during scalar creation aborts without disabling family':r'''
  materialStarted();scalarBoundary=function()
   local replacement=object(999,'Character_Base_C','/Replacement');replacement.PlayerState=PS
   function replacement:IsDead()return false end;function replacement:IsLocallyControlled()return true end
   function replacement:IsFullyInitialized()return true end;PC.Pawn=replacement
  end
  scalarEvent('familiar',scalar('familiar'));assert(#scalarCalls==1)
  assert(M.status().projectileMaterialCoverage:find('familiar:1/0/0/1/0',1,true))
 ''',
}
HOST_CASES={
 'connected roster remote human receives its own hit color':r'''
  materialStarted();materialEvent(colored(730,nil,RPS,RPAWN),1,false);assert(#materialCalls==1 and materialCalls[1].ps==RPS)
 ''',
 'disconnected remote actor rejected even with live owner wrappers':r'''
  materialStarted();DRIVER.ClientConnections={GetArrayNum=function()return 0 end};materialEvent(colored(730,nil,RPS,RPAWN),1,false);noMaterial()
 ''',
 'remote roster mismatch rejected':r'''
  materialStarted();GS.PlayerArray={PS,GetArrayNum=function(self)return #self end};materialEvent(colored(730,nil,RPS,RPAWN),1,false);noMaterial()
 ''',
 'native callback roster loss invalidates successful receipt':r'''
  materialStarted();materialBoundary=function()GS.PlayerArray={PS,GetArrayNum=function(self)return #self end}end
  materialEvent(colored(730,nil,RPS,RPAWN),1,false);assert(#materialCalls==1 and M.status().projectileMaterialCoverage:find('base:1/0/0/1/0',1,true))
 ''',
}
def run():
 results=[]
 for host,cases in ((False,CASES),(True,HOST_CASES)):
  for title,code in cases.items():
   try:
    lua=LuaRuntime(unpack_returned_tuples=True);lua.execute(WALL_SETUP+('\nhostSetup()' if host else '')+SETUP)
    lua.globals().M=lua.execute(SOURCE);lua.execute(code);results.append(dict(case=title,passed=True))
   except Exception as error:results.append(dict(case=title,passed=False,error=str(error)))
 result=dict(sourceSha256=hashlib.sha256(SOURCE.encode()).hexdigest(),passed=sum(x['passed'] for x in results),total=len(results),cases=results)
 print(json.dumps(result,indent=2));return int(result['passed']!=result['total'])
if __name__=='__main__':raise SystemExit(run())
