"""Exercise the saved-setup coordinator with native failure/lifecycle races."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_scenario.lua'
SOURCE = PATH.read_text(encoding='utf-8-sig')
SETUP = r'''
CTX={active=true,role='host',session=4,world='arena',party='a,b'}
DATA={participants={{token='host',position={x=10,y=20,z=90}},{token='bot'}},core={present=true,velocity={x=0,y=0,z=0}}}
RULES={{bot_token='bot',trigger_kind='manual'}}
CALLS={};SAVED_COPIES={};ARMED=false;RELEASES=0;CAPTURES=0;PAUSED=false
function count(kind)local n=0 for _,v in ipairs(CALLS)do if v.kind==kind then n=n+1 end end return n end
function fail(fn,word)local ok,err=pcall(fn);assert(not ok,'expected refusal');if word then assert(tostring(err):find(word,1,true),tostring(err))end end
function make()
 return MODULE.new({context=function()return CTX end,
  capture=function(markMutation)CAPTURES=CAPTURES+1;if CAPTURE_MUTATES then markMutation()end;if ON_CAPTURE then ON_CAPTURE()end;if CAPTURE_ERROR then error('capture error')end return DATA end,
  captureRun=function()CAPTURES=CAPTURES+1;if CAPTURE_ERROR then error('capture error')end return DATA end,
  retryEdits=function()return EDITS or {}end,
  rebindBot=function(saved,old,new)
   if REBIND_FAILED then error('Bot ownership changed')end
   for _,row in ipairs(saved.participants)do if row.token==old then row.token=new;return row end end
  end,
  resetSceneEdits=function()EDITS={}end,
  beforeRetry=function()CHECKS=(CHECKS or 0)+1 end,
  validate=function(saved,mode)
   if ON_VALIDATE then ON_VALIDATE(saved,mode)end
   if BAD_VALIDATE or (mode=='retry'and BAD_RETRY_VALIDATE) then return false end
   return true
  end,
  captureRules=function(starting)if ON_CAPTURE_RULES then ON_CAPTURE_RULES(starting)end;if RECIPE_ERROR then error('Review this bot\'s sequence before starting: unsupported action')end;return RULES end,
  stopRules=function(reason)CALLS[#CALLS+1]={kind='stop',reason=reason};ARMED=false;if ON_STOP then ON_STOP()end end,
  restore=function(saved,hold)
   CALLS[#CALLS+1]={kind='restore',hold=hold};SAVED_COPIES[#SAVED_COPIES+1]=saved;PAUSED=true
   if ON_RESTORE then ON_RESTORE(saved)end
   if RESTORE_ERROR then error('blocked position')end
   if RESTORE_REJECT then return false end
   return true
  end,
  restoreRules=function(specs,arm)
   CALLS[#CALLS+1]={kind='rules',arm=arm,specs=specs};ARMED=arm
   if ON_RULES then ON_RULES()end
   if RULE_ERROR then error('second rule invalid')end
   RULES=specs;return RULE_REJECT~=true
  end,
  startCore=function(saved)
   CALLS[#CALLS+1]={kind='motion',x=saved.core.velocity.x}
   if MOTION_ERROR then error('motion refused')end
   PAUSED=false;return true
  end,
  beginEdit=function()
   CALLS[#CALLS+1]={kind='edit'};PAUSED=true;if ON_EDIT then ON_EDIT()end
   if EDIT_ERROR then error('pause refused')end;return true
  end,
  validateEdit=function()
   assert(PAUSED,'owned pause unavailable');if ON_VALIDATE then ON_VALIDATE(DATA,'edit')end
   return BAD_EDIT_VALIDATE~=true and BAD_VALIDATE~=true
  end,
  resume=function(beforeResume)
   if beforeResume then beforeResume()end
   assert(PAUSED,'owned pause unavailable');CALLS[#CALLS+1]={kind='motion',x=DATA.core.velocity and DATA.core.velocity.x}
   if MOTION_ERROR then error('motion refused')end;if ON_RESUME then ON_RESUME()end;PAUSED=false;return true
  end,
  startManualRules=function()
   assert(not PAUSED,'manual actions cannot start while paused');CALLS[#CALLS+1]={kind='manual'}
   if ON_MANUAL then ON_MANUAL()end
   if MANUAL_ERROR then error('manual rule failed')end;return true
  end,
  release=function()
   RELEASES=RELEASES+1;if ON_RELEASE then ON_RELEASE()end
   if RELEASE_ERROR then error('release exception')end
   if RELEASE_REJECT then return false,'native cleanup refused'end
   PAUSED=false;return true
  end,
  changed=function(s)if ON_CHANGE then ON_CHANGE(s)end end})
end
'''
CASES = {
    'missing_core_blocks_start_before_arm_or_resume_without_blocking_save_or_retry':r'''
      local c=make();local missing=true
      ON_CAPTURE_RULES=function(starting)if starting and missing then error('Practice Core is unavailable')end end
      c:edit();c:save();c:retry(false);local before=#CALLS;fail(function()c:start()end)
      assert(#CALLS==before and not ARMED and PAUSED and c:snapshot().readyToStart and c:snapshot().saved)
      missing=false;c:start();assert(ARMED and not PAUSED and count('manual')==1)
    ''',
    'edit_pauses_live_scene_without_capturing_or_restoring': "local c=make();DATA.participants[1].position.x=777;c:edit();assert(PAUSED and c:snapshot().waiting and not c:snapshot().saved and CAPTURES==0 and count('restore')==0 and count('rules')==0 and DATA.participants[1].position.x==777);c:edit();assert(count('edit')==1)",
    'start_without_checkpoint_runs_current_arrangement': "local c=make();c:edit();DATA.participants[1].position.x=888;DATA.core.velocity.x=321;c:start();assert(not PAUSED and c:snapshot().saved and CAPTURES==1 and count('restore')==0 and DATA.participants[1].position.x==888 and CALLS[#CALLS-1].x==321 and count('manual')==1)",
    'start_refreshes_scene_even_with_same_lineup': "local c=make();c:save();DATA.participants[1].position.x=999;c:edit();c:start();assert(CAPTURES==2 and DATA.participants[1].position.x==999);c:retry(false);assert(SAVED_COPIES[1].participants[1].position.x==999 and CAPTURES==2)",
    'explicit_save_while_editing_replaces_checkpoint_only_on_success': "local c=make();c:save();c:edit();DATA.participants[1].position.x=222;c:save();assert(PAUSED and c:snapshot().waiting);DATA.participants[1].position.x=333;CAPTURE_ERROR=true;fail(function()c:save()end);CAPTURE_ERROR=false;c:retry(false);assert(SAVED_COPIES[1].participants[1].position.x==222)",
    'cancel_keeps_edits_discard_restores_rules_and_start_commits_new_edits':r'''
      local c=make();RULES[1].steps={{kind='wait',seconds=.2}};c:edit();c:start();c:edit()
      RULES[1].steps[1].seconds=.7
      local before=#CALLS
      for i=1,2 do local ok,why=c:retry(false);assert(not ok and why=='confirmRetry' and c:snapshot().retryPending)end
      local preview=c:snapshot().retryChanges
      assert(preview.count==1 and preview[1].token=='bot' and preview[1].kind=='wait')
      assert(preview[1].now==700 and preview[1].restored==200)
      preview[1].now=999;assert(c:snapshot().retryChanges[1].now==700)
      assert(c:cancelRetry() and not c:snapshot().retryPending and RULES[1].steps[1].seconds==.7)
      assert(not c:snapshot().retryChanges)
      assert(not c:confirmRetry(false) and not CHECKS and #CALLS==before and PAUSED)
      assert(not c:retry(false));assert(c:confirmRetry(false) and CHECKS==1)
      assert(PAUSED and RULES[1].steps[1].seconds==.2 and c:snapshot().restoreGeneration==1)
      RULES[1].steps[1].seconds=1.3;assert(not c:retry(false));c:start();assert(not c:confirmRetry(false))
      DATA.participants[1].position.x=999;assert(c:retry(true));assert(not PAUSED and RULES[1].steps[1].seconds==1.3)
      assert(c:snapshot().restoreGeneration==2 and CHECKS==2 and SAVED_COPIES[2].participants[1].position.x==10)
    ''',
    'removal_keeps_checkpoint_until_new_start':r'''
      DATA.participants[2].bot=true;DATA.participants[2].botLayout={characterId='Kai'}
      local c=make();c:edit();c:start();c:edit();c:suspendEdit()
      c:participantRemoved('temporary');assert(c:snapshot().canRetry)
      c:participantRemoved('bot');c:edit()
      assert(c:snapshot().waiting and c:snapshot().canRetry and c:snapshot().saved)
      DATA.participants[2]=nil;RULES={};c:start();assert(c:snapshot().canRetry)
      assert(c:retry(false));assert(#SAVED_COPIES[1].participants==1)
    ''',
    'two_missing_bots_confirm_cancel_recover_preserve_rules_and_reject_stale_plan':r'''
      DATA.participants[2]={token='bot',bot=true,botLayout={characterId='Kai'}}
      DATA.participants[3]={token='second',bot=true,botLayout={characterId='Dubu'}}
      RULES[2]={bot_token='second',trigger_kind='manual',steps={{target_token='bot'}}}
      local c=make();c:edit();c:start();c:edit();c:suspendEdit()
      RULES={};c:participantRemoved('second','Dubu');c:participantRemoved('bot','Kai');c:edit()
      assert(not c:retry(false));local s=c:snapshot()
      assert(s.retryChanges.count==2 and s.retryChanges[1].restored=='Kai' and s.retryChanges[2].restored=='Dubu')
      c:cancelRetry();assert(not c:confirmRetry(false) and count('restore')==0)
      assert(not c:retry(false));local ok,reason,plan=c:confirmRetry(false)
      assert(not ok and reason=='restoreBots' and #plan==2 and plan[1].row.characterId=='Kai')
      assert(c:participantRecreated('bot','new1',plan));REBIND_FAILED=true
      fail(function()c:participantRecreated('second','new2',plan)end,'ownership')
      fail(function()c:resumeBotRetry(plan)end,'expired');assert(c:snapshot().canRetry)
      REBIND_FAILED=nil;assert(not c:retry(false));local _,_,partial=c:confirmRetry(false)
      assert(#partial==1 and partial[1].token=='second')
      fail(function()c:participantRecreated('second','new2',plan)end,'expired')
      assert(c:participantRecreated('second','new2',partial))
      fail(function()c:resumeBotRetry(plan)end,'expired');assert(c:resumeBotRetry(partial))
      assert(RULES[1].bot_token=='new1' and RULES[2].bot_token=='new2' and RULES[2].steps[1].target_token=='new1')
      assert(c:retry(false) and count('restore')==2)
    ''',
    'recreated_first_bot_sorts_after_survivor_without_a_false_discard_prompt':r'''
      DATA.participants[2]={token='bot',bot=true,botLayout={characterId='Kai'}}
      DATA.participants[3]={token='second',bot=true,botLayout={characterId='Dubu'}}
      RULES[2]={bot_token='second',trigger_kind='manual'}
      local c=make();c:edit();c:start();c:edit();c:participantRemoved('bot','Kai')
      local removed=table.remove(RULES,1)
      assert(c:participantRecreated('bot','third'))
      removed.bot_token='third';RULES[2]=removed
      assert(c:retry(false));assert(not c:snapshot().retryPending and count('restore')==1)
    ''',
    'retry_rechecks_survivor_edits_after_async_bot_spawn':r'''
      DATA.participants[2]={token='bot',bot=true,botLayout={characterId='Kai'}}
      local c=make();c:edit();c:start();c:edit();c:participantRemoved('bot');RULES={}
      assert(not c:retry(false));local _,_,plan=c:confirmRetry(false)
      c:participantRecreated('bot','fresh',plan);EDITS={overtime=true}
      fail(function()c:resumeBotRetry(plan)end,'changed')
      assert(count('restore')==0 and c:snapshot().canRetry and not c:retry(false))
    ''',
    'bounded_preview_does_not_limit_consent':r'''
      local c=make();RULES[1].ui={aiReactionMs=125};c:edit();c:start();c:edit()
      RULES[1].ui.aiReactionMs=75;EDITS={overtime=false,positions={host={x=50}}}
      assert(not c:retry(false));local preview=c:snapshot().retryChanges
      assert(#preview==2 and preview.count==3 and preview[1].kind=='reaction')
      assert(preview[1].now==75 and preview[1].restored==125 and preview[2].kind=='position')
      EDITS.overtime=true;assert(not c:confirmRetry(false) and count('restore')==0)
      assert(c:confirmRetry(false) and not c:snapshot().retryChanges)
    ''',
    'confirmation_is_scoped_to_current_mode_edits_and_rules':r'''
      local c=make();c:edit();c:start();c:edit()
      EDITS={overtime=false};assert(not c:retry(true));assert(not c:confirmRetry(false))
      EDITS.levels={bot=9};assert(not c:confirmRetry(false))
      RULES[1].trigger_kind='ability';assert(not c:confirmRetry(false))
      assert(not CHECKS and count('restore')==0 and PAUSED)
      EDITS={};RULES[1].trigger_kind='manual';local ok,why=c:confirmRetry(false)
      assert(not ok and why=='retryCancelled' and not c:snapshot().retryPending and not CHECKS)
      assert(c:retry(false) and CHECKS==1 and c:snapshot().heldRetry)
    ''',
    'failed_start_capture_never_runs_rules_or_commits_a_partial_scene':r'''
      local c=make();c:edit();c:start();c:edit()
      RULES[1].delay=.5;DATA.participants[1].position.x=777;CAPTURE_ERROR=true
      local s=c:start();assert(s.startCaptureFailed and s.canRetry and not ARMED and not PAUSED and count('manual')==1)
      assert(not c:retry(false));assert(c:confirmRetry(false))
      assert(not RULES[1].delay and SAVED_COPIES[1].participants[1].position.x==10 and not c:snapshot().startCaptureFailed)
    ''',
    'cleanup_can_be_finished_via_start_without_launching_a_drill':r'''
      local c=make();c:edit();RULE_REJECT=true;RELEASE_REJECT=true;fail(function()c:start()end)
      assert(c:snapshot(true).canStart and c:snapshot().cleanupPending)
      RELEASE_REJECT=false;local s=c:start()
      assert(not PAUSED and not s.cleanupPending and not s.saved and count('manual')==0)
    ''',
    'checkpoint_mismatch_does_not_disable_current_scene_start': "local c=make();c:save();c:edit();BAD_RETRY_VALIDATE=true;local s=c:snapshot(true);assert(s.unavailableReason and s.canStart and PAUSED);c:start();assert(not PAUSED)",
    'edit_pause_failure_releases_owned_pause_and_stops_rules': "local c=make();EDIT_ERROR=true;fail(function()c:edit()end,'pause refused');assert(not PAUSED and not c:snapshot().waiting and RELEASES==1 and count('stop')==2)",
    'edit_stop_callback_cancellation_prevents_begin_edit': "local c=make();ON_STOP=function()ON_STOP=nil;c:invalidate('cancel before pause')end;fail(function()c:edit()end);assert(count('edit')==0 and not PAUSED)",
    'invalidation_during_begin_edit_cannot_commit_waiting_state': "local c=make();ON_EDIT=function()c:invalidate('cancel during pause')end;fail(function()c:edit()end);assert(not PAUSED and not c:snapshot().waiting and count('rules')==0)",
    'start_recipe_capture_invalidation_cannot_arm_or_resume': "local c=make();c:edit();ON_CAPTURE_RULES=function()c:invalidate('recipe cancelled')end;fail(function()c:start()end);assert(not PAUSED and count('rules')==0 and count('motion')==0 and count('manual')==0)",
    'manual_start_failure_disarms_and_releases_after_resume': "local c=make();c:edit();MANUAL_ERROR=true;fail(function()c:start()end);assert(not PAUSED and not ARMED and not c:snapshot().waiting and RELEASES==1)",
    'manual_start_cancellation_cannot_publish_running_state': "local c=make();c:edit();ON_MANUAL=function()c:invalidate('manual callback cancelled')end;fail(function()c:start()end);assert(not PAUSED and not ARMED and c:snapshot().status~='Drill running')",
    'suspending_edit_releases_without_saving_then_edit_repauses': "local c=make();c:edit();assert(c:suspendEdit());assert(not PAUSED and not c:snapshot().waiting and CAPTURES==0);assert(not c:suspendEdit());c:edit();assert(PAUSED and CAPTURES==0 and count('restore')==0)",
    'suspend_edit_rejects_nested_checkpoint_and_start_actions': "local c=make();c:edit();ON_RESUME=function()fail(function()c:save()end,'already running');fail(function()c:start()end,'already running');fail(function()c:suspendEdit()end,'already running')end;assert(c:suspendEdit());assert(not PAUSED and CAPTURES==0 and count('manual')==0)",
    'suspend_edit_invalidation_cannot_publish_success': "local c=make();c:edit();ON_RESUME=function()c:invalidate('changed during preparation')end;fail(function()c:suspendEdit()end);assert(not PAUSED and c:snapshot().status~='Preparing setup change' and not c:snapshot().waiting)",
    'suspend_edit_scope_change_cannot_publish_success': "local c=make();c:edit();ON_RESUME=function()CTX.party='changed'end;fail(function()c:suspendEdit()end);assert(not PAUSED and not c:snapshot().waiting and count('manual')==0)",
    'save_capture_invalidation_does_not_replace_checkpoint': "local c=make();c:save();DATA.participants[1].position.x=999;ON_CAPTURE=function()c:invalidate('changed during capture')end;fail(function()c:save()end);assert(c:snapshot().saved and not c:snapshot().canRetry)",
    'arena_phase_requires_start_and_allows_explicit_save_while_paused': "DATA.requiresStart=true;local c=make();c:save();c:retry(false);assert(c:snapshot().readyToStart and not ARMED and c:snapshot().canSave);c:save();assert(PAUSED and c:snapshot().readyToStart);c:start();assert(ARMED and count('motion')==1 and count('manual')==1)",
    'save_is_read_only': "local c=make();c:save();assert(#CALLS==0 and c:snapshot().saved and c:snapshot().canRetry)",
    'stationary_retry_stops_restores_and_waits_without_arming': "local c=make();c:save();c:retry(false);assert(CALLS[1].kind=='stop' and CALLS[2].kind=='restore' and CALLS[3].kind=='rules' and not CALLS[3].arm);assert(c:snapshot().readyToStart and PAUSED and count('motion')==0)",
    'moving_retry_holds_until_explicit_start': "DATA.core.velocity.x=500;local c=make();c:save();c:retry(false);assert(c:snapshot().readyToStart and not ARMED and count('motion')==0);c:start();assert(ARMED and CALLS[4].kind=='rules' and CALLS[5].kind=='motion' and CALLS[5].x==500 and not c:snapshot().readyToStart)",
    'stationary_start_resumes_then_dispatches_manual_rules': "local c=make();c:save();c:retry(false);c:start();assert(count('motion')==1 and CALLS[#CALLS].kind=='manual' and not PAUSED)",
    'double_start_refused': "DATA.core.velocity.y=50;local c=make();c:save();c:retry(false);c:start();fail(function()c:start()end);assert(count('motion')==1)",
    'no_saved_setup_refused': "local c=make();fail(function()c:retry(false)end);assert(#CALLS==0)",
    'guest_cannot_capture_or_restore': "CTX.role='guest';local c=make();fail(function()c:save()end);fail(function()c:retry(false)end);assert(#CALLS==0)",
    'stale_session_before_retry_has_no_native_writes': "local c=make();c:save();CTX.session=5;fail(function()c:retry(false)end);assert(#CALLS==0)",
    'stale_party_before_retry_has_no_native_writes': "local c=make();c:save();CTX.party='a,c';fail(function()c:retry(false)end);assert(#CALLS==0)",
    'full_preflight_rejects_before_stopping_rules': "local c=make();c:save();BAD_VALIDATE=true;fail(function()c:retry(false)end);assert(#CALLS==0 and not c.busy)",
    'preflight_reentrancy_refused': "local c=make();c:save();ON_VALIDATE=function()fail(function()c:retry(false)end,'already running')end;c:retry(false);assert(count('restore')==1)",
    'scope_change_during_preflight_cannot_mutate': "local c=make();c:save();ON_VALIDATE=function()CTX.world='other'end;fail(function()c:retry(false)end);assert(#CALLS==0)",
    'scope_change_during_stop_cannot_reset': "local c=make();c:save();ON_STOP=function()CTX.session=10 end;fail(function()c:retry(false)end);assert(count('restore')==0 and not c:snapshot().canRetry)",
    'scope_change_during_restore_cannot_arm': "local c=make();c:save();ON_RESTORE=function()CTX.world='other'end;fail(function()c:retry(false)end);assert(count('rules')==0 and not ARMED)",
    'restore_error_never_arms_and_requires_new_save': "local c=make();c:save();RESTORE_ERROR=true;fail(function()c:retry(false)end);assert(count('restore')==1 and count('rules')==0 and not c:snapshot().canRetry);fail(function()c:retry(false)end);assert(count('restore')==1)",
    'restore_false_is_failure': "local c=make();c:save();RESTORE_REJECT=true;fail(function()c:retry(false)end);assert(not ARMED and not c:snapshot().canRetry)",
    'rule_restore_failure_disarms_all': "local c=make();c:save();RULE_ERROR=true;fail(function()c:retry(false)end);assert(not ARMED and count('stop')==2 and not c:snapshot().canRetry)",
    'rule_restore_rejection_disarms_all': "local c=make();c:save();RULE_REJECT=true;fail(function()c:retry(false)end);assert(not ARMED and count('stop')==2)",
    'motion_failure_disarms_all': "DATA.core.velocity.x=60;local c=make();c:save();c:retry(false);MOTION_ERROR=true;fail(function()c:start()end);assert(not ARMED and not c:snapshot().readyToStart and not c:snapshot().canRetry)",
    'checkpoint_is_detached_across_repeated_discard_and_restore':r'''
      local c=make();c:save();DATA.participants[1].position.x=999
      for i=1,2 do
        RULES[1].trigger_kind='ability';assert(not c:retry(false));assert(c:confirmRetry(false))
        assert(SAVED_COPIES[i].participants[1].position.x==10 and RULES[1].trigger_kind=='manual')
        SAVED_COPIES[i].participants[1].position.x=888
      end
    ''',
    'native_callback_cannot_mutate_saved_data': "local c=make();c:save();ON_RESTORE=function(s)s.participants[1].position.x=200 end;c:retry(false);ON_RESTORE=nil;c:retry(false);assert(SAVED_COPIES[2].participants[1].position.x==10)",
    'retry_reentrancy_during_native_restore_rejected': "local c=make();c:save();ON_RESTORE=function()fail(function()c:retry(false)end,'already running');fail(function()c:save()end,'already running')end;c:retry(false);assert(count('restore')==1)",
    'failed_save_retains_original_setup': "local c=make();c:save();CAPTURE_ERROR=true;fail(function()c:save()end);CAPTURE_ERROR=false;c:retry(false);assert(SAVED_COPIES[1].participants[1].position.x==10)",
    'successful_new_save_recovers_from_failed_reset': "local c=make();c:save();RESTORE_ERROR=true;fail(function()c:retry(false)end);RESTORE_ERROR=false;c:save();c:retry(false);assert(c:snapshot().canRetry and c:snapshot().retryCount==1)",
    'world_changed_during_save_does_not_commit': "local c=make();ON_VALIDATE=function()CTX.world='other'end;fail(function()c:save()end);assert(not c:snapshot().saved)",
    'rejects_userdata_function_cycles_and_nonfinite': "for _,v in ipairs({function()end,math.huge,0/0})do DATA.bad=v;local c=make();fail(function()c:save()end)end;DATA.bad=DATA;local c=make();fail(function()c:save()end);assert(#CALLS==0)",
    'bounded_roster_and_rule_counts': "for i=1,13 do DATA.participants[i]={token=tostring(i)}end;local c=make();fail(function()c:save()end);DATA.participants={{token='host'}};for i=1,13 do RULES[i]={bot_token=tostring(i)}end;fail(function()c:save()end)",
    'no_core_snapshot_still_waits_for_explicit_start': "DATA.core={present=false};local c=make();c:save();c:retry(false);assert(count('motion')==0 and c:snapshot().readyToStart and not c:snapshot().movingCore);c:start();assert(count('manual')==1 and not PAUSED)",
    'invalidation_during_restore_prevents_rearming': "local c=make();c:save();ON_RESTORE=function()c:invalidate('character changed')end;fail(function()c:retry(false)end);assert(count('rules')==0 and not ARMED)",
    'stop_clears_saved_setup_and_rejects_actions': "local c=make();c:save();c:stop();assert(not c:snapshot().saved and not c:snapshot().canSave);fail(function()c:save()end);fail(function()c:retry(false)end)",
    'cleanup_failure_remains_recoverable_by_save': "local c=make();c:save();RESTORE_ERROR=true;RELEASE_REJECT=true;fail(function()c:retry(false)end);local s=c:snapshot();assert(s.cleanupPending and s.canSave and not s.canRetry and s.error:find('blocked position',1,true));local n=CAPTURES;fail(function()c:save()end,'native cleanup refused');assert(CAPTURES==n and c:snapshot().cleanupPending);RELEASE_REJECT=false;RESTORE_ERROR=false;c:save();assert(not c:snapshot().cleanupPending and not c:snapshot().error and c:snapshot().canRetry and RELEASES==3)",
    'cleanup_exception_preserves_fault_and_save_recovery': "local c=make();c:save();RESTORE_ERROR=true;RELEASE_ERROR=true;fail(function()c:retry(false)end);assert(c:snapshot().cleanupPending and c:snapshot().cleanupError:find('release exception',1,true));local generation=c.generation;RELEASE_ERROR=false;CAPTURE_ERROR=true;fail(function()c:save()end);assert(not c:snapshot().cleanupPending and c:snapshot().error and not c:snapshot().canRetry and c.generation>generation)",
    'repeated_stop_retries_cleanup_until_success': "local c=make();c:save();RELEASE_REJECT=true;local ok,why=c:stop();assert(not ok and why=='native cleanup refused' and c:snapshot().cleanupPending);assert(c:stop()==false and RELEASES==2);RELEASE_REJECT=false;assert(c:stop() and RELEASES==3 and not c:snapshot().cleanupPending);assert(c:stop() and RELEASES==3 and count('stop')==1)",
    'invalidation_cleanup_failure_blocks_retry_but_allows_save': "local c=make();c:save();RELEASE_REJECT=true;assert(c:invalidate('character changed')==false);assert(c:snapshot().cleanupPending and c:snapshot().canSave and not c:snapshot().canRetry);RELEASE_REJECT=false;c:save();assert(c:snapshot().canRetry and not c:snapshot().cleanupPending)",
    'nested_stop_during_cleanup_cannot_recurse': "local c=make();c:save();ON_RELEASE=function()assert(c:stop()==false)end;assert(c:stop());assert(RELEASES==1 and count('stop')==1)",
    'stop_during_save_cleanup_cannot_commit_new_snapshot': "local c=make();c:save();RESTORE_ERROR=true;RELEASE_REJECT=true;fail(function()c:retry(false)end);RELEASE_REJECT=false;ON_RELEASE=function()assert(c:stop()==false)end;local n=CAPTURES;fail(function()c:save()end);assert(CAPTURES==n and not c:snapshot().canSave)",
    'twenty_retries_preserve_snapshot_and_do_not_launch_manual_actions': "local c=make();c:save();for i=1,20 do c:retry(false)end;assert(count('restore')==20 and count('rules')==20 and count('motion')==0 and c:snapshot().retryCount==20)",
    'start_preflight_refusal_preserves_hold_checkpoint_and_recovery': "DATA.core.velocity.x=60;local c=make();c:save();c:retry(false);local generation=c.generation;BAD_VALIDATE=true;fail(function()c:start()end);local s=c:snapshot();assert(count('rules')==1 and count('motion')==0 and PAUSED and s.waiting and s.saved and s.canRetry and not s.error and RELEASES==0 and c.generation==generation);BAD_VALIDATE=false;c:start();assert(not PAUSED and count('motion')==1 and c:snapshot().canRetry)",
    'held_retry_preflight_refusal_preserves_hold_and_attempt_count': "DATA.requiresStart=true;local c=make();c:save();c:retry(false);local n=#CALLS;local generation=c.generation;BAD_VALIDATE=true;fail(function()c:retry(false)end);local s=c:snapshot();assert(#CALLS==n and RELEASES==0 and PAUSED and s.waiting and s.canSave and s.canRetry and s.retryCount==1 and not s.error and c.generation==generation);BAD_VALIDATE=false;c:retry(false);assert(c:snapshot().retryCount==2 and PAUSED)",
    'availability_snapshot_never_releases_hold': "DATA.requiresStart=true;local c=make();c:save();c:retry(false);BAD_VALIDATE=true;local s=c:snapshot(true);assert(s.waiting and s.canRetry and not s.readyToStart and RELEASES==0)",
    'held_scope_rejection_also_releases_before_returning': "DATA.requiresStart=true;local c=make();c:save();c:retry(false);CTX.party='new';fail(function()c:start()end);assert(RELEASES==1 and not c:snapshot().waiting)",
    'held_mutation_cleanup_failure_can_recover_through_save': "DATA.requiresStart=true;local c=make();c:save();c:retry(false);RULE_REJECT=true;RELEASE_REJECT=true;fail(function()c:start()end);assert(c:snapshot().cleanupPending and c:snapshot().canSave);RELEASE_REJECT=false;RULE_REJECT=false;c:save();assert(not c:snapshot().cleanupPending and c:snapshot().canRetry)",
    'nested_action_while_waiting_does_not_cancel_outer_action': "DATA.requiresStart=true;local c=make();c:save();c:retry(false);ON_VALIDATE=function()fail(function()c:start()end,'already running');assert(RELEASES==0)end;c:start();assert(count('motion')==1 and RELEASES==0)",
    'rejected_recipe_start_keeps_unsaved_editor_and_never_arms': "local c=make();c:edit();local n=#CALLS;RECIPE_ERROR=true;fail(function()c:start()end,'Review this bot');local s=c:snapshot();assert(PAUSED and s.waiting and not s.saved and not s.error and #CALLS==n and RELEASES==0 and not c.busy);RECIPE_ERROR=false;c:start();assert(not PAUSED and count('manual')==1)",
    'rejected_recipe_preserves_saved_checkpoint_across_save_retry_start': r'''
      local c=make();c:save();c:edit();DATA.participants[1].position.x=999
      local n=#CALLS;local generation=c.generation;RECIPE_ERROR=true
      for _,action in ipairs({'save','retry','start'})do
        fail(function()c[action](c)end,'Review this bot')
        local s=c:snapshot();assert(PAUSED and s.waiting and s.saved and s.canRetry and not s.error and not s.cleanupPending)
        assert(#CALLS==n and RELEASES==0 and c.generation==generation and s.retryCount==0 and not s.busy)
      end
      RECIPE_ERROR=false;RULES[1].steps={{kind='wait',seconds=.8}}
      assert(not c:retry(false));assert(c:confirmRetry(false));assert(SAVED_COPIES[1].participants[1].position.x==10 and not CALLS[#CALLS].specs[1].steps)
      c:start();assert(not PAUSED and count('manual')==1)
    ''',
    'rejected_recipe_while_running_does_not_stop_existing_rules': "local c=make();c:save();c:edit();c:start();local n=#CALLS;RECIPE_ERROR=true;fail(function()c:retry(false)end,'Review this bot');assert(#CALLS==n and ARMED and not PAUSED and c:snapshot().canRetry and not c:snapshot().error and RELEASES==0)",
    'invalid_recipe_shape_is_preflight_for_start_and_retry': "local c=make();c:save();c:edit();local n=#CALLS;for _,bad in ipairs({false,function()end})do RULES=bad;fail(function()c:start()end);fail(function()c:retry(false)end);assert(PAUSED and c:snapshot().waiting and not c:snapshot().error and #CALLS==n and RELEASES==0)end;RULES={};for i=1,13 do RULES[i]={bot_token=tostring(i)}end;fail(function()c:start()end);fail(function()c:retry(false)end);assert(#CALLS==n and PAUSED)",
    'six_complete_portable_sequences_use_independent_copy_budgets': r'''
      local c=make();RULES={}
      for i=1,6 do
        RULES[i]={bot_token='bot'..i,trigger_kind='manual',steps={}}
        for j=1,1024 do
          RULES[i].steps[j]={kind='action',action_slot=1,target_kind='point',point={x=j,y=i,z=0}}
        end
      end
      c:save();assert(c:snapshot().ruleCount==6)
      RULES[6].steps[1024].point.x=198
      assert(not c:retry(false));assert(c:confirmRetry(false));assert(PAUSED and CALLS[3].specs[6].steps[1024].point.x==1024)
      c:start();assert(ARMED and not PAUSED)
    ''',
    'recipe_copy_is_detached_before_native_stop_callback': "local c=make();RULES[1].steps={{kind='wait',seconds=.5}};c:save();ON_STOP=function()RULES[1].steps[1].seconds=9 end;c:retry(false);assert(CALLS[3].specs[1].steps[1].seconds==.5)",
    'recipe_capture_nested_actions_cannot_cancel_outer_preflight': "local c=make();c:save();c:edit();ON_CAPTURE_RULES=function()fail(function()c:start()end,'already running');fail(function()c:retry(false)end,'already running');fail(function()c:save()end,'already running');assert(PAUSED and RELEASES==0)end;c:start();assert(count('manual')==1 and not PAUSED and RELEASES==0)",
    'recipe_capture_scope_loss_still_releases_held_editor': "for _,action in ipairs({'save','retry','start'})do local c=make();c:save();c:edit();local n=count('rules');ON_CAPTURE_RULES=function()CTX.world=CTX.world..'x';error('recipe read interrupted')end;fail(function()c[action](c)end);assert(not PAUSED and not c:snapshot().waiting and c:snapshot().error and count('rules')==n);ON_CAPTURE_RULES=nil end",
    'retry_recipe_capture_invalidation_never_restores_checkpoint': "local c=make();c:save();c:edit();ON_CAPTURE_RULES=function()c:invalidate('recipe cancelled')end;fail(function()c:retry(false)end);assert(not PAUSED and count('restore')==0 and count('rules')==0 and not c:snapshot().canRetry)",
    'held_validate_scope_loss_still_releases_without_restore': "local c=make();c:save();c:edit();ON_VALIDATE=function()CTX.party='new';return false end;fail(function()c:retry(false)end);assert(not PAUSED and RELEASES==1 and count('restore')==0 and c:snapshot().error)",
    'save_failure_after_marked_native_mutation_releases_and_requires_new_save': "local c=make();c:save();c:edit();CAPTURE_MUTATES=true;CAPTURE_ERROR=true;fail(function()c:save()end,'capture error');local s=c:snapshot();assert(s.saved and not s.waiting and not s.canRetry and s.error and RELEASES==1 and not PAUSED);CAPTURE_ERROR=false;c:save();assert(c:snapshot().canRetry and not c:snapshot().error)",
    'save_validation_failure_after_native_mutation_is_not_preflight_refusal': "local c=make();c:save();c:edit();CAPTURE_MUTATES=true;BAD_VALIDATE=true;fail(function()c:save()end);assert(not PAUSED and RELEASES==1 and c:snapshot().saved and c:snapshot().error and not c:snapshot().canRetry)",
    'marked_successful_capture_preserves_owned_pause': "local c=make();c:save();c:edit();CAPTURE_MUTATES=true;DATA.participants[1].position.x=321;c:save();assert(PAUSED and RELEASES==0 and c:snapshot().waiting and not c:snapshot().error);c:retry(false);assert(SAVED_COPIES[1].participants[1].position.x==321)",
    'recipe_refusal_never_invokes_capture_mutation_callback': "local c=make();c:save();c:edit();local n=CAPTURES;CAPTURE_MUTATES=true;CAPTURE_ERROR=true;RECIPE_ERROR=true;fail(function()c:save()end,'Review this bot');assert(CAPTURES==n and PAUSED and RELEASES==0 and not c:snapshot().error)",
}
results = []
for name, body in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    try:
        lua.execute(SETUP)
        lua.globals().MODULE = lua.execute(SOURCE)
        lua.execute(body)
        results.append({'name': name, 'passed': True})
    except Exception as exc:
        results.append({'name': name, 'passed': False, 'error': str(exc)})
receipt = {'source': str(PATH.relative_to(ROOT)), 'sha256': hashlib.sha256(PATH.read_bytes()).hexdigest(),
           'passed': sum(x['passed'] for x in results), 'total': len(results), 'cases': results}
print(json.dumps(receipt, indent=2))
raise SystemExit(0 if receipt['passed'] == receipt['total'] else 1)
