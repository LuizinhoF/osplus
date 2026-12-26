"""Actual Practice initialization, input mailbox and persistent pump closures.

Models callback/thread ordering, not UE4SS's VM or native gameplay. In particular,
these fixtures establish that recurring/input paths do not transfer callbacks
onto UE4SS's hook stack; they do not prove the remaining Lua heartbeat thread safe.
"""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / ".codex-work/re-python"))
from lupa.lua54 import LuaRuntime

PATH = ROOT / "mod/OmegaStrikersExplorer/scripts/party_practice.lua"
SOURCE = PATH.read_text(encoding="utf-8-sig")
QUEUE_SOURCE = PATH.with_name("party_practice_queue.lua").read_text(encoding="utf-8-sig")
CODE = (SOURCE[SOURCE.index("local function emitContext()"):SOURCE.index("local function writeContext()")]
        + SOURCE[SOURCE.index("function M.init(ui)"):])
SETUP = r'''
THREAD='init';COUNTS={};EVENTS={};KEYS={};HOOKS={};TIMERS={};ASYNC={};FILES={}
state={revision=1,stage='active',requested=false};entry={stage='active',role='host'}
savedSetup={};initialized=false;assignedTravel=false;expectedJoin=false;helperLaunched=true
lunaMovement={install=function()end}
function stopAbilitySlots()engine('abilityStop')end
function stopAssetPreparation()engine('assetsStop')end
function progressKazanCooldownCleanup()end
ModifierKey={CONTROL=1,SHIFT=2};DATA='practice';NOW=100;os.time=function()return NOW end
cachedContext='version=1\nheartbeat=90\ncomplete=1\n';contextUntil=110
function count(name)COUNTS[name]=(COUNTS[name] or 0)+1;EVENTS[#EVENTS+1]=name end
function engine(name)assert(THREAD=='game','engine call on '..THREAD..': '..name);count(name)end
WORLD={};PC={address=7};function PC:GetAddress()engine('address');return self.address end
function valid(value)engine('valid');return value~=nil end
function unwrap(value)engine('unwrap');return value end
function context()engine('context');return WORLD,PC end
function admitted()engine('admitted');return WORLD,PC,{},{} end
function restoreHandoffSelections()engine('restoreHandoff')end
function disarm(reason)engine('disarm');if DISARM_ERROR then error('disarm-fault')end end
function log(value)EVENTS[#EVENTS+1]=value end
function progressLoadingPresentation()engine('loading')end
function tick()engine('tick');if TICK_ACTION then TICK_ACTION()end;if TICK_ERROR then error('tick-fault')end end
M={diagnostics=true,start=function()engine('start')end,swapTeam=function()engine('team')end,
 progressSetup=function()engine('setup')end,progressBotTransition=function()engine('transition');if FINISH then entry.botSpawn=nil end end,restoreAwakenings=function()engine('restore')end,
 snapshot=function(detailed)engine('snapshot');assert(detailed);if SNAPSHOT_ACTION then SNAPSHOT_ACTION()end end,
 exit=function()engine('exit');if EXIT_ERROR then error('exit-fault')end end}
UI={takeIntent=function()local w=WAKE;WAKE=false;return w end,init=function()count('uiInit')end,tick=function()engine('uiTick')end,
 readQueueMode=function()error('unexpected queue scan')end,
 inputBlocked=function()engine('inputBlocked');return BLOCKED end}
function RegisterKeyBind(key,mods,fn)
 assert(THREAD=='init');if type(mods)=='function' then fn=mods;mods={}end
 local name=tostring(key)..':'..table.concat(mods,',');KEYS[name]=fn;count('keyRegistered')
end
function RegisterHook(path,pre,post)assert(THREAD=='init');HOOKS[path]={pre=pre,post=post};count('hookRegistered')end
function LoopAsync(delay,fn)assert(THREAD=='init' and delay==500);ASYNC[#ASYNC+1]=fn;count('asyncRegistered')end
function LoopInGameThreadWithDelay(delay,fn)assert(THREAD=='init' and delay==30);TIMERS[#TIMERS+1]=fn;count('timerRegistered')end
function ExecuteInGameThread()error('dynamic cross-stack dispatch forbidden')end
function ExecuteWithDelay()error('dynamic async timer forbidden')end
function io.open(path,mode)
 assert(THREAD=='async' and mode=='w' and path=='practice/context.txt')
 count('fileOpen');if FILE_FAIL then return nil end
 return {write=function(_,value)FILES[#FILES+1]=value end,close=function()count('fileClose')end}
end
function key(code,mods)THREAD='input';KEYS[tostring(code)..':'..(mods or '')]();THREAD='init'end
CLOCK=0;os.clock=function()return CLOCK end
function pulse(dt)CLOCK=CLOCK+(dt or .51);THREAD='game';TIMERS[1]();THREAD='init'end
function lease()THREAD='async';assert(ASYNC[1]()==false);THREAD='init'end
function hook(name)THREAD='game';HOOKS['/Script/Prometheus.'..name].pre(PC);THREAD='init'end
function menuChanged(name)
 THREAD='game'
 HOOKS['/Script/OdyUI.OdyUIRouter:OnMenuDisplayStateChanged'].post(nil,
  {GetFullName=function()return name..' TestMenu'end},nil,2)
 THREAD='init'
end
function up(fn,wanted)
 for i=1,100 do local name,value=debug.getupvalue(fn,i);if not name then break end;if name==wanted then return value end end
 error('missing upvalue '..wanted)
end
function mailbox()
 local drain=up(TIMERS[1],'drainActions');return up(drain,'pendingActions'),up(drain,'pendingOrder')
end
function pending()local _,order=mailbox();return #order end
function enqueue(kind)up(KEYS['117:'],'defer')(kind)end
function timingSetup()
 entry.world=41;CLOCK=0;os.clock=function()return CLOCK end
 tick=function()engine('tick');CLOCK=CLOCK+0.004 end
 UI.tick=function()engine('uiTick');CLOCK=CLOCK+0.002 end
 progressLoadingPresentation=function()engine('loading');CLOCK=CLOCK+0.001 end
end
function reports(trigger)
 local result={};for _,line in ipairs(EVENTS)do if line:find('PERF trigger='..trigger,1,true)then result[#result+1]=line end end;return result
end
'''

