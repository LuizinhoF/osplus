"""Run the actual event-only terrain adapters with scoped native doubles."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa import LuaRuntime

SOURCE = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_terrain_presentation.lua'
SETUP = r'''
objects={};hooks={};calls={};registerCount=0;allowed=true;nextId=100
CLASS='/Game/Prometheus/Blueprints/Gameplay/TeleportVolume.TeleportVolume_C'
ANOMALY='/Game/Prometheus/Maps/GameMap/LevelActors/GTV_UnstableAnomaly.GTV_UnstableAnomaly_C'
SPEED_GATE='/Game/Prometheus/Maps/GameMap/LevelActors/GTV_TemporarySplitGateSpeedZone.GTV_TemporarySplitGateSpeedZone_C'
function object(path,address,kind)
 local o={path=path,address=address or path,kind=kind or 'Object',valid=true}
 function o:GetAddress()return self.address end
 function o:GetFullName()return self.kind..' '..self.path end
 function o:GetOwner()return self.owner end
 function o:GetWorld()return self.world end
 function o:K2_DestroyComponent(other)assert(other==self);self.destroyed=true;self.valid=false end
 function o:SetVisibility(visible,children)
  calls[#calls+1]={path='SetVisibility',args={self,visible,children}}
  if boundary then boundary('visibility',self,visible)end
  if failVisibility then error('uncertain visibility call')end
  self.visible=visible;self.propagate=children
 end
 objects[path]=o;return o
end
world=object('/world',1);world.NetDriver=object('/driver',2)
level=object('/terrainLevel',4);level.OwningWorld=world
gs=object('/gs',5);terrain=object('/terrain',6);terrain.StreamingId='MapFixture'
world.GameState=gs;gs.CurrentTerrainData=terrain
stream=object('/stream',7);stream.loaded=true;stream.visible=true
function stream:IsLevelLoaded()return self.loaded end
function stream:IsLevelVisible()return self.visible end
function stream:IsStreamingStatePending()return self.pending==true end
function stream:GetLoadedLevel()return level end
pc=object('/pc',3);pc.authority=true;pc.localController=true;pc.practice=true
function pc:HasAuthority()return self.authority end
function pc:IsLocalController()return self.localController end
function pc:IsInPracticeGameMode()return self.practice end
function actor(id)
 local a=object('/actor'..id,1000+id);a.world=world;a.authority=true
 a.class=object(CLASS,nil,'BlueprintGeneratedClass')
 function a:GetClass()return self.class end
 function a:GetLevel()return self.level or (self.world==world and level or nil)end
 function a:IsA(base)return self.class.path==base.path or self.parent==base.path end
 function a:HasAuthority()return self.authority end
 function a:IsActorBeingDestroyed()return self.ending==true end
 a.VFX_01=object(a.path..'.VFX_01');a.VFX_01.owner=a;a.VFX_01.world=world
 return a
end
function anomaly(id,child)
 local a=actor(id);a.class=object(child and '/anomaly_child' or ANOMALY,nil,'BlueprintGeneratedClass')
 if child then a.parent=ANOMALY end
 a.Enabled=true;a.RechargeTime=12.5;a.CurrentLifeTime=3
 a.GravityWellBigCapsule={collision=2};a.ExplodeCapsule={collision=2};a.ServerRechargeTimeRemaining=10
 for _,field in ipairs({'Outter','Inner','Plane'})do
  local c=object(a.path..'.'..field);c.owner=a;c.world=world;a[field]=c
 end
 return a
end
function fireAnomaly(a)hooks[ANOMALY..':OnRep_Enabled'](a)end
function RegisterHook(path,callback)
 registerCount=registerCount+1;assert(not hooks[path]);hooks[path]=callback
 if failRegistration then error('uncertain hook registration')end
end
function find(path)
 if boundary then boundary('find',path)end
 if path==missing then return nil end
 return objects[path] or object(path)
end
function fire(event,a)hooks[CLASS..':On Teleporter '..event](a)end
function count(needle)
 local n=0;for _,c in ipairs(calls)do if c.path:find(needle,1,true)then n=n+1 end end;return n
end
D={current=function()return world,pc end,cleanupWorld=function()return world end,admitted=function()return allowed end,
 valid=function(o)return o and o.valid==true end,findObject=find,
 loadClass=function(path)find(path)end,name=function(s)return s end,
 invoke=function(path,...)
  if path=='/Script/Engine.GameplayStatics:GetStreamingLevel'then
   local _,w,id=...;assert(w==world and id==terrain.StreamingId)
   if boundary then boundary('streaming',stream)end
   return stream
  end
  local args={...};calls[#calls+1]={path=path,args=args}
  if boundary then boundary('invoke',path,args)end
  if failInvoke then error('uncertain native dispatch')end
  if path:find('SpawnSystemAttached',1,true)then
   if preculled then return nil end
   local c=object('/spawned'..#calls,nil,'NiagaraComponent');c.owner=args[3].owner;c.world=c.owner:GetLevel().OwningWorld
   lastComponent=c;return c
  end
  if path:find('ExecuteActionOnPlayingID',1,true)then return end
  nextId=nextId+1;return zeroId and 0 or nextId
 end}
'''

CASES = {
    'seven exact Blueprint event hooks once across restart': '''
      assert(A.start());assert(registerCount==7)
      for key in pairs(hooks)do assert(key:find(CLASS,1,true)==1 or key==ANOMALY..':OnRep_Enabled' or key==ANOMALY..':OnRep_ServerRechargeTimeRemaining' or key==SPEED_GATE..':OnRep_Enabled' or key==SPEED_GATE..':OnRep_ServerRechargeTimeRemaining')end
      A.stop();assert(A.start());assert(registerCount==7)
    ''',
    'enabled and disabled preserve authored actor wrapper and one loop': '''
      A.start();local a=actor(1);fire('Enabled',a)
      assert(#calls==1 and A.status().loops==1)
      assert(calls[1].path:find(':AkEventActor',1,true))
      assert(calls[1].args[2].path:find('sfx_map_obscura_teleport_loop_01',1,true))
      assert(calls[1].args[3]==a and calls[1].args[4]==a)
      fire('Enabled',a);assert(#calls==1 and A.status().duplicates==1)
      fire('Disabled',a);assert(#calls==2 and A.status().loops==0)
      assert(calls[2].args[2].path:find('sfx_map_obscura_teleport_loop_stop',1,true))
      A.stop();assert(count('ExecuteActionOnPlayingID')==0)
    ''',
    'disabled cannot stop a loop this adapter never started': '''
      A.start();fire('Disabled',actor(1));assert(#calls==0)
    ''',
    'failed authored stop retires only the owned playing ID': '''
      A.start();local a=actor(1);fire('Enabled',a);zeroId=true;fire('Disabled',a)
      assert(A.status().loops==0 and count('ExecuteActionOnPlayingID')==1)
      local c=calls[3];assert(c.args[2]==0 and c.args[3]==101 and c.args[4]==0 and c.args[5]==4)
    ''',
    'countdown matches full native spawn arguments without changing visibility': '''
      A.start();local a=actor(1);a.hidden=false;fire('Enable Countdown Started',a)
      local c=calls[1];assert(c.path:find('SpawnSystemAttached',1,true))
      assert(c.args[2].path:find('NS_VFX_Obscura_Teleport_Start',1,true))
      assert(c.args[3]==a.VFX_01 and c.args[4]=='None')
      assert(c.args[5].X==0 and c.args[5].Y==0 and c.args[5].Z==0)
      assert(c.args[6].Pitch==0 and c.args[6].Yaw==0 and c.args[6].Roll==0)
      assert(c.args[7]==0 and c.args[8]==false and c.args[9]==true and c.args[10]==0 and c.args[11]==true)
      assert(a.hidden==false and A.status().countdownReturns==1)
      local owned=lastComponent;A.stop();assert(owned.destroyed and A.status().cleaned==1)
    ''',
    'preculled visual is not retried on duplicate countdown': '''
      A.start();preculled=true;local a=actor(1);fire('Enable Countdown Started',a);fire('Enable Countdown Started',a)
      assert(#calls==1 and A.status().countdownReturns==0 and A.status().skipped==1)
    ''',
    'subsequent real cycle cleans previous non-auto-destroy visual': '''
      A.start();local a=actor(1);fire('Enable Countdown Started',a);local old=lastComponent
      fire('Enabled',a);fire('Disabled',a);fire('Enable Countdown Started',a)
      assert(old.destroyed and lastComponent~=old and A.status().countdownReturns==2)
    ''',
    'foreign actors and authority mismatch remain untouched': '''
      A.start();local a=actor(1);a.authority=false;fire('Enabled',a)
      a.authority=true;a.world=object('/foreign');fire('Enabled',a)
      a.world=world;a.class=object('/subclass',nil,'BlueprintGeneratedClass');fire('Enabled',a)
      assert(#calls==0 and A.status().skipped==3)
    ''',
    'guest and revoked admission reject both startup and subsequent events': '''
      allowed=false;assert(not A.start());assert(registerCount==0)
      allowed=true;A.start();allowed=false;fire('Enabled',actor(1));assert(#calls==0)
      allowed=true;world.NetDriver.ServerConnection=object('/server');fire('Enabled',actor(2));assert(#calls==0)
    ''',
    'driver identity change prevents output even when world is unchanged': '''
      A.start();local a=actor(1);world.NetDriver=object('/newdriver');fire('Enabled',a);assert(#calls==0)
    ''',
    'stop during audio native call retires late playing ID': '''
      A.start();boundary=function(kind,path)if kind=='invoke' and path:find(':AkEventActor',1,true)then A.stop()end end
      fire('Enabled',actor(1));assert(not A.status().active and A.status().loops==0)
      assert(count('ExecuteActionOnPlayingID')==1)
    ''',
    'stop during visual native call destroys the late component': '''
      A.start();boundary=function(kind,path)if kind=='invoke' and path:find('SpawnSystemAttached',1,true)then A.stop()end end
      fire('Enable Countdown Started',actor(1));assert(lastComponent.destroyed and not A.status().active)
    ''',
    'world replacement makes component cleanup defer to engine teardown': '''
      A.start();fire('Enable Countdown Started',actor(1));local prior=lastComponent
      world=object('/newworld');A.stop();assert(not prior.destroyed and A.status().cleanupWorldChanged)
    ''',
    'component path reuse cannot destroy a different object': '''
      A.start();fire('Enable Countdown Started',actor(1));local prior=lastComponent
      local replacement=object(prior.path,444);replacement.world=world;replacement.owner=prior.owner
      A.stop();assert(not replacement.destroyed and not prior.destroyed)
    ''',
    'cleanup succeeds after active provider and admission are revoked': '''
      A.start();fire('Enable Countdown Started',actor(1));local prior=lastComponent
      D.current=function()error('session retired')end;allowed=false
      A.stop();assert(prior.destroyed and A.status().cleaned==1)
    ''',
    'uncertain registration and native calls cannot automatically retry': '''
      failRegistration=true;assert(not A.start());assert(registerCount==1)
      failRegistration=false;assert(not A.start());assert(registerCount==1)
    ''',
    'failed native dispatch disables only its event family': '''
      A.start();local a=actor(1);failInvoke=true;fire('Enabled',a);failInvoke=false
      fire('Disabled',a);fire('Enabled',a);assert(count(':AkEventActor')==1 and A.status().errors==1)
      fire('Enable Countdown Started',a);assert(A.status().countdownReturns==1)
    ''',
    'session stop before lookup completes cancels native dispatch': '''
      A.start();boundary=function(kind,path)if kind=='find' and path:find('loop_01',1,true)then A.stop()end end
      fire('Enabled',actor(1));assert(#calls==0)
    ''',
    'bounded receipts reject new actors and retain cleanup of owned loops': '''
      A.start();for i=1,65 do fire('Enabled',actor(i))end
      assert(A.status().loops==64 and count(':AkEventActor')==64)
      A.stop();assert(A.status().loops==0 and count('ExecuteActionOnPlayingID')==64)
    ''',
    'cleanup failure is reported while other owned resources still retire': '''
      A.start();local a,b=actor(1),actor(2);fire('Enabled',a);fire('Enabled',b)
      fire('Enable Countdown Started',a);local component=lastComponent
      failInvoke=true;local ok,err=A.stop();assert(not ok and err:find('uncertain native dispatch',1,true))
      assert(component.destroyed and A.status().loops==0 and count('ExecuteActionOnPlayingID')==2)
      failInvoke=false;assert(A.stop());assert(count('ExecuteActionOnPlayingID')==2)
    ''',
    'component cleanup failure cannot prevent retiring other loops': '''
      A.start();fire('Enable Countdown Started',actor(1))
      lastComponent.K2_DestroyComponent=function()error('component cleanup failed')end
      fire('Enabled',actor(2));local ok,err=A.stop()
      assert(not ok and err:find('component cleanup failed',1,true))
      assert(A.status().loops==0 and count('ExecuteActionOnPlayingID')==1)
    ''',
    'anomaly enabled restores exact three authored targets without gameplay writes': '''
      A.start();local a=anomaly(1);fireAnomaly(a)
      assert(#calls==3 and a.Outter.visible and a.Inner.visible and not a.Plane.visible)
      assert(calls[1].args[1]==a.Outter and calls[2].args[1]==a.Inner and calls[3].args[1]==a.Plane)
      for _,c in ipairs(calls)do assert(c.path=='SetVisibility' and c.args[3]==false)end
      assert(a.CurrentLifeTime==3 and a.Enabled and a.GravityWellBigCapsule.collision==2)
      assert(a.ExplodeCapsule.collision==2 and a.ServerRechargeTimeRemaining==10)
      assert(A.status().anomalyObserved==1 and A.status().anomalyReturns==1)
    ''',
    'anomaly disabled resets only the cosmetic countdown and visibility': '''
      A.start();local a=anomaly(1);a.Enabled=false;fireAnomaly(a)
      assert(#calls==3 and not a.Outter.visible and not a.Inner.visible and a.Plane.visible)
      assert(calls[1].args[1]==a.Plane and calls[2].args[1]==a.Outter and calls[3].args[1]==a.Inner)
      assert(a.CurrentLifeTime==12.5 and not a.Enabled and a.ServerRechargeTimeRemaining==10)
      assert(a.GravityWellBigCapsule.collision==2 and a.ExplodeCapsule.collision==2)
    ''',
    'anomaly inherits base callback only for actual descendants': '''
      A.start();local a=anomaly(1,true);fireAnomaly(a);assert(#calls==3)
      local b=anomaly(2,true);b.parent='/unrelated';fireAnomaly(b);assert(#calls==3)
      fire('Enabled',a);assert(#calls==3 and A.status().skipped==2)
    ''',
    'anomaly state receipts suppress repeats and allow real transitions': '''
      A.start();local a=anomaly(1);fireAnomaly(a);fireAnomaly(a)
      assert(#calls==3 and A.status().duplicates==1)
      a.Enabled=false;fireAnomaly(a);a.CurrentLifeTime=8;fireAnomaly(a)
      assert(#calls==6 and a.CurrentLifeTime==8)
      a.Enabled=true;fireAnomaly(a);assert(#calls==9 and A.status().anomalyReturns==3)
    ''',
    'anomaly component replacement permits a new display receipt': '''
      A.start();local a=anomaly(1);fireAnomaly(a)
      local replacement=object(a.Plane.path,9001);replacement.owner=a;replacement.world=world;a.Plane=replacement
      fireAnomaly(a);assert(#calls==6 and replacement.visible==false)
    ''',
    'anomaly rejects foreign components before every cosmetic mutation': '''
      A.start();local a=anomaly(1);a.Inner.owner=actor(2);a.Enabled=false;fireAnomaly(a)
      assert(#calls==0 and a.CurrentLifeTime==3 and A.status().errors==1)
      fire('Enabled',actor(3));assert(A.status().enabledReturns==1)
    ''',
    'anomaly invalid scalar cannot partially reset or show the cooldown display': '''
      A.start();local a=anomaly(1);a.Enabled=false;a.RechargeTime=0/0;fireAnomaly(a)
      assert(#calls==0 and a.CurrentLifeTime==3 and A.status().anomalyReturns==0)
    ''',
    'anomaly cancels remaining writes after a reentrant stop': '''
      A.start();local a=anomaly(1)
      boundary=function(kind)if kind=='visibility' then A.stop()end end
      fireAnomaly(a);assert(#calls==1 and not A.status().active and A.status().anomalyReturns==0)
    ''',
    'anomaly cancels remaining writes after an event changes state or target ownership': '''
      A.start();local a=anomaly(1)
      boundary=function(kind)if kind=='visibility' then a.Enabled=false end end
      fireAnomaly(a);assert(#calls==1 and A.status().anomalyReturns==0)
    ''',
    'anomaly cannot dispatch for guest old world or stopped session': '''
      A.start();local a=anomaly(1);a.authority=false;fireAnomaly(a)
      a.authority=true;a.world=object('/oldworld');fireAnomaly(a)
      a.world=world;allowed=false;fireAnomaly(a)
      allowed=true;A.stop();fireAnomaly(a);assert(#calls==0)
    ''',
    'anomaly uncertain component call disables only the anomaly family': '''
      A.start();local a=anomaly(1);failVisibility=true;fireAnomaly(a);failVisibility=false
      a.Enabled=false;fireAnomaly(a);assert(#calls==1 and A.status().errors==1)
      fire('Enabled',actor(2));assert(A.status().enabledReturns==1)
    ''',
}

for name, case in CASES.items():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.execute(SETUP)
    runtime.globals().M = runtime.execute(SOURCE.read_text(encoding='utf-8'))
    runtime.execute('A=M.new(D)')
    try:
        runtime.execute(case)
    except Exception:
        print('FAIL:', name)
        raise
    print('PASS:', name)
print(f'Terrain presentation fixtures: {len(CASES)} passed')
artifact = ROOT / '.codex-work/presentation-audit-20260919/terrain-presentation-fixtures.json'
artifact.parent.mkdir(parents=True, exist_ok=True)
artifact.write_text(json.dumps({'boundary': 'Actual Lua against scoped native doubles; no rendered-scene claim.',
    'passed': len(CASES), 'cases': list(CASES),
    'sourceSha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest()}, indent=2), encoding='utf-8')
