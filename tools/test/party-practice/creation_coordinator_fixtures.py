"""Creation lifecycle integration through the real admitted effects coordinator."""
import json
from effects_helper_fixtures import LuaRuntime, SOURCE
from effects_wall_fixtures import WALL_SETUP

SETUP = r'''
function PAWN:IsFullyInitialized() return true end
local priorRequire=require
function require(key)
 if key=='local_practice_creation_effects' then return {new=function(d)
  providers=d
  local active=false
  return {
   start=function()active=true;return true end,
   stop=function()active=false;return not creationStopFails,creationStopFails and 'retained component' or nil end,
   status=function()return {active=active,owned=0,recipes={}}end
  }
 end}end
 return priorRequire(key)
end
function creation(ps,pawn)
 local a=object(994,'HV_Cyclone_C','/Test/Cyclone')
 a.owner=ps or PS;a.instigator=pawn or PAWN
 return a
end
'''
CASES = {
 'current local owner admitted and module started': r'''
 wallStarted();assert(providers.resolve(creation())==PAWN)
 assert(M.status().creationReady and M.status().creationActive)
 ''',
 'foreign world and departed pawn excluded': r'''
 wallStarted();local a=creation();a.world=object(77,'World','/Other')
 assert(not providers.resolve(a));a=creation(PS,object(12,'Character_Base_C','/Departed'))
 assert(not providers.resolve(a))
 ''',
 'ending allows disabled current creation without enabling fresh spawn': r'''
 wallStarted();local a=creation();a.bDisabledAndMarkedForDestruction=true
 assert(not providers.resolve(a,false));assert(providers.resolve(a,true)==PAWN)
 ''',
 'failed creation cleanup is exposed and disarms module': r'''
 wallStarted();creationStopFails=true;local ok,err=M.stop('fixture')
 assert(not ok and err:find('Creation cleanup',1,true))
 assert(not M.status().creationActive and M.status().creationStopError)
 ''',
}
HOST_CASES = {
 'connected host remote human admitted': r'''
 wallStarted();assert(providers.resolve(creation(RPS,RPAWN))==RPAWN)
 ''',
 'remote connection loss and bot excluded': r'''
 wallStarted();REMOTE.NetConnection=nil;assert(not providers.resolve(creation(RPS,RPAWN)))
 ''',
}

def run():
    rows=[]
    for host,cases in [(False,CASES),(True,HOST_CASES)]:
        for name,code in cases.items():
            try:
                lua=LuaRuntime(unpack_returned_tuples=True)
                lua.execute(WALL_SETUP+('\nhostSetup()' if host else '')+SETUP)
                lua.globals().M=lua.execute(SOURCE)
                lua.execute(code)
                rows.append(dict(name=name,passed=True))
            except Exception as error:
                rows.append(dict(name=name,passed=False,error=str(error)))
    report=dict(cases=rows,total=len(rows),passed=sum(row['passed'] for row in rows))
    print(json.dumps(report,indent=2))
    return int(report['total']!=report['passed'])

if __name__=='__main__':raise SystemExit(run())
