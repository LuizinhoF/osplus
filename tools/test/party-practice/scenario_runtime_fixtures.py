"""Actual native adapter against a bounded fake reflected Practice world.

These are ownership/order/failure tests, not proof of in-game replication.
"""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
DOMAIN = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_scenario.lua'
PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_scenario_runtime.lua'
SETUP = r'''
NEXT=0;CALLS={};ROLE='host';REV=3;PARTY='host';STOPPED=0;RULE_ARMS={};OBJECTS={};PREDICTED={};RULES={};RULE_COPIES={};MANUAL_STARTS=0
function object(name)
 NEXT=NEXT+1;local o={id=NEXT,name=name,alive=true};OBJECTS[name]=o
 function o:GetAddress()return self.id end
 function o:GetFullName()return 'Object '..self.name end
 function o:GetClass()return object('Class_'..self.name)end
 function o:IsActorBeingDestroyed()return not self.alive end
 function o:GetLevel()return LEVEL end
 function o:HasAuthority()return true end
 function o:GetFName()return {ToString=function()return self.name end}end
 function o:ForceNetUpdate()end
 return o
end
function array(t)t=t or {};function t:GetArrayNum()return #self end;return t end
function valid(o)return type(o)=='table'and o.alive==true end
function StaticFindObject(name)return OBJECTS[name]end
function FindAllOf(name)assert(name=='PMPredictedActor');return PREDICTED end
function cl(name)local c=object(name);return c end
function asset(name)return object(name)end
function vec(x,y,z)return {X=x,Y=y,Z=z}end
function rot(y)return {Pitch=0,Yaw=y,Roll=0}end
WORLD=object('arena');LEVEL=object('level');LEVEL.OwningWorld=WORLD
PC=object('pc');GM=object('gm');GS=object('gs');DRIVER=object('driver');WORLD.NetDriver=DRIVER
DRIVER.ClientConnections=array();GS.CurrentMatchPhase=5;GS.CurrentMatchIntensity=0;GM.CurrentMatchIntensity=0
GM.bCoolDownsDisabled=false;GS.bCoolDownsDisabled=false;GS.CurrentTerrainData=asset('terrain')
function PC:IsLocalController()return true end
function PC:IsInPracticeGameMode()return true end
function GM:GetClass()return cl('GameMode_Practice_C')end
function GS:GetClass()return cl('GameState_Tutorial_C')end
function enableHealing()
 HEALS={};KISMET=object('Kismet')
 local character=object('/Script/Prometheus.PMCharacter')
 local default=object('/Script/Prometheus.Default__PMCharacter')
 function default:GetClass()return character end
 function default:IsA(type)return type==character end
 local interface=object('/Script/Prometheus.CanBeKnockedBack')
 local implements=object('/Script/Engine.KismetSystemLibrary:DoesImplementInterface')
 setmetatable(implements,{__call=function(_,k,p,i)
  assert(k==KISMET and p:IsA(character) and i==interface)
  if p==default then return not NO_BASE_INTERFACE end
  return not REJECT_INTERFACE
 end})
 local fn=object('/Script/Prometheus.CanBeKnockedBack:ApplyHeal')
 setmetatable(fn,{__call=function(_,pawn,amount)
  local ps=pawn.PlayerState
  assert(PAUSED and valid(pawn) and pawn:IsA(character) and pawn==ps:GetPawn())
  assert(amount>0 and ps.AttributeSet.Damage.CurrentValue==amount)
  HEALS[#HEALS+1]=ps.token
  if THROW_HEAL then error('unsupported receiver')end
  if not REJECT_HEAL then ps.AttributeSet.Damage.CurrentValue=0 end
  if ON_HEAL then ON_HEAL(ps)end
 end})
end
function makeParticipant(token,bot,x,playerController)
 local ps=object(token..'_ps');local pawn=object(token..'_pawn');local controller=bot and object(token..'_ai')or playerController or PC
 ps.token=token;ps.bot=bot;ps.owner=controller;ps.pawn=pawn;controller.PlayerState=ps;controller.Player=object(token..'_player')
 function controller:K2_GetPawn()return ps.pawn end
 function ps:GetOwner()return self.owner end
 function ps:GetPawn()return self.pawn end
 function ps:IsABot()return self.bot end
 function pawn:IsA(class)return valid(class) and class==OBJECTS['/Script/Prometheus.PMCharacter']end
 function ps:IsStaggered()return self.staggered==true end
 function ps:ForceClearStaggeredState()assert(PAUSED and self:IsStaggered());self.staggered=false end
 function ps:GetCharacterLevel()return self.progression end
 function ps:GetMaxCharacterLevel()return self.levelCap end
 ps.levelCap=1000;ps.LevelMilestone=100
 ps.progression=400;ps.AssignedTeam=bot and 2 or 1;ps.ChosenCharacterData=asset(token..'_character')
 ps.EquippedTrainings=array();ps.PredictedActors=array();ps.DelayedProjectiles=array();ps.DelayedHitVolumes=array()
 ps.bUseTutorialGlobalEnergyOverride=false;ps.TutorialGlobalEnergyOverride=0
 ps.AttributeSet=object(token..'_attrs');ps.AttributeSet.Energy={CurrentValue=55};ps.AttributeSet.MaxEnergy={CurrentValue=100};ps.AttributeSet.Damage={CurrentValue=12}
 ps.AbilitySystemComponent=object(token..'_asc');ps.AbilitySystemComponent.OwnerActor=ps;ps.AbilitySystemComponent.AvatarActor=pawn
 ps.AbilitySystemComponent.ActivatableAbilities={Items=array()}
 -- The Practice RPC requires a PMPlayerControllerGame owner. A bot can
 -- receive a Lua call without ever entering the native reset implementation.
 function ps:PracticeModeClearAllCoolDowns_Server()
  CALLS[#CALLS+1]='cooldown:'..token;self.rpcCalls=(self.rpcCalls or 0)+1
  if not bot then self.cooldownsCleared=true end
 end
 ps.AbilityChargesInfos=array()
 ps.AbilitySystemComponent.tags={CoolDown=0,speed=1}
 function ps.AbilitySystemComponent:GetGameplayTagCount(tag)return self.tags[tag.TagName]end
 function ps:ClearCoolDownsForTag(tag)
  assert(bot and PAUSED and tag.TagName=='CoolDown' and CALLS[#CALLS]=='level:'..token)
  self.cooldownsCleared=true;self.resets=(self.resets or 0)+1
  if not self.rejectReset then self.AbilitySystemComponent.tags.CoolDown=0 end
  if ON_CLEAR then ON_CLEAR(self)end
 end
 function ps:AddEnergy(delta)CALLS[#CALLS+1]='energy:'..token;self.AttributeSet.Energy.CurrentValue=self.AttributeSet.Energy.CurrentValue+delta end
 pawn.PlayerState=ps;pawn.skin=asset(token..'_skin');pawn.location=vec(x,20,90);pawn.rotation=rot(30);pawn.dead=false
 function pawn:GetController()return controller end
 function pawn:IsFullyInitialized()return true end
 function pawn:IsDead()return self.dead end
 function pawn:IsBotControlled()return bot end
 function pawn:GetSkinData()return self.skin end
 function pawn:K2_GetActorLocation()return self.location end
 function pawn:K2_GetActorRotation()return self.rotation end
 function pawn:Respawn_Multicast(afterDeath)
  assert(afterDeath==false);CALLS[#CALLS+1]='respawn:'..token;self.dead=false
  self.location=vec(999,999,90);ps.AttributeSet.Damage.CurrentValue=0;ps.AttributeSet.Energy.CurrentValue=0
  if ON_RESPAWN then ON_RESPAWN(token)end
 end
 function pawn:K2_TeleportTo(p,r)
  CALLS[#CALLS+1]='place:'..token;if PLACE_FAIL==token then return false end
  self.location=p;self.rotation=r;return true
 end
 pawn.CharacterMovement=object(token..'_move');pawn.CharacterMovement.Velocity=vec(0,0,0)
 function pawn.CharacterMovement:GetOwner()return pawn end
 function pawn.CharacterMovement:StopMovementImmediately()self.Velocity=vec(0,0,0)end
 return ps
end
HOST=makeParticipant('self',false,10);BOT=makeParticipant('bot',true,500);GS.PlayerArray=array({HOST,BOT})
function newCore()
 local c=object('core'..NEXT);c.location=vec(0,0,102);c.rotation=rot(0);c.CurrentRockMode=0
 c.InvulnerabilityState={Type=0};c.ExternalMovementModifiers={};c.PreviousVelocity=vec(0,0,0)
 c.CharacterMovement=object('coremove'..NEXT);c.CharacterMovement.Velocity=vec(0,0,0)
 function c.CharacterMovement:GetOwner()return c end
 function c.CharacterMovement:StopMovementImmediately()self.Velocity=vec(0,0,0);if ON_CORE_STOP then ON_CORE_STOP()end end
 function c:K2_GetActorLocation()return self.location end
 function c:K2_GetActorRotation()return self.rotation end
 function c:RockTeleport(p,r)if CORE_PLACE_FAIL then return false end;self.location=p;self.rotation=r;return true end
 return c
end
CORE=newCore();GS.CurrentRock=CORE;GM.CurrentRock=CORE
function creation(owner)
 local a=object('creation'..NEXT);owner=owner or HOST
 function a:GetOwnerPlayerState()return owner end
 function a:GetInstigatorCharacter()return self.badInstigator and nil or owner.pawn end
 function a:DisableAndScheduleDestruction(seconds)
  assert(seconds==0.1);CALLS[#CALLS+1]='disable:'..self.name
  if not DISABLE_REJECT then self.bDisabledAndMarkedForDestruction=true end
  if ON_DISABLE then ON_DISABLE(self)end
 end
 PREDICTED[#PREDICTED+1]=a;return a
end
function PC:PracticeModeDestroyRock_Server()
 CALLS[#CALLS+1]='destroycore';if valid(GS.CurrentRock)then GS.CurrentRock.alive=false end;GS.CurrentRock=nil;GM.CurrentRock=nil
end
CONTROLS={}
function CONTROLS:snapshot()
 local rows={}for _,ps in ipairs(GS.PlayerArray)do rows[#rows+1]={token=ps.token,isBot=ps.bot,ready=not ps.pawn.dead}end;return {roster=rows}
end
function CONTROLS:resolveTarget(token)
 for _,ps in ipairs(GS.PlayerArray)do if ps.token==token then
  assert(not ps.pawn.dead,'ordinary controls exclude dead pawn')
  return WORLD,PC,GM,GS,ps,ps.owner,ps.pawn,ROLE,REV
 end end
 error('token expired')
end
function CONTROLS:respawnCore()
 CALLS[#CALLS+1]='spawncore';if valid(GS.CurrentRock)then GS.CurrentRock.alive=false end
 CORE=newCore();GS.CurrentRock=CORE;GM.CurrentRock=CORE
 for _,ps in ipairs(GS.PlayerArray)do ps.progression=ps.progression+100 end
end
function CONTROLS:setOvertime(v)GS.CurrentMatchIntensity=v and 1 or 0;GM.CurrentMatchIntensity=GS.CurrentMatchIntensity end
function CONTROLS:restoreProgression(ps,v)assert(not ps.pawn.dead);CALLS[#CALLS+1]='level:'..ps.token;ps.progression=v end
PAUSED=false;ARENA_CALLS={};ARENA_FAILURE=nil
package.preload.UEHelpers=function()return {FindOrAddFName=function(s)return s end,GetKismetSystemLibrary=function()return KISMET end,GetGameplayStatics=function()return {IsGamePaused=function()return PAUSED end}end}end
for _,kind in ipairs({'goals','hazards'})do
 package.preload['party_practice_scenario_'..kind]=function()return {keepsLive=function()return LIVE_HAZARDS end,new=function(dependencies)
  NATIVE_CONTEXT=dependencies.context
  NATIVE_INVOKE=dependencies.invoke
  NATIVE_ACTORS=dependencies.findAll
  return {capture=function(_,implicit)
    if kind=='goals' and MOVING_GATE then
      assert(implicit,'Wait for goals')
      return {version=1,phase=7,resetForRun=true,barriers={1,2,3,4},gates={1,2,3,4}}
    end
    if ON_CAPTURE then ON_CAPTURE(kind)end
    if REJECT_CAPTURE==kind then error('cannot save '..kind)end
    return {version=1,phase=7,keepsLive=kind=='hazards'and LIVE_HAZARDS}
   end,
   validate=function(_,s)assert(s and s.phase==7);return true end,
   restore=function()assert(PAUSED);ARENA_CALLS[#ARENA_CALLS+1]=kind..':restore';if ON_ARENA_RESTORE then ON_ARENA_RESTORE(kind)end;if ARENA_FAILURE==kind then error('arena rejected')end;return true end,
   start=function()assert(PAUSED);ARENA_CALLS[#ARENA_CALLS+1]=kind..':start';if ON_ARENA_START then ON_ARENA_START(kind)end;return true end,
   stop=function()ARENA_CALLS[#ARENA_CALLS+1]=kind..':stop';if ON_ARENA_STOP then ON_ARENA_STOP(kind)end;if ARENA_STOP_FAILURE==kind then error('arena release rejected')end;return true end}
 end}end
end
package.preload.party_practice_scenario_pause=function()return {new=function()
 return {acquire=function()PAUSED=true;ARENA_CALLS[#ARENA_CALLS+1]='pause';return true end,
  requireOwned=function()assert(PAUSED,'pause lost');return true end,
  release=function()PAUSED=false;ARENA_CALLS[#ARENA_CALLS+1]='release';return true end,
  stop=function()PAUSED=false;ARENA_CALLS[#ARENA_CALLS+1]='stop';return true end}
end}end
package.preload.party_practice_scenario=function()return DOMAIN end
local function copy(v)
 if type(v)~='table' then return v end
 local t={} for k,item in pairs(v)do t[k]=copy(item)end return t
end
function make()
 return MODULE.new({beforeRetry=BEFORE_RETRY,retryFrame=RETRY_FRAME,terrainReady=TERRAIN_READY,
 captureBot=CAPTURE_BOT,
 armRetryRules=ARM_RETRY,retryPhase=PHASE,context=function()
   if CONTEXT_CALLS then CONTEXT_CALLS=CONTEXT_CALLS+1 end
   return WORLD,PC,GM,GS,ROLE,REV
 end,controls=function()return CONTROLS end,
 setupPauseChanged=function(held)PAUSE_EVENTS=(PAUSE_EVENTS or '')..(held and '+' or '-')end,
 log=function(msg)if TRACE then TRACE[#TRACE+1]=msg end end,valid=valid,partyKey=function()return PARTY end,
 goalMarkers=function()return GOAL_MARKERS end,
 coreFloor=function(point) if BAD_FLOOR then return nil end return {x=point.x,y=point.y,z=0}end,
 validateRetryRules=function(specs,willServe)
  if INVALID_RULE then error('Bad sequence')end
  if ON_VALIDATE_RETRY then ON_VALIDATE_RETRY(specs,willServe)end
  return true
 end,
 captureRules=function(starting)
  if RECIPE_ERROR then error("Review this bot's sequence before starting: unsupported action")end
  if starting and INVALID_RULE then error('Bad sequence')end
  return RULES,starting and NEEDS_CORE
 end,
 stopRules=function()STOPPED=STOPPED+1 end,restoreRules=function(specs,arm)
  if ON_RULES then ON_RULES(arm)end
  RULES=copy(specs);RULE_ARMS[#RULE_ARMS+1]=arm;RULE_COPIES[#RULE_COPIES+1]=specs;return true,42
 end,
 startManualRules=function()assert(not PAUSED);MANUAL_STARTS=MANUAL_STARTS+1;return true end})
end
function removableBot(create)
 BOT.progression=478;BOT.EquippedTrainings=array({asset('alpha'),asset('beta')})
 local layout={characterId='Kai',team=2,level=4,point={x=500,y=20,z=0},yaw=30,awakenings={'alpha','beta'}}
 CAPTURE_BOT=function(row)assert(row.isBot and row.token=='bot');return layout end
 local c,pump=(create or make)();c:edit();c:start();c:edit()
 layout.point.x=900;layout.awakenings[1]='later'
 return c,pump
end
function removeBot(c)
 c:suspendEdit();GS.PlayerArray=array({HOST});c:participantRemoved('bot','Kai');c:edit()
end
function recreateBot()
 local ps=makeParticipant('fresh',true,-670)
 ps.ChosenCharacterData=asset('bot_character');ps.pawn.skin=asset('bot_skin')
 ps.pawn.rotation=rot(-120);ps.AttributeSet.Energy.CurrentValue=20
 ps.EquippedTrainings=array({asset('beta'),asset('alpha')})
 GS.PlayerArray[#GS.PlayerArray+1]=ps
 return ps
end
function staged(slow)
 local frame,time,cpu=1,0,0
 RETRY_FRAME=function(w)assert(w==WORLD);return frame,time end
 TERRAIN_READY=function(w,t)assert(w==WORLD and t==GS.CurrentTerrainData);return not LOADING end
 os.clock=function()if slow then cpu=cpu+.012 end;return cpu end
 local c=make()
 local function pump(dt)
  frame=frame+1;time=time+(dt or .033)
  return c:progressRetry()
 end
 return c,pump
end
function fail(fn,contains)local ok,err=pcall(fn);assert(not ok,'expected rejection');if contains then assert(tostring(err):find(contains,1,true),tostring(err))end end
'''
CASES = {
    'a_slow_respawn_yields_before_level_and_rechecks_the_pawn_next_frame': r'''
      local c,pump=staged()
      local cpu=0;os.clock=function()return cpu end
      ON_RESPAWN=function()cpu=cpu+.04 end
      c:save();c:retry();assert(not pump() and CALLS[#CALLS]=='respawn:self')
      local n=#CALLS;HOST.pawn=BOT.pawn
      fail(function()pump()end)
      assert(not PAUSED and #CALLS==n and MANUAL_STARTS==0 and #RULE_ARMS==0)
    ''',
    'slow_cooldown_clear_yields_before_energy_and_cannot_run_after_cancellation': r'''
      local c,pump=staged()
      local cpu=0;os.clock=function()return cpu end
      ON_CLEAR=function()cpu=cpu+.035 end
      c:save();c:retry();assert(not pump() and BOT.resets==1 and BOT.AttributeSet.Energy.CurrentValue==0)
      local n=#CALLS;c:stop('travel')
      assert(not pump() and not PAUSED and #CALLS==n and MANUAL_STARTS==0)
    ''',
    'manual_retry_prepares_disarmed_then_requires_a_new_ready_frame_to_launch_once': r'''
      RULES={{bot_token='bot',trigger_kind='manual'}}
      local armed=0;local phases={}
      PHASE=function(name)phases[name]=true end
      ARM_RETRY=function(specs,generation)
       assert(PAUSED and generation==42 and specs[1].bot_token=='bot' and MANUAL_STARTS==0)
       armed=armed+1;return true
      end
      local c,pump=staged();c:save()
      for i=1,5 do
       MANUAL_STARTS=0;c:retry();assert(not pump() and not pump() and not pump())
       assert(PAUSED and #RULE_ARMS==i and RULE_ARMS[i]==false and armed==i-1 and not c:progressRetry())
       LOADING=true;assert(not pump() and armed==i-1 and MANUAL_STARTS==0)
       LOADING=false;assert(not pump() and pump())
       assert(armed==i and MANUAL_STARTS==1 and not PAUSED and not pump() and #RULE_ARMS==i)
      end
      for _,name in ipairs({'core','goals','respawn','cooldowns','verify','prepare','arm','release','manual'})do assert(phases[name],name)end
    ''',
    'cancel_after_recipe_preparation_cannot_arm_or_launch': r'''
      RULES={{bot_token='bot',trigger_kind='manual'}}
      ARM_RETRY=function()error('unexpected arm')end
      local c,pump=staged();c:save();c:retry()
      assert(not pump() and not pump() and not pump() and #RULE_ARMS==1 and not RULE_ARMS[1])
      c:invalidate('roster changed');assert(not pump() and not PAUSED and MANUAL_STARTS==0)
    ''',
    'field_movement_during_recipe_preparation_prevents_release': r'''
      RULES={{bot_token='bot',trigger_kind='manual'}}
      ARM_RETRY=function()error('unexpected arm')end
      local c,pump=staged();c:save();c:retry()
      assert(not pump() and not pump() and not pump())
      BOT.pawn.location.X=555
      fail(function()pump()end,'moved after Retry')
      assert(not PAUSED and MANUAL_STARTS==0 and not RULE_ARMS[1])
    ''',
    'automatic_retry_holds_motion_and_rules_until_consecutive_ready_frames': r'''
      local c,pump=staged()
      CORE.CharacterMovement.Velocity=vec(321,0,0);c:save()
      local s=c:retry()
      assert(s.retrying and s.busy and s.paused and not s.heldRetry and not s.canStart and not s.canRetry and PAUSED)
      fail(function()c:retry()end,'already running')
      fail(function()c:edit()end,'already running')
      assert(not c:progressRetry() and #CALLS==0)
      assert(not pump() and PAUSED and CORE.CharacterMovement.Velocity.X==0)
      LOADING=true
      for i=1,5 do assert(not pump(.2) and PAUSED and #RULE_ARMS==0 and MANUAL_STARTS==0)end
      LOADING=false;assert(not pump() and not c:progressRetry())
      LOADING=true;assert(not pump());LOADING=false
      assert(not pump() and pump())
      s=c:snapshot()
      assert(not s.busy and not s.retrying and not PAUSED and s.retryCount==1 and s.restoreGeneration==1)
      assert(CORE.CharacterMovement.Velocity.X==321 and MANUAL_STARTS==1 and #RULE_ARMS==1 and RULE_ARMS[1])
      assert(not pump() and MANUAL_STARTS==1)
    ''',
    'staged_retry_waits_for_the_original_striker_mesh_and_animation': r'''
      local mesh=object('mesh');local anim=object('anim');local asset=object('meshAsset')
      HOST.pawn.Mesh=mesh
      function mesh:GetSkeletalMeshAsset()return asset end
      function mesh:GetAnimInstance()return anim end
      local c,pump=staged();c:save();c:retry();pump()
      mesh.alive=false;assert(not pump() and not pump())
      mesh.alive=true;asset.alive=false;assert(not pump() and not pump())
      asset.alive=true;anim.alive=false;assert(not pump() and not pump())
      anim.alive=true;assert(not pump() and pump() and not PAUSED)
    ''',
    'slow_resets_split_work_across_frames_and_rearm_once_per_attempt': r'''
      local c,pump=staged(true);c:save()
      for n=1,8 do
        c:retry(true);local passes=0
        while c.retrying do
          assert(PAUSED and MANUAL_STARTS==n-1 and passes<20)
          passes=passes+1;pump(.07)
        end
        assert(passes>=8 and not PAUSED and MANUAL_STARTS==n and c:snapshot().retryCount==n)
      end
    ''',
    'held_retries_wait_for_the_field_then_remain_editable_until_explicit_start': r'''
      RULES={{bot_token='bot',trigger_kind='manual'}}
      ARM_RETRY=function()error('a held Retry must not arm prepared rules')end
      local c,pump=staged();CORE.CharacterMovement.Velocity=vec(321,0,0)
      c:edit();c:configure('retryMode',true);c:save()
      local s=c:retry()
      assert(PAUSED and s.busy and s.retrying and not s.heldRetry and not s.canStart and not s.canEdit)
      assert(not c:progressRetry() and #CALLS==0)
      fail(function()c:start()end,'already running')
      assert(not pump() and PAUSED and CORE.CharacterMovement.Velocity.X==0)
      LOADING=true;assert(not pump() and not pump() and #RULE_ARMS==0)
      LOADING=false;assert(not pump() and not c:snapshot().canStart)
      for i=1,3 do if pump()then break end end
      s=c:snapshot()
      assert(s.heldRetry and s.canStart and s.canEdit and s.retryHold and not s.busy and not s.retrying)
      assert(s.retryCount==1 and s.restoreGeneration==1 and #RULE_ARMS==1 and not RULE_ARMS[1])
      assert(not pump() and PAUSED and PAUSE_EVENTS=='+' and MANUAL_STARTS==0 and CORE.CharacterMovement.Velocity.X==0)
      BOT.pawn.location.X=330;c:noteSetupEdit('position','bot')
      c:configure('retryMode',false);c:start()
      assert(not PAUSED and PAUSE_EVENTS=='+-' and MANUAL_STARTS==1 and #RULE_ARMS==2 and RULE_ARMS[2])
      assert(BOT.pawn.location.X==330 and CORE.CharacterMovement.Velocity.X==321)
    ''',
    'held_retry_waits_for_bot_animation_and_rechecks_it_on_start': r'''
      local mesh=object('mesh');local anim=object('anim');local asset=object('meshAsset')
      BOT.pawn.Mesh=mesh
      function mesh:GetSkeletalMeshAsset()return asset end
      function mesh:GetAnimInstance()return anim end
      ON_RESPAWN=function(token)if token=='bot'then anim.alive=false end end
      RULES={{bot_token='bot',trigger_kind='manual'}}
      local c,pump=staged(true);c:save();c:retry(false)
      for i=1,22 do assert(not pump() and not c:snapshot().canStart and MANUAL_STARTS==0)end
      assert(not valid(anim) and PAUSED and c.retrying and #RULE_ARMS==0)
      fail(function()c:start()end,'already running')
      anim.alive=true;assert(not pump());anim.alive=false;assert(not pump())
      anim.alive=true;assert(not pump() and pump() and PAUSED and c:snapshot().canStart)
      assert(#RULE_ARMS==1 and not RULE_ARMS[1] and MANUAL_STARTS==0)
      anim.alive=false;assert(not c:snapshot(true).canStart)
      fail(function()c:start()end,'Wait for all participants to respawn')
      assert(PAUSED and c:snapshot().heldRetry and c:snapshot().canEdit and #RULE_ARMS==1 and MANUAL_STARTS==0)
      anim.alive=true;c:start()
      assert(not PAUSED and MANUAL_STARTS==1 and RULE_ARMS[2])
    ''',
    'held_retry_does_not_require_an_animation_absent_at_capture': r'''
      local mesh=object('mesh');local asset=object('meshAsset')
      BOT.pawn.Mesh=mesh
      function mesh:GetSkeletalMeshAsset()return asset end
      function mesh:GetAnimInstance()return nil end
      local c,pump=staged();c:save();c:retry(false)
      assert(not pump() and not pump() and pump() and PAUSED and c:snapshot().canStart)
      c:start();assert(MANUAL_STARTS==1 and not PAUSED)
    ''',
    'held_retry_timeout_releases_without_restoring_rules': r'''
      local c,pump=staged();c:save();c:retry(false);pump();LOADING=true
      fail(function()pump(11)end,'timed out')
      local s=c:snapshot()
      assert(not PAUSED and not s.busy and not s.retrying and not s.heldRetry and not s.canStart and not pump())
      assert(s.retryCount==0 and s.restoreGeneration==0 and MANUAL_STARTS==0 and #RULE_ARMS==0)
    ''',
    'confirm_discard_checks_retry_mode_before_staging_a_paused_restore': r'''
      local c,pump=staged();c:edit();c:save()
      BOT.pawn.location.X=300;c:noteSetupEdit('position','bot')
      assert(not c:retry() and c:snapshot().retryPending and not pump())
      c:configure('retryMode',true)
      assert(not c:confirmRetry() and c:snapshot().retryPending and not pump())
      assert(BOT.pawn.location.X==300 and #CALLS==0)
      local s=c:confirmRetry()
      assert(s.busy and s.retrying and not s.retryPending and not s.canStart and PAUSED)
      assert(not pump() and not pump() and pump() and BOT.pawn.location.X==500)
      assert(c:snapshot().heldRetry and c:snapshot().canEdit and not RULE_ARMS[1] and MANUAL_STARTS==0)
      c:configure('retryMode',false)
      assert(c:retry().retrying and not pump() and not pump() and pump())
      assert(not PAUSED and MANUAL_STARTS==1 and RULE_ARMS[2] and c:snapshot().retryCount==2)
    ''',
    'travel_cancels_held_retry_mid_respawn_without_late_work': r'''
      local c,pump=staged(true);c:save();c:retry(false)
      for i=1,4 do assert(not pump() and PAUSED)end
      local n=#CALLS;assert(c:stop('match found'))
      assert(not pump() and not PAUSED and #CALLS==n and not c:snapshot().canStart and MANUAL_STARTS==0 and #RULE_ARMS==0)
    ''',
    'retry_timeout_releases_owned_pause_without_launching': r'''
      local c,pump=staged();c:save();c:retry();pump();LOADING=true
      fail(function()pump(11)end,'timed out')
      assert(not PAUSED and not c.busy and not c.retrying and not pump() and MANUAL_STARTS==0 and #RULE_ARMS==0)
    ''',
    'travel_during_reset_cancels_pending_work_and_never_arms': r'''
      local c,pump=staged(true);c:save();c:retry();pump()
      assert(c:stop('match found') and not PAUSED and not c.busy and not c.retrying)
      assert(not pump() and MANUAL_STARTS==0 and #RULE_ARMS==0)
    ''',
    'automatic_retry_prepares_a_missing_bot_core_before_checking_readiness': r'''
      local c,pump=staged();PC:PracticeModeDestroyRock_Server();c:save();c:retry()
      assert(not pump() and PAUSED and valid(GS.CurrentRock))
      local prepared=GS.CurrentRock
      assert(prepared.CharacterMovement.Velocity.X==0 and BOT.progression==400)
      assert(not pump() and pump() and not PAUSED and GS.CurrentRock==prepared)
      c:retry(false);assert(not pump() and not pump() and pump() and PAUSED and not valid(GS.CurrentRock))
      c:start();assert(not PAUSED and valid(GS.CurrentRock) and MANUAL_STARTS==2)
    ''',
    'synchronous_cancellation_during_deferred_rule_arm_stops_before_release': r'''
      local c,pump=staged();c:save();c:retry();pump();pump()
      ON_RULES=function()c:invalidate('roster changed')end
      fail(function()pump()end,'cancelled')
      assert(not PAUSED and not c.retrying and not c.busy and not pump() and MANUAL_STARTS==0)
    ''',
    'new_participant_identity_refuses_restored_launch': r'''
      local c,pump=staged();c:save();c:retry();pump()
      BOT.pawn=object('replacement')
      fail(function()pump()end,'participant changed')
      assert(not PAUSED and not c.busy and #RULE_ARMS==0)
    ''',
    'lost_pause_prevents_work_on_the_next_frame': r'''
      local c,pump=staged(true);c:save();c:retry();pump();PAUSED=false
      local count=#CALLS
      fail(function()pump()end,'pause lost')
      assert(not c.busy and #CALLS==count and #RULE_ARMS==0)
    ''',
    'staged_retry_revalidates_positions_and_rejects_motion_before_rearming': r'''
      local c,pump=staged();c:save();c:retry();pump();pump()
      HOST.pawn.location.X=100
      fail(function()pump()end,'participant moved')
      assert(not PAUSED and not c.busy and #RULE_ARMS==0)
    ''',
    'typed_world_collector_rechecks_after_pause_and_after_native_disable': r'''
      local cls=object('/Script/Prometheus.PMPredictedActor')
      local count,spawned=0,nil
      local h=require('UEHelpers')
      local statics=h.GetGameplayStatics()
      function h.GetGameplayStatics()return statics end
      function statics:GetAllActorsOfClass(w,kind,out)
        assert(w==WORLD and kind==cls and #out==0);count=count+1
        for i,v in ipairs(PREDICTED)do out[i]=v end
      end
      function FindAllOf()error('unexpected global scan')end
      BEFORE_RETRY=function()
        spawned=creation(BOT)
        function spawned:IsA(k)return k==cls end
      end
      local c=make();c:save();count=0;c:retry(true)
      assert(count==3 and spawned.bDisabledAndMarkedForDestruction and not PAUSED)
    ''',
    'typed_inventory_falls_back_on_failed_dispatch_or_foreign_output': r'''
      local cls=object('/Script/Prometheus.PMPredictedActor')
      local h=require('UEHelpers')
      local c=make()
      local statics=h.GetGameplayStatics()
      function h.GetGameplayStatics()return statics end
      function statics:GetAllActorsOfClass()error('unavailable')end
      assert(NATIVE_ACTORS('PMPredictedActor',WORLD,cls.name)==PREDICTED)
      function statics:GetAllActorsOfClass(w,k,out)out[1]=object('wrong')end
      assert(NATIVE_ACTORS('PMPredictedActor',WORLD,cls.name)==PREDICTED)
    ''',
    'retry_six_participants_bounds_transform_reads_and_no_empty_cleanup_rescan': r'''
      for i=1,4 do GS.PlayerArray[i+2]=makeParticipant('bot'..i,true,300+i*25) end
      local c=make();c:save()
      local scans,locations,rotations=0,0,0
      local scan=FindAllOf
      FindAllOf=function(name)scans=scans+1;return scan(name)end
      for _,ps in ipairs(GS.PlayerArray)do
        local pawn=ps.pawn
        function pawn:K2_GetActorLocation()locations=locations+1;return self.location end
        function pawn:K2_GetActorRotation()rotations=rotations+1;return self.rotation end
      end
      CONTEXT_CALLS=0
      c:retry(true)
      -- Preflight + paused inventory. Position readback follows teleport.
      assert(scans==2 and locations==12 and rotations==6 and CONTEXT_CALLS<=120)
      assert(not PAUSED and MANUAL_STARTS==1 and c:snapshot().retryCount==1)
      for _,ps in ipairs(GS.PlayerArray)do assert(ps.cooldownsCleared and ps.progression==400)end
    ''',
    'retry_does_not_reuse_preflight_inventory_across_pause': r'''
      local duringPause
      BEFORE_RETRY=function()duringPause=creation(BOT)end
      local c=make();c:save()
      local scan,scans=FindAllOf,0
      FindAllOf=function(name)scans=scans+1;return scan(name)end
      c:retry(true)
      assert(scans==3 and duringPause.bDisabledAndMarkedForDestruction and not PAUSED)
    ''',
    'hazard_dispatch_reuses_verified_function_and_paths_still_resolve': r'''
      local c=make()
      local count=0
      StaticFindObject=function(path)
        count=count+1;assert(path=='/Script/Engine.Example:Sample')
        return function(receiver,value)assert(receiver==GM);return value end
      end
      local fn=setmetatable({},{__call=function(self,receiver,value)assert(receiver==GS);return value end})
      assert(NATIVE_INVOKE(fn,GS,9)==9 and count==0)
      assert(NATIVE_INVOKE('/Script/Engine.Example:Sample',GM,10)==10 and count==1)
    ''',
    'retry_rechecks_live_training_after_cooldown_callback': r'''
      local c=make();c:save()
      ON_CLEAR=function(ps)ps.EquippedTrainings[1]=asset('changed training')end
      fail(function()c:retry(true)end,'Awakenings changed')
      assert(not PAUSED and not c:snapshot().canRetry and #RULE_ARMS==0)
    ''',
    'explicit_progression_and_overtime_prompt_before_any_reset_even_when_false_or_zero': r'''
      local callbacks=0
      BEFORE_RETRY=function()callbacks=callbacks+1;return true end
      local c=make();c:edit();CONTROLS:setOvertime(true);c:start();c:edit()
      CONTROLS:setOvertime(false);c:noteSetupEdit('overtime',nil,false)
      local before=#CALLS;local arena=#ARENA_CALLS;local stops=STOPPED;local arms=#RULE_ARMS
      local ok,why=c:retry()
      assert(not ok and why=='confirmRetry' and PAUSED and c:snapshot().retryPending)
      assert(#CALLS==before and #ARENA_CALLS==arena and stops==STOPPED and arms==#RULE_ARMS and GS.CurrentMatchIntensity==0)
      BOT.progression=0;c:noteSetupEdit('level','bot',0)
      ok,why=c:confirmRetry()
      assert(not ok and why=='confirmRetry' and PAUSED and BOT.progression==0 and #CALLS==before and callbacks==0)
      c:confirmRetry()
      assert(not PAUSED and BOT.progression==400 and GS.CurrentMatchIntensity==1 and not c:snapshot().retryPending and callbacks==1)
      c:retry();assert(c:snapshot().retryCount==2 and not PAUSED)
    ''',
    'changed_level_cap_or_milestone_refuses_before_any_restore_write': r'''
      BOT.progression=789
      local c=make();c:edit();c:start();local n=#CALLS
      BOT.progression=200;BOT.levelCap=700
      fail(function()c:retry()end,'Level limits changed')
      BOT.levelCap=1000;BOT.LevelMilestone=125
      fail(function()c:retry()end,'Level limits changed')
      assert(#CALLS==n and BOT.progression==200 and not PAUSED)
      BOT.LevelMilestone=100;c:retry()
      assert(BOT.progression==789 and not PAUSED)
    ''',
    'host_and_guest_can_revert_level_edits_using_either_identity': r'''
      local guest=makeParticipant('guest',false,-600,object('guest_pc'));GS.PlayerArray[3]=guest
      guest.owner.Player.PlayerController=guest.owner;DRIVER.ClientConnections=array({guest.owner.Player})
      local c=make();c:edit();c:start();c:edit()
      guest.progression=800;c:noteSetupEdit('level',nil,800,guest.owner)
      assert(not c:retry(false) and c:snapshot().retryPending and PAUSED)
      c:cancelRetry();guest.progression=400;c:noteSetupEdit('level','guest',400)
      c:retry();assert(not PAUSED and guest.progression==400)
      c:edit();guest.progression=300;c:noteSetupEdit('level','guest',300)
      guest.progression=400;c:noteSetupEdit('level','self',400,guest.owner)
      c:retry();assert(not PAUSED and guest.progression==400)
    ''',
    'explicit_bot_reposition_survives_cancel_and_new_start_adopts_it': r'''
      local c=make();c:edit();c:start();c:edit()
      BOT.pawn.location.X=800;c:noteSetupEdit('position','bot')
      local ok,why=c:retry()
      assert(not ok and why=='confirmRetry' and c:snapshot().retryPending and PAUSED)
      c:cancelRetry();assert(BOT.pawn.location.X==800 and PAUSED)
      c:start();BOT.pawn.location.X=555;c:retry()
      assert(not PAUSED and BOT.pawn.location.X==800 and not c:snapshot().retryPending)
    ''',
    'movement_progression_damage_energy_and_goal_without_editor_events_do_not_prompt': r'''
      local c=make();c:edit();c:start()
      HOST.pawn.location.X=850;HOST.progression=725;BOT.progression=850
      BOT.pawn.location.X=-700;BOT.AttributeSet.Energy.CurrentValue=24;BOT.AttributeSet.Damage.CurrentValue=50
      PC:PracticeModeDestroyRock_Server();c:retry()
      assert(not PAUSED and c:snapshot().retryCount==1 and valid(GS.CurrentRock))
      assert(HOST.progression==400 and BOT.progression==400 and HOST.pawn.location.X==10 and BOT.pawn.location.X==500)
    ''',
    'roster_change_while_prompt_open_cannot_restore_to_new_bot': r'''
      local c=make();c:edit();c:start();c:edit()
      BOT.progression=700;c:noteSetupEdit('level','bot',700)
      assert(not c:retry() and c:snapshot().retryPending)
      local n=#CALLS;local replacement=makeParticipant('new',true,-500);GS.PlayerArray[2]=replacement
      fail(function()c:confirmRetry()end,'Participants changed')
      assert(#CALLS==n and replacement.pawn.location.X==-500 and MANUAL_STARTS==1)
    ''',
    'retry_clears_bot_primary_before_rearming_without_waiting_on_cooldown': r'''
      local c=make();c:save();TRACE={}
      local function ready(arm)
        assert(PAUSED and arm and HOST.cooldownsCleared and not BOT.rpcCalls)
        local tags=BOT.AbilitySystemComponent.tags
        assert(tags.CoolDown==0 and tags.speed==1 and BOT.cooldownsCleared)
        local charges=BOT.AbilityChargesInfos[1]
        assert(charges.CurrentCharges==1 and charges.CurrentRechargeTime==0 and charges.ModifiedRechargeTime==12)
      end
      ON_RULES=ready
      for attempt=1,4 do
        BOT.AbilitySystemComponent.tags.CoolDown=1
        BOT.AbilityChargesInfos=array({{Slot=3,MaxCharges=1,CurrentCharges=0,ModifiedRechargeTime=12,CurrentRechargeTime=10}})
        c:retry(true)
        assert(not PAUSED and BOT.resets==attempt and HOST.rpcCalls==attempt and MANUAL_STARTS==attempt)
      end
      assert(table.concat(TRACE,' '):find('SCENARIO bot_cooldowns participant=bot',1,true))
    ''',
    'held_retry_refills_all_bot_charge_rows_including_duplicate_slots_and_reacquires_after_callback': r'''
      local second=makeParticipant('bot2',true,-400);GS.PlayerArray[3]=second
      local c=make();c:save()
      local stale={Slot=3,MaxCharges=1,CurrentCharges=0,CurrentRechargeTime=7}
      BOT.AbilityChargesInfos=array({stale});BOT.AbilitySystemComponent.tags.CoolDown=2
      second.AbilityChargesInfos=array({{Slot=2,MaxCharges=2,CurrentCharges=1,CurrentRechargeTime=2}})
      ON_CLEAR=function(ps)if ps==BOT then
        ps.AbilityChargesInfos=array({{Slot=3,MaxCharges=3,CurrentCharges=0,CurrentRechargeTime=6},
          {Slot=3,MaxCharges=1,CurrentCharges=1,CurrentRechargeTime=3}})
      end end
      c:retry(false);assert(PAUSED and not RULE_ARMS[1] and MANUAL_STARTS==0 and stale.CurrentCharges==0)
      for _,bot in ipairs({BOT,second})do
        for _,charge in ipairs(bot.AbilityChargesInfos)do
          assert(charge.CurrentCharges==charge.MaxCharges and charge.CurrentRechargeTime==0)
        end
      end
      c:start();assert(not PAUSED and RULE_ARMS[2] and MANUAL_STARTS==1)
    ''',
    'bot_cooldown_reset_cancellation_does_not_write_charges_or_arm_rules': r'''
      local c=make();c:save()
      local charge={Slot=4,MaxCharges=1,CurrentCharges=0,CurrentRechargeTime=10}
      BOT.AbilityChargesInfos=array({charge});BOT.AbilitySystemComponent.tags.CoolDown=1
      ON_CLEAR=function()c:stop('cancelled during bot ability reset')end
      fail(function()c:retry(true)end,'reset was cancelled')
      assert(not PAUSED and charge.CurrentCharges==0 and charge.CurrentRechargeTime==10 and #RULE_ARMS==0 and MANUAL_STARTS==0)
    ''',
    'bot_ability_owner_changed_during_cooldown_reset_aborts_before_charges': r'''
      local c=make();c:save()
      local charge={Slot=1,MaxCharges=1,CurrentCharges=0,CurrentRechargeTime=.8}
      BOT.AbilityChargesInfos=array({charge});BOT.AbilitySystemComponent.tags.CoolDown=1
      ON_CLEAR=function(ps)ps.AbilitySystemComponent.AvatarActor=HOST.pawn end
      fail(function()c:retry(true)end,'ability owner changed')
      assert(not PAUSED and charge.CurrentCharges==0 and #RULE_ARMS==0)
    ''',
    'unresolved_bot_cooldown_keeps_checkpoint_retryable_and_rules_disarmed': r'''
      local c=make();c:save();BOT.AbilitySystemComponent.tags.CoolDown=1;BOT.rejectReset=true
      fail(function()c:retry(true)end,'Bot cooldown reset')
      assert(not PAUSED and c:snapshot().canRetry and #RULE_ARMS==0 and MANUAL_STARTS==0)
      BOT.rejectReset=false;c:retry(true);assert(MANUAL_STARTS==1 and RULE_ARMS[1])
    ''',
    'charge_readback_failure_keeps_retry_available': r'''
      local c=make();c:save()
      local info={Slot=1,MaxCharges=1,CurrentCharges=0,CurrentRechargeTime=.8}
      BOT.AbilityChargesInfos=array({setmetatable({},{__index=info,__newindex=function()end})})
      fail(function()c:retry(true)end,'Bot cooldown reset')
      assert(not PAUSED and c:snapshot().canRetry and #RULE_ARMS==0)
      BOT.AbilityChargesInfos=array({info});c:retry(true);assert(info.CurrentCharges==1 and MANUAL_STARTS==1)
    ''',
    'default_retry_runs_immediately_once_and_preserves_checkpoint_across_20_attempts': r'''
      local c=make();CORE.CharacterMovement.Velocity=vec(300,400,0);HOST.progression=123;BOT.progression=678
      RULES={{bot_token='bot',trigger_kind='manual'}}
      c:edit();c:start();assert(MANUAL_STARTS==1 and not PAUSED and c:snapshot().retryFromRun)
      for i=1,20 do
        HOST.pawn.location.X=-300;CORE.location.Y=54;CORE.CharacterMovement.Velocity=vec(0,0,0)
        local n=#ARENA_CALLS;c:retry();local s=c:snapshot()
        assert(not PAUSED and not s.waiting and not s.canStart and not s.readyToStart and s.canRetry and s.retryCount==i)
        assert(HOST.progression==123 and BOT.progression==678 and HOST.pawn.location.X==10 and CORE.location.Y==0)
        assert(CORE.CharacterMovement.Velocity.X==300 and CORE.PreviousVelocity.Y==400)
        assert(RULE_ARMS[i+1] and #RULE_ARMS==i+1 and MANUAL_STARTS==i+1)
        assert(ARENA_CALLS[n+4]=='goals:start' and ARENA_CALLS[n+5]=='hazards:start' and ARENA_CALLS[n+6]=='release')
      end
      assert(PAUSE_EVENTS=='+-')
    ''',
    'opt_in_hold_reattaches_rules_once_on_start_then_can_change_back': r'''
      local c=make();c:edit();assert(not c:snapshot().retryHold)
      c:configure('retryMode',true);c:start();c:retry()
      local s=c:snapshot();assert(s.heldRetry and s.retryHold and s.canStart and s.readyToStart and s.paused)
      assert(PAUSED and not RULE_ARMS[2] and MANUAL_STARTS==1 and PAUSE_EVENTS=='+-+')
      c:configure('retryMode',false);c:start();assert(not PAUSED and not c:snapshot().heldRetry)
      c:retry();assert(not PAUSED and RULE_ARMS[4] and MANUAL_STARTS==3 and not c:snapshot().retryHold)
    ''',
    'auto_retry_refuses_invalid_recipe_before_stopping_current_attempt': r'''
      RULES={{bot_token='bot',trigger_kind='manual',target_kind='core'}}
      local c=make();c:edit();c:start();INVALID_RULE=true
      local n=#CALLS;fail(function()c:retry()end,'Bad sequence')
      assert(#CALLS==n and STOPPED==1 and c:snapshot().canRetry and MANUAL_STARTS==1 and not PAUSED)
    ''',
    'stationary_bot_without_rules_still_supplies_serve_on_start_and_retry': r'''
      local c=make();GS.CurrentRock=nil;GM.CurrentRock=nil;RULES={}
      c:edit();c:save();c:retry()
      assert(valid(GS.CurrentRock) and not PAUSED and HOST.progression==400 and BOT.progression==400)
      PC:PracticeModeDestroyRock_Server();c:edit();c:start()
      assert(valid(GS.CurrentRock) and c:snapshot().retryFromRun and not PAUSED)
    ''',
    'combined_save_start_prepares_exactly_one_missing_core_before_binding': r'''
      local c=make();GS.CurrentRock=nil;GM.CurrentRock=nil;NEEDS_CORE=true
      c:edit();c:save(true);assert(PAUSED and valid(CORE) and valid(GS.CurrentRock) and #RULE_ARMS==0)
      assert(CALLS[1]=='spawncore' and HOST.progression==400 and BOT.progression==400)
      local old=CORE;c:start();assert(CORE==old and MANUAL_STARTS==1 and c:snapshot().canRetry)
      PC:PracticeModeDestroyRock_Server();c:retry();assert(valid(GS.CurrentRock) and not PAUSED and MANUAL_STARTS==2)
    ''',
    'reactive_and_delayed_drills_receive_core_without_initial_explicit_requirement': r'''
      GS.CurrentRock=nil;GM.CurrentRock=nil;RULES={{bot_token='bot',trigger_kind='core_enter',ai=1}}
      local c=make();c:edit();c:start()
      assert(valid(GS.CurrentRock) and CORE==GS.CurrentRock and CALLS[1]=='spawncore' and not PAUSED)
      assert(RULE_ARMS[1] and MANUAL_STARTS==1 and c:snapshot().canRetry)
    ''',
    'legacy_coreless_manual_save_with_new_recipe_requires_explicit_start': r'''
      GS.CurrentRock=nil;GM.CurrentRock=nil;local c=make();c:edit();c:save()
      RULES={{bot_token='bot',trigger_kind='manual',target_kind='core'}};NEEDS_CORE=true
      assert(not c:retry() and PAUSED and not valid(GS.CurrentRock) and #RULE_ARMS==0)
      c:cancelRetry();c:start();assert(not PAUSED and valid(GS.CurrentRock) and RULE_ARMS[1] and MANUAL_STARTS==1)
      c:edit();c:configure('retryMode',true);c:retry();assert(PAUSED and valid(GS.CurrentRock))
      c:start();assert(valid(GS.CurrentRock) and MANUAL_STARTS==2 and c:snapshot().retryFromRun)
    ''',
    'damage_readback_failure_never_arms_rules_and_preserves_direct_retry': r'''
      local c=make();c:edit();c:save();c:start()
      ON_RESPAWN=function(token) if token=='self' then HOST.AttributeSet.Damage.CurrentValue=15 end end
      fail(function()c:retry()end,'Health restoration did not finish')
      local s=c:snapshot()
      assert(not PAUSED and s.canRetry and s.saved and not s.error and MANUAL_STARTS==1 and #RULE_ARMS==1)
      ON_RESPAWN=nil;HOST.pawn.location.X=252;HOST.AttributeSet.Damage.CurrentValue=0
      c:retry();assert(HOST.pawn.location.X==10 and MANUAL_STARTS==2 and c:snapshot().retryCount==1)
    ''',
    'damage_readback_failure_cannot_bypass_cleanup_failure': r'''
      local c=make();c:edit();c:start();ARENA_STOP_FAILURE='hazards'
      ON_RESPAWN=function(token) if token=='self' then HOST.AttributeSet.Damage.CurrentValue=271.25 end end
      fail(function()c:retry()end,'Health restoration did not finish')
      local s=c:snapshot();assert(not s.canRetry and s.cleanupPending and s.error and MANUAL_STARTS==1)
    ''',
    'heal_host_and_bot_once_only_after_incomplete_native_respawn': r'''
      local c=make();enableHealing();c:edit();c:start();c:retry();assert(#HEALS==0)
      ON_RESPAWN=function(token)
        local ps=token=='self' and HOST or BOT;ps.AttributeSet.Damage.CurrentValue=271.25;ps.staggered=true
      end
      c:retry()
      assert(not PAUSED and table.concat(HEALS,',')=='self,bot' and not HOST.staggered and not BOT.staggered)
      assert(HOST.AttributeSet.Damage.CurrentValue==0 and BOT.AttributeSet.Damage.CurrentValue==0)
      assert(c:snapshot().canRetry and c:snapshot().retryCount==2 and MANUAL_STARTS==3)
    ''',
    'unverified_heal_receiver_never_touched_or_armed': r'''
      local c=make();enableHealing();c:edit();c:start();REJECT_INTERFACE=true
      ON_RESPAWN=function(token)if token=='bot' then BOT.AttributeSet.Damage.CurrentValue=271.25 end end
      fail(function()c:retry()end,'Health restoration did not finish')
      assert(#HEALS==0 and not PAUSED and c:snapshot().canRetry and MANUAL_STARTS==1)
    ''',
    'blueprint_only_heal_interface_is_never_invoked': r'''
      local c=make();enableHealing();c:edit();c:start();NO_BASE_INTERFACE=true
      ON_RESPAWN=function(token)if token=='bot' then BOT.AttributeSet.Damage.CurrentValue=271.25 end end
      fail(function()c:retry()end,'Health restoration did not finish')
      assert(#HEALS==0 and not PAUSED and c:snapshot().canRetry and MANUAL_STARTS==1)
    ''',
    'throwing_heal_does_not_rearm_or_stick_retry': r'''
      local c=make();enableHealing();c:edit();c:start();THROW_HEAL=true
      ON_RESPAWN=function(token)if token=='bot' then BOT.AttributeSet.Damage.CurrentValue=271.25 end end
      fail(function()c:retry()end,'Health restoration did not finish')
      assert(#HEALS==1 and not PAUSED and c:snapshot().canRetry and MANUAL_STARTS==1)
      THROW_HEAL=false;c:retry();assert(#HEALS==2 and MANUAL_STARTS==2 and c:snapshot().canRetry)
    ''',
    'cancel_during_native_heal_prevents_remaining_actor_and_rule_writes': r'''
      local c=make();enableHealing();c:edit();c:start()
      ON_RESPAWN=function(token)if token=='self' then HOST.AttributeSet.Damage.CurrentValue=271.25 end end
      ON_HEAL=function()c:stop('cancelled')end
      fail(function()c:retry()end,'reset was cancelled')
      assert(#HEALS==1 and not PAUSED and not c:snapshot().canRetry and MANUAL_STARTS==1)
      assert(not table.concat(CALLS,','):find('place:',1,true))
    ''',
    'temporary_core_refusal_before_checkpoint_does_not_fault_existing_run': r'''
      local c=make();c:edit();c:start();c:edit();CORE.CurrentRockMode=5
      local n=#ARENA_CALLS;fail(function()c:save()end,'Core Flip')
      local s=c:snapshot();assert(PAUSED and s.canRetry and s.canStart and not s.error and #ARENA_CALLS==n)
      c:retry();assert(not PAUSED and CORE.CurrentRockMode==0 and MANUAL_STARTS==2)
    ''',
    'Start restores damaged goals while paused before bots and keeps the same Retry target': r'''
      local c=make();c:edit();MOVING_GATE=true
      fail(function()c:save()end,'Wait for goals');assert(PAUSED)
      local resets=0
      ON_ARENA_RESTORE=function(kind)
        if kind=='goals' then assert(PAUSED and MANUAL_STARTS==resets);resets=resets+1 end
      end
      c:start();local s=c:snapshot()
      assert(resets==1 and not PAUSED and not s.retryKeepsGoals and not s.retryKeepsHazards and s.canRetry)
      c:retry();assert(resets==2 and MANUAL_STARTS==2 and not c:snapshot().retryKeepsGoals)
      MOVING_GATE=false;c:edit();c:save();assert(c:snapshot().canRetry and not c:snapshot().retryKeepsGoals)
      c:start();assert(resets==2)
    ''',
    'refused Start capture never changes a moving goal': r'''
      local c=make();c:edit();MOVING_GATE=true;REJECT_CAPTURE='hazards'
      c:start();assert(not PAUSED and MANUAL_STARTS==0 and c:snapshot().startCaptureFailed)
      assert(not table.concat(ARENA_CALLS,','):find('goals:restore',1,true))
    ''',
    'goal reset failure prevents Start dispatch and releases pause': r'''
      local c=make();c:edit();MOVING_GATE=true;ARENA_FAILURE='goals'
      fail(function()c:start()end,'arena rejected')
      assert(not PAUSED and MANUAL_STARTS==0 and not c:snapshot().canRetry)
    ''',
    'overtime_reconciled_before_launch_and_after_respawns_but_not_on_suspend': r'''
      local syncs=0
      function CONTROLS:syncOvertime()
        assert(PAUSED);syncs=syncs+1
        if syncs==2 then assert(BOT.cooldownsCleared and HOST.cooldownsCleared and MANUAL_STARTS==1)end
      end
      local c=make();c:edit();c:suspendEdit();assert(syncs==0)
      c:edit();c:start();assert(syncs==1);c:retry();assert(syncs==2)
    ''',
    'automatic_retry_cancellation_on_timer_release_never_starts_manual_bots': r'''
      local c=make();c:edit();c:start()
      ON_ARENA_START=function(kind)if kind=='goals' then c:stop('changed')end end
      fail(function()c:retry()end,'cancelled')
      assert(not PAUSED and MANUAL_STARTS==1 and not c:snapshot().canRetry and not c.busy)
    ''',
    'automatic_serve_rejects_authority_loss_without_attempting_bot_rule': r'''
      local c=make();GS.CurrentRock=nil;GM.CurrentRock=nil;NEEDS_CORE=true;c:edit()
      local spawn=CONTROLS.respawnCore
      function CONTROLS:respawnCore()spawn(self);ROLE='guest'end
      fail(function()c:start()end,'host');assert(#CALLS==1 and not PAUSED and MANUAL_STARTS==0 and #RULE_ARMS==0)
    ''',
    'setup_pause_events_track_edit_restore_start_suspension_and_teardown_once_each': '''
      local c=make()
      c:edit();c:save();c:edit()
      assert(PAUSED and PAUSE_EVENTS=='+')
      c:start();assert(not PAUSED and PAUSE_EVENTS=='+-')
      c:retry(false);assert(PAUSED and PAUSE_EVENTS=='+-+')
      c:suspendEdit();assert(not PAUSED and PAUSE_EVENTS=='+-+-')
      c:edit();assert(PAUSED and PAUSE_EVENTS=='+-+-+')
      c:stop('exit');assert(not PAUSED and PAUSE_EVENTS=='+-+-+-')
    ''',
    'missing_core_combined_save_then_new_lineup_starts_and_retries_latest_layout': r'''
      GS.CurrentRock=nil;GM.CurrentRock=nil;NEEDS_CORE=true
      local c=make();c:edit();INVALID_RULE=true;fail(function()c:save(true)end,'Bad sequence');INVALID_RULE=nil
      assert(PAUSED and not c:snapshot().saved and #ARENA_CALLS==1 and #CALLS==0)
      c:start();assert(valid(GS.CurrentRock) and HOST.progression==400 and BOT.progression==400)
      assert(c:snapshot().saved and c:snapshot().retryFromRun and c:snapshot().canRetry)
      c:edit();local second=makeParticipant('second',true,-777);GS.PlayerArray[3]=second
      RULES={{bot_token='second',trigger_kind='manual',steps={{kind='wait',seconds=.25}}}}
      c:start();second.pawn.location.X=555;HOST.pawn.location.X=777
      RULES[1].steps[1].seconds=.6
      assert(not c:retry(false) and c:snapshot().retryPending and not PAUSED)
      c:confirmRetry(false);local state=c:snapshot()
      assert(PAUSED and state.retryFromRun and state.participantCount==3 and state.retryCount==1 and state.canStart)
      assert(second.pawn.location.X==-777 and HOST.pawn.location.X==10 and valid(GS.CurrentRock))
      assert(RULE_COPIES[#RULE_COPIES][1].steps[1].seconds==.25 and not RULE_ARMS[#RULE_ARMS] and MANUAL_STARTS==2)
    ''',
    'new_start_supersedes_no_core_save_even_after_requirements_change_back': r'''
      GS.CurrentRock=nil;GM.CurrentRock=nil
      local c=make();c:edit();c:save();NEEDS_CORE=true
      INVALID_RULE=true;fail(function()c:save(true)end,'Bad sequence');INVALID_RULE=nil
      assert(c:snapshot().saved and PAUSED and not c:snapshot().retryFromRun)
      CONTROLS:respawnCore();CORE.location.X=123;c:start()
      assert(c:snapshot().retryFromRun and c:snapshot().saved)
      CORE.location.X=456;c:retry(false);assert(PAUSED and CORE.location.X==123)
      NEEDS_CORE=false;c:start();assert(c:snapshot().retryFromRun)
      c:retry(false);assert(PAUSED and valid(GS.CurrentRock) and CORE.location.X==123)
    ''',
    'retry_recreates_missing_bot_and_keeps_original_run_state': r'''
      local c=removableBot()
      BOT.progression=800;c:noteSetupEdit('level','bot',800)
      BOT.pawn.location.X=-670;c:noteSetupEdit('position','bot')
      removeBot(c);local writes=#CALLS
      local ok,why=c:retry(false);assert(not ok and why=='confirmRetry' and #CALLS==writes)
      local ok,why,plan=c:confirmRetry(false);assert(not ok and why=='restoreBots' and #CALLS==writes)
      assert(#plan==1 and plan[1].token=='bot' and plan[1].row.point.x==500 and plan[1].row.awakenings[1]=='alpha')
      c:suspendEdit();local fresh=recreateBot()
      assert(c:participantRecreated('bot','fresh',plan));c:edit();assert(c:resumeBotRetry(plan))
      assert(PAUSED and c:snapshot().retryCount==1 and c:snapshot().participantCount==2)
      assert(fresh.pawn.location.X==500 and fresh.pawn.rotation.Yaw==30 and fresh.progression==478)
      assert(fresh.AttributeSet.Energy.CurrentValue==55 and fresh.cooldownsCleared and not BOT.cooldownsCleared)
      fresh.pawn.location.X=123;assert(c:retry(false));assert(fresh.pawn.location.X==500)
    ''',
    'play_after_recreation_arms_only_the_new_bot_after_native_readiness': r'''
      RULES={{bot_token='bot',trigger_kind='manual',steps={{kind='wait',seconds=.3}}}}
      local armed=0
      ARM_RETRY=function(specs,generation)
       assert(PAUSED and generation==42 and specs[1].bot_token=='fresh' and specs[1].steps[1].seconds==.3)
       armed=armed+1;return true
      end
      local c,pump=removableBot(staged);removeBot(c);RULES={}
      assert(not c:retry(true));local _,_,plan=c:confirmRetry(true)
      c:suspendEdit();local fresh=recreateBot()
      assert(c:participantRecreated('bot','fresh',plan));c:edit()
      local prior=MANUAL_STARTS;assert(c:resumeBotRetry(plan).retrying)
      LOADING=true;assert(not pump() and not pump() and armed==0 and MANUAL_STARTS==prior)
      LOADING=false
      for i=1,16 do if pump()then break end end
      assert(armed==1 and MANUAL_STARTS==prior+1 and not PAUSED and fresh.pawn.location.X==500)
    ''',
    'undo_keeps_prior_edits_and_reverting_them_uses_the_recreated_controller': r'''
      local c=removableBot()
      BOT.progression=800;c:noteSetupEdit('level','bot',800)
      BOT.pawn.location.X=-670;c:noteSetupEdit('position','bot')
      removeBot(c);assert(not c:retry(false));local _,_,abandoned=c:confirmRetry(false)
      c:suspendEdit();local fresh=recreateBot();fresh.progression=800
      assert(c:participantRecreated('bot','fresh'));c:edit()
      fail(function()c:resumeBotRetry(abandoned)end,'expired')
      assert(not c:retry(false) and c:snapshot().retryChanges.count==2);c:cancelRetry()
      fresh.progression=478;c:noteSetupEdit('level','fresh',478)
      assert(not c:retry(false) and c:snapshot().retryChanges.count==1);c:cancelRetry()
      fresh.pawn.location.X=500;c:noteSetupEdit('position','fresh')
      assert(c:retry(false) and PAUSED and c:snapshot().retryCount==1)
    ''',
    'rebind_refuses_existing_actors_incompatible_bots_and_lost_ownership_before_writes': r'''
      local c=removableBot();removeBot(c);c:suspendEdit()
      local fresh=recreateBot();local writes=#CALLS
      local function bind()return c:participantRecreated('bot','fresh')end
      GS.PlayerArray[3]=BOT;fail(bind,'still present');GS.PlayerArray[3]=nil
      fail(function()c:participantRecreated('bot','self')end)
      fresh.bot=false;fail(bind);fresh.bot=true
      fresh.AssignedTeam=1;fail(bind);fresh.AssignedTeam=2
      fresh.pawn.skin=asset('other_skin');fail(bind);fresh.pawn.skin=asset('bot_skin')
      fresh.ChosenCharacterData=asset('other_character');fail(bind);fresh.ChosenCharacterData=asset('bot_character')
      fresh.EquippedTrainings[1]=asset('other');fail(bind,'Awakenings changed');fresh.EquippedTrainings[1]=asset('beta')
      fresh.bUseTutorialGlobalEnergyOverride=true;fail(bind);fresh.bUseTutorialGlobalEnergyOverride=false
      fresh.levelCap=400;fail(bind,'Level limits changed');fresh.levelCap=1000
      fresh.owner.PlayerState=HOST;fail(bind,'ownership changed');fresh.owner.PlayerState=fresh
      fresh.pawn.HasAuthority=function()return false end;fail(bind,'ownership changed')
      fresh.pawn.HasAuthority=function()return true end
      assert(bind() and #CALLS==writes)
    ''',
    'removing_added_bot_cannot_reactivate_old_checkpoint': r'''
      local c=make();c:save();c:edit()
      local extra=makeParticipant('extra',true,-600);GS.PlayerArray[3]=extra;HOST.pawn.location.X=222
      c:start();assert(c:snapshot().retryFromRun and c:snapshot().saved)
      HOST.pawn.location.X=999;c:retry(false);assert(HOST.pawn.location.X==222 and PAUSED)
      GS.PlayerArray=array({BOT,HOST});c:start()
      assert(c:snapshot().retryFromRun)
      c:retry(false);assert(HOST.pawn.location.X==222 and c:snapshot().participantCount==2 and PAUSED)
    ''',
    'removed_or_replaced_bot_never_receives_previous_actor_state': r'''
      local c=make();c:save();c:edit()
      local gone=BOT;GS.PlayerArray[2]=nil;c:start()
      assert(c:snapshot().retryFromRun and c:snapshot().participantCount==1)
      gone.pawn.location.X=17;c:retry(false);assert(PAUSED and gone.pawn.location.X==17)
      local replacement=makeParticipant('bot',true,-350);GS.PlayerArray[2]=replacement
      c:start();replacement.pawn.location.X=-750;c:retry(false)
      assert(PAUSED and replacement.pawn.location.X==-350 and gone.pawn.location.X==17)
    ''',
    'new_character_same_controller_and_new_pawn_receives_its_own_checkpoint': r'''
      local c=make();c:save();c:edit();local old=HOST.pawn
      local replacement=makeParticipant('swapped',false,330)
      HOST.pawn=replacement.pawn;HOST.pawn.PlayerState=HOST;PC.PlayerState=HOST
      replacement.AttributeSet=HOST.AttributeSet
      HOST.AbilitySystemComponent.AvatarActor=HOST.pawn;HOST.ChosenCharacterData=asset('updated')
      c:start();assert(c:snapshot().retryFromRun)
      HOST.pawn.location.X=500;c:retry(false)
      assert(PAUSED and old.location.X==10 and HOST.pawn.location.X==330 and HOST.ChosenCharacterData.name=='updated')
    ''',
    'start_after_manual_save_captures_latest_position': r'''
      local c=make();c:edit();BOT.AssignedTeam=1;c:start();c:retry(false)
      BOT.pawn.location.X=900;c:save();assert(c:snapshot().saved and not c:snapshot().retryFromRun)
      BOT.pawn.location.X=700;c:start();BOT.pawn.location.X=10;c:retry(false)
      assert(BOT.pawn.location.X==700 and PAUSED)
    ''',
    'temporary_run_never_restores_new_actor_after_mid_run_swap': r'''
      local c=make();c:edit();c:start();local n=#CALLS
      GS.PlayerArray[2]=makeParticipant('replacement',true,120)
      fail(function()c:retry(false)end,'Participants changed')
      assert(#CALLS==n and not PAUSED and MANUAL_STARTS==1)
    ''',
    'temporary_run_preserves_held_motion_through_retry_then_start_twice': r'''
      local c=make();CORE.CharacterMovement.Velocity=vec(120,80,0)
      c:edit();c:start()
      for i=1,2 do
        CORE.CharacterMovement.Velocity=vec(900,100,0);c:retry(false)
        assert(PAUSED and c:snapshot().movingCore and CORE.CharacterMovement.Velocity.X==0)
        c:start()
        assert(not PAUSED and c:snapshot().retryFromRun and CORE.CharacterMovement.Velocity.X==120)
      end
    ''',
    'unsupported_transient_capture_releases_without_dispatch_and_preserves_last_start': r'''
      local c=make();c:edit();c:start();c:edit();BOT.AssignedTeam=1;REJECT_CAPTURE='goals';TRACE={}
      c:start();local s=c:snapshot()
      assert(not PAUSED and MANUAL_STARTS==1 and s.canRetry and s.saved and s.retryFromRun and s.startCaptureFailed)
      assert(s.retryUnavailableReason and table.concat(TRACE,' '):find('cannot save goals',1,true))
      local n=#CALLS;fail(function()c:retry(false)end,'Participants');assert(#CALLS==n)
      REJECT_CAPTURE=nil;c:edit();BOT.AssignedTeam=2;c:start()
      assert(c:snapshot().canRetry and c:snapshot().retryFromRun and not c:snapshot().retryUnavailableReason)
    ''',
    'capture_failure_after_held_retry_resumes_velocity_and_preserves_original_checkpoint': r'''
      CORE.CharacterMovement.Velocity=vec(120,80,0)
      local c=make();c:edit();c:start();c:retry(false)
      assert(PAUSED and CORE.CharacterMovement.Velocity.X==0)
      REJECT_CAPTURE='hazards';c:start()
      assert(c:snapshot().startCaptureFailed and not PAUSED and MANUAL_STARTS==1)
      assert(CORE.CharacterMovement.Velocity.X==120 and CORE.CharacterMovement.Velocity.Y==80)
      REJECT_CAPTURE=nil;HOST.pawn.location.X=909;CORE.CharacterMovement.Velocity=vec(5,70,0);c:retry()
      assert(not PAUSED and not c:snapshot().startCaptureFailed and HOST.pawn.location.X==10 and MANUAL_STARTS==2)
      assert(CORE.CharacterMovement.Velocity.X==120 and CORE.CharacterMovement.Velocity.Y==80)
    ''',
    'no_core_or_bot_can_start_and_retry_without_manual_save': r'''
      GS.PlayerArray[2]=nil;GS.CurrentRock=nil;GM.CurrentRock=nil
      local c=make();c:edit();c:start()
      assert(not PAUSED and c:snapshot().saved and c:snapshot().canRetry and c:snapshot().retryFromRun)
      HOST.pawn.location.X=30;c:retry(false);assert(PAUSED and not valid(GS.CurrentRock) and HOST.pawn.location.X==10)
    ''',
    'temporary_capture_after_resume_normalization_and_before_manual_cast': r'''
      local c=make();c:edit()
      ON_CAPTURE=function(kind)
        assert(PAUSED and RULE_ARMS[1]==true and MANUAL_STARTS==0 and #ARENA_CALLS==3)
        assert(ARENA_CALLS[3]=='hazards:stop')
      end
      c:start();assert(c:snapshot().canRetry and not PAUSED and MANUAL_STARTS==1)
    ''',
    'confirmed_bot_layout_clears_preexisting_retry_even_for_identical_bots': r'''
      local c=make();c:save();c:retry(false);assert(PAUSED and c:snapshot().canRetry)
      assert(c:beginBotLayout())
      local s=c:snapshot();assert(PAUSED and s.waiting and not s.saved and not s.canRetry and s.retryCount==0)
      BOT.pawn.location.X=900;c:start();assert(not PAUSED and c:snapshot().retryFromRun)
      BOT.pawn.location.X=555;c:retry(false);assert(PAUSED and BOT.pawn.location.X==900)
    ''',
    'preset_may_not_clear_running_checkpoint_outside_owned_setup': r'''
      local c=make();c:save();c:edit();c:start()
      fail(function() c:beginBotLayout() end,'Pause Setup')
      assert(not PAUSED and c:snapshot().canRetry and c:snapshot().saved)
    ''',
    'automatic_checkpoint_scope_loss_never_starts_manual_actions': r'''
      local c=make();c:edit();ON_CAPTURE=function()REV=REV+1 end
      fail(function()c:start()end,'session changed')
      assert(not c:snapshot().canRetry and not PAUSED and MANUAL_STARTS==0 and STOPPED==2)
    ''',
    'live_hazard_warning_visible_before_save_and_on_both_retry_sources': r'''
      LIVE_HAZARDS=true
      local c=make();c:edit();assert(c:snapshot().retryKeepsHazards)
      c:start();assert(c:snapshot().retryKeepsHazards and c:snapshot().retryFromRun)
      c:retry(false);c:save();assert(c:snapshot().retryKeepsHazards and not c:snapshot().retryFromRun)
      c:start();c:retry(false);assert(PAUSED and c:snapshot().retryKeepsHazards)
    ''',
    'edit_pauses_unsaved_current_scene_without_resetting_players_or_motion': "HOST.pawn.location=vec(777,30,90);CORE.CharacterMovement.Velocity=vec(120,80,0);local c=make();c:edit();assert(PAUSED and c:snapshot().waiting and not c:snapshot().saved and #CALLS==0 and STOPPED==1 and CORE.CharacterMovement.Velocity.X==120);c:start();assert(not PAUSED and HOST.pawn.location.X==777 and CORE.CharacterMovement.Velocity.Y==80 and MANUAL_STARTS==1 and RULE_ARMS[1])",
    'explicit_save_while_paused_replaces_checkpoint_and_does_not_resume': "local c=make();c:save();c:edit();HOST.pawn.location=vec(700,20,90);HOST.progression=800;HOST.AttributeSet.Energy.CurrentValue=88;c:save();assert(PAUSED and c:snapshot().waiting and MANUAL_STARTS==0);c:start();HOST.pawn.location=vec(1,20,90);HOST.progression=100;HOST.AttributeSet.Energy.CurrentValue=0;c:retry(false);assert(PAUSED and HOST.pawn.location.X==700 and HOST.progression==800 and HOST.AttributeSet.Energy.CurrentValue==88)",
    'edited_sequence_cancel_then_start_adopts_recipe_and_confirmed_retry_restores_it': r'''
      RULES={{bot_token='bot',steps={{kind='action',action_slot=1,target_kind='core'}}}}
      local c=make();c:save();c:edit();HOST.pawn.location=vec(999,20,90)
      RULES={{bot_token='bot',steps={{kind='wait',seconds=.5},{kind='action',action_slot=3,target_kind='core'}}}}
      local ok,why=c:retry(false)
      assert(not ok and why=='confirmRetry' and PAUSED and HOST.pawn.location.X==999 and #RULE_ARMS==0)
      c:cancelRetry();c:start()
      assert(RULE_COPIES[1][1].steps[1].seconds==.5 and RULE_COPIES[1][1].steps[2].action_slot==3)
      RULES[1].steps[1].seconds=.8;HOST.pawn.location.X=201
      assert(not c:retry(false) and c:snapshot().retryPending)
      c:confirmRetry(false)
      assert(PAUSED and HOST.pawn.location.X==999 and not RULE_ARMS[2] and RULES[1].steps[1].seconds==.5 and MANUAL_STARTS==1)
      c:start();assert(not PAUSED and RULE_ARMS[3] and RULE_COPIES[3][1].steps[1].seconds==.5 and MANUAL_STARTS==2)
    ''',
    'arena_resume_failure_stops_rules_and_releases_global_pause_even_if_adapter_cleanup_fails': "local c=make();c:edit();ARENA_STOP_FAILURE='goals';fail(function()c:start()end,'arena release rejected');assert(not PAUSED and STOPPED==2 and MANUAL_STARTS==0 and c:snapshot().cleanupPending);ARENA_STOP_FAILURE=nil;c:save();assert(not c:snapshot().cleanupPending and c:snapshot().saved)",
    'suspending_retry_resumes_held_motion_once_and_reediting_does_not_resurrect_it': "CORE.CharacterMovement.Velocity=vec(120,80,0);local c=make();c:save();c:retry(false);assert(CORE.CharacterMovement.Velocity.X==0);assert(c:suspendEdit());assert(not PAUSED and CORE.CharacterMovement.Velocity.X==120 and MANUAL_STARTS==0);CORE.CharacterMovement.Velocity=vec(0,0,0);c:edit();c:start();assert(not PAUSED and CORE.CharacterMovement.Velocity.X==0 and CORE.PreviousVelocity.X==120)",
    'cancelled_retry_does_not_resurrect_held_core_motion_on_new_edit': "CORE.CharacterMovement.Velocity=vec(120,80,0);local c=make();c:save();c:retry(false);assert(c:invalidate('changed'));c:edit();c:start();assert(not PAUSED and CORE.CharacterMovement.Velocity.X==0 and MANUAL_STARTS==1)",
    'arena_phase_failure_releases_global_pause': "local c=make();c:save();ARENA_FAILURE='hazards';fail(function()c:retry(false)end,'arena rejected');assert(not PAUSED and not c:snapshot().canRetry and #RULE_ARMS==0)",
    'stationary_setup_waits_for_start_and_keeps_checkpoint_editable': "local c=make();c:save();c:retry(false);assert(PAUSED and c:snapshot().readyToStart and c:snapshot().canSave);assert(ARENA_CALLS[1]=='pause' and ARENA_CALLS[2]=='goals:restore' and ARENA_CALLS[3]=='hazards:restore');c:start();assert(ARENA_CALLS[4]=='goals:stop' and ARENA_CALLS[5]=='hazards:stop' and ARENA_CALLS[6]=='release' and not PAUSED and MANUAL_STARTS==1)",
    'stop_releases_paused_world': "local c=make();c:save();c:retry(false);c:stop();assert(not PAUSED and not c:snapshot().saved)",
    'retry_restores_two_positions_energy_progression_and_cooldowns': "local c=make();c:save();HOST.pawn.location=vec(700,800,90);BOT.pawn.location=vec(-300,100,90);HOST.progression=900;HOST.AttributeSet.Energy.CurrentValue=0;c:retry(false);assert(HOST.pawn.location.X==10 and BOT.pawn.location.X==500 and HOST.progression==400 and BOT.progression==400 and HOST.AttributeSet.Energy.CurrentValue==55 and HOST.cooldownsCleared and BOT.cooldownsCleared and HOST.AttributeSet.Damage.CurrentValue==0 and not RULE_ARMS[1] and PAUSED);c:start();assert(RULE_ARMS[2] and not PAUSED)",
    'exact_knocked_out_pawn_can_retry': "local c=make();c:save();HOST.pawn.dead=true;BOT.pawn.dead=true;c:retry(false);assert(not HOST.pawn.dead and not BOT.pawn.dead and HOST.pawn.location.X==10 and HOST.progression==400)",
    'dead_pawn_cannot_be_saved': "HOST.pawn.dead=true;local c=make();fail(function()c:save()end);assert(#CALLS==0)",
    'moving_core_waits_for_start_then_restores_velocity': "CORE.CharacterMovement.Velocity=vec(100,200,0);local c=make();c:save();c:retry(false);assert(c:snapshot().readyToStart and CORE.CharacterMovement.Velocity.X==0 and not RULE_ARMS[1]);c:start();assert(CORE.CharacterMovement.Velocity.X==100 and CORE.CharacterMovement.Velocity.Y==200 and RULE_ARMS[2])",
    'core_edit_availability_is_read_only_and_allows_retry_or_start': "CORE.CharacterMovement.Velocity=vec(100,0,0);local c=make();c:save();c:retry(false);CORE.CharacterMovement.Velocity=vec(10,0,0);local n=#CALLS;local s=c:snapshot(true);assert(s.canRetry and s.readyToStart and PAUSED and #CALLS==n);c:retry(false);assert(c:snapshot().readyToStart)",
    'explicit_core_velocity_edit_is_preserved_by_start': "CORE.CharacterMovement.Velocity=vec(100,0,0);local c=make();c:save();c:retry(false);CORE.CharacterMovement.Velocity=vec(10,20,0);c:start();assert(not PAUSED and CORE.CharacterMovement.Velocity.X==10 and CORE.CharacterMovement.Velocity.Y==20 and MANUAL_STARTS==1)",
    'replacement_core_can_start_without_restoring_old_velocity': "CORE.CharacterMovement.Velocity=vec(100,0,0);local c=make();c:save();c:retry(false);CONTROLS:respawnCore();HOST.progression=400;BOT.progression=400;c:start();assert(not PAUSED and CORE.CharacterMovement.Velocity.X==0 and MANUAL_STARTS==1)",
    'no_core_setup_removes_a_later_core': "GS.CurrentRock=nil;GM.CurrentRock=nil;local c=make();c:save();CONTROLS:respawnCore();c:retry(false);assert(GS.CurrentRock==nil and GM.CurrentRock==nil and c:snapshot().readyToStart and PAUSED);c:start();assert(not PAUSED)",
    'missing_core_is_respawned_for_saved_core_setup': "local c=make();c:save();PC:PracticeModeDestroyRock_Server();c:retry(false);assert(valid(GS.CurrentRock) and CORE.location.Z==102)",
    'changed_character_rejects_without_writes': "local c=make();c:save();HOST.ChosenCharacterData=asset('another');fail(function()c:retry(false)end,'configuration changed');local s=c:snapshot(true);assert(#CALLS==0 and STOPPED==0 and s.canRetry and s.unavailableReason)",
    'changed_team_rejects_without_writes': "local c=make();c:save();BOT.AssignedTeam=1;fail(function()c:retry(false)end);assert(#CALLS==0)",
    'changed_awakening_rejects_without_writes': "local c=make();c:save();HOST.EquippedTrainings[1]=asset('training');fail(function()c:retry(false)end,'Awakenings changed');assert(#CALLS==0)",
    'replaced_bot_pawn_rejects_without_writes': "local c=make();c:save();BOT.pawn=makeParticipant('other',true,1).pawn;fail(function()c:retry(false)end);assert(#CALLS==0)",
    'roster_change_rejects_without_writes': "local c=make();c:save();GS.PlayerArray[2]=nil;fail(function()c:retry(false)end,'Participants changed');assert(#CALLS==0)",
    'guest_is_not_authorized': "ROLE='guest';local c=make();fail(function()c:save()end);assert(#CALLS==0)",
    'active_cast_rejects_save_and_retry': "local c=make();c:save();HOST.AbilitySystemComponent.ActivatableAbilities.Items=array({{ActiveCount=1,PendingRemove=false,RemoveAfterActivation=false,NonReplicatedInstances=array(),ReplicatedInstances=array()}});fail(function()c:retry(false)end,'current ability');assert(#CALLS==0)",
    'temporary_active_cast_does_not_cache_disabled_retry': "local c=make();c:save();local generation=c.generation;HOST.AbilitySystemComponent.ActivatableAbilities.Items=array({{ActiveCount=1,PendingRemove=false,RemoveAfterActivation=false,NonReplicatedInstances=array(),ReplicatedInstances=array()}});local s=c:snapshot(true);assert(s.canRetry and s.unavailableReason);HOST.AbilitySystemComponent.ActivatableAbilities.Items=array();assert(c.generation==generation);c:retry(false);assert(c:snapshot().retryCount==1)",
    'delayed_hit_volume_rejects_without_writes': "local c=make();c:save();HOST.DelayedHitVolumes[1]={};fail(function()c:retry(false)end,'delayed abilities');assert(#CALLS==0)",
    'owned_live_creation_refuses_unsupported_capture': "creation();local c=make();fail(function()c:save()end,'creations');assert(#CALLS==0)",
    'unknown_instigator_refuses_capture': "local a=creation();function a:GetInstigatorCharacter()return nil end;local c=make();fail(function()c:save()end,'unknown instigator');assert(#CALLS==0)",
    'disabled_creation_does_not_block_capture': "local a=creation();a.bDisabledAndMarkedForDestruction=true;local c=make();c:save();assert(c:snapshot().saved)",
    'retry_retires_only_owned_attempt_creations_with_native_positive_delay': "local c=make();c:save();local a=creation(HOST);local b=creation(BOT);local other=makeParticipant('other',true,100);local foreign=creation(other);c:retry(false);assert(a.bDisabledAndMarkedForDestruction and b.bDisabledAndMarkedForDestruction and not foreign.bDisabledAndMarkedForDestruction and not RULE_ARMS[1]);c:start();assert(RULE_ARMS[2])",
    'host_creation_is_found_even_with_empty_prediction_registry': "local c=make();c:save();assert(#HOST.PredictedActors==0);local a=creation(HOST);c:retry(false);assert(a.bDisabledAndMarkedForDestruction)",
    'failed_native_disable_stops_before_player_or_core_reset': "local c=make();c:save();creation();DISABLE_REJECT=true;fail(function()c:retry(false)end,'native reset');assert(#CALLS==1 and #RULE_ARMS==0 and not c:snapshot().canRetry)",
    'new_creation_spawned_during_cleanup_is_not_blindly_destroyed': "local c=make();c:save();creation();local new;ON_DISABLE=function()new=creation()end;fail(function()c:retry(false)end,'new creation');assert(#CALLS==1 and not new.bDisabledAndMarkedForDestruction and #RULE_ARMS==0)",
    'current_creation_resumes_but_checkpoint_retry_retires_it': "CORE.CharacterMovement.Velocity=vec(100,0,0);local c=make();c:save();c:retry(false);local a=creation();local s=c:snapshot(true);assert(s.canRetry and s.readyToStart);c:start();assert(not a.bDisabledAndMarkedForDestruction);c:retry(false);assert(c:snapshot().readyToStart and a.bDisabledAndMarkedForDestruction)",
    'level_edit_becomes_checkpoint_at_start': "local c=make();c:save();c:retry(false);HOST.progression=777;c:start();assert(not PAUSED and HOST.progression==777 and #RULE_ARMS==2);HOST.progression=500;c:retry(false);assert(HOST.progression==777)",
    'energy_edit_becomes_checkpoint_at_start': "local c=make();c:save();c:retry(false);HOST.AttributeSet.Energy.CurrentValue=99;c:start();assert(not PAUSED and HOST.AttributeSet.Energy.CurrentValue==99);HOST.AttributeSet.Energy.CurrentValue=42;c:retry(false);assert(HOST.AttributeSet.Energy.CurrentValue==99)",
    'position_edit_becomes_checkpoint_at_start': "local c=make();c:save();c:retry(false);BOT.pawn.location.X=700;c:start();assert(not PAUSED and BOT.pawn.location.X==700);BOT.pawn.location.X=314;c:retry(false);assert(BOT.pawn.location.X==700)",
    'facing_edit_becomes_checkpoint_at_start': "local c=make();c:save();c:retry(false);BOT.pawn.rotation.Yaw=100;c:start();assert(not PAUSED and BOT.pawn.rotation.Yaw==100);BOT.pawn.rotation.Yaw=41;c:retry(false);assert(BOT.pawn.rotation.Yaw==100)",
    'equivalent_wrapped_facing_is_accepted': "local c=make();c:save();c:retry(false);BOT.pawn.rotation.Yaw=-330;c:start();assert(not PAUSED and RULE_ARMS[2])",
    'current_damage_is_preserved_when_resuming': "local c=make();c:save();c:retry(false);HOST.AttributeSet.Damage.CurrentValue=10;c:start();assert(not PAUSED and HOST.AttributeSet.Damage.CurrentValue==10)",
    'current_movement_is_preserved_when_resuming': "local c=make();c:save();c:retry(false);BOT.pawn.CharacterMovement.Velocity=vec(100,0,0);c:start();assert(not PAUSED and BOT.pawn.CharacterMovement.Velocity.X==100)",
    'overtime_edit_becomes_checkpoint_at_start': "local c=make();c:save();c:retry(false);CONTROLS:setOvertime(true);c:start();assert(not PAUSED and GS.CurrentMatchIntensity==1);CONTROLS:setOvertime(false);c:retry(false);assert(GS.CurrentMatchIntensity==1)",
    'cooldowns_changed_while_held_retry_preserves_editor_until_explicit_start': "local c=make();c:save();c:retry(false);GM.bCoolDownsDisabled=true;GS.bCoolDownsDisabled=true;local n=#CALLS;local arena=#ARENA_CALLS;fail(function()c:retry(false)end,'Practice options changed');assert(PAUSED and c:snapshot().canSave and c:snapshot().canRetry and not c:snapshot().error and #CALLS==n and #ARENA_CALLS==arena);c:start();assert(not PAUSED and MANUAL_STARTS==1)",
    'active_cast_while_held_retry_preserves_editor_until_explicit_start': r'''
      local c=make();c:save();c:retry(false)
      HOST.AbilitySystemComponent.ActivatableAbilities.Items=array({{ActiveCount=1,PendingRemove=false,
        RemoveAfterActivation=false,NonReplicatedInstances=array(),ReplicatedInstances=array()}})
      local n=#CALLS;local arena=#ARENA_CALLS
      fail(function()c:retry(false)end,'current ability')
      local s=c:snapshot()
      assert(PAUSED and s.canSave and s.canRetry and not s.error and #CALLS==n and #ARENA_CALLS==arena)
      c:start();assert(not PAUSED and MANUAL_STARTS==0 and c:snapshot().startCaptureFailed)
      HOST.AbilitySystemComponent.ActivatableAbilities.Items=array()
      c:retry();assert(not PAUSED and MANUAL_STARTS==1 and c:snapshot().canRetry)
    ''',
    'rejected_recipe_preserves_native_pause_core_hold_and_arena_checkpoint': r'''
      CORE.CharacterMovement.Velocity=vec(100,200,0)
      local c=make();c:save();c:retry(false);HOST.pawn.location.X=777
      local writes=#CALLS;local arena=#ARENA_CALLS;local stopped=STOPPED;local arms=#RULE_ARMS
      RECIPE_ERROR=true
      for _,action in ipairs({'start','save','retry'})do
        fail(function()c[action](c)end,'Review this bot')
        local s=c:snapshot();assert(PAUSED and s.waiting and s.saved and s.canRetry and not s.error and not s.cleanupPending)
        assert(#CALLS==writes and #ARENA_CALLS==arena and STOPPED==stopped and #RULE_ARMS==arms and MANUAL_STARTS==0)
        assert(HOST.pawn.location.X==777 and CORE.CharacterMovement.Velocity.X==0)
      end
      RECIPE_ERROR=false;RULES={{bot_token='bot',steps={{kind='wait',seconds=.7}}}}
      assert(not c:retry(false) and c:snapshot().retryPending)
      c:confirmRetry(false);assert(PAUSED and HOST.pawn.location.X==10 and #RULE_COPIES[#RULE_COPIES]==0)
      c:start();assert(not PAUSED and CORE.CharacterMovement.Velocity.X==100 and CORE.CharacterMovement.Velocity.Y==200 and MANUAL_STARTS==1)
    ''',
    'save_normalization_failure_releases_global_pause_and_keeps_checkpoint_faulted': r'''
      local c=make();c:save();c:retry(false);ARENA_STOP_FAILURE='hazards'
      fail(function()c:save()end,'arena release rejected')
      local s=c:snapshot();assert(not PAUSED and s.saved and not s.waiting and not s.canRetry and s.error and s.cleanupPending and MANUAL_STARTS==0)
      assert(STOPPED==2 and #RULE_ARMS==1)
      ARENA_STOP_FAILURE=nil;c:save();assert(c:snapshot().canRetry and not c:snapshot().cleanupPending and not c:snapshot().error)
    ''',
    'save_capture_refusal_after_normalization_cleans_up_instead_of_leaving_partial_hold': r'''
      local c=make();c:save();c:retry(false);creation()
      fail(function()c:save()end,'creations')
      local s=c:snapshot();assert(not PAUSED and s.saved and not s.waiting and not s.canRetry and s.error and not s.cleanupPending)
      assert(STOPPED==2 and #RULE_ARMS==1 and MANUAL_STARTS==0)
    ''',
    'blocked_teleport_stops_before_rule_arm': "local c=make();c:save();PLACE_FAIL='bot';fail(function()c:retry(false)end,'position is blocked');assert(#RULE_ARMS==0 and not c:snapshot().canRetry and STOPPED==2)",
    'scope_change_after_native_respawn_cannot_continue': "local c=make();c:save();ON_RESPAWN=function()ROLE='guest'end;fail(function()c:retry(false)end);assert(#RULE_ARMS==0)",
    'same_world_stop_during_respawn_cancels_all_later_native_writes': "local c=make();c:save();ON_RESPAWN=function()assert(c:stop('cancelled by native callback'))end;fail(function()c:retry(false)end,'reset was cancelled');assert(table.concat(CALLS,',')=='spawncore,respawn:self' and #RULE_ARMS==0 and not PAUSED)",
    'same_world_invalidate_during_respawn_cancels_but_allows_new_save': "local c=make();c:save();ON_RESPAWN=function()assert(c:invalidate('configuration changed'))end;fail(function()c:retry(false)end,'reset was cancelled');assert(table.concat(CALLS,',')=='spawncore,respawn:self' and not PAUSED);ON_RESPAWN=nil;c:save();assert(c:snapshot().canRetry)",
    'cancellation_inside_core_stop_prevents_velocity_release': "CORE.CharacterMovement.Velocity=vec(100,0,0);local c=make();c:save();c:retry(false);ON_CORE_STOP=function()c:stop('cancel during native movement')end;fail(function()c:start()end,'reset was cancelled');assert(CORE.CharacterMovement.Velocity.X==0 and CORE.PreviousVelocity.X==0 and not PAUSED)",
    'cancellation_in_goal_restore_prevents_hazard_and_pawn_writes': "local c=make();c:save();ON_ARENA_RESTORE=function(kind)if kind=='goals'then c:stop('goal callback cancelled')end end;fail(function()c:retry(false)end,'reset was cancelled');assert(table.concat(CALLS,',')=='spawncore' and not PAUSED);for _,v in ipairs(ARENA_CALLS)do assert(v~='hazards:restore')end",
    'cancellation_in_goal_resume_prevents_successful_start': "local c=make();c:save();c:retry(false);ON_ARENA_STOP=function(kind)if kind=='goals'then ON_ARENA_STOP=nil;c:stop('goal resume cancelled')end end;fail(function()c:start()end,'reset was cancelled');assert(not PAUSED and MANUAL_STARTS==0 and not c:snapshot().saved)",
    'native_adapter_guards_share_the_transaction_cancellation': "local c=make();c:save();ON_ARENA_RESTORE=function(kind)if kind=='goals'then c:stop('cancel inside goal setter');fail(NATIVE_CONTEXT,'reset was cancelled')end end;fail(function()c:retry(false)end,'reset was cancelled');assert(not PAUSED)",
    'core_flip_capture_refused': "CORE.CurrentRockMode=5;local c=make();fail(function()c:save()end,'Core Flip');assert(#CALLS==0)",
    'energy_option_change_refuses_stale_setup': "local c=make();c:save();HOST.bUseTutorialGlobalEnergyOverride=true;fail(function()c:retry(false)end);assert(#CALLS==0)",
    'overtime_restores_through_existing_adapter': "GS.CurrentMatchIntensity=1;GM.CurrentMatchIntensity=1;local c=make();c:save();GS.CurrentMatchIntensity=0;GM.CurrentMatchIntensity=0;c:retry(false);assert(GS.CurrentMatchIntensity==1 and GM.CurrentMatchIntensity==1)",
    'twenty_native_retries_do_not_accumulate_progression_or_drift': "local c=make();c:save();for i=1,20 do HOST.pawn.location=vec(i,100,90);c:retry(false)end;assert(HOST.progression==400 and BOT.progression==400 and HOST.pawn.location.X==10 and BOT.pawn.location.X==500 and c:snapshot().retryCount==20)",
}
results=[]
for name,body in CASES.items():
    lua=LuaRuntime(unpack_returned_tuples=True)
    try:
        lua.execute(SETUP)
        lua.globals().DOMAIN=lua.execute(DOMAIN.read_text(encoding='utf-8-sig'))
        lua.globals().MODULE=lua.execute(PATH.read_text(encoding='utf-8-sig'))
        lua.execute(body)
        results.append({'name':name,'passed':True})
    except Exception as exc:
        results.append({'name':name,'passed':False,'error':str(exc)})
receipt={'source':str(PATH.relative_to(ROOT)),'sha256':hashlib.sha256(PATH.read_bytes()).hexdigest(),
         'passed':sum(x['passed'] for x in results),'total':len(results),'cases':results}
print(json.dumps(receipt,indent=2))
raise SystemExit(0 if receipt['passed']==receipt['total'] else 1)
