"""Actual Rune ground-pool recipe: plain Actor ownership and authored cosmetics."""
import hashlib
import json
import sys
from effects_helper_fixtures import SOURCE_PATH, run_cases
from effects_roster_fixtures import ROSTER_SETUP

SETUP = ROSTER_SETUP + r'''
creationReadbackLogs=0;creationReadbackMessages={};local previousPrint=print
print=function(message,...)
 if tostring(message):find('CREATION_READBACK',1,true)then
  creationReadbackLogs=creationReadbackLogs+1;creationReadbackMessages[#creationReadbackMessages+1]=message
 end
 previousPrint(message,...)
end
POOL_PATH='/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/TeleportCircle/A_TeleportCircle.A_TeleportCircle_C'
POOL_HOOK=POOL_PATH..':ReceiveBeginPlay'
registry[POOL_PATH]=object(710,'BlueprintGeneratedClass',POOL_PATH)
function PS:IsABot()return self.bot==true end
function PS:GetPawn()return PC.Pawn end
function PAWN:IsFullyInitialized()return self.initialized~=false end
RUNE_PATH='/Game/Prometheus/Characters/ManipulatingMastermind/C_ManipulatingMastermind.C_ManipulatingMastermind_C'
function poolActor(id,ps)
 local a=object(id or 2000,'A_TeleportCircle_C','/Pool/'..(id or 2000),POOL_PATH);a.owner=ps or PS;a.instigator=a.owner:GetPawn()
 function a:GetOwnerPlayerState()error('plain Actor has no predicted owner API')end
 function a:GetInstigatorCharacter()error('plain Actor has no predicted instigator API')end
 setmetatable(a,{__index=function(_,key)
  if key=='bDisabledAndMarkedForDestruction'then error('plain Actor has no disabled property')end
 end})
 component(a,'VFXSpawn');component(a,'SkeletalMesh','SkeletalMeshComponent')
 a.VFXSpawn.location={X=0,Y=0,Z=1};a.SkeletalMesh.scale={X=1.15,Y=1.15,Z=1.15}
 a.SkeletalMesh.animation='native TeleportIdle';a.SkeletalMesh.materials='native overrides'
 return a
end
function poolFire(a)assert(hooks[POOL_HOOK],'pool hook unavailable')(a)end
function poolStarted(host)
 rosterStarted(host)
 readbackBaseline=creationReadbackLogs
 assert(not M.status().visualCoverage:find('teleport_pool:0:disabled',1,true),M.status().visualCoverage)
end
function quiet()
 local diagnostics=creationReadbackLogs-readbackBaseline
 assert(scans==scanBaseline and prints==printBaseline+diagnostics and fileOpens==fileBaseline+diagnostics)
end
function poolEmpty()assert(#wallSpawns==0 and #meshCalls==0 and #colorCalls==0);visualOkay(0);quiet()end
function poolFailed()
 local s=M.status();assert(s.active and s.visualErrors==1 and s.visualCoverage:find('teleport_pool:1:disabled',1,true),s.visualError)
end
'''

