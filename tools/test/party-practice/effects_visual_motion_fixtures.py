"""Nao/Dubu configure native cosmetic motion once, from their real spawn events."""
import json
from effects_helper_fixtures import run_cases
from effects_roster_fixtures import ROSTER_SETUP

SETUP=ROSTER_SETUP+r'''
MOTION={
 nao_hover={path='/Game/Prometheus/Characters/Healer/Abilities/Primary/HV_GrowingBomb.HV_GrowingBomb_C',field='SM_Healer_Default_Props',value='DroneCicle',method='ConfigureDroneHover'},
 dubu_log_roll={path='/Game/Prometheus/Characters/StalwartProtector/Abilities/Flay/Proj_Flay.Proj_Flay_C',field='LogMeshVisual',value='RotationSpeed',method='ConfigureVelocityRoll'}}
for key,r in pairs(MOTION)do registry[r.path]=object(6100,'BlueprintGeneratedClass',r.path)end
function PAWN:IsFullyInitialized()return true end
local driverBegin=GAMEPLAY.BeginDeferredActorSpawnFromClass
function GAMEPLAY:BeginDeferredActorSpawnFromClass(world,cls,identity,collision,owner)
 local d=driverBegin(self,world,cls,identity,collision,owner)
 for _,method in ipairs({'ConfigureDroneHover','ConfigureVelocityRoll','ConfigureDroneHoverWithEffect'})do
  d[method]=fn('/Test/Driver:'..method,function(self,target,value,...)
   assert(select('#',...)==(method=='ConfigureDroneHoverWithEffect' and 1 or 0),'Lua validation callback leaked into native parameters')
   assert(target.kind=='StaticMeshComponent' and target.owner==self.owner)
   if target.collision or rejectDriver then self:K2_DestroyActor();return false end
   self.Active=true;driverCalls[#driverCalls+1]={driver=self,method=method,target=target,args={value}}
   record('driverConfigure',self,target,method,value);return true
  end)
 end
 return d
end
function motionActor(key,id,ps,pawn)
 local r=MOTION[key];local a=object(id or 6200,r.path:match('%.([^%.]+)$'),'/Test/Motion'..(id or 6200),r.path)
 a.owner=ps or PS;a.instigator=pawn or PAWN;a.key=key
 function a:GetOwnerPlayerState()return self.owner end
 a[r.value]=key=='nao_hover' and .25 or -1.375
 local c=component(a,r.field,'StaticMeshComponent');c.scale={X=4,Y=5,Z=.75};c.relative={X=3,Y=4,Z=5}
 a.RootComponent=component(a,'NativeRoot','SphereComponent')
 if key=='nao_hover'then
  component(a,'VFXSpawn');component(a,'DroneSpawn','TimelineComponent')
  a.InitialLifeSpan=4;a['Template Id']=name('GrowingBomb');a.DroneVFXId=name('GrowingBombDrone')
 end
 function a:ReceiveTick()error('Lua must not replay original Tick')end
 function a:DroneTick()error('Lua must not replay original DroneTick')end
 function a:SetActorScale3D()error('must preserve gameplay size')end
 return a
end
function motionFire(a)hooks[MOTION[a.key].path..':ReceiveBeginPlay'](a)end
local originalMotionSpawn=registry[SPAWN_PATH]
registry[SPAWN_PATH]=fn(SPAWN_PATH,function(...)
 local c=originalMotionSpawn(...);local args={...}
 if c then c.parent=args[3];function c:GetAttachParent()return self.parent end end
 return c
end)
registry['/Script/Engine.FXSystemComponent:SetFloatParameter']=fn('/Script/Engine.FXSystemComponent:SetFloatParameter',function(c,key,value)record('floatParameter',c,key:ToString(),value)end)
registry['/Script/Engine.TimelineComponent:Play']=fn('/Script/Engine.TimelineComponent:Play',function(c)record('timelinePlay',c)end)
registry[MOTION.nao_hover.path..':SFX_Bomb']=fn(MOTION.nao_hover.path..':SFX_Bomb',function(a)a.Ak_Bomb=component(a,'Ak_Bomb','AkComponent');record('naoAudio',a)end)
registry['/Script/Engine.ActorComponent:K2_DestroyComponent']=fn('/Script/Engine.ActorComponent:K2_DestroyComponent',function(c,who)assert(c==who);c.destroying=true;record('effectDestroy',c)end)
function motionStarted(host)
 rosterStarted(host)
 for key in pairs(MOTION)do assert(not M.status().visualCoverage:find(key..':0:disabled',1,true))end
end
'''

