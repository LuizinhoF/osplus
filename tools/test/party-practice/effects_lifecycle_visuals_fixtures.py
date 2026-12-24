"""Exact skipped Octavia charge/Juno landing/Luna impact source contracts."""
import json
from effects_helper_fixtures import run_cases
from effects_attached_tails_fixtures import SETUP as TAIL_SETUP

SETUP=TAIL_SETUP+r'''
CHARGE='/Game/Prometheus/Characters/EDMOni/Abilities/Special/HV_BassDropHead.HV_BassDropHead_C'
JUNO='/Game/Prometheus/Characters/CleverSummoner/Abilities/Friends/Proj_Friends.Proj_Friends_C'
JUNO_SUMMER='/Game/Prometheus/Characters/CleverSummoner/Abilities/Friends/Proj_Friends_SummerSplash.Proj_Friends_SummerSplash_C'
JUNO_CAFE='/Game/Prometheus/Characters/CleverSummoner/Cafe/Abilities/Proj_Friends_Child_Cafe.Proj_Friends_Child_Cafe_C'
LUNA='/Game/Prometheus/Characters/ChaoticRocketeer/Abilities/BigRocket/Proj_BigRocket.Proj_BigRocket_C'
for _,p in ipairs({CHARGE,JUNO,LUNA})do registry[p]=object(6000,'BlueprintGeneratedClass',p)end
function PS:GetPawn()return PC.Pawn end
impactSpawns={};floorCalls={};warningCalls={}
local warningMaterial='/Game/Prometheus/Materials/Shared/M_Circle_TransparentIndicator.M_Circle_TransparentIndicator'
registry[warningMaterial]=object(6500,'Material',warningMaterial)
HELPER.VyceTargetingReturns=0
HELPER.OSPlus_RestoreVyceTargeting=fn('/Test/Warning',function(self,actor,ps,location,size,lifetime,material)
 warningCalls[#warningCalls+1]={actor=actor,ps=ps,location=location,size=size,lifetime=lifetime,material=material}
 if warningBoundary then warningBoundary()end
 self.VyceTargetingSucceeded=true;self.VyceTargetingResult=1;self.VyceTargetingReturns=self.VyceTargetingReturns+1
end)
function impactBoundaryAt(stage)if impactBoundary then impactBoundary(stage)end end
registry['/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAtLocation']=fn('SpawnSystemAtLocation',function(lib,context,template,location,rotation,scale,destroy,activate,pool,preCull)
 assert(lib==NIAGARA)
 impactSpawns[#impactSpawns+1]={kind='location',context=context,template=template,location=location,rotation=rotation,
  scale=scale,destroy=destroy,activate=activate,pool=pool,preCull=preCull}
 impactBoundaryAt('spawn');if impactEmpty then return nil end
 return object(6400+#impactSpawns,'NiagaraComponent','/Impact/'..#impactSpawns)
end)
registry['/Script/Prometheus.PMGameplayStatics:CreateSystemAttached']=fn('CreateSystemAttached',function(lib,ps,template,location,rotation,scale,a,b,c,d)
 assert(lib==GAME_LIBRARY)
 impactSpawns[#impactSpawns+1]={kind='keeper',ps=ps,template=template,location=location,rotation=rotation,scale=scale,flags={a,b,c,d}}
 impactBoundaryAt('spawn');if impactEmpty then return nil end
 return object(6400+#impactSpawns,'NiagaraComponent','/Impact/'..#impactSpawns)
end)
registry['/Script/Prometheus.PMGameplayStatics:FindFloorLocation']=fn('FindFloorLocation',function(lib,context,first,last,out)
 assert(lib==GAME_LIBRARY)
 floorCalls[#floorCalls+1]={context=context,first=first,last=last}
 out.X=101;out.Y=202;out.Z=303;impactBoundaryAt('floor');return not floorMissing
end)
function charge(id,ps,pawn)
 local a=tail('octavia_bassdrop',id or 6000,ps,pawn);a.classPath=CHARGE
 a.Scene=a.VFXSpawn;a.BassDropPulseVFX=name('BassDropAnchor')
 function a:SpawnHitHV()error('gameplay pulse replay')end
 return a
end
function impact(kind,id,ps,pawn,child)
 local classPath=child or (kind=='juno'and JUNO or LUNA)
 local a=object(id or 6000,classPath:match('%.([^%.]+)$'),'/Test/Impact'..(id or 6000),classPath)
 a.owner=ps or PS;a.instigator=pawn or PAWN
 a['Template Id']=name('CurrentFriendsImpact');a.ExplosionNiagaraId=name('CurrentRocketImpact')
 a.PredictedImpactPoint={X=17,Y=23,Z=29};a.OverlapLocation={X=41,Y=43,Z=47};a.TotalRadius=300
 a.SweetSpotRadius=150;a.ComputedLifeSpan=1.25
 function a:GetOwnerPlayerState()return self.owner end
 function a:K2_GetActorLocation()impactBoundaryAt('location');return {X=10,Y=20,Z=30}end
 function a:ReceiveDestroyed()error('native damage/creation lifecycle replay')end
 function a:ReceiveBeginPlay()error('native BeginPlay replay')end
 function a:SpawnFamiliar()error('creation gameplay duplicate')end
 function a:KnockBack()error('damage gameplay duplicate')end
 return a
end
function impactBegin(kind,a)hooks[(kind=='juno'and JUNO or LUNA)..':ReceiveBeginPlay'](a)end
function impactEnd(kind,a)a.destroying=true;hooks[(kind=='juno'and JUNO or LUNA)..':ReceiveDestroyed'](a)end
function completed(key,count)
 assert(M.status().projectileImpactCoverage:find(key..':'..count,1,true),M.status().projectileImpactCoverage)
 assert(M.status().projectileImpactErrors==0,M.status().projectileImpactError)
end
'''

