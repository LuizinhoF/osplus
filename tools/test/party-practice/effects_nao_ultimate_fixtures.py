"""Nao arrival cosmetic tail: exact native arguments, scope and event lifetime.

Runs the real effects module. Mocks prove invocation/ownership boundaries, not
visible Niagara or audible Wwise behavior in the shipping renderer.
"""
import hashlib
import json
from effects_helper_fixtures import SOURCE_PATH, run_cases
from effects_roster_fixtures import ROSTER_SETUP

SETUP = ROSTER_SETUP + r'''
NAO='/Game/Prometheus/Characters/Healer/C_Healer.C_Healer_C'
ARRIVAL='/Game/Prometheus/Characters/Healer/Abilities/Special/HV_BlindingAegisHealerStun.HV_BlindingAegisHealerStun_C'
RECIPE_PATHS.nao_healdash=ARRIVAL
registry[ARRIVAL]=object(7800,'BlueprintGeneratedClass',ARRIVAL)
ID_SPAWN='/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystemWithId'
arrivalCalls={}
registry[ID_SPAWN]=fn(ID_SPAWN,function(lib,id,ps,location,rotation,scale,life,attach,color,destroy,activate,cull,replication)
 assert(lib==PM)
 local call={id=id:ToString(),ps=ps,location=location,rotation=rotation,scale=scale,life=life,
  attach=attach,color=color,destroy=destroy,activate=activate,cull=cull,replication=replication}
 arrivalCalls[#arrivalCalls+1]=call;record('arrival',call)
 if nativeFailure then error('native call failure')end
end)
function PAWN:IsFullyInitialized()return true end
PAWN.classPath=NAO
function arrival(id,ps,pawn)
 local a=recipeActor('nao_healdash',id or 7900,ps,pawn)
 a.LifegripVFXID=name('LifeGrip');a.heals=0;a.multicasts=0;a.collision=123
 function a:K2_GetActorLocation()record('arrivalLocation',self);return self.location or {X=17,Y=-39,Z=87}end
 function a:ReceiveBeginPlay()error('must not replay collision initialization')end
 function a:OnVolumeBeginOverlap()error('must not replay healing')end
 function a:Multicast_SFX_Heal()error('must not duplicate native all-role heal audio')end
 return a
end
function arrivalOkay(n)
 local s=M.status();assert(s.active and s.visualErrors==0,s.visualError)
 assert(#arrivalCalls==n);quiet()
end
'''

