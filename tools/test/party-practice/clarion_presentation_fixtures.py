"""Actual Clarion cosmetic module: authored arguments and interrupted ownership."""
import argparse, ast, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa import LuaRuntime

BASE = Path(__file__).with_name('terrain_presentation_fixtures.py')
tree = ast.parse(BASE.read_text())
SETUP = ast.literal_eval(next(n.value for n in tree.body if isinstance(n, ast.Assign)
    and any(isinstance(t, ast.Name) and t.id == 'SETUP' for t in n.targets))) + r'''
HALO='/Game/Prometheus/Maps/GameMap/LevelActors/HV_ProjectExpanseHalo.HV_ProjectExpanseHalo_C'
CORNER='/Game/Prometheus/Blueprints/Gameplay/Terrain_ProjectThunderstruckCorner1.Terrain_ProjectThunderstruckCorner1_C'
CORNER2='/Game/Prometheus/Blueprints/Gameplay/Terrain_ProjectThunderstruckCorner2.Terrain_ProjectThunderstruckCorner2_C'
terrainName='MapClarionCorpProjectExpanse';mapName='GameMapClarionCorp'
terrain.StreamingId={ToString=function()return terrainName end}
function world:GetFName()return {ToString=function()return mapName end}end
persistent=object('/persistent',90);persistent.OwningWorld=world;world.PersistentLevel=persistent
function decorate(c)
 function c:SetWorldScale3D(value)
  calls[#calls+1]={path='SetWorldScale3D',args={self,value}}
  self.scale=value;if boundary then boundary('scale',self,value)end
 end
 function c:SetColorParameter(name,value)
  calls[#calls+1]={path='SetColorParameter',args={self,name,value}}
  self[name]=value;if boundary then boundary('color',self,value)end
 end
 function c:Activate(reset)
  calls[#calls+1]={path='Activate',args={self,reset}}
  self.activated=true;if boundary then boundary('activate',self)end
 end
 function c:K2_DestroyComponent(other)
  assert(other==self);if failDestroy then error('destroy rejected')end
  if not noOpDestroy then self.valid=false;self.destroyed=true end
 end
 return c
end
function halo(i)
 local a=actor(i);a.level=persistent;a.class=object(HALO,nil,'BlueprintGeneratedClass')
 a.CurrentCollisionRadius=125;a.MinimumRadius=50;a.CurrentRTCP=.25
 a.HaloOutlineColor={R=.5,G=.25,B=1,A=1};a.HitVFX=object('/hitTemplate')
 a.location={X=15,Y=-20,Z=3};function a:K2_GetActorLocation()return self.location end
 function a:GetInstigator()return self.instigator or pc end
 a.NiagaraRoot=decorate(object(a.path..'.NiagaraRoot'));a.NiagaraRoot.owner=a;a.NiagaraRoot.world=world
 a.collision=2;a.timer=12;a.life=6
 return a
end
function bass(i,second)
 local a=halo(i);a.level=level;a.class=object(second and CORNER2 or CORNER,nil,'BlueprintGeneratedClass')
 a.NS_HitVFX=decorate(object(a.path..'.NS_HitVFX'));a.NS_HitVFX.owner=a;a.NS_HitVFX.world=world
 return a
end
function begin(a)hooks[HALO..':ReceiveBeginPlay'](a)end
function ending(a)hooks['/Script/Engine.Actor:ReceiveDestroyed'](a)end
local CENTER_PATH='/Game/Prometheus/Blueprints/Gameplay/HV_ProjectExpanse_Center.HV_ProjectExpanse_Center_C'
function centerForHalo(a)
 local c=actor(800);c.class=object(CENTER_PATH,nil,'BlueprintGeneratedClass');c.level=level
 c.CurrentExpandingHalo=a;return c
end
function haloDestroyed(c,a)hooks[CENTER_PATH..':HaloDestroyed'](c,a)end
function radius(a)hooks[HALO..':OnRep_CurrentCollisionRadius'](a)end
function rtpc(a)hooks[HALO..':OnRep_CurrentRTCP'](a)end
function hit(a,p)hooks[HALO..':Play Hit Effects'](a,p or {X=1,Y=2,Z=3})end
function knock(a,b)hooks[a.class.path..':Play Hit VFX'](a,b)end
function records()local n=0;for _ in pairs(A.records)do n=n+1 end;return n end
function lastCall(needle)
 for i=#calls,1,-1 do if calls[i].path:find(needle,1,true)then return calls[i]end end
end
local baseInvoke=D.invoke
HELPER_PATH='/Game/Mods/OSPlusPartyPracticeEffects/ModActor.ModActor_C'
DRIVER_PATH='/Game/Mods/OSPlusPartyPracticeEffects/VisualScaleDriver.VisualScaleDriver_C'
HELPER=actor(900);HELPER.class=object(HELPER_PATH,nil,'BlueprintGeneratedClass');HELPER.level=persistent
HELPER.VisualDriverClass=object(DRIVER_PATH,nil,'BlueprintGeneratedClass')
GI=object('/gameInstance',910);GI.ReferencedObjects={HELPER.class,HELPER.VisualDriverClass}
function GI.ReferencedObjects:GetArrayNum()return #self end
D.markerHelper=function()return HELPER end
D.invoke=function(path,...)
 if path=='/Script/Engine.GameplayStatics:GetGameInstance'then return GI end
 local out=baseInvoke(path,...)
 if path:find('SpawnSystemAttached',1,true)and out then decorate(out)end
 return out
end
local baseRegister=RegisterHook
function RegisterHook(path,fn)
 baseRegister(path,fn)
 if registrationBoundary then registrationBoundary(path)end
end
'''

