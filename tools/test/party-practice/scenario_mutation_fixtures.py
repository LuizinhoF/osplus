"""Exercise real coordinator entry points while editing a paused Practice scene.

The pause permits current-scene edits; ownership, session and async readiness
gates still apply. This fixture does not claim native multiplayer replication.
"""
from pathlib import Path
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice.lua'
SOURCE = PATH.read_text(encoding='utf-8-sig')
LuaRuntime().compile(SOURCE, name=str(PATH))

def function(name, local=False):
    pattern = r'^' + ('local ' if local else '') + r'function ' + re.escape(name) + r'\('
    begin = re.search(pattern, SOURCE, re.M).start()
    end = re.search(r'^(?:local )?function ', SOURCE[begin + 1:], re.M)
    return SOURCE[begin:begin + 1 + end.start()] if end else SOURCE[begin:]

NAMES = ('setupHeld', 'queueChanging', 'requireSetupReleased', 'queueRequest', 'queueCancel', 'spawnCore',
         'chooseCharacter', 'chooseMap', 'chooseAwakening', 'restoreAwakenings', 'swapTeam',
         'setupAction', 'chooseBotCharacter', 'botRuleAction', 'layoutPosition', 'prepareBotSpawn', 'spawnBot', 'progressBotSpawn',
         'prepareSetupChange', 'finishSetupChange', 'hotkeyContext', 'hotkeyAction', 'exit')