CASES = {
    'arrival restores exact skin ID owner position and twelve shipping Niagara arguments': r'''
      rosterStarted();local a=arrival();recipeFire(a);arrivalOkay(1)
      local c=arrivalCalls[1]
      assert(c.id=='LifeGrip' and c.ps==PS and c.location.X==17 and c.location.Y==-39 and c.location.Z==87)
      assert(c.rotation.Pitch==0 and c.rotation.Yaw==0 and c.rotation.Roll==0)
      assert(c.scale.X==1 and c.scale.Y==1 and c.scale.Z==1 and c.life==-1)
      assert(not c.attach and c.color and c.destroy and c.activate and c.cull and c.replication==0)
      assert(a.heals==0 and a.multicasts==0 and a.collision==123 and #drivers==0 and #wallSpawns==0)
    ''',
    'duplicate actor callback cannot replay arrival burst': r'''
      rosterStarted();local a=arrival();recipeFire(a);for i=1,10 do recipeFire(a)end
      arrivalOkay(1);assert(M.status().visualDuplicates==10)
    ''',
    'distinct bursts remain event driven without inventories logs timers or components': r'''
      rosterStarted();for i=1,100 do recipeFire(arrival(7900+i))end
      arrivalOkay(100);assert(#drivers==0 and #wallSpawns==0 and templateCalls==0)
      for i=1,100 do M.status()end;arrivalOkay(100)
    ''',
    'guest proxy relies on native client cosmetics': r'''
      rosterStarted();local a=arrival();a.authority=false;recipeFire(a);arrivalOkay(0)
    ''',
    'actor exact class does not admit an unrelated hit volume': r'''
      rosterStarted();local a=arrival();a.classPath=RECIPE_PATHS.guardian;recipeFire(a);arrivalOkay(0)
    ''',
    'Nao actor instigated by a different character cannot invoke this tail': r'''
      rosterStarted();PAWN.classPath='/Game/Prometheus/Characters/RockOni/C_RockOni.C_RockOni_C'
      recipeFire(arrival());arrivalOkay(0)
    ''',
    'native destroying disabled invalid and foreign-world volumes are ignored': r'''
      rosterStarted();local a=arrival();a.destroying=true;recipeFire(a)
      a=arrival(7901);a.bDisabledAndMarkedForDestruction=true;recipeFire(a)
      a=arrival(7902);a.nativeAlive=false;recipeFire(a)
      a=arrival(7903);a.world=object(7950,'World','/Other');recipeFire(a);arrivalOkay(0)
    ''',
    'stale owner and instigator cannot borrow local skin or color': r'''
      rosterStarted();local a=arrival();a.owner=object(7950,'PlayerState_Game_C','/OldPS');recipeFire(a)
      a=arrival(7901);a.instigator=object(7951,'C_Healer_C','/OldPawn');recipeFire(a);arrivalOkay(0)
    ''',
    'destroying uninitialized or dead current Nao cannot emit arrival': r'''
      rosterStarted();PAWN.destroying=true;recipeFire(arrival())
      PAWN.destroying=false;function PAWN:IsFullyInitialized()return false end;recipeFire(arrival(7901))
      function PAWN:IsFullyInitialized()return true end;function PAWN:IsDead()return true end
      recipeFire(arrival(7902));arrivalOkay(0)
    ''',
    'source ID drift is isolated without substituting default assets or touching gameplay': r'''
      rosterStarted();local a=arrival();a.LifegripVFXID=name('Unknown');recipeFire(a)
      assert(#arrivalCalls==0 and M.status().visualErrors==1 and M.status().active)
      recipeFire(arrival(7901));assert(#arrivalCalls==0);fire(9000);assert(restores==1)
    ''',
    'nonfinite native location prevents any visual request': r'''
      rosterStarted();local a=arrival();a.location={X=0/0,Y=0,Z=0};recipeFire(a)
      assert(#arrivalCalls==0 and M.status().visualErrors==1 and M.status().active)
    ''',
    'missing native library cannot fall back to replaying actor events': r'''
      rosterStarted();registry[PM.path]=nil;recipeFire(arrival())
      assert(#arrivalCalls==0 and M.status().visualErrors==1 and M.status().active)
    ''',
    'stop while reading location prevents later native calls': r'''
      rosterStarted();boundary=function(kind)if kind=='arrivalLocation'then M.stop('test')end end
      recipeFire(arrival());assert(#arrivalCalls==0 and not M.status().active)
    ''',
    'travel while reading location prevents later native calls': r'''
      rosterStarted();boundary=function(kind)if kind=='arrivalLocation'then WORLD=object(7951,'World','/Next');VIEW.world=WORLD end end
      recipeFire(arrival());assert(#arrivalCalls==0)
    ''',
    'pawn or owner replacement while reading location cancels the native request': r'''
      rosterStarted();boundary=function(kind,e)if kind=='arrivalLocation'then e.args[1].owner=object(7951,'PlayerState_Game_C','/NextPS')end end
      recipeFire(arrival());arrivalOkay(0)
    ''',
    'stop while resolving native library prevents spawn': r'''
      rosterStarted();local old=StaticFindObject
      function StaticFindObject(path)if path==PM.path then M.stop('test')end;return old(path)end
      recipeFire(arrival());assert(#arrivalCalls==0 and not M.status().active)
    ''',
    'reentrant native event is deduplicated while outer invocation is busy': r'''
      rosterStarted();local a=arrival();boundary=function(kind)if kind=='arrival'then recipeFire(a)end end
      recipeFire(a);arrivalOkay(1)
    ''',
    'stop inside native spawn cannot schedule retries or retain a component': r'''
      rosterStarted();local a=arrival();boundary=function(kind)if kind=='arrival'then M.stop('test')end end
      recipeFire(a);recipeFire(a);assert(#arrivalCalls==1 and not M.status().active and #drivers==0)
    ''',
    'uncertain native invocation failure is never retried': r'''
      rosterStarted();nativeFailure=true;local a=arrival();recipeFire(a);recipeFire(a)
      assert(#arrivalCalls==1 and M.status().visualErrors==1 and M.status().active)
    ''',
    'stop and fresh session retain a single hook and admit new casts': r'''
      rosterStarted();recipeFire(arrival());assert(M.stop('test'));rosterStarted()
      recipeFire(arrival(7901));arrivalOkay(2);assert(registrationCount[ARRIVAL..':ReceiveBeginPlay']==1)
    ''',
}

HOST_CASES = {
    'listen host emits each local and connected human arrival with its own owner': r'''
      rosterStarted(true);recipeFire(arrival());recipeFire(arrival(7901,RPS,RPAWN));arrivalOkay(2)
      assert(arrivalCalls[1].ps==PS and arrivalCalls[2].ps==RPS)
      assert(arrivalCalls[1].replication==0 and arrivalCalls[2].replication==0)
    ''',
    'disconnected remote human and bot never receive synthetic arrival': r'''
      rosterStarted(true);DRIVER.ClientConnections={GetArrayNum=function()return 0 end}
      recipeFire(arrival(7901,RPS,RPAWN));RPS.bot=true;recipeFire(arrival(7902,RPS,RPAWN));arrivalOkay(0)
    ''',
    'connected bot is rejected': r'''
      rosterStarted(true);RPS.bot=true;recipeFire(arrival(7901,RPS,RPAWN));arrivalOkay(0)
    ''',
    'remote pawn replacement between location and spawn is rejected': r'''
      rosterStarted(true);boundary=function(kind)if kind=='arrivalLocation'then REMOTE.Pawn=PAWN end end
      recipeFire(arrival(7901,RPS,RPAWN));arrivalOkay(0)
    ''',
    'host admission revoked before callback cannot emit arrival': r'''
      rosterStarted(true);ROLE_ALLOWED=false;recipeFire(arrival());assert(#arrivalCalls==0)
    ''',
}

if __name__ == '__main__':
    results = [run_cases(SETUP, CASES), run_cases(SETUP + '\nhostSetup();preparePawn(RPAWN,RPS);RPAWN.classPath=NAO\n', HOST_CASES)]
    result = {'source': str(SOURCE_PATH), 'source_sha256': hashlib.sha256(SOURCE_PATH.read_bytes()).hexdigest(),
              'passed': sum(r['passed'] for r in results), 'total': sum(r['total'] for r in results),
              'cases': [c for r in results for c in r['cases']]}
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result['passed'] != result['total']))
