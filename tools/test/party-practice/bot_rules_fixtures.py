"""Run the actual bot-rule domain against authority, lifecycle and timer races."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_bot_rules.lua'
SOURCE = PATH.read_text(encoding='utf-8-sig')
SETUP = r'''
CTX={active=true,role='host',session=7,world='practice-world',party='host,guest'}
ROSTER={
 bot1={identity='pawn1',bot=true,ready=true,authority=true,active_cast=false},
 bot2={identity='pawn2',bot=true,ready=true,authority=true,active_cast=false},
 bot3={identity='pawn3',bot=true,ready=true,authority=true,active_cast=false},
 self={identity='host-pawn',bot=false,ready=true,authority=true,active_cast=false},
 guest={identity='guest-pawn',bot=false,ready=true,authority=true,active_cast=false}}
CORE={identity='core1',ready=true}
TIMERS={};NATIVE={};PLACED={};CANCELED={};NOTIFICATIONS={};NEXT_TIMER=0
RANGES={};RANGE_CANCELED={};NEXT_RANGE=0
MOVES={};MOVE_CANCELED={};NEXT_MOVE=0
function FindAllOf()error('No actor sweeps')end
function LoopAsync()error('No polling')end
function RegisterHook()error('Coordinator owns event hooks')end
function schedule(seconds,callback,bot,generation)
 if SCHEDULE_ERROR then error('timer rejected') end
 NEXT_TIMER=NEXT_TIMER+1
 local id=NEXT_TIMER
 TIMERS[id]={seconds=seconds,callback=callback,bot=bot,generation=generation}
 if ON_SCHEDULE then ON_SCHEDULE()end
 return TIMER_RESULT or id
end
function make(resolve,resolveParticipant)
 return MODULE.new({context=function()return CTX end,
  gameTime=function()return GAME_TIME or 0 end,
  resolve=resolve or function(token)return assert(ROSTER[token],'participant expired')end,
  resolveParticipant=resolveParticipant,
  resolveCore=function()return CORE end,
  execute=function(command,bot,aim,ctx)
   NATIVE[#NATIVE+1]={command=command,bot=bot.identity,aim=aim,scope=ctx.session}
   if ON_EXECUTE then ON_EXECUTE()end
   if CAST_ERROR then error('native rejection')end
   return CAST_REJECT~=true,CAST_REJECT and 'Cooldown' or 'Native accepted'
  end,
  place=function(bot,pos,yaw)PLACED[#PLACED+1]={bot=bot.identity,pos=pos,yaw=yaw};return PLACE_REJECT~=true end,
  startMove=function(command,bot,ctx,generation,callback)
   NEXT_MOVE=NEXT_MOVE+1;MOVES[NEXT_MOVE]={command=command,bot=bot.identity,generation=generation,callback=callback}
   if ON_MOVE then ON_MOVE()end;if MOVE_ERROR then error('native walk rejected')end
   return NEXT_MOVE
  end,
  cancelMove=function(id)MOVE_CANCELED[#MOVE_CANCELED+1]=id end,
  schedule=schedule,cancel=function(id)CANCELED[#CANCELED+1]=id end,
  armRange=not NO_RANGE_SUPPORT and function(s,bot,core,ctx,generation)
   if RANGE_ARM_ERROR then error('Native range unavailable')end
   NEXT_RANGE=NEXT_RANGE+1
   RANGES[NEXT_RANGE]={spec=s,bot=bot.identity,core=core.identity,scope=ctx.session,generation=generation}
   if ON_RANGE_ARM then ON_RANGE_ARM()end
   if RANGE_RETURN_SET then return RANGE_RESULT end
   return NEXT_RANGE
  end or nil,
  cancelRange=function(id)RANGE_CANCELED[#RANGE_CANCELED+1]=id end,
  validateRange=function()return RANGE_VALID~=false end,
  changed=function(key,state,detail)
   NOTIFICATIONS[#NOTIFICATIONS+1]={key=key,state=state,detail=detail}
   if ON_CHANGE then ON_CHANGE(key,state,detail)end
  end})
end
function spec(bot,trigger)
 return {bot_token=bot or 'bot1',action_slot=2,target_kind='participant',target_token='self',
  trigger_kind=trigger or 'manual',trigger_token='guest',trigger_slot=3,delay=0}
end
function event(id,token,slot)
 token=token or 'guest'
 return {kind='ability',token=token,identity=ROSTER[token].identity,slot=slot or 3,
  event_id=id or 1,session=CTX.session,world=CTX.world,party=CTX.party}
end
function rangeEvent(c,key,edge,episode,revision)
 local r=row(c,key)
 return {kind='core_range',bot_token=key or 'bot1',core_identity=CORE.identity,slot=r.spec.range_slot,
  generation=r.generation,episode=episode or 1,revision=revision or 1,edge=edge or 'enter',
  session=CTX.session,world=CTX.world,party=CTX.party}
end
function row(c,key)
 for _,v in ipairs(c:snapshot().rules)do if v.bot_token==(key or 'bot1')then return v end end
end
function failed(fn)local ok=pcall(fn);assert(not ok,'Expected guarded rejection')end
function configured(trigger)local c=make();c:configure(spec('bot1',trigger));return c end
function fire(id)TIMERS[id or NEXT_TIMER].callback()end
'''

CASES = {
    'retry_only_reads_cast_activity_for_manual_admission_execution_and_placement': r"""
        local scans,targets=0,0
        local c=make(function(token)
            scans=scans+1
            return ROSTER[token]
        end,function(token)
            if token=='self' then targets=targets+1 end
            local copy={}
            for k,v in pairs(ROSTER[token])do if k~='active_cast' then copy[k]=v end end
            return copy
        end)
        local s=spec()
        s.steps={{kind='action',action_slot=1,target_kind='participant',target_token='self'}}
        c:replace({s},function()end)
        assert(c:arm('bot1') and scans==0)
        assert(c:run('bot1') and scans==1)
        targets=0
        ON_CHANGE=function(_,_,detail)
            if detail=='Step 1: action requested' then
                assert(scans==2 and targets==2)
                ROSTER.self.position={x=45}
            end
        end
        c:pump()
        -- One target lookup on dispatch and one on either side of notification.
        assert(targets==3 and scans==3 and #NATIVE==1 and NATIVE[1].aim.position.x==45)
        assert(c:place('bot1',{x=0,y=0,z=0}) and scans==4)
    """,
    'retry_rechecks_bot_and_target_after_synchronous_callbacks': r"""
        for _,change in ipairs({'prepare','target','cast'})do
            local c=make(nil,function(token)
                local r=ROSTER[token]
                return {identity=r.identity,ready=r.ready,authority=r.authority,bot=r.bot}
            end)
            local s=spec()
            s.steps={{kind='action',action_slot=1,target_kind='participant',target_token='self'}}
            if change=='prepare' then
                failed(function()c:replace({s},function()ROSTER.bot1.authority=false end)end)
                ROSTER.bot1.authority=true
            else
                c:replace({s},function()end)
                assert(c:arm('bot1') and c:run('bot1'))
                ON_CHANGE=function(_,_,detail)
                    if detail=='Step 1: action requested' then
                        if change=='target' then ROSTER.self.identity='replaced'
                        else ROSTER.bot1.active_cast=true end
                    end
                end
                c:pump()
                assert(row(c).state==(change=='target' and 'invalid' or 'stopped'))
            end
            assert(#NATIVE==0)
        end
    """,
    'participant_invalidation_preserves_unrelated_bot_rule': "local c=make();for i=1,2 do c:configure(spec('bot'..i,'ability'));c:arm('bot'..i)end;local generations={bot1=row(c,'bot1').generation,bot2=row(c,'bot2').generation};assert(c:invalidateParticipant('bot1','pawn1',generations));assert(row(c,'bot1').state=='invalid' and row(c,'bot2').state=='armed');c:capture(event());c:pump();assert(#NATIVE==1 and NATIVE[1].bot=='pawn2')",
    'participant_invalidation_checks_exact_identity_and_captured_generation': "local c=configured('ability');c:arm('bot1');local previous=row(c).generation;assert(not c:invalidateParticipant('bot1','foreign',{bot1=previous}));c:stop('bot1');c:arm('bot1');assert(not c:invalidateParticipant('bot1','pawn1',{bot1=previous}));assert(row(c).state=='armed')",
    'participant_target_invalidation_retires_delayed_timer_and_late_work': "local c=make();local s=spec();s.delay=.3;c:configure(s);c:run('bot1');c:pump();local generation=row(c).generation;assert(c:invalidateParticipant('self','host-pawn',{bot1=generation}));assert(#CANCELED==1 and row(c).state=='invalid');fire();c:pump();assert(#NATIVE==0)",
    'participant_trigger_invalidation_stops_only_rules_using_that_player': "local c=make();c:configure(spec('bot1','ability'));c:arm('bot1');local s=spec('bot2','ability');s.trigger_token='self';c:configure(s);c:arm('bot2');local generations={bot1=row(c,'bot1').generation,bot2=row(c,'bot2').generation};assert(c:invalidateParticipant('guest','guest-pawn',generations));assert(row(c,'bot1').state=='invalid' and row(c,'bot2').state=='armed')",
    'range_rule_copies_native_slot_and_explicit_exit_advance': "local c=make();local s=spec('bot1','core_exit_warning');s.exit_lead=.15;c:configure(s);s.exit_lead=8;assert(c:arm('bot1'));assert(RANGES[1].spec.range_slot==2 and RANGES[1].spec.exit_lead==.15 and row(c).state=='armed')",
    'range_requires_native_observer_dependencies': "NO_RANGE_SUPPORT=true;local c=make();failed(function()c:configure(spec('bot1','core_enter'))end);assert(#RANGES==0 and #NATIVE==0)",
    'range_slot_and_advance_bounds_are_strict': "local c=make();for _,slot in ipairs({0,6,1.5})do local s=spec('bot1','core_enter');s.range_slot=slot;failed(function()c:configure(s)end)end;for _,lead in ipairs({-1,11,math.huge,0/0})do local s=spec('bot1','core_exit_warning');s.exit_lead=lead;failed(function()c:configure(s)end)end;local s=spec('bot1','core_exit_warning');s.delay=.1;failed(function()c:configure(s)end)",
    'range_exit_zero_and_subminimum_advance_reject_instead_of_waiting_forever': "local c=make();for _,lead in ipairs({0,.001,.024999})do local s=spec('bot1','core_exit_warning');s.exit_lead=lead;local ok,why=pcall(function()c:configure(s)end);assert(not ok and tostring(why):find('25 and 10000 ms'))end;assert(#RANGES==0 and #NATIVE==0 and #c:snapshot().rules==0)",
    'range_exit_minimum_advance_can_arm_and_execute_without_added_delay': "local c=make();local s=spec('bot1','core_exit_warning');s.exit_lead=.025;c:configure(s);assert(c:arm('bot1')and RANGES[1].spec.exit_lead==.025);assert(c:captureRange(rangeEvent(c,nil,'exit_warning')));c:pump();assert(#NATIVE==1 and NEXT_TIMER==0 and row(c).accepted)",
    'range_exit_omitted_advance_defaults_to_supported150ms': "local c=configured('core_exit_warning');assert(row(c).spec.exit_lead==.15 and c:arm('bot1')and RANGES[1].spec.exit_lead==.15)",
    'manual_run_cannot_bypass_range_condition': "local c=configured('core_enter');assert(not c:run('bot1'));c:pump();assert(#RANGES==0 and #NATIVE==0 and row(c).state=='disarmed')",
    'arming_inside_waits_for_native_fresh_entry_not_synthetic_baseline': "local c=configured('core_enter');assert(c:arm('bot1'));assert(#NATIVE==0 and c:snapshot().pending==0);assert(not c:captureRange(rangeEvent(c,nil,'enter',0)));c:pump();assert(#NATIVE==0);assert(c:captureRange(rangeEvent(c)));c:pump();assert(#NATIVE==1)",
    'range_fresh_entry_executes_once_and_stops_observation': "local c=configured('core_enter');c:arm('bot1');assert(c:captureRange(rangeEvent(c)));c:pump();assert(#NATIVE==1 and #RANGE_CANCELED==1 and row(c).accepted and row(c).state=='disarmed');assert(not c:captureRange(rangeEvent(c)));c:pump();assert(#NATIVE==1)",
    'range_entry_delay_is_literal_even_after_core_leaves': "local c=make();local s=spec('bot1','core_enter');s.delay=.3;c:configure(s);c:arm('bot1');c:captureRange(rangeEvent(c));c:pump();assert(#NATIVE==0 and TIMERS[1].seconds==.3 and #RANGE_CANCELED==1 and #CANCELED==0);assert(not c:captureRange(rangeEvent(c,nil,'exit')));fire();c:pump();assert(#NATIVE==1 and row(c).accepted)",
    'range_warning_is_separate_from_entry_and_uses_no_second_delay': "local c=make();local s=spec('bot1','core_exit_warning');s.exit_lead=.15;c:configure(s);c:arm('bot1');assert(not c:captureRange(rangeEvent(c)));assert(c:captureRange(rangeEvent(c,nil,'exit_warning')));c:pump();assert(#NATIVE==1 and NEXT_TIMER==0 and #RANGE_CANCELED==1)",
    'forecast_invalidation_drops_queued_stale_warning_and_keeps_observer_armed': "local c=configured('core_exit_warning');c:arm('bot1');assert(c:captureRange(rangeEvent(c,nil,'exit_warning',1,1)));assert(c:captureRange(rangeEvent(c,nil,'invalidated',1,2)));c:pump();assert(#NATIVE==0 and row(c).state=='armed' and #RANGE_CANCELED==0);assert(c:captureRange(rangeEvent(c,nil,'exit_warning',1,3)));c:pump();assert(#NATIVE==1 and #RANGE_CANCELED==1)",
    'forecast_invalidation_rejects_older_or_duplicate_revisions': "local c=configured('core_exit_warning');c:arm('bot1');assert(c:captureRange(rangeEvent(c,nil,'invalidated',1,3)));assert(not c:captureRange(rangeEvent(c,nil,'invalidated',1,3)));assert(not c:captureRange(rangeEvent(c,nil,'exit_warning',1,2)));assert(c:snapshot().pending==0 and #NATIVE==0)",
    'entry_delay_is_not_canceled_by_forecast_invalidation': "local c=make();local s=spec('bot1','core_enter');s.delay=.3;c:configure(s);c:arm('bot1');c:captureRange(rangeEvent(c));c:pump();assert(not c:captureRange(rangeEvent(c,nil,'invalidated',1,2)));fire();c:pump();assert(#NATIVE==1)",
    'retired_range_cancels_current_generation_without_touching_other_bot': "local c=make();for i=1,2 do c:configure(spec('bot'..i,'core_enter'));c:arm('bot'..i)end;local old=row(c,'bot1').generation;assert(c:retireRange('bot1',old,'Core disappeared'));assert(row(c,'bot1').state=='invalid' and row(c,'bot2').state=='armed' and #RANGE_CANCELED==1);assert(not c:retireRange('bot1',old,'Late callback'))",
    'late_retirement_cannot_cancel_rearmed_range': "local c=configured('core_enter');c:arm('bot1');local old=row(c).generation;c:stop('bot1');c:arm('bot1');assert(not c:retireRange('bot1',old,'Old Core disappeared'));assert(row(c).state=='armed' and #RANGE_CANCELED==1)",
    'range_guests_cannot_arm_native_observation': "local c=configured('core_enter');CTX.role='guest';assert(not c:arm('bot1'));assert(#RANGES==0 and #NATIVE==0)",
    'range_edge_cannot_be_replayed_by_duplicate_movement_notifications': "local c=configured('core_enter');c:arm('bot1');for i=1,100 do c:captureRange(rangeEvent(c))end;assert(c:snapshot().pending==1 and c:snapshot().dropped==0);c:pump();assert(#NATIVE==1)",
    'range_event_requires_exact_core_generation_slot_and_scope': "local c=configured('core_enter');c:arm('bot1');for _,key in ipairs({'generation','slot','core_identity','session','world','party','episode','revision'})do local e=rangeEvent(c);e[key]=key=='episode'and 0 or key=='revision'and 0 or 'stale';assert(not c:captureRange(e))end;assert(c:snapshot().pending==0 and #NATIVE==0)",
    'range_subject_core_replacement_before_edge_dispatch_invalidates': "local c=configured('core_enter');c:arm('bot1');c:captureRange(rangeEvent(c));CORE={identity='replacementCore',ready=true};c:pump();assert(#NATIVE==0 and row(c).state=='invalid' and #RANGE_CANCELED==1)",
    'range_subject_core_replacement_during_delay_invalidates': "local c=make();local s=spec('bot1','core_enter');s.delay=.3;c:configure(s);c:arm('bot1');c:captureRange(rangeEvent(c));c:pump();CORE={identity='replacementCore',ready=true};fire();c:pump();assert(#NATIVE==0 and row(c).state=='invalid')",
    'range_geometry_change_before_dispatch_fails_closed': "local c=configured('core_enter');c:arm('bot1');c:captureRange(rangeEvent(c));RANGE_VALID=false;c:pump();assert(#NATIVE==0 and row(c).state=='invalid')",
    'range_geometry_change_during_delay_fails_closed': "local c=make();local s=spec('bot1','core_enter');s.delay=.3;c:configure(s);c:arm('bot1');c:captureRange(rangeEvent(c));c:pump();RANGE_VALID=false;fire();c:pump();assert(#NATIVE==0 and row(c).state=='invalid')",
    'range_rearm_drops_old_generation_and_accepts_fresh_current_core': "local c=configured('core_enter');c:arm('bot1');local old=rangeEvent(c);c:stop('bot1');CORE={identity='newCore',ready=true};c:arm('bot1');assert(not c:captureRange(old));assert(c:captureRange(rangeEvent(c)));c:pump();assert(#NATIVE==1 and #RANGE_CANCELED==2)",
    'range_stop_cancels_observer_and_late_edge_never_casts': "local c=configured('core_enter');c:arm('bot1');local e=rangeEvent(c);c:stop('bot1');assert(#RANGE_CANCELED==1 and not c:captureRange(e));c:pump();assert(#NATIVE==0)",
    'range_edit_retires_previous_observer_and_queued_edge': "local c=configured('core_enter');c:arm('bot1');local e=rangeEvent(c);c:captureRange(e);local s=spec('bot1','core_enter');s.action_slot=4;c:configure(s);assert(#RANGE_CANCELED==1);c:pump();assert(#NATIVE==0 and row(c).state=='disarmed')",
    'range_placement_retires_observer': "local c=configured('core_enter');c:arm('bot1');assert(c:place('bot1',{x=10,y=20,z=0}));assert(#RANGE_CANCELED==1 and row(c).state=='disarmed')",
    'range_lifecycle_invalidation_cancels_observer_and_pending_work': "local c=configured('core_enter');c:arm('bot1');c:captureRange(rangeEvent(c));c:invalidate('Map changed');assert(#RANGE_CANCELED==1 and c:snapshot().pending==0);c:pump();assert(#NATIVE==0)",
    'range_arm_native_rejection_stays_disarmed': "RANGE_ARM_ERROR=true;local c=configured('core_enter');assert(not c:arm('bot1'));assert(row(c).state=='disarmed' and row(c).detail:find('Native range unavailable'));c:pump();assert(#NATIVE==0)",
    'range_observer_receipt_rejects_boolean_nil_or_objects': "for _,result in ipairs({false,true,{}})do RANGE_RETURN_SET=true;RANGE_RESULT=result;local c=configured('core_enter');assert(not c:arm('bot1'));assert(row(c).state=='disarmed')end;RANGE_RESULT=nil;local c=configured('core_enter');assert(not c:arm('bot1'));assert(#NATIVE==0)",
    'range_arm_reentrancy_cancels_newly_returned_observer': "local c=configured('core_enter');ON_RANGE_ARM=function()c:stop('bot1')end;c:arm('bot1');assert(#RANGE_CANCELED==1 and row(c).state=='disarmed');c:pump();assert(#NATIVE==0)",
    'range_callback_during_native_arm_only_queues_until_pump': "local c=configured('core_enter');ON_RANGE_ARM=function()assert(c:captureRange(rangeEvent(c)))end;c:arm('bot1');assert(#NATIVE==0);c:pump();assert(#NATIVE==1 and #RANGE_CANCELED==1)",
    'three_range_bots_keep_independent_generations_and_observers': "local c=make();for i=1,3 do c:configure(spec('bot'..i,'core_enter'));c:arm('bot'..i)end;for i=1,3 do assert(c:captureRange(rangeEvent(c,'bot'..i)))end;c:pump();assert(#NATIVE==3 and #RANGE_CANCELED==3)",
    'range_rules_introduce_no_idle_work_or_native_retries': "local c=configured('core_enter');c:arm('bot1');local count=#RANGES;for i=1,200 do c:pump()end;assert(#RANGES==count and #NATIVE==0 and NEXT_TIMER==0)",
    'removing_one_bot_retires_only_its_range_and_queued_action': "local c=make();for i=1,2 do c:configure(spec('bot'..i,'core_enter'));c:arm('bot'..i);c:captureRange(rangeEvent(c,'bot'..i))end;assert(c:remove('bot1'));assert(row(c,'bot1')==nil and row(c,'bot2').state=='armed' and c:snapshot().pending==1 and #RANGE_CANCELED==1);c:pump();assert(#NATIVE==1 and NATIVE[1].bot=='pawn2')",
    'removing_one_delayed_bot_cancels_only_its_timer': "local c=make();for i=1,2 do local s=spec('bot'..i);s.delay=1;c:configure(s);c:run('bot'..i)end;c:pump();assert(c:remove('bot1'));fire(1);fire(2);c:pump();assert(#NATIVE==1 and NATIVE[1].bot=='pawn2' and #CANCELED==1 and row(c,'bot1')==nil)",
    'guest_cannot_remove_bot_rule': "local c=configured('core_enter');c:arm('bot1');CTX.role='guest';failed(function()c:remove('bot1')end);assert(row(c).state=='armed' and #RANGE_CANCELED==0)",
    'solo_host_manual_action_executes_once': "CTX.party='host';local c=configured();c:run('bot1');assert(#NATIVE==0);c:pump();c:pump();assert(#NATIVE==1 and row(c).state=='disarmed' and row(c).accepted)",
    'multiplayer_host_guest_ability_triggers_bot': "local c=configured('ability');c:arm('bot1');assert(c:capture(event()));c:pump();assert(#NATIVE==1 and NATIVE[1].command.action_slot==2)",
    'guest_cannot_configure_place_arm_or_run': "local c=configured();CTX.role='guest';failed(function()c:configure(spec())end);failed(function()c:place('bot1',{x=0,y=0,z=0})end);assert(not c:arm('bot1'));assert(not c:run('bot1'));assert(#NATIVE==0 and #PLACED==0)",
    'official_match_context_cannot_configure': "CTX.active=false;local c=make();failed(function()c:configure(spec())end);assert(#NATIVE==0)",
    'configure_rejects_human_as_bot': "local c=make();failed(function()c:configure(spec('self'))end)",
    'configure_rejects_non_authoritative_bot': "ROSTER.bot1.authority=false;local c=make();failed(function()c:configure(spec())end)",
    'configure_rejects_unready_bot': "ROSTER.bot1.ready=false;local c=make();failed(function()c:configure(spec())end)",
    'invalid_scope_has_no_native_side_effect': "CTX.world={};local c=make();failed(function()c:configure(spec())end);assert(#NATIVE==0)",
    'invalid_enum_fraction_nan_and_infinite_delay_rejected': "local c=make();for _,v in ipairs({0,6,1.5})do local s=spec();s.action_slot=v;failed(function()c:configure(s)end)end;for _,v in ipairs({-1,11,math.huge,0/0})do local s=spec();s.delay=v;failed(function()c:configure(s)end)end",
    'hold_and_release_not_promised_without_lifecycle_support': "local c=make();for _,v in ipairs({2,3})do local s=spec();s.input_event=v;failed(function()c:configure(s)end)end",
    'scope_receipts_require_no_object_wrappers': "ROSTER.bot1.identity={};local c=make();failed(function()c:configure(spec())end)",
    'unmatched_ability_events_cannot_trigger': "local c=configured('ability');c:arm('bot1');assert(not c:capture(event(1,'self',3)));assert(not c:capture(event(2,'guest',2)));c:pump();assert(#NATIVE==0 and row(c).state=='armed')",
    'disarmed_bot_does_not_consume_event': "local c=configured('ability');assert(not c:capture(event()));c:pump();assert(#NATIVE==0)",
    'one_event_fires_multiple_bots_once_each': "local c=make();for i=1,3 do c:configure(spec('bot'..i,'ability'));c:arm('bot'..i)end;c:capture(event());c:capture(event());c:pump();assert(#NATIVE==3);for i=1,3 do assert(row(c,'bot'..i).attempts==1)end",
    'duplicate_event_remains_consumed_after_manual_rearm': "local c=configured('ability');c:arm('bot1');c:capture(event(5));c:pump();c:arm('bot1');assert(not c:capture(event(5)));c:pump();assert(#NATIVE==1);assert(c:capture(event(6)));c:pump();assert(#NATIVE==2)",
    'event_with_prior_world_receipt_is_ignored': "local c=configured('ability');c:arm('bot1');local e=event();e.world='old-world';assert(not c:capture(e));c:pump();assert(#NATIVE==0)",
    'event_without_scope_or_source_identity_is_ignored': "local c=configured('ability');c:arm('bot1');local e=event();e.party=nil;assert(not c:capture(e));e=event();e.identity={};assert(not c:capture(e));assert(c:snapshot().pending==0)",
    'participant_pawn_replacement_between_event_and_pump_is_fenced': "local c=configured('ability');c:arm('bot1');c:capture(event());ROSTER.guest.identity='replacement';c:pump();assert(#NATIVE==0 and row(c).state=='invalid')",
    'bot_replacement_between_event_and_pump_is_fenced': "local c=configured('ability');c:arm('bot1');c:capture(event());ROSTER.bot1.identity='replacement';c:pump();assert(#NATIVE==0 and row(c).state=='invalid')",
    'target_replacement_between_run_and_dispatch_is_fenced': "local c=configured();c:run('bot1');ROSTER.self.identity='replacement';c:pump();assert(#NATIVE==0 and row(c).state=='invalid')",
    'target_death_before_dispatch_rejects_action': "local c=configured();c:run('bot1');ROSTER.self.ready=false;c:pump();assert(#NATIVE==0 and row(c).state=='invalid')",
    'active_cast_is_disarmed_without_native_retry': "local c=configured();c:run('bot1');ROSTER.bot1.active_cast=true;c:pump();ROSTER.bot1.active_cast=false;c:pump();assert(#NATIVE==0 and row(c).state=='disarmed')",
    'unknown_active_cast_state_fails_closed': "local c=configured();c:run('bot1');ROSTER.bot1.active_cast=nil;c:pump();assert(#NATIVE==0)",
    'timer_only_queues_native_work_until_game_thread_pump': "local c=make();local s=spec();s.delay=0.3;c:configure(s);c:run('bot1');c:pump();assert(#NATIVE==0 and TIMERS[1].seconds==0.3);fire();assert(#NATIVE==0);c:pump();assert(#NATIVE==1)",
    'duplicate_native_timer_cannot_replay_action': "local c=make();local s=spec();s.delay=1;c:configure(s);c:run('bot1');c:pump();fire();fire();c:pump();fire();c:pump();assert(#NATIVE==1)",
    'delayed_execution_rechecks_party': "local c=make();local s=spec();s.delay=1;c:configure(s);c:run('bot1');c:pump();CTX.party='host';fire();c:pump();assert(#NATIVE==0 and row(c).state=='invalid')",
    'delayed_execution_rechecks_authority': "local c=make();local s=spec();s.delay=1;c:configure(s);c:run('bot1');c:pump();ROSTER.bot1.authority=false;fire();c:pump();assert(#NATIVE==0)",
    'delayed_execution_rechecks_session_and_world': "for _,key in ipairs({'session','world'})do local c=make();local s=spec();s.delay=1;c:configure(s);c:run('bot1');c:pump();local previous=CTX[key];CTX[key]='changed';fire();c:pump();assert(#NATIVE==0);CTX[key]=previous end",
    'stop_cancels_timer_and_fences_queued_late_callback': "local c=make();local s=spec();s.delay=1;c:configure(s);c:run('bot1');c:pump();c:stop('bot1');assert(#CANCELED==1);fire();c:pump();assert(#NATIVE==0 and row(c).state=='disarmed')",
    'rule_edit_cancels_prior_timer': "local c=make();local s=spec();s.delay=1;c:configure(s);c:run('bot1');c:pump();s.action_slot=4;c:configure(s);fire();c:pump();assert(#NATIVE==0 and #CANCELED==1);c:run('bot1');c:pump();fire();c:pump();assert(#NATIVE==1 and NATIVE[1].command.action_slot==4)",
    'rearm_discards_old_queued_trigger': "local c=configured('ability');c:arm('bot1');c:capture(event());c:arm('bot1');c:pump();assert(#NATIVE==0 and row(c).state=='armed')",
    'run_replaces_pending_action_instead_of_accumulating': "local c=configured();for i=1,10 do c:run('bot1')end;c:pump();assert(#NATIVE==1)",
    'lifecycle_invalidation_cancels_and_removes_pending_work': "local c=make();local s=spec();s.delay=1;c:configure(s);c:run('bot1');c:pump();c:invalidate('Map travel');fire();c:pump();assert(#NATIVE==0 and #CANCELED==1 and row(c).state=='invalid')",
    'scheduler_failure_disarms_without_retry': "SCHEDULE_ERROR=true;local c=make();local s=spec();s.delay=1;c:configure(s);c:run('bot1');c:pump();assert(row(c).state=='disarmed');c:pump();assert(#NATIVE==0)",
    'object_timer_receipt_is_rejected': "TIMER_RESULT={};local c=make();local s=spec();s.delay=1;c:configure(s);c:run('bot1');c:pump();assert(row(c).state=='disarmed');fire();c:pump();assert(#NATIVE==0)",
    'synchronous_native_callback_cannot_reenter_rule': "local c=configured('ability');c:arm('bot1');ON_EXECUTE=function()assert(not c:capture(event(2)));c:pump()end;c:capture(event());c:pump();assert(#NATIVE==1)",
    'native_rejection_stays_disarmed': "CAST_REJECT=true;local c=configured();c:run('bot1');c:pump();c:pump();assert(#NATIVE==1 and row(c).accepted==false and row(c).detail=='Cooldown' and row(c).state=='disarmed')",
    'native_exception_is_contained_and_not_retried': "CAST_ERROR=true;local c=configured();c:run('bot1');c:pump();assert(#NATIVE==1 and row(c).accepted==false and row(c).state=='disarmed');c:pump();assert(#NATIVE==1)",
    'placement_stops_waiting_rule_and_preserves_scalar_point': "local c=configured('ability');c:arm('bot1');assert(c:place('bot1',{x=1,y=2,z=3},90));assert(#PLACED==1 and PLACED[1].pos.y==2 and PLACED[1].yaw==90 and row(c).state=='disarmed');c:capture(event());c:pump();assert(#NATIVE==0)",
    'placement_rejects_active_cast_and_nonfinite_coordinates': "local c=configured();ROSTER.bot1.active_cast=true;failed(function()c:place('bot1',{x=1,y=2,z=3})end);ROSTER.bot1.active_cast=false;failed(function()c:place('bot1',{x=math.huge,y=2,z=3})end);assert(#PLACED==0)",
    'point_target_is_copied_and_not_live_ui_table': "local c=make();local s=spec();s.target_kind='point';s.point={x=1,y=2,z=3};c:configure(s);s.point.x=400;c:run('bot1');c:pump();assert(NATIVE[1].aim.position.x==1)",
    'core_is_resolved_at_execution_not_retained_from_setup': "local c=make();local s=spec();s.target_kind='core';c:configure(s);CORE={identity='core2',ready=true};c:run('bot1');c:pump();assert(#NATIVE==1 and NATIVE[1].aim.identity=='core2')",
    'missing_core_disarms_without_command': "local c=make();local s=spec();s.target_kind='core';c:configure(s);c:run('bot1');CORE=nil;c:pump();assert(#NATIVE==0 and row(c).state=='invalid')",
    'snapshot_edits_cannot_change_rule': "local c=configured();local v=c:snapshot();v.rules[1].spec.action_slot=5;c:run('bot1');c:pump();assert(NATIVE[1].command.action_slot==2)",
    'queue_is_bounded_even_when_many_unique_events_arrive': "local c=configured('ability');c:arm('bot1');for i=1,100 do c:capture(event(i))end;assert(c:snapshot().pending==64 and c:snapshot().dropped==36);c:pump();assert(#NATIVE==1)",
    'display_notification_scope_change_cannot_cast': "local c=configured();c:run('bot1');ON_CHANGE=function(_,_,detail)if detail=='Action requested'then CTX.world='next-world'end end;c:pump();assert(#NATIVE==0 and row(c).state=='invalid')",
    'timer_configuration_reentrancy_cancels_newly_returned_timer': "local c=make();local s=spec();s.delay=1;c:configure(s);c:run('bot1');ON_SCHEDULE=function()c:stop('bot1')end;c:pump();fire();c:pump();assert(#NATIVE==0 and #CANCELED==1 and row(c).state=='disarmed')",
    'repeated_three_bot_cycles_do_not_accumulate_actions': "local c=make();for i=1,3 do c:configure(spec('bot'..i,'ability'))end;for cycle=1,20 do for i=1,3 do c:arm('bot'..i)end;c:capture(event(cycle));c:pump()end;assert(#NATIVE==60 and c:snapshot().pending==0);for i=1,3 do assert(row(c,'bot'..i).attempts==20)end",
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
receipt = {'source': str(PATH.relative_to(ROOT)),
           'sha256': hashlib.sha256(PATH.read_bytes()).hexdigest(),
           'passed': sum(case['passed'] for case in results), 'total': len(results), 'cases': results}
print(json.dumps(receipt, indent=2))
raise SystemExit(0 if receipt['passed'] == receipt['total'] else 1)
