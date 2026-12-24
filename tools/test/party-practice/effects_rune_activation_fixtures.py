"""Rune activation flash uses its authored event and native local-only renderer."""
import hashlib
import json
import sys
from effects_helper_fixtures import SOURCE_PATH, run_cases
from effects_rune_pool_fixtures import SETUP as POOL_SETUP

SETUP = POOL_SETUP + r'''
ABILITY_PATH='/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/TeleportCircle/GA_TeleportCircleTeleport.GA_TeleportCircleTeleport_C'
ABILITY_HOOK=ABILITY_PATH..':OnChannelingStarted'
registry[ABILITY_PATH]=object(800,'BlueprintGeneratedClass',ABILITY_PATH)
ID_PATH='/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystemWithId'
activationCalls={}
registry[ID_PATH]=fn(ID_PATH,function(library,id,ps,location,angle,scale,lifetime,attach,colors,destroy,activate,precull,replication)
 assert(library==PM)
 local c={id=id:ToString(),ps=ps,location=location,angle=angle,scale=scale,lifetime=lifetime,
  attach=attach,colors=colors,destroy=destroy,activate=activate,precull=precull,replication=replication}
 activationCalls[#activationCalls+1]=c;record('activation',c)
end)
local findObject=StaticFindObject
function StaticFindObject(path)
 if nativeCallsOnly and path:find('/Game/',1,true) and path:find(':',1,true)then error('shipped BP invocation lookup: '..path)end
 return findObject(path)
end
function activation(id,pawn,ps)
 local a=object(id or 850,'GA_TeleportCircleTeleport_C','/Ability/'..(id or 850),ABILITY_PATH)
 a.pawn=pawn or PAWN;a.ps=ps or PS;a.nativeAuthority=true
 function a:GetOwningCharacter()record('abilityPawn',self);return self.pawn end
 function a:GetOwningPlayerState()record('abilityPS',self);return self.ps end
 function a:K2_HasAuthority()return self.nativeAuthority end
 for _,key in ipairs({'GetOwnerPlayerState','GetInstigatorCharacter','HasAuthority','IsActorBeingDestroyed','GetWorld','GetOwnerCharacter'})do
  a[key]=function()error('wrong UObject API: '..key)end
 end
 setmetatable(a,{__index=function(_,key)if key=='bDisabledAndMarkedForDestruction'then error('Actor field on ability')end end})
 return a
end
function runePool(pawn,ps,id)
 pawn.classPath=RUNE_PATH;local pool=poolActor(id or 2000,ps);pawn.CurrentTeleportCircle=pool
 function pool:K2_GetActorLocation()record('portalLocation',self);return self.location or {X=731,Y=-922,Z=10}end
 return pool
end
function activationFire(a)assert(hooks[ABILITY_HOOK],'missing exact activation event')(a)end
function activationStarted(host)
 poolStarted(host);nativeCallsOnly=true
end
function activationQuiet()assert(#wallSpawns==0 and #meshCalls==0 and #keeperCalls==0 and #drivers==0);quiet()end
'''

