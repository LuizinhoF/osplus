"""Exercise actual Practice controls module against native-style ownership and async replacement."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime, lua_type

PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/local_practice_controls.lua'
SOURCE = PATH.read_text(encoding='utf-8-sig')
SETUP = r'''
TIME=100; CALLS={}; ROLE='host'; REVISION=1; NEXT=1000; OBJECTS={}
os.time=function()return TIME end
function called(name)CALLS[#CALLS+1]=name end
function array(t)t.GetArrayNum=function(self)return #self end;return t end
function word(t)return {ToString=function()return t end}end
function object(name,kind,types)
 NEXT=NEXT+1
 local o={id=NEXT,name=name,kind=kind,types=types or {},valid=true,authority=true}
 OBJECTS[name]=o
 function o:IsValid()return self.valid end
 function o:GetAddress()return self.id end
 function o:GetFullName()return self.kind..' '..self.name end
 function o:GetFName()return word(self.name)end
 function o:GetClass()local k=self.kind;return {GetFName=function()return word(k)end}end
 function o:IsA(k)return self.kind==k or self.types[k]==true end
 function o:GetWorld()return self.world or WORLD end
 function o:IsActorBeingDestroyed()return self.destroying==true end
 function o:HasAuthority()return self.authority end
 return o
end
function StaticFindObject(name)
 if name=='/Script/Engine.KismetSystemLibrary:IsValid' then return function(_,o)return o.valid end end
 if OBJECTS[name] then return OBJECTS[name] end
 return name:match('%.([^%.]+)$')
end
function FindAllOf()error('Unbounded inventory is forbidden')end
function FindFirstOf()error('Unbounded inventory is forbidden')end
function RegisterHook()error('Coordinator owns hooks')end
function LoopAsync()error('No polling timer')end
package.preload.UEHelpers=function()return {GetKismetSystemLibrary=function()return {}end}end
package.preload.game_content_catalog=function()return {readMaps=function()return {{persistent_level='GameMapClarionCorp'}}end}end
WORLD=object('GameMapPractice','World'); WORLD.NetDriver=object('driver','NetDriver')
WORLD.NetDriver.ClientConnections=array({})
GS=object('gs','GameState_Tutorial_C',{PMGameState=true}); GS.CurrentMatchPhase=5; GS.CurrentMatchIntensity=0
GM=object('gm','GameMode_Practice_C'); GM.CurrentMatchIntensity=0
SUDDEN_DEATH=object('/Game/Prometheus/Blueprints/GameplayEffects/Status/GE_SuddenDeath.GE_SuddenDeath_C','BlueprintGeneratedClass')
function stacks(ps,n)
 ps.suddenDeath=n
 ps.AttributeSet.RockKnockbackAmp.CurrentValue=ps.otherAmp+0.2*n
end
function GM:ApplyMatchEffect(kind,amount)
 assert(kind==2 and amount==1);called('apply:'..kind..':'..amount)
 for _,ps in ipairs(GS.PlayerArray)do
  if not ps.bIsSpectator and not ps.bOnlySpectator and ps~=SKIP_EFFECT then stacks(ps,ps.suddenDeath+amount)end
 end
end
function GM:RemoveMatchEffect(kind,amount)
 assert(kind==2 and amount==-1);called('remove:'..kind..':'..amount)
 for _,ps in ipairs(GS.PlayerArray)do
  if not ps.bIsSpectator and not ps.bOnlySpectator and not BLOCK_REMOVAL then stacks(ps,0)end
 end
end
function GM:RequestNewMatchIntensity(v)
 called('overtime:'..v);self.CurrentMatchIntensity=v;GS.CurrentMatchIntensity=v
 if ON_OVERTIME then ON_OVERTIME()end
end
CHARACTERS={}; SKINS={}
for _,id in ipairs({'Healer','DrumOni','HulkingBeast'})do
 local c=object('/Game/CD_'..id..'.CD_'..id,'PMCharacterData')
 function c:GetCharacterId()return word(id)end
 local s=object('/Game/SD_'..id..'.SD_'..id,'PMSkinData');s.CharacterId=word(id)
 CHARACTERS[id]=c;SKINS[id]=s
end
function pawnFor(ps,pc)
 local p=object('pawn'..NEXT,'PMCharacter');p.PlayerState=ps;p.ready=true
 function p:GetController()return pc end
 function p:IsFullyInitialized()return self.ready end
 function p:IsDead()return self.dead==true end
 function p:IsBotControlled()return ps.bot end
 function p:GetSkinData()return self.skin or ps.ChosenSkinData end
 function p:ForceNetUpdate()called('pawn-net')end
 function p:K2_DestroyActor()called('destroy-pawn:'..ps.name);self.destroying=true;pc.Pawn=nil end
 pc.Pawn=p
 local asc=ps.AbilitySystemComponent
 if asc then asc.AvatarActor=p end
 return p
end
function player(bot,remote)
 local pc=object('pc'..NEXT,bot and 'PMAIController' or 'PlayerController_Practice_C')
 local ps=object('ps'..NEXT,'PMPlayerState');ps.bot=bot==true;pc.PlayerState=ps
 pc.localPlayer=not bot and not remote;pc.Player=object('connection'..NEXT,'NetConnection')
 pc.Player.PlayerController=pc
 if remote then table.insert(WORLD.NetDriver.ClientConnections,pc.Player)end
 function pc:IsLocalController()return self.localPlayer end
 function pc:IsInPracticeGameMode()return true end
 function pc:K2_GetPawn()return self.Pawn end
 function ps:GetOwner()return pc end
 function ps:GetPawn()return pc.Pawn end
 function ps:IsABot()return self.bot end
 function ps:IsLocalPlayer()return pc.localPlayer end
 function ps:GetPlayerName()return word(self.name)end
 function ps:GetMaxCharacterLevel()return self.LevelCap end
 function ps:GetCharacterLevel()return self.Level end
 ps.Level=1750;ps.StartingLevel=600;ps.LevelCap=3500;ps.LevelMilestone=350;ps.AssignedTeam=1
 ps.AttributeSet=object('attributes'..NEXT,'PMAttributeSet')
 ps.AttributeSet.Energy={CurrentValue=0};ps.AttributeSet.MaxEnergy={CurrentValue=100}
 ps.otherAmp=bot and 0.1 or 0.0
 ps.AttributeSet.RockKnockbackAmp={};stacks(ps,0)
 ps.ChosenCharacterData=CHARACTERS.Healer;ps.ChosenSkinData=SKINS.Healer
 ps.AbilitySystemComponent=object('asc'..NEXT,'PMAbilitySystemComponent')
 ps.AbilitySystemComponent.OwnerActor=ps;ps.AbilitySystemComponent.ActivatableAbilities={Items=array({})}
 function ps.AbilitySystemComponent:GetGameplayEffectCount(effect,source,ongoing)
  assert(effect==SUDDEN_DEATH and ongoing==false)
  if source and (ps.externalSource or source~=self) then return 0 end
  return ps.suddenDeath
 end
 local p=pawnFor(ps,pc)
 local manager=object('manager'..NEXT,'PMBuffManagerComponent');ps.BuffManagerComponent=manager
 function manager:GetOwner()return ps end
 manager.ActiveTrainings=array({});manager.ActiveRuntimeSmartBuffs=array({})
 function pc:DebugSetCharacterLevel_Server(v)
  called('set:'..ps.name..':'..v);ps.Level=v
  if ON_LEVEL then ON_LEVEL()end
 end
 function ps:IncrementCharacterLevel(v)
  called('increment:'..v)
  if v>0 then self.Level=math.max(self.StartingLevel,math.min(self.Level+v,self.LevelCap))end
 end
 function ps:ForceNetUpdate()called('net:'..self.Level)end
 function ps:OnRep_Level(old)called('rep:'..old..':'..self.Level)end
 function ps:OnRep_AssignedTeam(old)called('team:'..old..':'..self.AssignedTeam);if ON_TEAM then ON_TEAM()end end
 function pc:K2_DestroyActor()
  called('blocked-controller-k2:'..ps.name) -- exact UE5.1 controller override is a no-op
 end
 function pc:SetLifeSpan(value)called('lifespan:'..value);self.lifespan=LIFESPAN_REJECT and 0 or value end
 function pc:GetLifeSpan()return self.lifespan or 0 end
 function pc:PracticeModeSpawnBot_Server(c,s,b,location,team,respawn)
  called('spawn-bot');assert(respawn==true)
  local controller,state,pawn=player(true,false)
  controller.BehaviorTree=b;state.ChosenCharacterData=c;state.ChosenSkinData=s;state.AssignedTeam=team
  pawn.ready=not SPAWN_NOT_READY
  SPAWNED={controller,state,pawn};table.insert(GS.PlayerArray,state)
  if ON_BOT_SPAWN then ON_BOT_SPAWN()end
 end
 function ps:PracticeModeClearAllCoolDowns_Server()called('cooldowns:'..self.name)end
 function pc:PracticeModeAddEnergyAsRatioOfMax_Server(v)
  called('energy:'..ps.name..':'..v);ps.AttributeSet.Energy.CurrentValue=ps.AttributeSet.MaxEnergy.CurrentValue
  if ON_ENERGY then ON_ENERGY()end
 end
 function pc:ConfirmChosenCharacter(c,s)
  called('choose');ps.ChosenCharacterData=c;ps.ChosenSkinData=s
  if ON_CHOOSE then ON_CHOOSE(pc,ps)end
 end
 function pc:PracticeModeSpawnRock_Server()
  called('spawn');local r=object('rock'..NEXT,'PMRock');GS.CurrentRock=r;GM.CurrentRock=r
  if ON_SPAWN then ON_SPAWN()end
 end
 return pc,ps,p
end
PC,PS,PAWN=player(false,false);REMOTE,RPS,RPAWN=player(false,true);BOT,BPS,BPAWN=player(true,false)
BOT.BehaviorTree=object('/Game/Prometheus/AI/BT_Zombie.BT_Zombie','BehaviorTree')
GS.PlayerArray=array({PS,RPS,BPS});GS.CurrentRock=object('rock','PMRock');GM.CurrentRock=GS.CurrentRock
function buff(ps,label)
 local b=object(label,'PMSmartBuff')
 function b:GetOwnerPlayerState()return self.owner or ps end
 function b:OnLevelChanged(old,new,max)
  called(label..':'..old..':'..new..':'..tostring(max))
  assert(ps.Level==old,'Buff notification must precede reflected Level write')
  if ON_BUFF then ON_BUFF()end
 end
 return b
end
function spec(active)
 return {ActiveCount=active or 0,PendingRemove=false,RemoveAfterActivation=false,
  NonReplicatedInstances=array({}),ReplicatedInstances=array({})}
end
function make()
 return MODULE.new({context=function()return WORLD,PC,GM,GS,ROLE,REVISION end,
  resolveCharacter=function(id)return CHARACTERS[id],SKINS[id]end,
  resolveBotBehavior=function()return BOT.BehaviorTree end})
end
function failed(fn)
 local ok=pcall(fn);assert(not ok,'Expected guarded rejection')
end
function freshBot()
 local old=BOT.Pawn;old.destroying=true
 return pawnFor(BPS,BOT)
end
function expireController(pc,keepRoster)
 assert(pc.lifespan and pc.lifespan>0)
 pc.destroying=true;local ps=pc.PlayerState;ps.destroying=true;pc.PlayerState=nil
 if not keepRoster then
  for i=#GS.PlayerArray,1,-1 do if GS.PlayerArray[i]==ps then table.remove(GS.PlayerArray,i)end end
 end
end
function row(c,index)return c:snapshot().roster[index or 3]end
function count(prefix)
 local n=0;for _,v in ipairs(CALLS)do if v:sub(1,#prefix)==prefix then n=n+1 end end;return n
end
'''

CASES = {
    'roster_is_walked_once_per_snapshot_and_freshly_for_each_target':r'''
      local c=make()
      local reads=0
      function GS.PlayerArray:GetArrayNum()reads=reads+1;return #self end
      local rows=c:snapshot().roster
      assert(reads==1 and rows[1].canEdit and rows[2].canEdit and rows[3].canEdit)
      local _,_,_,_,ps,controller,pawn,role,revision=c:resolveTarget(rows[3].token)
      assert(role==ROLE and revision==REVISION)
      assert(reads==2 and ps==BPS and controller==BOT and pawn==BPAWN)
      GS.PlayerArray[3]=nil
      failed(function()c:resolveTarget(rows[3].token)end)
      assert(reads==3 and #CALLS==0)
    ''',
    'snapshot_and_target_reject_invalid_ownership_without_reusing_earlier_checks':r'''
      local c=make()
      local token=c:snapshot().roster[3].token
      BPAWN.PlayerState=PS
      assert(not c:snapshot().roster[3].canEdit)
      failed(function()c:resolveTarget(token)end)
      BPAWN.PlayerState=BPS
      GS.PlayerArray[4]=PS
      failed(function()c:resolveTarget(token)end)
      failed(function()c:snapshot()end)
      assert(#CALLS==0)
    ''',
    'failed_replacement_or_removal_does_not_retire_helper_before_cast_validation':r'''
      BPS.AbilitySystemComponent.ActivatableAbilities.Items=array({spec(1)})
      local c=make();local token=row(c).token;local callbacks=0
      local function retire()callbacks=callbacks+1 end
      failed(function()c:removeBot(token,retire)end);failed(function()c:chooseBotCharacter(token,'DrumOni',retire)end)
      assert(callbacks==0 and not c.pending and #CALLS==0)
    ''',
    'remove_callback_has_a_live_token_and_rejects_before_native_destruction':r'''
      local c=make();local token=row(c).token;local callbacks=0
      failed(function()c:removeBot(token,function()
        c:resolveTarget(token);callbacks=callbacks+1;error('Helper unavailable')
      end)end)
      assert(callbacks==1 and #CALLS==0 and not c.pending)
      c:removeBot(token,function()c:resolveTarget(token);callbacks=callbacks+1 end)
      assert(callbacks==2 and c.pending and count('destroy-')==1)
    ''',
    'replacement_callback_resolves_current_bot_only_when_character_will_change':r'''
      local c=make();local token=row(c).token;local callbacks=0
      local function retire()c:resolveTarget(token);callbacks=callbacks+1 end
      c:chooseBotCharacter(token,'Healer',retire);assert(callbacks==0 and not c.pending)
      c:chooseBotCharacter(token,'DrumOni',retire);assert(callbacks==1 and c.pending and count('choose')==1)
    ''',
    'bot_team_preserves_pawn_and_only_changes_selected_team': '''
      local c=make();local token=row(c).token
      local old=BOT.Pawn;assert(c:setBotTeam(token,2).team==2)
      assert(BPS.AssignedTeam==2 and BOT.Pawn==old and PS.AssignedTeam==1 and RPS.AssignedTeam==1)
      assert(count('team:')==1);assert(not c:setBotTeam(token,2).changed and count('team:')==1)
    ''',
    'bot_team_rejects_guest_human_active_cast_and_invalid_team': '''
      local c=make();local token=row(c).token
      failed(function()c:setBotTeam(token,0)end)
      failed(function()c:setBotTeam(c:snapshot().roster[1].token,2)end)
      ROLE='guest';failed(function()c:setBotTeam(token,2)end);ROLE='host'
      BPS.AbilitySystemComponent.ActivatableAbilities.Items=array({spec(1)})
      failed(function()c:setBotTeam(token,2)end);assert(count('team:')==0)
    ''',
    'individual_removal_waits_for_native_controller_lifespan_and_preserves_peers': '''
      local c=make();local token=row(c).token;local receipt=c:removeBot(token)
      assert(receipt.kind=='remove' and c:selectionStatus(receipt)=='pending')
      assert(CALLS[1]=='destroy-pawn:'..BPS.name and CALLS[2]=='lifespan:0.01')
      assert(count('blocked-controller-k2:')==0 and BOT.Pawn==nil and c.tokens[token])
      c:progress();assert(c:selectionStatus(receipt)=='pending' and #GS.PlayerArray==3)
      failed(function()c:removeBot(token)end);failed(function()c:fillEnergy()end)
      expireController(BOT);c:progress()
      assert(c:selectionStatus(receipt)=='ready' and c.tokens[token]==nil)
      assert(#c:snapshot().roster==2 and not PAWN.destroying and not RPAWN.destroying)
      failed(function()c:removeBot(token)end)
    ''',
    'removal_does_not_finish_until_playerstate_leaves_roster': '''
      local c=make();local token=row(c).token;local receipt=c:removeBot(token)
      expireController(BOT,true);c:progress()
      assert(c:selectionStatus(receipt)=='pending' and c.tokens[token])
      table.remove(GS.PlayerArray,3);c:progress();assert(c:selectionStatus(receipt)=='ready')
    ''',
    'removal_timeout_retains_token_and_rejects_more_mutations': '''
      local c=make();local token=row(c).token;local receipt=c:removeBot(token)
      TIME=106;c:progress();local status,result=c:selectionStatus(receipt)
      assert(status=='failed' and result.error:find('Bot removal timed out',1,true) and c.tokens[token])
      failed(function()c:fillEnergy()end);assert(count('lifespan:')==1)
    ''',
    'removal_never_destroys_a_new_pawn_acquired_by_the_controller': '''
      local c=make();local token=row(c).token;local receipt=c:removeBot(token)
      local replacement=pawnFor(BPS,BOT);c:progress()
      assert(c:selectionStatus(receipt)=='failed' and BOT.lifespan==0 and not replacement.destroying)
      assert(c.tokens[token] and count('destroy-pawn:')==1 and not PAWN.destroying)
    ''',
    'removal_rejected_native_timer_fails_without_claiming_cleanup': '''
      local c=make();local token=row(c).token;LIFESPAN_REJECT=true
      failed(function()c:removeBot(token)end)
      assert(c.failed and c.tokens[token] and #GS.PlayerArray==3 and not BOT.destroying)
    ''',
    'replacement_preflight_does_not_change_generation_or_touch_actors': '''
      local c=make();local token=row(c).token;local g=c.generation
      assert(c:validateBotRemoval(token));failed(function()c:validateBotRemoval('self')end)
      failed(function()c:validateBotRemoval('stale')end)
      ROLE='guest';failed(function()c:validateBotRemoval(token)end);ROLE='host'
      BPS.AbilitySystemComponent.ActivatableAbilities.Items=array({spec(1)})
      failed(function()c:validateBotRemoval(token)end)
      assert(not c.pending and c.generation==g and count('destroy-')==0 and count('lifespan:')==0)
    ''',
    'remove_rejects_human_guest_and_active_bot_cast_before_destroying': '''
      local c=make();local token=row(c).token
      failed(function()c:removeBot(c:snapshot().roster[1].token)end)
      ROLE='guest';failed(function()c:removeBot(token)end);ROLE='host'
      BPS.AbilitySystemComponent.ActivatableAbilities.Items=array({spec(1)})
      failed(function()c:removeBot(token)end);assert(count('destroy-')==0)
    ''',
    'spawn_uses_requested_character_team_and_native_async_readiness': '''
      local c=make();SPAWN_NOT_READY=true
      local receipt=c:spawnBot('DrumOni',2,{x=100,y=-200,z=0})
      assert(count('spawn-bot')==1 and c:selectionStatus(receipt)=='pending')
      c:progress();assert(c:selectionStatus(receipt)=='pending')
      SPAWNED[3].ready=true;c:progress();local status,result=c:selectionStatus(receipt)
      assert(status=='ready' and result.ps.address==SPAWNED[2].id and result.team==2)
      assert(#c:snapshot().roster==4 and c:snapshot().roster[4].isBot)
    ''',
    'spawn_is_serial_and_guest_refused_without_rpc': '''
      local c=make();ROLE='guest';failed(function()c:spawnBot('DrumOni',1,{x=0,y=0,z=0})end)
      ROLE='host';c:spawnBot('DrumOni',1,{x=0,y=0,z=0})
      failed(function()c:spawnBot('Healer',2,{x=0,y=0,z=0})end)
      assert(count('spawn-bot')==1)
    ''',
    'spawn_capacity_matches_six_bot_map_restore_limit': '''
      local c=make()
      for i=1,5 do local _,ps=player(true,false);table.insert(GS.PlayerArray,ps)end
      failed(function()c:spawnBot('DrumOni',1,{x=0,y=0,z=0})end);assert(count('spawn-bot')==0)
    ''',
    'spawn_never_adopts_an_unrelated_new_player_or_multiple_additions': '''
      local c=make();ON_BOT_SPAWN=function()local _,ps=player(false,true);table.insert(GS.PlayerArray,ps)end
      local receipt=c:spawnBot('DrumOni',2,{x=0,y=0,z=0});c:progress()
      assert(c:selectionStatus(receipt)=='failed' and count('spawn-bot')==1)
    ''',
    'spawned_bot_token_resolves_only_the_completed_bot_even_with_dead_sibling': '''
      local c=make();local old=row(c).token;BPAWN.dead=true
      local receipt=c:spawnBot('DrumOni',2,{x=0,y=0,z=0});c:progress()
      local token=c:spawnedBotToken(receipt);assert(token~=old)
      local _,_,_,_,ps,controller,pawn=c:resolveTarget(token)
      assert(ps==SPAWNED[2] and pawn==SPAWNED[3] and controller==SPAWNED[1])
    ''',
    'shipping_practice_raw_100_is_displayed_zero_with_bounds_zero_to_ten': "PS.Level=100;local c=make();local r=row(c,1);assert(r.level==0 and r.minLevel==0 and r.maxLevel==10 and r.rawProgression==100 and #CALLS==0)",
    'shipping_starting_points_are_not_a_level_minimum': "PS.Level=100;local c=make();local result=c:setLevel('self',0);assert(result.changed and result.level==0 and result.rawProgression==0 and PS.Level==0 and CALLS[1]=='set:'..PS.name..':0')",
    'all_displayed_levels_use_exact_shipping_milestone_boundaries': "PS.Level=100;local c=make();for desired=0,10 do local result=c:setLevel('self',desired);assert(PS.Level==desired*350 and result.level==desired and result.rawProgression==desired*350 and row(c,1).level==desired)end;assert(count('set:')==11)",
    'level_conversion_uses_native_milestone_not_hardcoded_350': "PS.LevelMilestone=200;PS.LevelCap=2050;PS.Level=199;local c=make();assert(row(c,1).level==0 and row(c,1).maxLevel==10);c:setLevel('self',10);assert(PS.Level==2000);failed(function()c:setLevel('self',11)end)",
    'choosing_current_displayed_level_resets_partial_progress_to_boundary': "PS.Level=375;local c=make();local result=c:setLevel('self',1);assert(result.changed and result.level==1 and PS.Level==350)",
    'raw_progression_restore_preserves_partial_human_points': "local c=make();local result=c:restoreProgression(PS,375);assert(result.changed and result.level==1 and result.rawProgression==375 and PS.Level==375);assert(not c:restoreProgression(PS,375).changed and count('set:')==1)",
    'raw_progression_restore_preserves_partial_bot_points_below_starting': "local c=make();local result=c:restoreProgression(BPS,100);assert(result.level==0 and result.rawProgression==100 and BPS.Level==100 and count('rep:1750:100')==1)",
    'raw_progression_restore_rejects_stale_roster_and_out_of_cap': "local c=make();failed(function()c:restoreProgression(PS,3501)end);failed(function()c:restoreProgression(PS,-1)end);failed(function()c:restoreProgression(PS,100.5)end);GS.PlayerArray=array({PS,RPS});failed(function()c:restoreProgression(BPS,100)end);assert(#CALLS==0)",
    'raw_nonmilestone_cap_restores_exactly_and_display_cap_is_floor': "PS.LevelCap=3599;local c=make();local r=c:restoreProgression(PS,3599);assert(r.level==10 and PS.Level==3599 and row(c,1).maxLevel==10)",
    'invalid_milestone_and_raw_storage_reject_snapshot_without_mutation': "local c=make();for _,bad in ipairs({0,-1,0.5,math.huge})do PS.LevelMilestone=bad;failed(function()c:snapshot()end)end;PS.LevelMilestone=350;PS.Level=3501;failed(function()c:snapshot()end);assert(#CALLS==0)",
    'bot_replacement_preserves_partial_raw_points_and_reports_displayed_level': "BPS.Level=375;local c=make();local r=c:chooseBotCharacter(row(c).token,'DrumOni');assert(r.level==1 and r.rawProgression==375);freshBot();BPS.Level=100;c:progress();local status,result=c:selectionStatus(r);assert(status=='ready' and result.level==1 and result.rawProgression==375 and BPS.Level==375 and count('increment:')==0 and count('rep:100:375')==1)",
    'bot_zero_to_one_bypasses_native_starting_level_clamp': "BPS.Level=0;BPS.BuffManagerComponent.ActiveTrainings=array({buff(BPS,'training')});local c=make();local r=c:setLevel(row(c).token,1);assert(r.level==1 and BPS.Level==350 and table.concat(CALLS,',')=='training:0:350:false,net:350,rep:0:350')",
    'bot_raw_100_to_375_uses_owned_callbacks_without_earned_increment': "BPS.Level=100;BPS.BuffManagerComponent.ActiveRuntimeSmartBuffs=array({buff(BPS,'runtime')});local c=make();local r=c:restoreProgression(BPS,375);assert(r.level==1 and r.rawProgression==375 and table.concat(CALLS,',')=='runtime:100:375:false,net:375,rep:100:375')",
    'native_increment_model_clamps_positive_points_to_starting': "BPS.Level=100;BPS:IncrementCharacterLevel(1);assert(BPS.Level==600);BPS:IncrementCharacterLevel(2);assert(BPS.Level==602)",
    'bot_at_starting_boundary_retains_native_increment': "BPS.Level=100;local c=make();c:restoreProgression(BPS,600);assert(BPS.Level==600 and count('increment:500')==1 and count('rep:')==0)",
    'bot_can_lower_to_displayed_zero_using_native_raw_callbacks': "BPS.BuffManagerComponent.ActiveTrainings=array({buff(BPS,'training')});local c=make();local r=c:setLevel(row(c).token,0);assert(r.level==0 and BPS.Level==0 and table.concat(CALLS,',')=='training:1750:0:false,net:0,rep:1750:0')",
    'roster_scalar_identity_and_dynamic_bounds': "local c=make();local s=c:snapshot();assert(#s.roster==3 and s.roster[3].isBot and s.roster[1].isLocal);assert(s.roster[1].characterId=='Healer' and s.roster[3].minLevel==0 and s.roster[3].maxLevel==10 and s.canManageShared)",
    'human_raise_and_lower_use_admitted_pc_rpc': "local c=make();c:setLevel('self',8);c:setLevel('self',2);assert(PS.Level==700 and count('set:')==2 and count('increment:')==0 and count('rep:')==0)",
    'dynamic_zero_minimum_and_new_maximum': "PS.StartingLevel=0;PS.LevelCap=5250;local c=make();c:setLevel('self',0);c:setLevel('self',15);assert(PS.Level==5250)",
    'malformed_level_rejected_without_native_call': "local c=make();for _,v in ipairs({-1,11,1.5,math.huge,'5'})do failed(function()c:setLevel('self',v)end)end;failed(function()c:setLevel('self',0/0)end);assert(#CALLS==0)",
    'same_level_is_inert': "local c=make();assert(not c:setLevel('self',5).changed and #CALLS==0)",
    'invalid_native_milestone_divisor_rejected': "PS.LevelMilestone=0;local c=make();failed(function()c:setLevel('self',7)end);assert(#CALLS==0)",
    'guest_ui_only_own_row_editable': "ROLE='guest';WORLD.NetDriver.ServerConnection=object('server','NetConnection');PC.authority=false;GS.authority=false;local c=make();local s=c:snapshot();assert(s.roster[1].canEdit and not s.roster[2].canEdit and not s.roster[3].canEdit and not s.canManageShared);failed(function()c:setLevel('self',7)end);assert(#CALLS==0)",
    'guest_remote_controller_not_replicated_keeps_roster_display': "ROLE='guest';WORLD.NetDriver.ServerConnection=object('server','NetConnection');PC.authority=false;GS.authority=false;function RPS:GetOwner()return nil end;function BPS:GetOwner()return nil end;local c=make();local s=c:snapshot();assert(#s.roster==3 and s.roster[1].canEdit and not s.roster[2].canEdit and not s.roster[3].canEdit and s.roster[2].characterId=='Healer')",
    'guest_local_backlink_is_required_for_editability': "ROLE='guest';WORLD.NetDriver.ServerConnection=object('server','NetConnection');PC.authority=false;GS.authority=false;PAWN.PlayerState=RPS;local c=make();assert(not c:snapshot().roster[1].canEdit)",
    'generated_map_catalog_extends_admission': "WORLD.name='GameMapClarionCorp';local c=make();assert(c:snapshot().canManageShared)",
    'unknown_map_is_not_admitted': "WORLD.name='GameMapNotCatalogued';failed(make)",
    'remote_request_is_resolved_from_owned_pc': "local c=make();c:setLevel('self',7,REMOTE);assert(RPS.Level==2450 and PS.Level==1750 and BPS.Level==1750)",
    'guest_cannot_supply_other_target_token': "local c=make();local t=row(c).token;failed(function()c:setLevel(t,7,REMOTE)end);assert(#CALLS==0)",
    'disconnected_remote_rejected': "local c=make();WORLD.NetDriver.ClientConnections=array({});failed(function()c:setLevel('self',7,REMOTE)end);assert(#CALLS==0)",
    'remote_connection_owner_mismatch_rejected': "local c=make();REMOTE.Player=PC.Player;failed(function()c:setLevel('self',7,REMOTE)end);assert(#CALLS==0)",
    'stable_token_survives_pawn_replacement': "local c=make();local t=row(c).token;freshBot();assert(row(c).token==t);c:setLevel(t,6);assert(BPS.Level==2100)",
    'new_adapter_never_reuses_old_row_token': "local c=make();local t=row(c).token;c:stop();local newer=make();assert(row(newer).token~=t);failed(function()newer:setLevel(t,8)end);assert(#CALLS==0)",
    'stale_controller_token_rejected': "local c=make();local t=row(c).token;BOT.id=BOT.id+999;failed(function()c:setLevel(t,7)end);assert(#CALLS==0)",
    'target_roster_departure_rejected': "local c=make();local t=row(c).token;GS.PlayerArray=array({PS,RPS});failed(function()c:setLevel(t,7)end);assert(#CALLS==0)",
    'pawn_ownership_mismatch_rejected': "local c=make();BPAWN.PlayerState=PS;local t=row(c).token;failed(function()c:setLevel(t,7)end);assert(#CALLS==0)",
    'dead_target_not_editable': "local c=make();BPAWN.dead=true;local r=row(c);assert(not r.canEdit);failed(function()c:setLevel(r.token,7)end);assert(#CALLS==0)",
    'world_transition_rejects_cached_session': "local c=make();WORLD.id=WORLD.id+10;failed(function()c:setLevel('self',7)end);assert(#CALLS==0)",
    'context_revision_transition_rejected': "local c=make();REVISION=2;failed(function()c:setLevel('self',7)end);assert(#CALLS==0)",
    'bot_raise_uses_native_positive_increment': "local c=make();c:setLevel(row(c).token,8);assert(BPS.Level==2800 and count('increment:1050')==1)",
    'bot_lower_dispatches_owned_buffs_before_write_once': "local a=buff(BPS,'training');local b=buff(BPS,'runtime');BPS.BuffManagerComponent.ActiveTrainings=array({a});BPS.BuffManagerComponent.ActiveRuntimeSmartBuffs=array({b});local c=make();c:setLevel(row(c).token,2);assert(table.concat(CALLS,',')=='training:1750:700:false,runtime:1750:700:false,net:700,rep:1750:700' and BPS.Level==700)",
    'bot_lower_rejects_foreign_buff_before_any_change': "local b=buff(BPS,'foreign');b.owner=PS;BPS.BuffManagerComponent.ActiveTrainings=array({b});local c=make();failed(function()c:setLevel(row(c).token,2)end);assert(BPS.Level==1750 and #CALLS==0)",
    'bot_lower_detects_reentrant_target_departure': "BPS.BuffManagerComponent.ActiveTrainings=array({buff(BPS,'training')});ON_BUFF=function()GS.PlayerArray=array({PS,RPS})end;local c=make();failed(function()c:setLevel(row(c).token,2)end);assert(BPS.Level==1750 and count('net:')==0)",
    'restore_level_requires_current_roster': "local c=make();c:restoreLevel(BPS,9);assert(BPS.Level==3150);GS.PlayerArray=array({PS,RPS});failed(function()c:restoreLevel(BPS,4)end)",
    'native_level_readback_is_required': "local c=make();ON_LEVEL=function()PS.Level=1400 end;failed(function()c:setLevel('self',7)end)",
    'native_level_callback_owner_change_is_detected': "local c=make();ON_LEVEL=function()pawnFor(PS,PC)end;failed(function()c:setLevel('self',7)end)",
    'overtime_reversible_native_path_and_noop': r'''
      local c=make();local rock=GS.CurrentRock
      assert(c:setOvertime(true).changed and c:snapshot().overtime)
      assert(PS.suddenDeath==1 and RPS.suddenDeath==1 and BPS.suddenDeath==1,'Overtime flag changed without its match effect')
      for i=1,20 do c:syncOvertime();assert(not c:setOvertime(true).changed)end
      for _,ps in ipairs(GS.PlayerArray)do
       assert(ps.suddenDeath==1 and ps.AttributeSet.RockKnockbackAmp.CurrentValue==ps.otherAmp+0.2)
      end
      c:setOvertime(false);c:syncOvertime()
      for _,ps in ipairs(GS.PlayerArray)do
       assert(ps.suddenDeath==0 and ps.AttributeSet.RockKnockbackAmp.CurrentValue==ps.otherAmp)
      end
      assert(GS.CurrentRock==rock and not c:snapshot().overtime)
      assert(table.concat(CALLS,',')=='overtime:1,apply:2:1,overtime:0,remove:2:-1')
    ''',
    'overtime_native_handler_already_applied': r'''
      ON_OVERTIME=function()
       for _,ps in ipairs(GS.PlayerArray)do ps.externalSource=true;stacks(ps,GS.CurrentMatchIntensity)end
      end
      local c=make();c:setOvertime(true);c:setOvertime(false)
      assert(table.concat(CALLS,',')=='overtime:1,overtime:0')
    ''',
    'overtime_new_bot_reconciles_once_and_never_stacks': r'''
      local c=make();c:setOvertime(true)
      c:spawnBot('DrumOni',1,{x=100,y=0,z=0})
      assert(c:progress() and c.overtimeDirty and SPAWNED[2].suddenDeath==0)
      c:syncOvertime();assert(not c.overtimeDirty)
      for _,ps in ipairs(GS.PlayerArray)do assert(ps.suddenDeath==1)end
      assert(count('apply:')==2 and count('remove:')==1 and count('overtime:')==1)
    ''',
    'overtime_replaced_pawn_refresh_is_deferred_and_scoped': r'''
      local c=make();c:snapshot();c:setOvertime(true)
      local nextPawn=pawnFor(RPS,REMOTE);stacks(RPS,0)
      assert(c:observe(nextPawn,'/Script/Prometheus.PMCharacter:OnAbilitiesInitialized'))
      assert(c.overtimeDirty and count('apply:')==1 and RPS.suddenDeath==0)
      c:syncOvertime();assert(RPS.suddenDeath==1 and not c.overtimeDirty)
      c:observe(RPS,'/Script/Prometheus.PMPlayerState:OnRep_ChosenCharacterData')
      assert(c.overtimeDirty);c:syncOvertime();assert(count('apply:')==2)
      c:observe(nextPawn,'/Script/Prometheus.PMCharacter:Respawn_Multicast')
      assert(c.overtimeDirty);c:syncOvertime();assert(count('apply:')==2)
      local other=object('other','PMCharacter');other.world=object('OtherWorld','World')
      assert(not c:observe(other,'/Script/Prometheus.PMCharacter:OnAbilitiesInitialized') and not c.overtimeDirty)
      c:setOvertime(false)
      c:observe(nextPawn,'/Script/Prometheus.PMCharacter:OnAbilitiesInitialized');assert(not c.overtimeDirty)
    ''',
    'overtime_skips_spectators_and_normalizes_extra_stacks': r'''
      local c=make();RPS.bOnlySpectator=true;RPS.AbilitySystemComponent=nil
      c:setOvertime(true);stacks(BPS,2);c:syncOvertime()
      assert(PS.suddenDeath==1 and BPS.suddenDeath==1 and RPS.suddenDeath==0)
      assert(count('apply:')==2 and count('remove:')==1)
    ''',
    'overtime_refuses_missing_effect_or_mismatched_owner_before_mutation': r'''
      local c=make();SUDDEN_DEATH.valid=false;c:syncOvertime();c:setOvertime(false)
      failed(function()c:setOvertime(true)end);SUDDEN_DEATH.valid=true
      BPS.AbilitySystemComponent.OwnerActor=PS;failed(function()c:setOvertime(true)end)
      assert(#CALLS==0 and not c:snapshot().overtime)
    ''',
    'overtime_partial_activation_rolls_back': r'''
      local c=make();SKIP_EFFECT=BPS;failed(function()c:setOvertime(true)end)
      assert(count('apply:')==1 and count('remove:')==1)
      assert(not c:snapshot().overtime and GM.CurrentMatchIntensity==0)
      for _,ps in ipairs(GS.PlayerArray)do assert(ps.suddenDeath==0)end
      SKIP_EFFECT=nil;c:setOvertime(true);assert(BPS.suddenDeath==1)
    ''',
    'overtime_rejected_removal_preserves_on_without_reapplying': r'''
      local c=make();c:setOvertime(true);BLOCK_REMOVAL=true
      failed(function()c:setOvertime(false)end)
      assert(c:snapshot().overtime and GM.CurrentMatchIntensity==1 and count('apply:')==1)
      BLOCK_REMOVAL=false;c:setOvertime(false);assert(BPS.suddenDeath==0)
    ''',
    'overtime_detects_handoff_before_effect': r'''
      local c=make();ON_OVERTIME=function()REVISION=2 end
      failed(function()c:setOvertime(true)end);assert(table.concat(CALLS,',')=='overtime:1')
    ''',
    'overtime_host_only_including_resync': r'''
      ROLE='guest';PC.authority=false;GS.authority=false;WORLD.NetDriver.ServerConnection=object('server','NetConnection')
      local c=make();failed(function()c:setOvertime(true)end)
      GS.CurrentMatchIntensity=1;failed(function()c:syncOvertime()end);assert(#CALLS==0)
    ''',
    'overtime_requires_boolean': "local c=make();failed(function()c:setOvertime(1)end);assert(#CALLS==0)",
    'overtime_rejects_divergent_native_state': "local c=make();GM.CurrentMatchIntensity=1;failed(function()c:setOvertime(true)end);assert(#CALLS==0)",
    'overtime_postcall_state_required': "local c=make();ON_OVERTIME=function()GS.CurrentMatchIntensity=0 end;failed(function()c:setOvertime(true)end)",
    'self_native_cooldown_and_energy_actions': "local c=make();c:resetCooldowns();c:fillEnergy();assert(table.concat(CALLS,',')=='cooldowns:'..PS.name..',energy:'..PS.name..':1')",
    'remote_self_actions_never_use_host_ps': "local c=make();c:resetCooldowns(REMOTE);c:fillEnergy(REMOTE);assert(table.concat(CALLS,',')=='cooldowns:'..RPS.name..',energy:'..RPS.name..':1')",
    'fill_energy_requires_native_attribute_readback': "local c=make();ON_ENERGY=function()PS.AttributeSet.Energy.CurrentValue=50 end;failed(function()c:fillEnergy()end)",
    'core_respawn_calls_single_native_spawn': "local c=make();local old=GS.CurrentRock;assert(c:respawnCore().applied);assert(GS.CurrentRock~=old and GS.CurrentRock==GM.CurrentRock and table.concat(CALLS,',')=='spawn')",
    'core_respawn_requires_native_readback': "local c=make();local old=GS.CurrentRock;ON_SPAWN=function()GS.CurrentRock=old end;failed(function()c:respawnCore()end)",
    'bot_character_request_is_pending_until_new_ready_pawn': "local c=make();local t=row(c).token;local r=c:chooseBotCharacter(t,'DrumOni');assert(c:selectionStatus(r)=='pending');c:progress();assert(c:selectionStatus(r)=='pending');local p=freshBot();p.ready=false;c:progress();assert(c:selectionStatus(r)=='pending');p.ready=true;c:progress();local status,result=c:selectionStatus(r);assert(status=='ready' and result.pawn.address==p.id and row(c).token==t and row(c).characterId=='DrumOni')",
    'bot_character_synchronous_native_completion_still_checked': "ON_CHOOSE=function()freshBot()end;local c=make();local r=c:chooseBotCharacter(row(c).token,'DrumOni');assert(c:selectionStatus(r)=='pending');c:progress();assert(c:selectionStatus(r)=='ready')",
    'bot_character_preserves_level_after_native_reset': "local c=make();local r=c:chooseBotCharacter(row(c).token,'DrumOni');freshBot();BPS.Level=350;c:progress();assert(c:selectionStatus(r)=='ready' and BPS.Level==1750 and count('increment:1400')==1)",
    'same_character_is_ready_without_respawn': "local c=make();local r=c:chooseBotCharacter(row(c).token,'Healer');assert(c:selectionStatus(r)=='ready' and not r.changed and #CALLS==0)",
    'bot_character_rejects_human_target': "local c=make();failed(function()c:chooseBotCharacter(row(c,1).token,'DrumOni')end);assert(#CALLS==0)",
    'bot_character_rejects_unknown_catalog_id': "local c=make();failed(function()c:chooseBotCharacter(row(c).token,'not_a_character')end);assert(#CALLS==0)",
    'bot_character_rejects_mismatched_prepared_skin': "SKINS.DrumOni.CharacterId=word('Healer');local c=make();failed(function()c:chooseBotCharacter(row(c).token,'DrumOni')end);assert(#CALLS==0)",
    'bot_character_active_spec_cannot_be_cancelled': "BPS.AbilitySystemComponent.ActivatableAbilities.Items=array({spec(1)});local c=make();failed(function()c:chooseBotCharacter(row(c).token,'DrumOni')end);assert(#CALLS==0)",
    'bot_character_ending_instance_cannot_be_cancelled': "local s=spec();local i=object('ability','GameplayAbility');i.bIsActive=false;i.bIsAbilityEnding=true;s.ReplicatedInstances=array({i});BPS.AbilitySystemComponent.ActivatableAbilities.Items=array({s});local c=make();failed(function()c:chooseBotCharacter(row(c).token,'DrumOni')end);assert(#CALLS==0)",
    'bot_character_pending_removal_cannot_be_replaced': "local s=spec();s.PendingRemove=true;BPS.AbilitySystemComponent.ActivatableAbilities.Items=array({s});local c=make();failed(function()c:chooseBotCharacter(row(c).token,'DrumOni')end);assert(#CALLS==0)",
    'pending_bot_serializes_other_actions': "local c=make();local r=c:chooseBotCharacter(row(c).token,'DrumOni');failed(function()c:setLevel('self',8)end);failed(function()c:setOvertime(true)end);assert(count('choose')==1 and #CALLS==1)",
    'pending_chosen_id_is_not_ui_ready_before_replacement': "local c=make();c:chooseBotCharacter(row(c).token,'DrumOni');local r=row(c);assert(r.characterId=='DrumOni' and r.ready==false and r.canEdit==false)",
    'bot_character_superseded_request_fails_closed': "local c=make();local r=c:chooseBotCharacter(row(c).token,'DrumOni');BPS.ChosenCharacterData=CHARACTERS.Healer;c:progress();assert(c:selectionStatus(r)=='failed' and c.pending==nil);failed(function()c:setLevel('self',8)end)",
    'bot_character_timeout_is_not_success': "local c=make();local r=c:chooseBotCharacter(row(c).token,'DrumOni');TIME=116;c:progress();assert(c:selectionStatus(r)=='failed' and BPS.Level==1750)",
    'bot_character_team_change_rejected': "local c=make();local r=c:chooseBotCharacter(row(c).token,'DrumOni');freshBot();BPS.AssignedTeam=2;c:progress();assert(c:selectionStatus(r)=='failed')",
    'bot_character_wrong_pawn_skin_rejected': "local c=make();local r=c:chooseBotCharacter(row(c).token,'DrumOni');freshBot().skin=SKINS.Healer;c:progress();assert(c:selectionStatus(r)=='failed')",
    'bot_character_roster_departure_fails_receipt': "local c=make();local r=c:chooseBotCharacter(row(c).token,'DrumOni');GS.PlayerArray=array({PS,RPS});c:progress();assert(c:selectionStatus(r)=='failed')",
    'bot_character_world_change_never_touches_new_world': "local c=make();local r=c:chooseBotCharacter(row(c).token,'DrumOni');WORLD.id=WORLD.id+999;c:progress();assert(c:selectionStatus(r)=='failed' and #CALLS==1)",
    'bot_character_foreign_receipt_rejected': "local c=make();local r=c:chooseBotCharacter(row(c).token,'DrumOni');r.id=r.id+1;assert(c:selectionStatus(r)=='failed')",
    'stop_fails_pending_receipt_without_cancelling_native': "local c=make();local r=c:chooseBotCharacter(row(c).token,'DrumOni');c:stop();assert(c:selectionStatus(r)=='failed');assert(not c:progress());failed(function()c:setLevel('self',8)end);assert(#CALLS==1)",
    'event_invalidates_only_scoped_actors': "local c=make();c:snapshot();assert(c:observe(BPS) and c.generation==1);assert(not c:observe(object('unrelated','Actor')) and c.generation==1);assert(c:observe(GS) and c.generation==2)",
    'new_bot_initialization_invalidates_roster_without_previous_token': "local c=make();c:snapshot();local pc,ps,p=player(true,false);table.insert(GS.PlayerArray,ps);assert(c:observe(p) and c.generation==1);assert(#c:snapshot().roster==4)",
    'departing_cached_pawn_invalidates_after_backlinks_cleared': "local c=make();c:snapshot();BPAWN.PlayerState=nil;BPAWN.destroying=true;assert(c:observe(BPAWN) and c.generation==1)",
    'foreign_world_initialization_does_not_invalidate': "local c=make();local pc,ps,p=player(true,false);p.world=object('otherworld','World');assert(not c:observe(p) and c.generation==0)",
    'idle_progress_does_no_context_work': "local c=make();WORLD.valid=false;assert(not c:progress())",
    'direct_userdata_roster_get_member_throws_but_snapshot_and_level_work': "GS.PlayerArray=array({DIRECT_USERDATA(PS),DIRECT_USERDATA(RPS),DIRECT_USERDATA(BPS)});assert(type(GS.PlayerArray[1])=='userdata');local c=make();assert(#c:snapshot().roster==3);c:setLevel('self',8);assert(PS.Level==2800)",
    'reference_userdata_roster_still_unwraps': "GS.PlayerArray=array({REFERENCE_USERDATA(PS),REFERENCE_USERDATA(RPS),REFERENCE_USERDATA(BPS)});local c=make();assert(#c:snapshot().roster==3);c:setLevel('self',8);assert(PS.Level==2800)",
    'direct_userdata_guest_connection_preserves_owner_validation': "WORLD.NetDriver.ClientConnections=array({DIRECT_USERDATA(REMOTE.Player)});local c=make();c:setLevel('self',7,REMOTE);assert(RPS.Level==2450 and PS.Level==1750)",
    'direct_userdata_owned_buff_retains_prewrite_callback': "BPS.BuffManagerComponent.ActiveTrainings=array({DIRECT_USERDATA(buff(BPS,'raw'))});local c=make();c:setLevel(row(c).token,2);assert(BPS.Level==700 and count('raw:')==1)",
    'direct_userdata_spec_and_instance_with_reference_bools_are_admitted_only_inactive': "local s=spec();local i=object('ability','GameplayAbility');i.bIsActive=REFERENCE_USERDATA(false);i.bIsAbilityEnding=REFERENCE_USERDATA(false);s.ReplicatedInstances=array({DIRECT_USERDATA(i)});BPS.AbilitySystemComponent.ActivatableAbilities.Items=array({DIRECT_USERDATA(s)});local c=make();c:chooseBotCharacter(row(c).token,'DrumOni');assert(count('choose')==1)",
    'wrapped_active_bool_does_not_bypass_native_cast_guard': "local s=spec();local i=object('ability','GameplayAbility');i.bIsActive=REFERENCE_USERDATA(true);i.bIsAbilityEnding=REFERENCE_USERDATA(false);s.ReplicatedInstances=array({DIRECT_USERDATA(i)});BPS.AbilitySystemComponent.ActivatableAbilities.Items=array({DIRECT_USERDATA(s)});local c=make();failed(function()c:chooseBotCharacter(row(c).token,'DrumOni')end);assert(count('choose')==0)",
}

class DirectUserdata:
    """Real Lua userdata forwarding members; fabricated get raises like UE4SS UObject."""
    def __init__(self, value):
        object.__setattr__(self, '_value', value)
        object.__setattr__(self, '_members', dict(value.items()))

    def __getattr__(self, name):
        if name.startswith('__'):
            raise AttributeError(name)
        value = self._members.get(name)
        if lua_type(value) == 'function':
            def invoke(*args):
                if args and args[0] is self:
                    args = args[1:]
                return value(self._value, *args)
            return invoke
        return value

    def get(self):
        raise RuntimeError('Tried calling a member function but UObject nullptr')

class ReferenceUserdata:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

results = []
for name, body in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().DIRECT_USERDATA = DirectUserdata
    lua.globals().REFERENCE_USERDATA = ReferenceUserdata
    try:
        lua.execute(SETUP)
        lua.globals().MODULE = lua.execute(SOURCE)
        lua.execute(body)
        results.append({'name': name, 'passed': True})
    except Exception as exc:
        results.append({'name': name, 'passed': False, 'error': str(exc)})
receipt = {'source': str(PATH.relative_to(ROOT)), 'sha256': hashlib.sha256(PATH.read_bytes()).hexdigest(),
           'passed': sum(r['passed'] for r in results), 'total': len(results), 'cases': results}
print(json.dumps(receipt, indent=2))
raise SystemExit(0 if receipt['passed'] == receipt['total'] else 1)
