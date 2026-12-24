"""Exercise the actual shared-marker accessor in both admitted effects modes."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE = ROOT / 'mod/OmegaStrikersExplorer/scripts/local_practice_effects.lua'
text = SOURCE.read_text(encoding='utf-8-sig')
body = text[text.index('function M.sharedMarkerHelper()'):text.index('\nfunction M.status()', text.index('function M.sharedMarkerHelper()'))]
SETUP = '''
M={};session={active=true,preserveReplicationHost=false,helperPath='/ExactHelper',helper=41}
WORLD={};HELPER={};CALLS={};FUNCTION_KIND='Function'
function StaticFindObject(path)assert(path=='/ExactHelper:OSPlus_SharedMarkerBegin');CALLS.lookup=(CALLS.lookup or 0)+1;return FUNCTION_KIND end
function class(value)return value end
function nativeValidity()CALLS.validity=(CALLS.validity or 0)+1;return VALIDATOR end
VALIDATOR=function()return true end
function admitted(s,v)
 assert(s==session and v==VALIDATOR);CALLS.admission=(CALLS.admission or 0)+1
 if REVOKED then error('admission revoked')end;return WORLD
end
function helperInWorld(s,w,v,address)
 assert(s==session and w==WORLD and v==VALIDATOR and address==41)
 CALLS.helper=(CALLS.helper or 0)+1;if WRONG_HELPER then error('helper identity changed')end;return HELPER
end
'''
CASES = {
    'solo mode returns its admitted exact helper': 'assert(M.sharedMarkerHelper()==HELPER and CALLS.admission==1 and CALLS.helper==1)',
    'replication-preserving host retains identical admission': 'session.preserveReplicationHost=true;assert(M.sharedMarkerHelper()==HELPER and CALLS.admission==1)',
    'no active session returns nil without engine work': 'session=nil;assert(M.sharedMarkerHelper()==nil and next(CALLS)==nil)',
    'stopped session returns nil without engine work': 'session.active=false;assert(M.sharedMarkerHelper()==nil and next(CALLS)==nil)',
    'older helper without typed API returns nil before borrowing': "FUNCTION_KIND='none';assert(M.sharedMarkerHelper()==nil and CALLS.lookup==1 and CALLS.admission==nil)",
    'foreign reflected object is not treated as marker function': "FUNCTION_KIND='Object';assert(M.sharedMarkerHelper()==nil and CALLS.admission==nil)",
    'solo admission failure does not leak a helper': 'REVOKED=true;assert(not pcall(M.sharedMarkerHelper));assert(CALLS.helper==nil)',
    'host admission failure does not leak a helper': 'session.preserveReplicationHost=true;REVOKED=true;assert(not pcall(M.sharedMarkerHelper));assert(CALLS.helper==nil)',
    'helper identity errors still fail closed': 'WRONG_HELPER=true;assert(not pcall(M.sharedMarkerHelper))',
    'each synchronous borrow revalidates current admission and identity': 'assert(M.sharedMarkerHelper()==HELPER);assert(M.sharedMarkerHelper()==HELPER);assert(CALLS.admission==2 and CALLS.helper==2)',
}
rows=[]
for name,code in CASES.items():
    lua=LuaRuntime(unpack_returned_tuples=True)
    try:
        lua.execute(SETUP+body)
        lua.execute(code)
        rows.append({'name':name,'passed':True})
    except Exception as err: rows.append({'name':name,'passed':False,'error':str(err)})
receipt={'source':str(SOURCE),'source_sha256_raw':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
         'passed':sum(row['passed'] for row in rows),'total':len(rows),'cases':rows,
         'limits':'Actual accessor with admission/engine doubles; rendered warning acceptance remains separate.'}
output=ROOT/'.codex-work/practice-20260927/terrain-r32/arena-audit/shared-marker-access-fixtures.json'
output.write_text(json.dumps(receipt,indent=2))
print(json.dumps(receipt,indent=2))
raise SystemExit(0 if receipt['passed']==receipt['total'] else 1)
