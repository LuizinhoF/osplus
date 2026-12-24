"""Exercise actual ordered bot rules and native adapter against scoped fake actors."""
from pathlib import Path
import ast
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

RULES = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_bot_rules.lua'
RUNTIME = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_bot_runtime.lua'


def fixture_setup(name):
    """Reuse only the fake-engine setup, without executing another test suite."""
    tree = ast.parse((Path(__file__).parent / name).read_text(encoding='utf-8-sig'))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'SETUP' for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError('fixture setup missing')


EXTRA = r'''
function sequence(bot,trigger)
 local s=spec(bot,trigger)
 s.steps={{kind='action',action_slot=1,target_kind='core'},
  {kind='wait',seconds=.3},{kind='action',action_slot=2,target_kind='participant',target_token='self'}}
 return s
end
'''

DOMAIN_CASES = {
    'saturated_queue_does_not_leave_trigger_waiting_forever': r"""
        local c=make();local s=sequence();s.delay=.2
        c:configure(s);c:configure(spec('bot2','ability'));c:run('bot1');c:pump()
        c:arm('bot2');for i=1,64 do c:capture(event(i))end
        fire();c:pump()
        assert(row(c).state=='stopped' and row(c).detail:find('queue is full') and #NATIVE==1)
    """,
    'ordered_native_attempts_wait_exact_requested_duration': "local c=make();c:configure(sequence());c:run('bot1');c:pump();assert(#NATIVE==1 and NATIVE[1].command.action_slot==1 and TIMERS[1].seconds==.3 and row(c).step_index==2 and row(c).state=='waiting');fire();c:pump();assert(#NATIVE==2 and NATIVE[2].command.action_slot==2 and row(c).state=='complete' and row(c).step_index==3)",
    'no_artificial_completion_wait': "local s=sequence();table.remove(s.steps,2);local c=make();c:configure(s);c:run('bot1');c:pump();assert(#NATIVE==2 and NEXT_TIMER==0 and row(c).state=='complete')",
    'chained_cast_waits_for_recovery_without_repeating_action_or_authored_wait': r"""
        local c=make();c:configure(sequence());ON_EXECUTE=function()ROSTER.bot1.active_cast=true end
        c:run('bot1');c:pump();assert(NEXT_TIMER==1 and TIMERS[1].seconds==.3)
        GAME_TIME=.31;fire(1);c:pump()
        assert(#NATIVE==1 and row(c).state=='waiting' and row(c).step_index==3 and row(c).detail=='Step 3: waiting for previous ability',row(c).detail)
        local n=#NOTIFICATIONS
        for i=2,6 do
            assert(NEXT_TIMER==i and TIMERS[i].seconds>0 and TIMERS[i].seconds<=.12)
            GAME_TIME=GAME_TIME+TIMERS[i].seconds;fire(i);fire(i);c:pump();assert(#NATIVE==1 and #NOTIFICATIONS==n)
        end
        ROSTER.bot1.active_cast=false;fire(7);c:pump();fire(7);c:pump()
        assert(#NATIVE==2 and row(c).attempts==2 and NEXT_TIMER==7 and row(c).state=='complete')
    """,
    'consecutive_actions_resume_once_each_with_independent_deadlines': r"""
        local c=make();local s=sequence();s.steps={s.steps[1],s.steps[3],s.steps[1]}
        c:configure(s);ON_EXECUTE=function()ROSTER.bot1.active_cast=true end
        GAME_TIME=10;c:run('bot1');c:pump()
        for i=1,2 do
            assert(row(c).state=='waiting' and row(c).step_index==i+1 and NEXT_TIMER==i)
            GAME_TIME=GAME_TIME+3.5;ROSTER.bot1.active_cast=false;fire(i);c:pump()
        end
        assert(#NATIVE==3 and row(c).state=='complete' and NEXT_TIMER==2)
    """,
    'timeout_in_game_time_including_late_callback_and_detail_preserved_during_setup': r"""
        local c=make();c:configure(sequence());ON_EXECUTE=function()ROSTER.bot1.active_cast=true end
        GAME_TIME=100;c:run('bot1');c:pump();GAME_TIME=100.3;fire();c:pump()
        GAME_TIME=105.28;fire();c:pump();assert(row(c).state=='waiting' and TIMERS[NEXT_TIMER].seconds<=.021)
        GAME_TIME=106;ROSTER.bot1.active_cast=false;fire();c:pump()
        assert(#NATIVE==1 and row(c).state=='stopped' and row(c).detail=='Step 3: previous ability timed out')
        c:stop(nil,'Editing setup');assert(row(c).state=='stopped' and row(c).detail=='Step 3: previous ability timed out')
        c:configure(sequence());assert(row(c).state=='disarmed' and row(c).step_index==0)
    """,
    'never_ready_or_frozen_clock_cannot_schedule_forever': r"""
        local c=make();c:configure(sequence());ON_EXECUTE=function()ROSTER.bot1.active_cast=true end
        c:run('bot1');c:pump()
        for i=1,100 do if row(c).state=='waiting' then fire();c:pump()end end
        assert(#NATIVE==1 and row(c).state=='stopped' and row(c).detail=='Step 3: previous ability timed out')
    """,
    'stop_edit_and_retry_suppress_stale_recovery_callbacks': r"""
        local c=make();c:configure(sequence());ON_EXECUTE=function()ROSTER.bot1.active_cast=true end
        c:run('bot1');c:pump();fire();c:pump();local old=NEXT_TIMER
        c:stop(nil,'Editing setup');assert(#CANCELED==1 and CANCELED[1]==old and row(c).state=='disarmed')
        ROSTER.bot1.active_cast=false;ON_EXECUTE=nil;GAME_TIME=99;c:run('bot1');c:pump()
        for i=1,80 do fire(old)end
        assert(c:snapshot().pending==0 and c:snapshot().dropped==0 and #NATIVE==2)
        fire();c:pump();assert(row(c).state=='complete' and #NATIVE==3)
    """,
    'recovery_rechecks_targets_and_cannot_cross_session': r"""
        for _,change in ipairs({'target','session','authority'})do
            local c=make();c:configure(sequence());ON_EXECUTE=function()ROSTER.bot1.active_cast=true end
            c:run('bot1');c:pump();fire();c:pump();assert(row(c).state=='waiting')
            ROSTER.bot1.active_cast=false
            if change=='target' then ROSTER.self.identity='new' elseif change=='session' then CTX.session=12345 else ROSTER.bot1.authority=false end
            fire();c:pump()
            assert(row(c).state=='invalid' and #NATIVE==1)
            c:stop(nil,'Editing setup');assert(row(c).state=='invalid' and row(c).detail:find('Step 3: '))
            NATIVE={};ROSTER.bot1.authority=true
        end
    """,
    'native_rejection_after_recovery_stops_without_resubmitting': r"""
        local c=make();c:configure(sequence());ON_EXECUTE=function()ROSTER.bot1.active_cast=true end
        c:run('bot1');c:pump();fire();c:pump()
        ROSTER.bot1.active_cast=false;CAST_REJECT=true;fire();c:pump();fire();c:pump()
        assert(row(c).state=='stopped' and row(c).detail=='Step 3: Cooldown' and #NATIVE==2 and NEXT_TIMER==2)
    """,
    'bad_clock_and_missing_cast_receipt_are_never_treated_as_ready': r"""
        for _,fault in ipairs({'nan','rewind','unknown'})do
            local c=make();c:configure(sequence());ON_EXECUTE=function()ROSTER.bot1.active_cast=true end
            GAME_TIME=5;c:run('bot1');c:pump();fire();c:pump();assert(row(c).state=='waiting')
            if fault=='unknown' then ROSTER.bot1.active_cast=nil else
                ROSTER.bot1.active_cast=false;GAME_TIME=fault=='nan' and 0/0 or 4
            end
            fire();c:pump()
            assert(#NATIVE==1 and (row(c).state=='stopped' or row(c).state=='invalid'))
            NATIVE={};ROSTER.bot1.active_cast=false
        end
    """,
    'edit_while_preparing_recovery_never_schedules_or_executes_retired_step': r"""
        local c=make();local s=sequence();table.remove(s.steps,2)
        c:configure(s);ON_EXECUTE=function()ROSTER.bot1.active_cast=true end
        ON_CHANGE=function(_,state)if state=='waiting' then c:stop(nil,'Editing setup')end end
        c:run('bot1');c:pump()
        assert(#NATIVE==1 and NEXT_TIMER==0 and row(c).state=='disarmed')
    """,
    'busy_just_after_move_notification_rechecks_same_step_and_never_double_dispatches': r"""
        local c=make();local s=sequence();s.steps={s.steps[1],{kind='move',point={x=600,y=0,z=0}}}
        c:configure(s);ON_CHANGE=function(_,state)
            if state=='moving' then ROSTER.bot1.active_cast=true;ON_CHANGE=nil end
        end
        c:run('bot1');c:pump()
        assert(#NATIVE==1 and NEXT_MOVE==0 and row(c).state=='waiting' and row(c).step_index==2)
        ROSTER.bot1.active_cast=false;fire();c:pump();assert(NEXT_MOVE==1)
        MOVES[1].callback(true);c:pump();assert(row(c).state=='complete')
    """,
    'native_rejection_stops_chain_at_exact_step': "local c=make();c:configure(sequence());c:run('bot1');c:pump();CAST_REJECT=true;fire();c:pump();assert(#NATIVE==2 and not row(c).accepted and row(c).state=='stopped' and row(c).detail=='Step 3: Cooldown')",
    'native_exception_stops_without_advancing': "CAST_ERROR=true;local c=make();c:configure(sequence());c:run('bot1');c:pump();assert(#NATIVE==1 and NEXT_TIMER==0 and row(c).state=='stopped' and row(c).step_index==1)",
    'range_entry_delay_then_sequence_wait_are_distinct': "local s=sequence(nil,'core_enter');s.delay=.2;local c=make();c:configure(s);c:arm('bot1');c:captureRange(rangeEvent(c));c:pump();assert(#NATIVE==0 and TIMERS[1].seconds==.2);fire(1);c:pump();assert(#NATIVE==1 and TIMERS[2].seconds==.3);fire(2);c:pump();assert(#NATIVE==2 and row(c).state=='complete')",
    'range_condition_is_not_reapplied_to_later_steps': "local s=sequence(nil,'core_exit_warning');local c=make();c:configure(s);c:arm('bot1');c:captureRange(rangeEvent(c,nil,'exit_warning'));c:pump();RANGE_VALID=false;fire();c:pump();assert(#NATIVE==2 and row(c).state=='complete')",
    'range_core_replacement_invalidates_pending_sequence': "local s=sequence(nil,'core_enter');local c=make();c:configure(s);c:arm('bot1');c:captureRange(rangeEvent(c));c:pump();CORE.identity='new-core';fire();c:pump();assert(#NATIVE==1 and row(c).state=='invalid')",
    'late_timer_after_edit_cannot_execute_old_recipe': "local c=make();c:configure(sequence());c:run('bot1');c:pump();local old=NEXT_TIMER;c:configure(sequence());fire(old);c:pump();assert(#NATIVE==1 and row(c).state=='disarmed' and #CANCELED==1)",
    'cancel_stops_wait_and_queued_late_callback': "local c=make();c:configure(sequence());c:run('bot1');c:pump();fire();c:stop('bot1');c:pump();assert(#NATIVE==1 and row(c).state=='disarmed')",
    'removal_cancels_timer_without_touching_sibling': "local c=make();c:configure(sequence());c:configure(sequence('bot2'));c:run('bot1');c:run('bot2');c:pump();local t=NEXT_TIMER;c:remove('bot1');fire(t);c:pump();assert(row(c,'bot1')==nil and row(c,'bot2').state=='complete' and #NATIVE==3)",
    'later_step_target_change_cancels_entire_sequence': "local s=sequence();s.steps[3].target_token='guest';local c=make();c:configure(s);c:run('bot1');c:pump();assert(c:invalidateParticipant('guest','guest-pawn',{bot1=row(c).generation}));fire();c:pump();assert(#NATIVE==1 and row(c).state=='invalid')",
    'world_party_authority_changes_fence_every_step': "for _,change in ipairs({'world','party','role'})do local c=make();c:configure(sequence());c:run('bot1');c:pump();local old=CTX[change];CTX[change]='changed';fire();c:pump();assert(row(c).state=='invalid');CTX[change]=old end;assert(#NATIVE==3)",
    'duplicate_wait_callback_cannot_skip_or_repeat_next_wait': "local s=sequence();table.insert(s.steps,3,{kind='wait',seconds=.7});local c=make();c:configure(s);c:run('bot1');c:pump();fire(1);fire(1);c:pump();assert(row(c).step_index==3 and TIMERS[2].seconds==.7);fire(1);c:pump();assert(row(c).step_index==3 and #NATIVE==1);fire(2);c:pump();assert(#NATIVE==2 and row(c).state=='complete')",
    'synchronous_timer_callback_queues_without_reentry': "local c=make();c:configure(sequence());ON_SCHEDULE=function()fire();c:pump()end;c:run('bot1');c:pump();assert(#NATIVE==1);c:pump();assert(#NATIVE==2 and row(c).state=='complete')",
    'wait_scheduler_rejection_is_visible': "SCHEDULE_ERROR=true;local c=make();c:configure(sequence());c:run('bot1');c:pump();assert(#NATIVE==1 and row(c).state=='stopped' and row(c).step_index==2 and row(c).detail:find('timer rejected'))",
    'callback_cancellation_while_scheduling_retires_returned_timer': "local c=make();c:configure(sequence());ON_SCHEDULE=function()c:stop('bot1')end;c:run('bot1');c:pump();fire();c:pump();assert(#NATIVE==1 and #CANCELED==1 and row(c).state=='disarmed')",
    'snapshot_and_input_copies_preserve_order_waits_and_targets': "local c=make();local s=sequence();s.steps[3]={kind='action',action_slot=4,target_kind='point',point={x=1,y=2,z=3}};c:configure(s);s.steps[2].seconds=9;s.steps[3].point.x=8;local snap=row(c);snap.spec.steps[1].action_slot=4;c:run('bot1');c:pump();assert(TIMERS[1].seconds==.3 and NATIVE[1].command.action_slot==1);fire();c:pump();assert(NATIVE[2].aim.position.x==1 and NATIVE[2].command.action_slot==4)",
    'wait_only_recipe_is_supported': "local c=make();local s=sequence();s.action_slot=nil;s.steps={{kind='wait',seconds=.1}};c:configure(s);c:run('bot1');c:pump();fire();c:pump();assert(#NATIVE==0 and row(c).state=='complete')",
    'zero_waits_do_not_delay_the_next_action_or_change_its_number': r"""
        local c=make();local s=sequence();s.steps={}
        for i=1,200 do s.steps[i]={kind='wait',seconds=0}end
        s.steps[201]={kind='action',action_slot=2,target_kind='core'}
        c:configure(s);c:run('bot1');c:pump()
        assert(#NATIVE==1 and NEXT_TIMER==0 and row(c).state=='complete' and row(c).step_index==201)
        CAST_REJECT=true;c:run('bot1');c:pump()
        assert(#NATIVE==2 and row(c).detail=='Step 201: Cooldown')
    """,
    'dispatch_remains_bounded_for_real_commands_and_finishes_on_the_boundary': r"""
        local c=make();local s=sequence();s.steps={}
        for i=1,32 do s.steps[i]={kind='action',action_slot=2,target_kind='core'}end
        s.steps[33]={kind='wait',seconds=0};c:configure(s);c:run('bot1');c:pump()
        assert(#NATIVE==16 and row(c).state=='running' and row(c).step_index==17)
        c:pump();assert(#NATIVE==32 and row(c).state=='complete' and row(c).step_count==33)
    """,
    'malformed_steps_are_rejected_before_native_calls': "local c=make();for _,steps in ipairs({{}, {[2]={kind='wait',seconds=1}}, {{kind='wait',seconds=-1}}, {{kind='wait',seconds=61}}, {{kind='move'}}, {{kind='action',action_slot=5,target_kind='core'}}, {{kind='action',action_slot=2,target_kind='core',input_event=2}}})do local s=sequence();s.steps=steps;failed(function()c:configure(s)end)end;assert(#NATIVE==0 and #c:snapshot().rules==0)",
    'queue_pressure_stops_wait_instead_of_leaving_stuck_chain': "local c=make();c:configure(sequence());c:configure(spec('bot2','ability'));c:run('bot1');c:pump();c:arm('bot2');for i=1,64 do c:capture(event(i))end;fire();c:pump();assert(row(c).state=='stopped' and row(c).detail:find('queue is full'))",
    'reentrant_native_edit_stops_old_sequence_progress': "local c=make();c:configure(sequence());ON_EXECUTE=function()ON_EXECUTE=nil;c:configure(sequence())end;c:run('bot1');c:pump();assert(#NATIVE==1 and NEXT_TIMER==0 and row(c).state=='disarmed' and row(c).step_index==0)",
    'reentrant_display_scope_change_cannot_cast': "local c=make();c:configure(sequence());ON_CHANGE=function(_,_,detail)if detail=='Step 1: action requested'then CTX.world='other'end end;c:run('bot1');c:pump();assert(#NATIVE==0 and row(c).state=='invalid')",
}