CASES = {
    'exact event restores authored skin ID transform lifetime and flags through native local renderer': r'''
      activationStarted();local pool=runePool(PAWN,PS);activationFire(activation());visualOkay(1)
      assert(#activationCalls==1);local c=activationCalls[1]
      assert(c.id=='TeleportPressed' and c.ps==PS and c.location.X==731 and c.location.Y==-922 and c.location.Z==10)
      assert(c.angle.Pitch==0 and c.angle.Yaw==0 and c.angle.Roll==0 and c.scale.X==1 and c.scale.Y==1 and c.scale.Z==1)
      assert(c.lifetime==-1 and not c.attach and c.colors and c.destroy and c.activate and not c.precull and c.replication==0)
      assert(templateCalls==0 and count('attachment')==0 and pool.owner==PS and PAWN.CurrentTeleportCircle==pool)
      assert(registrationCount[ABILITY_HOOK]==1);activationQuiet()
    ''',
    'same ability and pool allow consecutive activations including a cancelled preceding cast': r'''
      activationStarted();runePool(PAWN,PS);local a=activation();activationFire(a);activationFire(a);visualOkay(2)
      assert(#activationCalls==2 and M.status().visualDuplicates==0);activationQuiet()
    ''',
    'new current portal uses its current location on next activation': r'''
      activationStarted();runePool(PAWN,PS);local a=activation();activationFire(a)
      local pool=runePool(PAWN,PS,2001);pool.location={X=1,Y=2,Z=3};activationFire(a)
      assert(#activationCalls==2 and activationCalls[2].location.X==1 and activationCalls[2].location.Z==3);visualOkay(2);activationQuiet()
    ''',
    'twenty activation events add no polling global inventory helper calls or success logs': r'''
      activationStarted();runePool(PAWN,PS);local a=activation();for i=1,20 do activationFire(a)end
      visualOkay(20);assert(#activationCalls==20 and M.status().localNiagaraCalls==0);activationQuiet()
    ''',
    'nested activation notification during native call cannot duplicate render': r'''
      activationStarted();runePool(PAWN,PS);local a=activation()
      boundary=function(k)if k=='activation'then activationFire(a)end end;activationFire(a)
      assert(#activationCalls==1);visualOkay(1);activationQuiet()
    ''',
    'guest event or nonauthoritative pawn is excluded': r'''
      activationStarted();runePool(PAWN,PS);local a=activation();a.nativeAuthority=false;activationFire(a)
      a.nativeAuthority=true;PAWN.authority=false;activationFire(a)
      assert(#activationCalls==0 and M.status().visualAttempts==0 and M.status().visualErrors==0);activationQuiet()
    ''',
    'missing owning character or PlayerState does not call Actor APIs on ability': r'''
      activationStarted();local a=activation();a.pawn=nil;activationFire(a);a.pawn=PAWN;a.ps=nil;activationFire(a)
      assert(#activationCalls==0 and M.status().visualErrors==0);activationQuiet()
    ''',
    'foreign owning PlayerState or old character is excluded': r'''
      activationStarted();runePool(PAWN,PS);local a=activation();a.ps=object(880,'PlayerState_Game_C','/Foreign');activationFire(a)
      a.ps=PS;a.pawn=object(881,'Character_Base_C','/OldPawn');activationFire(a)
      assert(#activationCalls==0 and M.status().visualAttempts==0);activationQuiet()
    ''',
    'wrong exact ability class is excluded': r'''
      activationStarted();runePool(PAWN,PS);local a=activation();a.classPath='/Other/GA_TeleportCircleTeleport';activationFire(a)
      assert(#activationCalls==0 and M.status().visualAttempts==0);activationQuiet()
    ''',
    'wrong owning character class does not read Rune pool field': r'''
      activationStarted();setmetatable(PAWN,{__index=function(_,k)if k=='CurrentTeleportCircle'then error('Rune field on another class')end end})
      activationFire(activation());assert(#activationCalls==0 and M.status().visualErrors==0);activationQuiet()
    ''',
    'missing or wrong pool class has no native request': r'''
      activationStarted();PAWN.classPath=RUNE_PATH;local a=activation();activationFire(a)
      PAWN.CurrentTeleportCircle=object(881,'Actor','/OtherPool');activationFire(a)
      assert(#activationCalls==0 and M.status().visualErrors==0);activationQuiet()
    ''',
    'foreign world owner old instigator or destroyed pool is excluded': r'''
      activationStarted();local changes={
       function(p)p.world=object(990,'World','/Other')end,function(p)p.owner=nil end,
       function(p)p.instigator=object(991,'Character_Base_C','/OldRune')end,function(p)p.destroying=true end}
      for i,change in ipairs(changes)do local p=runePool(PAWN,PS,2000+i);change(p);activationFire(activation(850+i))end
      assert(#activationCalls==0 and M.status().visualErrors==0);activationQuiet()
    ''',
    'pool location read losing native ownership cancels before render': r'''
      activationStarted();local p=runePool(PAWN,PS);boundary=function(k)if k=='portalLocation'then p.owner=nil end end
      activationFire(activation());assert(#activationCalls==0 and M.status().visualErrors==0);activationQuiet()
    ''',
    'pool location read replacing current pool cancels before render': r'''
      activationStarted();runePool(PAWN,PS);boundary=function(k)if k=='portalLocation'then PAWN.CurrentTeleportCircle=nil end end
      activationFire(activation());assert(#activationCalls==0 and M.status().visualErrors==0);activationQuiet()
    ''',
    'pool location read changing ability owner cancels before render': r'''
      activationStarted();runePool(PAWN,PS);local a=activation();boundary=function(k)if k=='portalLocation'then a.ps=nil end end
      activationFire(a);assert(#activationCalls==0 and M.status().visualErrors==0);activationQuiet()
    ''',
    'pool location read losing pawn readiness cancels before render': r'''
      activationStarted();runePool(PAWN,PS);boundary=function(k)if k=='portalLocation'then PAWN.initialized=false end end
      activationFire(activation());assert(#activationCalls==0 and M.status().visualErrors==0);activationQuiet()
    ''',
    'stop in location getter prevents request and later stopped events': r'''
      activationStarted();runePool(PAWN,PS);boundary=function(k)if k=='portalLocation'then M.stop('exit')end end
      local a=activation();activationFire(a);activationFire(a);assert(#activationCalls==0 and not M.status().active)
    ''',
    'stop within native request issues only that one request': r'''
      activationStarted();runePool(PAWN,PS);boundary=function(k)if k=='activation'then M.stop('exit')end end
      local a=activation();activationFire(a);activationFire(a);assert(#activationCalls==1 and not M.status().active)
    ''',
    'invalid portal position isolates activation recipe before native call': r'''
      activationStarted();local p=runePool(PAWN,PS);p.location={X=0/0,Y=2,Z=3};local a=activation();activationFire(a);activationFire(a)
      assert(#activationCalls==0 and M.status().visualErrors==1 and M.status().visualCoverage:find('teleport_pressed:1:disabled',1,true))
    ''',
    'uncertain native failure disables activation recipe without replay or gameplay changes': r'''
      activationStarted();runePool(PAWN,PS);registry[ID_PATH]=fn(ID_PATH,function()error('native failure')end)
      local a=activation();activationFire(a);activationFire(a);assert(M.status().visualErrors==1 and M.status().visualAttempts==1)
      assert(#activationCalls==0 and M.status().active)
    ''',
}

