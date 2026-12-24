"""Actual Atlas/Inky modules: unchanged native events skip expensive reads only.

These dependency/getter counts measure work dispatch, not runtime or frame time.
"""
import argparse
import ast
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa import LuaRuntime

HERE = Path(__file__).parent
OUT = ROOT / '.codex-work/practice-20260927/terrain-r32'


def setup_from(name):
    tree = ast.parse((HERE / name).read_text(encoding='utf-8-sig'))
    return ast.literal_eval(next(n.value for n in tree.body if isinstance(n, ast.Assign)
                                and any(isinstance(t, ast.Name) and t.id == 'SETUP' for t in n.targets)))


ATLAS = setup_from('terrain_presentation_fixtures.py') + r'''
function createTarget(n)
 local a=anomaly(n,true);a.level=level;a.world=object('/assetworld'..n);a.Enabled=false
 a.CurrentLifeTime=5;a.RechargeTime=20
 function a.Plane:SetScalarParameterValueOnMaterials(k,v)
  writes=writes+1;if boundary then boundary('scalar',self,v)end
 end
 return a
end
function makeAdapter()S=M.new(D);assert(S.start());T=createTarget(1);writes=0 end
function pulse(a)hooks[ANOMALY..':OnRep_ServerRechargeTimeRemaining'](a or T)end
function transition()fireAnomaly(T)end
function replaceTimer()
 local old=T.Plane;local c=object(old.path,20000);c.owner=T;c.world=world
 c.SetScalarParameterValueOnMaterials=old.SetScalarParameterValueOnMaterials;T.Plane=c
end
function timer()return T.Plane end
function duration(v)T.RechargeTime=v end
function returns()return S.status().rechargeReturns end
function replaceActor()local a=createTarget(1);a.address=20001;T=a end
'''

INKY = setup_from('splash_presentation_fixtures.py') + r'''
function makeAdapter()
 S=M.new(D);assert(S.start());T=P;T.OnCooldown=true;T.CurrentLifeTime=5;calls={};writes=0
 local originalHit=hit
 hit=function(k,...)if k=='scalar'then writes=writes+1 end;return originalHit(k,...)end
end
function pulse(a)fire(a or T,'OnRep_ServerRechargeTimeRemaining')end
function transition()fire(T,'OnRep_Enabled')end
function replaceTimer()component(T,'SM_RechargeTimer')end
function timer()return T.SM_RechargeTimer end
function duration(v)T.Cooldown=v end
function returns()return S.status().padReturns end
function replaceActor()local a=pad(T.path);a.OnCooldown=true;a.CurrentLifeTime=5;T=a end
'''

COUNT = r'''
cost={}
function bump(k)cost[k]=(cost[k]or 0)+1 end
for _,k in ipairs({'current','admitted','valid','findObject','invoke','name'})do
 local old=D[k];D[k]=function(...)bump(k);return old(...)end
end
function watch(o,k)
 local old=o[k];o[k]=function(...)bump(k);return old(...)end
end
watch(T,'GetLevel');watch(T,'GetClass');watch(timer(),'GetOwner');watch(timer(),'GetWorld')
function resetCost()cost={}end
function noExpensiveWork()
 for _,k in ipairs({'current','admitted','findObject','invoke','name','GetLevel','GetClass','GetOwner','GetWorld'})do
  assert((cost[k]or 0)==0,k..' repeated '..tostring(cost[k]))
 end
end
function scalarOnly(v)
 local t=type(v);assert(t=='table'or t=='number'or t=='string'or t=='boolean'or t=='nil',t)
 if t=='table'then for k,x in pairs(v)do assert(type(k)=='string'or type(k)=='number');scalarOnly(x)end end
end
'''

