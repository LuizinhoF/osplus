"""Exercise actual coordinator bot routes without importing the live coordinator."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice.lua'
SOURCE = PATH.read_text(encoding='utf-8-sig')

# Excerpt execution cannot catch whole-chunk limits (notably Lua's 200 active
# locals). Compile the shipped coordinator first, without executing its requires
# or touching the game, so those failures cannot hide behind passing routes.
try:
    LuaRuntime().compile(SOURCE, name=str(PATH))
except Exception as exc:
    print(json.dumps({'source': str(PATH.relative_to(ROOT)), 'full_source_compiled': False,
                      'passed': 0, 'total': 1,
                      'cases': [{'name': 'full_coordinator_compiles', 'passed': False, 'error': str(exc)}]}, indent=2))
    raise SystemExit(1)

def section(start, end):
    begin = SOURCE.index(start)
    return SOURCE[begin:SOURCE.index(end, begin)]

ROUTES = section('function M.controlContext()', 'function M.ensureControls()')
ROUTES += 'do\n' + section('function M.findStatic(key)', 'local function class(object)') + 'M.testValid=valid\nend\n'
ROUTES += section('local function stopArenaServices()', '-- Retain only our native loading task') + 'M.testStop=stopArenaServices\n'
ROUTES += section('function M.runBotEvent(', 'function M.readContentRotation(')
ROUTES += section('function M.layoutPosition(', 'function M.layoutCheckpoint(')
ROUTES += section('function M.setupAction(', 'function M.hotkeyContext()')
ROUTES += section('function M.hotkeyContext()', 'function M.progressSetup()')
ROUTES += section('function M.progressSetup()', 'local function checkUIRevision(')
ROUTES += section('local function checkUIRevision(', 'function M.chooseCharacter(')
ROUTES += section('local function botPose(', 'local function destinationFloor(')
ROUTES += section('local function botRecipe(', 'local function botLayoutContext(')
ROUTES += section('function M.captureBot(row)', 'local function captureLayoutRows(')
ROUTES += section('function M.spawnLayoutBot(', 'function M.applyLayoutBot(')

SETUP = r'''
M={};state={revision=11};entry={stage='active',role='host'};party={key='host,guest'}
H={GetGameplayStatics=function()return {IsGamePaused=function()return GUEST_PAUSED==true end}end}
WORLD={GetAddress=function()return 101 end};PC={GetAddress=function()return 102 end}
function admitted()return WORLD,PC,{},{}end
GOAL_CHECKS=0
arenaServices={ensureGoalSaveReceiver=function(w,g)
 assert(w==WORLD and g and entry.role=='host')
 GOAL_CHECKS=GOAL_CHECKS+1
 assert(not REFUSE_GOAL,'Goal receiver unavailable')
end}
function valid(v)return v~=nil end
function loadAsset()end
function gi()return {GetDefaultSkinDataForCharacter=function()return {}end}end
function currentCatalog()return {}end
package.loaded.practice_catalog={resolveCharacter=function(id)return {id=id}end}
package.loaded.practice_presets={validateBot=function(row)return row.team and row.characterId end}
PREPARES=0;RETIRES=0;ASSET_POLLS=0
assetWarmup={begin=function()PREPARES=PREPARES+1;return {ready=true}end,
 poll=function(r)ASSET_POLLS=ASSET_POLLS+1;return r.ready end,
 retire=function(r)if r then RETIRES=RETIRES+1;r.retired=true end end}
function log(message)LOG=message end
function failed(fn)local ok=pcall(fn);assert(not ok,'Expected coordinator rejection')end
function detached(v)
 if type(v)~='table' then return v end
 local out={};for k,value in pairs(v)do out[k]=detached(value)end;return out
end
CONTROL_PROGRESS=0;PUMPS=0;CONFIGURES={};COMMANDS={};FACTORY_COUNT=0;STOPS={}
ROSTER={{token='bot1',isBot=true,ready=true,canEdit=true,name='Bot',characterId='Kai',team=2,level=3},
 {token='self',isBot=false,ready=true,canEdit=true,name='Host'}}
PAWN={position={X=650,Y=350,Z=192},yaw=47,height=90,
 GetAddress=function()return 987 end,GetFullName=function()return 'Character bot1'end};GS={}
PAWN.CapsuleComponent={GetOwner=function()return PAWN end,GetScaledCapsuleRadius=function()return 65 end,
 GetScaledCapsuleHalfHeight=function()return PAWN.height end}
function PAWN:K2_GetActorLocation()return self.position end
function PAWN:K2_GetActorRotation()return {Yaw=self.yaw}end
function M.setupSnapshot()return {roster=ROSTER,canSpawnBots=not FULL and entry.role=='host'}end
function M.setupGeneration()return 4 end
function M.botAwakeningIds(token,revision)return {}end
controlsModule={}
local adapter={progress=function(self)
 CONTROL_PROGRESS=CONTROL_PROGRESS+1;if self.spawn then self.spawn.ready=true end
 if self.removal and not REMOVAL_WAIT then self.removal.ready=true end
end}
function adapter:setBotTeam(token,team)COMMANDS[#COMMANDS+1]={kind='botTeam',token=token,team=team};return {team=team}end
function adapter:removeBot(token,beforeRemoval)
 if REJECT_REMOVAL then error('Wait for the current ability to finish')end
 if beforeRemoval then beforeRemoval() end
 COMMANDS[#COMMANDS+1]={kind='removeBot',token=token}
 self.removal={id=102,kind='remove',token=token};return self.removal
end
function adapter:setLevel(token,level)COMMANDS[#COMMANDS+1]={kind='level',token=token,level=level};return {level=level}end
function adapter:setBotAwakenings(token,ids)assert(#ids==0);return false end
function adapter:botAwakeningIds(token)return {}end
function adapter:validateBotAwakenings(ids)assert(#ids==0)end
function checkedLayoutPlacement(row)return row.point end
function botLayoutContext(revision)assert(revision==11 and SCENARIO_WAITING);return adapter,ROSTER end
function M.validateBotLayout(rows,revision)assert(revision==11 and SCENARIO_WAITING and #rows>0)end
function adapter:spawnBot(id,team,point)
 COMMANDS[#COMMANDS+1]={kind='spawnBot',id=id,team=team,point=point}
 self.spawn={id=100,token=nil,characterId=id};return self.spawn
end
function adapter:chooseBotCharacter(token,id,beforeReplacement)
 if REJECT_SELECTION then error('Wait for the current ability to finish')end
 if beforeReplacement then beforeReplacement()end
 COMMANDS[#COMMANDS+1]={kind='chooseBotCharacter',token=token,id=id}
 PAWN.position={X=1495,Y=530,Z=152};PAWN.yaw=0;PAWN.height=75
 self.spawn={id=101,token=token,characterId=id};return self.spawn
end
function adapter:selectionStatus(receipt)
 if receipt.kind=='remove' then
  if REMOVAL_FAIL then return 'failed',{error='Native removal rejected'}end
  return receipt.ready and 'ready' or 'pending',{kind='remove'}
 end
 if SELECTION_FAIL then return 'failed',{error='Character could not initialize'}end
 if SPAWN_WAIT or not self.spawn.ready then return 'pending' end
 return 'ready',{ps={address=321,name='PlayerState bot1'}}
end
function adapter:snapshot()return {roster=ROSTER}end
function adapter:spawnedBotToken()return SPAWN_TOKEN or 'bot1'end
function adapter:resolveTarget()return WORLD,PC,{},GS,{GetAddress=function()return 321 end,GetFullName=function()return 'PlayerState bot1'end},{},PAWN end
function M.ensureControls()return adapter end
botAbilityTriggerReady=true
botRulesFactory={new=function()
 FACTORY_COUNT=FACTORY_COUNT+1
 return {
  generation=0,configs={},
  configure=function(self,spec)if CONFIGURE_FAIL then error('Unsupported action')end;CONFIGURES[#CONFIGURES+1]=spec;self.lastSpec=spec;self.configs[spec.bot_token]=detached(spec);return spec end,
  captureRules=function(self)
   local tokens,out={},{};for token in pairs(self.configs)do tokens[#tokens+1]=token end;table.sort(tokens)
   for _,token in ipairs(tokens)do out[#out+1]=detached(self.configs[token])end;return out
  end,
  restoreRules=function(self,specs,arm)
   if RESTORE_FAIL then error('Rule group could not be restored')end
   self.configs={};for _,spec in ipairs(specs)do self.configs[spec.bot_token]=detached(spec)end
   self.lastSpec=specs[1];self.restored=detached(specs);self.restoredArm=arm;self.generation=self.generation+1;return true
  end,
  place=function(_,token,p,yaw)
   COMMANDS[#COMMANDS+1]={kind='place',token=token,p=p,yaw=yaw}
   if BLOCK_POINT then error('Bot placement was blocked')end
   if not PLACEMENT_REJECT then PAWN.position={X=p.x,Y=p.y,Z=p.z+PAWN.height+2};PAWN.yaw=yaw end
  end,
  arm=function(_,token)COMMANDS[#COMMANDS+1]={kind='arm',token=token};return true end,
  run=function(_,token)COMMANDS[#COMMANDS+1]={kind='run',token=token};return true end,
  stopRule=function(_,token,reason)COMMANDS[#COMMANDS+1]={kind='stop',token=token,reason=reason}end,
  retireBot=function(self,token,reason)COMMANDS[#COMMANDS+1]={kind='retireBot',token=token,reason=reason};self.configs[token]=nil;if self.lastSpec and self.lastSpec.bot_token==token then self.lastSpec=nil end end,
  stopRules=function(_,reason)COMMANDS[#COMMANDS+1]={kind='stopAll',reason=reason}end,
  stop=function(_,reason)STOPS[#STOPS+1]=reason end,
  invalidate=function(_,reason)COMMANDS[#COMMANDS+1]={kind='invalidate',reason=reason}end,
  pump=function()PUMPS=PUMPS+1;if PUMP_FAILURE then error('Pump unavailable')end end,
  snapshot=function(self)local rows={};for token,spec in pairs(self.configs)do rows[#rows+1]={bot_token=token,state='disarmed',detail='Ready',attempts=0,spec=detached(spec)}end;return {rules=rows}end,
 }
end}
function rule()return {actionSlot=0,target=0,trigger=0,triggerSlot=0,delay=0}end
function prepareBot()
 -- Run routes require an explicitly accepted recipe. Discard only setup-call
 -- observations so each case still measures its requested action in isolation.
 M.botRuleAction(1,'bot1',rule(),11);CONFIGURES={};COMMANDS={}
end
function adapter:resetCooldowns()COMMANDS[#COMMANDS+1]={kind=2}end
function adapter:fillEnergy()COMMANDS[#COMMANDS+1]={kind=3}end
function adapter:respawnCore()COMMANDS[#COMMANDS+1]={kind=4};return {applied=true}end
function M.swapTeam()COMMANDS[#COMMANDS+1]={kind='team'}end
SCENARIO_FACTORY_COUNT=0;SCENARIO_CALLS={};SCENARIO_WAITING=false
savedSetup={}
savedSetup.factory={new=function(deps)
 SCENARIO_FACTORY_COUNT=SCENARIO_FACTORY_COUNT+1;SCENARIO_DEPS=deps
 local runtime={generation=0}
 function runtime:snapshot()return {canSave=true,canRetry=true,heldRetry=SCENARIO_HELD_RETRY,readyToStart=SCENARIO_WAITING,waiting=SCENARIO_WAITING,cleanupPending=SCENARIO_CLEANUP}end
 function runtime:save()SCENARIO_CALLS[#SCENARIO_CALLS+1]='save';return not SCENARIO_REJECT,'Save rejected'end
 function runtime:noteSetupEdit(kind,token)NOTE={kind=kind,token=token}end
 function runtime:participantRemoved(token)REMOVED_FROM_SCENARIO=token end
 function runtime:participantRecreated(old,new)REBOUND={old,new};return true end
 function runtime:retry(run)deps.beforeRetry();SCENARIO_RUN=run;SCENARIO_CALLS[#SCENARIO_CALLS+1]='retry';return not SCENARIO_REJECT,'Reset rejected'end
 function runtime:start()SCENARIO_CALLS[#SCENARIO_CALLS+1]='start';return not SCENARIO_REJECT,'Start rejected'end
 function runtime:edit()SCENARIO_CALLS[#SCENARIO_CALLS+1]='edit';SCENARIO_WAITING=true;return true end
 function runtime:suspendEdit()SCENARIO_CALLS[#SCENARIO_CALLS+1]='suspend';SCENARIO_WAITING=false;return true end
 function runtime:scenePlacementContext(token)assert(SCENARIO_WAITING);SCENARIO_CALLS[#SCENARIO_CALLS+1]='context:'..token;return {kind=token=='core'and 13 or 12,token=token,receipt=42,pawn=PAWN,radius=65}end
 function runtime:placeScene(kind,token,point)assert(SCENARIO_WAITING and point.receipt==42);SCENARIO_CALLS[#SCENARIO_CALLS+1]='place:'..kind..':'..token;SCENE_POINT=point;return true end
 function runtime:stop(reason)SCENARIO_CALLS[#SCENARIO_CALLS+1]='stop:'..reason;return true end
 return runtime
end}
'''

CASES = {
    'checkpoint_round_trip_removal_confirmation_and_second_retry_with_surviving_bot':r'''
      local function noop()return true end
      ROSTER[3]={token='bot2',isBot=true,ready=true,canEdit=true,name='Dubu',characterId='Dubu',team=2,level=3}
      local function capture()
        return {participants={{token='self'},{token='bot1',bot=true,botLayout=M.captureBot(ROSTER[1])},
          {token='bot2',bot=true,botLayout=M.captureBot(ROSTER[3])}},core={present=true,velocity={x=0,y=0,z=0}}}
      end
      local function context()return {session=11,active=true,world='arena',party=party.key,role='host'}end
      local rt=M.ensureBotRules()
      function rt:validateStart()return true,true end
      M.ensureScenario()
      local c=SCENE_DOMAIN.new({context=context,capture=capture,captureRun=capture,validate=noop,
        beginEdit=function()SCENARIO_WAITING=true;return true end,validateEdit=noop,
        resume=function(fn)if fn then fn()end;SCENARIO_WAITING=false;return true end,
        rebindBot=function(scene,old,new)
          assert(old=='bot1' and new=='bot3')
          scene.participants[2].token=new;return scene.participants[2]
        end,
        restore=function(scene)assert(scene.participants[2].token=='bot3');return true end,
        startCore=noop,captureRules=M.captureScenarioRules,restoreRules=M.restoreScenarioRules,stopRules=noop})
      savedSetup.runtime=c
      for i=1,2 do local r=rule();r.steps={{kind='wait',seconds=i*.3}};M.botRuleAction(1,'bot'..i,r,11)end
      c:edit();assert(c:start().saved);c:edit();c.retryHold=true
      M.botRuleAction(8,'bot1',{},11);M.progressBotTransition()
      assert(not M.scenarioAction('retry',11) and c:snapshot().retryPending)
      assert(M.scenarioAction('confirmRetry',11) and entry.botSpawn)
      SPAWN_TOKEN='bot3';ROSTER[1].token=SPAWN_TOKEN;M.progressBotTransition()
      assert(c:snapshot().retryCount==1,LOG)
      assert(entry.botRuleSettings.bot3.steps[1].seconds==.3 and entry.botRuleSettings.bot2.steps[1].seconds==.6)
      assert(M.scenarioAction('retry',11) and c:snapshot().retryCount==2)
    ''',
    'undo_recovers_latest_accepted_bot_under_fresh_token_only_after_native_receipt':r'''
      prepareBot();M.ensureScenario();SCENARIO_WAITING=true;entry.botNames={bot1='Guard'}
      M.botRuleAction(8,'bot1',{},11);assert(not M.removalUndo(11));M.progressSetup()
      local u=M.removalUndo(11);assert(u.name=='Guard' and u.enabled and u.token=='bot1')
      assert(not M.removalUndo(10));failed(function()M.undoRemoval(11,'old')end)
      SPAWN_TOKEN='fresh';ROSTER[1].token=SPAWN_TOKEN
      assert(M.undoRemoval(11,'bot1'));failed(function()M.undoRemoval(11,'bot1')end)
      assert(not REBOUND and not M.removalUndo(11).enabled)
      M.progressSetup()
      assert(REBOUND[1]=='bot1' and REBOUND[2]=='fresh' and not M.removalUndo(11))
      assert(entry.botNames.fresh=='Guard' and entry.botRuleSettings.fresh and SCENARIO_WAITING)
      assert(entry.lastCreatedBot=='fresh' and COMMANDS[#COMMANDS].p.x==650)
    ''',
    'retry_recreates_in_order_and_runs_only_after_both_receipts':r'''
      local c=M.ensureScenario();SCENARIO_WAITING=true
      local plan={{token='first',row={point={x=1,y=0,z=0},level=1,team=1,characterId='Kai'}},
         {token='second',row={point={x=2,y=0,z=0},level=3,team=2,characterId='Dubu'}}}
      function c:confirmRetry(run)return false,'restoreBots',plan end
      function c:resumeBotRetry(actual)assert(plan==actual and SCENARIO_WAITING);RESUMED=true;return true end
      assert(M.scenarioAction('confirmRetry',11) and entry.botSpawn.id=='Kai')
      SPAWN_TOKEN='new1';M.progressBotTransition()
      assert(not RESUMED and REBOUND[1]=='first' and REBOUND[2]=='new1' and entry.botSpawn.id=='Dubu')
      SPAWN_TOKEN='new2';M.progressBotTransition()
      assert(RESUMED and REBOUND[1]=='second' and REBOUND[2]=='new2' and not entry.botSpawn)
    ''',
    'undo_spawn_refusal_leaves_removal_available':r'''
      M.ensureScenario();SCENARIO_WAITING=true
      M.botRuleAction(8,'bot1',{},11);M.progressSetup()
      assetWarmup.poll=function()error('Asset unavailable')end
      M.undoRemoval(11,'bot1')
      assert(not REBOUND and M.removalUndo(11).enabled and SCENARIO_WAITING)
    ''',
    'retry_reports_slowest_step_and_final_manual_dispatch_separately':r'''
      local saved=M.ensureScenario();local ms=0
      os.clock=function()return ms/1000 end
      function saved:retry()self.retrying=true;ms=ms+4;return true end
      function saved:progressRetry()
        M.retryPhase('prepare');ms=ms+38;M.retryPhase('arm');ms=ms+2
        M.retryPhase('manual');ms=ms+12;self.retrying=false;return true
      end
      M.scenarioAction('retry',11);ms=ms+70;M.progressRetry()
      assert(LOG:find('slowest_step=prepare step_ms=38.00 final_pass_ms=52.00 manual_ms=12.00',1,true),LOG)
    ''',
    'bot_events_clear_static_lookups_on_error_and_keep_the_outer_retry_cache':r'''
      local ms=0;os.clock=function()return ms/1000 end
      local ok,why=M.runBotEvent(function()assert(arenaServices.retryLookups);ms=ms+60;error('test')end)
      assert(not ok and why:find('test') and not arenaServices.retryLookups)
      assert(LOG:find('PERF bot_event work_ms=60.00 completed=false',1,true))
      local outer={};arenaServices.retryLookups=outer
      assert(M.runBotEvent(function()assert(arenaServices.retryLookups==outer)end))
      assert(arenaServices.retryLookups==outer)
    ''',
    'staged_retry_caches_only_within_a_pass_and_fires_feedback_on_completion':r'''
      local saved=M.ensureScenario()
      local last,passes,heard,ms=nil,0,0,0
      os.clock=function()return ms/1000 end
      function saved:retry()self.retrying=true;ms=ms+4;return true end
      function saved:progressRetry()
        assert(arenaServices.retryLookups and last~=arenaServices.retryLookups)
        passes=passes+1;last=arenaServices.retryLookups
        ms=ms+passes
        self.retrying=passes<3;return not self.retrying
      end
      practiceUI={feedback=function(name,rev)assert(name=='reset' and rev==11);heard=heard+1 end}
      M.scenarioAction('retry',11)
      for i=1,3 do
        assert(heard==0 and not arenaServices.retryLookups)
        ms=ms+30;M.progressRetry()
      end
      M.progressRetry()
      local t=entry.scenarioTiming.retry
      assert(heard==1 and passes==3 and not arenaServices.retryLookups and not t.pending)
      assert(t.count==1 and t.failed==0 and math.abs(t.lastMs-10)<.01 and t.maxPassMs==4)
    ''',
    'match_found_between_retry_passes_cancels_without_resuming_or_playing_feedback':r'''
      local saved=M.ensureScenario()
      local cancelled,events=0,0
      function saved:retry()self.retrying=true;return true end
      function saved:progressRetry()events=events+1 end
      function saved:invalidate()cancelled=cancelled+1;self.retrying=false end
      practiceUI={feedback=function()events=events+1 end}
      M.scenarioAction('retry',11);assignedTravel=true;M.progressRetry();M.progressRetry()
      assert(cancelled==1 and events==0 and not arenaServices.retryLookups and entry.scenarioTiming.retry.failed==1)
    ''',
    'audio_reset_waits_for_confirmation_and_success':r'''
      local heard={}
      practiceUI={feedback=function(name,revision)assert(revision==11);heard[#heard+1]=name end}
      local scenario=M.ensureScenario()
      SCENARIO_REJECT=true;failed(function()M.scenarioAction('retry',11)end);SCENARIO_REJECT=false
      scenario.confirmRetry=scenario.retry
      function scenario:retry()return false,'confirmRetry'end
      assert(not M.scenarioAction('retry',11))
      M.scenarioAction('save',11);M.scenarioAction('start',11)
      assert(#heard==0)
      M.scenarioAction('confirmRetry',11)
      assert(table.concat(heard)== 'reset')
    ''',
    'audio_core_requires_host_and_positive_readback':r'''
      local heard={}
      practiceUI={feedback=function(name,revision)assert(revision==11);heard[#heard+1]=name end}
      local controls=M.ensureControls()
      function controls:respawnCore()return {applied=READY}end
      entry.role='guest';failed(function()M.setupAction(4,'self',0,11)end);entry.role='host'
      READY=false;assert(not M.setupAction(4,'self',0,11).applied and #heard==0)
      READY=true;assert(M.setupAction(4,'self',0,11).applied and table.concat(heard)=='core')
    ''',
    'audio_manual_bot_changes_wait_for_receipts_and_do_not_repeat':r'''
      local heard={}
      practiceUI={feedback=function(name,revision)assert(revision==11);heard[#heard+1]=name end}
      M.spawnBot('Dubu',1,{x=10,y=0,z=0},11)
      SPAWN_WAIT=true;M.progressBotTransition();assert(#heard==0)
      SPAWN_WAIT=false;M.progressBotTransition();M.progressBotTransition()
      M.botRuleAction(8,'bot1',{},11)
      REMOVAL_WAIT=true;M.progressBotTransition();assert(table.concat(heard)=='spawn')
      REMOVAL_WAIT=false;M.progressBotTransition();M.progressBotTransition()
      assert(table.concat(heard,',')=='spawn,remove')
    ''',
    'audio_does_not_chatter_during_layout_load_or_failed_spawn':r'''
      local heard={}
      practiceUI={feedback=function(name)heard[#heard+1]=name end}
      M.spawnBot('Dubu',1,{x=10,y=0,z=0},11,{layout=true,level=2,name='Dubu'})
      M.progressBotTransition();assert(entry.botSetupStatus=='Bot ready')
      M.botRuleAction(8,'bot1',{layout=true},11)
      M.progressBotTransition();assert(entry.botSetupStatus=='Bot removed')
      M.spawnBot('Kai',1,{x=10,y=0,z=0},11)
      SELECTION_FAIL=true;M.progressBotTransition()
      assert(not entry.botSpawn and #heard==0)
    ''',
    'retry_reuses_only_static_functions_and_rechecks_every_object_then_logs_once':r'''
      local count,checks,flushes=0,0,0
      local actor={alive=true,IsValid=function()return true end}
      local fn=function(_,v)checks=checks+1;return v.alive end
      function StaticFindObject(path)
        count=count+1
        if path:find("IsValid") then return fn end
        return {}
      end
      function H.GetKismetSystemLibrary()return {}end
      local saved=M.ensureScenario();local previous
      function saved:retry()
        local f=M.findStatic('/Script/Engine.Actor:ForceNetUpdate')
        assert(f~=previous and f==M.findStatic('/Script/Engine.Actor:ForceNetUpdate'))
        previous=f
        assert(M.findStatic('/Game/Map.Actor')~=M.findStatic('/Game/Map.Actor'))
        actor.alive=true;for i=1,1000 do assert(M.testValid(actor))end
        actor.alive=false;assert(not M.testValid(actor))
        return true
      end
      arenaServices.active={}
      function log(message)
        assert(message:find('action=retry samples=2 failed=0 mean_ms=',1,true))
        flushes=flushes+1
      end
      M.scenarioAction('retry',11);M.scenarioAction('retry',11)
      assert(count==8 and checks==2002 and flushes==0)
      M.testStop();M.testStop();assert(flushes==1 and not entry.scenarioTiming)
    ''',
    'checkpoint_round_trip_uses_the_real_executor_and_rehydrates_identical_behavior':r'''
      local function context()return {session=11,active=true,world='arena',party=party.key,role='host'}end
      local function noop()return true end
      local engine=RULE_DOMAIN.new({context=context,resolve=function(token)
          return {identity=token,bot=token=='bot1',authority=true,ready=true}
        end,execute=noop,schedule=noop,resolveCore=function()return {identity='core',ready=true}end,
        startMove=noop,cancelMove=noop,armRange=noop,cancelRange=noop})
      local rt=M.ensureBotRules()
      function rt:captureRules()
        local out={}
        for _,row in ipairs(engine:snapshot().rules)do out[#out+1]=row.spec end
        return out
      end
      function rt:restoreRules(specs)engine:replace(specs,noop);return true end
      function rt:validateStart()return true,true end
      local function capture()return {participants={{token='bot1'}},core={present=true,velocity={x=0,y=0,z=0}}}end
      local c=SCENE_DOMAIN.new({context=context,capture=capture,captureRun=capture,validate=noop,
        beginEdit=noop,validateEdit=noop,resume=function(fn)fn();return true end,
        restore=noop,startCore=noop,captureRules=M.captureScenarioRules,restoreRules=M.restoreScenarioRules,stopRules=noop})
      local p={x=35,y=23,z=5}
      local steps={{kind='move',point=p,overlap=true},{kind='wait',seconds=.3},
          {kind='action',action_slot=3,target_kind='point',point=p}}
      engine:configure({bot_token='bot1',trigger_kind='manual',steps=steps})
      c:edit();assert(c:start().saved)
      for i=1,3 do assert(c:retry(true).retryCount==i)end
      c:edit();rt:restoreRules({});assert(not c:retry(false))
      assert(c:confirmRetry(false).heldRetry)
      local script=entry.botRuleSettings.bot1.steps
      assert(script[1].overlap and script[2].seconds==.3 and script[3].point.x==35)
      engine:configure({bot_token='bot1',ai=2,trigger_kind='core_enter',action_slot=1,
          delay=.15,target_kind='core',range_slot=1})
      entry.botRuleSettings.bot1={ai=2,aiReactionMs=150,steps=script}
      c:start();assert(c:retry(true).retryCount==1)
      entry.botRuleSettings.bot1.steps[3].point.x=60
      assert(not c:retry(true) and c:confirmRetry(true))
      assert(entry.botRuleSettings.bot1.steps[3].point.x==35 and c:retry(true).retryCount==3)
    ''',
    'overtime_roster_refresh_only_on_active_host_after_transition':r'''
      local checks=0
      controls={overtimeDirty=true,syncOvertime=function(self)
        checks=checks+1;self.overtimeDirty=nil
      end}
      entry.role='guest';M.progressSetup();assert(checks==0)
      entry.role='host';entry.characterSelection={};M.progressSetup();assert(checks==0)
      entry.characterSelection=nil;M.progressSetup();assert(checks==1)
      for i=1,30 do M.progressSetup()end
      assert(checks==1)
    ''',
    'confirmation_routes_never_turn_a_second_shortcut_into_consent':r'''
      local saved=M.ensureScenario()
      local pending,commits=false,0
      function saved:snapshot()return {retryPending=pending,readyToStart=true}end
      function saved:retry()pending=true;return false,'confirmRetry'end
      function saved:cancelRetry()pending=false;return true end
      function saved:confirmRetry(run)
        if not pending then return false,'retryCancelled'end
        assert(run);SCENARIO_DEPS.beforeRetry();pending=false;commits=commits+1;return true
      end
      local ctx=M.hotkeyContext()
      assert(M.hotkeyAction('retry_setup',ctx) and pending)
      assert(not M.hotkeyAction('retry_setup',ctx) and not M.hotkeyAction('run_bot_rule',ctx))
      queue={snapshot=function()return {busy=true}end};entry.botSelection={}
      assert(M.scenarioAction('cancelRetry',11) and not pending);entry.botSelection=nil;queue=nil
      assert(not M.scenarioAction('confirmRetry',11) and commits==0 and GOAL_CHECKS==0)
      assert(not M.scenarioAction('retry',11) and pending)
      failed(function()M.scenarioAction('confirmRetry',12)end)
      assert(M.scenarioAction('confirmRetry',11) and commits==1 and GOAL_CHECKS==1)
    ''',
    'retry_shortcut_respects_held_reset_state_and_leaves_preflight_to_one_action':r'''
      local saved=M.ensureScenario()
      local queries=0
      function saved:snapshot(check)
        assert(check==false,'Unexpected full availability scan')
        queries=queries+1;return {heldRetry=SCENARIO_WAITING,readyToStart=SCENARIO_WAITING}
      end
      for _,waiting in ipairs({true,false})do
        SCENARIO_WAITING=waiting;saved.retryHold=waiting
        assert(M.hotkeyAction('retry_setup',M.hotkeyContext()))
        assert(SCENARIO_RUN==not waiting)
      end
      assert(queries==2 and GOAL_CHECKS==2 and #SCENARIO_CALLS==2)
      assert(SCENARIO_CALLS[1]=='retry' and SCENARIO_CALLS[2]=='retry')
    ''',
    'verified_reset_skips_rebuilding_the_same_presentation_and_roster':r'''
      local refreshes,scans=0,0
      parity={requestRefresh=function()refreshes=refreshes+1 end}
      function M.ensureControls()return {snapshot=function()scans=scans+1 end}end
      for _,kind in ipairs({'edit','save','start','edit','start'})do M.scenarioAction(kind,11)end
      assert(refreshes==0 and scans==0)
      M.scenarioAction('retry',11)
      assert(refreshes==0 and scans==0 and not arenaServices.retryLookups)
      SCENARIO_REJECT=true
      failed(function()M.scenarioAction('retry',11)end)
      assert(refreshes==0 and scans==0 and not arenaServices.retryLookups)
    ''',
    'passive_queue_reads_allow_retry_but_pending_commands_still_block_it':r'''
      local status={busy=true,recovering=true,pending=""}
      queue={snapshot=function()return status end}
      M.scenarioAction('retry',11);assert(SCENARIO_RUN)
      status.pending='stopping'
      failed(function()M.scenarioAction('retry',11)end)
      assert(#SCENARIO_CALLS==1)
    ''',
    'native_error_drops_scoped_lookup_cache_before_next_retry':r'''
      local saved=M.ensureScenario()
      function saved:retry()assert(arenaServices.retryLookups);error('native failure')end
      failed(function()M.scenarioAction('retry',11)end)
      assert(arenaServices.retryLookups==nil and entry.scenarioTiming.retry.failed==1)
    ''',
    'scenario_timing_is_scoped_bounded_and_preserves_native_errors':r'''
      local t=0;os.clock=function()return t end
      local saved=M.ensureScenario()
      function saved:start()t=t+.25;return true end
      function saved:retry()t=t+.5;error('restore refused',0)end
      for i=1,20 do assert(M.scenarioAction('start',11))end
      local ok,why=pcall(M.scenarioAction,'retry',11)
      assert(not ok and why=='restore refused')
      local m=entry.scenarioTiming
      assert(m.start.count==20 and m.start.maxMs==250 and m.start.failed==0)
      assert(m.retry.count==1 and m.retry.lastMs==500 and m.retry.failed==1)
      entry.world=1000
      M.scenarioAction('edit',11)
      assert(entry.scenarioTiming~=m and not entry.scenarioTiming.retry and entry.scenarioTiming.edit.count==1)
    ''',
    'scenario_host_forwards_pause_transitions_to_the_current_practice_ui': '''
      local changes={}
      practiceUI={setupPauseChanged=function(value)changes[#changes+1]=value end}
      M.ensureScenario()
      SCENARIO_DEPS.setupPauseChanged(true);SCENARIO_DEPS.setupPauseChanged(false)
      assert(changes[1]==true and changes[2]==false)
    ''',
    'combined_save_start_preflights_the_core_without_upgrading_plain_save':r'''
      prepareBot();local scenario=M.ensureScenario();local checks=0
      M.ensureBotRules().validateStart=function(_,specs)
        assert(#specs==1 and specs[1].bot_token=='bot1')
        checks=checks+1;assert(CORE_AVAILABLE,'Practice Core is unavailable');return true,true
      end
      local saved
      function scenario:save(starting)
        local specs,required=SCENARIO_DEPS.captureRules(starting)
        assert(#specs==1);saved=required;return true
      end
      failed(function()M.scenarioAction('save',11,true)end)
      assert(checks==1 and saved==nil)
      M.scenarioAction('save',11);assert(checks==1 and saved==false)
      CORE_AVAILABLE=true;M.scenarioAction('save',11,true);assert(checks==2 and saved==true)
    ''',
    'start_and_retry_require_a_goal_receiver_before_any_motion': '''
      REFUSE_GOAL=true
      for _,kind in ipairs({'start','retry'})do failed(function()M.scenarioAction(kind,11)end)end
      assert(GOAL_CHECKS==2 and #SCENARIO_CALLS==0 and #COMMANDS==0)
      REFUSE_GOAL=false;M.scenarioAction('start',11);M.scenarioAction('retry',11)
      assert(GOAL_CHECKS==4 and SCENARIO_CALLS[1]=='start' and SCENARIO_CALLS[2]=='retry')
    ''',
    'bot_cast_notice_refreshes_host_hud_without_leaking_to_guests_edits_or_next_run': r'''
      prepareBot()
      local scenario=M.ensureScenario()
      function scenario:snapshot()return {status='Drill running',paused=SCENARIO_WAITING==true} end
      local r=M.ensureBotRules()
      local initial=M.scenarioGeneration()
      r.generation=r.generation+1;assert(initial==M.scenarioGeneration())
      r.castNoticeRevision=1;r.castFailure={token='bot1',name='Octavia',slot=3,step=2}
      entry.botNames={bot1='Striker A'}
      assert(initial~=M.scenarioGeneration())
      local s=M.scenarioSnapshot();assert(s.castFailure.name=='Striker A' and s.castFailure.step==2 and s.castFailure.slot==3)
      s.castFailure.slot=4;assert(r.castFailure.slot==3)
      entry.botNames=nil;assert(M.scenarioSnapshot().castFailure.name=='Octavia')
      SCENARIO_WAITING=true;assert(not M.scenarioSnapshot().castFailure)
      SCENARIO_WAITING=false;entry.role='guest';assert(not M.scenarioSnapshot().castFailure)
      entry.role='host';r.castNoticeRevision=2;r.castFailure=nil;assert(not M.scenarioSnapshot().castFailure)
    ''',
    'host snapshots and edits do not create a receiver': '''
      M.scenarioSnapshot();M.scenarioAction('edit',11);M.scenarioAction('save',11)
      assert(GOAL_CHECKS==0)
    ''',
    'failed_pause_release_never_destroys_bot_or_its_sequence':r'''
      prepareBot();local scenario=M.ensureScenario();SCENARIO_WAITING=true
      function scenario:suspendEdit()error('Cannot resume')end
      failed(function()M.botRuleAction(8,'bot1',{},11)end)
      assert(#COMMANDS==0 and not entry.botRemoval and M.botRuleSnapshot('bot1').configured)
    ''',
    'checkpoint_survives_pending_host_busy_projection_without_retry_or_action_permissions':r'''
      local runtime=M.ensureScenario()
      function runtime:snapshot(verify)assert(verify==false);return {saved=true,waiting=true}end
      entry.botSpawn={};local snapshot=M.scenarioSnapshot()
      assert(snapshot.saved and snapshot.setupPending and snapshot.busy and not snapshot.canRetry and not snapshot.canSave)
      entry.role='guest';snapshot=M.scenarioSnapshot();assert(not snapshot.saved and not snapshot.setupPending)
    ''',
    'only_start_preflights_current_recipes_for_missing_core':r'''
      prepareBot();local checks=0
      M.ensureBotRules().validateStart=function(_,specs)
        assert(#specs==1 and specs[1].bot_token=='bot1');checks=checks+1;error('Practice Core is unavailable')
      end
      assert(#M.captureScenarioRules()==1 and checks==0)
      failed(function()M.captureScenarioRules(true)end)
      assert(checks==1 and #COMMANDS==0 and M.botRuleSnapshot('bot1').configured)
    ''',
    'fast_transition_uses_no_idle_checks_and_never_pumps_rules_or_drains_travel':r'''
      M.ensureBotRules();M.progressBotTransition();assert(CONTROL_PROGRESS==0 and PUMPS==0)
      M.spawnBot('Dubu',1,{x=10,y=0,z=0},11);assert(#COMMANDS==1 and PUMPS==0)
      assignedTravel=true;M.progressBotTransition();assignedTravel=nil;assert(CONTROL_PROGRESS==0 and entry.botSpawn)
      M.progressBotTransition();M.progressBotTransition();assert(CONTROL_PROGRESS==1 and not entry.botSpawn and PUMPS==0)
    ''',
    'clear_only_the_selected_sequence_and_keep_pawn_settings_and_saved_setup': r'''
      ROSTER[1].level=6;ROSTER[1].team=2;ROSTER[3]={token='bot2',isBot=true,ready=true,canEdit=true,name='Other'}
      M.botRuleAction(1,'bot1',rule(),11);M.botRuleAction(1,'bot2',rule(),11)
      entry.botNames={bot1='Guard'};entry.botRulePoints={bot1={x=42}};entry.botRuleErrors={bot1='Rebind'}
      M.scenarioAction('save',11);local runtime=savedSetup.runtime;local before=entry.botSpawnGeneration or 0
      assert(M.botRuleAction(12,'bot1',{},11))
      assert(not entry.botRuleErrors.bot1 and not entry.botRulePoints.bot1 and not entry.botRuleSettings.bot1)
      assert(entry.botNames.bot1=='Guard' and PAWN.position.X==650 and ROSTER[1].team==2 and ROSTER[1].level==6)
      assert(savedSetup.runtime==runtime and #SCENARIO_CALLS==1 and entry.botSpawnGeneration>before)
      assert(not M.botRuleSnapshot('bot1').hasRecipe and M.botRuleSnapshot('bot2').configured)
      assert(#COMMANDS==1 and COMMANDS[1].kind=='retireBot' and COMMANDS[1].token=='bot1')
    ''',
    'clear_requires_live_editable_bot_and_current_authority':r'''
      prepareBot();local function reject()failed(function()M.botRuleAction(12,'bot1',{},11)end)end
      entry.role='guest';reject();entry.role='host';entry.botRemoval={};reject();entry.botRemoval=nil
      ROSTER[1].ready=false;reject();ROSTER[1].ready=true;ROSTER[1].canEdit=false;reject();ROSTER[1].canEdit=true
      failed(function()M.botRuleAction(12,'bot1',{},10)end)
      assert(#COMMANDS==0 and M.botRuleSnapshot('bot1').configured)
    ''',
    'removal_refused_during_cast_does_not_retire_the_existing_sequence':r'''
      prepareBot();REJECT_REMOVAL=true;failed(function()M.botRuleAction(8,'bot1',{},11)end)
      assert(#COMMANDS==0 and not entry.botRemoval and M.botRuleSnapshot('bot1').configured)
    ''',
    'blocked_duplicate_keeps_its_name_level_and_recipe_and_selects_the_new_pawn_for_correction':r'''
      ROSTER[1].characterId='Dubu';ROSTER[1].team=2;ROSTER[1].level=8;ROSTER[1].name='Guard'
      prepareBot();entry.lastCreatedBot='bot1';M.ensureScenario();SCENARIO_WAITING=true
      M.botRuleAction(11,'bot1',{x=500,y=100,z=90},11)
      assert(not entry.lastCreatedBot and entry.botSpawn)
      BLOCK_POINT=true;SPAWN_TOKEN='bot2';ROSTER[3]={token='bot2',isBot=true,ready=true,canEdit=true,name='Dubu'}
      M.progressSetup();assert(SCENARIO_WAITING and entry.lastCreatedBot=='bot2' and entry.botSetupStatus:find('blocked',1,true))
      assert(entry.botNames.bot2=='Guard 2' and M.botRuleSnapshot('bot2').configured)
      assert(COMMANDS[2].kind=='level' and COMMANDS[2].level==8 and COMMANDS[3].kind=='place')
      assert(entry.botAssets.bot2 and RETIRES==0)
    ''',
    'immediate_asset_poll_failure_has_no_native_spawn_or_stale_created_token':r'''
      entry.lastCreatedBot='bot1';assetWarmup.poll=function()error('Asset unavailable')end
      M.spawnBot('Dubu',1,{x=1,y=2,z=3},11)
      assert(not entry.lastCreatedBot and not entry.botSpawn and not entry.pendingSpawnAssets)
      assert(#COMMANDS==0 and RETIRES==1 and entry.botSetupStatus:find('assets',1,true))
    ''',
    'guest_bot_snapshot_does_not_resolve_authoritative_preview_actor': r'''
      entry.role='guest'
      M.ensureControls().resolveTarget=function()error('Authority-only target resolver')end
      local row=M.botRuleSnapshot('bot1')
      assert(row.allowed and not row.canManageShared and row.pawn==nil and row.core==nil
        and row.previewRadius==nil and #CONFIGURES==0 and #COMMANDS==0)
    ''',
    'scene_placement_routes_exact_receipt_without_bot_configuration': r'''
      M.ensureScenario();SCENARIO_WAITING=true
      local context=M.scenePlacementContext('self',11);assert(context.receipt==42 and context.pawn==PAWN)
      M.placeScene(12,'self',{x=10,y=20,z=0,receipt=context.receipt},11)
      context=M.scenePlacementContext('core',11);M.placeScene(13,'core',{x=30,y=40,z=0,receipt=context.receipt},11)
      assert(SCENARIO_CALLS[1]=='context:self' and SCENARIO_CALLS[2]=='place:12:self'
        and SCENARIO_CALLS[3]=='context:core' and SCENARIO_CALLS[4]=='place:13:core')
      assert(SCENE_POINT.x==30 and SCENE_POINT.receipt==42 and entry.botSpawnGeneration==2 and #CONFIGURES==0 and #COMMANDS==0)
    ''',
    'scene_placement_refuses_guests_old_revisions_and_pending_changes': r'''
      M.ensureScenario();SCENARIO_WAITING=true
      local function both()
        failed(function()M.scenePlacementContext('self',11)end)
        failed(function()M.placeScene(12,'self',{x=10,y=20,z=0,receipt=42},11)end)
      end
      entry.role='guest';both();entry.role='host';state.revision=12;both();state.revision=11
      for _,field in ipairs({'mapSelection','visualPending','characterSelection','botSelection','botSpawn'})do entry[field]={};both();entry[field]=nil end
      assignedTravel=true;both();assignedTravel=false
      queue={snapshot=function()return {busy=true}end};both()
      assert(#SCENARIO_CALLS==0 and entry.botSpawnGeneration==nil)
    ''',
    'scene_placement_requires_owned_pause_and_valid_confirmation_receipt': r'''
      M.ensureScenario();failed(function()M.scenePlacementContext('self',11)end)
      SCENARIO_WAITING=true;failed(function()M.placeScene(12,'self',{x=10,y=20,z=0,receipt=41},11)end)
      failed(function()M.placeScene(99,'self',{x=10,y=20,z=0,receipt=42},11)end)
      assert(#SCENARIO_CALLS==0 and entry.botSpawnGeneration==nil)
    ''',
    'move_destination_appends_without_teleporting_or_casting': r'''
      M.ensureScenario();SCENARIO_WAITING=true
      local r=rule();r.steps={};r.sequenceIndex=0;r.x=800;r.y=-200;r.z=90
      M.botRuleAction(10,'bot1',r,11)
      assert(#CONFIGURES==1 and #COMMANDS==0 and SCENARIO_WAITING)
      local step=CONFIGURES[1].steps[1]
      assert(step.kind=='move' and step.point.x==800 and step.point.y==-200 and step.point.z==90)
      assert(M.botRuleSnapshot('bot1').configured and #entry.botRuleSettings.bot1.steps==1)
    ''',
    'move_destination_edit_detaches_waypoint_and_preserves_other_steps': r'''
      local r=rule();r.steps={{kind='move',point={x=100,y=20,z=90}},
        {kind='wait',seconds=.2},{kind='action',action_slot=1,target_kind='participant',target_token='self'}}
      M.botRuleAction(1,'bot1',r,11);local before=entry.botRuleSettings.bot1.steps
      local edit=rule();edit.sequenceIndex=1;edit.x=500;edit.y=40;edit.z=90
      M.botRuleAction(10,'bot1',edit,11)
      local after=entry.botRuleSettings.bot1.steps
      assert(after~=before and before[1].point.x==100 and after[1].point.x==500
        and after[2].kind=='wait' and after[2].seconds==.2 and after[3].action_slot==1 and #COMMANDS==0)
      local saved=M.captureScenarioRules();M.restoreScenarioRules(saved,false)
      assert(M.botRuleSnapshot('bot1').steps[1].point.x==500 and not M.ensureBotRules().restoredArm)
    ''',
    'invalid_move_destination_or_stale_step_preserves_recipe': r'''
      local r=rule();r.steps={{kind='move',point={x=100,y=20,z=90}}}
      M.botRuleAction(1,'bot1',r,11);local before=entry.botRuleSettings.bot1
      for _,index in ipairs({-1,.5,2})do
        local edit=rule();edit.sequenceIndex=index;edit.x=1;edit.y=2;edit.z=90
        failed(function()M.botRuleAction(10,'bot1',edit,11)end)
      end
      local edit=rule();edit.sequenceIndex=1;edit.x=0/0;edit.y=2;edit.z=90
      failed(function()M.botRuleAction(10,'bot1',edit,11)end)
      assert(entry.botRuleSettings.bot1==before and #CONFIGURES==1 and #COMMANDS==0)
    ''',
    'guest_cannot_add_waypoint_or_duplicate_bot': r'''
      entry.role='guest';local r=rule();r.steps={};r.sequenceIndex=0;r.x=1;r.y=2;r.z=90
      failed(function()M.botRuleAction(10,'bot1',r,11)end)
      failed(function()M.botRuleAction(11,'bot1',r,11)end)
      assert(#CONFIGURES==0 and #COMMANDS==0 and entry.botSpawn==nil and PREPARES==0)
    ''',
    'duplicate_restores_named_level_team_and_detached_ordered_recipe_disarmed': r'''
      ROSTER[1].characterId='Dubu';ROSTER[1].team=2;ROSTER[1].level=8;ROSTER[1].name='Defender'
      local r=rule();r.steps={{kind='move',point={x=400,y=20,z=90}},
        {kind='wait',seconds=.2},{kind='action',action_slot=1,target_kind='participant',target_token='self'}}
      M.botRuleAction(1,'bot1',r,11);local source=entry.botRuleSettings.bot1.steps
      M.ensureScenario();SCENARIO_WAITING=true
      M.botRuleAction(11,'bot1',{x=900,y=-300,z=90},11)
      assert(entry.botSpawn.duplicate.name=='Defender 2' and not SCENARIO_WAITING and #CONFIGURES==1)
      assert(entry.botSpawn.duplicate.settings.steps~=source
        and entry.botSpawn.duplicate.settings.steps[1].point~=source[1].point)
      SPAWN_TOKEN='bot2';ROSTER[#ROSTER+1]={token='bot2',isBot=true,ready=true,canEdit=true,name='Dubu'}
      M.progressSetup();M.progressSetup();M.progressSetup()
      assert(entry.botSpawn==nil and SCENARIO_WAITING and entry.lastCreatedBot=='bot2')
      assert(entry.botNames.bot2=='Defender 2' and #CONFIGURES==2 and CONFIGURES[2].bot_token=='bot2')
      local found=false
      for _,command in ipairs(COMMANDS)do
        assert(command.kind~='arm' and command.kind~='run')
        if command.kind=='level' then found=command.token=='bot2' and command.level==8 end
      end
      assert(found and M.botRuleSnapshot('bot2').state=='disarmed')
      entry.botRuleSettings.bot2.steps[1].point.x=999;assert(source[1].point.x==400)
    ''',
    'duplicate_preserves_legacy_marked_aim_across_new_token': r'''
      ROSTER[1].characterId='Dubu';ROSTER[1].team=1;ROSTER[1].level=3
      local r=rule();r.x=120;r.y=240;r.z=90;M.botRuleAction(5,'bot1',r,11)
      M.botRuleAction(11,'bot1',{x=900,y=-300,z=90},11)
      SPAWN_TOKEN='bot2';ROSTER[#ROSTER+1]={token='bot2',isBot=true,ready=true,canEdit=true,name='Dubu'}
      M.progressSetup();M.progressSetup();M.progressSetup()
      local copy=M.botRuleSnapshot('bot2')
      assert(copy.configured and copy.target==2 and #copy.steps==1 and copy.steps[1].kind=='action'
        and copy.steps[1].target_kind=='point' and copy.steps[1].point.x==120 and copy.steps[1].point.y==240)
      assert(CONFIGURES[2].steps[1].point~=entry.botRulePoints.bot1)
      M.botRuleAction(2,'bot2',rule(),11)
      assert(CONFIGURES[3].steps[1].point.x==120 and COMMANDS[#COMMANDS].kind=='run')
    ''',
    'duplicate_rejected_recipe_remains_editable_and_blocks_start': r'''
      ROSTER[1].characterId='Dubu';ROSTER[1].team=1;ROSTER[1].level=3
      local r=rule();r.steps={{kind='move',point={x=400,y=20,z=90}},{kind='wait',seconds=.3}}
      M.botRuleAction(1,'bot1',r,11);M.botRuleAction(11,'bot1',{x=900,y=-300,z=90},11)
      SPAWN_TOKEN='bot2';ROSTER[#ROSTER+1]={token='bot2',isBot=true,ready=true,canEdit=true,name='Dubu'}
      CONFIGURE_FAIL=true;M.progressSetup();M.progressSetup();M.progressSetup()
      local copy=M.botRuleSnapshot('bot2')
      assert(not copy.configured and copy.hasRecipe and #copy.steps==2 and copy.steps[1].kind=='move')
      failed(M.captureScenarioRules)
      for _,command in ipairs(COMMANDS)do assert(command.kind~='arm' and command.kind~='run')end
    ''',
    'duplicate_respects_native_bot_capacity_before_preparation': r'''
      ROSTER[1].characterId='Dubu';ROSTER[1].team=1;ROSTER[1].level=3;FULL=true
      failed(function()M.botRuleAction(11,'bot1',{x=900,y=-300,z=90},11)end)
      assert(entry.botSpawn==nil and PREPARES==0 and #COMMANDS==0 and #CONFIGURES==0)
    ''',
    'duplicate_and_move_reject_nil_requests_and_pending_native_replacements': r'''
      failed(function()M.botRuleAction(11,'bot1',nil,11)end)
      failed(function()M.botRuleAction(10,'bot1',nil,11)end)
      for _,field in ipairs({'botSelection','botSpawn','characterSelection','mapSelection','visualPending'})do
        entry[field]={}
        local r=rule();r.steps={};r.sequenceIndex=0;r.x=1;r.y=2;r.z=90
        failed(function()M.botRuleAction(10,'bot1',r,11)end)
        failed(function()M.botRuleAction(11,'bot1',r,11)end)
        entry[field]=nil
      end
      entry.stage='returning'
      failed(function()M.botRuleAction(11,'bot1',{x=1,y=2,z=90},11)end)
      assert(entry.botSpawn==nil and PREPARES==0 and #COMMANDS==0 and #CONFIGURES==0)
    ''',
    'bot_character_change_rebuilds_same_sequence_only_after_native_ready_without_running': r'''
      local r=rule();r.steps={{kind='action',action_slot=3,target_kind='point',point={x=12,y=23,z=90}},
        {kind='wait',seconds=.75},{kind='action',action_slot=1,target_kind='core'}}
      M.botRuleAction(1,'bot1',r,11);local saved=entry.botRuleSettings.bot1.steps
      M.chooseBotCharacter('bot1','Dubu',11)
      local pending=M.botRuleSnapshot('bot1');assert(pending.configured and pending.hasRecipe and #pending.steps==3)
      assert(#CONFIGURES==1 and #COMMANDS==0)
      M.progressSetup();assert(entry.botSelection and #CONFIGURES==1 and COMMANDS[1].kind=='retireBot')
      M.progressSetup();assert(entry.botSelection==nil and #CONFIGURES==2)
      local spec=CONFIGURES[2];assert(#spec.steps==3 and spec.steps[1].action_slot==3 and spec.steps[1].point.x==12
        and spec.steps[2].seconds==.75 and spec.steps[3].action_slot==1 and spec.steps~=saved)
      local row=M.botRuleSnapshot('bot1');assert(row.configured and row.hasRecipe and row.state=='disarmed')
      for _,command in ipairs(COMMANDS)do assert(command.kind~='arm' and command.kind~='run')end
      assert(#M.captureScenarioRules()==1 and entry.botRuleErrors.bot1==nil)
    ''',
    'empty_bot_character_change_never_invents_a_rule': r'''
      M.chooseBotCharacter('bot1','Dubu',11);M.progressSetup();M.progressSetup()
      local row=M.botRuleSnapshot('bot1');assert(not row.configured and not row.hasRecipe and row.steps==nil)
      assert(#CONFIGURES==0 and FACTORY_COUNT==1 and entry.botRuleErrors==nil)
      assert(#COMMANDS==2 and COMMANDS[1].kind=='chooseBotCharacter' and COMMANDS[2].kind=='place')
    ''',
    'bot_character_change_retains_floor_position_and_yaw_with_new_capsule_height': r'''
      entry.botNames={bot1='Left defender'};ROSTER[1].team=2;ROSTER[1].level=8
      M.ensureScenario();SCENARIO_WAITING=true
      M.chooseBotCharacter('bot1','Dubu',11);entry.pendingBotAssets.ready=false
      M.progressSetup();M.progressSetup()
      assert(SCENARIO_WAITING and #COMMANDS==0 and #SCENARIO_CALLS==0)
      assert(entry.botSelection.point.z==100 and entry.botSelection.yaw==47)
      entry.pendingBotAssets.ready=true;M.progressSetup()
      assert(not SCENARIO_WAITING and SCENARIO_CALLS[1]=='suspend' and PAWN.position.X==1495)
      M.progressSetup();M.progressSetup()
      assert(PAWN.position.X==650 and PAWN.position.Y==350 and PAWN.position.Z==177 and PAWN.yaw==47)
      assert(SCENARIO_WAITING and SCENARIO_CALLS[2]=='edit' and entry.botNames.bot1=='Left defender')
      assert(ROSTER[1].team==2 and ROSTER[1].level==8 and #CONFIGURES==0)
    ''',
    'blocked_character_placement_is_reported_and_never_silently_configured': r'''
      M.botRuleAction(1,'bot1',rule(),11);M.chooseBotCharacter('bot1','Dubu',11)
      M.progressSetup();PLACEMENT_REJECT=true;M.progressSetup()
      assert(entry.botSelection==nil and #CONFIGURES==1)
      assert(entry.botRuleErrors.bot1:find('could not fit',1,true))
      failed(M.captureScenarioRules)
    ''',
    'rejected_character_rebuild_retains_editable_recipe_blocks_start_and_clears_on_correction': r'''
      local r=rule();r.steps={{kind='action',action_slot=3,target_kind='core'},{kind='wait',seconds=.2}}
      M.botRuleAction(1,'bot1',r,11);local saved=entry.botRuleSettings.bot1
      M.chooseBotCharacter('bot1','Dubu',11);M.progressSetup();CONFIGURE_FAIL=true;M.progressSetup()
      local row=M.botRuleSnapshot('bot1');assert(not row.configured and row.hasRecipe and #row.steps==2
        and row.status:find('Sequence needs review after character change',1,true)
        and row.status:find('Unsupported action',1,true) and entry.botRuleSettings.bot1==saved)
      local ok,err=pcall(M.captureScenarioRules);assert(not ok and tostring(err):find('Review this bot',1,true))
      ok,err=pcall(function()M.botRuleAction(2,'bot1',saved,11)end)
      assert(not ok and tostring(err):find('Add an action to this bot first',1,true) and #CONFIGURES==1)
      CONFIGURE_FAIL=false;M.botRuleAction(1,'bot1',saved,11)
      assert(M.botRuleSnapshot('bot1').configured and entry.botRuleErrors.bot1==nil and #M.captureScenarioRules()==1)
      for _,command in ipairs(COMMANDS)do assert(command.kind~='arm' and command.kind~='run')end
    ''',
    'partial_native_rebuild_failure_cannot_masquerade_as_configured': r'''
      M.botRuleAction(1,'bot1',rule(),11);local runtime=M.ensureBotRules();local configure=runtime.configure
      M.chooseBotCharacter('bot1','Dubu',11);M.progressSetup()
      runtime.configure=function(self,spec)configure(self,spec);error('New ability requires hold input')end
      M.progressSetup();assert(runtime.configs.bot1~=nil)
      local row=M.botRuleSnapshot('bot1');assert(not row.configured and row.hasRecipe and row.status:find('hold input',1,true))
      failed(M.captureScenarioRules);failed(function()M.botRuleAction(2,'bot1',rule(),11)end)
      for _,command in ipairs(COMMANDS)do assert(command.kind~='arm' and command.kind~='run')end
    ''',
    'failed_native_character_selection_keeps_start_blocked_until_bot_removed': r'''
      M.botRuleAction(1,'bot1',rule(),11);M.chooseBotCharacter('bot1','Dubu',11)
      SELECTION_FAIL=true;M.progressSetup();assert(entry.botSelection==nil)
      local row=M.botRuleSnapshot('bot1');assert(not row.configured and row.hasRecipe
        and row.status:find('Character could not initialize',1,true))
      failed(M.captureScenarioRules);M.botRuleAction(8,'bot1',{},11)
      M.progressSetup()
      assert(entry.botRuleErrors.bot1==nil and entry.botRuleSettings.bot1==nil and #M.captureScenarioRules()==0)
    ''',
    'asset_preparation_failure_before_replacement_keeps_current_bot_configured': r'''
      M.botRuleAction(1,'bot1',rule(),11);assetWarmup.begin=function()error('Assets unavailable')end
      failed(function()M.chooseBotCharacter('bot1','Dubu',11)end)
      assert(entry.botSelection==nil and M.botRuleSnapshot('bot1').configured)
      assert(#M.captureScenarioRules()==1 and entry.botRuleSettings.bot1 and not entry.botRuleErrors)
    ''',
    'asset_poll_failure_keeps_the_previous_bot_and_sequence':r'''
      prepareBot();M.chooseBotCharacter('bot1','Dubu',11);assetWarmup.poll=function()error('No assets')end
      M.progressSetup();assert(entry.botSelection==nil and #COMMANDS==0 and RETIRES==1)
      assert(#M.captureScenarioRules()==1 and M.botRuleSnapshot('bot1').configured)
    ''',
    'native_preflight_refusal_keeps_bot_and_its_sequence':r'''
      prepareBot();M.ensureScenario();SCENARIO_WAITING=true;REJECT_SELECTION=true
      M.chooseBotCharacter('bot1','Dubu',11);M.progressSetup()
      assert(not entry.botSelection and #COMMANDS==0 and RETIRES==1 and SCENARIO_WAITING)
      assert(#M.captureScenarioRules()==1 and M.botRuleSnapshot('bot1').configured)
    ''',
    'unconfigured_snapshot_stays_false_with_empty_or_other_bot_runtime': "local row=M.botRuleSnapshot('bot1');assert(row.configured==false and row.steps==nil and FACTORY_COUNT==0);local runtime=M.ensureBotRules();assert(M.botRuleSnapshot('bot1').configured==false);runtime.configs.bot2={bot_token='bot2'};assert(M.botRuleSnapshot('bot1').configured==false and #CONFIGURES==0 and #COMMANDS==0 and entry.botRuleSettings==nil)",
    'saved_recipe_is_editable_but_not_reported_as_native_configuration': "local r=rule();r.steps={{kind='action',action_slot=3,target_kind='core'},{kind='wait',seconds=.4}};entry.botRuleSettings={bot1=r};local row=M.botRuleSnapshot('bot1');assert(row.configured==false and row.hasRecipe==true and #row.steps==2 and row.steps[1].action_slot==3 and FACTORY_COUNT==0 and #CONFIGURES==0 and #COMMANDS==0)",
    'accepted_configuration_sets_flag_and_runtime_only_recipe_remains_visible': "local r=rule();r.steps={{kind='action',action_slot=1,target_kind='core'},{kind='wait',seconds=.2},{kind='action',action_slot=3,target_kind='participant',target_token='self'}};M.botRuleAction(1,'bot1',r,11);assert(M.botRuleSnapshot('bot1').configured==true);entry.botRuleSettings=nil;local row=M.botRuleSnapshot('bot1');assert(row.configured==true and #row.steps==3 and row.steps[2].seconds==.2 and row.steps[3].action_slot==3 and #CONFIGURES==1 and #COMMANDS==0)",
    'run_cannot_implicitly_configure_new_bot_even_with_valid_submitted_steps': "local r=rule();local steps={{kind='action',action_slot=1,target_kind='core'}};r.steps=steps;local ok,err=pcall(function()M.botRuleAction(2,'bot1',r,11)end);assert(not ok and tostring(err):find('Add an action to this bot first',1,true));assert(r.steps==steps and #CONFIGURES==0 and #COMMANDS==0 and entry.botRuleSettings==nil and M.botRuleSnapshot('bot1').configured==false)",
    'start_shortcut_while_running_is_a_noop_without_cast': "M.botRuleSnapshot('bot1');assert(M.hotkeyAction('run_bot_rule',M.hotkeyContext())==false);assert(#SCENARIO_CALLS==0);assert(#CONFIGURES==0 and #COMMANDS==0 and entry.botRuleSettings==nil)",
    'configured_run_preserves_all_sequence_steps_and_detaches_marked_point': "local r=rule();r.steps={{kind='action',action_slot=3,target_kind='point',point={x=12,y=23,z=90}},{kind='wait',seconds=.75},{kind='action',action_slot=1,target_kind='core'}};M.botRuleAction(1,'bot1',r,11);local saved=entry.botRuleSettings.bot1.steps;M.botRuleAction(2,'bot1',rule(),11);local current=entry.botRuleSettings.bot1.steps;assert(#CONFIGURES==2 and #COMMANDS==1 and COMMANDS[1].kind=='run' and M.botRuleSnapshot('bot1').configured==true);assert(#current==3 and current[1].action_slot==3 and current[1].point.x==12 and current[2].seconds==.75 and current[3].action_slot==1 and current[3].target_kind=='core');assert(current~=saved and current[1].point~=saved[1].point);current[1].point.x=99;assert(saved[1].point.x==12)",
    'paused_setup_allows_recipe_edits_but_never_runs_before_start': "M.ensureScenario();SCENARIO_WAITING=true;M.botRuleAction(1,'bot1',rule(),11);assert(#CONFIGURES==1 and #COMMANDS==0);failed(function()M.botRuleAction(2,'bot1',rule(),11)end);assert(M.hotkeyAction('run_bot_rule',M.hotkeyContext()));assert(#CONFIGURES==1 and #COMMANDS==0);M.hotkeyAction('retry_setup',M.hotkeyContext());assert(SCENARIO_CALLS[1]=='start' and SCENARIO_CALLS[2]=='retry')",
    'paused_setup_allows_placement_team_resources_and_rule_stop': "M.ensureScenario();SCENARIO_WAITING=true;local r=rule();r.x=10;r.y=20;r.z=0;M.botRuleAction(4,'bot1',r,11);M.botRuleAction(7,'bot1',{team=1},11);for _,kind in ipairs({'switch_team','reset_cooldowns','fill_energy','respawn_core','stop_bot_rules'})do M.hotkeyAction(kind,M.hotkeyContext())end;assert(NOTE.kind=='position' and NOTE.token=='bot1' and #CONFIGURES==0 and #COMMANDS==8 and COMMANDS[1].kind=='place' and COMMANDS[3].kind=='botTeam' and COMMANDS[8].kind=='stopAll')",
    'paused_spawn_releases_only_for_pending_initialization_then_reholds': "M.ensureScenario();SCENARIO_WAITING=true;M.prepareBotSpawn('Dubu',1,11);assert(SCENARIO_WAITING and #SCENARIO_CALLS==0);entry.pendingSpawnAssets.ready=false;M.spawnBot('Dubu',1,{x=0,y=0,z=0},11);M.progressSetup();assert(SCENARIO_WAITING and #SCENARIO_CALLS==0);entry.pendingSpawnAssets.ready=true;M.progressSetup();assert(not SCENARIO_WAITING and SCENARIO_CALLS[1]=='suspend');M.progressSetup();assert(SCENARIO_WAITING and SCENARIO_CALLS[2]=='edit' and savedSetup.resumeAfterChange==nil and #CONFIGURES==0)",
    'selected_sequence_point_inherits_recipe_before_editing_later_step': "local r=rule();r.steps={{kind='action',action_slot=1,target_kind='core'},{kind='action',action_slot=3,target_kind='core'}};M.botRuleAction(1,'bot1',r,11);local old=entry.botRuleSettings.bot1.steps;local point=rule();point.sequenceIndex=2;point.x=10;point.y=20;point.z=0;M.botRuleAction(5,'bot1',point,11);assert(CONFIGURES[2].steps[2].target_kind=='point' and CONFIGURES[2].steps[2].point.x==10 and CONFIGURES[2].steps[1].target_kind=='core' and old[2].target_kind=='core')",
    'rejected_recipe_edit_does_not_overwrite_accepted_ui_settings': "local r=rule();r.steps={{kind='action',action_slot=1,target_kind='core'}};M.botRuleAction(1,'bot1',r,11);local old=entry.botRuleSettings.bot1;CONFIGURE_FAIL=true;r.actionSlot=3;r.steps={{kind='wait',seconds=.5}};failed(function()M.botRuleAction(1,'bot1',r,11)end);assert(entry.botRuleSettings.bot1==old and old.actionSlot==0 and old.steps[1].kind=='action')",
    'host_can_name_same_character_bots_without_configuring_or_casting': "M.ensureScenario();SCENARIO_WAITING=true;M.botRuleAction(9,'bot1',{name='  Left defender  '},11);assert(entry.botNames.bot1=='Left defender' and #CONFIGURES==0 and #COMMANDS==0 and entry.botSpawnGeneration==1)",
    'invalid_or_guest_bot_names_cannot_modify_shared_identity': "for _,name in ipairs({'',string.rep('a',33),'Bad\\nName'})do failed(function()M.botRuleAction(9,'bot1',{name=name},11)end)end;entry.role='guest';failed(function()M.botRuleAction(9,'bot1',{name='Other'},11)end);assert(entry.botNames==nil and #CONFIGURES==0)",
    'held_setup_does_not_mutate_inspection_and_restoration_routes': "M.ensureScenario();SCENARIO_WAITING=true;local row=M.botRuleSnapshot('bot1');assert(row.token=='bot1');M.restoreScenarioRules({},false);assert(M.ensureBotRules().restoredArm==false);SCENARIO_WAITING=false;M.botRuleAction(1,'bot1',rule(),11);assert(#CONFIGURES==1)",
    'pending_pause_cleanup_blocks_changes_but_preserves_recovery_action': "M.ensureScenario();SCENARIO_CLEANUP=true;failed(function()M.botRuleAction(1,'bot1',rule(),11)end);M.scenarioAction('save',11);assert(SCENARIO_CALLS[1]=='save' and #CONFIGURES==0)",
    'scenario_restores_saved_rule_a_after_edit_b_in_runtime_ui_and_marked_point': "local a=rule();a.actionSlot=1;a.trigger=1;a.delay=.35;a.x=10;a.y=20;a.z=0;M.botRuleAction(5,'bot1',a,11);local saved=M.captureScenarioRules();assert(saved[1].ui.trigger==1 and saved[1].point.x==10);local b=rule();b.actionSlot=3;b.x=300;b.y=400;b.z=0;M.botRuleAction(5,'bot1',b,11);M.restoreScenarioRules(saved,true);local runtime=M.ensureBotRules();local ui=M.botRuleSnapshot('bot1');assert(runtime.configs.bot1.action_slot==3 and runtime.configs.bot1.point.x==10 and runtime.restoredArm and ui.actionSlot==1 and ui.trigger==1 and ui.delay==.35 and ui.target==2 and entry.botRulePoints.bot1.x==10);assert(not M.hotkeyAction('run_bot_rule',M.hotkeyContext()));assert(runtime.configs.bot1.action_slot==3 and runtime.configs.bot1.point.x==10)",
    'scenario_capture_ui_values_are_detached_from_later_edits': "local r=rule();r.actionSlot=2;r.trigger=3;r.target=1;r.reactionMs=125;M.botRuleAction(1,'bot1',r,11);local saved=M.captureScenarioRules();entry.botRuleSettings.bot1.actionSlot=3;entry.botRuleSettings.bot1.reactionMs=999;assert(saved[1].ui.actionSlot==2 and saved[1].ui.reactionMs==125 and saved[1].action_slot==2)",
    'scenario_restore_removes_post_save_configuration_and_marked_points': "M.botRuleAction(1,'bot1',rule(),11);local saved=M.captureScenarioRules();ROSTER[#ROSTER+1]={token='bot2',isBot=true,ready=true,canEdit=true,name='Second'};local later=rule();later.x=99;later.y=30;later.z=0;M.botRuleAction(5,'bot2',later,11);entry.botRulePoints.bot1={x=1,y=2,z=0};M.restoreScenarioRules(saved,false);assert(entry.botRuleSettings.bot1 and entry.botRuleSettings.bot2==nil and entry.botRulePoints.bot1==nil and entry.botRulePoints.bot2==nil and M.ensureBotRules().configs.bot2==nil and not M.ensureBotRules().restoredArm)",
    'scenario_failed_rule_restore_does_not_publish_saved_ui_or_points': "local a=rule();a.x=1;a.y=2;a.z=0;M.botRuleAction(5,'bot1',a,11);local saved=M.captureScenarioRules();local b=rule();b.actionSlot=3;b.x=90;b.y=100;b.z=0;M.botRuleAction(5,'bot1',b,11);local settings,points=entry.botRuleSettings,entry.botRulePoints;RESTORE_FAIL=true;failed(function()M.restoreScenarioRules(saved,true)end);assert(entry.botRuleSettings==settings and entry.botRulePoints==points and settings.bot1.actionSlot==3 and points.bot1.x==90)",
    'scenario_restore_without_ui_metadata_projects_native_slot_and_timing': "M.restoreScenarioRules({{bot_token='bot1',action_slot=2,target_kind='core',trigger_kind='core_exit_warning',trigger_slot=3,delay=0,exit_lead=.025}},true);local ui=M.botRuleSnapshot('bot1');assert(ui.actionSlot==2 and ui.target==1 and ui.trigger==4 and ui.triggerSlot==1 and ui.reactionMs==0 and ui.exitLeadMs==25)",
    'scenario_routes_require_current_host_and_revision': "entry.role='guest';failed(function()M.scenarioAction('save',11)end);local snapshot=M.scenarioSnapshot();assert(not snapshot.canSave and SCENARIO_FACTORY_COUNT==0);entry.role='host';failed(function()M.scenarioAction('retry',10)end);assert(SCENARIO_FACTORY_COUNT==0 and #SCENARIO_CALLS==0)",
    'scenario_scope_changes_retire_previous_runtime_and_bind_coordinator_rule_routes': "M.scenarioAction('save',11);assert(SCENARIO_FACTORY_COUNT==1 and SCENARIO_DEPS.captureRules==M.captureScenarioRules and SCENARIO_DEPS.restoreRules==M.restoreScenarioRules);party.key='host';M.ensureScenario();assert(SCENARIO_FACTORY_COUNT==2 and SCENARIO_CALLS[2]=='stop:Practice scope changed')",
    'six menu shortcuts route only to the current local picker': '''
        local ctx=M.hotkeyContext()
        for _,action in ipairs({'open_strikers','open_awakenings','open_maps','open_bot_studio','open_players','open_train'})do
            practiceUI={openShortcut=function(kind,current)
                assert(kind==action and current.token==ctx.token and current.revision==11)
                assert(current.canEditArena and current.world==WORLD and current.pc==PC)
                return true
            end}
            assert(M.hotkeyAction(action,ctx)==true)
        end
        assert(#SCENARIO_CALLS==0 and #COMMANDS==0)
    ''',
    'menus recheck current authority on host loss': '''
        local ctx=M.hotkeyContext()
        entry.role='guest'
        practiceUI={openShortcut=function(kind,current)
            assert(not current.canEditArena and (kind=='open_strikers' or kind=='open_awakenings' or kind=='open_players'))
            return true
        end}
        for _,action in ipairs({'open_maps','open_bot_studio','open_train'})do assert(M.hotkeyAction(action,ctx)==false) end
        for _,action in ipairs({'open_strikers','open_awakenings','open_players'})do assert(M.hotkeyAction(action,ctx)==true) end
        assert(#SCENARIO_CALLS==0 and #COMMANDS==0)
    ''',
    'menu key never targets a traveling or replaced session': '''
        local ctx=M.hotkeyContext()
        practiceUI={openShortcut=function()error("wrong session")end}
        for _,field in ipairs({'botSpawn','botSelection','botRemoval','visualPending','mapSelection','characterSelection'})do
            entry[field]=true;assert(not M.hotkeyContext());entry[field]=nil
        end
        state.revision=12
        local ok,msg=pcall(M.hotkeyAction,'open_players',ctx)
        assert(not ok and tostring(msg):find("Shortcut session changed",1,true))
    ''',
    'retry_hotkey_repeats_held_reset_and_only_start_hotkey_releases_it': "local ctx=M.hotkeyContext();M.hotkeyAction('retry_setup',ctx);assert(SCENARIO_CALLS[1]=='retry');SCENARIO_WAITING=true;SCENARIO_HELD_RETRY=true;M.ensureScenario().retryHold=true;M.hotkeyAction('retry_setup',ctx);assert(SCENARIO_CALLS[2]=='retry' and not SCENARIO_RUN);M.hotkeyAction('run_bot_rule',ctx);assert(SCENARIO_CALLS[3]=='start' and #COMMANDS==0)",
    'scenario_hotkey_rejects_guest_and_changed_session_before_reset': "entry.role='guest';failed(function()M.hotkeyAction('retry_setup',M.hotkeyContext())end);assert(#SCENARIO_CALLS==0);entry.role='host';local ctx=M.hotkeyContext();state.revision=12;failed(function()M.hotkeyAction('retry_setup',ctx)end);assert(#SCENARIO_CALLS==0)",
    'scenario_busy_and_matchmaking_handoff_do_not_reset': "for _,key in ipairs({'mapSelection','characterSelection','botSelection','botSpawn','visualPending','configurationFailed'})do entry[key]={};failed(function()M.scenarioAction('retry',11)end);entry[key]=nil end;assignedTravel=true;failed(function()M.scenarioAction('retry',11)end);assert(#SCENARIO_CALLS==0)",
    'scenario_domain_failure_propagates_without_success_return': "SCENARIO_REJECT=true;failed(function()M.scenarioAction('retry',11)end);assert(SCENARIO_CALLS[1]=='retry')",
    'scenario_sequence_refusal_carries_exact_bot_without_changing_scene_or_recipe': r'''
      M.botRuleAction(1,'bot1',rule(),11)
      local accepted=entry.botRuleSettings;local rules=M.ensureBotRules().configs
      entry.botRuleErrors={bot2='Sequence needs review after character change: Step 7: Unsupported action',bot1='Sequence needs review after character change: Unsupported range'}
      local errors=entry.botRuleErrors
      local runtime=M.ensureScenario();local checkpoint={saved=true};runtime.checkpoint=checkpoint;SCENARIO_WAITING=true
      for _,kind in ipairs({'start','retry','save'})do
       runtime[kind]=function()return pcall(M.captureScenarioRules)end
       failed(function()M.scenarioAction(kind,11)end)
       local failure=M.scenarioFailure(11)
       assert(failure.botToken=='bot1' and failure.reason=='sequence_after_character_change' and failure.revision==11 and failure.stepIndex==nil and failure.problem==nil)
       failure.botToken='tampered';assert(M.scenarioFailure(11).botToken=='bot1')
       assert(runtime.checkpoint==checkpoint and SCENARIO_WAITING and entry.botRuleSettings==accepted and entry.botRuleErrors==errors and M.ensureBotRules().configs==rules)
      end
      assert(#CONFIGURES==1 and #COMMANDS==0 and #SCENARIO_CALLS==0)
    ''',
    'scenario_sequence_failure_receipt_rejects_changed_revision_party_role_and_repaired_bot': r'''
      entry.botRuleErrors={bot1='Sequence needs review after character change: Unsupported action'}
      failed(M.captureScenarioRules);assert(M.scenarioFailure(11).botToken=='bot1')
      assert(M.scenarioFailure(10)==nil);state.revision=12;assert(M.scenarioFailure(12)==nil);state.revision=11
      entry.role='guest';assert(M.scenarioFailure(11)==nil);entry.role='host'
      party.key='other';assert(M.scenarioFailure(11)==nil);party.key='host,guest'
      entry.botRuleErrors.bot1=nil;assert(M.scenarioFailure(11)==nil)
    ''',
    'new_scenario_attempt_cannot_reuse_previous_bot_failure': r'''
      entry.botRuleErrors={bot1='Sequence needs review after character change: Unsupported action'}
      failed(M.captureScenarioRules);assert(M.scenarioFailure(11))
      entry.botSelection={};failed(function()M.scenarioAction('start',11)end);assert(M.scenarioFailure(11)==nil)
      entry.botSelection=nil;failed(M.captureScenarioRules);M.scenarioAction('save',11);assert(M.scenarioFailure(11)==nil)
    ''',
    'range_entry_arms_with_integer_reaction_milliseconds_and_selected_native_slot': "prepareBot();local r=rule();r.trigger=3;r.target=1;r.reactionMs=125;r.actionSlot=2;M.botRuleAction(2,'bot1',r,11);assert(CONFIGURES[1].trigger_kind=='core_enter' and CONFIGURES[1].delay==.125 and CONFIGURES[1].range_slot==2 and COMMANDS[1].kind=='arm')",
    'range_exit_uses_advance_and_cannot_add_another_delay': "prepareBot();local r=rule();r.trigger=4;r.target=1;r.exitLeadMs=200;M.botRuleAction(2,'bot1',r,11);assert(CONFIGURES[1].exit_lead==.2 and CONFIGURES[1].delay==0 and COMMANDS[1].kind=='arm');r.reactionMs=1;failed(function()M.botRuleAction(2,'bot1',r,11)end)",
    'range_canonicalizes_trigger_target_and_keeps_independent_step_aim': "for _,target in ipairs({0,1})do local r=rule();r.trigger=3;r.target=target;r.steps={{kind='action',action_slot=3,target_kind='participant',target_token='self'}};M.botRuleAction(1,'bot1',r,11);assert(CONFIGURES[#CONFIGURES].target_kind=='core' and CONFIGURES[#CONFIGURES].steps[1].target_kind=='participant')end;assert(#CONFIGURES==2 and #COMMANDS==0)",
    'range_trigger_ignores_legacy_point_selection_without_saved_point_or_steps': "prepareBot();for _,trigger in ipairs({3,4})do local r=rule();r.target=2;r.trigger=trigger;M.botRuleAction(2,'bot1',r,11);local spec=CONFIGURES[#CONFIGURES];assert(spec.target_kind=='core' and spec.point==nil and spec.steps==nil and spec.range_slot==1 and spec.delay==0 and COMMANDS[#COMMANDS].kind=='arm')end;assert(entry.botRulePoints==nil and #CONFIGURES==2 and #COMMANDS==2)",
    'range_rejects_fractional_or_invalid_milliseconds': "for _,v in ipairs({-1,10001,.5,math.huge})do local r=rule();r.reactionMs=v;failed(function()M.botRuleAction(1,'bot1',r,11)end)end;assert(#CONFIGURES==0)",
    'selected_bot_team_change_cancels_only_its_rule_before_team_notification': "M.botRuleAction(7,'bot1',{team=2},11);assert(COMMANDS[1].kind=='stop' and COMMANDS[2].kind=='botTeam' and COMMANDS[2].team==2)",
    'selected_bot_removal_retires_helper_then_waits_for_native_cleanup_before_clearing_settings': r'''
      entry.botRuleSettings={bot1=rule()};entry.botRulePoints={bot1={}};entry.botNames={bot1='Defender'}
      M.ensureScenario();SCENARIO_WAITING=true;REMOVAL_WAIT=true
      M.botRuleAction(8,'bot1',{},11)
      assert(COMMANDS[1].kind=='retireBot' and COMMANDS[2].kind=='removeBot')
      assert(entry.botRuleSettings.bot1 and entry.botRulePoints.bot1 and entry.botRemoval)
      assert(not SCENARIO_WAITING and SCENARIO_CALLS[1]=='suspend')
      M.progressSetup();assert(not SCENARIO_WAITING and entry.botRemoval and entry.botNames.bot1=='Defender')
      assert(not REMOVED_FROM_SCENARIO)
      failed(function()M.botRuleAction(8,'bot1',{},11)end)
      failed(function()M.chooseBotCharacter('bot1','Dubu',11)end)
      failed(function()M.scenarioAction('save',11)end)
      failed(function()M.scenarioAction('start',11)end)
      assert(M.hotkeyContext()==nil)
      REMOVAL_WAIT=false;M.progressSetup()
      assert(REMOVED_FROM_SCENARIO=='bot1')
      assert(entry.botRemoval==nil and entry.botRuleSettings.bot1==nil and entry.botRulePoints.bot1==nil)
      assert(entry.botNames.bot1==nil and SCENARIO_WAITING and SCENARIO_CALLS[2]=='edit')
    ''',
    'failed_bot_removal_keeps_authored_settings_and_restores_owned_pause': r'''
      entry.botRuleSettings={bot1=rule()};entry.botNames={bot1='Defender'}
      M.ensureScenario();SCENARIO_WAITING=true
      M.botRuleAction(8,'bot1',{},11);REMOVAL_FAIL=true;M.progressSetup()
      assert(not REMOVED_FROM_SCENARIO and not M.removalUndo(11))
      assert(entry.botRuleSettings.bot1 and entry.botNames.bot1=='Defender' and SCENARIO_WAITING)
      assert(entry.botSetupStatus:find('removal failed',1,true) and entry.botRemoval==nil)
    ''',
    'prepare_bot_spawn_prepares_assets_without_spawning_or_creating_runtime': "M.prepareBotSpawn('Dubu',2,11);M.prepareBotSpawn('Dubu',2,11);assert(PREPARES==1 and FACTORY_COUNT==0 and #COMMANDS==0);M.cancelBotSpawn(11);assert(RETIRES==1 and entry.botSpawnPreparation==nil)",
    'warm_floor_confirm_spawns_immediately_and_next_native_receipt_places_exact_new_bot': "M.prepareBotSpawn('Dubu',2,11);M.botRuleAction(6,'',{characterId='Dubu',team=2,x=10,y=20,z=0},11);assert(#COMMANDS==1 and PREPARES==1 and COMMANDS[1].kind=='spawnBot' and entry.botSpawn~=nil);M.progressSetup();assert(COMMANDS[2].kind=='place' and COMMANDS[2].p.x==10 and entry.botAssets.bot1 and entry.botSpawn==nil)",
    'canceling_accepted_spawn_does_not_retire_its_assets_or_replay_request': "M.spawnBot('Dubu',1,{x=0,y=0,z=0},11);SPAWN_WAIT=true;M.progressSetup();M.cancelBotSpawn(11);M.progressSetup();assert(RETIRES==0 and #COMMANDS==1 and COMMANDS[1].kind=='spawnBot')",
    'spawn_blocks_guest_stale_revision_capacity_and_invalid_point_without_assets': "entry.role='guest';failed(function()M.spawnBot('Dubu',1,{x=0,y=0,z=0},11)end);entry.role='host';FULL=true;failed(function()M.prepareBotSpawn('Dubu',2,11)end);FULL=false;failed(function()M.prepareBotSpawn('Dubu',2,10)end);failed(function()M.spawnBot('Dubu',1,{x=math.huge,y=0,z=0},11)end);assert(PREPARES==0 and #COMMANDS==0)",
    'solo_host_builds_scope_once': "party.key='host';assert(M.ensureBotRules()==M.ensureBotRules());assert(FACTORY_COUNT==1)",
    'multiplayer_host_has_same_mutation_route': "prepareBot();M.botRuleAction(2,'bot1',rule(),11);assert(FACTORY_COUNT==1 and #CONFIGURES==1 and COMMANDS[1].kind=='run')",
    'guest_cannot_create_operational_bot_runtime': "entry.role='guest';failed(M.ensureBotRules);failed(function()M.botRuleAction(2,'bot1',rule(),11)end);assert(FACTORY_COUNT==0)",
    'stale_ui_revision_cannot_modify_bot': "failed(function()M.botRuleAction(2,'bot1',rule(),10)end);assert(FACTORY_COUNT==0 and #CONFIGURES==0)",
    'old_or_missing_practice_entry_is_rejected': "entry=nil;failed(M.ensureBotRules);assert(FACTORY_COUNT==0)",
    'map_character_bot_and_asset_busy_gates_refuse_actions': "for _,key in ipairs({'mapSelection','characterSelection','botSelection','visualPending'})do entry[key]={};failed(function()M.botRuleAction(2,'bot1',rule(),11)end);entry[key]=nil end;assert(FACTORY_COUNT==0)",
    'matchmaking_handoff_blocks_bot_commands': "assignedTravel=true;failed(function()M.botRuleAction(2,'bot1',rule(),11)end);assert(FACTORY_COUNT==0)",
    'configuration_failure_blocks_runtime': "entry.configurationFailed=true;failed(M.ensureBotRules);assert(FACTORY_COUNT==0)",
    'world_scope_change_retires_old_runtime': "M.ensureBotRules();WORLD={GetAddress=function()return 103 end};M.ensureBotRules();assert(FACTORY_COUNT==2 and #STOPS==1)",
    'party_scope_change_retires_old_runtime': "M.ensureBotRules();party.key='host';M.ensureBotRules();assert(FACTORY_COUNT==2 and #STOPS==1)",
    'not_ready_or_removed_bot_cannot_run': "ROSTER[1].ready=false;failed(function()M.botRuleAction(2,'bot1',rule(),11)end);ROSTER[1].ready=true;ROSTER[1].token='other';failed(function()M.botRuleAction(2,'bot1',rule(),11)end);assert(#CONFIGURES==0)",
    'native_slot_mapping_preserves_primary_secondary_order': "prepareBot();local expected={[0]=1,[1]=3,[2]=2,[3]=4};for uiSlot=0,3 do local r=rule();r.actionSlot=uiSlot;r.trigger=2;r.triggerSlot=uiSlot;M.botRuleAction(2,'bot1',r,11);local s=CONFIGURES[#CONFIGURES];assert(s.action_slot==expected[uiSlot] and s.trigger_slot==expected[uiSlot])end;assert(#COMMANDS==4 and COMMANDS[1].kind=='arm')",
    'missing_gameplay_hook_disables_only_ability_trigger': "prepareBot();botAbilityTriggerReady=false;local r=rule();r.trigger=2;failed(function()M.botRuleAction(2,'bot1',r,11)end);assert(#CONFIGURES==0);M.botRuleAction(2,'bot1',rule(),11);assert(#CONFIGURES==1)",
    'invalid_selection_or_delay_has_no_native_command': "prepareBot();for _,value in ipairs({-1,4,1.5})do local r=rule();r.actionSlot=value;failed(function()M.botRuleAction(2,'bot1',r,11)end)end;local r=rule();r.delay=math.huge;failed(function()M.botRuleAction(2,'bot1',r,11)end);assert(#CONFIGURES==0 and #COMMANDS==0)",
    'save_does_not_run_or_arm': "M.botRuleAction(1,'bot1',rule(),11);assert(#CONFIGURES==1 and #COMMANDS==0 and entry.botRuleSettings.bot1.actionSlot==0)",
    'ability_start_arms_and_manual_start_runs': "prepareBot();local r=rule();r.trigger=2;M.botRuleAction(2,'bot1',r,11);M.botRuleAction(2,'bot1',rule(),11);assert(COMMANDS[1].kind=='arm' and COMMANDS[2].kind=='run')",
    'delayed_manual_rule_keeps_delay': "prepareBot();local r=rule();r.trigger=1;r.delay=.4;M.botRuleAction(2,'bot1',r,11);assert(CONFIGURES[1].trigger_kind=='manual' and CONFIGURES[1].delay==.4 and COMMANDS[1].kind=='run')",
    'placement_routes_floor_hit_without_reconfiguring': "local r=rule();r.x=10;r.y=20;r.z=0;M.botRuleAction(4,'bot1',r,11);assert(#CONFIGURES==0 and COMMANDS[1].kind=='place' and COMMANDS[1].p.z==0)",
    'mark_point_saves_configuration_but_does_not_cast': "local r=rule();r.x=10;r.y=20;r.z=0;M.botRuleAction(5,'bot1',r,11);assert(entry.botRulePoints.bot1.x==10 and CONFIGURES[1].target_kind=='point' and #COMMANDS==0)",
    'legacy_marked_point_projects_detached_for_sequence_upgrade': "local r=rule();r.x=10;r.y=20;r.z=0;M.botRuleAction(5,'bot1',r,11);local row=M.botRuleSnapshot('bot1');assert(row.target==2 and row.point.x==10 and row.point~=entry.botRulePoints.bot1);row.point.x=999;assert(entry.botRulePoints.bot1.x==10)",
    'point_target_requires_a_marked_position': "local r=rule();r.target=2;failed(function()M.botRuleAction(1,'bot1',r,11)end);assert(#CONFIGURES==0)",
    'nonfinite_floor_point_cannot_be_saved': "local r=rule();r.x=math.huge;r.y=0;r.z=0;failed(function()M.botRuleAction(5,'bot1',r,11)end);assert(entry.botRulePoints==nil and #CONFIGURES==0)",
    'stop_rule_does_not_reconfigure': "M.botRuleAction(3,'bot1',rule(),11);assert(#CONFIGURES==0 and COMMANDS[1].kind=='stop')",
    'start_shortcut_ignores_selected_bot_in_running_arena': "prepareBot();local s=M.botRuleSnapshot('bot1');assert(entry.selectedBotRule=='bot1' and s.allowed);local ctx=M.hotkeyContext();assert(not M.hotkeyAction('run_bot_rule',ctx));assert(#COMMANDS==0 and #SCENARIO_CALLS==0)",
    'start_shortcut_does_not_replace_accepted_bot_recipe': "local r=rule();r.actionSlot=1;r.delay=.5;M.botRuleAction(1,'bot1',r,11);SCENARIO_WAITING=true;M.hotkeyAction('run_bot_rule',M.hotkeyContext());assert(#CONFIGURES==1 and CONFIGURES[1].action_slot==3 and CONFIGURES[1].delay==.5 and SCENARIO_CALLS[1]=='start')",
    'start_shortcut_rejects_queue_changes_but_allows_pause_cleanup': "SCENARIO_WAITING=true;queue={snapshot=function()return {busy=true}end};assert(not M.hotkeyAction('run_bot_rule',M.hotkeyContext()));queue=nil;SCENARIO_CLEANUP=true;assert(not M.hotkeyAction('retry_setup',M.hotkeyContext()));assert(M.hotkeyAction('run_bot_rule',M.hotkeyContext()));assert(#SCENARIO_CALLS==1 and SCENARIO_CALLS[1]=='start' and GOAL_CHECKS==0)",
    'retry_defaults_to_immediate_and_honors_explicit_hold': "local s=M.ensureScenario();M.scenarioAction('retry',11);assert(SCENARIO_RUN==true);s.retryHold=true;M.scenarioAction('retry',11);assert(SCENARIO_RUN==false)",
    'shortcut_context_revision_change_prevents_bot_execution': "local ctx=M.hotkeyContext();state.revision=12;failed(function()M.hotkeyAction('run_bot_rule',ctx)end);assert(#COMMANDS==0)",
    'guest_shortcut_cannot_mutate_host_bot': "M.botRuleSnapshot('bot1');entry.role='guest';failed(function()M.hotkeyAction('run_bot_rule',M.hotkeyContext())end);assert(#CONFIGURES==0)",
    'progress_handles_boundary_before_queued_cast': "local runtime=M.ensureBotRules();runtime.boundary='Pawn changed';M.progressSetup();assert(COMMANDS[1].kind=='invalidate' and PUMPS==1 and runtime.boundary==nil)",
    'pump_exception_invalidates_rules_without_throwing_session': "M.ensureBotRules();PUMP_FAILURE=true;M.progressSetup();assert(COMMANDS[1].kind=='invalidate' and LOG:match('Pump unavailable'))",
    'handoff_progress_does_not_drain_pending_bot_actions': "M.ensureBotRules();assignedTravel=true;M.progressSetup();assert(PUMPS==0 and CONTROL_PROGRESS==0)",
}

results = []
for name, body in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    try:
        lua.execute(SETUP)
        lua.execute(ROUTES)
        if name.startswith('checkpoint_round_trip_'):
            for key, file in (('RULE_DOMAIN', 'party_practice_bot_rules.lua'), ('SCENE_DOMAIN', 'party_practice_scenario.lua')):
                lua.globals()[key] = lua.execute((PATH.parent / file).read_text(encoding='utf-8-sig'))
        lua.execute(body)
        results.append({'name': name, 'passed': True})
    except Exception as exc:
        results.append({'name': name, 'passed': False, 'error': str(exc)})
receipt = {'source': str(PATH.relative_to(ROOT)), 'sha256': hashlib.sha256(PATH.read_bytes()).hexdigest(),
           'full_source_compiled': True,
           'passed': sum(item['passed'] for item in results), 'total': len(results), 'cases': results}
print(json.dumps(receipt, indent=2))
raise SystemExit(0 if receipt['passed'] == receipt['total'] else 1)