RUNTIME_CASES = {
    'timer_stop_cannot_spawn_a_new_helper_after_pawn_change': r"""
        local c=make();c:configure(sequence());c:run('bot1');c:pump()
        assert(row(c).state=='waiting');replace('bot1');CALLS={}
        c:stopRule('bot1');assert(next(c.timers)==nil and count('spawn')==0 and count('load')==0)
    """,
    'late_timer_receipt_with_unreadable_actor_is_ignored': r"""
        local c=make();c:configure(sequence());c:run('bot1');c:pump()
        local h=HELPERS[1];local original=h.GetFullName
        function h:GetFullName()error('Identity gone')end
        c:timerElapsed(h,h.generation);h.GetFullName=original
        assert(row(c).state=='waiting' and count('cast')==1)
        c:timerElapsed(h,h.generation);c:pump()
        assert(row(c).state=='complete' and count('cast')==2)
    """,
    'timer_native_exception_retires_callback_before_next_trial': r"""
        GAME_THREAD=true;local c=make();c:configure(sequence());local h=HELPERS[1]
        local schedule=h.OSPlus_Schedule
        function h:OSPlus_Schedule(seconds,generation)
            schedule(self,seconds,generation);error('Timer setup failed after native activation')
        end
        c:run('bot1');local old=h.generation
        assert(row(c).state=='stopped' and next(c.timers)==nil and count('cancel')==1)
        h.OSPlus_Schedule=schedule;c:run('bot1');c:timerElapsed(h,old)
        assert(count('cast')==2 and row(c).state=='waiting')
        c:timerElapsed(h,h.generation);assert(count('cast')==3 and row(c).state=='complete')
    """,
    'range_native_exception_retires_observer_before_retry': r"""
        local c=make();c:configure(rangeSpec());local h=HELPERS[1]
        ON_RANGE_ARM=function()error('Range setup failed after native activation')end
        assert(not c:arm('bot1'))
        assert(not h.RangeActive and count('range_stop')==1 and next(c.ranges)==nil)
        ON_RANGE_ARM=nil;assert(c:arm('bot1'));edge(c,h,1);c:pump();assert(count('cast')==1)
    """,
    'target_and_trigger_do_not_scan_their_cast_instances': r"""
        GAME_THREAD=true;local c=make();local reads=0
        for _,token in ipairs({'self','guest'})do
            local items=ROSTER[token].ps.AbilitySystemComponent.ActivatableAbilities.Items
            function items:GetArrayNum()reads=reads+1;return #self end
        end
        local s=sequence(nil,'ability');s.steps={s.steps[3]}
        c:configure(s);c:arm('bot1');c:observeCommitted(committedAbility('guest',3),true)
        assert(count('cast')==1 and HELPERS[1].LastCommand.target==ROSTER.self.pawn)
        assert(reads==0,'Unneeded participant ability scans: '..reads)
    """,
    'target_owner_change_still_fences_action_without_activity_scan': r"""
        GAME_THREAD=true;local c=make();local s=sequence();c:configure(s);c:run('bot1')
        ROSTER.self.ps.AbilitySystemComponent.OwnerActor=ROSTER.guest.ps
        local h=HELPERS[1];c:timerElapsed(h,h.generation)
        assert(count('cast')==1 and row(c).state=='invalid')
    """,
    'unavailable_core_blocks_arming_and_immediate_use_without_destroying_drafts': r"""
        local c=make();GS.CurrentRock=nil
        for _,trigger in ipairs({'manual','core_enter','core_exit_warning'})do
            local s=sequence(nil,trigger);table.insert(s.steps,1,{kind='wait',seconds=0})
            c:configure(s);local draft=c:captureRules()
            local why=failed(function()c:validateStart(draft)end)
            assert(why:find('Practice Core is unavailable') and row(c).state=='disarmed')
            assert(#c:captureRules()[1].steps==4 and count('range_arm')==0 and count('cast')==0)
        end
        GS.CurrentRock=CORE;local ok,needsCore=c:validateStart(c:captureRules());assert(ok and needsCore==true)
    """,
    'later_actions_resolve_the_core_when_the_step_runs': r"""
        GAME_THREAD=true;local c=make();local s=sequence();GS.CurrentRock=nil
        table.insert(s.steps,1,{kind='wait',seconds=.25});c:configure(s)
        local ok,needsCore=c:validateStart(c:captureRules());assert(ok and needsCore==false)
        c:arm('bot1');c:runManualRules()
        assert(row(c).state=='waiting' and count('cast')==0)
        local h=HELPERS[1];GS.CurrentRock=CORE;c:timerElapsed(h,h.generation)
        assert(count('cast')==1 and h.LastCommand.target==CORE)
        GS.CurrentRock=nil;c:timerElapsed(h,h.generation)
        assert(count('cast')==2 and h.LastCommand.target==ROSTER.self.pawn and row(c).state=='complete')
    """,
    'core_still_missing_at_action_stops_with_exact_step': r"""
        GAME_THREAD=true;local c=make();local s=sequence();GS.CurrentRock=nil
        table.insert(s.steps,1,{kind='wait',seconds=.25});c:configure(s)
        assert(c:validateStart(c:captureRules()));c:arm('bot1');c:runManualRules()
        local h=HELPERS[1];c:timerElapsed(h,h.generation)
        assert(row(c).state=='invalid' and row(c).detail:find('Step 2') and count('cast')==0)
    """,
    'failed_group_preparation_retires_old_execution_but_keeps_all_previous_recipes': r"""
        ROSTER.bot3=player('bot3',true)
        local c,h=rangeConfigured();c:configure(sequence('bot2'));c:configure(sequence('bot3'))
        local candidate=c:captureRules();candidate[1]=sequence()
        ROSTER.bot2.pawn.abilities[2].InputCastType=2
        failed(function()c:restoreRules(candidate,true)end)
        assert(#c:captureRules()==3 and row(c).spec.range_slot==2 and c:rangePreview('bot1',2).available)
        assert(row(c,'bot3').spec.steps[2].seconds==.3 and count('cast')==0 and not h.RangeActive)
        ROSTER.bot2.pawn.abilities[2].InputCastType=1
        assert(c:restoreRules(c:captureRules(),true) and row(c,'bot3').state=='armed' and h.RangeActive)
    """,
    'twelve_simultaneous_sequences_with_independent_timers_and_one_cancel': r"""
        GAME_THREAD=true;local c=make()
        for i=1,12 do
            local key='bot'..i;ROSTER[key]=player(key,true)
            local s=sequence(key);s.steps[2].seconds=i/10
            c:configure(s)
        end
        local saved=c:captureRules();assert(c:restoreRules(saved,true));CALLS={}
        c:runManualRules();assert(count('cast')==12 and count('schedule')==12)
        c:stopRule('bot5')
        for i=12,1,-1 do
            local h=HELPERS[i];assert(h.delay==i/10)
            c:timerElapsed(h,h.generation);c:timerElapsed(h,h.generation)
            assert(row(c,'bot'..i).state==(i==5 and 'disarmed' or 'complete'))
        end
        assert(count('cast')==23 and count('hook')==0 and count('load')==0 and count('spawn')==0)
        assert(next(c.timers)==nil)
    """,
    'start_strike_wait_300_move_finishes_without_maintenance_tick': r"""
        GAME_THREAD=true;local c=make();local s=sequence()
        s.steps[1]={kind='action',action_slot=1,target_kind='participant',target_token='self'}
        s.steps[3]={kind='move',point={x=650,y=200,z=0}}
        c:configure(s);c:arm('bot1');local h=HELPERS[1];CALLS={}
        c:runManualRules()
        assert(count('cast')==1 and h.LastCommand.slot==1 and row(c).state=='waiting' and h.delay==.3)
        local id=h.generation;assert(count('move')==0)
        c:timerElapsed(h,id)
        assert(count('move')==1 and row(c).state=='moving' and h.MoveDestination.x==650)
        c:timerElapsed(h,id);assert(count('move')==1)
        h.Bot.position={X=650,Y=200,Z=92};h.MoveActive=false;h.tick=false
        h.LastMoveGeneration=h.MoveGeneration;h.LastMoveResult=1
        HOOKS[CLASS_PATH..':OSPlus_MoveFinished'](h,h.MoveGeneration,1)
        assert(row(c).state=='complete' and count('cast')==1 and count('move')==1)
        assert(count('load')==0 and count('spawn')==0 and count('hook')==0)
    """,
    'manual_trigger_delay_and_wait_start_on_their_own_event': r"""
        GAME_THREAD=true;local c=make();local s=sequence();s.delay=.125
        c:configure(s);c:arm('bot1');local h=HELPERS[1];c:runManualRules()
        assert(count('cast')==0 and h.delay==.125 and count('schedule')==1)
        c:timerElapsed(h,h.generation)
        assert(count('cast')==1 and h.delay==.3 and count('schedule')==2)
        c:timerElapsed(h,h.generation);assert(count('cast')==2 and row(c).state=='complete')
    """,
    'manual_dispatch_defers_outside_game_thread': r"""
        local c=make();c:configure(sequence());c:arm('bot1');c:runManualRules()
        assert(count('cast')==0 and count('schedule')==0)
        c:pump();assert(count('cast')==1 and count('schedule')==1)
    """,
    'manual_group_validation_precedes_first_action': r"""
        GAME_THREAD=true;local c=make()
        for i=1,2 do c:configure(sequence('bot'..i));c:arm('bot'..i)end
        ROSTER.bot2.pawn.dead=true
        failed(function()c:runManualRules()end);c:pump()
        assert(count('cast')==0 and count('schedule')==0 and c:snapshot().pending==0)
    """,
    'rejected_first_edit_is_not_published_or_saved': r"""
        local c=make();ROSTER.bot1.pawn.abilities[2].InputCastType=2
        failed(function()c:configure(sequence())end)
        assert(#c:captureRules()==0 and row(c)==nil and count('cast')==0)
        ROSTER.bot1.pawn.abilities[2].InputCastType=1
        c:configure(sequence());assert(#c:captureRules()==1 and row(c).state=='disarmed')
    """,
    'rejected_replacement_preserves_previous_range_preview_and_rearming': r"""
        local c,h=rangeConfigured();local bad=rangeSpec();bad.action_slot=3;bad.range_slot=3
        ROSTER.bot1.pawn.abilities[3].TargetingInfo.TargetingMode=2
        failed(function()c:configure(bad)end)
        assert(row(c).state=='disarmed' and row(c).spec.range_slot==2 and not h.RangeActive)
        assert(c:rangePreview('bot1',2).available and c:arm('bot1'))
        edge(c,h,1);c:pump();assert(count('cast')==1)
    """,
    'new_helper_failure_does_not_invalidate_another_bot': r"""
        local c,h=rangeConfigured();CONFIGURE_REJECT=true
        failed(function()c:configure(sequence('bot2'))end)
        assert(row(c,'bot2')==nil and row(c).state=='armed' and h.RangeActive and count('destroy')==1)
        edge(c,h,1);c:pump();assert(count('cast')==1)
    """,
    'configuration_resolves_repeated_targets_once_per_validation': r"""
        local c=make();local s=sequence();local reads=0
        function ROSTER.self.ps:GetPawn()reads=reads+1;return self.pawn end
        c:configure(s);local baseline=reads;reads=0
        for i=4,203 do s.steps[i]=s.steps[3] end
        c:configure(s);assert(reads<=baseline+1,'Participant reads: '..reads..' baseline: '..baseline)
        replace('self');assert(not c:arm('bot1') and count('cast')==0)
    """,
    'ability_commits_skip_native_lookups_without_an_armed_listener': r"""
        GAME_THREAD=true;local c=configured('manual');local a=committedAbility('guest',3);local reads=0
        function a:GetOwningPlayerState()reads=reads+1;return self.ps end
        c:arm('bot1');c:observeCommitted(a,true)
        assert(reads==0 and count('cast')==0)
        c:configure(sequence('bot1','ability'));c:arm('bot1');c:observeCommitted(a,true)
        assert(reads==1 and count('cast')==1)
        for i=1,100 do c:observeCommitted(a,true)end
        assert(reads==1 and count('cast')==1)
    """,
    'native_action_wait_action_uses_existing_timer_helper': "local c=make();c:configure(sequence());c:run('bot1');c:pump();local h=HELPERS[1];assert(count('cast')==1 and h.delay==.3 and row(c).state=='waiting');GAME_THREAD=true;c:timerElapsed(h,h.generation);assert(count('cast')==2 and row(c).state=='complete' and h.LastCommand.slot==2 and count('spawn')==1)",
    'native_busy_after_wait_resumes_when_released': r"""
        local c=make();c:configure(sequence());c:run('bot1');c:pump()
        local item=ROSTER.bot1.ps.AbilitySystemComponent.ActivatableAbilities.Items[1]
        item.ActiveCount=1;local h=HELPERS[1];c:timerElapsed(h,h.generation);c:pump()
        assert(count('cast')==1 and row(c).state=='waiting' and row(c).detail=='Step 3: waiting for previous ability',row(c).detail)
        item.ActiveCount=0;GAME_TIME=.4;c:timerElapsed(h,h.generation);c:pump()
        assert(count('cast')==2 and row(c).state=='complete' and next(c.timers)==nil)
    """,
    'busy_wake_skips_future_targets_until_full_recheck_before_followup': r"""
        GAME_THREAD=true;local c=make();local s=sequence();table.remove(s.steps,2)
        local a=ROSTER.bot1.ps.AbilitySystemComponent.ActivatableAbilities.Items[1]
        ON_CAST=function()a.ActiveCount=1 end
        c:configure(s);c:run('bot1');local h=HELPERS[1]
        local reads=0
        function ROSTER.self.ps:GetPawn()reads=reads+1;return self.pawn end
        for i=1,5 do c:timerElapsed(h,h.generation)end
        assert(reads==0 and row(c).state=='waiting','Participant reads while busy: '..reads)
        replace('self');a.ActiveCount=0;c:timerElapsed(h,h.generation)
        assert(row(c).state=='invalid' and count('cast')==1 and next(c.timers)==nil)
    """,
    'twelve_scripts_recover_independently_and_stop_discards_each_outstanding_timer': r"""
        GAME_THREAD=true;local c=make();local busy={}
        for i=1,12 do
            local token='bot'..i;ROSTER[token]=player(token,true)
            local s=sequence(token);table.remove(s.steps,2)
            c:configure(s);c:arm(token)
            busy[ROSTER[token].pawn]=ROSTER[token].ps.AbilitySystemComponent.ActivatableAbilities.Items[1]
        end
        ON_CAST=function(h)if h.LastCommand.slot==1 then busy[h.Bot].ActiveCount=1 end end
        c:runManualRules()
        assert(count('cast')==12 and count('schedule')==12 and #HELPERS==12)
        for i=1,12 do
            local h=HELPERS[i]
            if i%2==0 then busy[h.Bot].ActiveCount=0 end
            c:timerElapsed(h,h.generation)
        end
        assert(count('cast')==18 and count('schedule')==18)
        c:stopRules('Editing setup')
        for _,h in ipairs(HELPERS)do busy[h.Bot].ActiveCount=0;c:timerElapsed(h,h.generation)end
        assert(count('cast')==18 and count('cancel')==6 and next(c.timers)==nil)
    """,
    'unsupported_cast_edit_retains_recipe_but_stops_execution': "local c=make();local s=sequence();c:configure(s);c:run('bot1');c:pump();local h=HELPERS[1];local old=h.generation;local changed=sequence();changed.steps[3].action_slot=3;ROSTER.bot1.pawn.abilities[3].InputCastType=2;failed(function()c:configure(changed)end);assert(row(c).spec.steps[3].action_slot==2 and row(c).state=='disarmed' and row(c).detail:find('Step 3'));c:timerElapsed(h,old);c:pump();assert(count('cast')==1)",
    'slot_form_change_is_rechecked_at_later_step': "local c=make();c:configure(sequence());c:run('bot1');c:pump();ROSTER.bot1.pawn.abilities[2].InputCastType=2;local h=HELPERS[1];c:timerElapsed(h,h.generation);c:pump();assert(count('cast')==1 and row(c).state=='stopped' and row(c).detail:find('Hold/release'))",
    'later_step_target_lifecycle_notification_stops_wait': "local c=make();local s=sequence();s.steps[3].target_token='guest';c:configure(s);c:run('bot1');c:pump();local h=HELPERS[1];local old=h.generation;assert(c:participantChanged(ROSTER.guest.ps));c:pump();c:timerElapsed(h,old);c:pump();assert(count('cast')==1 and row(c).state=='invalid')",
    'capture_restore_keeps_all_steps_and_retires_old_wait': "local c=make();c:configure(sequence());local saved=c:captureRules();c:run('bot1');c:pump();local h=HELPERS[1];local old=h.generation;c:restoreRules(saved,true);c:timerElapsed(h,old);c:pump();assert(count('cast')==1 and row(c).state=='armed' and row(c).spec.steps[2].seconds==.3 and row(c).step_index==0)",
    'start_dispatches_manual_once_after_all_rules_are_armed': "local c=make();c:configure(sequence());c:configure(rangeSpec('bot2'));local saved=c:captureRules();c:restoreRules(saved,true);assert(count('cast')==0 and row(c,'bot2').state=='armed');c:runManualRules();c:pump();assert(count('cast')==1 and row(c).state=='waiting' and row(c,'bot2').state=='armed');c:runManualRules();c:pump();assert(count('cast')==1)",
    'guest_cannot_start_prepared_sequences': "local c=make();c:configure(sequence());c:arm('bot1');ROLE='guest';failed(function()c:runManualRules()end);assert(count('cast')==0)",
    'completed_sequence_has_no_idle_engine_polling': "local c=make();local s=sequence();s.steps={{kind='action',action_slot=1,target_kind='core'}};c:configure(s);c:run('bot1');c:pump();CALLS={};for i=1,100 do c:pump();c:snapshot()end;assert(#CALLS==0 and row(c).state=='complete')",
    'sequence_range_can_target_different_participants_after_trigger': "local c=make();local s=sequence(nil,'core_enter');c:configure(s);c:arm('bot1');local h=HELPERS[1];edge(c,h,1);c:pump();assert(count('cast')==1);c:timerElapsed(h,h.generation);c:pump();assert(count('cast')==2 and h.LastCommand.target==ROSTER.self.pawn)",
    'malformed_edit_cancels_old_timer_and_keeps_saved_recipe': "local c=make();c:configure(sequence());c:run('bot1');c:pump();local h=HELPERS[1];local old=h.generation;local s=sequence();s.steps[2].seconds=-1;failed(function()c:configure(s)end);assert(row(c).spec.steps[2].seconds==.3 and row(c).state=='disarmed');c:timerElapsed(h,old);c:pump();assert(count('cast')==1)",
}

