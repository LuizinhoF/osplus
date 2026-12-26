"""Exercise the real Lua asset adapter and character-request ordering.

The helper's Configure/Start/Stop calls are mocked. These fixtures verify Lua
admission and lifecycle handling, not cooked host/guest authorization. The
authorer's TestPracticeAssetWarmup exercises that boundary on the saved Blueprint.
"""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

paths = {name: ROOT / ('mod/OmegaStrikersExplorer/scripts/' + name + '.lua')
         for name in ('local_practice_asset_warmup', 'party_practice')}
sources = {name: path.read_text(encoding='utf-8') for name, path in paths.items()}
# OSPlus_Configure below is a controllable adapter stub, not the cooked guard.
# Use the saved-Blueprint authorer test for native helper/controller role checks.
SETUP = r'''
NOW=10; CPU=1; serial=10; objects={}; spawns=0; starts=0; stops=0; resolves=0
os.time=function()return NOW end; os.clock=function()return CPU end
CLASS='/Game/Mods/OSPlusDebugPracticeAssets/ModActor.ModActor_C'
function object(p,kind)
 serial=serial+1
 local o={p=p,address=serial,alive=true,kind=kind}
 function o:IsValid()return self.alive end
 function o:GetAddress()return self.address end
 function o:GetFullName()return 'Object '..self.p end
 function o:GetWorld()return self.world end
 function o:GetOwner()return self.owner end
 function o:GetClass()return objects[CLASS] end
 function o:IsActorBeingDestroyed()return false end
 function o:IsLocalController()return self.localPC end
 function o:HasAuthority()return self.authority end
 function o:IsInPracticeGameMode()return self.practice end
 function o:K2_DestroyActor()self.alive=false end
 objects[p]=o; return o
end
WORLD=object('world'); PC=object('pc'); PC.world=WORLD; PC.localPC=true; PC.authority=true; PC.practice=true
VIEW=object('viewport');VIEW.world=WORLD
CHAR=object('character'); SKIN=object('skin'); object(CLASS)
CHAR.CharacterId='test';SKIN.CharacterId='test'
function CHAR:IsA(x)return x=='characterClass'end
function CHAR:GetCharacterId()return self.CharacterId end
function SKIN:IsA(x)return x=='skinClass'end
H={GetKismetSystemLibrary=function()return {}end,FindOrAddFName=function(x)return x end}
function H.GetGameViewportClient()return VIEW end
function H.GetGameplayStatics()return {
 GetPlayerController=function()return PC end,
 BeginDeferredActorSpawnFromClass=function(_,world,cls,t,mode,pc)
  spawns=spawns+1; ACTOR=object('helper'..spawns); ACTOR.world=world;ACTOR.owner=pc; ACTOR.bReplicates=false
  function ACTOR:OSPlus_Configure(list,epoch)
   self.Epoch=epoch; self.RequestedCount=#list; self.LoadedCount=0;self.Ready=false;self.Failed=false
   return CONFIGURE_OK~=false
  end
  function ACTOR:OSPlus_Start()starts=starts+1 end
  function ACTOR:OSPlus_Stop()stops=stops+1;if not STOP_NOOP then self.alive=false end end
  if CHANGE_AFTER_SPAWN then VIEW.world=object('next') end
  return ACTOR
 end,
 FinishSpawningActor=function()if CHANGE_AFTER_FINISH then VIEW.world=object('next')end end
}end
function StaticFindObject(p)
 if p=='/Script/Prometheus.PMCharacterData' then return 'characterClass' end
 if p=='/Script/Prometheus.PMSkinData' then return 'skinClass' end
 if p=='/Script/Engine.KismetSystemLibrary:IsValid' then return function(_,o)return o.alive end end
 return objects[p]
end
function require(p)
 if p=='UEHelpers' then return H end
 if p=='local_practice_asset_catalog' then return {resolve=function(c,s)
  resolves=resolves+1;assert(c=='character' and s=='skin');return {'/Game/A.A','/Game/B.B'}, {count=2}
 end} end
 error('unexpected require '..p)
end
function begin()REC=M.begin(WORLD,PC,CHAR,SKIN,100);return REC end
'''
cases = []
def case(name, code, setup=SETUP, source=None):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(setup)
    if source is None:
        lua.globals().M = lua.execute(sources['local_practice_asset_warmup'])
    else:
        lua.execute(source)
    lua.execute(code)
    cases.append({'name': name, 'passed': True})