CASES={
 'Octavia restores anchor at Scene with authored flags and no pulse scaling or gameplay':r'''
  wallStarted();local a=charge();hooks[CHARGE..':ReceiveBeginPlay'](a)
  assert(#tailSpawns==1 and #tailScales==0 and #tailColors==0)
  local c=tailSpawns[1];assert(c.template==PAWN.template and c.target==a.Scene and c.socket=='None')
  assert(c.mode==0 and not c.destroy and c.activate and c.pool==0 and c.preCull)
  assert(c.location.X==0 and c.location.Y==0 and c.location.Z==0 and c.rotation.Yaw==0)
  assert(tailTemplates[1].id=='BassDropAnchor' and M.status().visualErrors==0)
 ''',
 'Octavia deduplicates the same native event and resolves new casts with current skin':r'''
  wallStarted();local a=charge();hooks[CHARGE..':ReceiveBeginPlay'](a);hooks[CHARGE..':ReceiveBeginPlay'](a)
  PAWN.template=object(6200,'NiagaraSystem','/Skin/NewAnchor');hooks[CHARGE..':ReceiveBeginPlay'](charge(6001))
  assert(#tailSpawns==2 and tailSpawns[2].template==PAWN.template)
 ''',
 'Octavia template absence is not replaced by an unrelated effect':r'''
  wallStarted();tailMissing=true;hooks[CHARGE..':ReceiveBeginPlay'](charge());assert(#tailSpawns==0 and M.status().visualErrors==0)
 ''',
 'Octavia rejects stale pawn source replacement and guest paths':r'''
  wallStarted();local a=charge();a.authority=false;hooks[CHARGE..':ReceiveBeginPlay'](a)
  a=charge(6001);tailBoundary=function(stage)if stage=='template'then a.Scene=object(6200,'SceneComponent','/Other');a.Scene.owner=a end end
  hooks[CHARGE..':ReceiveBeginPlay'](a);assert(#tailSpawns==0)
 ''',
 'Octavia stops before spawn when the session ends during template lookup':r'''
  wallStarted();tailBoundary=function(stage)if stage=='template'then M.stop('exit')end end
  hooks[CHARGE..':ReceiveBeginPlay'](charge());assert(#tailSpawns==0 and not M.status().active)
 ''',
 'Juno native destruction produces only a current-skin landing burst and exact flags':r'''
  wallStarted();local a=impact('juno');impactBegin('juno',a);assert(#impactSpawns==0)
  impactEnd('juno',a);assert(#impactSpawns==1 and #floorCalls==0)
  local c=impactSpawns[1];assert(c.kind=='location' and c.context==a and c.template==PAWN.template)
  assert(c.location.X==10 and c.location.Y==20 and c.location.Z==30 and c.rotation.Yaw==0)
  assert(c.scale.X==1 and c.scale.Y==1 and c.scale.Z==1 and c.destroy and c.activate and c.pool==1 and c.preCull)
  assert(tailTemplates[1].id=='CurrentFriendsImpact');completed('juno_friends_impact',1)
 ''',
 'Juno proven data-only SummerSplash and Cafe descendants inherit the same ending':r'''
  wallStarted();for i,p in ipairs({JUNO_SUMMER,JUNO_CAFE})do local a=impact('juno',6000+i,nil,nil,p);impactBegin('juno',a);impactEnd('juno',a)end
  assert(#impactSpawns==2);completed('juno_friends_impact',2)
 ''',
 'unreviewed subclasses cannot enter the Juno destruction repair':r'''
  wallStarted();local a=impact('juno',6000,nil,nil,JUNO..'_Other');impactBegin('juno',a);impactEnd('juno',a)
  assert(#impactSpawns==0);completed('juno_friends_impact',0)
 ''',
 'Luna uses the exact client floor query and scale without overwriting damage location':r'''
  wallStarted();local a=impact('luna');impactBegin('luna',a);impactEnd('luna',a)
  assert(#floorCalls==1 and #impactSpawns==1)
  local f=floorCalls[1];assert(f.context==a and f.first.X==10 and f.first.Y==20 and f.first.Z==530 and f.last.Z==-970)
  local c=impactSpawns[1];assert(c.kind=='keeper' and c.ps==PS and c.template==PAWN.template)
  assert(c.location.X==101 and c.location.Y==202 and c.location.Z==305 and c.rotation.Yaw==0)
  assert(close(c.scale.X,3)and close(c.scale.Y,3)and close(c.scale.Z,3))
  assert(c.flags[1]and c.flags[2]and c.flags[3]and not c.flags[4])
  assert(a.OverlapLocation.X==41 and a.OverlapLocation.Z==47 and a.TotalRadius==300)
  assert(tailTemplates[1].id=='CurrentRocketImpact');completed('luna_rocket_impact',1)
 ''',
 'Luna floor miss retains the authored predicted position without a Z offset':r'''
  wallStarted();floorMissing=true;local a=impact('luna');impactBegin('luna',a);impactEnd('luna',a)
  local p=impactSpawns[1].location;assert(p.X==17 and p.Y==23 and p.Z==29);completed('luna_rocket_impact',1)
 ''',
 'native destruction duplicates and reentrant callbacks cannot duplicate landing':r'''
  wallStarted();local a=impact('juno');impactBegin('juno',a);impactBegin('juno',a)
  impactBoundary=function(stage)if stage=='spawn'then impactEnd('juno',a)end end
  impactEnd('juno',a);impactEnd('juno',a);assert(#impactSpawns==1);completed('juno_friends_impact',1)
 ''',
 'destruction without an admitted BeginPlay never creates a cosmetic':r'''
  wallStarted();impactEnd('juno',impact('juno'));impactEnd('luna',impact('luna',6001));assert(#impactSpawns==0 and #floorCalls==0)
 ''',
 'native guest keeps its own original effects without supplementation':r'''
  wallStarted();for i,k in ipairs({'juno','luna'})do local a=impact(k,6000+i);a.authority=false;impactBegin(k,a);impactEnd(k,a)end
  assert(#impactSpawns==0 and #floorCalls==0)
 ''',
 'old world or replaced pawn cannot use a previously admitted projectile receipt':r'''
  wallStarted();local a=impact('juno');impactBegin('juno',a);a.world=object(6300,'World','/Other');impactEnd('juno',a)
  a=impact('luna',6001);impactBegin('luna',a);PC.Pawn=object(6301,'Character_Base_C','/Next');PC.Pawn.PlayerState=PS
  impactEnd('luna',a);assert(#impactSpawns==0 and #floorCalls==0)
 ''',
 'same path reuse with a different address cannot consume the old projectile':r'''
  wallStarted();local a=impact('juno');impactBegin('juno',a);a.id=7000;impactEnd('juno',a);assert(#impactSpawns==0)
 ''',
 'missing landing template is observed once with no retry or fake renderer':r'''
  wallStarted();local a=impact('juno');impactBegin('juno',a);tailMissing=true;impactEnd('juno',a);impactEnd('juno',a)
  assert(#impactSpawns==0 and M.status().visualTemplatesMissing==1);completed('juno_friends_impact',0)
 ''',
 'Stop during template lookup or floor query cancels before any renderer':r'''
  wallStarted();local a=impact('luna');impactBegin('luna',a);impactBoundary=function(stage)if stage=='floor'then M.stop('exit')end end
  impactEnd('luna',a);assert(#floorCalls==1 and #impactSpawns==0 and not M.status().active)
 ''',
 'pawn replacement during current skin lookup cancels before landing':r'''
  wallStarted();local a=impact('juno');impactBegin('juno',a)
  tailBoundary=function(stage)if stage=='template'then PC.Pawn=object(6301,'Character_Base_C','/Next');PC.Pawn.PlayerState=PS
   function PC.Pawn:IsDead()return false end;function PC.Pawn:IsLocallyControlled()return true end
  end end
  impactEnd('juno',a);assert(#impactSpawns==0);completed('juno_friends_impact',0)
 ''',
 'preculled one-shot effects do not retry or mutate gameplay':r'''
  wallStarted();impactEmpty=true;local a=impact('juno');impactBegin('juno',a);impactEnd('juno',a);impactEnd('juno',a)
  assert(#impactSpawns==1);completed('juno_friends_impact',1)
 ''',
 'invalid impact radius disables only Luna and leaves Juno operational':r'''
  wallStarted();local a=impact('luna');a.TotalRadius=0/0;impactBegin('luna',a);impactEnd('luna',a)
  assert(#impactSpawns==0 and M.status().projectileImpactErrors==1)
  a=impact('juno',6001);impactBegin('juno',a);impactEnd('juno',a);assert(#impactSpawns==1)
 ''',
 'no idle polling actor inventory or per-cast file logging is introduced':r'''
  wallStarted();hooks[CHARGE..':ReceiveBeginPlay'](charge())
  for i,k in ipairs({'juno','luna'})do local a=impact(k,6000+i);impactBegin(k,a);impactEnd(k,a)end
  for _,p in ipairs({CHARGE,JUNO,LUNA})do assert(not hooks[p..':ReceiveTick'])end
  assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
 ''',
}