ROUTES = '\n'.join(function('M.' + name) for name in NAMES)
# The two public spawn methods close over this local in the shipped chunk.
ROUTES = function('copyBotSteps', True) + '\n' + function('botSpawnContext', True) + '\n' + ROUTES
ROUTES += '\n' + function('dispatchPlayerRequest', True) + '\nDISPATCH=dispatchPlayerRequest\n'
SETUP = r'''
M={};state={revision=11};entry={stage='active',role='host'};READS=0;WRITES=0;WAITING=true;CLEANUP=false;BUSY=false
CONFIGURATIONS=0;SUSPENSIONS=0;EDITS=0;NETWORK={};NATIVE_REQUESTS=0;RULE_WRITES=0
WORLD={GetAddress=function()return 10 end};PC={GetAddress=function()return 20 end,Pawn={name='pawn'}}
PS={AssignedTeam=1};PC.PlayerState=PS;GM={};GS={}
function admitted()return WORLD,PC,GM,GS,PS end
function context()return WORLD,PC end
function localSelectionContext()assert(entry.stage=='active','inactive');return WORLD,PC,GM,GS,PS end
function valid(v)return v~=nil end
function path(v)return v and v.name end
function text(v)return v end
function log()end
function checkUIRevision(v)assert(v==state.revision,'previous session')end
function currentCatalog()return {}end
function PC:PracticeModeRequestChosenCharacter_Server(asset)NATIVE_REQUESTS=NATIVE_REQUESTS+1 end
function PC:PracticeModeSpawnRock_Server()WRITES=WRITES+1 end
package.preload.practice_catalog=function()return {resolveCharacter=function(id)
 if id=='missing'then return nil,nil,'Character unavailable'end;return {name=id}
end}end
function disarm(reason)EXIT_REASON=reason;WRITES=WRITES+1 end
function returnHomeIfOwned()HOME=true end
H={GetGameplayStatics=function()return {IsGamePaused=function()return PAUSED==true end}end}
NOTES={}
savedSetup={runtime={noteSetupEdit=function(_,kind,token,value,pc)NOTES[#NOTES+1]={kind=kind,token=token,value=value,pc=pc}end,
snapshot=function(self,verify)
 assert(verify==nil or ALLOW_VERIFY,'Mutation guard must not scan native state');READS=READS+1
 return {waiting=WAITING,cleanupPending=CLEANUP,busy=BUSY,readyToStart=WAITING}
end,suspendEdit=function()if SUSPEND_ERROR then error('resume failed')end;SUSPENSIONS=SUSPENSIONS+1;WAITING=false;return true end,
edit=function()EDITS=EDITS+1;WAITING=true;return true end}}
queue={request=function(mode)WRITES=WRITES+1;return mode end,cancel=function()WRITES=WRITES+1;return true end}
function M.ensureScenario()return savedSetup.runtime end
function M.scenarioAction(kind,revision)SCENARIO={kind=kind,revision=revision};return true end
function configurationContext()CONFIGURATIONS=CONFIGURATIONS+1;assert(not CONFIG_REJECT,'Wrong native owner');return admitted()end
function applyTeam()WRITES=WRITES+1 end
function applyAwakeningPreset()WRITES=WRITES+1 end
CONTROLS={setLevel=function(_,token,value,pc)WRITES=WRITES+1;LAST_CONTROL={kind='level',token=token,value=value,pc=pc};return {changed=true,rawProgression=value*100}end,
 resetCooldowns=function(_,pc)WRITES=WRITES+1;LAST_CONTROL={kind='cooldown',pc=pc}end,
 fillEnergy=function(_,pc)WRITES=WRITES+1;LAST_CONTROL={kind='energy',pc=pc}end,
 respawnCore=function()WRITES=WRITES+1 end,setOvertime=function(_,v)WRITES=WRITES+1;OVERTIME=v;return {changed=true,overtime=v} end,
 snapshot=function()return {roster={{token='self',isLocal=true},{token='bot',isBot=true,canEdit=true,characterId='old'}}}end,
 setBotTeam=function(_,token,team)WRITES=WRITES+1;BOT_TEAM=team end,
 removeBot=function(_,token,beforeRemoval)if beforeRemoval then beforeRemoval()end;WRITES=WRITES+1;return {id=2} end,
 spawnBot=function()WRITES=WRITES+1;return {id=3} end,
 selectionStatus=function()return 'pending' end}
function M.ensureControls()return CONTROLS end
network={ready=function()return NETWORK_READY~=false end,request=function(kind,id,enabled)
 NETWORK[#NETWORK+1]={kind=kind,id=id,enabled=enabled};return true
end}
RUNTIME={configure=function(_,spec)RULE_WRITES=RULE_WRITES+1;CONFIGURED=spec end,
 stopRule=function()RULE_WRITES=RULE_WRITES+1 end,stopRules=function()RULE_WRITES=RULE_WRITES+1 end,
 retireBot=function()RULE_WRITES=RULE_WRITES+1 end,place=function()RULE_WRITES=RULE_WRITES+1 end,
 arm=function()RULE_WRITES=RULE_WRITES+1;return true end,run=function()RULE_WRITES=RULE_WRITES+1;return true end}
function M.ensureBotRules()return RUNTIME end
function M.setupSnapshot()return {canSpawnBots=true,roster={{token="bot",isBot=true}}}end
function M.captureRemoval(row)return {token=row.token,name="Kai"}end
function M.botRuleSnapshot()return {allowed=true,canRemove=true}end
function botRuleSpec(token,rule)return {bot_token=token,steps=rule.steps,delay=0,exit_lead=0,trigger_kind='manual'}end
function reject(fn,reason)
 local ok,err=pcall(fn);assert(not ok,'Mutation was accepted');if reason then assert(tostring(err):find(reason,1,true),tostring(err))end
end
'''
CASES = {
    'cleanup_rejects_all_mutations_before_assets_or_native_writes': r'''
      CLEANUP=true
      for _,name in ipairs({'spawnCore','chooseCharacter','chooseMap','chooseAwakening','restoreAwakenings',
        'swapTeam','setupAction','chooseBotCharacter','botRuleAction','queueRequest','queueCancel'})do
        reject(function()M[name]()end,'cleanup is pending')
      end
      reject(function()M.prepareBotSpawn('Dubu',1,11)end,'cleanup is pending')
      reject(function()M.spawnBot('Dubu',1,{x=0,y=0,z=0},11)end,'cleanup is pending')
      assert(WRITES==0 and RULE_WRITES==0 and NATIVE_REQUESTS==0 and SUSPENSIONS==0)
    ''',
    'paused_host_dispatch_accepts_only_native_owned_self_controls': r'''
      PAUSED=true;DISPATCH(PC,2,'2',false);DISPATCH(PC,3,'awakening',true);DISPATCH(PC,5,'',false)
      DISPATCH(PC,6,'20',false);assert(LAST_CONTROL.token=='self' and LAST_CONTROL.pc==PC and LAST_CONTROL.value==20)
      DISPATCH(PC,7,'',false);DISPATCH(PC,8,'',false)
      assert(WRITES==6 and CONFIGURATIONS==6 and WAITING and SUSPENSIONS==0)
      reject(function()DISPATCH(PC,4,'',false)end,'Unsupported')
      CONFIG_REJECT=true;reject(function()DISPATCH(PC,7,'',false)end,'Wrong native owner');assert(WRITES==6)
    ''',
    'malformed_remote_values_cannot_write_while_editing': r'''
      for _,row in ipairs({{6,'101',false},{6,'1.5',false},{6,'1',true},{7,'self',false},{8,'',true}})do
       reject(function()DISPATCH(PC,table.unpack(row))end,'Invalid')
      end;assert(WRITES==0 and WAITING)
    ''',
    'team shortcut and personal controls validate owner, revision and current team': r'''
      reject(function()M.swapTeam(10,1)end,'old session')
      reject(function()M.swapTeam(11,2)end,'team changed')
      assignedTravel=true;reject(function()M.swapTeam(11,1)end,'old session')
      assignedTravel=false;assert(WRITES==0);M.swapTeam(11,1);assert(WRITES==1)
      savedSetup.runtime=nil;entry.role='guest';PAUSED=true
      NETWORK_READY=false;reject(function()M.swapTeam(11,1)end,'unavailable')
      NETWORK_READY=true;M.swapTeam(11,1)
      assert(#NETWORK==1 and NETWORK[1].kind==2 and NETWORK[1].id=='2' and WRITES==1)
    ''',
    'guest_native_character_change_waits_for_host_resume': r'''
      savedSetup.runtime=nil;entry.role='guest';PAUSED=true
      reject(function()M.chooseCharacter('Nao',11)end,'host must Start');assert(NATIVE_REQUESTS==0 and READS==0)
      PAUSED=false;M.chooseCharacter('Nao',11);assert(NATIVE_REQUESTS==1 and entry.characterSelection.id=='Nao')
    ''',
    'guests_may_edit_self_but_not_shared_arena_during_host_pause': r'''
      savedSetup.runtime=nil;entry.role='guest';PAUSED=true
      M.setupAction(1,'self',30,11);M.setupAction(2,'self',0,11);M.setupAction(3,'self',0,11)
      assert(#NETWORK==3 and NETWORK[1].kind==6 and NETWORK[1].id=='30' and NETWORK[2].kind==7 and NETWORK[3].kind==8)
      reject(function()M.setupAction(1,'bot',30,11)end,'own level')
      reject(function()M.setupAction(4,'self',0,11)end,'Only the host')
      reject(function()M.setupAction(5,'self',1,11)end,'Only the host')
      assert(WRITES==0 and #NETWORK==3 and SUSPENSIONS==0)
    ''',
    'host_current_scene_controls_and_queue_remain_available_while_paused': r'''
      M.setupAction(1,'bot',50,11);M.setupAction(2,'self',0,11);M.setupAction(3,'self',0,11)
      M.setupAction(4,'self',0,11);M.setupAction(5,'self',1,11)
      M.queueRequest('ranked');M.queueCancel();M.chooseAwakening('awakening',true,11);M.restoreAwakenings();M.swapTeam()
      assert(WRITES==10 and OVERTIME and WAITING and SUSPENSIONS==0)
      assert(#NOTES==2 and NOTES[1].kind=='level' and NOTES[1].token=='bot' and NOTES[1].value==5000)
      assert(NOTES[2].kind=='overtime' and NOTES[2].value==true)
    ''',
    'setup_shortcuts_edit_current_scene_but_run_uses_start': r'''
      entry.selectedBotRule='bot'
      for _,kind in ipairs({'switch_team','reset_cooldowns','fill_energy','respawn_core','stop_bot_rules'})do M.hotkeyAction(kind,M.hotkeyContext())end
      ALLOW_VERIFY=true;M.hotkeyAction('run_bot_rule',M.hotkeyContext())
      assert(SCENARIO.kind=='start' and WRITES==4 and RULE_WRITES==1 and WAITING)
      M.hotkeyAction('retry_setup',M.hotkeyContext());assert(SCENARIO.kind=='retry')
    ''',
    'stale_shortcut_or_selection_cannot_mutate_paused_scene': r'''
      local ctx=M.hotkeyContext();ctx.revision=10;reject(function()M.hotkeyAction('fill_energy',ctx)end,'session changed')
      reject(function()M.setupAction(2,'self',0,10)end,'old session')
      assignedTravel=true;reject(function()M.setupAction(2,'self',0,11)end,'busy');assert(WRITES==0)
    ''',
    'native_character_change_temporarily_resumes_and_repauses_only_when_ready': r'''
      M.chooseCharacter('Nao',11);assert(SUSPENSIONS==1 and not WAITING and savedSetup.resumeAfterChange and NATIVE_REQUESTS==1)
      M.finishSetupChange();assert(EDITS==0 and savedSetup.resumeAfterChange)
      entry.characterSelection=nil;entry.visualPending=true;M.finishSetupChange();assert(EDITS==0)
      entry.visualPending=nil;M.finishSetupChange();assert(EDITS==1 and WAITING and not savedSetup.resumeAfterChange)
      M.finishSetupChange();assert(EDITS==1)
    ''',
    'invalid_character_does_not_suspend_or_issue_native_request': "reject(function()M.chooseCharacter('missing',11)end,'Character unavailable');assert(SUSPENSIONS==0 and NATIVE_REQUESTS==0 and WAITING)",
    'failed_suspend_does_not_commit_pending_change': "SUSPEND_ERROR=true;reject(function()M.chooseCharacter('Nao',11)end,'resume failed');assert(not entry.characterSelection and not savedSetup.resumeAfterChange and NATIVE_REQUESTS==0 and WAITING)",
    'readiness_gates_delay_repause_until_async_operation_finishes': r'''
      M.prepareSetupChange();assert(SUSPENSIONS==1 and not WAITING)
      for _,field in ipairs({'visualPending','characterSelection','botSelection','botSpawn'})do
       entry[field]={};M.finishSetupChange();assert(EDITS==0);entry[field]=nil
      end
      assignedTravel=true;M.finishSetupChange();assert(EDITS==0);assignedTravel=nil
      entry.stage='map_cover';M.finishSetupChange();assert(EDITS==0);entry.stage='active'
      M.finishSetupChange();assert(EDITS==1 and WAITING)
    ''',
    'bot_recipe_can_be_edited_while_paused_without_running': r'''
      local steps={{kind='action',action_slot=1,target_kind='core'},{kind='wait',seconds=.7}}
      M.botRuleAction(1,'bot',{actionSlot=0,target=0,trigger=0,triggerSlot=0,steps=steps},11)
      assert(RULE_WRITES==1 and CONFIGURED.steps[2].seconds==.7 and WAITING)
      steps[2].seconds=3;assert(entry.botRuleSettings.bot.steps[2].seconds==.7)
      reject(function()M.botRuleAction(2,'bot',entry.botRuleSettings.bot,11)end,'Use Start');assert(RULE_WRITES==1)
    ''',
    'guest_cannot_mutate_bot_recipe_even_while_host_is_editing': "entry.role='guest';reject(function()M.botRuleAction(1,'bot',{},11)end,'Only the current Practice host');assert(RULE_WRITES==0)",
    'bot_placement_team_and_removal_remain_host_edits': r'''
      M.botRuleAction(4,'bot',{x=10,y=20,z=90},11);M.botRuleAction(7,'bot',{team=1},11);M.botRuleAction(8,'bot',{},11)
      assert(RULE_WRITES==3 and WRITES==2 and BOT_TEAM==1 and not WAITING and entry.botRemoval.receipt.id==2)
      M.finishSetupChange();assert(EDITS==0);entry.botRemoval=nil;M.finishSetupChange();assert(EDITS==1 and WAITING)
    ''',
    'bot_spawn_suspends_only_after_valid_position_and_restores_edit_intent': r'''
      reject(function()M.spawnBot('Dubu',1,{x=0/0,y=0,z=0},11)end,'Invalid bot placement');assert(SUSPENSIONS==0)
      assetWarmup={poll=function()return true end}
      function M.prepareBotSpawn()PREPARED=true end
      M.spawnBot('Dubu',2,{x=100,y=200,z=90},11)
      assert(PREPARED and SUSPENSIONS==1 and savedSetup.resumeAfterChange and entry.botSpawn.team==2 and not WAITING)
      M.finishSetupChange();assert(EDITS==0);entry.botSpawn=nil;M.finishSetupChange();assert(EDITS==1 and WAITING)
    ''',
    'exit_remains_available_during_hold_and_cleanup': "CLEANUP=true;M.exit();assert(HOME and EXIT_REASON=='explicit Practice exit' and WRITES==1)",
    'pending_cleanup_and_inflight_reset_reject_without_revalidating_snapshot': "WAITING=false;CLEANUP=true;reject(M.queueCancel,'cleanup is pending');CLEANUP=false;BUSY=true;reject(M.queueCancel,'already running');assert(WRITES==0)",
    'released_setup_allows_queue_actions_and_host_network_changes': "WAITING=false;M.queueRequest('ranked');M.queueCancel();DISPATCH(PC,7,'',false);assert(WRITES==3 and CONFIGURATIONS==1)",
    'absent_optional_scenario_runtime_preserves_existing_queue_controls': "savedSetup.runtime=nil;M.queueRequest('normal');assert(WRITES==1 and READS==0)",
}
results = []
for name, body in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    try:
        lua.execute(SETUP)
        lua.execute(ROUTES)
        lua.execute(body)
        results.append({'name': name, 'passed': True})
    except Exception as exc:
        results.append({'name': name, 'passed': False, 'error': str(exc)})
report = {'source': str(PATH.relative_to(ROOT)), 'sha256': hashlib.sha256(PATH.read_bytes()).hexdigest(),
          'full_source_compiled': True, 'passed': sum(r['passed'] for r in results), 'total': len(results), 'cases': results}
print(json.dumps(report, indent=2))
raise SystemExit(0 if report['passed'] == report['total'] else 1)
