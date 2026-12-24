"""Actual Lua Expanse integration, independent of typed helper curve controls."""
import argparse, hashlib, importlib.util, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
spec=importlib.util.spec_from_file_location('clarion_base',Path(__file__).with_name('clarion_presentation_fixtures.py'))
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
SOURCE=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice_clarion_presentation.lua'
SETUP=base.SETUP+r'''
CENTER='/Game/Prometheus/Blueprints/Gameplay/HV_ProjectExpanse_Center.HV_ProjectExpanse_Center_C'
ANIM='/Game/Prometheus/Maps/EnvironmentArt/Arenas/ClarionCorp/Meshes/Expense/ABP_Arena_ClarionCorp_Expanse.ABP_Arena_ClarionCorp_Expanse_C'
MATERIAL='/Game/Prometheus/Maps/EnvironmentArt/Arenas/ClarionCorp/Materials/MI_Arena_ClarionCorp_VertexStampMap_Expense.MI_Arena_ClarionCorp_VertexStampMap_Expense'
nativeFinishes=0;pulseSpawns=0;midCreates=0;driverDestroys=0
function mid(mesh,value)
 midCreates=midCreates+1;local m=object('/mid'..midCreates);m.Emissive_Opacity=value;mesh.material=m;return m
end
function center(i)
 local a=halo(i);a.level=level;a.class=object(CENTER,nil,'BlueprintGeneratedClass');a.IsOnCooldown=true;a.HaloCooldownTimer=99
 local mesh=object(a.path..'.SK_Arena_ClarionCorp_Expanse');mesh.owner=a;mesh.world=world
 function mesh:GetFName()return{ToString=function()return'SK_Arena_ClarionCorp_Expanse'end}end
 mesh.anim=object(a.path..'.Anim');mesh.anim.class=object(ANIM,nil,'AnimBlueprintGeneratedClass')
 function mesh.anim:GetClass()return self.class end
 setmetatable(mesh.anim,{__newindex=function(o,k,v)
  if k=='Bump'then local found=false;for _,c in ipairs(GI.ReferencedObjects)do if c==o.class then found=true end end;assert(found,'Bump touched before exact AnimBP retention')end
  rawset(o,k,v)
 end})
 function mesh:GetAnimInstance()return self.anim end
 function mesh:GetMaterial(i)assert(i==0);return self.material end
 a.mesh=mesh;a.components={mesh}
 function a:K2_GetComponentsByClass(cls)assert(cls.path=='/Script/Engine.SkeletalMeshComponent');return self.components end
 return a
end
local parentInvoke=D.invoke
D.invoke=function(path,...)
 local args={...}
 if path=='/Script/Engine.GameplayStatics:GetGameInstance'then if pulseBoundary then pulseBoundary('gi')end;return GI end
 if path:find('CreateDynamicMaterialInstance',1,true)then
  calls[#calls+1]={path=path,args=args};assert(args[2]==0 and args[3].path==MATERIAL and args[4]=='None')
  local out=mid(args[1],0);if pulseBoundary then pulseBoundary('mid',out)end;return out
 end
 if path:find('BeginDeferredActorSpawnFromClass',1,true)then
  calls[#calls+1]={path=path,args=args};pulseSpawns=pulseSpawns+1
  local driver=actor(100+pulseSpawns);driver.class=args[3];driver.owner=args[6];driver.level=persistent
  function driver:K2_DestroyActor()
   driverDestroys=driverDestroys+1;if failDriverDestroy then error('driver destroy failed')end
   if not noOpDriverDestroy then self.valid=false;self.ending=true end
  end
  lastDriver=driver;if pulseBoundary then pulseBoundary('spawn',driver)end;return driver
 end
 if path:find('FinishSpawningActor',1,true)then
  calls[#calls+1]={path=path,args=args};if pulseBoundary then pulseBoundary('finish_spawn',args[2])end;return args[2]
 end
 if path:find(':ConfigureExpansePulse',1,true)then
  calls[#calls+1]={path=path,args=args};local dr,mesh,material=table.unpack(args)
  assert(mesh.owner==dr.owner and mesh.material==material)
  dr.Active=true;dr.Mode=7;dr.PulseCompleted=false;dr.PulseCompletionCount=0;material.Emissive_Opacity=1
  if pulseBoundary then pulseBoundary('configure',dr)end
  return not rejectConfigure
 end
 if path==CENTER..':Timeline__FinishedFunc'then
  calls[#calls+1]={path=path,args=args};if failNativeFinish then error('native finish failed')end
  nativeFinishes=nativeFinishes+1;local a=args[1];a.mesh.anim.Bump=false;mid(a.mesh,0)
  if pulseBoundary then pulseBoundary('native_finish',a)end;return
 end
 return parentInvoke(path,...)
end
function pulse(a)hooks[CENTER..':TurnOnVFX'](a)end
function pulseOff(a)hooks[CENTER..':TurnOffVFX'](a)end
function pulseCount()local n=0;for _ in pairs(A.pulses)do n=n+1 end;return n end
function completed(driver)
 driver.PulseCompleted=true;driver.Active=false;driver.PulseCompletionCount=1
 hooks[DRIVER_PATH..':OSPlus_ExpansePulseFinished'](driver)
 driver.valid=false;driver.ending=true -- native driver self-destruction after POST callback
end
'''
CASES={
 'exact retained helper configuration and authored material':r'''
 assert(A.start());local c=center(1);pulse(c)
 assert(A.status().pulseStarts==1 and pulseSpawns==1 and c.mesh.anim.Bump==true and c.mesh.material.Emissive_Opacity==1)
 local call=lastCall('BeginDeferredActorSpawnFromClass');assert(call.args[2]==world and call.args[3]==HELPER.VisualDriverClass and call.args[5]==1 and call.args[6]==c)
 assert(call.args[4].Translation.X==0 and call.args[4].Rotation.W==1 and call.args[4].Scale3D.X==1)
 call=lastCall(':ConfigureExpansePulse');assert(call.args[1]==lastDriver and call.args[2]==c.mesh and call.args[3]==c.mesh.material)
 assert(c.IsOnCooldown==true and c.HaloCooldownTimer==99 and c.collision==2 and c.timer==12)
 ''',
 'native completion consumes exact receipt without manual helper destruction':r'''
 A.start();local c=center(1);pulse(c);local dr=lastDriver;completed(dr)
 assert(not c.mesh.anim.Bump and c.mesh.material.Emissive_Opacity==0 and nativeFinishes==1 and driverDestroys==0)
 assert(A.status().pulseCompletions==1 and pulseCount()==0);A.stop();assert(nativeFinishes==1)
 ''',
 'duplicate activation cannot reset authored eight second driver':r'''
 A.start();local c=center(1);pulse(c);local dr=lastDriver;pulse(c)
 assert(pulseSpawns==1 and lastDriver==dr and A.status().duplicates==1)
 ''',
 'new activation after completed pulse gets new driver without duplicate class pin':r'''
 A.start();local c=center(1);pulse(c);local old=lastDriver;completed(old);pulse(c)
 assert(pulseSpawns==2 and lastDriver~=old and GI.ReferencedObjects:GetArrayNum()==3 and c.mesh.anim.Bump)
 hooks[DRIVER_PATH..':OSPlus_ExpansePulseFinished'](old);assert(nativeFinishes==1)
 ''',
 'unowned completion never reads private driver fields':r'''
 A.start();local unknown=actor(88);setmetatable(unknown,{__index=function(_,k)if k=='PulseCompleted'then error('unowned field read')end end})
 hooks[DRIVER_PATH..':OSPlus_ExpansePulseFinished'](unknown);assert(nativeFinishes==0 and A.status().errors==0)
 ''',
 'incomplete owned notification is rejected and cleaned not counted as completion':r'''
 A.start();local c=center(1);pulse(c);hooks[DRIVER_PATH..':OSPlus_ExpansePulseFinished'](lastDriver)
 assert(A.status().errors==1 and A.status().pulseCompletions==0 and driverDestroys==1 and not c.mesh.anim.Bump)
 ''',
 'turn off retires driver and exact authored cosmetic tail':r'''
 A.start();local c=center(1);pulse(c);pulseOff(c)
 assert(driverDestroys==1 and nativeFinishes==1 and pulseCount()==0 and not c.mesh.anim.Bump and c.mesh.material.Emissive_Opacity==0)
 assert(c.IsOnCooldown and c.HaloCooldownTimer==99);pulseOff(c);assert(nativeFinishes==1)
 ''',
 'Stop after admitted provider gone only cleans owned resources':r'''
 A.start();local c=center(1);pulse(c);allowed=false;D.current=function()error('retired')end
 assert(A.stop());assert(driverDestroys==1 and nativeFinishes==1 and pulseCount()==0)
 ''',
 'unknown cleanup world retains owned pulse for retry':r'''
 A.start();local c=center(1);pulse(c);D.cleanupWorld=function()return nil end
 assert(not A.stop());assert(pulseCount()==1 and driverDestroys==0 and nativeFinishes==0)
 D.cleanupWorld=function()return world end;assert(A.stop());assert(pulseCount()==0 and driverDestroys==1)
 ''',
 'failed driver destruction retains finish until later retry':r'''
 A.start();local c=center(1);pulse(c);failDriverDestroy=true;assert(not A.stop());assert(pulseCount()==1 and nativeFinishes==0)
 failDriverDestroy=false;assert(A.stop());assert(nativeFinishes==1 and pulseCount()==0)
 ''',
 'no op driver destruction is not forgotten':r'''
 A.start();pulse(center(1));noOpDriverDestroy=true;assert(not A.stop());assert(pulseCount()==1 and nativeFinishes==0)
 noOpDriverDestroy=false;assert(A.stop());assert(nativeFinishes==1)
 ''',
 'failed native finish stays retryable after driver retired':r'''
 A.start();pulse(center(1));failNativeFinish=true;assert(not A.stop());assert(pulseCount()==1 and driverDestroys==1)
 failNativeFinish=false;assert(A.stop());assert(pulseCount()==0 and nativeFinishes==1 and driverDestroys==1)
 ''',
 'validated world departure leaves old components to native teardown':r'''
 A.start();pulse(center(1));D.cleanupWorld=function()return object('/newWorld')end
 assert(A.stop());assert(driverDestroys==0 and nativeFinishes==0 and pulseCount()==0)
 ''',
 'replacement material is never reset by old receipt':r'''
 A.start();local c=center(1);pulse(c);local foreign=mid(c.mesh,.5);assert(A.stop())
 assert(driverDestroys==1 and nativeFinishes==0 and c.mesh.material==foreign and foreign.Emissive_Opacity==.5)
 ''',
 'replacement animation is never altered by old receipt':r'''
 A.start();local c=center(1);pulse(c);c.mesh.anim=object('/foreignAnim');assert(A.stop())
 assert(driverDestroys==1 and nativeFinishes==0)
 ''',
 'stop in MID creation recovers late material and native finish':r'''
 A.start();local c=center(1);pulseBoundary=function(k)if k=='mid'then A.stop()end end;pulse(c)
 assert(not A.active and pulseSpawns==0 and pulseCount()==0 and not c.mesh.anim.Bump and c.mesh.material.Emissive_Opacity==0)
 ''',
 'stop inside spawn recovers late helper':r'''
 A.start();local c=center(1);pulseBoundary=function(k)if k=='spawn'then A.stop()end end;pulse(c)
 assert(not A.active and pulseCount()==0 and driverDestroys==1 and not c.mesh.anim.Bump)
 ''',
 'stop inside FinishSpawningActor prevents configure':r'''
 A.start();pulseBoundary=function(k)if k=='finish_spawn'then A.stop()end end;pulse(center(1))
 assert(count(':ConfigureExpansePulse')==0 and driverDestroys==1 and pulseCount()==0)
 ''',
 'stop inside configure prevents surviving native pulse':r'''
 A.start();local c=center(1);pulseBoundary=function(k)if k=='configure'then A.stop()end end;pulse(c)
 assert(driverDestroys==1 and pulseCount()==0 and not c.mesh.anim.Bump and A.status().pulseStarts==0)
 ''',
 'native finished tail reentrant Stop does not duplicate finish':r'''
 A.start();pulse(center(1));pulseBoundary=function(k)if k=='native_finish'then A.stop()end end;completed(lastDriver)
 assert(nativeFinishes==1 and pulseCount()==0 and driverDestroys==0)
 ''',
 'driver configure rejection retires exact helper and visual state':r'''
 A.start();local c=center(1);rejectConfigure=true;pulse(c)
 assert(A.status().errors==1 and driverDestroys==1 and pulseCount()==0 and not c.mesh.anim.Bump)
 ''',
 'native ledger requires existing exact helper class before private reads':r'''
 GI.ReferencedObjects[1]=object('/otherClass');assert(not A.start());assert(registerCount==0)
 ''',
 'native ledger requires existing exact driver class':r'''
 GI.ReferencedObjects[2]=nil;assert(not A.start());assert(registerCount==0)
 ''',
 'wrong animation class never writes Bump or creates material':r'''
 A.start();local c=center(1);c.mesh.anim.class=object('/wrongAnim',nil,'AnimBlueprintGeneratedClass');pulse(c)
 assert(midCreates==0 and pulseSpawns==0 and c.mesh.anim.Bump==nil)
 ''',
 'unbounded ledger refuses append before Bump':r'''
 A.start();local c=center(1);GI.ReferencedObjects.GetArrayNum=function()return 4096 end;pulse(c)
 assert(midCreates==0 and pulseSpawns==0 and c.mesh.anim.Bump==nil)
 ''',
 'stop during GI lookup prevents Bump and material':r'''
 A.start();local c=center(1);pulseBoundary=function(k)if k=='gi'then A.stop()end end;pulse(c)
 assert(midCreates==0 and pulseSpawns==0 and c.mesh.anim.Bump==nil)
 ''',
 'wrong native skeletal component owner never mutates':r'''
 A.start();local c=center(1);c.mesh.owner=halo(2);pulse(c);assert(midCreates==0 and pulseSpawns==0)
 ''',
 'wrong streamed center level and authority are rejected':r'''
 A.start();local c=center(1);c.level=persistent;pulse(c);c.level=level;c.authority=false;pulse(c)
 assert(midCreates==0 and pulseSpawns==0)
 ''',
 'no pulse Tick or idle activity is implemented in Lua':r'''
 A.start();pulse(center(1));local n=#calls;for i=1,100 do A.status()end
 assert(#calls==n and count('SetTimer')==0 and count('PlayFromStart')==0 and count('Timeline__UpdateFunc')==0)
 ''',
 'reentrant same center event cannot create second driver':r'''
 A.start();local c=center(1);pulseBoundary=function(k)if k=='configure'then pulse(c)end end;pulse(c)
 assert(pulseSpawns==1 and A.status().pulseStarts==1)
 ''',
}
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path);a=p.parse_args();source=SOURCE.read_text();rows=[]
 for label,code in CASES.items():
  l=LuaRuntime(unpack_returned_tuples=True)
  try:l.execute(SETUP);l.globals().MODULE=l.execute(source);l.execute('A=MODULE.new(D)');l.execute(code);rows.append({'name':label,'passed':True})
  except Exception as exc:rows.append({'name':label,'passed':False,'error':str(exc)})
 out={'source':str(SOURCE.relative_to(ROOT)),'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'passed':sum(x['passed']for x in rows),'total':len(rows),'cases':rows}
 if a.output:a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(out,indent=2)+'\n')
 print(json.dumps(out,indent=2));return 0 if out['passed']==out['total']else 1
if __name__=='__main__':raise SystemExit(main())
