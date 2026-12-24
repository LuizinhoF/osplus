"""Actual roster effects module: shipping contracts, role boundaries and lifecycle.

Lua mocks model native boundaries; they do not establish visual correctness in UE.
Shipping evidence lives in .codex-work/ability-audit-20260914/paths.
"""
import hashlib
import json
from pathlib import Path
import sys
from effects_helper_fixtures import SOURCE_PATH, run_cases
from effects_wall_fixtures import WALL_SETUP

ROSTER_SETUP = WALL_SETUP + r'''
RECIPE_PATHS={
 banish='/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/Banish/Proj_Banish.Proj_Banish_C',
 teleport='/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/TeleportCircle/Proj_TeleportCircle.Proj_TeleportCircle_C',
 pillar='/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/Pillar/HV_Pillar.HV_Pillar_C',
 pillar_end='/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/Pillar/HV_Pillar.HV_Pillar_C',
 halo='/Game/Prometheus/Characters/AngelicSupport/Abilities/Halo/HV_Halo.HV_Halo_C',
 guardian='/Game/Prometheus/Characters/AngelicSupport/Abilities/GuardianSpirit/HV_GuardianSpiritHealZone.HV_GuardianSpiritHealZone_C',
 rockwave='/Game/Prometheus/Characters/RockOni/Abilities/Special/HV_RockWave.HV_RockWave_C',
 rockwave_finish='/Game/Prometheus/Characters/RockOni/Abilities/Special/HV_RockWaveFinish.HV_RockWaveFinish_C',
}
FOLLOWING={
 {'Proj_HomingMissile_C','/Game/Prometheus/Characters/ChaoticRocketeer/Abilities/HomingMissile/Proj_HomingMissile.Proj_HomingMissile_C','HomingMissileProj','NiagaraId'},
 {'Proj_BigRocket_C','/Game/Prometheus/Characters/ChaoticRocketeer/Abilities/BigRocket/Proj_BigRocket.Proj_BigRocket_C','BigRocketProj','NiagaraId'},
 {'Proj_Thunderstruck_C','/Game/Prometheus/Characters/RockOni/Abilities/Secondary/Proj_Thunderstruck.Proj_Thunderstruck_C','BigRocketProj','NiagaraId'},
 {'Proj_BigBlast_C','/Game/Prometheus/Characters/SpeedySkirmisher/Abilities/BigBlast/Proj_BigBlast.Proj_BigBlast_C','BigBlastProj','NiagaraId'},
 {'Proj_Blast_C','/Game/Prometheus/Characters/SpeedySkirmisher/Abilities/Blast/Proj_Blast.Proj_Blast_C','BlastProj','NiagaraID'},
 {'Proj_RockOniChainLightning_C','/Game/Prometheus/Characters/RockOni/Abilities/Primary/Proj_RockOniChainLightning.Proj_RockOniChainLightning_C','PrimaryProj','NiagaraId'},
}
for key,path in pairs(RECIPE_PATHS)do registry[path]=object(400,'BlueprintGeneratedClass',path)end
HASTE_PATH='/Game/Prometheus/Blueprints/Buffs/Buff_EmpoweringEnchanterTeamHaste.Buff_EmpoweringEnchanterTeamHaste_C'
registry[HASTE_PATH]=object(449,'BlueprintGeneratedClass',HASTE_PATH)
DEBUG_DRIVER='/Game/Mods/OSPlusDebugPracticeEffects/VisualScaleDriver.VisualScaleDriver_C'
PARTY_DRIVER='/Game/Mods/OSPlusPartyPracticeEffects/VisualScaleDriver.VisualScaleDriver_C'
registry[DEBUG_DRIVER]=object(450,'BlueprintGeneratedClass',DEBUG_DRIVER)
registry[PARTY_DRIVER]=object(451,'BlueprintGeneratedClass',PARTY_DRIVER)
-- Native FClassProperty storage participates in GC; a Lua path/loaded lookup
-- does not. These helpers model that boundary rather than immortal classes.
assetLoads=0;retentionClears=0
ASSET_REGISTRY=object(454,'AssetRegistryHelpers','/Script/AssetRegistry.Default__AssetRegistryHelpers')
registry[ASSET_REGISTRY.path]=ASSET_REGISTRY
function ASSET_REGISTRY:GetAsset(data)
 local path=data.PackageName:ToString()..'.'..data.AssetName:ToString()
 if path~=DEBUG_DRIVER and path~=PARTY_DRIVER then return nil end
 assetLoads=assetLoads+1
 if availableDriverPath==path then
  local c=object(450+assetLoads,'BlueprintGeneratedClass',path);registry[path]=c;return c
 end
end
nativeStop=HELPER.OSPlusDebug_StopEffects
HELPER.OSPlusDebug_StopEffects=fn('/Test/NativeStopWithClassClear',function(self)
 nativeStop(self);self.VisualDriverClass=nil;retentionClears=retentionClears+1
end)
function classGC()
 for _,path in ipairs({DEBUG_DRIVER,PARTY_DRIVER})do
  local cls=registry[path]
  local held=HELPER.alive and not HELPER.destroying and HELPER.VisualDriverClass==cls
  for _,driver in ipairs(drivers or{})do if driver.alive and not driver.destroying and driver.spawn.cls==cls then held=true end end
  if cls and not held then cls.nativeAlive=false;registry[path]=nil end
 end
end
PM=object(452,'PMGameplayStatics','/Script/Prometheus.Default__PMGameplayStatics');registry[PM.path]=PM
events={};drivers={};driverCalls={};scaleCalls={};colorCalls={};priorityCalls={};meshCalls={};keeperCalls={};banishCalls=0
function record(kind,...)
 local e={kind=kind,args={...}};events[#events+1]=e
 if boundary then boundary(kind,e)end
 return e
end
function count(kind)local n=0;for _,e in ipairs(events)do if e.kind==kind then n=n+1 end end;return n end
function component(a,field,kind)
 local c=object(a.id+20000+#field,kind or 'SceneComponent',a.path..'.'..field);c.owner=a
 c.scale={X=1,Y=1,Z=1}
 function c:K2_GetComponentScale()record('sourceScale',self);return self.scale end
 function c:GetSkeletalMeshAsset()record('meshAsset',self);return self.asset end
 function c:SetSkinnedAssetAndUpdate(asset,reinit)meshCalls[#meshCalls+1]={self,asset,reinit};record('meshSet',self,asset,reinit)end
 a[field]=c;return c
end
function templateFor(pawn,id,bucket)
 templateCalls=templateCalls+1;record('template',pawn,id:ToString())
 if templateCallback then templateCallback()end
 bucket.OutTemplate=pawn.template;return not templateMissing
end
function preparePawn(pawn,ps)
 pawn.GetNiagaraTemplate=templateFor
 function pawn:GetSkeletalAttachmentInstance(id,bucket)
  assert(id:ToString()=='VFXShadow');record('attachment',self,id:ToString())
  bucket.OutAttachment=self.attachment;return not attachmentMissing
 end
 local attachment=component(pawn,'attachment','SkeletalMeshComponent')
 attachment.asset=object(453,'SkeletalMesh','/Skin/Live/Shadow')
 function ps:GetHitIndicatorColor(mode)assert(mode==1);record('colorRead',self);return {R=0.1,G=0.2,B=0.3,A=1}end
end
preparePawn(PAWN,PS)
registry[SPAWN_PATH]=fn(SPAWN_PATH,function(lib,template,target,socket,location,angle,mode,destroy,activate,pool,preCull)
 assert(lib==NIAGARA)
 local call={template=template,target=target,socket=socket:ToString(),location=location,angle=angle,mode=mode,destroy=destroy,activate=activate,pool=pool,preCull=preCull}
 wallSpawns[#wallSpawns+1]=call;record('attachSpawn',call)
 if culled then return nil end
 local c=object(50000+#wallSpawns,'NiagaraComponent','/Effect/'..#wallSpawns);c.owner=target.owner
 call.component=c;if wrongComponentOwner then c.owner=PS end
 if spawnCallback then spawnCallback()end
 return c
end)
SCALE_PATH='/Script/Engine.SceneComponent:SetWorldScale3D'
GET_SCALE_PATH='/Script/Engine.SceneComponent:K2_GetComponentScale'
registry[GET_SCALE_PATH]=fn(GET_SCALE_PATH,function(c)return c:K2_GetComponentScale()end)
registry[SCALE_PATH]=fn(SCALE_PATH,function(c,value)
 scaleCalls[#scaleCalls+1]={component=c,value=value};c.scale=value;record('scale',c,value)
end)
COLOR_PATH='/Script/Engine.FXSystemComponent:SetColorParameter'
registry[COLOR_PATH]=fn(COLOR_PATH,function(c,key,value)
 colorCalls[#colorCalls+1]={component=c,key=key:ToString(),value=value};record('color',c,key,value)
end)
SORT_PATH='/Script/Engine.PrimitiveComponent:SetTranslucentSortPriority'
registry[SORT_PATH]=fn(SORT_PATH,function(c,priority)
 priorityCalls[#priorityCalls+1]={c,priority};record('priority',c,priority)
end)
TEAM_PATH='/Script/Prometheus.PMGameplayStatics:ApplyTeamColorToNiagaraComponent'
registry[TEAM_PATH]=fn(TEAM_PATH,function(lib,c,ps)assert(lib==PM);record('nativeTeam',c,ps)end)
KEEP_PATH='/Script/Prometheus.PMGameplayStatics:CreateSystemAttached'
registry[KEEP_PATH]=fn(KEEP_PATH,function(lib,ps,template,location,angle,scale,a,b,c,d)
 assert(lib==PM);keeperCalls[#keeperCalls+1]={ps=ps,template=template,location=location,angle=angle,scale=scale,flags={a,b,c,d}}
 record('keeper',keeperCalls[#keeperCalls])
end)
registry[RECIPE_PATHS.banish..':SetupVFX']=fn(RECIPE_PATHS.banish..':SetupVFX',function(a)banishCalls=banishCalls+1;record('banish',a)end)
originalBegin=GAMEPLAY.BeginDeferredActorSpawnFromClass;originalFinish=GAMEPLAY.FinishSpawningActor
function GAMEPLAY:BeginDeferredActorSpawnFromClass(world,cls,identity,collision,owner)
 if cls.path~=DEBUG_DRIVER and cls.path~=PARTY_DRIVER then return originalBegin(self,world,cls,identity,collision,owner)end
 local d=object(60000+#drivers,'VisualScaleDriver_C','/Driver/'..#drivers,cls.path);d.owner=owner;d.Active=false
 d.spawn={world=world,cls=cls,identity=identity,collision=collision,owner=owner};drivers[#drivers+1]=d
 function d:K2_DestroyActor()self.destroying=true;self.Active=false;record('driverDestroy',self)end
 for _,method in ipairs({'ConfigureMirrorScale','ConfigureMirrorRadius','ConfigureLinear'})do
  d[method]=fn('/Test/Driver:'..method,function(self,target,...)
   if rejectDriver then self:K2_DestroyActor();return false end
   self.Active=true;driverCalls[#driverCalls+1]={driver=self,method=method,target=target,args={...}}
   record('driverConfigure',self,target,method,...);return true
  end)
 end
 record('driverBegin',d);if driverSpawnCallback then driverSpawnCallback(d)end;return d
end
function GAMEPLAY:FinishSpawningActor(actor,identity)
 if actor.kind~='VisualScaleDriver_C'then return originalFinish(self,actor,identity)end
 record('driverFinish',actor);return actor
end
function recipeActor(key,id,ps,pawn)
 local path=assert(RECIPE_PATHS[key]);local a=object(id or 1000,path:match('%.([^%.]+)$'),'/Test/'..key..'_'..(id or 1000),path)
 a.owner=ps or PS;a.instigator=pawn or PAWN;a.key=key
 function a:GetOwnerPlayerState()return self.owner end
 function a:K2_GetActorLocation()return {X=51,Y=-62,Z=73}end
 function a:K2_GetActorRotation()return {Pitch=12,Yaw=23,Roll=-34}end
 function a:GetHitIndicatorSpawnLocation()record('hitLocation',self);return {X=8,Y=9,Z=10}end
 a.VolumeSize={X=250,Y=300,Z=200};a.NiagaraId=name(({halo='Halo',guardian='GuardianSpiritHealZoneVFX',pillar='PillarLive'})[key]or 'LiveId')
 a.StartScaleDivisor=100;a.StartScale=2.5;a.CurrentScale=2.5
 a.InitialSize=125;a.VFXSizeMultiplier=0.02;a.SizeTuningMultiplier=4;a.MaxTimeIncrease=1.25
 a.RockWaveEndVFXId=name('RockWaveEndLive');a.VFXMultiplier=0.03;a.DespawnNiagaraId=name('PillarDespawnLive')
 for _,field in ipairs({'ProjectileRoot','SkeletalMeshVisual','VFXAttach','Cylinder','NiagaraRoot','Capsule','OuterSphere','Niagara'})do
  component(a,field,({OuterSphere='SphereComponent',SkeletalMeshVisual='SkeletalMeshComponent',Capsule='CapsuleComponent',Cylinder='StaticMeshComponent',Niagara='NiagaraComponent'})[field]or'SceneComponent')
 end
 a.Cylinder.scale={X=a.StartScale,Y=a.StartScale,Z=1}
 return a
end
function recipeHook(key)return RECIPE_PATHS[key]..':'..(key=='pillar_end'and'OnDisabledAndMarkedForDestruction'or'ReceiveBeginPlay')end
function recipeFire(a)hooks[recipeHook(a.key)](a)end
function rosterStarted(host)
 local ok,err=M.start(provider,host and {preserveReplicationHost=true}or{});assert(ok,err)
 for key in pairs(RECIPE_PATHS)do assert(not M.status().visualCoverage:find(key..':0:disabled',1,true),M.status().visualCoverage)end
 scanBaseline=scans;printBaseline=prints;fileBaseline=fileOpens
end
function quiet()assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)end
function visualOkay(n)local s=M.status();assert(s.active and s.visualErrors==0,s.visualError);assert(s.visualAttempts==n and s.visualReturns==n)end
function following(i,id,ps,pawn)
 local spec=FOLLOWING[i];local a=object(id or 4000,spec[1],'/Following/'..i..'_'..(id or 4000),spec[2])
 a.owner=ps or PS;a.instigator=pawn or PAWN;a[spec[4]]=name(spec[3]);a.InitialLifeSpan=2.75
 component(a,'RootComponent');function a:K2_GetActorRotation()return {Pitch=12,Yaw=23,Roll=-34}end
 EXPECTED_ID=spec[3];EXPECTED_PS=ps or PS;return a
end
function followFire(a)hooks[OWNER_HOOK](a)end
'''