results = []
for suite, cases, fixture in [('domain', DOMAIN_CASES, 'bot_rules_fixtures.py'), ('runtime', RUNTIME_CASES, 'bot_rules_runtime_fixtures.py')]:
    setup = fixture_setup(fixture)
    for name, body in cases.items():
        lua = LuaRuntime(unpack_returned_tuples=True)
        try:
            lua.execute(setup)
            domain = lua.execute(RULES.read_text(encoding='utf-8-sig'))
            if suite == 'runtime':
                lua.globals().DOMAIN = domain
                lua.execute('package.preload.party_practice_bot_rules=function()return DOMAIN end')
                lua.globals().MODULE = lua.execute(RUNTIME.read_text(encoding='utf-8-sig'))
            else:
                lua.globals().MODULE = domain
            lua.execute(EXTRA)
            lua.execute(body)
            results.append({'name': suite + '/' + name, 'passed': True})
        except Exception as exc:
            results.append({'name': suite + '/' + name, 'passed': False, 'error': str(exc)})
receipt = {'passed': sum(r['passed'] for r in results), 'total': len(results), 'cases': results,
           'sources_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in (RULES, RUNTIME)}}
print(json.dumps(receipt, indent=2))
raise SystemExit(0 if receipt['passed'] == receipt['total'] else 1)
