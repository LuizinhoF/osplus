"""Native walking completion fences; fixtures do not claim live physics proof."""
from pathlib import Path
import ast
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
RULES=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice_bot_rules.lua'
RUNTIME=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice_bot_runtime.lua'

def setup(name):
    for node in ast.parse((Path(__file__).parent/name).read_text(encoding='utf-8-sig')).body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SETUP' for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError('Missing fake engine setup')

EXTRA=r'''
function walkSpec(token)
 local s=spec(token);s.steps={{kind='move',point={x=600,y=200,z=0}},
 {kind='wait',seconds=.2},{kind='action',action_slot=1,target_kind='participant',target_token='self'}};return s
end
function parallel(token)
 local s=walkSpec(token);s.steps[1].overlap=true;return s
end
function finish(c,h,result,place)
 if place~=false and result==1 then local p=h.MoveDestination;h.Bot.position={X=p.x,Y=p.y,Z=92}end
 h.MoveActive=false;h.tick=false;h.LastMoveGeneration=h.MoveGeneration;h.LastMoveResult=result
 HOOKS[CLASS_PATH..':OSPlus_MoveFinished'](h,h.MoveGeneration,result)
end
'''
DOMAIN={
 'parallel_walk_failure_wins_over_already_queued_wait': r"""
  local c=make();c:configure(parallel());c:run('bot1');c:pump()
  fire(1);MOVES[1].callback(false,'Path blocked');c:pump()
  assert(#NATIVE==0 and row(c).state=='stopped' and row(c).step_index==1)
 """,
 'parallel_synchronous_failure_blocks_immediate_action': r"""
  local c=make();local s=parallel();s.steps={s.steps[1],s.steps[3]}
  ON_MOVE=function()MOVES[1].callback(false,'Path blocked')end
  c:configure(s);c:run('bot1');c:pump();c:pump()
  assert(#NATIVE==0 and row(c).detail=='Step 1: Path blocked')
 """,
 'parallel_walk_wait_cast_and_join': r"""
  local c=make();c:configure(parallel());c:run('bot1');c:pump()
  assert(row(c).state=='waiting' and TIMERS[1].seconds==.2 and #NATIVE==0 and NEXT_MOVE==1)
  fire(1);c:pump();assert(#NATIVE==1 and row(c).state=='moving' and row(c).detail:find('waiting for arrival'))
  MOVES[1].callback(true);c:pump();assert(row(c).state=='complete' and #NATIVE==1)
 """,
 'parallel_arrival_does_not_advance_pending_wait_or_repeat_a_cast': r"""
  local c=make();c:configure(parallel());c:run('bot1');c:pump()
  MOVES[1].callback(true);MOVES[1].callback(false);c:pump()
  assert(row(c).state=='waiting' and #NATIVE==0)
  fire(1);c:pump();assert(row(c).state=='complete' and #NATIVE==1)
 """,
 'parallel_join_before_second_move_no_double_dispatch': r"""
  local c=make();local s=parallel()
  s.steps={s.steps[1],s.steps[3],s.steps[1],s.steps[3]}
  c:configure(s);c:run('bot1');c:pump()
  assert(#NATIVE==1 and NEXT_MOVE==1 and row(c).state=='moving' and row(c).step_index==1)
  MOVES[1].callback(true);c:pump()
  assert(#NATIVE==2 and NEXT_MOVE==2 and row(c).state=='moving' and row(c).step_index==3)
  MOVES[1].callback(false);c:pump();assert(row(c).state=='moving' and #NATIVE==2)
  MOVES[2].callback(true);c:pump();assert(row(c).state=='complete' and row(c).step_index==4)
 """,
 'parallel_blocked_move_cancels_wait_and_reports_original_step': r"""
  local c=make();c:configure(parallel());c:run('bot1');c:pump()
  MOVES[1].callback(false,'Path blocked');fire(1);c:pump()
  assert(row(c).state=='stopped' and row(c).detail=='Step 1: Path blocked' and #CANCELED==1 and #NATIVE==0)
 """,
 'parallel_cancel_invalidates_both_late_callbacks': r"""
  local c=make();c:configure(parallel());c:run('bot1');c:pump()
  c:stop('bot1');MOVES[1].callback(true);fire(1);c:pump()
  assert(#CANCELED==1 and #MOVE_CANCELED==1 and #NATIVE==0 and row(c).state=='disarmed')
 """,
 'parallel_cast_rejection_retires_move': r"""
  CAST_REJECT=true;local c=make();c:configure(parallel());c:run('bot1');c:pump()
  fire(1);c:pump();assert(#NATIVE==1 and #MOVE_CANCELED==1 and row(c).state=='stopped' and row(c).step_index==3)
 """,
 'parallel_waits_for_cast_recovery_and_arrival_independently': r"""
  local c=make();local s=parallel();s.steps={s.steps[1],s.steps[3],s.steps[3]}
  ON_EXECUTE=function()ROSTER.bot1.active_cast=true end
  c:configure(s);c:run('bot1');c:pump();assert(row(c).state=='waiting' and #NATIVE==1)
  ROSTER.bot1.active_cast=false;fire(1);c:pump()
  assert(row(c).state=='moving' and #NATIVE==2)
  MOVES[1].callback(true);c:pump();assert(row(c).state=='complete')
 """,
 'parallel_flag_is_typed_and_reserved_for_moves': r"""
  local c=make();local s=parallel();s.steps[1].overlap=1;assert(not pcall(c.configure,c,s))
  s=parallel();s.steps[3].overlap=true;assert(not pcall(c.configure,c,s))
  s=parallel();s.steps[1].overlap=false;c:configure(s);c:run('bot1');c:pump()
  assert(row(c).state=='moving' and NEXT_TIMER==0)
 """,
 'arrival_gates_wait_and_action': "local c=make();c:configure(walkSpec());c:run('bot1');c:pump();assert(row(c).state=='moving' and row(c).step_index==1 and #NATIVE==0 and NEXT_TIMER==0);MOVES[1].callback(true,'arrived');c:pump();assert(row(c).state=='waiting' and TIMERS[1].seconds==.2);fire();c:pump();assert(row(c).state=='complete' and #NATIVE==1)",
 'blocked_move_stops_at_exact_step': "local c=make();c:configure(walkSpec());c:run('bot1');c:pump();MOVES[1].callback(false,'Path blocked');c:pump();assert(row(c).state=='stopped' and row(c).detail=='Step 1: Path blocked' and NEXT_TIMER==0 and #NATIVE==0 and #MOVE_CANCELED==1)",
 'multiple_moves_are_a_real_arrival_ordered_route': "local c=make();local s=walkSpec();s.steps={{kind='move',point={x=600,y=200,z=0}},{kind='move',point={x=800,y=-100,z=0}}};c:configure(s);c:run('bot1');c:pump();MOVES[1].callback(true);c:pump();assert(NEXT_MOVE==2 and row(c).step_index==2 and row(c).state=='moving');MOVES[1].callback(true);c:pump();assert(NEXT_MOVE==2 and row(c).state=='moving');MOVES[2].callback(true);c:pump();assert(row(c).state=='complete' and #PLACED==0)",
 'edit_and_late_arrival_never_launch_old_action': "local c=make();c:configure(walkSpec());c:run('bot1');c:pump();c:configure(walkSpec());MOVES[1].callback(true);c:pump();assert(#MOVE_CANCELED==1 and row(c).state=='disarmed' and NEXT_TIMER==0 and #NATIVE==0)",
 'remove_cancels_only_selected_bot_walk': "local c=make();for _,t in ipairs({'bot1','bot2'})do c:configure(walkSpec(t));c:run(t)end;c:pump();c:remove('bot1');MOVES[1].callback(true);MOVES[2].callback(true);c:pump();assert(row(c,'bot1')==nil and row(c,'bot2').state=='waiting' and #MOVE_CANCELED==1)",
 'participant_invalidation_cancels_walk': "local c=make();c:configure(walkSpec());c:run('bot1');c:pump();c:invalidateParticipant('bot1','pawn1',{bot1=row(c).generation});MOVES[1].callback(true);c:pump();assert(row(c).state=='invalid' and #MOVE_CANCELED==1 and #NATIVE==0)",
 'scope_change_before_arrival_prevents_followup': "local c=make();c:configure(walkSpec());c:run('bot1');c:pump();CTX.party='changed';MOVES[1].callback(true);c:pump();assert(row(c).state=='invalid' and NEXT_TIMER==0 and #NATIVE==0)",
 'reentrant_cancel_during_native_start_cancels_returned_move': "local c=make();c:configure(walkSpec());ON_MOVE=function()c:stop('bot1')end;c:run('bot1');c:pump();assert(row(c).state=='disarmed' and #MOVE_CANCELED==1)",
 'synchronous_completion_cannot_reenter_chain': "local c=make();c:configure(walkSpec());ON_MOVE=function()MOVES[NEXT_MOVE].callback(true);c:pump()end;c:run('bot1');c:pump();assert(row(c).state=='moving' and NEXT_TIMER==0);c:pump();assert(row(c).state=='waiting')",
 'native_start_refusal_does_not_leave_moving': "local c=make();c:configure(walkSpec());MOVE_ERROR=true;c:run('bot1');c:pump();assert(row(c).state=='stopped' and row(c).detail:find('native walk rejected') and NEXT_TIMER==0)",
 'reentrant_display_world_change_prevents_native_walk': "local c=make();c:configure(walkSpec());ON_CHANGE=function(_,state)if state=='moving'then CTX.world='changed'end end;c:run('bot1');c:pump();assert(NEXT_MOVE==0 and row(c).state=='invalid')",
 'unrelated_active_ability_blocks_first_step_without_scheduling': "local c=make();c:configure(walkSpec());ROSTER.bot1.active_cast=true;c:run('bot1');c:pump();assert(NEXT_MOVE==0 and NEXT_TIMER==0 and row(c).state=='stopped' and row(c).detail=='Step 1: Practice bot is already casting')",
 'move_destination_is_detached_in_recipe_and_command': "local c=make();local s=walkSpec();c:configure(s);s.steps[1].point.x=999;local snap=row(c);snap.spec.steps[1].point.x=123;c:run('bot1');c:pump();assert(MOVES[1].command.point.x==600)",
 'queue_overflow_cancels_active_native_walk': "local c=make();c:configure(walkSpec());c:configure(spec('bot2','ability'));c:run('bot1');c:pump();c:arm('bot2');for i=1,64 do c:capture(event(i))end;MOVES[1].callback(true);c:pump();assert(row(c).state=='stopped' and #MOVE_CANCELED==1)",
}
NATIVE={
 'parallel_restart_retires_walk_and_timer_and_preserves_recipe': r"""
  GAME_THREAD=true;local c=make();c:configure(parallel());local specs=c:captureRules()
  assert(specs[1].steps[1].overlap==true);c:run('bot1');local h=HELPERS[1]
  assert(h.MoveActive and h.delay==.2 and row(c).state=='waiting')
  local stale=h.generation;c:restoreRules(specs,false);assert(not h.MoveActive and not next(c.timers) and not next(c.moves))
  finish(c,h,1);c:timerElapsed(h,stale);assert(count('cast')==0 and row(c).state=='disarmed')
  c:restoreRules(specs,true);c:runManualRules();c:timerElapsed(h,h.generation)
  assert(count('cast')==1 and h.MoveActive and row(c).state=='moving')
  finish(c,h,1);assert(count('cast')==1 and row(c).state=='complete' and not next(c.moves))
 """,
 'parallel_native_arrival_during_timer_leaves_timer_intact': r"""
  GAME_THREAD=true;local c=make();c:configure(parallel());c:run('bot1');local h=HELPERS[1]
  finish(c,h,1);assert(not next(c.moves) and next(c.timers) and row(c).state=='waiting' and count('cast')==0)
  c:timerElapsed(h,h.generation);assert(row(c).state=='complete' and count('cast')==1)
 """,
 'parallel_native_participant_change_cancels_both_channels': r"""
  GAME_THREAD=true;local c=make();c:configure(parallel());c:run('bot1');local h=HELPERS[1]
  assert(c:participantChanged(ROSTER.self.ps));c:pump()
  assert(not h.MoveActive and not next(c.timers) and not next(c.moves))
  finish(c,h,1);c:timerElapsed(h,h.generation);assert(count('cast')==0 and row(c).state=='invalid')
 """,
 'parallel_preflight_requires_core_for_immediate_cast_only': r"""
  GS.CurrentRock=nil;local c=make();local s=parallel()
  s.steps[3].target_kind='core';assert(c:validateStart({s}))
  s.steps[2].seconds=0;assert(failed(function()c:validateStart({s})end):find('Core is unavailable'))
  s.steps[2]=s.steps[1];assert(c:validateStart({s}))
 """,
 'r41_slot_3_aimed_at_participant_auto_resumes_move_and_strike': r"""
  GAME_THREAD=true;TRACE={}
  local c=make();local s=walkSpec()
  s.steps={{kind='action',action_slot=3,target_kind='participant',target_token='self'},s.steps[1],s.steps[3]}
  local ability=ROSTER.bot1.ps.AbilitySystemComponent.ActivatableAbilities.Items[1]
  ON_CAST=function(h)if h.LastCommand.slot==3 then ability.ActiveCount=1 end end
  c:configure(s);c:arm('bot1');c:runManualRules()
  local h=HELPERS[1]
  assert(row(c).state=='waiting' and row(c).detail=='Step 2: waiting for previous ability',row(c).detail)
  assert(count('cast')==1 and count('move')==0 and not h.tick)
  local first=h.generation;GAME_TIME=.1;c:timerElapsed(h,first)
  assert(h.generation~=first and row(c).step_index==2 and count('move')==0)
  local last=h.generation;ability.ActiveCount=0;GAME_TIME=.21;c:timerElapsed(h,first)
  assert(count('move')==0)
  c:timerElapsed(h,last)
  assert(row(c).state=='moving' and count('move')==1 and count('cast')==1)
  finish(c,h,1);c:timerElapsed(h,last)
  assert(row(c).state=='complete' and count('move')==1 and count('cast')==2 and h.LastCommand.slot==1)
  local _,n=table.concat(TRACE,'\n'):gsub('Step 2: waiting for previous ability','')
  assert(n==1 and next(c.timers)==nil and next(c.moves)==nil)
  CALLS={};for i=1,100 do c:pump();c:snapshot()end;assert(#CALLS==0)
 """,
 # Recreate the ordering visible in the two-bot crash log. This does not
 # simulate the Core, the score boundary, collision or the missing native stack.
 'two_manual_bots_finish_before_player_strike_and_late_callbacks': r"""
  GAME_THREAD=true;TRACE={};local c=make();local a,b=walkSpec('bot1'),walkSpec('bot2')
  a.steps={a.steps[3],{kind='wait',seconds=.300},a.steps[1]}
  b.steps={b.steps[1],{kind='action',action_slot=1,target_kind='core'}}
  c:configure(a);c:configure(b);c:restoreRules(c:captureRules(),true)
  assert(c:runManualRules());local h1,h2=HELPERS[1],HELPERS[2]
  assert(row(c).state=='waiting' and row(c,'bot2').state=='moving')
  local delay=h1.generation
  c:timerElapsed(h1,delay);assert(row(c).state=='moving')
  finish(c,h1,1);finish(c,h2,1)
  assert(row(c).state=='complete' and row(c,'bot2').state=='complete')
  local lines=table.concat(TRACE,'\n')
  assert(lines:match('clock_ms=%d+') and lines:find('step=2 kind=action slot=1 aim=core',1,true))
  assert(lines:find('step=2 kind=wait',1,true) and lines:find('step=3 kind=move',1,true))
  c:observeCommitted(committedAbility('self',1),true);c:timerElapsed(h1,delay)
  finish(c,h2,1);c:pump()
  assert(count('cast')==2 and count('move')==2 and next(c.timers)==nil and next(c.moves)==nil)
 """,
 'arrival_receipt_uses_native_hook_and_starts_wait': "local c=make();c:configure(walkSpec());c:run('bot1');c:pump();local h=HELPERS[1];assert(h.MoveActive and h.tick and count('place')==0 and count('cast')==0);GAME_THREAD=true;finish(c,h,1);assert(row(c).state=='waiting' and count('cast')==0 and not h.tick);c:timerElapsed(h,h.generation);assert(row(c).state=='complete' and count('cast')==1)",
 'fake_arrival_away_from_destination_is_refused': "local c=make();c:configure(walkSpec());c:run('bot1');c:pump();finish(c,HELPERS[1],1,false);c:pump();assert(row(c).state=='stopped' and row(c).detail:find('has not reached') and count('cast')==0)",
 'blocked_timeout_invalid_results_are_visible_and_stop': "for result=2,4 do local c=make();c:configure(walkSpec());c:run('bot1');c:pump();local h=HELPERS[#HELPERS];finish(c,h,result);c:pump();assert(row(c).state=='stopped' and not h.tick and next(c.moves)==nil)end;assert(count('cast')==0)",
 'edit_cancels_native_tick_and_late_completion': "local c=make();c:configure(walkSpec());c:run('bot1');c:pump();local h=HELPERS[1];c:configure(walkSpec());assert(not h.MoveActive and not h.tick and next(c.moves)==nil);finish(c,h,1);c:pump();assert(row(c).state=='disarmed' and count('cast')==0)",
 'retry_restores_movement_recipe_disarmed_and_retires_old_move': "local c=make();c:configure(walkSpec());local saved=c:captureRules();c:run('bot1');c:pump();local h=HELPERS[1];c:restoreRules(saved,false);finish(c,h,1);c:pump();assert(not h.tick and row(c).state=='disarmed' and row(c).spec.steps[1].point.x==600 and count('cast')==0)",
 'native_start_rejection_retires_move_record': "local c=make();c:configure(walkSpec());MOVE_REJECT=true;c:run('bot1');c:pump();assert(row(c).state=='stopped' and next(c.moves)==nil and not HELPERS[1].tick)",
 'world_boundary_cancels_native_move_without_issuing_followup': "local c=make();c:configure(walkSpec());c:run('bot1');c:pump();c:invalidate('world changed');assert(not HELPERS[1].tick and next(c.moves)==nil);finish(c,HELPERS[1],1);c:pump();assert(row(c).state=='invalid' and count('cast')==0)",
 'pawn_change_destroys_helper_and_cancels_walk': "local c=make();c:configure(walkSpec());c:run('bot1');c:pump();local h=HELPERS[1];assert(c:participantChanged(ROSTER.bot1.pawn));c:pump();assert(h.destroying and not h.tick and next(c.moves)==nil and row(c).state=='invalid')",
 'guest_cannot_begin_walking': "local c=make();c:configure(walkSpec());ROLE='guest';local ok=pcall(function()c:run('bot1')end);c:pump();assert(count('move')==0)",
 'completed_walk_has_no_idle_lua_work': "local c=make();local s=walkSpec();s.steps={s.steps[1]};c:configure(s);c:run('bot1');c:pump();finish(c,HELPERS[1],1);c:pump();CALLS={};for i=1,100 do c:pump();c:snapshot()end;assert(#CALLS==0 and row(c).state=='complete' and not HELPERS[1].tick)",
 'range_preview_reports_exact_native_shape_or_unavailable': "local c=make();assert(c:rangePreview('bot1',2).available==false);c:configure(rangeSpec());local p=c:rangePreview('bot1',2);assert(p.available and p.shape==0 and p.halfLength==300 and p.halfWidth==100 and p.forwardOffset==0);ROSTER.bot1.pawn.abilities[2].hitSize.X=800;assert(c:rangePreview('bot1',2).available==false)",
}
results=[]
for kind,cases,base in [('domain',DOMAIN,'bot_rules_fixtures.py'),('runtime',NATIVE,'bot_rules_runtime_fixtures.py')]:
    for name,body in cases.items():
        lua=LuaRuntime(unpack_returned_tuples=True)
        try:
            lua.execute(setup(base));domain=lua.execute(RULES.read_text(encoding='utf-8-sig'))
            if kind=='runtime':
                lua.globals().DOMAIN=domain;lua.execute('package.preload.party_practice_bot_rules=function()return DOMAIN end')
                lua.globals().MODULE=lua.execute(RUNTIME.read_text(encoding='utf-8-sig'))
            else: lua.globals().MODULE=domain
            lua.execute(EXTRA);lua.execute(body);results.append({'name':kind+'/'+name,'passed':True})
        except Exception as exc: results.append({'name':kind+'/'+name,'passed':False,'error':str(exc)})
receipt={'passed':sum(r['passed'] for r in results),'total':len(results),'cases':results,
 'sources_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [RULES,RUNTIME]}}
print(json.dumps(receipt,indent=2))
raise SystemExit(0 if receipt['passed']==receipt['total'] else 1)