CASES = {
    '100 unchanged events perform zero provider terrain or owner getter calls': r'''
      pulse();assert(writes==1);resetCost();for i=1,100 do pulse()end
      assert(writes==1 and cost.valid>0 and cost.valid<=400);noExpensiveWork();scalarOnly(S.rechargeRendered)
    ''',
    'changed value repeats full fresh admission and one write': r'''
      pulse();resetCost();T.CurrentLifeTime=4;pulse()
      assert(writes==2 and cost.current>=6 and cost.admitted>=6 and cost.invoke>=3)
      resetCost();pulse();assert(writes==2);noExpensiveWork()
    ''',
    'changed duration invalidates even when remaining is identical': r'''
      pulse();resetCost();duration(10);pulse();assert(writes==2 and cost.current>=6)
    ''',
    'same path new timer address receives full fresh admission': r'''
      pulse();replaceTimer();resetCost();pulse();assert(writes==2 and cost.current>=6)
    ''',
    'same path new actor address receives full fresh admission': r'''
      pulse();replaceActor();resetCost();pulse();assert(writes==2 and cost.current>=6)
    ''',
    'new wrappers with exact same native identities still skip': r'''
      pulse();T=setmetatable({},{__index=T});resetCost();pulse();assert(writes==1);noExpensiveWork()
    ''',
    'invalid receiver never uses success receipt or writes': r'''
      pulse();T.valid=false;resetCost();pulse();assert(writes==1 and cost.current>0)
    ''',
    'invalid timer never uses success receipt or writes': r'''
      pulse();timer().valid=false;resetCost();pulse();assert(writes==1 and cost.current>0)
    ''',
    'changed input after admission revocation cannot write or cache': r'''
      pulse();allowed=false;T.CurrentLifeTime=4;pulse();assert(writes==1)
      allowed=true;T.CurrentLifeTime=5;resetCost();pulse();assert(writes==2 and cost.current>=6)
    ''',
    'changed input after selected level becomes pending cannot write': r'''
      pulse();stream.pending=true;T.CurrentLifeTime=4;pulse();assert(writes==1)
      stream.pending=false;resetCost();pulse();assert(writes==2 and cost.current>=6)
    ''',
    'changed input after component owner changes cannot write': r'''
      pulse();timer().owner=pc;T.CurrentLifeTime=4;pulse();assert(writes==1)
    ''',
    'post-write admission revocation never publishes cached success': r'''
      local before=returns();boundary=function(k)if k=='scalar'then allowed=false end end
      pulse();assert(writes==1 and returns()==before)
      boundary=nil;allowed=true;resetCost();pulse();assert(writes==2 and cost.current>=6)
    ''',
    'post-write native scalar change never publishes stale success': r'''
      local before=returns();boundary=function(k)if k=='scalar'then T.CurrentLifeTime=4 end end
      pulse();assert(writes==1 and returns()==before)
      boundary=nil;T.CurrentLifeTime=5;resetCost();pulse();assert(writes==2 and cost.current>=6)
    ''',
    'post-write component replacement cannot publish success': r'''
      local before=returns();boundary=function(k)if k=='scalar'then replaceTimer()end end
      pulse();assert(writes==1 and returns()==before)
      boundary=nil;resetCost();pulse();assert(writes==2 and cost.current>=6)
    ''',
    'reentrant native state event invalidates in-flight receipt': r'''
      local before=returns();boundary=function(k)if k=='scalar'then transition()end end
      pulse();assert(writes==1 and returns()==before)
      boundary=nil;resetCost();pulse();assert(writes==2 and cost.current>=6)
    ''',
    'native state event invalidates prior identical scalar receipt': r'''
      pulse();transition();local before=writes;resetCost();pulse();assert(writes==before+1 and cost.current>=6)
    ''',
    'stop and same-world restart cannot reuse old success': r'''
      pulse();S.stop();resetCost();pulse();assert(writes==1);noExpensiveWork()
      assert(S.start());local before=writes;resetCost();pulse();assert(writes==before+1 and cost.current>=6)
    ''',
    'post-write stop clears receipt and blocks completion': r'''
      local before=returns();boundary=function(k)if k=='scalar'then S.stop()end end
      pulse();assert(writes==1 and returns()==before and not S.status().active)
      boundary=nil;assert(S.start());local before=writes;resetCost();pulse();assert(writes==before+1 and cost.current>=6)
    ''',
    'reentrant recharge during write cannot duplicate mutation': r'''
      boundary=function(k)if k=='scalar'then pulse()end end;pulse();assert(writes==1)
      boundary=nil;resetCost();pulse();assert(writes==1);noExpensiveWork()
    ''',
    'unchanged rejection reads cannot rearm a stopped adapter': r'''
      pulse();local native=D.valid;local once=true
      D.valid=function(o)if once then once=false;S.stop()end;return native(o)end
      pulse();assert(writes==1 and not S.status().active)
    ''',
}