CASES = {
    'module load installs no hooks or render work': r'''assert(next(hooks)==nil and #events==0 and prints==0 and scans==0)''',
    'seven exact BeginPlay hooks and one teardown hook register once across stop and reentry': r'''
        rosterStarted();M.stop('fixture');rosterStarted()
        for key in pairs(RECIPE_PATHS)do assert(registrationCount[recipeHook(key)]==1)end
    ''',
    'prepared driver class survives GC before first cast through native helper ownership': r'''
        rosterStarted();local prepared=registry[DEBUG_DRIVER];classGC()
        assert(registry[DEBUG_DRIVER]==prepared and HELPER.VisualDriverClass==prepared)
        recipeFire(recipeActor('halo'));visualOkay(1)
        assert(#drivers==1 and M.status().visualDriverPrepared and M.status().visualDriverRetained and M.status().visualDriverUses==1)
        assert(assetLoads==0);quiet()
    ''',
    'driver callback resolves retained class without a global class lookup or reload': r'''
        rosterStarted();local retained=HELPER.VisualDriverClass;registry[DEBUG_DRIVER]=nil
        recipeFire(recipeActor('rockwave'));visualOkay(1);assert(drivers[1].spawn.cls==retained and assetLoads==0);quiet()
    ''',
    'startup loads missing driver once and retains it before cover release': r'''
        registry[DEBUG_DRIVER]=nil;availableDriverPath=DEBUG_DRIVER;rosterStarted();classGC()
        assert(assetLoads==1 and HELPER.VisualDriverClass==registry[DEBUG_DRIVER])
        recipeFire(recipeActor('pillar'));recipeFire(recipeActor('halo',1001));visualOkay(2);assert(assetLoads==1);quiet()
    ''',
    'native Stop releases class and next entry prepares a new class receipt': r'''
        rosterStarted();local previous=HELPER.VisualDriverClass;assert(M.stop('fixture'))
        assert(HELPER.VisualDriverClass==nil and not M.status().visualDriverRetained and retentionClears==1)
        classGC();assert(registry[DEBUG_DRIVER]==nil and not previous.nativeAlive)
        availableDriverPath=DEBUG_DRIVER;rosterStarted();assert(HELPER.VisualDriverClass~=previous)
        recipeFire(recipeActor('rockwave'));visualOkay(1);assert(assetLoads==1)
    ''',
    'cleared native class rejects only driver recipe without event-time reload': r'''
        rosterStarted();HELPER.VisualDriverClass=nil;recipeFire(recipeActor('rockwave'))
        assert(#drivers==0 and assetLoads==0 and M.status().visualErrors==1 and not M.status().visualDriverRetained)
        recipeFire(recipeActor('guardian',1001));assert(#wallSpawns==1 and M.status().active)
    ''',
    'replaced native class receipt is rejected even with same expected path': r'''
        rosterStarted();HELPER.VisualDriverClass=object(9999,'BlueprintGeneratedClass',DEBUG_DRIVER)
        recipeFire(recipeActor('rockwave'));assert(#drivers==0 and assetLoads==0 and M.status().visualErrors==1 and not M.status().visualDriverRetained)
    ''',
    'native class preparation readback failure leaves other recipes available': r'''
        setmetatable(HELPER,{__newindex=function(t,k,v)if k~='VisualDriverClass'then rawset(t,k,v)end end})
        local ok=M.start(provider,{});assert(ok and not M.status().visualDriverPrepared and M.status().visualDriverError)
        recipeFire(recipeActor('guardian'));assert(#wallSpawns==1 and M.status().active and #drivers==0)
    ''',
    'Banish invokes authored ungated cosmetic SetupVFX once': r'''
        rosterStarted();local a=recipeActor('banish');recipeFire(a);recipeFire(a)
        assert(banishCalls==1 and #wallSpawns==0 and #drivers==0 and M.status().visualDuplicates==1);visualOkay(1);quiet()
    ''',
    'Rune portal copies live shadow mesh and exact attached skin system': r'''
        rosterStarted();local a=recipeActor('teleport');recipeFire(a);visualOkay(1)
        assert(#meshCalls==1 and meshCalls[1][1]==a.SkeletalMeshVisual and meshCalls[1][2]==PAWN.attachment.asset and meshCalls[1][3])
        local c=wallSpawns[1];assert(#wallSpawns==1 and c.template==PAWN.template and c.target==a.ProjectileRoot)
        assert(c.socket=='None' and c.location.X==0 and c.location.Y==0 and c.location.Z==0 and c.angle.Yaw==0)
        assert(c.mode==0 and c.destroy and c.activate and c.pool==0 and c.preCull and #drivers==0);quiet()
    ''',
    'missing Rune shadow still restores independent portal Niagara': r'''
        rosterStarted();attachmentMissing=true;recipeFire(recipeActor('teleport'));assert(#meshCalls==0 and #wallSpawns==1);visualOkay(1)
    ''',
    'missing portal template preserves mesh and does not retry': r'''
        rosterStarted();templateMissing=true;local a=recipeActor('teleport');recipeFire(a);recipeFire(a)
        assert(#meshCalls==1 and #wallSpawns==0 and templateCalls==1);visualOkay(1)
        assert(M.status().visualTemplatesMissing==1 and M.status().visualLastMissingTemplate=='TeleportCircleProj')
        assert(M.status().visualComponentsCreated==0 and M.status().visualSpawnsEmpty==0)
    ''',
    'Rune pillar restores exact rotation team color and native source mirror': r'''
        rosterStarted();local a=recipeActor('pillar');recipeFire(a);visualOkay(1)
        local c=wallSpawns[1];assert(c.target==a.VFXAttach and c.angle.Pitch==12 and c.angle.Yaw==23 and c.angle.Roll==-34)
        assert(c.mode==0 and c.destroy and #colorCalls==1 and colorCalls[1].key=='TeamColor')
        local d=driverCalls[1];assert(d.method=='ConfigureMirrorScale' and d.target==a.VFXAttach and d.args[1]==a.Cylinder and #d.args==1)
        assert(d.driver.spawn.owner==a and d.driver.spawn.world==WORLD and d.driver.spawn.collision==1 and d.driver.spawn.cls.path==DEBUG_DRIVER)
        assert(a.Cylinder.scale.X==2.5 and count('driverConfigure')==1);quiet()
    ''',
    'Pillar initial scale uses native Cylinder even before CurrentScale replication': r'''
        rosterStarted();local a=recipeActor('pillar');a.CurrentScale=99;a.StartScale=7;a.Cylinder.scale={X=3,Y=4,Z=1};recipeFire(a)
        assert(scaleCalls[1].component==a.VFXAttach and scaleCalls[1].value.X==3 and scaleCalls[1].value.Y==4 and scaleCalls[1].value.Z==1)
        assert(a.CurrentScale==99 and a.StartScale==7 and a.Cylinder.scale.X==3);visualOkay(1)
    ''',
    'Pillar disabled teardown is independent from BeginPlay dedup and uses native despawn contract': r'''
        rosterStarted();local a=recipeActor('pillar');recipeFire(a);a.bDisabledAndMarkedForDestruction=true
        recipeFire(a);assert(M.status().visualAttempts==1)
        a.key='pillar_end';recipeFire(a);recipeFire(a)
        local c=keeperCalls[1];assert(#keeperCalls==1 and c.ps==PS and c.template==PAWN.template)
        assert(c.location.X==51 and c.location.Y==-62 and c.location.Z==73 and c.angle.Pitch==0 and c.angle.Yaw==0)
        assert(c.scale.X==1 and c.scale.Y==1 and c.scale.Z==1 and c.flags[1]and c.flags[2]and c.flags[3]and not c.flags[4])
        assert(M.status().visualDuplicates==1 and M.status().visualCoverage:find('pillar_end:1',1,true));visualOkay(2);quiet()
    ''',
    'Pillar teardown excludes already destroying actor': r'''
        rosterStarted();local a=recipeActor('pillar_end');a.bDisabledAndMarkedForDestruction=true;a.destroying=true;recipeFire(a)
        assert(#keeperCalls==0 and #events==0);visualOkay(0);quiet()
    ''',
    'Halo preserves native initial scale spawn world scale color then radius mirror order': r'''
        rosterStarted();local a=recipeActor('halo');recipeFire(a);visualOkay(1)
        assert(#scaleCalls==2 and scaleCalls[1].component==a.NiagaraRoot and scaleCalls[1].value.X==2.5 and scaleCalls[1].value.Z==1)
        local c=wallSpawns[1];assert(c.target==a.NiagaraRoot and c.mode==1 and not c.destroy and c.location.X==51 and c.location.Y==-62 and c.location.Z==73)
        assert(a.ParticleRef==c.component and scaleCalls[2].component==a.ParticleRef)
        assert(math.abs(scaleCalls[2].value.X-2.49999994412)<0.000001 and math.abs(scaleCalls[2].value.Y-2.99999993294)<0.000001)
        assert(#colorCalls==1 and #priorityCalls==0)
        local d=driverCalls[1];assert(d.method=='ConfigureMirrorRadius'and d.target==a.NiagaraRoot and d.args[1]==a.OuterSphere and d.args[2]==100 and #d.args==2)
        local previous=0;for _,wanted in ipairs({'scale','attachSpawn','scale','color','driverConfigure'})do
          local found;for i=previous+1,#events do if events[i].kind==wanted then found=i;break end end;assert(found,wanted);previous=found
        end;quiet()
    ''',
    'Guardian zone uses Capsule actor location ParticleRef team color and sort minus100': r'''
        rosterStarted();local a=recipeActor('guardian');recipeFire(a);visualOkay(1)
        local c=wallSpawns[1];assert(c.target==a.Capsule and c.mode==1 and not c.destroy and c.activate and c.preCull)
        assert(c.location.X==51 and a.ParticleRef==c.component and #scaleCalls==1 and #colorCalls==1)
        assert(#priorityCalls==1 and priorityCalls[1][1]==c.component and priorityCalls[1][2]==-100 and #drivers==0);quiet()
    ''',
    'existing ParticleRef prevents native duplicated Halo and Guardian creation': r'''
        rosterStarted();for i,key in ipairs({'halo','guardian'})do local a=recipeActor(key,1000+i);a.ParticleRef=object(9000+i,'NiagaraComponent','/Already/'..key);recipeFire(a)end
        assert(#wallSpawns==0 and templateCalls==0 and #drivers==0);visualOkay(2)
    ''',
    'Vyce RockWave native visual interpolation receives exact live scalar recipe': r'''
        rosterStarted();local a=recipeActor('rockwave');recipeFire(a);visualOkay(1)
        assert(count('nativeTeam')==1 and #wallSpawns==0 and templateCalls==0)
        local d=driverCalls[1];assert(d.method=='ConfigureLinear'and d.target==a.Niagara and #d.args==3)
        assert(d.args[1].X==2.5 and d.args[1].Y==2.5 and d.args[1].Z==2.5)
        assert(d.args[2].X==12.5 and d.args[2].Y==12.5 and d.args[2].Z==12.5 and d.args[3]==1.25);quiet()
    ''',
    'Vyce finish uses current skin hit location native keeper flags and live size': r'''
        rosterStarted();local a=recipeActor('rockwave_finish');recipeFire(a);visualOkay(1)
        local c=keeperCalls[1];assert(#keeperCalls==1 and c.ps==PS and c.template==PAWN.template and c.location.X==8 and c.location.Y==9 and c.location.Z==10)
        assert(c.scale.X==7.5 and c.scale.Y==7.5 and c.scale.Z==7.5 and c.angle.Pitch==0 and c.angle.Yaw==0)
        assert(c.flags[1] and c.flags[2] and c.flags[3] and not c.flags[4] and #drivers==0);quiet()
    ''',
    'all six following pairs preserve exact ID field rotation and unit scale': r'''
        rosterStarted();for i,spec in ipairs(FOLLOWING)do local a=following(i,4000+i);followFire(a)
          assert(lastRestore.actor==a and lastRestore.id==spec[3]and lastRestore.ps==PS)
          assert(lastRestore.angle.Pitch==12 and lastRestore.angle.Yaw==23 and lastRestore.angle.Roll==-34)
          assert(lastRestore.scale.X==1 and lastRestore.scale.Y==1 and lastRestore.scale.Z==1)
        end;assert(restores==6);quiet()
    ''',
    'Blast alternate NiagaraId spelling does not substitute for exact NiagaraID': r'''
        rosterStarted();local a=following(5);a.NiagaraId=a.NiagaraID;a.NiagaraID=nil;followFire(a);assert(restores==0)
    ''',
    'new following same name different class is excluded': r'''
        rosterStarted();local a=following(3);a.classPath='/Wrong/Proj_Thunderstruck.Proj_Thunderstruck_C';followFire(a);assert(restores==0 and M.status().active);quiet()
    ''',
    'guest predicted actors never execute any recipe': r'''
        rosterStarted();for key in pairs(RECIPE_PATHS)do local a=recipeActor(key);a.authority=false;recipeFire(a)end
        assert(#events==0);visualOkay(0);quiet()
    ''',
    'foreign world owner old pawn destroyed disabled and wrong exact class are excluded': r'''
        rosterStarted();local transforms={
         function(a)a.world=object(10000,'World','/Foreign')end,
         function(a)a.owner=object(10000,'PlayerState_Game_C','/Foreign')end,
         function(a)a.instigator=object(10000,'Character_Base_C','/PreviousPawn')end,
         function(a)a.destroying=true end,function(a)a.bDisabledAndMarkedForDestruction=true end,
         function(a)a.classPath='/Wrong/Proj_Banish.Proj_Banish_C'end,function(a)a.nativeAlive=false end}
        for i,change in ipairs(transforms)do local a=recipeActor('banish',1000+i);change(a);recipeFire(a)end
        assert(#events==0);visualOkay(0);quiet()
    ''',
    'repeated each recipe never adds drivers mesh mutation or idle work': r'''
        rosterStarted();local actors={};for key in pairs(RECIPE_PATHS)do local a=recipeActor(key,1000+#actors);actors[#actors+1]=a;recipeFire(a)end
        local work=#events;for i=1,100 do for _,a in ipairs(actors)do recipeFire(a)end;M.status()end
        assert(#events==work and #drivers==3 and M.status().visualDuplicates==800);visualOkay(8);quiet()
    ''',
    'stopped session and retired actors perform no rendering': r'''
        rosterStarted();local a=recipeActor('halo');assert(M.stop('travel'));local work=#events;printBaseline=prints;fileBaseline=fileOpens
        for i=1,20 do recipeFire(a)end;assert(#events==work and not M.status().active);quiet()
    ''',
    'fresh reentry clears dedup while reusing existing hooks': r'''
        rosterStarted();local a=recipeActor('banish');recipeFire(a);assert(M.stop('travel'));rosterStarted();recipeFire(a)
        assert(banishCalls==2 and M.status().visualAttempts==1 and registrationCount[RECIPE_PATHS.banish..':ReceiveBeginPlay']==1)
    ''',
    'native precull on all four attached recipes returns once without driver or retries': r'''
        rosterStarted();culled=true
        for i,key in ipairs({'teleport','pillar','halo','guardian'})do local a=recipeActor(key,1000+i);recipeFire(a);recipeFire(a)end
        assert(#wallSpawns==4 and #drivers==0 and #colorCalls==0 and #priorityCalls==0 and M.status().visualDuplicates==4);visualOkay(4);quiet()
        assert(M.status().visualSpawnsEmpty==4 and M.status().visualComponentsCreated==0 and M.status().visualTemplatesMissing==0)
    ''',
    'missing template is a native omission and not a global adapter failure': r'''
        rosterStarted();templateMissing=true
        for i,key in ipairs({'teleport','pillar','halo','guardian','rockwave_finish'})do recipeFire(recipeActor(key,1000+i))end
        assert(#wallSpawns==0 and #drivers==0 and #keeperCalls==0);visualOkay(5)
        assert(M.status().visualTemplatesMissing==5 and M.status().visualComponentsCreated==0)
        templateMissing=false;recipeFire(recipeActor('banish',1100));assert(banishCalls==1);visualOkay(6)
    ''',
    'one malformed Guardian component disables only its recipe': r'''
        rosterStarted();local a=recipeActor('guardian');a.Capsule=nil;recipeFire(a)
        assert(M.status().visualErrors==1 and M.status().active and M.status().visualCoverage:find('guardian:1:disabled',1,true))
        local logs=prints;recipeFire(recipeActor('guardian',1001));assert(prints==logs and #wallSpawns==0)
        recipeFire(recipeActor('banish',1002));recipeFire(recipeActor('halo',1003));assert(banishCalls==1 and #wallSpawns==1 and #drivers==1)
        fire(9000);assert(restores==1 and M.status().active)
    ''',
    'wrong attached component owner fails locally before fields colors or driver': r'''
        rosterStarted();wrongComponentOwner=true;local a=recipeActor('guardian');recipeFire(a)
        assert(M.status().visualErrors==1 and a.ParticleRef==nil and #colorCalls==0 and #priorityCalls==0 and #drivers==0 and M.status().active)
    ''',
    'wrong skin template type never reaches native spawn': r'''
        rosterStarted();PAWN.template.kind='Texture2D';recipeFire(recipeActor('halo'));assert(#wallSpawns==0 and #drivers==0 and M.status().visualErrors==1 and M.status().active)
    ''',
    'missing visual driver disables only dependent three recipes': r'''
        registry[DEBUG_DRIVER]=nil;local ok=M.start(provider,{});assert(ok)
        for _,key in ipairs({'pillar','halo','rockwave'})do assert(M.status().visualCoverage:find(key..':0:disabled',1,true))end
        recipeFire(recipeActor('guardian'));recipeFire(recipeActor('banish',1001));assert(#wallSpawns==1 and banishCalls==1 and M.status().active)
    ''',
    'driver configuration rejection isolates recipe without touching gameplay source': r'''
        rosterStarted();rejectDriver=true;local a=recipeActor('pillar');recipeFire(a)
        assert(#drivers==1 and drivers[1].destroying and a.Cylinder.scale.X==2.5 and M.status().visualErrors==1 and M.status().active)
    ''',
    'stop during template resolution prevents all later native rendering': r'''
        rosterStarted();templateCallback=function()assert(M.stop('fixture'))end
        recipeFire(recipeActor('guardian'));assert(#wallSpawns==0 and #drivers==0 and not M.status().active)
    ''',
    'stop inside native spawn prevents subsequent scale color ParticleRef or driver': r'''
        rosterStarted();spawnCallback=function()assert(M.stop('fixture'))end
        local a=recipeActor('halo');recipeFire(a);assert(#wallSpawns==1 and #scaleCalls==1 and #colorCalls==0 and #drivers==0 and a.ParticleRef==nil)
    ''',
    'actor destruction inside native spawn prevents subsequent mutation': r'''
        rosterStarted();local a=recipeActor('guardian');spawnCallback=function()a.destroying=true end;recipeFire(a)
        assert(#wallSpawns==1 and #scaleCalls==0 and #colorCalls==0 and a.ParticleRef==nil and #drivers==0)
    ''',
    'nested BeginPlay callback is suppressed by recipe reentry guard': r'''
        rosterStarted();spawnCallback=function()recipeFire(recipeActor('banish',1234))end;recipeFire(recipeActor('guardian'))
        assert(banishCalls==0 and #wallSpawns==1);visualOkay(1)
    ''',
    'stop during deferred driver spawn destroys it without configuration': r'''
        rosterStarted();driverSpawnCallback=function()assert(M.stop('fixture'))end;recipeFire(recipeActor('rockwave'))
        assert(#drivers==1 and drivers[1].destroying and #driverCalls==0 and count('driverFinish')==0 and not M.status().active)
    ''',
    'Halo divisor mismatch rejects unsupported field shape before native render': r'''
        rosterStarted();local a=recipeActor('halo');a.StartScaleDivisor=80;recipeFire(a)
        assert(#wallSpawns==0 and #scaleCalls==0 and #drivers==0 and M.status().visualErrors==1 and M.status().active)
    ''',
    'nonfinite Vyce duration fails branch before native team or driver': r'''
        rosterStarted();local a=recipeActor('rockwave');a.MaxTimeIncrease=0/0;recipeFire(a)
        assert(count('nativeTeam')==0 and #drivers==0 and M.status().visualErrors==1 and M.status().active)
    ''',
    'stop after attached world-scale must prevent later color and priority': r'''
        rosterStarted();boundary=function(kind)if kind=='scale'then assert(M.stop('fixture'))end end
        recipeFire(recipeActor('guardian'));assert(#scaleCalls==1 and #colorCalls==0 and #priorityCalls==0 and not M.status().active)
    ''',
    'stop after native team color must prevent a new visual driver spawn': r'''
        rosterStarted();boundary=function(kind)if kind=='nativeTeam'then assert(M.stop('fixture'))end end
        recipeFire(recipeActor('rockwave'));assert(#drivers==0 and not M.status().active)
    ''',
    'stop during GetHitIndicatorColor prevents parameter setter and sort': r'''
        rosterStarted();boundary=function(kind)if kind=='colorRead'then assert(M.stop('fixture'))end end
        recipeFire(recipeActor('guardian'));assert(count('colorRead')==1 and #colorCalls==0 and #priorityCalls==0 and not M.status().active)
    ''',
    'stop during native color setter prevents sort and driver creation': r'''
        rosterStarted();boundary=function(kind)if kind=='color'then assert(M.stop('fixture'))end end
        recipeFire(recipeActor('guardian'));assert(#colorCalls==1 and #priorityCalls==0 and #drivers==0 and not M.status().active)
    ''',
    'stop during FinishSpawningActor destroys driver before configure': r'''
        rosterStarted();boundary=function(kind)if kind=='driverFinish'then assert(M.stop('fixture'))end end
        recipeFire(recipeActor('rockwave'));assert(#drivers==1 and drivers[1].destroying and #driverCalls==0 and not M.status().active)
    ''',
    'actor world change during template stops attachment in old world': r'''
        rosterStarted();local a=recipeActor('guardian');templateCallback=function()a.world=object(8888,'World','/Next/World')end
        recipeFire(a);assert(#wallSpawns==0 and #drivers==0 and a.ParticleRef==nil)
    ''',
    'target destruction during template stops attachment': r'''
        rosterStarted();local a=recipeActor('guardian');templateCallback=function()a.Capsule.nativeAlive=false end
        recipeFire(a);assert(#wallSpawns==0 and #drivers==0 and a.ParticleRef==nil)
    ''',
    'stop during Rune attachment lookup prevents mesh asset lookup and Niagara template': r'''
        rosterStarted();boundary=function(kind)if kind=='attachment'then assert(M.stop('fixture'))end end
        recipeFire(recipeActor('teleport'));assert(#meshCalls==0 and count('meshAsset')==0 and templateCalls==0 and #wallSpawns==0)
    ''',
    'stop during Rune mesh asset lookup prevents mesh setter and template': r'''
        rosterStarted();boundary=function(kind)if kind=='meshAsset'then assert(M.stop('fixture'))end end
        recipeFire(recipeActor('teleport'));assert(#meshCalls==0 and templateCalls==0 and #wallSpawns==0)
    ''',
    'stop during Pillar native source-scale read prevents VFXAttach mutation': r'''
        rosterStarted();boundary=function(kind)if kind=='sourceScale'then assert(M.stop('fixture'))end end
        recipeFire(recipeActor('pillar'));assert(#scaleCalls==0 and #wallSpawns==0 and #drivers==0)
    ''',
    'stop during finish hit-location read prevents keeper spawn': r'''
        rosterStarted();boundary=function(kind)if kind=='hitLocation'then assert(M.stop('fixture'))end end
        recipeFire(recipeActor('rockwave_finish'));assert(#keeperCalls==0)
    ''',
    'stop during attached actor-location read prevents native spawn': r'''
        rosterStarted();local a=recipeActor('guardian')
        function a:K2_GetActorLocation()assert(M.stop('fixture'));return {X=1,Y=2,Z=3}end
        recipeFire(a);assert(#wallSpawns==0)
    ''',
}