CASES = {
 'only exact arena and two terrains start': r'''
 mapName='GameMapPractice';assert(A.start());assert(not A.active and registerCount==0)
 mapName='GameMapClarionCorp';terrainName='MapClarionCorpProjectFirestorm';assert(A.start());assert(not A.active and registerCount==0)
 terrainName='MapClarionCorpProjectExpanse';assert(A.start());assert(A.active and registerCount==9)
 ''',
 'hooks register once across restart': r'''
 assert(A.start());assert(registerCount==9);assert(A.stop());assert(A.start());assert(registerCount==9)
 ''',
 'guest local or authority rejection does not register': r'''
 world.NetDriver.ServerConnection=object('/server');assert(not A.start());assert(registerCount==0)
 world.NetDriver.ServerConnection=nil;pc.authority=false;assert(not A.start());assert(registerCount==0)
 pc.authority=true;pc.localController=false;assert(not A.start());assert(registerCount==0)
 ''',
 'uncertain registration is not repeated': r'''
 failRegistration=true;assert(not A.start());assert(registerCount==1)
 failRegistration=false;assert(not A.start());assert(registerCount==1)
 ''',
 'Stop in final registration cancels start': r'''
 registrationBoundary=function(path)if path==DRIVER_PATH..':OSPlus_ExpansePulseFinished'then A.stop()end end
 assert(not A.start());assert(registerCount==9 and not A.active)
 ''',
 'native halo arguments skin color sizes and audio wrappers': r'''
 A.start();local a=halo(1);begin(a);assert(A.status().haloStarts==1 and A.status().loopStarts==1)
 local c=lastCall('SpawnSystemAttached');assert(c.args[2].path:find('NS_Arena_ClarionCorp_ExpanseHalo',1,true))
 assert(c.args[3]==a.NiagaraRoot and c.args[4]=='None' and c.args[5].X==15 and c.args[5].Y==-20 and c.args[5].Z==3)
 assert(c.args[6].Pitch==0 and c.args[7]==1 and c.args[8]and c.args[9]and c.args[10]==0 and c.args[11])
 assert(a.NiagaraRoot.scale.X==1.25 and a.NiagaraRoot.scale.Y==1.25 and a.NiagaraRoot.scale.Z==1)
 assert(a.ParticleRef==lastComponent and lastComponent.scale.X==1 and lastComponent.scale.Z==1)
 assert(lastComponent.TeamColor==a.HaloOutlineColor and count(':AkEventLocation')==2)
 c=lastCall(':AkEventLocation');assert(c.args[2].path:find('_loop.',1,true)and c.args[3].X==15 and c.args[4]==pc and c.args[5]==a)
 assert(a.collision==2 and a.timer==12 and a.life==6 and a.CurrentCollisionRadius==125)
 ''',
 'duplicate begin is inert distinct halo starts independently': r'''
 A.start();local a=halo(1);begin(a);begin(a);begin(halo(2))
 assert(A.status().haloStarts==2 and A.status().duplicates==1 and count('SpawnSystemAttached')==2)
 ''',
 'native existing particle is not replaced or cleaned': r'''
 A.start();local a=halo(1);a.ParticleRef=decorate(object('/native'));begin(a);radius(a);rtpc(a);ending(a);A.stop()
 assert(#calls==0 and not a.ParticleRef.destroyed)
 ''',
 'preculled particle skips both native gated audio events': r'''
 A.start();preculled=true;local a=halo(1);begin(a);begin(a)
 assert(A.status().preculled==1 and count(':AkEventLocation')==0 and count('SpawnSystemAttached')==1)
 ''',
 'radius and RTPC only change for new scalar values': r'''
 A.start();local a=halo(1);begin(a);radius(a);assert(A.status().radiusUpdates==0)
 a.CurrentCollisionRadius=250;radius(a);radius(a);assert(A.status().radiusUpdates==1 and a.NiagaraRoot.scale.X==2.5)
 rtpc(a);rtpc(a);assert(A.status().rtpcUpdates==1);a.CurrentRTCP=.75;rtpc(a);assert(A.status().rtpcUpdates==2)
 local c=lastCall(':SetRTPCValue');assert(c.args[3]==.75 and c.args[4]==0 and c.args[5]==a and c.args[6]=='None')
 ''',
 'hit uses native template location and finite auto destroy tail': r'''
 A.start();local a=halo(1);begin(a);hit(a,{X=9,Y=8,Z=7})
 local c=lastCall('SpawnSystemAtLocation');assert(c.args[2]==a and c.args[3]==a.HitVFX and c.args[4].X==9)
 assert(c.args[6].X==1 and c.args[7]and c.args[8]and c.args[9]==0 and c.args[10]and A.status().haloHits==1)
 ''',
 'destroy event stops exact ID before ready cue and owned component': r'''
 A.start();local a=halo(1);begin(a);local c=lastComponent;a.ending=true;ending(a)
 local stop=lastCall('ExecuteActionOnPlayingID');assert(stop.args[2]==0 and stop.args[3]==102 and stop.args[4]==300 and stop.args[5]==0)
 assert(lastCall(':AkEventLocation').args[2].path:find('_ready.',1,true))
 assert(c.destroyed and records()==0 and A.status().haloEnds==1 and A.status().loopStops==1)
 assert(A.stop());assert(count('ExecuteActionOnPlayingID')==1)
 ''',
 'authored center delegate ends only the exact retiring halo receipt': r'''
 A.start();local a=halo(1);begin(a);local c=centerForHalo(a);local particle=lastComponent
 a.ending=true;haloDestroyed(c,a)
 assert(A.status().haloEnds==1 and A.status().loopStops==1 and records()==0 and particle.destroyed)
 assert(lastCall(':AkEventLocation').args[2].path:find('_ready.',1,true))
 assert(#GI.ReferencedObjects==3 and GI.ReferencedObjects[3]==c.class)
 assert(a.collision==2 and a.timer==12 and a.life==6)
 ''',
 'duplicate delegate and generic fallback cannot replay ready audio': r'''
 A.start();local a=halo(1);begin(a);local c=centerForHalo(a);a.ending=true
 haloDestroyed(c,a);haloDestroyed(c,a);ending(a);assert(A.stop())
 assert(count(':AkEventLocation')==3 and count('ExecuteActionOnPlayingID')==1 and A.status().haloEnds==1)
 ''',
 'generic fallback before delegate consumes the same receipt once': r'''
 A.start();local a=halo(1);begin(a);local c=centerForHalo(a);a.ending=true
 ending(a);haloDestroyed(c,a)
 assert(count(':AkEventLocation')==3 and count('ExecuteActionOnPlayingID')==1 and records()==0)
 ''',
 'another halo receipt remains active after the matching delegate': r'''
 A.start();local a,b=halo(1),halo(2);begin(a);begin(b);local c=centerForHalo(a)
 a.ending=true;haloDestroyed(c,a)
 assert(records()==1 and A.status().haloEnds==1 and A.status().loopStops==1 and not b.ParticleRef.destroyed)
 ''',
 'untracked or invalid DestroyedActor never retires an owned halo': r'''
 A.start();local a=halo(1);begin(a);local c=centerForHalo(a);local other=halo(2)
 haloDestroyed(c,other);other.valid=false;haloDestroyed(c,other);haloDestroyed(c,nil)
 assert(records()==1 and count(':AkEventLocation')==2 and count('ExecuteActionOnPlayingID')==0)
 ''',
 'center relation mismatch does not clean an unrelated tracked halo': r'''
 A.start();local a,b=halo(1),halo(2);begin(a);begin(b);local c=centerForHalo(b)
 haloDestroyed(c,a)
 assert(records()==2 and count('ExecuteActionOnPlayingID')==0 and count(':AkEventLocation')==4)
 assert(not a.ParticleRef.destroyed and not b.ParticleRef.destroyed)
 ''',
 'foreign center level cannot retire halo': r'''
 A.start();local a=halo(1);begin(a);local c=centerForHalo(a);c.level=persistent
 haloDestroyed(c,a);assert(records()==1 and count('ExecuteActionOnPlayingID')==0)
 ''',
 'world revoked delegate leaves exact resources to Stop cleanup': r'''
 A.start();local a=halo(1);begin(a);local c=centerForHalo(a);allowed=false;haloDestroyed(c,a)
 assert(records()==1 and count('ExecuteActionOnPlayingID')==0)
 assert(A.stop());assert(records()==0 and count('ExecuteActionOnPlayingID')==1 and count(':AkEventLocation')==2)
 ''',
 'Stop reentry during native stop ID never posts ready cue': r'''
 A.start();local a=halo(1);begin(a);local c=centerForHalo(a)
 boundary=function(kind,path)if kind=='invoke'and path:find('ExecuteActionOnPlayingID',1,true)then A.stop()end end
 haloDestroyed(c,a)
 assert(not A.active and records()==0 and count('ExecuteActionOnPlayingID')==1 and count(':AkEventLocation')==2)
 ''',
 'center relation revoked during class retention prevents halo writes': r'''
 A.start();local a=halo(1);begin(a);local c=centerForHalo(a)
 local old=D.invoke;D.invoke=function(path,...)
  local result=old(path,...);if path:find('GetGameInstance',1,true)then c.CurrentExpandingHalo=nil end;return result
 end
 haloDestroyed(c,a);assert(records()==1 and count('ExecuteActionOnPlayingID')==0 and count(':AkEventLocation')==2)
 ''',
 'stop cleans after active admission is gone without ready cue': r'''
 A.start();begin(halo(1));local c=lastComponent;allowed=false;D.current=function()error('retired provider')end
 assert(A.stop());assert(c.destroyed and records()==0 and count(':AkEventLocation')==2 and count('ExecuteActionOnPlayingID')==1)
 ''',
 'stop inside native spawn cleans late component': r'''
 A.start();boundary=function(kind,path)if kind=='invoke'and path:find('SpawnSystemAttached',1,true)then A.stop()end end
 begin(halo(1));assert(lastComponent.destroyed and not A.active and records()==0 and count(':AkEventLocation')==0)
 ''',
 'stop inside loop audio cleans returned ID even after receipt removed': r'''
 A.start();boundary=function(kind,path,args)if kind=='invoke'and path:find(':AkEventLocation',1,true)and args[2].path:find('_loop.',1,true)then A.stop()end end
 begin(halo(1));assert(lastComponent.destroyed and not A.active and records()==0)
 assert(count('ExecuteActionOnPlayingID')==1 and A.status().loopStarts==1 and A.status().loopStops==1)
 ''',
 'stop after particle color prevents publication and audio': r'''
 A.start();local a=halo(1);boundary=function(kind)if kind=='color'then A.stop()end end
 begin(a);assert(lastComponent.destroyed and not a.ParticleRef and records()==0 and count(':AkEventLocation')==0)
 ''',
 'unknown cleanup world retains receipt until valid retry': r'''
 A.start();begin(halo(1));local c=lastComponent;D.cleanupWorld=function()return nil end
 assert(not A.stop());assert(records()==1 and not c.destroyed)
 D.cleanupWorld=function()return world end;assert(A.stop());assert(records()==0 and c.destroyed and count('ExecuteActionOnPlayingID')==1)
 ''',
 'no op destruction remains retryable': r'''
 A.start();begin(halo(1));noOpDestroy=true;assert(not A.stop());assert(records()==1)
 noOpDestroy=false;assert(A.stop());assert(records()==0 and lastComponent.destroyed)
 ''',
 'failed destruction remains retryable': r'''
 A.start();begin(halo(1));failDestroy=true;assert(not A.stop());assert(records()==1)
 failDestroy=false;assert(A.stop());assert(records()==0 and lastComponent.destroyed)
 ''',
 'different validated world leaves old particle for native world teardown': r'''
 A.start();begin(halo(1));local c=lastComponent;D.cleanupWorld=function()return object('/nextWorld',500)end
 assert(A.stop());assert(records()==0 and not c.destroyed and count('ExecuteActionOnPlayingID')==1)
 ''',
 'same path reused component is never destroyed': r'''
 A.start();begin(halo(1));local old=lastComponent;local replacement=object(old.path,9999)
 assert(A.stop());assert(not old.destroyed and not replacement.destroyed and records()==0)
 ''',
 'foreign component cannot be rendered': r'''
 A.start();local a=halo(1);a.NiagaraRoot.owner=halo(2);begin(a)
 assert(count('SpawnSystemAttached')==0 and A.status().errors==1)
 ''',
 'wrong class or nonpersistent halo ignored': r'''
 A.start();local a=halo(1);a.class=object('/other',nil,'BlueprintGeneratedClass');begin(a)
 a.class=object(HALO,nil,'BlueprintGeneratedClass');a.level=level;begin(a)
 assert(#calls==0)
 ''',
 'driver terrain controller and actor authority changes prevent writes': r'''
 A.start();local a=halo(1);world.NetDriver=object('/newDriver');begin(a);assert(#calls==0)
 ''',
 'actor authority revoked prevents writes': r'''
 A.start();local a=halo(1);a.authority=false;begin(a);assert(#calls==0)
 ''',
 'terrain selection changed prevents writes': r'''
 A.start();local a=halo(1);terrainName='MapClarionCorpProjectThunderstruck';begin(a);assert(#calls==0)
 ''',
 'bounded active halo receipts prevent seventeenth spawn': r'''
 A.start();for i=1,17 do begin(halo(i))end
 assert(count('SpawnSystemAttached')==16 and records()==16 and A.status().errors==1);assert(A.stop())
 ''',
 'Bass Drop exact native activation and audio arguments': r'''
 terrainName='MapClarionCorpProjectThunderstruck';assert(A.start());assert(registerCount==2)
 local a,b=bass(1),halo(2);knock(a,b)
 assert(a.NS_HitVFX.activated and lastCall('Activate').args[2]==true)
 local c=lastCall(':AkEventActorWithInstigator');assert(c.args[2].path:find('projectthunderstruck_knockback',1,true))
 assert(c.args[3]==b and c.args[4]==b and c.args[5]==a and A.status().cornerHits==1)
 assert(a.collision==2 and a.timer==12 and a.life==6)
 ''',
 'Bass Drop second exact class accepted and active event can recur': r'''
 terrainName='MapClarionCorpProjectThunderstruck';A.start();local a,b=bass(1,true),halo(2)
 knock(a,b);knock(a,b);assert(A.status().cornerHits==2 and count('Activate')==2)
 ''',
 'Bass Drop stale loaded level or hidden terrain rejected': r'''
 terrainName='MapClarionCorpProjectThunderstruck';A.start();local a,b=bass(1),halo(2)
 stream.visible=false;knock(a,b);stream.visible=true;a.level=persistent;knock(a,b);assert(#calls==0)
 ''',
 'Bass Drop authority mismatch or foreign target never activates': r'''
 terrainName='MapClarionCorpProjectThunderstruck';A.start();local a,b=bass(1),halo(2)
 a.authority=false;knock(a,b);a.authority=true;b.level=object('/foreignLevel');b.level.OwningWorld=object('/foreignWorld');knock(a,b)
 assert(#calls==0)
 ''',
 'Bass Drop stop in activation prevents audio': r'''
 terrainName='MapClarionCorpProjectThunderstruck';A.start();boundary=function(kind)if kind=='activate'then A.stop()end end
 knock(bass(1),halo(2));assert(count('Activate')==1 and count(':AkEventActorWithInstigator')==0)
 ''',
}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--source',type=Path,default=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice_clarion_presentation.lua');ap.add_argument('--output',type=Path)
    args=ap.parse_args();source=args.source.read_text(encoding='utf-8');results=[]
    for name,case in CASES.items():
        try:
            lua=LuaRuntime(unpack_returned_tuples=True);lua.execute(SETUP)
            lua.globals().MODULE=lua.execute(source);lua.execute('A=MODULE.new(D)');lua.execute(case)
            results.append({'name':name,'passed':True})
        except Exception as exc:results.append({'name':name,'passed':False,'error':str(exc)})
    out={'source':str(args.source),'source_sha256':hashlib.sha256(args.source.read_bytes()).hexdigest(),
         'passed':sum(x['passed']for x in results),'total':len(results),'cases':results}
    encoded=json.dumps(out,indent=2)
    if args.output:args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(encoded+'\n',encoding='utf-8')
    print(encoded);return 0 if out['passed']==out['total']else 1

if __name__=='__main__':raise SystemExit(main())
