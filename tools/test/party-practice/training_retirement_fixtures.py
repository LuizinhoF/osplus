"""Exact three authored training-handle corrections against the actual controls module."""
import ast
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
PATH=ROOT/'mod/OmegaStrikersExplorer/scripts/local_practice_controls.lua'
tree=ast.parse(Path(__file__).with_name('controls_fixtures.py').read_text(encoding='utf-8-sig'))
BASE=next(ast.literal_eval(n.value)for n in tree.body if isinstance(n,ast.Assign)
          and any(isinstance(t,ast.Name)and t.id=='SETUP'for t in n.targets))
SETUP=BASE+r'''
EFFECTS={};LAST=400;QUERY_CALLS=0;STACK_CALLS=0;REMOVALS={}
RULES={
 {'StrikeRock/TRN_CounterStrikeHitCD','BaseSpeedUpHandle','BaseCDREffect','GE_CounterStrikeCDRBase'},
 {'Passive/TRN_OrbEffectsIncreased','CheckPassiveHandle','OrbsAwakeningCheckPassiveEffect','GE_EnhancedOrbsCheck'},
 {'Passive/TRN_OrbShare','CheckEffectHandle','OrbShareCheckEffect','GE_OrbsShareCheck'},
}
LIB=object('lib','AbilitySystemBlueprintLibrary')
function LIB:GetActiveGameplayEffectStackCount(h)
 assert(type(h)=='table'and type(h.Handle)=='number'and type(h.bPassedFiltersAndWasExecuted)=='boolean')
 STACK_CALLS=STACK_CALLS+1;if ON_STACK then ON_STACK(STACK_CALLS)end
 return EFFECTS[h.Handle]and EFFECTS[h.Handle].stacks or 0
end
local oldFind=StaticFindObject
function StaticFindObject(p)
 if p=='/Script/GameplayAbilities.Default__AbilitySystemBlueprintLibrary'then return LIB end
 return oldFind(p)
end
function bindASC(ps)
 local asc=ps.AbilitySystemComponent
 function asc:GetActiveEffects(query)
  QUERY_CALLS=QUERY_CALLS+1;assert(type(query)=='table'and query.EffectDefinition)
  local result={}
  for handle,e in pairs(EFFECTS)do if e.asc==self and e.definition==query.EffectDefinition then
   result[#result+1]={Handle=handle,bPassedFiltersAndWasExecuted=true}
  end end
  if ON_QUERY then ON_QUERY(QUERY_CALLS)end
  return PLAIN_QUERY and result or array(result)
 end
 function asc:RemoveActiveGameplayEffect(h,count)
  assert(count==-1);REMOVALS[#REMOVALS+1]=h.Handle
  local e=EFFECTS[h.Handle];assert(e and e.asc==self,'Only owning ASC may remove')
  if not NOOP_REMOVE then EFFECTS[h.Handle]=nil end
  if ON_REMOVE then ON_REMOVE()end
  return RETURN_FALSE~=true
 end
end
for _,p in ipairs({PS,RPS,BPS})do bindASC(p)end
function training(which,ps)
 ps=ps or PS;local rule=RULES[which];LAST=LAST+1
 local t=object('training'..LAST,'PMTraining');t.owner=ps;t.manager=ps.BuffManagerComponent
 local short=rule[1]:match('/([^/]+)$')
 t.class=object('/Game/Prometheus/Blueprints/Trainings/'..rule[1]..'.'..short..'_C','BlueprintGeneratedClass')
 function t:GetClass()return self.class end
 function t:GetOuter()return self.manager end
 function t:GetOwnerPlayerState()return self.owner end
 local effect=object('/Game/Prometheus/Blueprints/GameplayEffects/Trainings/'..rule[4]..'.'..rule[4]..'_C','BlueprintGeneratedClass')
 t[rule[3]]=effect;t[rule[2]]={Handle=LAST,bPassedFiltersAndWasExecuted=true}
 EFFECTS[LAST]={asc=ps.AbilitySystemComponent,definition=effect,stacks=1}
 table.insert(ps.BuffManagerComponent.ActiveTrainings,t)
 return t,LAST,effect
end
function retire(c,ps)return c:retireTrainingEffects(ps or PS)end
'''
CASES={
 'all_three_exact_handles_removed':"local _,a=training(1);local _,b=training(2);local _,d=training(3);local r=retire(make());assert(r.checked==3 and r.removed==3 and #REMOVALS==3 and not EFFECTS[a]and not EFFECTS[b]and not EFFECTS[d]);for _,e in ipairs(r.effects)do assert(e.before==1 and e.after==0)end",
 'shipping_return_plain_lua_table_preserves_exact_handle_checks':"PLAIN_QUERY=true;local _,h=training(1);local r=retire(make());assert(r.removed==1 and not EFFECTS[h]and #REMOVALS==1)",
 'shipping_return_empty_lua_table_is_safe_noop':"PLAIN_QUERY=true;local _,h=training(1);EFFECTS[h]=nil;assert(retire(make()).removed==0 and #REMOVALS==0)",
 'shipping_return_plain_table_does_not_accept_wrong_asc_handle':"PLAIN_QUERY=true;local _,h=training(2);EFFECTS[h].asc=RPS.AbilitySystemComponent;failed(function()retire(make())end);assert(#REMOVALS==0)",
 'unrelated_same_definition_survives':"local _,a,e=training(1);EFFECTS[999]={asc=PS.AbilitySystemComponent,definition=e,stacks=1};retire(make());assert(not EFFECTS[a]and EFFECTS[999]and #REMOVALS==1)",
 'same_effect_on_other_player_survives':"local _,a,e=training(1);EFFECTS[999]={asc=RPS.AbilitySystemComponent,definition=e,stacks=1};retire(make());assert(not EFFECTS[a]and EFFECTS[999])",
 'multiple_instances_each_use_own_handle':"local _,a=training(1);local _,b=training(1);local r=retire(make());assert(r.removed==2 and not EFFECTS[a]and not EFFECTS[b])",
 'already_retired_handle_is_safe_noop':"local _,a=training(1);EFFECTS[a]=nil;local r=retire(make());assert(r.checked==1 and r.removed==0 and #REMOVALS==0)",
 'invalid_native_handle_is_safe_noop':"local t,a=training(1);EFFECTS[a]=nil;t.BaseSpeedUpHandle.Handle=-1;t.BaseSpeedUpHandle.bPassedFiltersAndWasExecuted=false;assert(retire(make()).removed==0 and #REMOVALS==0)",
 'second_retirement_does_not_accumulate_calls':"training(1);local c=make();retire(c);assert(retire(c).removed==0 and #REMOVALS==1)",
 'rebuild_new_instance_new_handle_is_retired':"training(1);local c=make();retire(c);PS.BuffManagerComponent.ActiveTrainings=array({});training(1);assert(retire(c).removed==1 and #REMOVALS==2)",
 'native_finite_unlisted_training_untouched':"local t,a=training(1);t.class.name='/Game/Other.Other_C';local r=retire(make());assert(r.checked==0 and EFFECTS[a]and #REMOVALS==0)",
 'foreign_manager_rejected_before_mutation':"local t=training(1);t.manager=RPS.BuffManagerComponent;failed(function()retire(make())end);assert(#REMOVALS==0)",
 'foreign_ps_rejected_before_mutation':"local t=training(1);t.owner=RPS;failed(function()retire(make())end);assert(#REMOVALS==0)",
 'wrong_effect_definition_rejected':"local t=training(1);t.BaseCDREffect.name='/Game/Other.Other_C';failed(function()retire(make())end);assert(#REMOVALS==0)",
 'handle_from_other_asc_rejected':"local _,a=training(1);EFFECTS[a].asc=RPS.AbilitySystemComponent;failed(function()retire(make())end);assert(#REMOVALS==0 and EFFECTS[a])",
 'handle_of_wrong_definition_rejected':"local _,a=training(1);EFFECTS[a].definition=object('other','BlueprintGeneratedClass');failed(function()retire(make())end);assert(#REMOVALS==0)",
 'query_scope_change_rejected':"training(1);ON_QUERY=function()REVISION=2 end;failed(function()retire(make())end);assert(#REMOVALS==0)",
 'stack_read_replaces_training_rejected':"training(1);ON_STACK=function()PS.BuffManagerComponent.ActiveTrainings=array({})end;failed(function()retire(make())end);assert(#REMOVALS==0)",
 'getter_changes_recorded_handle_rejected':"local t=training(1);ON_STACK=function()t.BaseSpeedUpHandle.Handle=888 end;failed(function()retire(make())end);assert(#REMOVALS==0)",
 'noop_native_removal_fails_readback':"training(1);NOOP_REMOVE=true;failed(function()retire(make())end);assert(#REMOVALS==1)",
 'false_native_removal_fails':"training(1);RETURN_FALSE=true;failed(function()retire(make())end);assert(#REMOVALS==1)",
 'native_removal_owner_change_stops_next_handle':"training(1);training(2);ON_REMOVE=function()REVISION=2 end;failed(function()retire(make())end);assert(#REMOVALS==1)",
 'remote_current_owner_supported_on_host':"local _,a=training(2,RPS);assert(retire(make(),RPS).removed==1 and not EFFECTS[a])",
 'disconnected_remote_owner_rejected':"training(2,RPS);WORLD.NetDriver.ClientConnections=array({});failed(function()retire(make(),RPS)end);assert(#REMOVALS==0)",
 'guest_cannot_run_authoritative_retirement':"training(1);local c=make();ROLE='guest';failed(function()retire(c)end);assert(#REMOVALS==0)",
 'stopped_session_rejected':"training(1);local c=make();c:stop();failed(function()retire(c)end);assert(#REMOVALS==0)",
 'current_pawn_mismatch_rejected':"training(1);PS.AbilitySystemComponent.AvatarActor=RPAWN;failed(function()retire(make())end);assert(#REMOVALS==0)",
 'bot_retirement_precedes_native_character_confirmation':"local _,a=training(1,BPS);local c=make();ON_CHOOSE=function()assert(not EFFECTS[a]and #REMOVALS==1)end;local result=c:chooseBotCharacter(row(c).token,'DrumOni');assert(result.status=='pending'and count('choose')==1)",
 'unchanged_bot_character_does_not_retire_live_training':"local _,a=training(1,BPS);local c=make();local result=c:chooseBotCharacter(row(c).token,'Healer');assert(result.status=='ready'and not result.changed and EFFECTS[a]and #REMOVALS==0 and count('choose')==0)",
 'failed_bot_retirement_never_calls_native_confirm':"training(1,BPS);NOOP_REMOVE=true;local c=make();failed(function()c:chooseBotCharacter(row(c).token,'DrumOni')end);assert(count('choose')==0 and not c.pending and c.failed)",
 'another_bot_selection_pending_does_not_block_human_departure':"local c=make();c:chooseBotCharacter(row(c).token,'DrumOni');local _,a=training(2,RPS);assert(c.pending and retire(c,RPS).removed==1 and not EFFECTS[a]and c.pending)",
 'recursive_retirement_cannot_remove_twice':"training(1);local c=make();ON_REMOVE=function()failed(function()retire(c)end)end;assert(retire(c).removed==1 and #REMOVALS==1 and not c.retiringTrainings)",
 'retirement_callback_cannot_reenter_an_ordinary_action':"training(1);local c=make();ON_REMOVE=function()failed(function()c:setLevel('self',8)end);failed(function()c:resetCooldowns()end)end;assert(retire(c).removed==1 and count('set:')==0 and count('cooldowns:')==0)",
 'retirement_callback_defers_pending_bot_progress':"local c=make();c:chooseBotCharacter(row(c).token,'DrumOni');freshBot();BPS.Level=100;training(1);ON_REMOVE=function()assert(c:progress()==false and BPS.Level==100 and c.pending)end;assert(retire(c).removed==1);assert(c:progress()and BPS.Level==1750)",
 'failed_retirement_latches_without_retrying_unknown_state':"training(1);NOOP_REMOVE=true;local c=make();failed(function()retire(c)end);NOOP_REMOVE=false;failed(function()retire(c)end);assert(c.failed and not c.retiringTrainings and #REMOVALS==1)",
}
results=[]
for name,body in CASES.items():
    lua=LuaRuntime(unpack_returned_tuples=True)
    try:
        lua.execute(SETUP);lua.globals().MODULE=lua.execute(PATH.read_text(encoding='utf-8-sig'));lua.execute(body)
        results.append({'name':name,'passed':True})
    except Exception as exc:results.append({'name':name,'passed':False,'error':str(exc)})
receipt={'source':str(PATH.relative_to(ROOT)),'sha256':hashlib.sha256(PATH.read_bytes()).hexdigest(),
         'passed':sum(r['passed']for r in results),'total':len(results),'cases':results}
print(json.dumps(receipt,indent=2))
raise SystemExit(0 if receipt['passed']==receipt['total']else 1)
