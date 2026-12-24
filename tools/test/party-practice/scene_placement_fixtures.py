"""Paused arena placement against the actual scenario adapter and scalar receipts.

The reflected-world fixture proves guards and mutation ordering, not live physics.
"""
import ast
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

FOLDER = Path(__file__).resolve().parent
PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_scenario_runtime.lua'
DOMAIN = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_scenario.lua'
tree = ast.parse((FOLDER / 'scenario_runtime_fixtures.py').read_text(encoding='utf-8-sig'))
SETUP = next(ast.literal_eval(node.value) for node in tree.body
             if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'SETUP' for t in node.targets))
SETUP += r'''
function capsule(actor,radius,height)
 local c=object(actor.name..'_capsule');actor.CapsuleComponent=c
 function c:GetOwner()return actor end
 function c:GetScaledCapsuleRadius()return radius end
 function c:GetScaledCapsuleHalfHeight()return height end
end
GM.NextRockSpawnPoint=vec(-600,0,0)
capsule(HOST.pawn,65,88);capsule(BOT.pawn,65,88);capsule(CORE,47.5,100)
local originalCore=newCore
function newCore()local c=originalCore();capsule(c,47.5,100);return c end
function point(receipt,x,y,z)return {receipt=receipt.receipt,x=x or 700,y=y or 300,z=z or 0}end
'''