CASES = {
    "opening bot action leaves the pending pane refresh for the next fast tick": """
       pulse();savedSetup.runtime={retrying=true}
       function M.progressRetry()savedSetup.runtime.retrying=false;WAKE=true;return true end
       pulse(.03);assert(WAKE and COUNTS.uiTick==1)
       pulse(.03);assert(not WAKE and COUNTS.uiTick==2 and COUNTS.tick==1)
    """,
    "Home menu events wake one lobby pass and restart idle cadence": """
        entry=nil;state.stage='home';pulse()
        menuChanged('WBP_HomeHub_PC_C');menuChanged('WBP_GameModeSelectModal_C')
        assert(COUNTS.tick==1 and pending()==0)
        pulse(.03);assert(COUNTS.tick==2 and COUNTS.uiTick==2 and not COUNTS.start)
        local n=#EVENTS;for i=1,16 do pulse(.03)end
        assert(#EVENTS==n);pulse(.03);assert(COUNTS.tick==3)
    """,
    "unrelated menus leave the lobby idle": "entry=nil;state.stage='home';pulse();menuChanged('Other_C');pulse(.03);assert(COUNTS.tick==1 and COUNTS.uiTick==1)",
    "active Practice does not consume a Home wake": "pulse();menuChanged('WBP_GameModeSelectModal_C');pulse(.03);assert(COUNTS.tick==1 and COUNTS.uiTick==1 and queue.takeHomeIntent() and not queue.takeHomeIntent())",
    "automatic Retry progresses between maintenance passes without new clicks": """
       pulse()
       savedSetup.runtime={retrying=true}
       function M.progressRetry()engine('retryPass');if COUNTS.retryPass==2 then savedSetup.runtime.retrying=false end end
       pulse(.03);pulse(.03);pulse(.03)
       assert(COUNTS.retryPass==2 and COUNTS.uiTick==1 and COUNTS.tick==1)
    """,
    "idle fast passes do not touch engine, repeat network or scan UI": "pulse();local n=#EVENTS;for i=1,16 do pulse(.03)end;assert(#EVENTS==n);pulse(.03);assert(COUNTS.tick==2 and COUNTS.uiTick==2)",
    "button notification wakes only the UI once": "pulse();WAKE=true;pulse(.03);pulse(.03);assert(COUNTS.tick==1 and COUNTS.uiTick==2 and COUNTS.setup==1 and not WAKE)",
    "maintenance consumes a concurrent intent once": "pulse();WAKE=true;pulse();pulse(.03);assert(COUNTS.uiTick==2 and not WAKE)",
    "in-flight spawn advances without waking every system": "pulse();entry.botSpawn={};pulse(.11);pulse(.03);assert(COUNTS.transition==1 and COUNTS.uiTick==1);FINISH=true;pulse(.08);pulse(.11);assert(COUNTS.transition==2 and COUNTS.uiTick==2 and COUNTS.setup==1 and COUNTS.loading==1)",
    "no intermediate UI or bot mutation during native handoff": "pulse();WAKE=true;entry.botSpawn={};assignedTravel=true;pulse(.12);assignedTravel=false;entry.menuExitRequested=true;pulse(.12);assert(not COUNTS.transition and COUNTS.uiTick==1)",
    "a queued game action wins over fast widget work": "pulse();WAKE=true;key(117);pulse(.05);assert(COUNTS.uiTick==1 and pending()==1);pulse();assert(COUNTS.uiTick==2 and COUNTS.snapshot==1 and not WAKE)",
    "recover a failed intermediate transition through normal maintenance": "pulse();entry.botSelection={};M.progressBotTransition=function()error('invalid world')end;pulse(.13);pulse(.03);assert(COUNTS.tick==2 and COUNTS.uiTick==2 and not COUNTS.disarm)",

    "one fixed engine timer and one file-only lease": "assert(#TIMERS==1 and #ASYNC==1 and COUNTS.timerRegistered==1 and COUNTS.asyncRegistered==1)",
    "retired F7 cannot enqueue a start": "assert(not KEYS['118:'] and not pcall(enqueue,'start') and pending()==0);pulse();assert(not COUNTS.start)",
    "key input performs no engine work until pump": "key(117);key(122,'1,2');key(121,'1');assert(not COUNTS.context and not COUNTS.snapshot);pulse();assert(COUNTS.snapshot==1 and COUNTS.restore==1 and COUNTS.team==1)",
    "all key bindings retain their operations": "key(122,'1,2');pulse();assert(not KEYS['122:1'] and COUNTS.restore==1)",
    "blocked game coalesces repeated input": "for i=1,20000 do key(117);key(121,'1');key(122,'1,2')end;assert(pending()==3);pulse();assert(COUNTS.snapshot==1 and COUNTS.team==1 and not KEYS['122:1'] and COUNTS.restore==1 and pending()==0)",
    "mailbox has five fixed slots and scalar receipts": "for i=1,100 do for _,kind in ipairs({'snapshot','team','restore','native_join','native_exit'})do enqueue(kind)end end;local slots,order=mailbox();assert(#order==5);for kind,revision in pairs(slots)do assert(type(kind)=='string' and type(revision)=='number')end",
    "unknown mailbox action cannot grow it": "local ok=pcall(function()enqueue('arbitrary')end);assert(not ok and pending()==0)",
    "input FIFO order preserved across distinct actions": "key(121,'1');key(117);key(122,'1,2');pulse();local seen={};for _,e in ipairs(EVENTS)do if e=='team' or e=='snapshot' or e=='restore' then seen[#seen+1]=e end end;assert(table.concat(seen,',')=='team,snapshot,restore')",
    "revision change discards stale input": "key(117);key(121,'1');state.revision=2;pulse();assert(not COUNTS.snapshot and not COUNTS.team and pending()==0)",
    "fresh input replaces stale coalesced receipt": "key(117);state.revision=2;key(117);assert(pending()==1);pulse();assert(COUNTS.snapshot==1)",
    "action invalidating revision drops rest of old batch": "SNAPSHOT_ACTION=function()state.revision=2 end;key(117);key(121,'1');pulse();assert(COUNTS.snapshot==1 and not COUNTS.team)",
    "request produced by action waits until next pass": "SNAPSHOT_ACTION=function()enqueue('team')end;key(117);pulse();assert(COUNTS.snapshot==1 and not COUNTS.team and pending()==1);pulse();assert(COUNTS.team==1)",
    "request produced by tick waits until next pass": "TICK_ACTION=function()enqueue('snapshot')end;pulse();assert(not COUNTS.snapshot and pending()==1);TICK_ACTION=nil;pulse();assert(COUNTS.snapshot==1)",
    "failed input cannot stop later input or recurring pass": "SNAPSHOT_ACTION=function()error('snapshot-fault')end;key(117);key(121,'1');pulse();assert(COUNTS.team==1 and COUNTS.tick==1 and pending()==0);pulse();assert(COUNTS.tick==2)",
    "failed pump is handled and next pass recovers": "TICK_ERROR=true;pulse();assert(COUNTS.disarm==1 and not COUNTS.uiTick);TICK_ERROR=false;pulse();assert(COUNTS.tick==2 and COUNTS.uiTick==1 and COUNTS.loading==1)",
    "blocked shortcut is consumed without game action": "BLOCKED=true;key(121,'1');key(122,'1,2');pulse();assert(COUNTS.inputBlocked==2 and not COUNTS.team and not COUNTS.cycle and not COUNTS.restore and pending()==0)",
    "native join latches before deferred engine cleanup": "hook('PMMultiplayerSubsystem:JoinServerByUrl');assert(assignedTravel and entry.nativeJoinObserved and not COUNTS.restoreHandoff and pending()==1);pulse();assert(COUNTS.restoreHandoff==1 and COUNTS.disarm==1)",
    "native join epoch invalidation suppresses cleanup": "hook('PMMultiplayerSubsystem:JoinServerByUrl');state.revision=2;pulse();assert(not COUNTS.restoreHandoff and not COUNTS.disarm)",
    "native join cancellation suppresses cleanup": "hook('PMMultiplayerSubsystem:JoinServerByUrl');assignedTravel=false;pulse();assert(not COUNTS.restoreHandoff and not COUNTS.disarm)",
    "expected Practice join does not enter mailbox": "expectedJoin=true;hook('PMMultiplayerSubsystem:JoinServerByUrl');assert(not assignedTravel and pending()==0)",
    "native exit marks once and defers actual exit": "hook('PMPlayerControllerGame:EndGame_Server');hook('PMPlayerControllerGame:EndGame_Server');assert(entry.menuExitRequested and not COUNTS.exit and pending()==1);pulse();assert(COUNTS.exit==1)",
    "native exit stale revision cannot exit new session": "hook('PMPlayerControllerGame:EndGame_Server');state.revision=2;pulse();assert(not COUNTS.exit)",
    "native exit lost receipt cannot exit session": "hook('PMPlayerControllerGame:EndGame_Server');entry.menuExitRequested=nil;pulse();assert(not COUNTS.exit)",
    "native exit error is contained": "EXIT_ERROR=true;hook('PMPlayerControllerGame:EndGame_Server');pulse();assert(COUNTS.exit==1 and COUNTS.tick==1);pulse();assert(COUNTS.exit==1 and COUNTS.tick==2)",
    "file lease progresses while game pump blocked": "key(117);for i=1,5 do lease()end;assert(COUNTS.fileOpen==5 and COUNTS.fileClose==5 and not COUNTS.context and not COUNTS.tick and pending()==1);assert(FILES[1]:find('heartbeat=100',1,true))",
    "lease expiration is preserved": "NOW=111;lease();assert(not COUNTS.fileOpen);NOW=100;lease();assert(COUNTS.fileOpen==1)",
    "missing lease or file failure does not stop lease": "cachedContext=nil;lease();assert(not COUNTS.fileOpen);cachedContext='x';FILE_FAIL=true;lease();FILE_FAIL=false;lease();assert(COUNTS.fileOpen==2 and COUNTS.fileClose==1)",
    "recurring passes never register or enqueue callbacks": "for i=1,100 do lease();key(117);pulse()end;assert(COUNTS.timerRegistered==1 and COUNTS.asyncRegistered==1 and COUNTS.keyRegistered==3 and #TIMERS==1 and #ASYNC==1)",
    "missing persistent scheduler fails before registration": "initialized=false;LoopInGameThreadWithDelay=nil;local ok=pcall(function()M.init(UI)end);assert(not ok and COUNTS.keyRegistered==3 and COUNTS.timerRegistered==1)",
    "steady maintenance timing reports once without diagnostic work": "timingSetup();for i=1,59 do pulse()end;assert(#reports('steady')==0);pulse();for i=1,60 do pulse()end;local r=reports('steady');assert(#r==1 and r[1]:find('samples=60',1,true) and r[1]:find('coordinator_avg_ms=4.00 coordinator_max_ms=4.00',1,true) and r[1]:find('ui_avg_ms=2.00',1,true) and r[1]:find('loading_avg_ms=1.00',1,true) and r[1]:find('total_avg_ms=7.00 total_max_ms=7.00',1,true));assert(not COUNTS.snapshot and not COUNTS.fileOpen)",
    "F6 reports current timing but does not measure its diagnostic pass": "timingSetup();pulse();key(117);pulse();key(117);pulse();local r=reports('F6');assert(#r==2 and r[1]:find('samples=1',1,true) and r[2]:find('samples=1',1,true))",
    "travel and character preparation are excluded from timings": "timingSetup();entry.visualPending=true;pulse();entry.visualPending=nil;entry.characterSelection={};pulse();entry.characterSelection=nil;entry.mapSelection={};pulse();entry.mapSelection=nil;entry.stage='returning';pulse();entry.stage='active';pulse();key(117);pulse();local r=reports('F6');assert(#r==1 and r[1]:find('samples=1',1,true))",
    "timings never combine worlds or revisions": "timingSetup();pulse();entry.world=42;pulse();key(117);pulse();assert(reports('F6')[1]:find('samples=1',1,true));state.revision=2;key(117);pulse();assert(#reports('F6')==1);pulse();key(117);pulse();assert(reports('F6')[2]:find('samples=1',1,true))",
    "handoff raised during a pass excludes that pass": "timingSetup();tick=function()engine('tick');assignedTravel=true end;pulse();key(117);pulse();assert(#reports('F6')==0)",
    "network timing is a coordinator subset and never added to total": "timingSetup();tick=function()engine('tick');CLOCK=CLOCK+0.004;return 0.002 end;pulse();key(117);pulse();local r=reports('F6')[1];assert(r:find('network_avg_ms=2.00 network_max_ms=2.00',1,true) and r:find('coordinator_avg_ms=4.00',1,true) and r:find('total_avg_ms=7.00',1,true))",
}

results = []
for name, code in CASES.items():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.execute(SETUP)
    runtime.globals().queue = runtime.execute(QUEUE_SOURCE)
    runtime.execute(CODE)
    runtime.execute("M.init(UI)")
    try:
        runtime.execute(code)
        results.append({"case": name, "passed": True})
    except Exception as error:
        results.append({"case": name, "passed": False, "error": str(error)})

# Compile the complete module too, catching the Lua chunk's 200-local limit.
runtime = LuaRuntime(unpack_returned_tuples=True)
runtime.globals().source = SOURCE
runtime.execute("assert(load(source,'party_practice.lua'))")
failed = [result for result in results if not result["passed"]]
print(json.dumps({"source_sha256": hashlib.sha256(PATH.read_bytes()).hexdigest(),
                  "passed": len(results) - len(failed), "total": len(results),
                  "failures": failed}, indent=2))
if failed:
    raise SystemExit(1)
