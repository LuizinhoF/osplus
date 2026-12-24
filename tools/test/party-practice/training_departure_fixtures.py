"""Actual coordinator character PRE boundary with the actual controls adapter."""
import ast
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
CONTROLS=ROOT/'mod/OmegaStrikersExplorer/scripts/local_practice_controls.lua'
PARTY=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice.lua'
source=PARTY.read_text(encoding='utf-8-sig')
def constant(filename,name):
    tree=ast.parse(Path(__file__).with_name(filename).read_text(encoding='utf-8-sig'))
    node=next(n for n in tree.body if isinstance(n,ast.Assign)
              and any(isinstance(t,ast.Name)and t.id==name for t in n.targets))
    value=node.value
    return ast.literal_eval(value.right if isinstance(value,ast.BinOp)else value)
SETUP=constant('controls_fixtures.py','SETUP')+constant('training_retirement_fixtures.py','SETUP')+r'''
entry={stage='active',role='host'};LOGS={}
function valid(v)return v and v:IsValid()end
function class(v)return v and v.kind or 'none'end
function unwrap(v)return v end
function admitted()return WORLD end
function readyControlledPawn(pc)return valid(pc.Pawn)and pc.Pawn.ready and not pc.Pawn.dead end
function log(v)LOGS[#LOGS+1]=v end
M={}
function M.ensureControls()if not ADAPTER then ADAPTER=make()end;return ADAPTER end
'''
start=source.index('local function observeTrainingDeparture(')
end=source.index('function M.setupSnapshot()',start)
CHUNK=source[start:end]+'\nreturn observeTrainingDeparture'
CASES={
 'same_character_native_rpc_still_retires':"local _,h=training(1);DEPART(PC,CHARACTERS.Healer);assert(not EFFECTS[h]and #REMOVALS==1 and not entry.configurationFailed)",
 'different_character_native_rpc_retires':"local _,h=training(2);DEPART(PC,CHARACTERS.DrumOni);assert(not EFFECTS[h]and #REMOVALS==1)",
 'connected_guest_native_request_retires_its_own_effect_only':"local _,a=training(1);local _,b=training(2,RPS);DEPART(REMOTE,CHARACTERS.DrumOni);assert(EFFECTS[a]and not EFFECTS[b]and #REMOVALS==1)",
 'same_character_connected_guest_native_request_retires':"local _,h=training(3,RPS);DEPART(REMOTE,CHARACTERS.Healer);assert(not EFFECTS[h]and #REMOVALS==1)",
 'disconnected_guest_request_never_retires':"training(2,RPS);WORLD.NetDriver.ClientConnections=array({});DEPART(REMOTE,CHARACTERS.DrumOni);assert(#REMOVALS==0 and entry.configurationFailed)",
 'guest_runtime_never_mutates':"training(1);entry.role='guest';DEPART(PC,CHARACTERS.DrumOni);assert(#REMOVALS==0 and not ADAPTER)",
 'official_mode_or_inactive_entry_never_mutates':"training(1);entry=nil;DEPART(PC,CHARACTERS.DrumOni);entry={stage='leaving',role='host'};DEPART(PC,CHARACTERS.DrumOni);assert(#REMOVALS==0 and not ADAPTER)",
 'travel_defers_to_destination_manager':"training(1);assignedTravel={};DEPART(PC,CHARACTERS.DrumOni);assert(#REMOVALS==0 and not ADAPTER)",
 'wrong_world_controller_ignored':"training(1);PC.world=object('other','World');DEPART(PC,CHARACTERS.DrumOni);assert(#REMOVALS==0 and not ADAPTER)",
 'native_unready_pawn_ignored':"training(1);PAWN.ready=false;DEPART(PC,CHARACTERS.DrumOni);assert(#REMOVALS==0 and not ADAPTER)",
 'invalid_requested_asset_is_inert':"training(1);DEPART(PC,object('wrong','PMSkinData'));assert(#REMOVALS==0 and not ADAPTER)",
 'non_authoritative_controller_is_inert':"training(1);PC.authority=false;DEPART(PC,CHARACTERS.DrumOni);assert(#REMOVALS==0 and not ADAPTER)",
 'failed_cleanup_latches_coordinator_before_later_calls':"training(1);NOOP_REMOVE=true;DEPART(PC,CHARACTERS.DrumOni);assert(entry.configurationFailed and #REMOVALS==1 and #LOGS==1);NOOP_REMOVE=false;DEPART(PC,CHARACTERS.DrumOni);assert(#REMOVALS==1)",
 'departure_during_other_bot_selection_still_validates_owner':"ADAPTER=make();ADAPTER:chooseBotCharacter(row(ADAPTER).token,'DrumOni');local _,h=training(1);DEPART(PC,CHARACTERS.Healer);assert(not EFFECTS[h]and ADAPTER.pending and not entry.configurationFailed)",
}
results=[]
for name,body in CASES.items():
    lua=LuaRuntime(unpack_returned_tuples=True)
    try:
        lua.execute(SETUP);lua.globals().MODULE=lua.execute(CONTROLS.read_text(encoding='utf-8-sig'))
        lua.globals().DEPART=lua.execute(CHUNK);lua.execute(body)
        results.append({'name':name,'passed':True})
    except Exception as exc:results.append({'name':name,'passed':False,'error':str(exc)})
# This executable function must remain in the existing native PRE hook.
hook=source[source.index('"/Script/Prometheus.PMPlayerControllerGame:PracticeModeRequestChosenCharacter_Server"',
                         source.index('function M.init(')):]
results.append({'name':'existing_pre_hook_calls_retirement_before_other_teardown',
                'passed':hook.index('observeTrainingDeparture(controllerValue,requestedValue)')<hook.index('lunaMovement.departure(controllerValue,requestedValue)')})
receipt={'sources':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()for p in [CONTROLS,PARTY]},
         'passed':sum(r['passed']for r in results),'total':len(results),'cases':results}
print(json.dumps(receipt,indent=2))
raise SystemExit(0 if receipt['passed']==receipt['total']else 1)