HOST_CASES = {
    'solo adapter in copied party helper retains the party-root driver class': r'''
        A.validate=A.validateHost;A.helperPath=function()return HELPER_CLASS end;A.admitHelper=function()end
        rosterStarted(false);classGC();assert(HELPER.VisualDriverClass==registry[PARTY_DRIVER])
        recipeFire(recipeActor('halo'));visualOkay(1)
        assert(drivers[1].spawn.cls.path==PARTY_DRIVER and not M.status().preserveReplicationHost and assetLoads==0);quiet()
    ''',
    'party native helper retains exact party driver across pre-cast GC': r'''
        rosterStarted(true);classGC();assert(HELPER.VisualDriverClass==registry[PARTY_DRIVER]and registry[DEBUG_DRIVER]==nil)
        recipeFire(recipeActor('halo',1000,RPS,RPAWN));visualOkay(1)
        assert(drivers[1].spawn.cls.path==PARTY_DRIVER and M.status().visualDriverUses==1 and assetLoads==0);quiet()
    ''',
    'host repairs all eight recipes for current connected remote human': r'''
        rosterStarted(true);for key in pairs(RECIPE_PATHS)do recipeFire(recipeActor(key,1000,RPS,RPAWN))end
        visualOkay(8);assert(#wallSpawns==4 and #drivers==3 and banishCalls==1 and #keeperCalls==2)
        for _,c in ipairs(wallSpawns)do assert(c.template==RPAWN.template)end
        for _,d in ipairs(drivers)do assert(d.spawn.cls.path==PARTY_DRIVER)end;quiet()
    ''',
    'host six following pairs use remote native owner and party helper': r'''
        rosterStarted(true);for i in ipairs(FOLLOWING)do local a=following(i,4000+i,RPS,RPAWN);followFire(a);assert(lastRestore.ps==RPS and lastRestore.actor==a)end
        assert(restores==6 and M.status().active);quiet()
    ''',
    'host excludes remote bot disconnected old pawn and duplicate connection': r'''
        rosterStarted(true);RPS.bot=true;recipeFire(recipeActor('banish',1001,RPS,RPAWN));RPS.bot=false
        local connection=REMOTE.NetConnection;REMOTE.NetConnection=nil;recipeFire(recipeActor('banish',1002,RPS,RPAWN));REMOTE.NetConnection=connection
        recipeFire(recipeActor('banish',1003,RPS,PAWN));DRIVER.ClientConnections[2]=CONNECTION;recipeFire(recipeActor('banish',1004,RPS,RPAWN))
        assert(banishCalls==0);visualOkay(0);quiet()
    ''',
    'host current local human remains valid with remote party present': r'''
        rosterStarted(true);recipeFire(recipeActor('guardian'));assert(wallSpawns[1].template==PAWN.template);visualOkay(1);quiet()
    ''',
    'host role loss fails recipe before any rendered or gameplay mutation': r'''
        rosterStarted(true);ROLE_ALLOWED=false;recipeFire(recipeActor('rockwave',1000,RPS,RPAWN))
        assert(#events==0 and #drivers==0 and M.status().visualErrors==1)
    ''',
}

if __name__ == '__main__':
    source_bytes_sha256 = hashlib.sha256(SOURCE_PATH.read_bytes()).hexdigest()
    output = run_cases(ROSTER_SETUP, CASES)
    hosts = run_cases(ROSTER_SETUP + '\nhostSetup();preparePawn(RPAWN,RPS)\n', HOST_CASES)
    output['cases'].extend(hosts['cases'])
    output['passed'] += hosts['passed']
    output['total'] += hosts['total']
    output['source_bytes_sha256'] = source_bytes_sha256
    output['fixture_bytes_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    assert hashlib.sha256(SOURCE_PATH.read_bytes()).hexdigest() == source_bytes_sha256, 'Source changed during fixtures'
    print(json.dumps(output, indent=2))
    sys.exit(0 if output['passed'] == output['total'] else 1)
