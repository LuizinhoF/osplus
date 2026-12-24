"""Actual Taiko adapter: exact native cosmetic tails and lifecycle boundaries."""
import argparse, ast, hashlib, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa import LuaRuntime
BASE=Path(__file__).with_name('terrain_presentation_fixtures.py')
tree=ast.parse(BASE.read_text())
SETUP=ast.literal_eval(next(n.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name)and t.id=='SETUP'for t in n.targets)))+r'''
DRUM='/Game/Prometheus/Maps/GameMap/LevelActors/Terrain_Map_Drum.Terrain_Map_Drum_C'
SIDE='/Game/Prometheus/Maps/GameMap/LevelActors/Terrain_Map_Drum_Side.Terrain_Map_Drum_Side_C'
world.path='/Game/Prometheus/Maps/GameMap/GameMapDrums.GameMapDrums'
terrain.path='/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/GTD_Drums.GTD_Drums'
terrain.StreamingId='MapDrums'
persistent=object('/persistent',90);persistent.OwningWorld=world;world.PersistentLevel=persistent
worldSettings=object('/worldSettings',91);worldSettings.world=world
for _,path in ipairs({DRUM,SIDE})do
 local cls=object(path,nil,'BlueprintGeneratedClass')
 function cls:ForEachFunction(fn)
  if enumerateBoundary then enumerateBoundary()end
  local suffix=self.path==DRUM and (functionSpelling or 'VFXMultiCast')or 'TogglePlayerCollision'
  if missingDeclared then return end
  local native=object(self.path..':'..suffix,nil,'Function')
  fn(native)
  if duplicateDeclared then fn(native)end
 end
end
function drum(i,isSide)
 local a=actor(i);a.level=persistent;a.class=object(isSide and SIDE or DRUM,nil,'BlueprintGeneratedClass')
 a.OnCooldown=false;a.Cooldown=isSide and 5 or .01;a.UseCooldownVFX=isSide==true
 a.VFXTemplateDrumCast=object('/cast');a.VFXTemplateCooldown=object('/cooldown')
 a.rotation={Pitch=0,Yaw=42,Roll=0};function a:K2_GetActorRotation()return self.rotation end
 for _,name in ipairs({'Ak','VFX_Offset','SM_Arena_Drums_SideDrums_LOD0'})do
  local c=object(a.path..'.'..name);c.owner=a;c.world=world;a[name]=c
  function c:K2_GetComponentLocation()return {X=130,Y=-245,Z=80}end
 end
 a.collision=2;a.timer=123
 return a
end
function hit(a)hooks[DRUM..':VFXMultiCast'](a,{X=10,Y=20,Z=30})end
function toggle(a)hooks[SIDE..':TogglePlayerCollision'](a)end
local baseInvoke=D.invoke
D.invoke=function(path,...)
 if path=='/Script/Engine.GameplayStatics:IsGamePaused'then return worldPaused==true end
 if path:find('SpawnSystemAtLocation',1,true)then
  local args={...};calls[#calls+1]={path=path,args=args}
  if boundary then boundary('invoke',path,args)end
  if preculled then return nil end
  local c=object('/spawned'..#calls,nil,'NiagaraComponent');c.owner=worldSettings;c.world=world
  function c:SetFloatParameter(name,value)
   calls[#calls+1]={path='SetFloatParameter',args={self,name,value}}
   if boundary then boundary('parameter',name,self)end
   self[name]=value
  end
  function c:K2_DestroyComponent(other)
   assert(other==self);if failDestroy then error('destroy rejected')end
   if not noOpDestroy then self.valid=false;self.destroyed=true end
  end
  function c:Activate(reset)assert(reset);self.active=true;self.age=0 end
  function c:IsActive()return self.active==true end
  function c:AdvanceSimulation(steps,delta)
   assert(self.active and self.LifeSpan and self.BackDropLifeSpan==0)
   self.age=self.age+steps*delta;self.steps=steps
   if boundary then boundary('advance',self)end
  end
  function c:SetPaused(value)self.paused=value end
  function c:IsPaused()return self.paused==true end
  lastComponent=c;return c
 end
 return baseInvoke(path,...)
end
'''
CASES={
 'saved side cooldown advances native simulation to elapsed phase without hit audio':r'''
 assert(A.start());local a=drum(1,true);hit(a);local old=lastComponent
 a.OnCooldown=true;worldPaused=true;local audio=count('AkEventComponent')
 assert(A.restoreCooldown(a,2,false));local c=lastComponent
 assert(old.destroyed and c~=old and c.LifeSpan==5 and c.age==3 and c.steps==180)
 assert(not c:IsPaused()and not a.SM_Arena_Drums_SideDrums_LOD0.visible and A.status().owned==1)
 assert(count('AkEventComponent')==audio and A.status().hitReturns==1)
 local spawn=calls[#calls-2];assert(spawn.args[8]==false and spawn.args[10]==false)
 ''',
 'ready phase removes only selected drum effects':r'''
 A.start();local a,b=drum(1,true),drum(2,true);hit(a);local ac=lastComponent;hit(b);local bc=lastComponent
 worldPaused=true;assert(A.restoreCooldown(a,0,false));assert(ac.destroyed and not bc.destroyed and A.status().owned==2)
 assert(a.SM_Arena_Drums_SideDrums_LOD0.visible and A.status().hitReturns==2)
 ''',
 'central drum phase never replays transient impact':r'''
 A.start();local a=drum(1);hit(a);a.OnCooldown=true;worldPaused=true;local n=#calls
 assert(A.restoreCooldown(a,.005,false));assert(#calls==n and A.status().owned==0)
 ''',
 'cooldown phase validation has no writes and rejects unavailable seek API':r'''
 A.start();local a=drum(1,true);assert(A.validateCooldown(a,2,false));assert(#calls==0)
 missing='/Script/Niagara.NiagaraComponent:AdvanceSimulation'
 assert(not pcall(A.validateCooldown,a,2,false));assert(#calls==0)
 ''',
 'restore requires world pause before cleanup':r'''
 A.start();local a=drum(1,true);hit(a);local c=lastComponent;a.OnCooldown=true
 assert(not pcall(A.restoreCooldown,a,2,false));assert(c.valid and A.status().owned==2)
 ''',
 'saved originally paused cooldown stays paused':r'''
 A.start();local a=drum(1,true);a.OnCooldown=true;worldPaused=true
 assert(A.restoreCooldown(a,4,true));assert(lastComponent.age==1 and lastComponent:IsPaused())
 ''',
 'foreign owned effect blocks cleanup before any destruction':r'''
 A.start();local a=drum(1,true);hit(a);lastComponent.owner=object('/foreign');worldPaused=true
 assert(not pcall(A.restoreCooldown,a,0,false));assert(A.status().owned==2 and A.status().cleaned==0)
 ''',
 'travel during cooldown seek prevents further component writes':r'''
 A.start();local a=drum(1,true);a.OnCooldown=true;worldPaused=true
 boundary=function(kind)if kind=='advance'then allowed=false end end
 assert(not pcall(A.restoreCooldown,a,2,false));assert(lastComponent.paused==nil)
 ''',
 'many phase restores retain one cooldown and no duplicate hit suffix':r'''
 A.start();local a=drum(1,true);a.OnCooldown=true;worldPaused=true
 for i=1,20 do assert(A.restoreCooldown(a,1.375,false));assert(A.status().owned==1)end
 assert(lastComponent.age==3.625 and count('AkEventComponent')==0 and A.status().hitReturns==0)
 ''',
 'actual shipping display casing resolves same authored function':r'''
 functionSpelling='VFXMulticast';assert(A.start());assert(hooks[DRUM..':VFXMulticast'])
 hooks[DRUM..':VFXMulticast'](drum(1),{X=10,Y=20,Z=30});assert(A.status().hitReturns==1)
 ''',
 'missing declared function fails before registration':r'''
 missingDeclared=true;assert(not A.start());assert(registerCount==0)
 ''',
 'ambiguous declared function fails before registration':r'''
 duplicateDeclared=true;assert(not A.start());assert(registerCount==0)
 ''',
 'stop while resolving function prevents registration':r'''
 enumerateBoundary=function()A.stop()end;assert(not A.start());assert(registerCount==0)
 ''',
 'unrelated arena returns inactive without asset work':r'''
 world.path='/Game/Other.Other';local loaded=0;D.loadClass=function()loaded=loaded+1 end
 assert(A.start());assert(not A.status().active and registerCount==0 and loaded==0)
 ''',
 'unavailable cleanup world preserves receipts for later retry':r'''
 A.start();hit(drum(1));D.cleanupWorld=function()return nil end
 assert(not A.stop());assert(A.status().owned==2)
 D.cleanupWorld=function()return world end;assert(A.stop());assert(A.status().owned==0)
 ''',
 'Stop during first class load prevents other load and all hooks':r'''
 local loads=0;D.loadClass=function()loads=loads+1;A.stop()end
 assert(not A.start());assert(loads==1 and registerCount==0 and not A.status().active)
 ''',
 'Stop during first registration prevents second hook':r'''
 local old=RegisterHook;RegisterHook=function(p,c)old(p,c);A.stop()end
 assert(not A.start());assert(registerCount==1 and not A.status().active)
 ''',
 'two exact callbacks register once and no idle work':r'''
 assert(A.start());assert(registerCount==2);assert(A.stop());assert(A.start());assert(registerCount==2 and #calls==0)
 ''',
 'central authored impact and center effect args plus bounce audio':r'''
 assert(A.start());local a=drum(1);hit(a)
 assert(A.status().hitReturns==1 and A.status().spawned==2 and #calls==3)
 local c=calls[1];assert(c.args[2]==a and c.args[3]==a.VFXTemplateDrumCast)
 assert(c.args[4].X==10 and c.args[4].Y==20 and c.args[4].Z==30)
 assert(c.args[5].Yaw==0 and c.args[6].X==1 and c.args[7]==true and c.args[8]==true and c.args[9]==0 and c.args[10]==true)
 assert(calls[2].path:find(':AkEventComponent',1,true)and calls[2].args[3]==a.Ak and calls[2].args[4]==a)
 assert(calls[3].args[3].path:find('DrumHitCenter',1,true)and calls[3].args[4].X==0 and calls[3].args[4].Y==0)
 assert(a.collision==2 and a.timer==123 and a.OnCooldown==false)
 ''',
 'side cooldown authored offset rotation scale parameters':r'''
 assert(A.start());local a=drum(1,true);hit(a)
 assert(A.status().hitReturns==1 and #calls==5 and A.status().finishedAudioBound==false)
 local c=calls[3];assert(c.args[3]==a.VFXTemplateCooldown and c.args[4].X==130 and c.args[4].Y==-245 and c.args[4].Z==0)
 assert(c.args[5].Yaw==42 and c.args[6].Z==1 and c.args[7]==true and c.args[8]==true and c.args[9]==0 and c.args[10]==true)
 assert(calls[4].args[2]=='LifeSpan'and calls[4].args[3]==5 and calls[5].args[2]=='BackDropLifeSpan'and calls[5].args[3]==0)
 ''',
 'separate hits replay only their own presentation':r'''
 A.start();local a=drum(1);hit(a);hit(a);assert(A.status().hitReturns==2 and count('SpawnSystemAtLocation')==4)
 ''',
 'native side cooldown transition visibility and duplicate state':r'''
 A.start();local a=drum(1,true);a.OnCooldown=true;a.collision=0;toggle(a);toggle(a)
 assert(not a.SM_Arena_Drums_SideDrums_LOD0.visible and count('SetVisibility')==1 and A.status().duplicates==1)
 a.OnCooldown=false;a.collision=2;toggle(a);assert(a.SM_Arena_Drums_SideDrums_LOD0.visible and count('SetVisibility')==2)
 assert(a.collision==2 and a.timer==123 and a.Cooldown==5)
 ''',
 'persistent wrapper actors only not streamed or foreign level':r'''
 A.start();local a=drum(1);a.level=level;hit(a);assert(#calls==0)
 a.level=object('/foreignlevel');a.level.OwningWorld=world;hit(a);assert(#calls==0)
 ''',
 'other wrapper and selected terrain rejected':r'''
 A.start();local a=drum(1);terrain.path='/wrong';hit(a);assert(#calls==0)
 ''',
 'same address proxies accepted without Lua equality':r'''
 A.start();local a=drum(1);local proxy=object(persistent.path,persistent.address);proxy.OwningWorld=world;a.level=proxy
 hit(a);assert(A.status().hitReturns==1)
 ''',
 'wrong owning world refused even matching persistent identity':r'''
 A.start();local a=drum(1);persistent.OwningWorld=object('/foreign');hit(a);assert(#calls==0)
 ''',
 'loaded visible stable terrain required':r'''
 A.start();local a=drum(1);stream.visible=false;hit(a);stream.visible=true;stream.pending=true;hit(a);stream.pending=false;stream.loaded=false;hit(a)
 assert(#calls==0 and A.status().skipped==3)
 ''',
 'unloaded foreign streamed world rejected':r'''
 A.start();local a=drum(1);level.OwningWorld=object('/foreign');hit(a);assert(#calls==0)
 ''',
 'guest authority destroyed and wrong exact class rejected':r'''
 A.start();local a=drum(1);world.NetDriver.ServerConnection=object('/server');hit(a);world.NetDriver.ServerConnection=nil
 a.authority=false;hit(a);a.authority=true;a.ending=true;hit(a);a.ending=false;a.class=object('/fake',nil,'BlueprintGeneratedClass');hit(a)
 assert(#calls==0 and A.status().skipped==4)
 ''',
 'wrong component owner blocks all writes':r'''
 A.start();local a=drum(1);a.Ak.owner=actor(2);hit(a);assert(#calls==0 and A.status().errors==1)
 ''',
 'nonfinite impact rejected before rendering':r'''
 A.start();local a=drum(1);hooks[DRUM..':VFXMultiCast'](a,{X=0/0,Y=0,Z=0});assert(#calls==0 and A.status().errors==1)
 ''',
 'preculled spawn does not invent activation or retry':r'''
 A.start();preculled=true;hit(drum(1));assert(A.status().preculled==2 and A.status().owned==0 and #calls==3)
 ''',
 'Stop destroys exact born effects and no more callbacks':r'''
 A.start();local a=drum(1);hit(a);assert(A.status().owned==2);assert(A.stop());assert(A.status().owned==0 and A.status().cleaned==2)
 local n=#calls;hit(a);assert(#calls==n)
 ''',
 'failed destroy retains retry receipt':r'''
 A.start();hit(drum(1));failDestroy=true;assert(not A.stop());assert(A.status().owned==2)
 failDestroy=false;assert(A.stop());assert(A.status().owned==0)
 ''',
 'no-op destroy retains retry receipt':r'''
 A.start();hit(drum(1));noOpDestroy=true;assert(not A.stop());assert(A.status().owned==2)
 noOpDestroy=false;assert(A.stop());assert(A.status().owned==0)
 ''',
 'Stop during spawn retires late component and stops remaining tail':r'''
 A.start();local a=drum(1);boundary=function(kind,path)if kind=='invoke'and path:find('SpawnSystemAtLocation',1,true)then A.stop()end end
 hit(a);assert(lastComponent.destroyed and A.status().owned==0 and #calls==1 and A.status().hitReturns==0)
 ''',
 'travel revocation in getter stops before first native effect':r'''
 A.start();local a=drum(1);boundary=function(kind)if kind=='streaming'then allowed=false end end
 hit(a);assert(#calls==0 and A.status().skipped==1)
 ''',
 'cancel between cooldown parameters stops further writes':r'''
 A.start();local a=drum(1,true);boundary=function(kind,name)if kind=='parameter'and name=='LifeSpan'then A.stop()end end
 hit(a);assert(count('SetFloatParameter')==1 and A.status().owned==0 and A.status().hitReturns==0)
 ''',
 'reentrant hit rejected while one native tail runs':r'''
 A.start();local a=drum(1);boundary=function(kind,path)if kind=='invoke'then hit(a)end end
 hit(a);assert(A.status().hitObserved==1 and #calls==3)
 ''',
 'native self-destroyed receipts pruned on later real event':r'''
 A.start();local a=drum(1);hit(a);for _,o in pairs(objects)do if o.kind=='NiagaraComponent'then o.valid=false end end
 hit(a);assert(A.status().owned==2)
 ''',
 'foreign replacement at same path not destroyed':r'''
 A.start();hit(drum(1));local old=lastComponent;local foreign=object(old.path,99999,'NiagaraComponent');foreign.owner=worldSettings;foreign.world=world
 A.stop();assert(foreign.valid and not foreign.destroyed)
 ''',
 'uncertain registration cannot append duplicate callbacks':r'''
 failRegistration=true;assert(not A.start());failRegistration=false;assert(not A.start());assert(registerCount==1)
 ''',
 'component replacement during side boundary is refused':r'''
 A.start();local a=drum(1,true);local n=0
 boundary=function(kind)if kind=='streaming'then n=n+1;if n==3 then local c=object('/replacement');c.owner=a;c.world=world;a.SM_Arena_Drums_SideDrums_LOD0=c end end end
 toggle(a);assert(count('SetVisibility')==0)
 ''',
}
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path);args=parser.parse_args()
 source=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice_drum_presentation.lua';results=[]
 for name,body in CASES.items():
  lua=LuaRuntime(unpack_returned_tuples=True);lua.execute(SETUP);lua.globals().M=lua.execute(source.read_text());lua.execute('A=M.new(D)')
  try:lua.execute(body);results.append({'name':name,'passed':True})
  except Exception as e:results.append({'name':name,'passed':False,'error':str(e)})
 report={'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'fixture_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'passed':sum(x['passed']for x in results),'total':len(results),'cases':results,'limits':'Native-call doubles. No live rendered/audio parity; finish audio binding deliberately pending.'}
 if args.output:args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,indent=2))
 print(json.dumps(report,indent=2));sys.exit(0 if report['passed']==report['total']else 1)
