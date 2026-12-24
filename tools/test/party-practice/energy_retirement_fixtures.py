"""Actual Lua cleanup closure; editor tests separately execute the cooked graphs."""
from pathlib import Path
import json
import sys
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
SOURCE = (ROOT / 'mod/OmegaStrikersExplorer/scripts/local_practice_energy.lua').read_text(encoding='utf-8')
SETUP = r'''
H={};function require(n)if n=='UEHelpers'then return H end;error('optional absent')end
function seam(fn,name,new,set)
 for i=1,100 do local k,v=debug.getupvalue(fn,i);if not k then break end
  if k==name then if set then debug.setupvalue(fn,i,new)end;return v end
 end;error('missing seam '..name)
end
function put(fn,n,v)return seam(fn,n,v,true)end
function obj(id,name)return {IsValid=function()return true end,GetAddress=function()return id end,GetFullName=function()return name end}end
function setup()
 stop=seam(M.refreshCurrentWidget,'stopNative')
 world=obj(1,'World Test');pc=obj(2,'PC Test');ps=obj(3,'PS Test');widget=obj(4,'Widget Test');helper=obj(5,'Helper Test')
 function widget:GetNetOwnerPMPlayerState()return ps end
 function widget:GetOwningPlayer()return pc end
 s={helper=5,helperName='Helper Test',helperPath='/Game/Test',world=1,worldName='World Test',controller=2,controllerName='PC Test',playerState=3,playerStateName='PS Test',widget=4,widgetName='Widget Test',bindings={}}
 defs=seam(stop,'definitions');inv={};calls={normal=0,retire=0}
 for _,d in ipairs(defs)do
  s.bindings[d.key]={owned=true,helperKey='helper',widgetKey='old'}
  inv[d.key]={helper=1,other=1,current=1}
 end
 function helper:OSPlusDebug_StopEnergy()
  calls.normal=calls.normal+1
  for _,d in ipairs(defs)do inv[d.key].helper=nil;if s.bindings[d.key].owned then inv[d.key].old=1 end end
 end
 function helper:OSPlusDebug_RetireEnergy()
  calls.retire=calls.retire+1
  for _,d in ipairs(defs)do inv[d.key].helper=nil;if s.bindings[d.key].owned then inv[d.key].old=nil end end
 end
 put(stop,'nativeValidity',function()return function(o)return o~=nil end end)
 put(stop,'viewportWorld',function()return world end)
 put(stop,'findHelper',function()return helper end)
 put(stop,'actorInWorld',function()return true end)
 put(stop,'inventory',function(_,d)local t={};for k,v in pairs(inv[d.key])do t[k]=v end;return t end)
 put(stop,'readBP',function(v)v.bpActive=false;v.bpOwnsBindings=false end)
 function FindAllOf(k)if k=='PMPlayerState'then return {ps}else return {widget}end end
 function StaticFindObject()return obj(6,'Function retirement')end
end
'''
CASES = {
 'normal_stop_restores_current': 'setup();stop(s);assert(calls.normal==1 and calls.retire==0 and s.restorationReadback and inv.energy.old==1)',
 'retirement_does_not_resurrect_old': 'setup();s.retireWidget=true;stop(s);assert(calls.retire==1 and calls.normal==0 and s.retirementReadback and inv.energy.old==nil and inv.maxEnergy.old==nil)',
 'readded_old_listener_removed': 'setup();s.retireWidget=true;inv.energy.old=1;inv.maxEnergy.old=1;stop(s);assert(inv.energy.old==nil and inv.maxEnergy.old==nil and s.retirementReadback)',
 'unrelated_and_new_widget_preserved': 'setup();s.retireWidget=true;stop(s);assert(inv.energy.other==1 and inv.energy.current==1 and inv.maxEnergy.other==1 and inv.maxEnergy.current==1)',
 'unowned_channel_not_removed': 'setup();s.retireWidget=true;s.bindings.maxEnergy.owned=false;inv.maxEnergy.helper=nil;inv.maxEnergy.old=1;stop(s);assert(inv.maxEnergy.old==1 and s.retirementReadback)',
 'missing_retirement_api_does_not_fall_back_to_restore': 'setup();s.retireWidget=true;StaticFindObject=function()return nil end;local ok=pcall(stop,s);assert(not ok and calls.normal==0 and calls.retire==0 and s.retireWidget)',
 'wrong_retirement_implementation_rejected': 'setup();s.retireWidget=true;helper.OSPlusDebug_RetireEnergy=helper.OSPlusDebug_StopEnergy;assert(not pcall(stop,s))',
 'native_world_disposal_no_old_calls': 'setup();s.retireWidget=true;world=obj(9,"World New");stop(s);assert(calls.normal==0 and calls.retire==0 and s.cleanupWorldChanged)',
 'retired_widget_already_destroyed': 'setup();s.retireWidget=true;FindAllOf=function(k)if k=="PMPlayerState"then return{ps}else return{}end end;stop(s);assert(s.retirementReadback and calls.retire==1)',
 'inventory_failure_does_not_block_retirement': 'setup();s.retireWidget=true;put(stop,"inventory",function()error("missing inventory")end);stop(s);assert(calls.retire==1 and s.cleanupEvidenceError and not s.retirementReadback)',
}
results=[]
for name,code in CASES.items():
    lua=LuaRuntime(unpack_returned_tuples=True);lua.execute(SETUP);lua.globals().M=lua.execute(SOURCE)
    try:lua.execute(code);results.append({'name':name,'passed':True})
    except Exception as exc:results.append({'name':name,'passed':False,'error':str(exc)})
result={'passed':sum(x['passed'] for x in results),'total':len(results),'cases':results}
print(json.dumps(result,indent=2));sys.exit(0 if result['passed']==result['total'] else 1)
