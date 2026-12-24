"""Inherited Oni presentation: real Lua event, source shape, bounded cleanup."""
import json
from effects_helper_fixtures import run_cases
from effects_wall_fixtures import WALL_SETUP

SETUP = WALL_SETUP + r'''
CHAIN='/Game/Prometheus/Characters/SharedOni/Abilities/Proj_OniChainAttack_Base.Proj_OniChainAttack_Base_C'
ROCK='/Game/Prometheus/Characters/RockOni/Abilities/Primary/Proj_RockOniChainLightning.Proj_RockOniChainLightning_C'
EDM='/Game/Prometheus/Characters/EDMOni/Abilities/Primary/Proj_EDMOniChainLightning.Proj_EDMOniChainLightning_C'
registry[CHAIN]=object(4400,'BlueprintGeneratedClass',CHAIN)
chainCalls={};chainBeams={};chainImpacts={};chainDestroyed={}
function PAWN:IsFullyInitialized()return not uninitialized end
function PAWN:GetNiagaraTemplate(id,out)
 if boundary then boundary('template')end
 out.OutTemplate=self.template;return not (missing==id:ToString())
end
function endpoint(id)
 local a=object(id,'Character_Base_C','/Endpoint/'..id)
 a.RootComponent=object(id+100,'SceneComponent',a.path..'.Root');a.RootComponent.owner=a
 function a:K2_GetRootComponent()return self.RootComponent end
 function a:K2_GetActorLocation()return {X=12,Y=23,Z=34}end
 return a
end
FROM=endpoint(7000);TO=endpoint(8000)
registry[SPAWN_PATH]=fn(SPAWN_PATH,function(lib,template,root,socket,position,rotation,mode,destroy,activate,pool,cull)
 chainCalls[#chainCalls+1]={template=template,root=root,socket=socket:ToString(),position=position,
  rotation=rotation,mode=mode,destroy=destroy,activate=activate,pool=pool,cull=cull}
 if emptyBeam then return nil end
 local c=object(9000+#chainBeams,'NiagaraComponent','/OniBeam/'..(#chainBeams+1));c.owner=root.owner;c.parent=root
 function c:GetAttachParent()return self.parent end
 registry[c.path]=c;chainBeams[#chainBeams+1]=c
 if boundary then boundary('spawn')end
 return c
end)
registry['/Script/Niagara.NiagaraComponent:SetVariableObject']=fn('SetVariableObject',function(c,key,target)
 assert(key:ToString()=='EndActor');c.endActor=target;if boundary then boundary('endActor')end
end)
registry['/Script/Engine.ActorComponent:SetActive']=fn('SetActive',function(c,active,reset)
 c.active=active;c.reset=reset;if boundary then boundary('activate')end
end)
registry['/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAtLocation']=fn('SpawnSystemAtLocation',function(lib,world,template,position,rotation,scale,destroy,activate,pool,cull)
 chainImpacts[#chainImpacts+1]={world=world,template=template,position=position,rotation=rotation,scale=scale,destroy=destroy,activate=activate,pool=pool,cull=cull}
 if boundary then boundary('impact')end
 if emptyImpact then return nil end
 return object(9900,'NiagaraComponent','/Impact')
end)
registry['/Script/Engine.ActorComponent:K2_DestroyComponent']=fn('K2_DestroyComponent',function(c,explicit)
 assert(c==explicit);chainDestroyed[#chainDestroyed+1]=c;c.nativeAlive=false
end)
function chainActor(id,path)
 local p=path or ROCK;local a=object(id or 5000,p:match('%.([^%.]+)$'),'/Chain/'..(id or 5000),p)
 a.owner=PS;a.instigator=PAWN;a.bShouldPropagate=true
 a.ChainNiagaraId=name('ChainBeam');a.ChainHitNiagaraId=name('ChainHit')
 a.NiagaraId=name(p==EDM and 'SonicBoomProj' or 'PrimaryProj')
 a.RootComponent=object((id or 5000)+10,'SceneComponent',a.path..'.Root');a.RootComponent.owner=a
 a['Active Zap Particles']={nativeArrayUntouched=true}
 function a:DoHitEffects()error('damage replay')end
 return a
end
function chainFire(a,from,to)hooks[CHAIN..':MulticastChainEffects'](a or chainActor(),from or FROM,to or TO)end
function chainEnd(a)hooks[CHAIN..':ReceiveDestroyed'](a)end
function chainStart()wallStarted();assert(M.status().oniChainReady,M.status().oniChainError)end
'''