case('begin creates one independent helper', 'begin(); assert(spawns==1 and starts==1 and resolves==1 and REC.count==2 and not REC.ready)')
case('mismatched skin cannot preload another character', "SKIN.CharacterId='other';assert(not pcall(begin));assert(spawns==0 and resolves==0)")
case('pending checks never repeat loading', 'begin(); for i=1,15 do assert(not M.poll(REC,WORLD,PC)) end;assert(spawns==1 and starts==1 and resolves==1)')
case('completion requires all assets and records time', 'begin(); ACTOR.Ready=true;ACTOR.LoadedCount=2;CPU=1.25;assert(M.poll(REC,WORLD,PC));assert(REC.seconds==.25)')
case('timeout cannot become success', 'begin();NOW=41;assert(not pcall(M.poll,REC,WORLD,PC));assert(not REC.ready)')
case('load failure identifies the path and skin', '''
begin();ACTOR.Failed=true;ACTOR.FailedPath='/Game/B.B'
local ok,err=pcall(M.poll,REC,WORLD,PC)
assert(not ok and err:find('/Game/B.B',1,true) and err:find('skin=skin',1,true) and not REC.ready)
''')
case('failed UE4SS FString reports the actual path instead of an address', '''
begin();ACTOR.Failed=true
ACTOR.FailedPath=setmetatable({ToString=function()return '/Game/B.B'end},
    {__tostring=function()return 'FString: 0000'end})
local ok,err=pcall(M.poll,REC,WORLD,PC)
assert(not ok and err:find('/Game/B.B',1,true) and not err:find('FString:',1,true) and not REC.ready)
''')
case('partial ready is rejected', 'begin();ACTOR.Ready=true;ACTOR.LoadedCount=1;assert(not pcall(M.poll,REC,WORLD,PC))')
case('reused path cannot impersonate helper', "begin();object(REC.actor);assert(not pcall(M.poll,REC,WORLD,PC))")
case('wrong world cannot advance', "begin();assert(not pcall(M.poll,REC,object('other'),PC))")
case('wrong owner cannot advance', "begin();ACTOR.owner=object('other');assert(not pcall(M.poll,REC,WORLD,PC))")
case('wrong epoch cannot advance', 'begin();ACTOR.Epoch=ACTOR.Epoch+1;assert(not pcall(M.poll,REC,WORLD,PC))')
case('stop destroys only owned helper once', 'begin();M.retire(REC,WORLD,PC);M.retire(REC,WORLD,PC);assert(stops==1 and REC.retired and not ACTOR.alive)')
case('travel retirement never touches departed object', "begin();M.retire(REC,object('next'),PC);assert(stops==0 and REC.retired)")
case('configuration failure destroys incomplete helper', 'CONFIGURE_OK=false;assert(not pcall(begin));assert(not ACTOR.alive and starts==0)')
case('no-op stop preserves cleanup receipt for retry', 'begin();STOP_NOOP=true;assert(not pcall(M.retire,REC,WORLD,PC));assert(not REC.retired);STOP_NOOP=false;M.retire(REC,WORLD,PC);assert(REC.retired and stops==2)')
case('already destroying helper retires without another call', 'begin();function ACTOR:IsActorBeingDestroyed()return true end;M.retire(REC,WORLD,PC);assert(REC.retired and stops==0)')
case('departed viewport rejects old live world', "begin();VIEW.world=object('next');assert(not pcall(M.poll,REC,WORLD,PC))")
case('travel during spawn never starts old helper', 'CHANGE_AFTER_SPAWN=true;assert(not pcall(begin));assert(starts==0 and not ACTOR.alive)')
case('travel during finish never starts old helper', 'CHANGE_AFTER_FINISH=true;assert(not pcall(begin));assert(starts==0 and not ACTOR.alive)')
for field in ('authority', 'practice', 'localPC'):
    case('reject ' + field, f'PC.{field}=false;assert(not pcall(begin));assert(spawns==0)')

