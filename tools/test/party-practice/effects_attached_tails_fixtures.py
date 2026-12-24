"""Actual Mako, Octavia and Kazan creation tails: native contracts and lifetime."""
import json
from effects_helper_fixtures import run_cases
from effects_wall_fixtures import WALL_SETUP

SETUP = WALL_SETUP + r'''
TAILS={
 mako_drumroll='/Game/Prometheus/Characters/DrumOni/Abilities/Secondary/HV_DrumRollActive.HV_DrumRollActive_C',
 octavia_bassdrop='/Game/Prometheus/Characters/EDMOni/Abilities/Special/HV_BassDropAttached.HV_BassDropAttached_C',
 kazan_sting='/Game/Prometheus/Characters/UmbrellaUser/Abilities/FloatSting/HV_Sting.HV_Sting_C'}
for key,p in pairs(TAILS)do registry[p]=object(5000,'BlueprintGeneratedClass',p)end
MAKO_ABILITY='/Game/Prometheus/Characters/DrumOni/Abilities/Secondary/GA_DrumRoll.GA_DrumRoll_C'
MAKO_CHANNEL=MAKO_ABILITY..':OnChannelingStarted'
registry[MAKO_ABILITY]=object(5003,'BlueprintGeneratedClass',MAKO_ABILITY)
function PAWN:IsFullyInitialized()return true end
GAME_LIBRARY=object(5001,'PMGameplayStatics','/Script/Prometheus.Default__PMGameplayStatics');registry[GAME_LIBRARY.path]=GAME_LIBRARY
tailSpawns={};tailColors={};tailScales={};tailComponents={};tailTemplates={}
KEEPER_SCENE=object(5002,'SceneComponent','/Keeper/Scene');KEEPER_SCENE.owner=KEEPER
function tailBoundaryAt(stage,component)if tailBoundary then tailBoundary(stage,component)end end
function tailTemplate(pawn,id,out)
 tailTemplates[#tailTemplates+1]={pawn=pawn,id=id:ToString()};tailBoundaryAt('template')
 out.OutTemplate=pawn.template;return not tailMissing
end
PAWN.GetNiagaraTemplate=tailTemplate
function tailComponent(owner,parent)
 local c=object(5100+#tailSpawns,'NiagaraComponent','/Tail/'..#tailSpawns);if not tailPooled then c.owner=owner end
 c.parent=tailWrongParent or parent;c.scale={X=10,Y=20,Z=30}
 function c:K2_GetComponentScale()tailBoundaryAt('readback',self);return self.scale end
 function c:GetAttachParent()return self.parent end
 tailComponents[#tailComponents+1]=c;return c
end
registry[SPAWN_PATH]=fn(SPAWN_PATH,function(lib,template,target,socket,location,rotation,mode,destroy,activate,pool,preCull)
 assert(lib==NIAGARA)
 tailSpawns[#tailSpawns+1]={kind='attached',template=template,target=target,socket=socket:ToString(),location=location,
  rotation=rotation,mode=mode,destroy=destroy,activate=activate,pool=pool,preCull=preCull}
 tailBoundaryAt('spawn');if tailEmpty then return nil end
 return tailComponent(target.owner,target)
end)
registry['/Script/Prometheus.PMGameplayStatics:CreateSystemAttached']=fn('CreateSystemAttached',function(lib,ps,template,location,rotation,scale,a,b,c,d)
 assert(lib==GAME_LIBRARY)
 tailSpawns[#tailSpawns+1]={kind='keeper',ps=ps,template=template,location=location,rotation=rotation,scale=scale,flags={a,b,c,d}}
 tailBoundaryAt('spawn');if tailEmpty then return nil end
 return tailComponent(KEEPER,KEEPER_SCENE)
end)
registry['/Script/Prometheus.PMGameplayStatics:ApplyTeamColorToNiagaraComponent']=fn('ApplyTeamColorToNiagaraComponent',function(lib,component,ps)
 assert(lib==GAME_LIBRARY);tailColors[#tailColors+1]={component=component,ps=ps};tailBoundaryAt('color',component)
end)
registry['/Script/Engine.SceneComponent:SetWorldScale3D']=fn('SetWorldScale3D',function(component,scale)
 assert(component.kind=='NiagaraComponent');component.scale={X=scale.X,Y=scale.Y,Z=scale.Z}
 tailScales[#tailScales+1]={component=component,scale=scale};tailBoundaryAt('scale',component)
end)
function tail(key,id,ps,pawn)
 local p=TAILS[key];local a=object(id or 5200,p:match('%.([^%.]+)$'),'/Test/Tail'..(id or 5200),p)
 a.owner=ps or PS;a.instigator=pawn or PAWN;a.VolumeSize={X=250,Y=350,Z=800}
 a.BassDropPulseVFX=name('CurrentBassDrop');a.VFXId=name('CurrentSting');a.BassDropPulseVFX_ScaleXY=.003
 a.VFXSpawn=object((id or 5200)+100,'SceneComponent',a.path..'.VFXSpawn');a.VFXSpawn.owner=a
 function a.VFXSpawn:K2_GetComponentLocation()tailBoundaryAt('location');return {X=17,Y=23,Z=29}end
 function a:GetOwnerPlayerState()return self.owner end
 function a:ReceiveBeginPlay()error('gameplay lifecycle replay')end
 function a:K2_AttachToActor()error('gameplay attachment replay')end
 function a:SetKnockBackData()error('gameplay hit mutation')end
 function a:SFX_Start_Loops()error('audio must use independent owned receipt')end
 a.Capsule={SetCapsuleRadius=function()error('collision mutation')end,SetCapsuleHalfHeight=function()error('collision mutation')end}
 return a
end
function makoAbility(a)
 local ability=object(a.id+200,'GA_DrumRoll_C','/Test/DrumRoll'..a.id,MAKO_ABILITY)
 ability.ActiveHitVolume=a;ability.pawn=a.instigator;ability.ps=a.owner
 function ability:GetOwningCharacter()return self.pawn end
 function ability:GetOwningPlayerState()return self.ps end
 function ability:K2_HasAuthority()return self.authority~=false end
 return ability
end
function tailFire(key,a)
 a=a or tail(key)
 if key=='mako_drumroll'then
  a.ability=a.ability or makoAbility(a);hooks[MAKO_CHANNEL](a.ability)
 else hooks[TAILS[key]..':ReceiveBeginPlay'](a)end
end
function tailResult(key,outcome)
 assert(M.status().attachedVisualCoverage:find(key..':1:'..outcome,1,true),M.status().attachedVisualCoverage)
end
function close(a,b)return math.abs(a-b)<.000001 end
'''