CASES = {
    'partial hook registration cannot emit without its destruction callback': r'''
      local original=RegisterHook
      function RegisterHook(path,hook)
       if path==CHAIN..':ReceiveDestroyed'then error('destroy hook refused')end
       return original(path,hook)
      end
      wallStarted();assert(not M.status().oniChainReady);chainFire();assert(#chainBeams==0)
    ''',
    'inherited Octavia following uses its actual skin ID': r'''
      chainStart();EXPECTED_ID='SonicBoomProj';hooks[OWNER_HOOK](chainActor(5000,EDM))
      assert(restores==1 and lastRestore.id=='SonicBoomProj')
    ''',
    'chain multicast spawns exact beam and impact without gameplay replay': r'''
      chainStart();local a=chainActor();chainFire(a);local c=chainCalls[1]
      assert(#chainBeams==1 and #chainImpacts==1 and c.root==FROM.RootComponent and c.template==PAWN.template)
      assert(c.socket=='None' and c.mode==0 and c.destroy and not c.activate and c.pool==0 and c.cull)
      assert(c.position.X==0 and c.position.Y==0 and c.position.Z==0 and c.rotation.Yaw==0)
      assert(chainBeams[1].endActor==TO and chainBeams[1].active and chainBeams[1].reset)
      local i=chainImpacts[1];assert(i.world==a and i.scale.X==2 and i.scale.Y==2 and i.scale.Z==2)
      assert(i.position.X==12 and i.position.Z==34 and i.destroy and i.activate and i.pool==0 and i.cull)
      assert(a['Active Zap Particles'].nativeArrayUntouched and M.status().oniChainPending==1)
    ''',
    'native nonpropagating path emits no invented chain': r'''
      chainStart();local a=chainActor(5000,EDM);a.bShouldPropagate=false;chainFire(a)
      assert(#chainBeams==0 and #chainImpacts==0 and M.status().oniChainRejected==1)
    ''',
    'destroy retires only beams for matching projectile and stop handles remainder': r'''
      chainStart();local a=chainActor();local b=chainActor(5001);chainFire(a);chainFire(b)
      chainEnd(a);chainEnd(a);assert(#chainDestroyed==1 and chainDestroyed[1]==chainBeams[1])
      M.stop('fixture');assert(#chainDestroyed==2 and M.status().oniChainPending==0)
    ''',
    'native projectile destruction can retire after pawn replacement': r'''
      chainStart();local a=chainActor();chainFire(a);PC.Pawn=endpoint(55);a.destroying=true;chainEnd(a)
      assert(#chainDestroyed==1)
    ''',
    'changed world retires receipts without touching old components': r'''
      chainStart();chainFire();VIEW.world=object(20000,'World','/Next');M.stop('travel')
      assert(#chainDestroyed==0 and M.status().oniChainPending==0)
    ''',
    'component replacement at same path not destroyed': r'''
      chainStart();chainFire();local c=chainBeams[1];registry[c.path]=object(1,'NiagaraComponent',c.path)
      M.stop('fixture');assert(#chainDestroyed==0)
    ''',
    'component owner replacement not destroyed': r'''
      chainStart();chainFire();chainBeams[1].owner=TO;M.stop('fixture');assert(#chainDestroyed==0)
    ''',
    'missing beam template skips impact exactly like source': r'''
      chainStart();missing='ChainBeam';chainFire();assert(#chainBeams==0 and #chainImpacts==0)
    ''',
    'missing impact template preserves owned beam until end': r'''
      chainStart();missing='ChainHit';local a=chainActor();chainFire(a)
      assert(#chainBeams==1 and #chainImpacts==0);chainEnd(a);assert(#chainDestroyed==1)
    ''',
    'native precull empty beam skips impact and tracks empty return': r'''
      chainStart();emptyBeam=true;chainFire();assert(#chainBeams==0 and #chainImpacts==0 and M.status().oniChainEmpty==1)
    ''',
    'empty impact is distinct from a created impact': r'''
      chainStart();emptyImpact=true;chainFire();assert(M.status().oniChainImpactReturns==1 and M.status().oniChainImpacts==0)
    ''',
    'foreign class owner world and stale pawn cannot emit': r'''
      chainStart();local a=chainActor();a.classPath='/Other/Proj_RockOniChainLightning.Proj_RockOniChainLightning_C';chainFire(a)
      a=chainActor();a.owner=TO;chainFire(a);a=chainActor();a.instigator=TO;chainFire(a)
      a=chainActor();a.world=object(77,'World','/Other');chainFire(a)
      assert(#chainBeams==0 and M.status().oniChainErrors==0)
    ''',
    'missing endpoint rejects without disabling family': r'''
      chainStart();hooks[CHAIN..':MulticastChainEffects'](chainActor(),nil,TO)
      assert(#chainBeams==0 and M.status().oniChainRejected==1 and not M.status().oniChainDisabled)
    ''',
    'guest authority and destroying endpoint reject': r'''
      chainStart();local a=chainActor();a.authority=false;chainFire(a);TO.destroying=true;chainFire()
      assert(#chainBeams==0 and M.status().oniChainErrors==0)
    ''',
    'late propagation after native disabling remains cosmetic-admitted': r'''
      chainStart();local a=chainActor();a.bDisabledAndMarkedForDestruction=true;chainFire(a)
      assert(#chainBeams==1 and #chainImpacts==1)
    ''',
    'Stop reentrant inside spawn destroys late component and skips suffix': r'''
      chainStart();boundary=function(stage)if stage=='spawn'then M.stop('nested')end end
      chainFire();assert(#chainBeams==1 and #chainDestroyed==1 and #chainImpacts==0 and not chainBeams[1].endActor)
    ''',
    'Stop reentrant after EndActor skips activation and impact': r'''
      chainStart();boundary=function(stage)if stage=='endActor'then M.stop('nested')end end
      chainFire();assert(#chainDestroyed==1 and not chainBeams[1].active and #chainImpacts==0)
    ''',
    'native failure disables this family only and immediately cleans known receipts': r'''
      chainStart();local a=chainActor();boundary=function(stage)if stage=='endActor'then error('native failed')end end
      chainFire(a);chainFire();assert(#chainBeams==1 and M.status().oniChainDisabled and M.status().active)
      assert(#chainDestroyed==1 and M.status().oniChainPending==0)
      chainEnd(a);assert(#chainDestroyed==1);fire(123);assert(restores==1)
    ''',
    'native component destruction during parameter write skips later dispatch': r'''
      chainStart();boundary=function(stage)if stage=='endActor'then chainBeams[1].nativeAlive=false end end
      chainFire();assert(not chainBeams[1].active and #chainImpacts==0 and not M.status().oniChainDisabled)
    ''',
    'cleanup failure disarms all receipts and still attempts the other owned beams': r'''
      chainStart();chainFire(chainActor(5000));chainFire(chainActor(5001));local attempts=0
      registry['/Script/Engine.ActorComponent:K2_DestroyComponent']=fn('DestroyFailsOnce',function(c,explicit)
       attempts=attempts+1;if attempts==1 then error('native cleanup failure')end;c.nativeAlive=false
      end)
      local ok,err=M.stop('fixture');assert(not ok and err:find('Oni chain cleanup'))
      assert(attempts==2 and M.status().oniChainPending==0);M.stop('again');assert(attempts==2)
    ''',
    'repeated native events retain authored repeated impacts and bounded receipts': r'''
      chainStart();local a=chainActor();for i=1,257 do chainFire(a)end
      assert(#chainBeams==256 and #chainImpacts==256 and M.status().oniChainPending==256)
      assert(M.status().oniChainRejected==1);chainEnd(a);assert(#chainDestroyed==256)
      assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
    ''',
}

if __name__ == '__main__':
    result = run_cases(SETUP, CASES)
    hosts=run_cases(SETUP+'\nhostSetup();RPAWN.GetNiagaraTemplate=PAWN.GetNiagaraTemplate\n', {
        'listen host admits current remote human and keeps that players skin': r'''
          chainStart();local a=chainActor();a.owner=RPS;a.instigator=RPAWN;chainFire(a)
          assert(#chainBeams==1 and chainCalls[1].template==RPAWN.template and #chainImpacts==1)
          chainEnd(a);assert(#chainDestroyed==1)
        ''',
        'listen host cannot repair a bot or detached remote player': r'''
          chainStart();local a=chainActor();a.owner=RPS;a.instigator=RPAWN;RPS.bot=true;chainFire(a)
          RPS.bot=false;REMOTE.Player=nil;chainFire(a);assert(#chainBeams==0 and not M.status().oniChainDisabled)
        ''',
    })
    result['cases'].extend(hosts['cases']);result['passed']+=hosts['passed'];result['total']+=hosts['total']
    print(json.dumps(result, indent=2))
    raise SystemExit(result['passed'] != result['total'])