COORD = r'''
NOW=10;os.time=function()return NOW end
M={};state={revision=100};entry={stage='active',role='host'};party={members={'self'}}
savedSetup={};SETUP_STATE={};SUSPENDS=0;GUEST_PAUSED=false
WORLD={};PC={Pawn={path='oldPawn'},PlayerState={ChosenCharacterData={path='old',id='old'}}}
ASSET={path='new',id='new'};SKIN={path='skin'};REQUESTS=0;BEGINS=0;POLLS=0;READY=false;PAWN_READY=true
function valid(x)return x~=nil end
function path(x)return x and x.path end
function text(x)return x end
function ASSET:GetCharacterId()return self.id end
function PC.PlayerState.ChosenCharacterData:GetCharacterId()return self.id end
function checkUIRevision(x)assert(x==state.revision)end
function localSelectionContext()assert(not entry.characterSelection);return WORLD,PC,nil,nil,PC.PlayerState end
function currentCatalog()return {}end
function log(x)end
function readyPawn()return PAWN_READY end
function loadAsset(x)assert(x=='new');return ASSET end
function presentationContext()return WORLD,PC end
function admitted()return WORLD,PC end
H={GetGameplayStatics=function()return {IsGamePaused=function(_,world)assert(world==WORLD);return GUEST_PAUSED end}end}
function setupRuntime()
 savedSetup.runtime={snapshot=function()return SETUP_STATE end,suspendEdit=function()
  assert(SETUP_STATE.waiting and not SETUP_STATE.busy and not SETUP_STATE.cleanupPending)
  SUSPENDS=SUSPENDS+1;SETUP_STATE.waiting=false;return true
 end}
end
function gi()return {GetDefaultSkinDataForCharacter=function()return SKIN end}end
parity={resolveSkin=function()return SKIN end}
assetWarmup={begin=function(w,p,c,s,token)
 BEGINS=BEGINS+1;assert(c==ASSET and s==SKIN and token==100)
 if BEGIN_FAIL then error('load rejected')end
 return {skin='skin',character='new',count=2,seconds=.3}
end,poll=function()POLLS=POLLS+1;return READY end}
function PC:PracticeModeRequestChosenCharacter_Server(asset)assert(asset==ASSET);REQUESTS=REQUESTS+1 end
function require(p)assert(p=='practice_catalog');return {resolveCharacter=function(id)assert(id=='new');return ASSET end}end
'''
coordinator = sources['party_practice']
cleanup = coordinator[coordinator.index('local function stopAssetPreparation('):coordinator.index('local function disarm(')]
gate_start = coordinator.index('    if assetWarmup and entry.role == "host" then', coordinator.index('local function progress(transport)'))
gate_end = coordinator.index('    if entry.role == "host" and gs.CurrentMatchPhase', gate_start)
gate = ('M=(function()\n' + sources['local_practice_asset_warmup'] + '\nend)()\n'
        'assetWarmup=M;state={revision=100};entry={role="host"}\n'
        'function context()return WORLD,PC end;function log(x)end\n'
        'PC.PlayerState={ChosenCharacterData=CHAR,ChosenSkinData=SKIN}\n'
        + cleanup + '\nSTOP=stopAssetPreparation\nfunction GATE(world,pc)\n'
        + coordinator[gate_start:gate_end] + '\nend\n')