CASES = {
    'portal event receipt records actual render state transform and attachment as scalars': r'''
      poolStarted();local a=poolActor();a.InitialLifeSpan=7
      function a:GetLifeSpan()return 6 end
      function a.VFXSpawn:IsVisible()return true end;a.VFXSpawn.bHiddenInGame=false
      spawnCallback=function()
       local c=wallSpawns[#wallSpawns].component;c.Asset=PAWN.template;c.bHiddenInGame=false
       c.RelativeLocation={X=0,Y=0,Z=0};c.RelativeRotation={Pitch=0,Yaw=0,Roll=0};c.RelativeScale3D={X=1,Y=1,Z=1}
       function c:IsActive()return true end;function c:IsVisible()return true end
       function c:K2_GetComponentLocation()return {X=1,Y=2,Z=3}end
       function c:K2_GetComponentRotation()return {Pitch=0,Yaw=25,Roll=0}end
       function c:K2_GetComponentScale()return {X=1,Y=1,Z=1}end
       function c:GetAttachParent()return a.VFXSpawn end
      end
      poolFire(a);poolFire(a);assert(creationReadbackLogs==1)
      local message=creationReadbackMessages[1]
      for _,value in ipairs({'active=true','visible=true','hidden=false','world_location=1,2,3',
       'world_rotation=0,25,0','world_scale=1,1,1','relative_location=0,0,0','parent_matches=true','actor_initial_life=7','actor_remaining_life=6'})do
        assert(message:find(value,1,true),message)
      end
      quiet()
    ''',
    'exact plain Actor BeginPlay hook registered once across sessions': r'''
      poolStarted();M.stop('fixture');poolStarted();assert(registrationCount[POOL_HOOK]==1)
    ''',
    'ground pool gets current skin mesh exact attachment flags and team color once': r'''
      poolStarted();local a=poolActor();poolFire(a);poolFire(a);visualOkay(1)
      assert(#meshCalls==1 and meshCalls[1][1]==a.SkeletalMesh and meshCalls[1][2]==PAWN.attachment.asset and meshCalls[1][3])
      local c=wallSpawns[1];assert(#wallSpawns==1 and c.template==PAWN.template and c.target==a.VFXSpawn and c.socket=='None')
      assert(c.location.X==0 and c.location.Y==0 and c.location.Z==0 and c.angle.Pitch==0 and c.angle.Yaw==0 and c.angle.Roll==0)
      assert(c.mode==0 and c.destroy and c.activate and c.pool==0 and c.preCull)
      assert(#colorCalls==1 and colorCalls[1].component==c.component and colorCalls[1].key=='TeamColor')
      assert(colorCalls[1].value.R==0.1 and colorCalls[1].value.G==0.2 and colorCalls[1].value.B==0.3 and colorCalls[1].value.A==1)
      assert(events[1].kind=='attachment' and events[1].args[2]=='VFXShadow')
      local found=false;for _,e in ipairs(events)do if e.kind=='template'then assert(e.args[2]=='TeleportCirclePool');found=true end end;assert(found)
      assert(M.status().visualComponentsCreated==1 and M.status().visualDuplicates==1 and #drivers==0 and #keeperCalls==0)
      assert(a.VFXSpawn.location.Z==1 and a.SkeletalMesh.scale.X==1.15 and a.SkeletalMesh.animation=='native TeleportIdle' and a.SkeletalMesh.materials=='native overrides')
      assert(#scaleCalls==0);quiet()
    ''',
    'twenty native pool lifetimes cap event readback logs and add no scans or timers': r'''
      poolStarted();for i=1,20 do poolFire(poolActor(2000+i))end;visualOkay(20)
      assert(#wallSpawns==20 and #meshCalls==20 and #colorCalls==20 and #drivers==0 and creationReadbackLogs==8);quiet()
    ''',
    'dedup receipt separates reused address with a new actor fullname': r'''
      poolStarted();local a=poolActor();poolFire(a);local b=poolActor();b.path='/Pool/NewLifetime';poolFire(b);visualOkay(2);quiet()
    ''',
    'guest authority actor and foreign class world owner bot dead or destroyed excluded': r'''
      poolStarted();local changes={
       function(a)a.authority=false end,function(a)a.classPath='/Wrong/A_TeleportCircle.A_TeleportCircle_C'end,
       function(a)a.world=object(8000,'World','/Foreign')end,function(a)a.owner=nil end,
       function(a)a.owner=object(8000,'Actor','/ForeignOwner')end,
       function(a)a.owner=object(8000,'PlayerState_Game_C','/ForeignPS');function a.owner:IsABot()return false end end,
       function(a)a.destroying=true end,function(a)a.nativeAlive=false end}
      for i,change in ipairs(changes)do local a=poolActor(2000+i);change(a);poolFire(a)end
      PS.bot=true;poolFire(poolActor(2010));PS.bot=false
      PAWN.IsDead=function()return true end;poolFire(poolActor(2011));poolEmpty()
    ''',
    'owner state pawn mismatch excludes retired character pool': r'''
      poolStarted();local a=poolActor();PS.GetPawn=function()return object(7001,'Character_Base_C','/OldPawn')end;poolFire(a);poolEmpty()
    ''',
    'preexisting initial Rune pool resolves after effects start from exact native field': r'''
      PAWN.classPath=RUNE_PATH;local a=poolActor();PAWN.CurrentTeleportCircle=a
      poolStarted();local ok,result=M.refreshOwnedVisuals();assert(ok and result.inspected==1)
      poolFire(a);M.refreshOwnedVisuals();visualOkay(1);assert(#wallSpawns==1 and #meshCalls==1);quiet()
    ''',
    'early BeginPlay waits for fully initialized pawn and skin then readiness repairs once': r'''
      poolStarted();PAWN.classPath=RUNE_PATH;PAWN.initialized=false;local a=poolActor();PAWN.CurrentTeleportCircle=a
      poolFire(a);M.refreshOwnedVisuals();poolEmpty();PAWN.initialized=true
      M.refreshOwnedVisuals();visualOkay(1);assert(#wallSpawns==1 and #meshCalls==1);quiet()
    ''',
    'readiness refresh never reads native Rune field from other characters': r'''
      poolStarted();setmetatable(PAWN,{__index=function(_,key)if key=='CurrentTeleportCircle'then error('not Rune')end end})
      local ok,result=M.refreshOwnedVisuals();assert(ok and result.inspected==0);poolEmpty()
    ''',
    'readiness ignores wrong class pool and old actor with former instigator': r'''
      poolStarted();PAWN.classPath=RUNE_PATH;local a=poolActor();a.classPath='/Other/Actor';PAWN.CurrentTeleportCircle=a
      assert(M.refreshOwnedVisuals());a.classPath=POOL_PATH;a.instigator=object(7100,'Character_Base_C','/RetiredPawn')
      assert(M.refreshOwnedVisuals());poolEmpty()
    ''',
    'loss of full initialization during shadow asset read cancels following writes': r'''
      poolStarted();boundary=function(k)if k=='meshAsset'then PAWN.initialized=false end end;poolFire(poolActor())
      assert(#meshCalls==0 and #wallSpawns==0 and M.status().visualErrors==0);quiet()
    ''',
    'loss of full initialization during template read cancels spawn': r'''
      poolStarted();templateCallback=function()PAWN.initialized=false end;poolFire(poolActor())
      assert(#meshCalls==1 and #wallSpawns==0 and M.status().visualErrors==0);quiet()
    ''',
    'native Actor instigator excludes previous pawn even when PlayerState still matches': r'''
      poolStarted();local a=poolActor();a.instigator=object(7001,'Character_Base_C','/OldPawn');poolFire(a);poolEmpty()
    ''',
    'missing shadow attachment still creates native independent pool branch': r'''
      poolStarted();attachmentMissing=true;poolFire(poolActor());visualOkay(1)
      assert(#meshCalls==0 and #wallSpawns==1 and #colorCalls==1);quiet()
    ''',
    'missing source mesh still creates native independent pool branch': r'''
      poolStarted();PAWN.attachment.asset=nil;poolFire(poolActor());visualOkay(1)
      assert(#meshCalls==0 and #wallSpawns==1 and #colorCalls==1);quiet()
    ''',
    'missing skin pool template keeps mesh copy but does not color or spawn': r'''
      poolStarted();templateMissing=true;poolFire(poolActor());visualOkay(1)
      assert(#meshCalls==1 and #wallSpawns==0 and #colorCalls==0 and M.status().visualTemplatesMissing==1)
      assert(M.status().visualLastMissingTemplate=='TeleportCirclePool');quiet()
    ''',
    'native precull nil remains a completed single attempt without color or retry': r'''
      poolStarted();culled=true;local a=poolActor();poolFire(a);poolFire(a);visualOkay(1)
      assert(#wallSpawns==1 and #colorCalls==0 and M.status().visualSpawnsEmpty==1);quiet()
    ''',
    'foreign source attachment fails only pool recipe before writes': r'''
      poolStarted();PAWN.attachment.owner=PS;poolFire(poolActor());poolFailed()
      assert(#meshCalls==0 and #wallSpawns==0);local n=#events;poolFire(poolActor(2001));assert(#events==n)
    ''',
    'foreign destination component fails before skin reads or writes': r'''
      poolStarted();local a=poolActor();a.SkeletalMesh.owner=PS;poolFire(a);poolFailed()
      assert(#meshCalls==0 and #wallSpawns==0 and count('attachment')==0)
    ''',
    'foreign returned component receives no team color': r'''
      poolStarted();wrongComponentOwner=true;poolFire(poolActor());assert(#wallSpawns==1 and #colorCalls==0 and M.status().visualErrors==0)
    ''',
    'nested hook during skin copy cannot duplicate native render': r'''
      poolStarted();local a=poolActor();boundary=function(k)if k=='meshSet'then poolFire(a)end end
      poolFire(a);visualOkay(1);assert(#wallSpawns==1 and #meshCalls==1);quiet()
    ''',
    'stop during attachment getter prevents mesh and particle work': r'''
      poolStarted();boundary=function(k)if k=='attachment'then M.stop('nested')end end;poolFire(poolActor())
      assert(#meshCalls==0 and #wallSpawns==0 and not M.status().active)
    ''',
    'stop during mesh setter prevents particle work and does not replay': r'''
      poolStarted();local a=poolActor();boundary=function(k)if k=='meshSet'then M.stop('nested')end end;poolFire(a);poolFire(a)
      assert(#meshCalls==1 and #wallSpawns==0 and not M.status().active)
    ''',
    'owner changes during template getter cancels before native spawn': r'''
      poolStarted();local a=poolActor();templateCallback=function()a.owner=nil end;poolFire(a)
      assert(#meshCalls==1 and #wallSpawns==0 and M.status().visualErrors==0);quiet()
    ''',
    'actor authority changes during template getter cancels before spawn': r'''
      poolStarted();local a=poolActor();templateCallback=function()a.authority=false end;poolFire(a)
      assert(#wallSpawns==0 and M.status().visualErrors==0);quiet()
    ''',
    'current character changes during mesh setter cancels before template lookup': r'''
      poolStarted();boundary=function(k)if k=='meshSet'then PC.Pawn=nil end end;poolFire(poolActor())
      assert(#meshCalls==1 and templateCalls==0 and #wallSpawns==0 and M.status().visualErrors==0);quiet()
    ''',
    'world changes during native spawn prevents returned component mutation': r'''
      poolStarted();local a=poolActor();spawnCallback=function()a.world=object(7000,'World','/Other')end;poolFire(a)
      assert(#wallSpawns==1 and #colorCalls==0 and M.status().visualErrors==0);quiet()
    ''',
    'stop during native spawn prevents color lookup and parameter mutation': r'''
      poolStarted();spawnCallback=function()M.stop('nested')end;poolFire(poolActor())
      assert(#wallSpawns==1 and #colorCalls==0 and count('colorRead')==0 and not M.status().active)
    ''',
    'owner changes during color getter prevents parameter mutation': r'''
      poolStarted();local a=poolActor();boundary=function(k)if k=='colorRead'then a.owner=nil end end;poolFire(a)
      assert(#wallSpawns==1 and #colorCalls==0 and M.status().visualErrors==0);quiet()
    ''',
    'uncertain mesh setter failure is isolated and never retried': r'''
      poolStarted();local a=poolActor();a.SkeletalMesh.SetSkinnedAssetAndUpdate=function()error('native setter failed')end
      poolFire(a);poolFailed();poolFire(a);assert(#wallSpawns==0)
    ''',
    'stop then new session permits its own distinct native pool lifetime': r'''
      poolStarted();poolFire(poolActor());M.stop('fixture');poolStarted();poolFire(poolActor(2001));visualOkay(1)
      assert(#wallSpawns==2 and registrationCount[POOL_HOOK]==1);quiet()
    ''',
}