HOST_CASES={
 'all skipped suffixes use admitted remote current skins on the listen host':r'''
  wallStarted();hooks[CHARGE..':ReceiveBeginPlay'](charge(6000,RPS,RPAWN))
  for i,k in ipairs({'juno','luna'})do local a=impact(k,6000+i,RPS,RPAWN);impactBegin(k,a);impactEnd(k,a)end
  assert(#tailSpawns==1 and tailSpawns[1].template==RPAWN.template and #impactSpawns==2)
  for _,c in ipairs(impactSpawns)do assert(c.template==RPAWN.template);if c.ps then assert(c.ps==RPS)end end
 ''',
 'remote disconnect after admission retires the receipt without rendering':r'''
  wallStarted();local a=impact('juno',6000,RPS,RPAWN);impactBegin('juno',a);REMOTE.NetConnection=nil;impactEnd('juno',a)
  assert(#impactSpawns==0 and M.status().projectileImpactErrors==0)
 ''',
 'remote disconnect during floor lookup prevents impact rendering':r'''
  wallStarted();local a=impact('luna',6000,RPS,RPAWN);impactBegin('luna',a)
  impactBoundary=function(stage)if stage=='floor'then REMOTE.NetConnection=nil end end
  impactEnd('luna',a);assert(#impactSpawns==0 and M.status().projectileImpactErrors==0)
 ''',
}

if __name__=='__main__':
    result=run_cases(SETUP,CASES)
    host=run_cases(SETUP+'\nhostSetup();RPAWN.GetNiagaraTemplate=tailTemplate\n',HOST_CASES)
    result['cases']+=host['cases'];result['passed']+=host['passed'];result['total']+=host['total']
    print(json.dumps(result,indent=2));raise SystemExit(int(result['passed']!=result['total']))
