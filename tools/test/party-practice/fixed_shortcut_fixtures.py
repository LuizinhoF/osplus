"""Actual fixed-key registration and deferred game-thread action block."""
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
SOURCE=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice.lua'
source=SOURCE.read_text(encoding='utf-8-sig')
start=source.index('    local function shortcut(fn)')
end=source.index('    RegisterHook("/Script/Prometheus.PMMultiplayerSubsystem:JoinServerByUrl"',start)
block=source[start:end]+'\nreturn {drain=drainActions,defer=defer}\n'
SETUP=r'''
state={revision=1};keys={};events={};capture={capturing=false,captureGeneration=0};blocked=false;checks=0
hotkeys={status=function()return capture end};world={};pc={}
function context()return world,pc end
practiceUI={inputBlocked=function(w,p)assert(w==world and p==pc);checks=checks+1;return blocked end}
local function emit(name)events[#events+1]=name end
M={diagnostics=true,snapshot=function()emit('snapshot')end,swapTeam=function()emit('team')end,restoreAwakenings=function()emit('restore');if reenter then ACTIONS.defer('restore')end end}
function log(s)end
ModifierKey={CONTROL=1,SHIFT=2}
function RegisterKeyBind(key,modifiers,fn)keys[key]=fn or modifiers end
function all()keys[0x75]();keys[0x7a]()end
'''
CASES={
 'public startup has no diagnostic binding':"assert(not keys[0x75] and not keys[0x76]);keys[0x7a]();ACTIONS.drain();assert(table.concat(events,',')=='restore')",
 'no fixed Practice entry binding or deferred launch remains':"assert(keys[0x76]==nil and not pcall(ACTIONS.defer,'start'));ACTIONS.drain();assert(#events==0 and checks==0)",
 'F6 and restore ignore keys during selector capture':"capture.capturing=true;all();ACTIONS.drain();assert(#events==0 and checks==0)",
 'F6 and restore dispatch once when capture and native UI are clear':"all();ACTIONS.drain();assert(table.concat(events,',')=='snapshot,restore' and checks==1)",
 'restore rechecks current native UI and typing ownership at execution':"keys[0x7a]();blocked=true;ACTIONS.drain();assert(#events==0 and checks==1)",
 'deferred restore is discarded if capture is now active':"keys[0x7a]();capture.capturing=true;capture.captureGeneration=1;ACTIONS.drain();assert(#events==0 and checks==0)",
 'capture begin and end between keypress and drain invalidates deferred mutations':"keys[0x7a]();capture.captureGeneration=2;ACTIONS.drain();assert(#events==0 and checks==0)",
 'nonmutating snapshot remains available after capture has ended':"keys[0x75]();capture.captureGeneration=2;ACTIONS.drain();assert(events[1]=='snapshot' and checks==0)",
 'session revision change rejects every queued diagnostic':"all();state.revision=2;ACTIONS.drain();assert(#events==0 and checks==0)",
 'repeat key callbacks coalesce until one fixed pump':"for i=1,10 do keys[0x7a]()end;ACTIONS.drain();assert(#events==1 and checks==1)",
 'empty pumps perform no status or world checks':"hotkeys.status=function()error('idle status lookup')end;for i=1,100 do ACTIONS.drain()end;assert(#events==0 and checks==0)",
 'requests raised by an executing action wait until next pump':"reenter=true;keys[0x7a]();ACTIONS.drain();assert(#events==1);reenter=false;ACTIONS.drain();assert(#events==2)",
 'legacy mode retains bounded executed UI guards without the hotkey module':"hotkeys=nil;all();ACTIONS.drain();assert(#events==2 and checks==1)",
}
results=[]
for name,code in CASES.items():
 lua=LuaRuntime(unpack_returned_tuples=True);lua.execute(SETUP)
 if name.startswith("public startup"):lua.execute("M.diagnostics=nil")
 lua.globals().ACTIONS=lua.execute(block)
 try:lua.execute(code);results.append({'name':name,'passed':True})
 except Exception as exc:results.append({'name':name,'passed':False,'error':str(exc)})
receipt={'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'passed':sum(r['passed']for r in results),'total':len(results),'cases':results}
print(json.dumps(receipt,indent=2));raise SystemExit(0 if receipt['passed']==receipt['total']else 1)