HOST_CASES = {
    'listen host and connected remote human render locally without additional replication': r'''
      activationStarted(true);runePool(PAWN,PS,2000);runePool(RPAWN,RPS,2001)
      activationFire(activation());activationFire(activation(851,RPAWN,RPS));visualOkay(2)
      assert(#activationCalls==2 and activationCalls[1].ps==PS and activationCalls[2].ps==RPS)
      assert(activationCalls[1].replication==0 and activationCalls[2].replication==0);activationQuiet()
    ''',
    'remote bot or disconnected human gets no supplemental activation': r'''
      activationStarted(true);runePool(RPAWN,RPS);RPS.bot=true;activationFire(activation(850,RPAWN,RPS));RPS.bot=false
      REMOTE.NetConnection=nil;activationFire(activation(851,RPAWN,RPS));assert(#activationCalls==0);activationQuiet()
    ''',
    'connection loss during pool location read cancels remote render': r'''
      activationStarted(true);runePool(RPAWN,RPS);boundary=function(k)if k=='portalLocation'then REMOTE.NetConnection=nil end end
      activationFire(activation(850,RPAWN,RPS));assert(#activationCalls==0 and M.status().visualErrors==0);activationQuiet()
    ''',
}

if __name__ == '__main__':
    solo = run_cases(SETUP, CASES)
    host = run_cases(SETUP + '\nhostSetup();preparePawn(RPAWN,RPS)\n', HOST_CASES)
    result = {'passed': solo['passed'] + host['passed'], 'total': solo['total'] + host['total'],
              'sourceSha256': hashlib.sha256(SOURCE_PATH.read_bytes()).hexdigest(), 'solo': solo, 'host': host}
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['passed'] == result['total'] else 1)
