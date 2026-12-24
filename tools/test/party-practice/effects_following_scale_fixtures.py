"""AiMi native replication callbacks update only their proven managed visual."""
import json
from effects_helper_fixtures import run_cases
from effects_wall_fixtures import WALL_SETUP

SETUP=WALL_SETUP+r'''
-- Ai.Mi's orb has independent BeginPlay hooks for flight and impact.
-- Keep both callbacks, matching the UE4SS hook coordinator.
function RegisterHook(path,callback)
 registrationCount[path]=(registrationCount[path]or 0)+1
 local previous=hooks[path]
 hooks[path]=function(...)if previous then previous(...)end;callback(...)end
end
ORBC='/Game/Prometheus/Characters/MagicalPlaymaker/Abilities/PowerOrb/Proj_PowerOrb.Proj_PowerOrb_C'
CANNON='/Game/Prometheus/Characters/MagicalPlaymaker/Abilities/CrystalCannon/Proj_CrystalCannon.Proj_CrystalCannon_C'
for _,p in ipairs({ORBC,CANNON})do registry[p]=object(900,'BlueprintGeneratedClass',p)end
updates=0
registry['/Script/Engine.SceneComponent:SetWorldScale3D']=fn('/Script/Engine.SceneComponent:SetWorldScale3D',function(c,scale)
 updates=updates+1;c.scale=scale;if afterScale then afterScale(c)end
end)
HELPER.OSPlusDebug_RestoreFollowingEffect=fn('/Test/ScaledFollowing',function(self,a,ps,id,rotation,scale)
 assert(scale.X==1 and scale.Y==1 and scale.Z==1);restores=restores+1
 self.AttemptCount=self.AttemptCount+1;self.SuccessCount=self.SuccessCount+1;self.LastSucceeded=true;self.LastResult=1
 local c=object(10000+restores,'NiagaraComponent','/Following/'..restores);c.owner=KEEPER;registry[c.path]=c
 a.FollowingNiagaraComponents[1]={NiagaraComponent=c,bManageLifeSpan=true}
 self.LastFollowingComponent=c;if afterRestore then afterRestore(a,c)end
end)
function projectile(kind,address,ps,pawn)
 local orb=kind=='orb';local cls=orb and ORBC or CANNON
 local a=object(address or 600,orb and 'Proj_PowerOrb_C' or 'Proj_CrystalCannon_C','/Test/Scaled/'..(address or 600),cls)
 a.owner=ps or PS;a.instigator=pawn or PAWN;a.NiagaraId=name(orb and 'PowerOrbProjectile' or 'CannonProj')
 function a:GetOwnerPlayerState()return self.owner end
 a.RootComponent=object(700,'SceneComponent',a.path..'.Root');a.RootComponent.owner=a
 a.HitCollision=a.RootComponent;a.OriginalCollisionSize={X=2,Y=4,Z=2};a.CurrentScale={X=1.25,Y=1.25,Z=1.25}
 function a.HitCollision:K2_GetComponentScale()return {X=4,Y=6,Z=0.1}end
 a.NeedsVFXSpawn=true;a.FollowingNiagaraComponents={GetArrayNum=function(self)return #self end}
 return a
end
function event(a,name)hooks[(a.kind=='Proj_PowerOrb_C' and ORBC or CANNON)..':'..name](a)end
'''
CASES={
 'owner getter does not render before native scale initialization':r'''
  wallStarted();local a=projectile('orb');hooks[OWNER_HOOK](a);assert(restores==0)
 ''',
 'orb callback creates once assigns ProjVFX and tracks native scale':r'''
  wallStarted();local a=projectile('orb');event(a,'OnRep_CurrentScale')
  assert(restores==1 and updates==1 and a.ProjVFX.scale.X==1.25)
  a.CurrentScale={X=2,Y=2,Z=2};event(a,'OnRep_CurrentScale');assert(restores==1 and updates==2 and a.ProjVFX.scale.Z==2)
 ''',
 'cannon uses exact componentwise collision ratio and clears cosmetic latch':r'''
  wallStarted();local a=projectile('cannon');event(a,'OnRep_ModifiedArea')
  local c=HELPER.LastFollowingComponent;assert(restores==1 and updates==1 and not a.NeedsVFXSpawn)
  assert(c.scale.X==2 and c.scale.Y==1.5 and c.scale.Z==0.05)
  event(a,'ReceiveBeginPlay');assert(restores==1 and updates==1)
  a.NeedsVFXSpawn=true;event(a,'OnRep_ModifiedArea');assert(restores==1 and updates==2 and not a.NeedsVFXSpawn)
 ''',
 'Begin fallback and scale event deduplicate same projectile':r'''
  wallStarted();local a=projectile('orb');event(a,'ReceiveBeginPlay');event(a,'OnRep_CurrentScale');assert(restores==1 and updates==2)
 ''',
 'zero initial scale does not consume readiness receipt':r'''
  wallStarted();local a=projectile('orb');a.CurrentScale.X=0;event(a,'ReceiveBeginPlay');assert(restores==0)
  a.CurrentScale.X=1.25;event(a,'OnRep_CurrentScale');assert(restores==1)
 ''',
 'zero or nonfinite cannon divisor never reaches renderer':r'''
  wallStarted();local a=projectile('cannon');a.OriginalCollisionSize.Z=0;event(a,'OnRep_ModifiedArea')
  a.OriginalCollisionSize.Z=0/0;event(a,'OnRep_ModifiedArea');assert(restores==0 and a.NeedsVFXSpawn and M.status().active)
 ''',
 'foreign ProjVFX cannot be replaced or rescaled':r'''
  wallStarted();local a=projectile('orb');a.ProjVFX=object(9000,'NiagaraComponent','/Foreign')
  event(a,'OnRep_CurrentScale');assert(restores==1 and updates==0 and a.ProjVFX.path=='/Foreign')
 ''',
 'same path replacement component cannot consume earlier receipt':r'''
  wallStarted();local a=projectile('orb');event(a,'OnRep_CurrentScale');local old=a.ProjVFX
  registry[old.path]=object(9000,'NiagaraComponent',old.path);event(a,'OnRep_CurrentScale');assert(restores==1 and updates==1)
 ''',
 'native managed array replacement prevents stale component update':r'''
  wallStarted();local a=projectile('orb');event(a,'OnRep_CurrentScale')
  a.FollowingNiagaraComponents[1].NiagaraComponent=object(9000,'NiagaraComponent','/Foreign')
  event(a,'OnRep_CurrentScale');assert(updates==1)
 ''',
 'destroyed or disabled projectile never gets late scale updates':r'''
  wallStarted();local a=projectile('orb');event(a,'OnRep_CurrentScale');a.destroying=true
  event(a,'OnRep_CurrentScale');a.destroying=false;a.bDisabledAndMarkedForDestruction=true;event(a,'OnRep_CurrentScale');assert(updates==1)
 ''',
 'character replacement after native renderer prevents ProjVFX mutation':r'''
  wallStarted();local a=projectile('orb');afterRestore=function()PC.Pawn=object(9000,'Character_Base_C','/NewPawn');function PC.Pawn:IsDead()return true end end
  event(a,'OnRep_CurrentScale');assert(restores==1 and updates==0 and not a.ProjVFX)
 ''',
 'Stop after native renderer prevents receipt adoption':r'''
  wallStarted();local a=projectile('orb');afterRestore=function()M.stop('interrupted')end
  event(a,'OnRep_CurrentScale');assert(restores==1 and updates==0 and not a.ProjVFX)
 ''',
 'reentrant scale event cannot duplicate component':r'''
  wallStarted();local a=projectile('orb');afterRestore=function()event(a,'OnRep_CurrentScale')end
  event(a,'OnRep_CurrentScale');assert(restores==1 and updates==1)
 ''',
 'source-triggered updates do not scan world or log per frame':r'''
  wallStarted();local a=projectile('orb');for i=1,150 do event(a,'OnRep_CurrentScale')end
  assert(restores==1 and updates==150 and scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
 ''',
}
HOST_CASES={
 'remote current human uses managed visual and current owner':r'''
  wallStarted();local a=projectile('orb',600,RPS,RPAWN);event(a,'OnRep_CurrentScale');assert(restores==1 and updates==1)
 ''',
 'remote disconnection after first callback stops visual updates':r'''
  wallStarted();local a=projectile('orb',600,RPS,RPAWN);event(a,'OnRep_CurrentScale');REMOTE.NetConnection=nil
  event(a,'OnRep_CurrentScale');assert(restores==1 and updates==1)
 ''',
}
if __name__=='__main__':
 report=run_cases(SETUP,CASES);host=run_cases(SETUP+'\nhostSetup()\n',HOST_CASES)
 report['cases'].extend(host['cases']);report['passed']+=host['passed'];report['total']+=host['total']
 print(json.dumps(report,indent=2));raise SystemExit(int(report['passed']!=report['total']))