HOST_CASES = {
    'readiness resolves initial local and remote native Rune pointers without world inventory': r'''
      poolStarted(true);PAWN.classPath=RUNE_PATH;RPAWN.classPath=RUNE_PATH
      PAWN.CurrentTeleportCircle=poolActor(2000,PS);RPAWN.CurrentTeleportCircle=poolActor(2001,RPS)
      local ok,result=M.refreshOwnedVisuals();assert(ok and result.inspected==2);M.refreshOwnedVisuals()
      visualOkay(2);assert(#wallSpawns==2 and #meshCalls==2);quiet()
    ''',
    'listen host and connected remote human pools use their own skin and owner': r'''
      poolStarted(true);local a=poolActor(2000,PS);local b=poolActor(2001,RPS);poolFire(a);poolFire(b);visualOkay(2)
      assert(wallSpawns[1].template==PAWN.template and wallSpawns[2].template==RPAWN.template)
      assert(meshCalls[2][2]==RPAWN.attachment.asset and #colorCalls==2);quiet()
    ''',
    'remote bot disconnected controller and stale pawn are excluded': r'''
      poolStarted(true);RPS.bot=true;poolFire(poolActor(2000,RPS));RPS.bot=false
      local old=REMOTE.NetConnection;REMOTE.NetConnection=nil;poolFire(poolActor(2001,RPS));REMOTE.NetConnection=old
      REMOTE.Pawn=PAWN;poolFire(poolActor(2002,RPS));poolEmpty()
    ''',
    'remote human loss during template lookup cancels render': r'''
      poolStarted(true);templateCallback=function()REMOTE.NetConnection=nil end;poolFire(poolActor(2000,RPS))
      assert(#meshCalls==1 and #wallSpawns==0 and M.status().visualErrors==0);quiet()
    ''',
    'host admission loss during spawn prevents color and remains a cancellation': r'''
      poolStarted(true);spawnCallback=function()ROLE_ALLOWED=false end;poolFire(poolActor(2000,RPS))
      assert(#wallSpawns==1 and #colorCalls==0 and M.status().visualErrors==0);quiet()
    ''',
}

if __name__ == '__main__':
    solo = run_cases(SETUP, CASES)
    hosts = run_cases(SETUP + '\nhostSetup();preparePawn(RPAWN,RPS)\n', HOST_CASES)
    result = {'passed': solo['passed'] + hosts['passed'], 'total': solo['total'] + hosts['total'],
              'sourceSha256': hashlib.sha256(SOURCE_PATH.read_bytes()).hexdigest(), 'solo': solo, 'host': hosts}
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['passed'] == result['total'] else 1)
