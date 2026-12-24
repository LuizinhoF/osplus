"""Atlas countdown draws the native replicated timer value; no new scheduler."""
import ast, hashlib, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa import LuaRuntime
BASE=Path(__file__).with_name('terrain_presentation_fixtures.py')
SETUP=ast.literal_eval(next(n.value for n in ast.parse(BASE.read_text()).body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='SETUP'for t in n.targets)))+r'''
function recharge(a)hooks[ANOMALY..':OnRep_ServerRechargeTimeRemaining'](a)end
function atlas()
 local a=anomaly(1,true);a.level=level;a.world=object('/assetworld');a.Enabled=false
 a.CurrentLifeTime=5;a.RechargeTime=20;a.ServerRechargeTimeRemaining=4.9
 function a.Plane:SetScalarParameterValueOnMaterials(name,value)
  calls[#calls+1]={path='SetScalarParameterValueOnMaterials',args={self,name,value}}
  if boundary then boundary('scalar',self,value)end
 end
 return a
end
'''
CASES={
 'native disabled countdown ratio and gameplay values preserved':r'''
 A.start();local a=atlas();recharge(a)
 assert(#calls==1 and calls[1].args[1]==a.Plane and calls[1].args[2]=='Dissolve'and calls[1].args[3]==.25)
 assert(a.CurrentLifeTime==5 and a.RechargeTime==20 and a.ServerRechargeTimeRemaining==4.9 and a.Enabled==false)
 assert(a.GravityWellBigCapsule.collision==2 and a.ExplodeCapsule.collision==2 and A.status().rechargeReturns==1)
 ''',
 'next native timer event updates without local decrement':r'''
 A.start();local a=atlas();recharge(a);a.CurrentLifeTime=2;recharge(a)
 assert(#calls==2 and calls[2].args[3]==.1 and a.CurrentLifeTime==2)
 ''',
 'exact native endpoints zero and full':r'''
 A.start();local a=atlas();a.CurrentLifeTime=0;recharge(a);a.CurrentLifeTime=20;recharge(a)
 assert(calls[1].args[3]==0 and calls[2].args[3]==1)
 ''',
 'enabled anomaly does not draw timer':r'''
 A.start();local a=atlas();a.Enabled=true;recharge(a);assert(#calls==0 and A.status().rechargeObserved==0)
 ''',
 'out of range native values skipped then later valid value recovers':r'''
 A.start();local a=atlas();a.CurrentLifeTime=-1;recharge(a);a.CurrentLifeTime=21;recharge(a);a.CurrentLifeTime=10;recharge(a)
 assert(#calls==1 and A.status().skipped==2 and A.status().errors==0)
 ''',
 'nonfinite and zero duration never divide or write':r'''
 A.start();local a=atlas();a.RechargeTime=0;recharge(a);a.RechargeTime=20;a.CurrentLifeTime=0/0;recharge(a)
 assert(#calls==0 and A.status().skipped==2)
 ''',
 'foreign level guest and dead actor rejected':r'''
 A.start();local a=atlas();a.level=object('/wrong');a.level.OwningWorld=world;recharge(a);a.level=level
 a.authority=false;recharge(a);a.authority=true;a.ending=true;recharge(a);assert(#calls==0)
 ''',
 'foreign Plane owner rejected':r'''
 A.start();local a=atlas();a.Plane.owner=actor(2);recharge(a);assert(#calls==0 and A.status().errors==1)
 ''',
 'native state changes during admission cancel material write':r'''
 A.start();local a=atlas();local n=0;boundary=function(k)if k=='streaming'then n=n+1;if n==2 then a.Enabled=true end end end
 recharge(a);assert(#calls==0)
 ''',
 'component replacement during admission refused':r'''
 A.start();local a=atlas();local n=0;boundary=function(k)if k=='streaming'then n=n+1;if n==2 then a.Plane=object('/newplane');a.Plane.owner=a;a.Plane.world=world end end end
 recharge(a);assert(#calls==0)
 ''',
 'stop revokes callback without timer work':r'''
 A.start();local a=atlas();A.stop();recharge(a);assert(#calls==0)
 ''',
 'stop during native material dispatch prevents completed receipt':r'''
 A.start();local a=atlas();boundary=function(k)if k=='scalar'then A.stop()end end
 recharge(a);assert(#calls==1 and A.status().rechargeReturns==0 and not A.status().active)
 ''',
}
source=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice_terrain_presentation.lua';rows=[]
for name,body in CASES.items():
 lua=LuaRuntime(unpack_returned_tuples=True);lua.execute(SETUP);lua.globals().M=lua.execute(source.read_text());lua.execute('A=M.new(D)')
 try:lua.execute(body);rows.append({'name':name,'passed':True})
 except Exception as exc:rows.append({'name':name,'passed':False,'error':str(exc)})
out={'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'fixture_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'passed':sum(x['passed']for x in rows),'total':len(rows),'cases':rows,'limit':'Existing native event modeled; no live material/frame acceptance.'}
p=ROOT/'.codex-work/practice-20260927/terrain-r32/atlas/recharge-fixtures.json';p.write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));sys.exit(0 if out['passed']==out['total']else 1)
