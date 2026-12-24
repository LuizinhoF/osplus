"""Actual session handoff closures with inert engine/transport doubles.

Checks ordering and recovery around official matchmaking while an independently
running Practice world exists. Does not emulate native server admission.
"""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / ".codex-work/re-python"))
from lupa.lua54 import LuaRuntime

SOURCE = (ROOT / "mod/OmegaStrikersExplorer/scripts/party_practice.lua").read_text(encoding="utf-8-sig")


def between(start, end):
    offset = SOURCE.index(start)
    return SOURCE[offset:SOURCE.index(end, offset)]


CODE = (between("local function restorePracticeSelections(world, allowPendingBootstrap)", "function M.start()")
        + between("local function prepareQueueHandoff()", "function M.init(ui)")
        + between("    local function shortcut(fn)", "    if M.diagnostics==true then")
        + between('    RegisterHook("/Script/Prometheus.PMMultiplayerSubsystem:JoinServerByUrl"',
                  '    RegisterHook("/Script/Prometheus.PMPlayerControllerGame:PracticeModeResetAll_Server"')
        + "\nreturn {tick=tick,prepare=prepareQueueHandoff,exit=returnHomeIfOwned,restore=restorePracticeSelections,pending=function()return #pendingOrder end,drain=drainActions}")
