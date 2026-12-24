"""Actual Lua class-ledger lifecycle; mocks cannot prove native GC/descriptor lifetime."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_class_lifetime.lua'
SOURCE = SOURCE_PATH.read_text(encoding='utf-8-sig')
SETUP = r'''
COUNTS={loads=0,reads=0,writes=0,current=0,instance=0}; VALUES={}; CLASSES={}; local serial=0
PATHS={
 '/Game/Mods/OSPlusDebugPracticeAssets/ModActor.ModActor_C',
 '/Game/Mods/OSPlusDebugPartyPracticeBridge/ModActor.ModActor_C',
 '/Game/Mods/OSPlusPartyPracticeEffects/ModActor.ModActor_C',
 '/Game/Mods/OSPlusPartyPracticeEffects/VisualScaleDriver.VisualScaleDriver_C',
 '/Game/Mods/OSPlusPartyPracticePresentation/ModActor.ModActor_C',
 '/Game/Mods/OSPlusPartyPracticeEnergy/ModActor.ModActor_C',
}
function object(path)
 serial=serial+1
 local o={path=path,address=serial,alive=true,world=WORLD,localPC=true,practice=true,authority=true}
 function o:GetFullName()return 'Object '..self.path end
 function o:GetAddress()return self.address end
 function o:GetWorld()return self.world end
 function o:IsAnyClass()return self.isClass==true end
 function o:IsLocalController()return self.localPC end
 function o:IsInPracticeGameMode()return self.practice end
 function o:HasAuthority()error('Retention must not require authority')end
 return o
end
WORLD=object('/World'); PC=object('/PC'); GI=object('/GI'); CURRENT_WORLD=WORLD; CURRENT_PC=PC
for _,path in ipairs(PATHS)do CLASSES[path]=object(path);CLASSES[path].isClass=true end
local refs=setmetatable({}, {__index=function(_,k)
 COUNTS.reads=COUNTS.reads+1
 if k=='GetArrayNum'then return function()return COUNT_OVERRIDE or #VALUES end end
 return VALUES[k]
end,__newindex=function(_,k,v)
 COUNTS.writes=COUNTS.writes+1
 assert(k==#VALUES+1,'Only indexed append is supported')
 if not DROP_WRITE then VALUES[k]=SUBSTITUTE or v end
 if ON_APPEND then ON_APPEND(k,v)end
end})
GI.ReferencedObjects=refs
DEPS={valid=function(o)return o~=nil and o.alive==true end,
 current=function()COUNTS.current=COUNTS.current+1;return CURRENT_WORLD,CURRENT_PC end,
 instance=function(w)COUNTS.instance=COUNTS.instance+1;return GI end,
 loadClass=function(path)
  COUNTS.loads=COUNTS.loads+1; assert(CLASSES[path],'Unexpected class '..path)
  if ON_LOAD then ON_LOAD(path,COUNTS.loads)end
  return CLASSES[path]
 end}
M=assert(load(SOURCE,'party_practice_class_lifetime.lua','t'))(); S=M.new(DEPS)
function includeBots()
 DEPS.botClass='/Game/Mods/OSPlusDebugPracticeBotRules/ModActor.ModActor_C'
 BOT_CLASS=object(DEPS.botClass);BOT_CLASS.isClass=true;CLASSES[DEPS.botClass]=BOT_CLASS
 S=M.new(DEPS)
end
function botClass()return S.prepareBotRules(WORLD,PC)end
function prepare()return S.prepare(WORLD,PC)end
function throws(fn,fragment)
 local ok,err=pcall(fn);assert(not ok,'Expected failure '..fragment)
 assert(tostring(err):find(fragment,1,true),tostring(err))
end
function retained()
 local s=S.status();assert(s.retained and s.count==6 and s.instance==GI.path)
 for _,path in ipairs(PATHS)do local n=0;for _,v in ipairs(VALUES)do if v==CLASSES[path]then n=n+1 end end;assert(n==1,path)end
end
function travel()
 WORLD=object('/NextWorld');PC=object('/NextPC');PC.world=WORLD;GI.world=WORLD
 CURRENT_WORLD=WORLD;CURRENT_PC=PC
end
'''

CASES = {
    'bot helper stays optional and is only prepared after shared admission': '''
      assert(not botClass());prepare();assert(not botClass());retained()
      includeBots();assert(not botClass());assert(COUNTS.loads==6 and #VALUES==6)
    ''',
    'guest to host adds only the bot class on next covered entry': '''
      includeBots();PC.authority=false;prepare();retained()
      function PC:HasAuthority()return self.authority end
      throws(botClass,'Only the Practice host');assert(COUNTS.loads==6)
      travel();function PC:HasAuthority()return true end
      assert(not prepare() and botClass());assert(S.status().count==7 and VALUES[7]==BOT_CLASS)
      travel();assert(not prepare() and not botClass())
      assert(COUNTS.loads==7 and COUNTS.writes==7 and #VALUES==7)
    ''',
    'missing bot class does not poison presentation or future preparation': '''
      includeBots();prepare();function PC:HasAuthority()return true end
      CLASSES[DEPS.botClass]=nil;throws(botClass,'Unexpected class');retained()
      CLASSES[DEPS.botClass]=BOT_CLASS;VALUES[7]=BOT_CLASS
      assert(botClass() and S.status().count==7 and COUNTS.writes==6)
    ''',
    'world switch during optional loading cannot append into a new world': '''
      includeBots();prepare();function PC:HasAuthority()return true end
      ON_LOAD=function()travel()end
      throws(botClass,'context changed');retained();assert(#VALUES==6)
    ''',
    'host pins precisely six UClasses in declaration order': '''
      assert(prepare());retained();assert(COUNTS.loads==6 and COUNTS.writes==6)
      for i,p in ipairs(PATHS)do assert(VALUES[i]==CLASSES[p])end
    ''',
    'local nonauthority guest pins the same six classes': '''
      PC.authority=false;assert(prepare());retained();assert(#VALUES==6)
    ''',
    'unrelated and invalid existing entries retain order without actor retention': '''
      local a=object('/Unrelated');local b=object('/Dead');b.alive=false
      VALUES={a,b,CLASSES[PATHS[3]]};prepare();retained()
      assert(VALUES[1]==a and VALUES[2]==b and VALUES[3]==CLASSES[PATHS[3]])
      assert(#VALUES==8 and COUNTS.writes==5)
    ''',
    'already retained ledger deduplicates without writes': '''
      for _,p in ipairs(PATHS)do VALUES[#VALUES+1]=CLASSES[p]end
      prepare();retained();assert(COUNTS.writes==0)
    ''',
    'userdata reference entries are unwrapped and deduplicated': '''
      VALUES={REFERENCE(CLASSES[PATHS[1]])};prepare()
      assert(#VALUES==6 and COUNTS.writes==5 and S.status().retained)
    ''',
    'raw UObject userdata throwing get still deduplicates': '''
      VALUES={RAW(CLASSES[PATHS[1]])};prepare()
      assert(#VALUES==6 and COUNTS.writes==5 and S.status().retained)
    ''',
    'same address with different class path is not a matching ledger entry': '''
      local o=object('/Different');o.address=CLASSES[PATHS[1]].address;VALUES={o}
      prepare();retained();assert(VALUES[1]==o and #VALUES==7)
    ''',
    'hundred steady preparations do no class loads or ledger accesses': '''
      prepare();local loads,reads,writes=COUNTS.loads,COUNTS.reads,COUNTS.writes
      for i=1,100 do assert(prepare()==false);assert(S.status().retained)end
      assert(COUNTS.loads==loads and COUNTS.reads==reads and COUNTS.writes==writes)
    ''',
    'new world and local controller reuse the same native GI ledger': '''
      prepare();local reads=COUNTS.reads;travel();assert(prepare()==false)
      retained();assert(COUNTS.loads==6 and COUNTS.writes==6 and COUNTS.reads==reads)
    ''',
    'status retains scalar metadata only': '''
      prepare();local receipt
      for i=1,10 do local n,v=debug.getupvalue(S.status,i);if n=='receipt'then receipt=v end end
      assert(type(receipt)=='table')
      for k,v in pairs(receipt)do
       assert(type(k)=='string');if k=='classes'then
        for path,address in pairs(v)do assert(type(path)=='string' and type(address)=='number')end
       else assert(type(v)=='string' or type(v)=='number')end
      end
    ''',
    'invalid initial context performs no load or writes': '''
      CURRENT_WORLD=nil;throws(prepare,'context changed');assert(COUNTS.loads==0 and COUNTS.writes==0)
    ''',
    'remote controller is rejected before class loading': '''
      PC.localPC=false;throws(prepare,'context changed');assert(COUNTS.loads==0)
    ''',
    'ordinary gameplay is rejected before class loading': '''
      PC.practice=false;throws(prepare,'context changed');assert(COUNTS.loads==0)
    ''',
    'same-name replacement world fails address identity': '''
      CURRENT_WORLD=object(WORLD.path);throws(prepare,'context changed');assert(COUNTS.loads==0)
    ''',
    'same-name replacement local controller fails address identity': '''
      CURRENT_PC=object(PC.path);throws(prepare,'context changed');assert(COUNTS.loads==0)
    ''',
    'controller world mismatch is rejected': '''
      PC.world=object('/Foreign');throws(prepare,'context changed');assert(COUNTS.loads==0)
    ''',
    'GameInstance world mismatch is rejected': '''
      GI.world=object('/Foreign');throws(prepare,'context changed');assert(COUNTS.loads==0)
    ''',
    'completed receipt rejects replacement GameInstance before ledger or load': '''
      prepare();local reads=COUNTS.reads;GI=object('/NewGI')
      throws(prepare,'GameInstance changed');assert(COUNTS.loads==6 and COUNTS.reads==reads)
    ''',
    'completed receipt still rejects revoked local context': '''
      prepare();PC.localPC=false;throws(prepare,'context changed');assert(COUNTS.loads==6)
    ''',
    'unavailable class fails without publishing receipt': '''
      CLASSES[PATHS[1]].alive=false;throws(prepare,'helper class unavailable')
      assert(not S.status().retained and #VALUES==0)
    ''',
    'non-UClass load is rejected': '''
      CLASSES[PATHS[1]].isClass=false;throws(prepare,'helper class unavailable');assert(#VALUES==0)
    ''',
    'foreign loaded class path is rejected': '''
      CLASSES[PATHS[1]].path='/Foreign';throws(prepare,'helper class unavailable');assert(#VALUES==0)
    ''',
    'context revoked during load fails before append': '''
      ON_LOAD=function()CURRENT_PC=nil end;throws(prepare,'context changed');assert(#VALUES==0)
    ''',
    'GameInstance replacement during load fails before append': '''
      ON_LOAD=function()GI=object('/Replacement')end
      throws(prepare,'owner changed during load');assert(#VALUES==0)
    ''',
    'context revoked by append keeps native reference but no receipt': '''
      ON_APPEND=function()PC.localPC=false end;throws(prepare,'context changed')
      assert(#VALUES==1 and not S.status().retained)
    ''',
    'GameInstance replacement during append fails with no receipt': '''
      ON_APPEND=function()GI=object('/Replacement')end
      throws(prepare,'owner changed during append');assert(#VALUES==1 and not S.status().retained)
    ''',
    'partial load failure retries only missing appends and preserves prefix': '''
      local sentinel=object('/Sentinel');VALUES={sentinel}
      ON_LOAD=function(_,i)if i==4 then error('load failure')end end
      throws(prepare,'load failure');assert(#VALUES==4 and not S.status().retained)
      ON_LOAD=nil;assert(prepare());retained();assert(VALUES[1]==sentinel and #VALUES==7)
      assert(COUNTS.writes==6)
    ''',
    'dropped append fails readback and releases busy latch for retry': '''
      DROP_WRITE=true;throws(prepare,'retention failed');assert(not S.status().retained)
      DROP_WRITE=false;prepare();retained()
    ''',
    'wrong appended object fails exact identity readback': '''
      SUBSTITUTE=object('/Wrong');throws(prepare,'retention failed');assert(not S.status().retained)
    ''',
    'nested load preparation is rejected before recursive loads': '''
      ON_LOAD=function()throws(prepare,'reentered')end;prepare();retained();assert(COUNTS.loads==6)
    ''',
    'nested append preparation cannot publish a premature receipt': '''
      ON_APPEND=function()assert(not S.status().retained);throws(prepare,'reentered')end
      prepare();retained();assert(COUNTS.writes==6)
    ''',
    'uncaught reentry fails safely and later retry deduplicates': '''
      ON_APPEND=function()prepare()end;throws(prepare,'reentered')
      assert(#VALUES==1 and not S.status().retained);ON_APPEND=nil;prepare();retained()
    ''',
}
for label, value in [('negative', '-1'), ('fractional', '1.5'), ('oversized', '4096'), ('nonnumeric', "'6'")]:
    CASES[f'{label} ledger count rejects before mutation'] = f"COUNT_OVERRIDE={value};throws(prepare,'unbounded');assert(COUNTS.writes==0)"


class Reference:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class Raw:
    def __init__(self, value):
        self.value = value
        self.alive = value['alive']

    def get(self):
        raise RuntimeError('Tried calling a member function but UObject nullptr')

    def GetAddress(self):
        return self.value['address']

    def GetFullName(self):
        return 'Object ' + self.value['path']


results = []
for name, body in CASES.items():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.globals().SOURCE = SOURCE
    runtime.globals().REFERENCE = Reference
    runtime.globals().RAW = Raw
    try:
        runtime.execute(SETUP)
        runtime.execute(body)
    except Exception as error:
        raise AssertionError(name) from error
    results.append({'name': name, 'passed': True})
print(json.dumps({'source': str(SOURCE_PATH.resolve()), 'source_sha256': hashlib.sha256(SOURCE_PATH.read_bytes()).hexdigest(),
                  'fixture_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  'passed': len(results), 'cases': results}, indent=2))