case('failed stop keeps receipt until a new map starts fresh preparation', '''
GATE(WORLD,PC);local prior=entry.assets;local priorActor=ACTOR
STOP_NOOP=true;STOP();assert(entry.assets==prior and not prior.retired and stops==1)
WORLD=object('newWorld');VIEW.world=WORLD;PC.world=WORLD
GATE(WORLD,PC)
assert(prior.retired and entry.assets~=prior and entry.assets.world==WORLD.address)
assert(spawns==2 and starts==2 and stops==1 and priorActor.alive)
GATE(WORLD,PC);assert(spawns==2 and starts==2)
ACTOR.Ready=true;ACTOR.LoadedCount=2;GATE(WORLD,PC);assert(entry.assets.ready)
''', SETUP, gate)
case('entry cleanup retires both owned preparation scopes', '''
GATE(WORLD,PC);entry.pendingAssets=M.begin(WORLD,PC,CHAR,SKIN,100)
STOP();assert(entry.assets==nil and entry.pendingAssets==nil and stops==2)
STOP();assert(stops==2)
''', SETUP, gate)
case('guest entry does not create a preparation helper', 'entry.role="guest";GATE(WORLD,PC);assert(spawns==0 and entry.assets==nil)', SETUP, gate)
# Exercise the coordinator's actual setup guards; no-op stubs would hide the
# distinction between an editable host pause and blocked cleanup/guest pauses.
setup_guards = coordinator[coordinator.index('function M.setupHeld()'):coordinator.index('function M.finishSetupChange()')]
selection = setup_guards + coordinator[coordinator.index('function M.chooseCharacter('):coordinator.index('local function configureTeamRespawns(')]
selection += '\nPROGRESS=progressCharacterAssets\n'
for field, message in (('cleanupPending', 'Practice reset cleanup is pending'), ('busy', 'A Practice setup action is already running')):
    case('setup ' + field + ' blocks character preparation', f'''
setupRuntime();SETUP_STATE.{field}=true
local ok,err=pcall(M.chooseCharacter,'new',100)
assert(not ok and tostring(err):find('{message}',1,true))
assert(BEGINS==0 and REQUESTS==0 and SUSPENDS==0 and entry.characterSelection==nil)
''', COORD, selection)
case('bot removal blocks character preparation', '''
entry.botRemoval={};local ok,err=pcall(M.chooseCharacter,'new',100)
assert(not ok and tostring(err):find('A bot is being removed',1,true))
assert(BEGINS==0 and REQUESTS==0 and entry.characterSelection==nil)
''', COORD, selection)
case('guest replicated setup pause blocks native replacement', '''
entry.role='guest';GUEST_PAUSED=true
local ok,err=pcall(M.chooseCharacter,'new',100)
assert(not ok and tostring(err):find('The host must Start before you change character',1,true))
assert(BEGINS==0 and REQUESTS==0 and SUSPENDS==0 and entry.characterSelection==nil)
''', COORD, selection)
case('host setup pause suspends once before character preparation', '''
setupRuntime();SETUP_STATE.waiting=true
local begin=assetWarmup.begin
assetWarmup.begin=function(...)
 assert(SUSPENDS==1 and not SETUP_STATE.waiting and savedSetup.resumeAfterChange==true)
 return begin(...)
end
M.chooseCharacter('new',100)
assert(BEGINS==1 and REQUESTS==0 and entry.characterSelection.preparingAssets)
READY=true;PROGRESS(WORLD,PC);assert(REQUESTS==1 and SUSPENDS==1)
''', COORD, selection)
case('no native replacement before assets complete', "local r=M.chooseCharacter('new',100);assert(r.timeoutSeconds==45 and BEGINS==1 and REQUESTS==0);PROGRESS(WORLD,PC);assert(REQUESTS==0)", COORD, selection)
case('native request issued once after completion', "M.chooseCharacter('new',100);READY=true;PROGRESS(WORLD,PC);PROGRESS(WORLD,PC);assert(REQUESTS==1 and POLLS==1 and not entry.characterSelection.preparingAssets)", COORD, selection)
case('preflight failure leaves selection unlocked', "BEGIN_FAIL=true;assert(not pcall(M.chooseCharacter,'new',100));assert(entry.characterSelection==nil and REQUESTS==0)", COORD, selection)
case('handoff blocks prepared request', "M.chooseCharacter('new',100);READY=true;assignedTravel=true;assert(not pcall(PROGRESS,WORLD,PC));assert(REQUESTS==0)", COORD, selection)
case('death during loading waits for native readiness', "M.chooseCharacter('new',100);READY=true;PAWN_READY=false;PROGRESS(WORLD,PC);assert(REQUESTS==0);PAWN_READY=true;PROGRESS(WORLD,PC);assert(REQUESTS==1)", COORD, selection)
case('guest keeps native client loading', "entry.role='guest';M.chooseCharacter('new',100);assert(BEGINS==0 and REQUESTS==1)", COORD, selection)
case('legacy bundle keeps original selection behavior', "assetWarmup=nil;M.chooseCharacter('new',100);assert(BEGINS==0 and REQUESTS==1)", COORD, selection)
case('completed request adds no steady-state native work', "M.chooseCharacter('new',100);READY=true;PROGRESS(WORLD,PC);local n=POLLS;entry.characterSelection=nil;for i=1,100 do PROGRESS(WORLD,PC)end;assert(POLLS==n and REQUESTS==1)", COORD, selection)

print(json.dumps({'passed': len(cases), 'total': len(cases), 'cases': cases,
                  'sources_sha256': {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths.values()}}, indent=2))