NAO_APPEARANCE_CASES={
 'Nao restores both source attachments with lifetime and only the authored team-color application':r'''
  motionStarted();local a=motionActor('nao_hover');a.InitialLifeSpan=6.25;motionFire(a);visualOkay(1)
  assert(#wallSpawns==2 and wallSpawns[1].target==a.VFXSpawn and wallSpawns[2].target==a.SM_Healer_Default_Props)
  for _,r in ipairs(wallSpawns)do assert(r.destroy and r.activate and r.preCull and r.pool==0 and r.mode==0)end
  assert(count('floatParameter')==2 and count('nativeTeam')==1 and count('timelinePlay')==1 and count('naoAudio')==1)
  local ids={};for _,e in ipairs(events)do
   if e.kind=='template'then ids[#ids+1]=e.args[2]end
   if e.kind=='floatParameter'then assert(e.args[2]=='LifeSpan' and e.args[3]==6.25)end
  end
  assert(ids[1]=='GrowingBomb' and ids[2]=='GrowingBombDrone')
 ''',
 'Nao culled visuals keep native audio and arrival without retrying emitted systems':r'''
  motionStarted();culled=true;local a=motionActor('nao_hover');motionFire(a);visualOkay(1);motionFire(a)
  assert(#wallSpawns==2 and count('naoAudio')==1 and count('timelinePlay')==1 and #driverCalls==1)
  assert(driverCalls[1].method=='ConfigureDroneHover' and M.status().visualSpawnsEmpty==2)
 ''',
 'Nao retains existing native bomb emitter instead of replaying its spawn cue':r'''
  motionStarted();local a=motionActor('nao_hover');a.Ak_Bomb=component(a,'Ak_Bomb','AkComponent');motionFire(a);visualOkay(1)
  assert(count('naoAudio')==0 and count('timelinePlay')==1)
 ''',
 'Nao pooled visual attachment is admitted independently of Niagara outer actor':r'''
  motionStarted();wrongComponentOwner=true;motionFire(motionActor('nao_hover'));visualOkay(1)
  assert(#driverCalls==1 and #wallSpawns==2)
 ''',
 'Nao Stop during first attached spawn cleans its returned component and starts nothing else':r'''
  motionStarted();spawnCallback=function()M.stop('cancelled')end;motionFire(motionActor('nao_hover'))
  assert(#wallSpawns==1 and count('effectDestroy')==1 and count('naoAudio')==0 and count('timelinePlay')==0 and #drivers==0)
 ''',
 'Nao native parameter failure retires partial components and disables retries':r'''
  motionStarted();boundary=function(kind)if kind=='floatParameter'then error('native parameter failed')end end
  local a=motionActor('nao_hover');motionFire(a);motionFire(a)
  assert(#wallSpawns==1 and count('effectDestroy')==1 and M.status().visualErrors==1 and #drivers==0)
 ''',
 'Nao driver failure cleans both fresh visuals without changing the native hit volume':r'''
  motionStarted();rejectDriver=true;local a=motionActor('nao_hover');motionFire(a)
  assert(count('effectDestroy')==2 and #drivers==1 and drivers[1].destroying and not a.destroying and M.status().visualErrors==1)
 ''',
 'Nao foreign timeline is rejected before restoring any presentation':r'''
  motionStarted();local a=motionActor('nao_hover');a.DroneSpawn.owner=PAWN;motionFire(a)
  assert(#wallSpawns==0 and #drivers==0 and M.status().visualErrors==1)
 ''',
}
CASES={
 'Nao uses current native DroneCicle only and preserves authored mesh setup':r'''
  motionStarted();local a=motionActor('nao_hover');motionFire(a)
  visualOkay(1)
  assert(#driverCalls==1 and driverCalls[1].method=='ConfigureDroneHoverWithEffect' and driverCalls[1].target==a.SM_Healer_Default_Props)
  assert(driverCalls[1].args[1]==.25 and driverCalls[1].driver.owner==a and driverCalls[1].driver.Active)
  assert(a.SM_Healer_Default_Props.scale.Z==.75 and a.SM_Healer_Default_Props.relative.Z==5 and #scaleCalls==0)
 ''',
 'Dubu uses exact current RotationSpeed and visual mesh without touching hit collision':r'''
  motionStarted();local a=motionActor('dubu_log_roll');a.RotationSpeed=7.125;motionFire(a)
  assert(#driverCalls==1 and driverCalls[1].method=='ConfigureVelocityRoll' and driverCalls[1].target==a.LogMeshVisual)
  assert(driverCalls[1].args[1]==7.125 and a.LogMeshVisual.scale.X==4 and #scaleCalls==0)
 ''',
 'duplicate Begin cannot spawn duplicate native motion drivers':r'''
  motionStarted();local a=motionActor('nao_hover');motionFire(a);motionFire(a)
  assert(#drivers==1 and #driverCalls==1 and M.status().visualDuplicates==1)
 ''',
 'new casts receive their own current scalar settings':r'''
  motionStarted();motionFire(motionActor('dubu_log_roll'));local a=motionActor('dubu_log_roll',6201);a.RotationSpeed=3.75;motionFire(a)
  assert(#drivers==2 and driverCalls[1].args[1]==-1.375 and driverCalls[2].args[1]==3.75)
 ''',
 'four reviewed data-only Dubu skins inherit exactly the base event and fields':r'''
  motionStarted();for i,skin in ipairs({'Ghost','Ludwig','SummerSplash','WhiteTiger'})do
   local a=motionActor('dubu_log_roll',6200+i)
   a.classPath='/Game/Prometheus/Characters/StalwartProtector/Abilities/Flay/Proj_Flay_'..skin..'.Proj_Flay_'..skin..'_C'
   a.RotationSpeed=i+.25;motionFire(a)
   assert(driverCalls[i].target==a.LogMeshVisual and driverCalls[i].args[1]==i+.25)
   assert(not hooks[a.classPath..':ReceiveBeginPlay'])
  end
  assert(#drivers==4)
 ''',
 'unreviewed derived actors cannot enter through a base event callback':r'''
  motionStarted();local a=motionActor('dubu_log_roll');a.classPath='/Game/Other/UnreviewedLog.UnreviewedLog_C';motionFire(a)
  assert(#drivers==0 and #driverCalls==0)
 ''',
 'old-world guest and stale-pawn actors do not create motion drivers':r'''
  motionStarted();local a=motionActor('nao_hover');a.authority=false;motionFire(a)
  a=motionActor('nao_hover',6201);a.world=object(6500,'World','/Other');motionFire(a)
  a=motionActor('nao_hover',6202);a.instigator=object(6501,'Character_Base_C','/OldPawn');motionFire(a)
  assert(#drivers==0)
 ''',
 'foreign mesh component is rejected before driver spawning':r'''
  motionStarted();local a=motionActor('nao_hover');a.SM_Healer_Default_Props.owner=PAWN;motionFire(a)
  assert(#drivers==0 and M.status().visualErrors==1)
 ''',
 'native configuration rejection retires temporary driver':r'''
  motionStarted();rejectDriver=true;motionFire(motionActor('dubu_log_roll'))
  assert(#drivers==1 and drivers[1].destroying and not drivers[1].Active and M.status().visualDriverUses==0)
 ''',
 'nonfinite initial phase cannot configure the native driver':r'''
  motionStarted();local a=motionActor('nao_hover');a.DroneCicle=0/0;motionFire(a)
  assert(#drivers==0 and M.status().visualErrors==1)
 ''',
 'Stop during deferred spawn retires driver before Finish or Configure':r'''
  motionStarted();driverSpawnCallback=function()M.stop('interrupted')end;motionFire(motionActor('nao_hover'))
  assert(#drivers==1 and drivers[1].destroying and #driverCalls==0 and count('driverFinish')==0)
 ''',
 'pawn replacement during deferred spawn cancels configuration':r'''
  motionStarted();driverSpawnCallback=function()PC.Pawn=object(6500,'Character_Base_C','/NextPawn');PC.Pawn.PlayerState=PS end
  motionFire(motionActor('dubu_log_roll'));assert(#drivers==1 and drivers[1].destroying and #driverCalls==0)
 ''',
 'target replacement while finishing native driver cancels and retires it':r'''
  motionStarted();local a=motionActor('nao_hover')
  -- Give a distinct native address to the replacement rather than the fixture factory's stable name ID.
  boundary=function(kind)if kind=='driverFinish'then local c=component(a,'SM_Healer_Default_Props','StaticMeshComponent');c.id=6600 end end
  motionFire(a);assert(#drivers==1 and drivers[1].destroying and #driverCalls==0)
 ''',
 'Stop during Configure return retires driver without reporting success':r'''
  motionStarted();boundary=function(kind)if kind=='driverConfigure'then M.stop('interrupted')end end
  motionFire(motionActor('dubu_log_roll'));assert(#driverCalls==1 and drivers[1].destroying and M.status().visualDriverUses==0)
 ''',
 'driver reentry cannot allocate a second driver':r'''
  motionStarted();local a=motionActor('nao_hover');driverSpawnCallback=function()motionFire(a)end
  motionFire(a);assert(#drivers==1 and #driverCalls==1)
 ''',
 'motion recipes register no Lua Tick and cast handling stays scan-free':r'''
  motionStarted();for key,r in pairs(MOTION)do motionFire(motionActor(key));assert(not hooks[r.path..':ReceiveTick'] and not hooks[r.path..':DroneTick'])end
  assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
 ''',
}
HOST_CASES={
 'host creates native motion for connected remote cast':r'''
  motionStarted(true);motionFire(motionActor('nao_hover',6201,RPS,RPAWN))
  assert(#driverCalls==1 and driverCalls[1].driver.owner.instigator==RPAWN)
 ''',
 'disconnect during deferred spawn prevents remote driver configuration':r'''
  motionStarted(true);driverSpawnCallback=function()REMOTE.NetConnection=nil end
  motionFire(motionActor('dubu_log_roll',6201,RPS,RPAWN));assert(#driverCalls==0 and drivers[1].destroying)
 ''',
}

if __name__=='__main__':
    result=run_cases(SETUP,CASES)
    host=run_cases(SETUP+'\nhostSetup()\n',HOST_CASES)
    result['cases']+=host['cases'];result['passed']+=host['passed'];result['total']+=host['total']
    print(json.dumps(result,indent=2));raise SystemExit(int(result['passed']!=result['total']))
