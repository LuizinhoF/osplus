"""Night Market's exact authority-skipped mesh and recharge display tails."""
import ast,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
BASE=Path(__file__).with_name('terrain_presentation_fixtures.py')
SETUP=ast.literal_eval(next(n.value for n in ast.parse(BASE.read_text()).body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='SETUP'for t in n.targets)))+r'''
function gate()
 local a=actor(1);a.class=object(SPEED_GATE,nil,'BlueprintGeneratedClass');a.level=level;a.world=object('/assetworld')
 a.Enabled=true;a.GateRechargeTime=8;a.CurrentLifeTime=5;a.ServerRechargeTimeRemaining=4.9
 a.Box={collision=2};a.RechargeTimeHandler={Handle=51};a.CoreNormalizedVelocity={X=1,Y=0,Z=0}
 for _,field in ipairs({'StaticMesh7','Plane'})do
  local c=object(a.path..'.'..field);c.owner=a;c.world=world;a[field]=c
 end
 function a.Plane:SetScalarParameterValueOnMaterials(name,value)
  calls[#calls+1]={path='SetScalarParameterValueOnMaterials',args={self,name,value}}
  if boundary then boundary('scalar',self,value)end
 end
 return a
end
function state(a)hooks[SPEED_GATE..':OnRep_Enabled'](a)end
function recharge(a)hooks[SPEED_GATE..':OnRep_ServerRechargeTimeRemaining'](a)end
'''
CASES={
 'disabled state displays authored recharge mesh without collision or timer changes':"A.start();local a=gate();a.Enabled=false;state(a);assert(a.Plane.visible==true and a.StaticMesh7.visible==false and a.CurrentLifeTime==8);assert(a.Box.collision==2 and a.RechargeTimeHandler.Handle==51 and a.ServerRechargeTimeRemaining==4.9);assert(A.status().gateReturns==1)",
 'enabled state restores mesh and hides recharge without resetting scalar':"A.start();local a=gate();state(a);assert(a.StaticMesh7.visible==true and a.Plane.visible==false and a.CurrentLifeTime==5)",
 'native current life ratio is drawn without countdown mutation':"A.start();local a=gate();a.Enabled=false;a.CurrentLifeTime=4;recharge(a);assert(#calls==1 and calls[1].args[1]==a.Plane and calls[1].args[2]=='Dissolve'and calls[1].args[3]==.5);assert(a.CurrentLifeTime==4 and a.ServerRechargeTimeRemaining==4.9)",
 'zero and full ratio endpoints':"A.start();local a=gate();a.Enabled=false;a.CurrentLifeTime=0;recharge(a);a.CurrentLifeTime=8;recharge(a);assert(calls[1].args[3]==0 and calls[2].args[3]==1)",
 'unchanged recharge skips full streaming work after successful rendering':"A.start();local a=gate();a.Enabled=false;local reads=0;boundary=function(k)if k=='streaming'then reads=reads+1 end end;recharge(a);local n=reads;for i=1,100 do recharge(a)end;assert(#calls==1 and reads==n)",
 'real native timer changes render the next ratio':"A.start();local a=gate();a.Enabled=false;recharge(a);a.CurrentLifeTime=2;recharge(a);assert(#calls==2 and calls[2].args[3]==.25)",
 'enabled notification invalidates prior countdown receipt':"A.start();local a=gate();a.Enabled=false;recharge(a);state(a);a.CurrentLifeTime=5;recharge(a);assert(A.status().gateRechargeReturns==2)",
 'enabled speed gate never draws a countdown':"A.start();local a=gate();recharge(a);assert(#calls==0)",
 'invalid ratios fail closed without changing gameplay':"A.start();local a=gate();a.Enabled=false;a.GateRechargeTime=0;recharge(a);a.GateRechargeTime=8;a.CurrentLifeTime=-1;recharge(a);a.CurrentLifeTime=9;recharge(a);assert(#calls==0 and a.Box.collision==2)",
 'nonlocal or guest callbacks are untouched':"A.start();local a=gate();pc.localController=false;state(a);pc.localController=true;world.NetDriver.ServerConnection=object('/server');state(a);assert(#calls==0)",
 'wrong selected streamed level is rejected':"A.start();local a=gate();a.level=object('/oldlevel');a.level.OwningWorld=world;state(a);assert(#calls==0)",
 'foreign component owner prevents all state writes':"A.start();local a=gate();a.Plane.owner=actor(2);state(a);assert(#calls==0 and A.status().errors==1)",
 'replacement plane invalidates scalar prefilter':"A.start();local a=gate();a.Enabled=false;recharge(a);local prior=a.Plane;local p=object('/replacement');p.owner=a;p.world=world;p.SetScalarParameterValueOnMaterials=prior.SetScalarParameterValueOnMaterials;a.Plane=p;recharge(a);assert(#calls==2 and calls[2].args[1]==p)",
 'state mutation during dispatch cancels remaining writes':"A.start();local a=gate();boundary=function(k)if k=='visibility'then a.Enabled=false end end;state(a);assert(#calls==1 and A.status().gateReturns==0)",
 'stop during display write cannot publish successful scalar receipt':"A.start();local a=gate();a.Enabled=false;boundary=function(k)if k=='scalar'then A.stop()end end;recharge(a);assert(#calls==1 and A.status().gateRechargeReturns==0 and not A.status().active)",
 'normal reset and second cooldown are distinct native transitions':"A.start();local a=gate();a.Enabled=false;state(a);state(a);a.Enabled=true;state(a);a.Enabled=false;state(a);assert(A.status().gateReturns==3 and A.status().duplicates==1)",
}
source=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice_terrain_presentation.lua';rows=[]
for name,body in CASES.items():
 lua=LuaRuntime(unpack_returned_tuples=True);lua.execute(SETUP);lua.globals().M=lua.execute(source.read_text());lua.execute('A=M.new(D)')
 try:lua.execute(body);rows.append({'name':name,'passed':True})
 except Exception as e:rows.append({'name':name,'passed':False,'error':str(e)})
out={'source_sha256_raw':hashlib.sha256(source.read_bytes()).hexdigest(),'passed':sum(r['passed']for r in rows),'total':len(rows),'cases':rows,'limits':'Actual module; native timer and material renderer represented by doubles. Visual acceptance remains separate.'}
path=ROOT/'.codex-work/practice-20260927/terrain-r32/arena-audit/speed-gate-fixtures.json';path.write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));sys.exit(0 if out['passed']==out['total']else 1)