CASES = {
 'Mako current skin and authored XY multiplier preserve independent vertical scale': r'''
  wallStarted();local a=tail('mako_drumroll');tailFire('mako_drumroll',a)
  assert(#tailSpawns==1 and #tailColors==1 and #tailScales==1)
  local call=tailSpawns[1];assert(call.kind=='attached' and call.template==PAWN.template and call.target==a.VFXSpawn)
  assert(call.socket=='None' and call.mode==0 and call.destroy and call.activate and call.pool==0 and call.preCull)
  assert(call.location.X==0 and call.location.Y==0 and call.location.Z==0 and call.rotation.Yaw==0)
  assert(tailColors[1].ps==PS and close(tailScales[1].scale.X,.75) and close(tailScales[1].scale.Y,1.05) and tailScales[1].scale.Z==1)
  assert(a.VolumeSize.Z==800 and tailTemplates[1].id=='CurrentBassDrop');tailResult('mako_drumroll','created:')
 ''',
 'Octavia pulse preserves exact attached creation flags and one-thousandth XY sizing': r'''
  wallStarted();local a=tail('octavia_bassdrop');tailFire('octavia_bassdrop',a)
  local call=tailSpawns[1];assert(call.kind=='attached' and call.target==a.VFXSpawn and call.destroy and call.activate and call.preCull)
  assert(close(tailScales[1].scale.X,.25) and close(tailScales[1].scale.Y,.35) and tailScales[1].scale.Z==1)
  assert(tailColors[1].ps==PS);tailResult('octavia_bassdrop','created:')
 ''',
 'Kazan keeper effect preserves initial XYZ then exact authored flattened Z': r'''
  wallStarted();local a=tail('kazan_sting');tailFire('kazan_sting',a)
  local call=tailSpawns[1];assert(call.kind=='keeper' and call.ps==PS and call.template==PAWN.template)
  assert(call.location.X==17 and call.location.Y==23 and call.location.Z==29 and call.rotation.Pitch==0 and call.rotation.Yaw==0)
  assert(close(call.scale.X,2.5) and close(call.scale.Y,3.5) and close(call.scale.Z,8))
  assert(call.flags[1] and call.flags[2] and call.flags[3] and not call.flags[4])
  assert(#tailColors==0 and tailScales[1].scale.Z==1 and call.scale~=tailScales[1].scale)
  assert(tailTemplates[1].id=='CurrentSting');tailResult('kazan_sting','created:')
 ''',
 'repeated channel notifications deduplicate but a new cast resolves fresh current skin': r'''
  wallStarted();local a=tail('mako_drumroll');tailFire('mako_drumroll',a);tailFire('mako_drumroll',a)
  PAWN.template=object(5600,'NiagaraSystem','/NewSkin/DrumRoll');tailFire('mako_drumroll',tail('mako_drumroll',5201))
  assert(#tailSpawns==2 and #tailTemplates==2 and tailSpawns[1].template~=tailSpawns[2].template and tailSpawns[2].template==PAWN.template)
 ''',
 'missing templates do not create fake substitute meshes or disable other recipes': r'''
  wallStarted();tailMissing=true;for key in pairs(TAILS)do tailFire(key);tailResult(key,'template_missing')end
  assert(#tailSpawns==0 and M.status().visualTemplatesMissing==3 and M.status().visualErrors==0)
 ''',
 'preculled native components are observable and never scaled or retried': r'''
  wallStarted();tailEmpty=true;for key in pairs(TAILS)do local a=tail(key);tailFire(key,a);tailResult(key,'spawn_empty');tailFire(key,a)end
  assert(#tailSpawns==3 and #tailScales==0 and #tailColors==0 and M.status().visualSpawnsEmpty==3)
 ''',
 'guest old world disabled actor and stale instigator cannot spawn': r'''
  wallStarted();local a=tail('mako_drumroll');a.authority=false;tailFire('mako_drumroll',a)
  a=tail('mako_drumroll',5201);a.world=object(5600,'World','/Other');tailFire('mako_drumroll',a)
  a=tail('mako_drumroll',5202);a.bDisabledAndMarkedForDestruction=true;tailFire('mako_drumroll',a)
  a=tail('mako_drumroll',5203);a.instigator=object(5601,'Character_Base_C','/OldPawn');tailFire('mako_drumroll',a)
  assert(#tailSpawns==0 and M.status().attachedVisualCoverage:find('mako_drumroll:4:admission_rejected',1,true))
 ''',
 'foreign source component prevents any visual mutation': r'''
  wallStarted();local a=tail('kazan_sting');a.VFXSpawn.owner=PAWN;tailFire('kazan_sting',a)
  assert(#tailSpawns==0 and M.status().visualErrors==1)
 ''',
 'component replacement during template lookup cancels before attachment': r'''
  wallStarted();local a=tail('octavia_bassdrop');tailBoundary=function(stage)if stage=='template'then a.VFXSpawn=object(5601,'SceneComponent','/Other');a.VFXSpawn.owner=a end end
  tailFire('octavia_bassdrop',a);assert(#tailSpawns==0)
 ''',
 'Stop during template resolution prevents all subsequent native calls': r'''
  wallStarted();tailBoundary=function(stage)if stage=='template'then M.stop('interrupted')end end
  tailFire('mako_drumroll');assert(#tailSpawns==0 and not M.status().active)
 ''',
 'pawn replacement during template resolution prevents all subsequent native calls': r'''
  wallStarted();tailBoundary=function(stage)if stage=='template'then PC.Pawn=object(5601,'Character_Base_C','/Next');PC.Pawn.PlayerState=PS end end
  tailFire('mako_drumroll');assert(#tailSpawns==0)
 ''',
 'stop during spawn return avoids stale scale and team-color writes': r'''
  wallStarted();tailBoundary=function(stage)if stage=='spawn'then M.stop('interrupted')end end
  tailFire('octavia_bassdrop');assert(#tailSpawns==1 and #tailColors==0 and #tailScales==0)
 ''',
 'source replacement during Kazan location read cancels keeper spawn': r'''
  wallStarted();local a=tail('kazan_sting');tailBoundary=function(stage)if stage=='location'then a.VFXSpawn=object(5601,'SceneComponent','/Replacement');a.VFXSpawn.owner=a end end
  tailFire('kazan_sting',a);assert(#tailSpawns==0)
 ''',
 'a keeper effect returned with the wrong attachment is not mutated': r'''
  wallStarted();tailWrongParent=object(5601,'SceneComponent','/Other');tailWrongParent.owner=PAWN
  tailFire('kazan_sting');assert(#tailSpawns==1 and #tailScales==0 and M.status().visualErrors==1)
 ''',
 'an attached effect returned with the wrong attachment is not mutated': r'''
  wallStarted();tailWrongParent=KEEPER_SCENE;tailFire('mako_drumroll');assert(#tailSpawns==1 and #tailColors==0 and #tailScales==0)
 ''',
 'native world-pooled systems remain supported through their exact attachments': r'''
  wallStarted();tailPooled=true;for key in pairs(TAILS)do tailFire(key);tailResult(key,'created:')end
  assert(#tailSpawns==3 and #tailScales==3 and #tailColors==2)
  for _,component in ipairs(tailComponents)do assert(component.owner==nil)end
 ''',
 'same attachment with a foreign component world cannot pass the native return guard': r'''
  wallStarted();tailBoundary=function(stage)if stage=='spawn'then
   local old=tailComponent;tailComponent=function(...)local c=old(...);c.world=object(5601,'World','/Other');return c end
  end end
  tailFire('kazan_sting');assert(#tailSpawns==1 and #tailScales==0)
 ''',
 'invalid numeric volume rejects before spawning and isolates only that recipe': r'''
  wallStarted();local a=tail('octavia_bassdrop');a.VolumeSize.X=0/0;tailFire('octavia_bassdrop',a)
  assert(#tailSpawns==0 and M.status().visualErrors==1);tailFire('mako_drumroll');assert(#tailSpawns==1)
 ''',
 'source callbacks reentering during emission cannot duplicate the effect': r'''
  wallStarted();local a=tail('mako_drumroll');tailBoundary=function(stage)if stage=='spawn'then tailFire('mako_drumroll',a)end end
  tailFire('mako_drumroll',a);assert(#tailSpawns==1 and #tailScales==1)
 ''',
 'Stop during native team color return prevents scale mutation': r'''
  wallStarted();tailBoundary=function(stage)if stage=='color'then M.stop('interrupted')end end
  tailFire('mako_drumroll');assert(#tailColors==1 and #tailScales==0)
 ''',
 'transient component invalidation after scale avoids a readback from a dead object': r'''
  wallStarted();tailBoundary=function(stage,c)if stage=='scale'then c.nativeAlive=false end end
  tailFire('kazan_sting');assert(#tailScales==1 and M.status().visualErrors==1)
 ''',
 'cast adapters register no Tick or actor scan and emit one bounded Mako readback': r'''
  wallStarted();for key,p in pairs(TAILS)do tailFire(key);assert(not hooks[p..':ReceiveTick'])end
  assert(scans==scanBaseline and prints==printBaseline+1 and fileOpens==fileBaseline+1)
 ''',
}