CASES = {
    'repeated_retries_after_damage_and_recipe_edits_keep_custom_serve': r'''
      local c=make();enableHealing()
      RULES={{bot_token='bot',steps={{kind='wait',seconds=.3}}}}
      c:edit();c:configure('coreLoad',{x=-550,y=175,aimX=50,aimY=975,speed=1500});c:start()
      for i=1,20 do
        CORE.location=vec(0,0,102);CORE.CharacterMovement.Velocity=vec(0,0,0)
        if i%2==0 then PC:PracticeModeDestroyRock_Server()end
        if i>3 then ON_RESPAWN=function(token)if token=='self'then HOST.AttributeSet.Damage.CurrentValue=271.25 end end end
        RULES[1].steps[1].seconds=.35+i*.05
        local writes=#CALLS
        local ran,why=c:retry()
        assert(not ran and why=='confirmRetry' and #CALLS==writes and MANUAL_STARTS==i)
        c:confirmRetry();local s=c:snapshot()
        assert(s.canRetry and s.retryCount==i and MANUAL_STARTS==i+1 and not PAUSED)
        assert(CORE.location.X==-550 and CORE.location.Y==175 and CORE.location.Z==102)
        assert(CORE.CharacterMovement.Velocity.X==900 and CORE.PreviousVelocity.Y==1200)
        assert(RULE_COPIES[#RULE_COPIES][1].steps[1].seconds==.3)
      end
      assert(#HEALS==17)
    ''',
    'residual_damage_leaves_stopped_core_at_marker_and_keeps_shortcut_retryable': r'''
      local c=make();enableHealing();c:edit()
      c:configure('coreLoad',{x=-451,y=177,aimX=50,aimY=177,speed=1500});c:save();c:start()
      ON_RESPAWN=function(token)if token=='self'then HOST.AttributeSet.Damage.CurrentValue=271.25 end end
      REJECT_HEAL=true
      for i=1,2 do
        fail(function()c:retry()end,'Health restoration did not finish')
        assert(CORE.location.X==-451 and CORE.location.Y==177 and CORE.CharacterMovement.Velocity.X==0)
        assert(not PAUSED and c:snapshot().canRetry and #RULE_ARMS==1 and MANUAL_STARTS==1)
      end
      REJECT_HEAL=false;c:retry()
      assert(CORE.location.X==-451 and CORE.CharacterMovement.Velocity.X==1500 and MANUAL_STARTS==2)
    ''',
    'configured_checkpoint_survives_missing_core_and_temporary_movement_effects': r'''
      local c=make();c:edit();c:configure('coreLoad',{x=-300,y=450,aimX=-100,aimY=450,speed=900})
      PC:PracticeModeDestroyRock_Server();c:save();c:retry()
      assert(CORE.location.X==-300 and CORE.location.Y==450 and CORE.CharacterMovement.Velocity.X==900)
      CORE.CurrentRockMode=5;CORE.location.X=0;c:edit();c:save();c:retry()
      assert(CORE.location.X==-300 and CORE.location.Y==450 and CORE.CharacterMovement.Velocity.X==900)
    ''',
    'start_replaces_no_core_setup_with_new_serve_even_after_current_core_destroyed': r'''
      GS.CurrentRock=nil;GM.CurrentRock=nil;local c=make();c:edit();c:save()
      c:configure('coreLoad',{x=200,y=500,aimX=-100,aimY=900,speed=500})
      PC:PracticeModeDestroyRock_Server();assert(not valid(GS.CurrentRock))
      c:start();assert(valid(GS.CurrentRock) and CORE.location.X==200 and CORE.CharacterMovement.Velocity.X==-300)
      PC:PracticeModeDestroyRock_Server();c:retry()
      assert(CORE.PreviousVelocity.Y==400 and not PAUSED and MANUAL_STARTS==2)
    ''',
    'launch_settings_reject_other_terrain_in_same_world': r'''
      local c=make();c:edit();c:configure('coreLoad',{x=500,y=-100,speed=650})
      GS.CurrentTerrainData=asset('otherTerrain')
      fail(function()c:start()end,'session changed')
      assert(MANUAL_STARTS==0 and not PAUSED)
    ''',
    'discarded_core_reset_restores_settings_motion_and_future_retries': r'''
      local c=make();c:edit();c:configure('coreLoad',{x=-450,y=100,speed=650});c:save()
      c:configure('coreReset')
      local ok,why=c:retry()
      assert(not ok and why=='confirmRetry' and PAUSED and CORE.location.X==0 and CORE.CharacterMovement.Velocity.Y==0)
      c:confirmRetry()
      assert(not PAUSED and c:snapshot().coreX==-450 and c:snapshot().coreSpeed==650)
      CORE.location.X=200;c:retry()
      assert(CORE.location.X==-450 and CORE.CharacterMovement.Velocity.Y==650 and not PAUSED)
      c:edit();c:configure('coreReset');c:start();c:retry()
      assert(CORE.location.X==0 and CORE.CharacterMovement.Velocity.Y==0 and not PAUSED)
    ''',
    'authored_gate_centers_aim_at_correct_team_on_rotated_map_without_smart_targets': r'''
      GOAL_MARKERS={{team=2,x=375,y=100},{team=2,x=375,y=-100},{team=1,x=50,y=-750}}
      local c=make();c:edit();c:configure('coreLoad',{speed=675})
      c:start();assert(CORE.CharacterMovement.Velocity.X==675 and CORE.CharacterMovement.Velocity.Y==0)
      c:edit();HOST.AssignedTeam=2;c:configure('coreLoad',{x=50,y=0,speed=520})
      c:start();assert(CORE.CharacterMovement.Velocity.Y==-520 and CORE.CharacterMovement.Velocity.X==0)
    ''',
    'loaded_speed_without_aim_uses_goal_even_if_smart_target_cache_absent': r'''
      local c=make();c:edit();c:configure('coreLoad',{speed=500})
      c:start();assert(CORE.CharacterMovement.Velocity.X==0 and CORE.CharacterMovement.Velocity.Y==500)
      c:retry();assert(CORE.CharacterMovement.Velocity.Y==500 and HOST.progression==400)
    ''',
    'start_records_launched_motion_even_if_goal_target_moves_between_arm_and_capture': r'''
      GOAL_MARKERS={{team=2,x=0,y=400}}
      local c=make();c:edit();c:configure('coreLoad',{x=-300,y=0,speed=1500})
      ON_RULES=function()GOAL_MARKERS={{team=2,x=-300,y=-700}}end
      c:start()
      assert(not PAUSED and CORE.CharacterMovement.Velocity.X==900 and CORE.CharacterMovement.Velocity.Y==1200)
      PC:PracticeModeDestroyRock_Server();c:retry()
      assert(not PAUSED and CORE.location.X==-300 and CORE.CharacterMovement.Velocity.X==900 and CORE.PreviousVelocity.Y==1200)
    ''',
    'missing_core_placement_is_read_only_until_commit_and_preserves_progress': r'''
      GS.CurrentRock=nil;GM.CurrentRock=nil;HOST.progression=312;BOT.progression=555
      local c=make();c:edit();local p=c:scenePlacementContext('core')
      assert(not p.core and p.pawn==HOST.pawn and p.radius==47.5 and p.originX==-600 and p.originZ==102 and #CALLS==0)
      c:placeScene(13,'core',point(p,450,300,0))
      local s=c:snapshot();assert(s.corePositioned and s.coreX==450 and s.coreY==300 and not s.coreAimed and s.coreSpeed==0)
      assert(PAUSED and CORE.location.X==450 and CORE.location.Y==300 and CORE.location.Z==102 and CORE.CharacterMovement.Velocity.X==0)
      assert(HOST.pawn.location.X==10 and HOST.progression==312 and BOT.progression==555 and MANUAL_STARTS==0)
      c:start();assert(not PAUSED and CORE.location.X==450 and CORE.CharacterMovement.Velocity.Y==0 and MANUAL_STARTS==1)
    ''',
    'missing_core_aim_uses_marker_origin_not_host_anchor': r'''
      GS.CurrentRock=nil;GM.CurrentRock=nil
      local c=make();c:edit();local p=c:scenePlacementContext('coreAim')
      assert(not p.core and p.pawn==HOST.pawn and p.originX==-600 and p.originY==0 and #CALLS==0)
      c:placeScene(13,'coreAim',point(p,-600,500,0));local s=c:snapshot()
      assert(s.corePositioned and s.coreAimed and s.coreX==-600 and s.coreAimX==-600 and s.coreSpeed==1000)
      assert(CORE.location.X==-600 and CORE.location.Y==0 and CORE.CharacterMovement.Velocity.Y==0 and HOST.pawn.location.X==10)
      c:start();assert(CORE.CharacterMovement.Velocity.Y==1000 and CORE.CharacterMovement.Velocity.X==0 and not PAUSED)
    ''',
    'serve_launch_matches_aim_and_speed_on_start_retry_and_reopen': r'''
      local c=make();c:edit();c:placeScene(13,'core',point(c:scenePlacementContext('core'),-300,200,0))
      local aim=c:scenePlacementContext('coreAim');assert(aim.originX==-300 and aim.originY==200)
      c:placeScene(13,'coreAim',point(aim,0,600,0))
      c:configure('coreSpeed',1500);local s=c:snapshot()
      assert(s.coreSpeed==1500 and s.coreAimX==0 and s.coreAimY==600 and CORE.CharacterMovement.Velocity.X==0)
      local function fired()
        assert(not PAUSED and CORE.location.X==-300 and CORE.location.Y==200 and CORE.location.Z==102)
        assert(CORE.CharacterMovement.Velocity.X==900 and CORE.PreviousVelocity.Y==1200 and CORE.CharacterMovement.Velocity.Z==0)
      end
      c:start();fired();CORE.location.X=999;c:retry();fired();assert(MANUAL_STARTS==2 and RULE_ARMS[2] and #RULE_ARMS==2)
      CORE.location.X=666;c:edit();local p=c:scenePlacementContext('coreAim')
      assert(p.originX==-300 and p.originY==200);c:start();fired()
    ''',
    'zero_speed_holds_selected_direction_until_speed_changes': r'''
      local c=make();c:edit();c:placeScene(13,'coreAim',point(c:scenePlacementContext('coreAim'),500,0,0))
      c:configure('coreSpeed',0);c:start();assert(c:snapshot().coreAimed and CORE.CharacterMovement.Velocity.X==0)
      c:retry();assert(CORE.CharacterMovement.Velocity.X==0)
      c:edit();c:configure('coreSpeed',1200);c:start();c:retry()
      assert(CORE.CharacterMovement.Velocity.X==1200 and not PAUSED)
    ''',
    'loaded_canonical_plan_validates_first_uses_native_floor_and_retries_same_speed': r'''
      local c=make();c:edit();local before=c.generation
      local p={x=500,y=400,aimX=-300,aimY=400,speed=800}
      c:configure('coreValidate',p);assert(#CALLS==0 and c.generation==before and not c:snapshot().corePositioned)
      c:configure('coreLoad',p);p.x,p.aimX,p.speed=1,2,3
      assert(c:snapshot().coreX==500 and CORE.location.Z==102 and CORE.location.X==500 and PAUSED)
      c:start();assert(CORE.CharacterMovement.Velocity.X==-800);c:retry();assert(CORE.CharacterMovement.Velocity.X==-800)
      c:edit();c:configure('coreReset');local s=c:snapshot()
      assert(not s.corePositioned and not s.coreAimed and s.coreSpeed==0 and HOST.progression==400 and BOT.progression==400)
      c:start();assert(CORE.CharacterMovement.Velocity.X==0 and CORE.location.X==0)
    ''',
    'invalid_file_and_stale_launch_receipts_never_mutate_or_bump_generation': r'''
      local c=make();c:edit();local before=c.generation;local p=c:scenePlacementContext('core')
      for _,bad in ipairs({{speed=0/0},{speed=3001},{speed=-1},{speed=1.5},{speed=2,x=0},{speed=0,x=22000,y=0},
          {speed=1,x=1,y=0,aimX=1,aimY=1},{speed=1,aimX=0}}) do
        fail(function()c:configure('coreValidate',bad)end);fail(function()c:configure('coreLoad',bad)end)
      end
      BAD_FLOOR=true;fail(function()c:configure('coreLoad',{x=1,y=2,speed=0})end,'blocked')
      assert(#CALLS==0 and c.generation==before and not c.busy)
      BAD_FLOOR=nil;c:configure('coreSpeed',250)
      fail(function()c:placeScene(13,'core',point(p))end,'select it again')
      assert(c:snapshot().coreSpeed==250 and CORE.location.X==0 and PAUSED)
    ''',
    'zero_length_aim_and_failed_teleport_keep_previous_plan': r'''
      local c=make();c:edit();c:placeScene(13,'core',point(c:scenePlacementContext('core'),300,200,0))
      local p=c:scenePlacementContext('coreAim')
      fail(function()c:placeScene(13,'coreAim',point(p,300,200,0))end,'Aim away')
      CORE_PLACE_FAIL=true;fail(function()c:placeScene(13,'core',point(c:scenePlacementContext('core')))end,'blocked')
      assert(c:snapshot().coreX==300 and not c:snapshot().coreAimed and CORE.location.X==300 and PAUSED)
    ''',
    'implicit_aim_uses_opposing_goal_and_team_flip': r'''
      local c=make();c:edit();GS.TeamTwoGoalSmartTargets=array({vec(100,600,50),vec(-100,600,50)})
      GS.TeamOneGoalSmartTargets=array({vec(-900,0,50)})
      c:configure('coreSpeed',700);c:start();assert(CORE.CharacterMovement.Velocity.Y==700 and CORE.CharacterMovement.Velocity.X==0)
      c:edit();HOST.AssignedTeam=2;c:start();assert(CORE.CharacterMovement.Velocity.X==-700 and CORE.CharacterMovement.Velocity.Y==0)
    ''',
    'mode_and_serve_settings_require_current_paused_host': r'''
      local c=make();fail(function()c:configure('coreSpeed',600)end,'Pause Setup')
      c:edit();ROLE='guest';fail(function()c:configure('coreReset')end,'Practice host')
      ROLE='host';REV=4;fail(function()c:configure('retryMode',true)end,'session changed')
      assert(not c:snapshot().retryHold and #CALLS==0)
    ''',
    'confirmed_retry_clears_added_launch_without_copying_edited_values_to_saved_core': r'''
      local c=make();c:edit();c:save();HOST.pawn.location.X=666
      c:configure('coreLoad',{x=800,y=10,aimX=800,aimY=310,speed=420})
      local ok,why=c:retry()
      assert(not ok and why=='confirmRetry' and c:snapshot().retryPending and HOST.pawn.location.X==666 and PAUSED)
      c:cancelRetry();assert(not c:snapshot().retryPending and c:snapshot().coreX==800 and PAUSED)
      c:retry();c:confirmRetry()
      assert(HOST.pawn.location.X==10 and CORE.location.X==0 and CORE.CharacterMovement.Velocity.Y==0 and not PAUSED)
      local s=c:snapshot()
      assert(not s.corePositioned and not s.coreAimed and s.coreSpeed==0)
    ''',
    'launch_retarget_requires_new_consent_and_hold_reuses_original_flight': r'''
      local c=make();c:edit()
      c:configure('coreLoad',{x=400,y=200,aimX=700,aimY=600,speed=1000})
      c:start();c:edit();c:configure('coreSpeed',1500)
      assert(not c:retry(false) and PAUSED)
      c:configure('coreLoad',{x=400,y=200,aimX=800,aimY=700,speed=1500})
      local n=#CALLS
      local ran,why=c:confirmRetry(false)
      assert(not ran and why=='confirmRetry' and #CALLS==n and PAUSED)
      c:confirmRetry(false)
      local s=c:snapshot()
      assert(s.coreX==400 and s.coreY==200 and s.coreSpeed==1000 and s.coreAimX==700 and s.coreAimY==600)
      assert(PAUSED and CORE.CharacterMovement.Velocity.X==0)
      c:start();assert(not PAUSED and CORE.CharacterMovement.Velocity.X==600 and CORE.CharacterMovement.Velocity.Y==800)
      PC:PracticeModeDestroyRock_Server();c:retry()
      assert(CORE.location.X==400 and CORE.location.Y==200 and CORE.PreviousVelocity.Y==800)
    ''',
    'reverted_launch_and_retry_preference_do_not_prompt': r'''
      local c=make();c:edit();c:configure('coreLoad',{x=-400,y=150,speed=850})
      c:start();c:edit();c:configure('coreSpeed',1200);c:configure('coreSpeed',850)
      c:configure('retryMode',true);c:retry()
      local s=c:snapshot()
      assert(PAUSED and s.retryCount==1 and s.retryHold and not s.retryPending)
    ''',
    'reverted_speed_on_untouched_stationary_core_does_not_prompt': r'''
      local c=make();c:edit();c:start();c:edit()
      c:configure('coreSpeed',1000);c:configure('coreSpeed',0);c:retry()
      assert(not PAUSED and not c:snapshot().retryPending and c:snapshot().retryCount==1)
    ''',
    'zero_speed_overrides_an_initial_shot_and_requires_confirmation': r'''
      CORE.CharacterMovement.Velocity=vec(450,300,0)
      local c=make();c:edit();c:start();c:edit();c:configure('coreSpeed',0)
      assert(not c:retry() and PAUSED and c:snapshot().retryPending)
      c:confirmRetry();assert(CORE.CharacterMovement.Velocity.X==450 and CORE.PreviousVelocity.Y==300 and not PAUSED)
    ''',
    'default_serve_reset_to_another_spawn_prompts_only_for_explicit_changes': r'''
      local c=make();c:edit();c:configure('coreSpeed',750);c:start()
      CORE.location.X=250;c:edit();c:start();c:retry()
      assert(not PAUSED and CORE.location.X==250 and not c:snapshot().retryPending)
      c:edit();c:configure('coreReset');c:configure('coreSpeed',750)
      assert(CORE.location.X==0 and not c:retry() and c:snapshot().retryPending)
      c:confirmRetry();assert(not PAUSED and CORE.location.X==250 and CORE.PreviousVelocity.Y==750)
    ''',
    'blocked_relaunch_remains_paused_and_never_runs_a_bot': r'''
      local c=make();c:edit();c:configure('coreLoad',{x=800,y=10,aimX=800,aimY=310,speed=420})
      c:start();c:edit();CORE.location.X=10;CORE_PLACE_FAIL=true;local n=#RULE_ARMS
      fail(function()c:start()end,'blocked');assert(PAUSED and #RULE_ARMS==n and MANUAL_STARTS==1 and c:snapshot().canStart)
      CORE_PLACE_FAIL=nil;c:start();assert(MANUAL_STARTS==2 and not PAUSED)
    ''',
    'only_owned_paused_setup_can_begin_placement': r'''
      local c=make();fail(function()c:scenePlacementContext('self')end,'Pause Setup')
      ROLE='guest';fail(function()c:scenePlacementContext('core')end)
      assert(#CALLS==0 and not PAUSED)
    ''',
    'host_and_bot_placement_keep_pause_and_resources_without_casting': r'''
      local c=make();c:edit();local hp=c:scenePlacementContext('self')
      assert(hp.kind==12 and hp.pawn==HOST.pawn and hp.characterData==HOST.ChosenCharacterData and hp.radius==65)
      c:placeScene(12,'self',point(hp,700,300,0))
      assert(HOST.pawn.location.X==700 and HOST.pawn.location.Y==300 and HOST.pawn.location.Z==90)
      assert(HOST.progression==400 and HOST.AttributeSet.Energy.CurrentValue==55 and HOST.AttributeSet.Damage.CurrentValue==12)
      local bp=c:scenePlacementContext('bot');c:placeScene(12,'bot',point(bp,-700,-300,0))
      assert(BOT.pawn.location.X==-700 and PAUSED and c:snapshot().waiting and #RULE_ARMS==0 and MANUAL_STARTS==0)
      assert(#CALLS==2 and CALLS[1]=='place:self' and CALLS[2]=='place:bot')
    ''',
    'core_placement_stops_saved_motion_without_resurrecting_it_on_start': r'''
      CORE.CharacterMovement.Velocity=vec(120,30,0);local c=make();c:save();c:retry(false)
      local p=c:scenePlacementContext('core');assert(p.kind==13 and p.pawn==CORE and p.radius==47.5 and p.characterData==nil)
      c:placeScene(13,'core',point(p,900,300,0))
      assert(CORE.location.X==900 and CORE.location.Z==102 and CORE.CharacterMovement.Velocity.X==0 and CORE.PreviousVelocity.X==0)
      c:start();assert(not PAUSED and CORE.location.X==900 and CORE.CharacterMovement.Velocity.X==0)
    ''',
    'placement_does_not_replace_saved_checkpoint': r'''
      local c=make();c:save();c:edit();local p=c:scenePlacementContext('self');c:placeScene(12,'self',point(p))
      assert(HOST.pawn.location.X==700 and c:snapshot().saved)
      local ok,why=c:retry(false)
      assert(not ok and why=='confirmRetry' and HOST.pawn.location.X==700 and PAUSED)
      c:confirmRetry(false);assert(HOST.pawn.location.X==10 and PAUSED)
    ''',
    'host_and_bot_reposition_undone_without_a_false_prompt': r'''
      local c=make();c:edit();c:start();c:edit()
      for _,name in ipairs({'bot','self'})do
        c:placeScene(12,name,point(c:scenePlacementContext(name)))
        c:placeScene(12,name,point(c:scenePlacementContext(name),name=='bot' and 500 or 10,20,0))
      end
      c:retry();assert(not PAUSED and c:snapshot().retryCount==1)
    ''',
    'blocked_position_leaves_original_position_pause_and_checkpoint': r'''
      local c=make();c:save();c:edit();local p=c:scenePlacementContext('self');PLACE_FAIL='self'
      fail(function()c:placeScene(12,'self',point(p))end,'blocked')
      assert(HOST.pawn.location.X==10 and PAUSED and not c:snapshot().busy and c:snapshot().saved)
      PLACE_FAIL=nil;fail(function()c:placeScene(12,'self',point(p))end,'select it again')
    ''',
    'collision_adjusted_destination_is_rolled_back_instead_of_accepted': r'''
      local c=make();c:edit();local p=c:scenePlacementContext('bot');local teleport=BOT.pawn.K2_TeleportTo;local n=0
      function BOT.pawn:K2_TeleportTo(v,r)n=n+1;if n==1 then self.location=vec(v.X+40,v.Y,v.Z);return true end;return teleport(self,v,r)end
      fail(function()c:placeScene(12,'bot',point(p))end,'blocked')
      assert(n==2 and BOT.pawn.location.X==500 and PAUSED and not c:snapshot().busy)
    ''',
    'wrong_receipt_kind_token_or_nonfinite_position_has_no_native_writes': r'''
      local c=make();c:edit();local p=c:scenePlacementContext('self')
      fail(function()c:placeScene(13,'self',point(p))end)
      fail(function()c:placeScene(12,'bot',point(p))end)
      local q=point(p);q.receipt=q.receipt..':stale';fail(function()c:placeScene(12,'self',q)end)
      q=point(p);q.x=0/0;fail(function()c:placeScene(12,'self',q)end)
      assert(#CALLS==0 and PAUSED);c:placeScene(12,'self',point(p));assert(HOST.pawn.location.X==700)
    ''',
    'replaced_pawn_core_and_resized_capsule_refuse_old_selection': r'''
      local c=make();c:edit();local p=c:scenePlacementContext('bot')
      BOT.pawn=makeParticipant('other',true,100).pawn;capsule(BOT.pawn,65,88)
      BOT.AbilitySystemComponent.AvatarActor=BOT.pawn
      fail(function()c:placeScene(12,'bot',point(p))end,'select it again')
      p=c:scenePlacementContext('core');CORE=newCore();GS.CurrentRock=CORE;GM.CurrentRock=CORE
      fail(function()c:placeScene(13,'core',point(p))end,'select it again')
      p=c:scenePlacementContext('self');capsule(HOST.pawn,80,88)
      fail(function()c:placeScene(12,'self',point(p))end,'select it again')
      assert(#CALLS==0 and PAUSED)
    ''',
    'new_picker_and_pause_epoch_retire_old_confirmations': r'''
      local c=make();c:edit();local first=c:scenePlacementContext('self');local newer=c:scenePlacementContext('bot')
      fail(function()c:placeScene(12,'self',point(first))end,'select it again')
      c:start();c:edit();fail(function()c:placeScene(12,'bot',point(newer))end,'select it again')
      assert(#CALLS==0 and PAUSED)
    ''',
    'party_or_session_change_cannot_place_old_target': r'''
      local c=make();c:edit();local p=c:scenePlacementContext('self');PARTY='host,new'
      fail(function()c:placeScene(12,'self',point(p))end,'session changed')
      assert(#CALLS==0)
    ''',
    'receipt_cannot_alias_the_first_selection_of_a_replacement_runtime': r'''
      local old=make();old:edit();local p=old:scenePlacementContext('self');old:stop()
      local current=make();current:edit();local fresh=current:scenePlacementContext('self')
      assert(p.receipt~=fresh.receipt)
      fail(function()current:placeScene(12,'self',point(p))end,'select it again')
      assert(#CALLS==0 and PAUSED)
    ''',
    'synchronous_cancel_after_teleport_prevents_later_motion_or_network_writes': r'''
      local c=make();c:edit();local p=c:scenePlacementContext('self');local teleport=HOST.pawn.K2_TeleportTo;local stopped,net=0,0
      function HOST.pawn:K2_TeleportTo(v,r)local result=teleport(self,v,r);c:stop('cancelled');return result end
      function HOST.pawn.CharacterMovement:StopMovementImmediately()stopped=stopped+1 end
      function HOST.pawn:ForceNetUpdate()net=net+1 end
      fail(function()c:placeScene(12,'self',point(p))end,'cancelled')
      assert(stopped==0 and net==0 and not PAUSED and not c:snapshot().busy)
    ''',
    'core_replacement_during_stop_prevents_writes_to_replacement': r'''
      local c=make();c:edit();local p=c:scenePlacementContext('core');local original=CORE
      ON_CORE_STOP=function()CORE=newCore();CORE.PreviousVelocity=vec(777,0,0);GS.CurrentRock=CORE;GM.CurrentRock=CORE end
      fail(function()c:placeScene(13,'core',point(p))end,'select it again')
      assert(CORE~=original and CORE.PreviousVelocity.X==777 and PAUSED and not c:snapshot().busy)
    ''',
    'configured_start_and_reset_replace_active_flip_instead_of_trapping_pause': r'''
      local c=make();c:edit();c:configure('coreLoad',{x=500,y=30,speed=500});c:start()
      c:edit();local old=CORE;old.InvulnerabilityState.Type=1;c:start()
      assert(CORE~=old and not PAUSED and CORE.location.X==500 and c:snapshot().canRetry)
      c:edit();old=CORE;old.CurrentRockMode=5;c:configure('coreReset')
      assert(CORE~=old and PAUSED and not c:snapshot().corePositioned and HOST.progression==400)
    ''',
    'active_ability_and_temporary_core_effects_refuse_placement': r'''
      local c=make();c:edit()
      HOST.AbilitySystemComponent.ActivatableAbilities.Items=array({{ActiveCount=1,PendingRemove=false,RemoveAfterActivation=false,NonReplicatedInstances=array(),ReplicatedInstances=array()}})
      fail(function()c:scenePlacementContext('self')end,'current ability')
      CORE.InvulnerabilityState.Type=1;fail(function()c:scenePlacementContext('core')end,'Core Flip')
      assert(#CALLS==0 and PAUSED)
    ''',
}

results = []
for name, body in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    try:
        lua.globals().DOMAIN = lua.execute(DOMAIN.read_text(encoding='utf-8-sig'))
        lua.execute(SETUP)
        lua.globals().MODULE = lua.execute(PATH.read_text(encoding='utf-8-sig'))
        lua.execute(body)
        results.append({'name': name, 'passed': True})
    except Exception as exc:
        results.append({'name': name, 'passed': False, 'error': str(exc)})
receipt = {'source': str(PATH.relative_to(ROOT)), 'sha256': hashlib.sha256(PATH.read_bytes()).hexdigest(),
           'passed': sum(item['passed'] for item in results), 'total': len(results), 'cases': results}
print(json.dumps(receipt, indent=2))
raise SystemExit(0 if receipt['passed'] == receipt['total'] else 1)