INKY_CASES = {
    'two simultaneous pads each retain bounded scalar receipt': r'''
      P2.OnCooldown=true;P2.CurrentLifeTime=6;pulse(T);pulse(P2);assert(writes==2)
      resetCost();for i=1,50 do pulse(T);pulse(P2)end;assert(writes==2);noExpensiveWork()
      P2.CurrentLifeTime=5;pulse(P2);assert(writes==3);resetCost();pulse(T);pulse(P2);noExpensiveWork()
      scalarOnly(S.rechargeRendered)
    ''',
    'activation duration branch change invalidates successful ratio': r'''
      pulse();T.IsActivating=true;resetCost();pulse();assert(writes==2 and cost.current>=6)
    ''',
    'replacement activation mesh still receives full admission': r'''
      pulse();component(T,'SM_ActivationPad');resetCost();pulse();assert(writes==2 and cost.current>=6)
    ''',
    'cooldown event invalidates receipt even for identical value': r'''
      T.CurrentLifeTime=T.Cooldown;pulse();fire(T,'OnRep_OnCooldown');local before=writes
      resetCost();pulse();assert(writes==before+1 and cost.current>=6)
    ''',
}


def run(source, setup, body):
    lua=LuaRuntime(unpack_returned_tuples=True)
    lua.execute(setup)
    lua.globals().M=lua.execute(source)
    lua.execute('makeAdapter()')
    lua.execute(COUNT)
    lua.execute(body)
    return lua


def counts(lua):
    return {k: int(v) for k,v in lua.globals().cost.items()}


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=OUT/'recharge-prefilter-fixtures.json');args=p.parse_args()
    results=[];measurements={};sources={}
    for family,setup,module in [('atlas',ATLAS,'terrain'),('inky',INKY,'splash')]:
        name=f'party_practice_{module}_presentation.lua'
        path=ROOT/'mod/OmegaStrikersExplorer/scripts'/name
        text=path.read_text(encoding='utf-8-sig');sources[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
        for label,body in {**CASES,**(INKY_CASES if family=='inky' else {})}.items():
            try:run(text,setup,body);results.append({'family':family,'name':label,'passed':True})
            except Exception as exc:results.append({'family':family,'name':label,'passed':False,'error':str(exc)})
        measurements[family]={}
        for version,src in [('before',OUT/(name+'.prefilter-before')),('after',path)]:
            if not src.exists():continue
            lua=run(src.read_text(encoding='utf-8-sig'),setup,'pulse()')
            first=counts(lua);lua.execute('resetCost();for i=1,100 do pulse()end');repeat=counts(lua)
            lua.execute('resetCost();T.CurrentLifeTime=4;pulse()');changed=counts(lua)
            measurements[family][version]={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),
                'first_event':first,'100_unchanged_events':repeat,'changed_event':changed,'material_writes':lua.globals().writes}
    out={'sources_sha256':sources,'fixture_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
         'passed':sum(x['passed'] for x in results),'total':len(results),'cases':results,'calls':measurements,
         'limits':'Mock dependency/getter dispatch counts, not timings or FPS. Changed writes retain fresh admission. No live rendering assertion.'}
    args.output.write_text(json.dumps(out,indent=2),encoding='utf-8');print(json.dumps(out,indent=2))
    return 0 if out['passed']==out['total'] else 1


if __name__=='__main__':raise SystemExit(main())