SETUP = r'''
M={};NOW=100;os.time=function()return NOW end
COUNTS={disarm=0,home=0,queueStop=0,networkStop=0,movementStop=0,write=0,release=0,restoreHold=0,restore=0,party=0,launch=0}
EVENTS={};OFFICIAL=3;UI_STATE=nil;SCHEDULED={}
function event(value)EVENTS[#EVENTS+1]=value end
function obj(name,address)
 local o={name=name,address=address or name,alive=true}
 function o:GetAddress()return self.address end
 function o:GetFullName()return self.name end
 function o:GetFName()return {ToString=function()return self.name end}end
 return o
end
WORLD=obj('GameMapPractice','practice-world');WORLD.NetDriver=obj('driver')
PC=obj('pc');PC.kind='PlayerController_Practice_C'
function PC:IsLocalController()return true end
function valid(v)return v and v.alive~=false end
function class(v)return v and v.kind or 'none' end
function context()return WORLD,PC end
function serviceState()return OFFICIAL,{} end
function practiceQueueState()return OFFICIAL==1 or OFFICIAL==2 end
GI=obj('gi');function gi()return GI end
UI_MODEL=obj('ui-model');UI_SUBSYSTEM=obj('ui-subsystem');UI_SUBSYSTEM.UIDataModel=UI_MODEL
UI_MODEL.MatchmakingData=obj('matchmaking-data')
function UI_MODEL.MatchmakingData:GetMatchmakingState()return UI_STATE or OFFICIAL end
function StaticFindObject(path)
 if path=='/Script/Prometheus.Default__PMGameplayStatics' then
  return {GoToMainMenu=function()COUNTS.home=COUNTS.home+1;WORLD.name='MainMenuMap';WORLD.NetDriver=nil end}
 end
 if path=='/Script/Prometheus.Default__PMUISubsystemBase' then
  return {GetUISubsystem=function()return UI_SUBSYSTEM end,GetUIDataModel=function()return UI_MODEL end}
 end
 error('Unapproved native lookup '..path)
end
state={stage='active',requested=false,revision=1,port=7777,excluded='0'}
entry={stage='active',world='practice-world',pc='pc',role='host',gi='gi',deadline=190}
party={key='party',members={'a','b'},player='a',leader='a'}
ARENAS={GameMapPractice=true,GameMapOniVillage=true}
assignedTravel=false;helperLaunched=true;lastSession='session';lastStatusAt=100
queue={stop=function()COUNTS.queueStop=COUNTS.queueStop+1;event('queueStop')end,
 handingOff=function(revision)return revision==ASSIGNED_REVISION end}
network={stop=function()COUNTS.networkStop=COUNTS.networkStop+1;event('networkStop')end,tick=function()end}
parity={stop=function()event('parityStop');return true end}
function stopAbilitySlots()event('abilityStop')end
function stopAssetPreparation()assert(assignedTravel);event('assetsStop')end
function progressCharacterAssets()end
function stopMovement()COUNTS.movementStop=COUNTS.movementStop+1;assert(assignedTravel);event('movementStop')end
function releaseLoadingCover()COUNTS.release=COUNTS.release+1;event('release')end
function restoreLoadingHold()COUNTS.restoreHold=COUNTS.restoreHold+1;event('restoreHold')end
function writeContext()COUNTS.write=COUNTS.write+1;event('write:'..state.stage)end
function log(value)event(value)end
function restoreOniCoreCollision()end
function disarm(reason)
 COUNTS.disarm=COUNTS.disarm+1;event('disarm:'..reason)
 state.stage='stopped';state.requested=false;state.port=0;stoppedAt=NOW
 if entry then entry.stage='failed';entry.cancelDeadline=NOW+90 end
end
function restoreHome()
 COUNTS.restore=COUNTS.restore+1;entry=nil;event('restoreHome')
end
function returnHomeIfOwned()
 if entry and not assignedTravel then COUNTS.home=COUNTS.home+1;entry=nil;WORLD.name='MainMenuMap';WORLD.NetDriver=nil end
end
function readStatus()return {state=state.stage=='stopped' and 'stopped' or 'host_ready',peer_count='1',local_port='7777'}end
function logTerminalStatus()end
function readParty()COUNTS.party=COUNTS.party+1;return {key='party',members={'a','b'},player='a',leader='a'}end
function launchHelper()COUNTS.launch=COUNTS.launch+1;helperLaunched=true end
function progressEntryCover()end
function progressFullMap()end
function progress()end
function admitted()return WORLD,PC,{},{}end
function refreshCamera()end
function repairOniCoreCollision()end
function beginTravel()error('stale Practice start')end
function path(o)return o and o.name end
function loadAsset(path)return obj(path)end
selections={{'ChosenFormatData','CurrentFormatData','practice-format'},
 {'ChosenMapData','CurrentMapData','practice-map'},
 {'ChosenOmegaModData','CurrentOmegaModData','practice-mod'},
 {'ChosenTerrainData','CurrentTerrainData','practice-terrain'}}
function seeded()
 entry.previous={};entry.selectionPaths={}
 for i,spec in ipairs(selections) do
  GI[spec[1]]=obj(spec[3]);entry.previous[i]={path='before-'..i,written=true};entry.selectionPaths[i]=spec[3]
 end
end
function RegisterHook(path,fn)assert(path=='/Script/Prometheus.PMMultiplayerSubsystem:JoinServerByUrl');NATIVE_JOIN=fn end
'''
CASES = {
    "official assignment seen only while reading the menu wins": "OFFICIAL=2;ASSIGNED_REVISION=1;P.tick();assert(assignedTravel and entry.stage=='handoff' and COUNTS.queueStop==1 and COUNTS.home==0)",
    "ordinary matchmaking at Home retires the idle helper only once": "entry=nil;state.stage='home';WORLD.name='MainMenuMap';WORLD.NetDriver=nil;P.tick();OFFICIAL=5;for i=1,50 do P.tick() end;assert(COUNTS.disarm==1 and COUNTS.home==0,'teardown repeated '..COUNTS.disarm..' times')",
    "official game after a pending Practice request retires exactly once": "entry=nil;state.stage='home';state.requested=true;P.tick();OFFICIAL=5;P.tick();P.tick();assert(COUNTS.disarm==1 and not state.requested)",
    "FoundMatch latches before cleanup and keeps native transport": "P.tick();assert(assignedTravel and entry.handoffPrepared and entry.stage=='handoff' and state.stage=='active' and COUNTS.disarm==0 and COUNTS.home==0 and COUNTS.write==1 and COUNTS.queueStop==1)",
    "repeated FoundMatch does not replay cosmetic teardown": "P.tick();P.tick();assert(COUNTS.queueStop==1 and COUNTS.movementStop==1 and COUNTS.disarm==0)",
    "StartingGame retains transport until native travel": "P.tick();OFFICIAL=4;P.tick();assert(state.stage=='active' and COUNTS.disarm==0 and COUNTS.home==0)",
    "official destination retires old transport without Home": "P.tick();WORLD=obj('GameMapCompetitive','official-world');WORLD.NetDriver=obj('official-driver');PC.kind='PlayerController_Game_C';OFFICIAL=5;P.tick();assert(state.stage=='stopped' and COUNTS.disarm==1 and COUNTS.home==0)",
    "native Home after handoff retires old entry": "P.tick();WORLD.name='MainMenuMap';WORLD.NetDriver=nil;P.tick();assert(entry==nil and state.stage=='stopped' and COUNTS.home==0)",
    "handoff precedes party-cache processing": "readParty=function()error('party cache changed during assignment')end;P.tick();assert(assignedTravel and COUNTS.disarm==0)",
    "manual stale exit cannot send Home after found": "P.tick();P.exit(WORLD,PC);assert(COUNTS.home==0)",
    "in-flight Practice map destination is not an official Join": "entry.mapSelection={level='GameMapOniVillage',driver='driver'};P.tick();WORLD=obj('GameMapOniVillage','oni-world');WORLD.NetDriver=obj('driver');P.tick();assert(COUNTS.disarm==0,'expected seamless Practice destination stopped transport before native assignment')",
    "abandoned found match at Idle recovers after stable status": "P.tick();OFFICIAL=1;NOW=130;P.tick();assert(COUNTS.home==0);NOW=132;P.tick();assert(COUNTS.home==1 and not assignedTravel,'Idle fallback leaves Practice frozen forever')",
    "found before local entry cancels the pending Practice request": "entry=nil;state.stage='home';state.requested=true;WORLD.name='MainMenuMap';WORLD.NetDriver=nil;P.tick();assert(not state.requested and state.stage=='stopped','pending home request survives handoff')",
    "origin Home does not retire a still-pending Practice connection": "WORLD.name='MainMenuMap';WORLD.NetDriver=nil;entry.originWorld=WORLD:GetAddress();entry.originPc=PC:GetAddress();entry.travelIssued=true;entry.arrived=false;entry.world=nil;entry.stage='travel';P.tick();assert(entry~=nil,'source Home was mistaken for a completed return while Practice Join remains pending')",
    "abandoned found match at Queued requests one Home and no new queue": "P.tick();OFFICIAL=2;P.tick();NOW=102;P.tick();assert(COUNTS.home==1 and not assignedTravel);P.tick();assert(COUNTS.home==1)",
    "native UI disagreement prevents premature recovery": "P.tick();OFFICIAL=1;UI_STATE=3;P.tick();NOW=105;P.tick();assert(COUNTS.home==0);UI_STATE=1;P.tick();NOW=107;P.tick();assert(COUNTS.home==1)",
    "renewed FoundMatch resets fallback stability": "P.tick();OFFICIAL=1;P.tick();NOW=101;OFFICIAL=3;P.tick();NOW=103;OFFICIAL=1;P.tick();assert(COUNTS.home==0);NOW=105;P.tick();assert(COUNTS.home==1)",
    "transient seamless world retains driver and transport": "entry.stage='map_travel';entry.mapSelection={level='GameMapOniVillage',driver='driver'};P.tick();WORLD=obj('TransientTransition','transition');WORLD.NetDriver=obj('driver');P.tick();assert(COUNTS.disarm==0 and entry.mapSelection.level=='GameMapOniVillage')",
    "seamless destination recovery uses the retained travel receipt": "entry.stage='map_travel';entry.mapSelection={level='GameMapOniVillage',driver='driver'};P.tick();WORLD=obj('GameMapOniVillage','oni-world');WORLD.NetDriver=obj('driver');OFFICIAL=2;P.tick();NOW=102;P.tick();assert(COUNTS.home==1)",
    "pending loopback recovery supersedes the source Home connection": "WORLD.name='MainMenuMap';WORLD.NetDriver=nil;entry.originWorld=WORLD:GetAddress();entry.originPc=PC:GetAddress();entry.travelIssued=true;entry.arrived=false;entry.world=nil;entry.stage='travel';P.tick();OFFICIAL=1;P.tick();NOW=102;P.tick();assert(COUNTS.home==1 and entry.homeRequested)",
    "active handoff restores only owned GI selections": "seeded();GI.ChosenMapData=obj('native-map');P.tick();assert(path(GI.ChosenFormatData)=='before-1' and path(GI.ChosenMapData)=='native-map' and path(GI.ChosenTerrainData)=='before-4');for _,saved in ipairs(entry.previous)do assert(not saved.written)end",
    "native-changed receipt cannot overwrite a later matching value": "seeded();GI.ChosenMapData=obj('native-map');P.tick();GI.ChosenMapData=obj('practice-map');P.restore(WORLD,true);assert(path(GI.ChosenMapData)=='practice-map')",
    "pending native bootstrap keeps its GI selectors until actual Join": "seeded();entry.stage='map_travel';entry.mapSelection={level='GameMapOniVillage',driver='driver'};P.tick();assert(path(GI.ChosenFormatData)=='practice-format');NATIVE_JOIN();assert(assignedTravel and entry.nativeJoinObserved and P.pending()==1);P.drain();assert(path(GI.ChosenFormatData)=='before-1' and state.stage=='stopped' and COUNTS.home==0)",
    "native Join blocks fallback before deferred cleanup": "P.tick();OFFICIAL=1;P.tick();NATIVE_JOIN();NOW=104;P.tick();assert(COUNTS.home==0);P.drain();assert(state.stage=='stopped' and COUNTS.home==0)",
    "native Join callback from an older revision cannot stop new Practice": "NATIVE_JOIN();state.revision=2;assignedTravel=false;P.drain();assert(COUNTS.disarm==0)",
    "expected guest loopback Join is not an official assignment": "expectedJoin=true;NATIVE_JOIN();assert(not assignedTravel and P.pending()==0 and not entry.nativeJoinObserved)",
    "another GameInstance is never restored": "seeded();GI.address='another-gi';P.tick();assert(path(GI.ChosenFormatData)=='practice-format' and entry.previous[1].written)",
    "nil original selector is restored as nil": "seeded();entry.previous[1].path=nil;P.tick();assert(GI.ChosenFormatData==nil and not entry.previous[1].written)",
}

results = []
for name, code in CASES.items():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.execute(SETUP)
    runtime.globals().P = runtime.execute(CODE)
    try:
        runtime.execute(code)
        results.append({"case": name, "passed": True})
    except Exception as error:
        results.append({"case": name, "passed": False, "error": str(error)})
failed = [item for item in results if not item["passed"]]
print(json.dumps({"passed": len(results)-len(failed), "total": len(results), "failures": failed}, indent=2))
if failed:
    raise SystemExit(1)