HOST_CASES={
 'all three effects use the connected remote owner and current remote skin':r'''
  wallStarted();for key in pairs(TAILS)do tailFire(key,tail(key,5201,RPS,RPAWN))end
  assert(#tailSpawns==3 and #tailColors==2 and #tailScales==3)
  for _,call in ipairs(tailSpawns)do assert(call.template==RPAWN.template);if call.ps then assert(call.ps==RPS)end end
  for _,call in ipairs(tailColors)do assert(call.ps==RPS)end
 ''',
 'disconnected remote actor does not render on the host':r'''
  wallStarted();DRIVER.ClientConnections={GetArrayNum=function()return 0 end};tailFire('mako_drumroll',tail('mako_drumroll',5201,RPS,RPAWN))
  assert(#tailSpawns==0);tailResult('mako_drumroll','admission_rejected')
 ''',
 'remote disconnect during template lookup prevents new visuals':r'''
  wallStarted();tailBoundary=function(stage)if stage=='template'then REMOTE.NetConnection=nil end end
  tailFire('octavia_bassdrop',tail('octavia_bassdrop',5201,RPS,RPAWN));assert(#tailSpawns==0)
 ''',
}

if __name__=='__main__':
    result=run_cases(SETUP,CASES)
    host=run_cases(SETUP+'\nhostSetup();RPAWN.GetNiagaraTemplate=tailTemplate\n',HOST_CASES)
    result['cases']+=host['cases'];result['passed']+=host['passed'];result['total']+=host['total']
    print(json.dumps(result,indent=2));raise SystemExit(int(result['passed']!=result['total']))
