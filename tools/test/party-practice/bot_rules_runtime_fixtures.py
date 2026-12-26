"""Actual runtime+domain with native-style actors; no game/editor/network access."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_bot_runtime.lua'
DOMAIN = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_bot_rules.lua'
SETUP = r'''
NEXT=100;REGISTRY={};CALLS={};ROLE='host';REVISION=17;PARTY='host,guest';HELPERS={};HOOKS={};GAME_THREAD=false
function IsInGameThread()return GAME_THREAD end
function called(s)CALLS[#CALLS+1]=s end
function word(s)return {ToString=function()return s end}end
function array(t)t.GetArrayNum=function(self)return #self end;return t end
function capsule()
 local result=object('capsule'..NEXT,'CapsuleComponent');result.height=90
 function result:GetScaledCapsuleHalfHeight()return self.height end
 return result
end
function object(name,kind)
 NEXT=NEXT+1
 local o={address=NEXT,name=name,kind=kind,valid=true,authority=true}
 function o:IsValid()return self.valid end
 function o:GetAddress()return self.address end
 function o:GetFullName()return self.kind..' '..self.name end
 function o:GetWorld()return self.world or WORLD end
 function o:IsActorBeingDestroyed()return self.destroying==true end
 function o:HasAuthority()return self.authority end
 function o:GetOwner()return self.owner end
 function o:IsFullyInitialized()return self.ready~=false end
 function o:IsDead()return self.dead==true end
 function o:IsBotControlled()return self.PlayerState.bot end
 function o:K2_GetActorLocation()return self.position or {X=10,Y=20,Z=92}end
 function o:K2_GetActorRotation()return {Yaw=self.yaw or 0}end
 REGISTRY[name]=o
 return o
end
WORLD=object('world','World');WORLD.NetDriver=object('driver','NetDriver')
PC=object('host','PlayerController_Practice_C')
function PC:IsLocalController()return true end
function PC:IsInPracticeGameMode()return PRACTICE~=false end
GS=object('gs','GameState_Tutorial_C');GS.CurrentMatchPhase=5
GM=object('gm','GameMode_Practice_C')
INSTANCE=object('instance','GameInstance');INSTANCE.ReferencedObjects=array({})
CLASS_PATH='/Game/Mods/OSPlusDebugPracticeBotRules/ModActor.ModActor_C'
CLASS=object(CLASS_PATH,'BlueprintGeneratedClass')
function CLASS:IsAnyClass()return true end
ABILITY_CLASS=object('/Script/Prometheus.PMGameplayAbility','Class')
function abilitySlots(pawn,name)
 pawn.abilities={}
 for slot=1,5 do
  local ability=object(name..'Ability'..slot,'PMGameplayAbility');ability.InputCastType=1
  ability.TargetingInfo={TargetingMode=0,TargetingShape=0,ForwardPositionOffset=0,bIgnoreSizeForwardOffset=true,
   bUseCreationLogic=false,bAffectedByCharacterSize=true,bUseAbilityRangeForIndicators=false}
  ability.hitSize={X=600,Y=200,Z=0}
  function ability:GetTargetingBasedHitVolumeSize(current,modifiers)
   called('range_geometry');assert(current==pawn and modifiers==true);return self.hitSize
  end
  function ability:IsA(base)return base==ABILITY_CLASS and self.kind=='PMGameplayAbility' end
  pawn.abilities[slot]=ability
 end
 function pawn:GetAbilityCDOFromSlot(slot)called('ability');return self.abilities[slot] end
end
function player(token,bot)
 local ps=object(token..'PS','PMPlayerState');ps.bot=bot
 local controller=object(token..'PC',bot and 'PMAIController' or 'PlayerController_Practice_C')
 local pawn=object(token..'Pawn','PMCharacter')
 abilitySlots(pawn,token)
 pawn.CapsuleComponent=capsule()
 pawn.CharacterMovement=object(token..'Movement','CharacterMovementComponent');pawn.CharacterMovement.owner=pawn
 controller.PlayerState=ps;controller.Pawn=pawn;ps.owner=controller;ps.pawn=pawn;pawn.PlayerState=ps;pawn.controller=controller
 function controller:K2_GetPawn()return self.Pawn end
 function ps:GetPawn()return self.pawn end
 function ps:IsABot()return self.bot end
 function pawn:GetController()return self.controller end
 ps.AbilitySystemComponent=object(token..'ASC','PMAbilitySystemComponent')
 ps.AbilitySystemComponent.OwnerActor=ps;ps.AbilitySystemComponent.AvatarActor=pawn
 ps.AbilitySystemComponent.ActivatableAbilities={Items=array({{ActiveCount=0,PendingRemove=false,RemoveAfterActivation=false,
  ReplicatedInstances=array({}),NonReplicatedInstances=array({})}})}
 return {ps=ps,controller=controller,pawn=pawn}
end
ROSTER={self=player('self',false),guest=player('guest',false),bot1=player('bot1',true),bot2=player('bot2',true)}
CORE=object('core','PMRock');GS.CurrentRock=CORE
function StaticFindObject(path)if ON_FIND then ON_FIND(path)end;return REGISTRY[path]end
function FindAllOf()error('Global scans prohibited')end
function LoopAsync()error('Idle polling prohibited')end
function RegisterHook(name,callback)called('hook');HOOK=callback;HOOKS[name]=callback end
local gameplay={}
function gameplay:GetTimeSeconds(w)assert(w==WORLD);called('clock');return GAME_TIME or 0 end
function gameplay:BeginDeferredActorSpawnFromClass(w,cls,transform,collision,owner)
 called('spawn');local actor=object('helper'..NEXT,'ModActor_C');actor.world=w;actor.owner=owner
 function actor:GetClass()return CLASS end
 function actor:OSPlus_Configure(pc,pawn,epoch)
  called('configure');self.Epoch=epoch;self.Bot=pawn;self.ConfiguredBot=pawn;self.ConfiguredController=pc
  self.Active=CONFIGURE_REJECT~=true;self.Configured=self.Active;self.bReplicates=false
  return self.Configured
 end
 actor.CastCount=0
 function actor:OSPlus_Cast(slot,x,y,z,target,input,recast,combo)
  called('cast');self.LastCastAccepted=CAST_REJECT~=true
  if not BLOCK_HELPER then self.CastCount=self.CastCount+1 end
  self.LastCommand={slot=slot,x=x,y=y,z=z,target=target,input=input,recast=recast,combo=combo,bot=self.Bot}
  if ON_CAST then ON_CAST(self)end
  return self.LastCastAccepted
 end
 function actor:OSPlus_Place(x,y,z,yaw)
  called('place');self.LastPlaceSucceeded=PLACE_REJECT~=true
  if self.LastPlaceSucceeded then self.Bot.position={X=x,Y=y,Z=z};self.Bot.yaw=yaw end
  if ON_PLACE then ON_PLACE(self)end
  return self.LastPlaceSucceeded
 end
 function actor:OSPlus_Schedule(seconds,generation)called('schedule');self.delay=seconds;self.generation=generation;self.ScheduledGeneration=generation;return true end
 function actor:OSPlus_ArmRange(core,generation,slot,shape,x,y,offset,lead)
  called('range_arm');self.RangeCore=core;self.RangeGeneration=generation;self.RangeSlot=slot;self.RangeShape=shape
  self.RangeSizeX=x;self.RangeSizeY=y;self.RangeForwardOffset=offset;self.RangeLeadSeconds=lead
  self.RangeActive=RANGE_REJECT~=true;self.RangeInside=false;self.RangeWarning=false;self.RangeEpisode=0;self.RangeRevision=1
  if ON_RANGE_ARM then ON_RANGE_ARM(self)end
  return self.RangeActive
 end
 function actor:OSPlus_StopRange()called('range_stop');self.RangeActive=false;self.RangeWarning=false;return true end
 function actor:OSPlus_RangeContains(point,origin,dir)
  called('contains')
  local dx,dy=point.X-origin.X,point.Y-origin.Y
  local x,y=dx*dir.X+dy*dir.Y-self.RangeForwardOffset,dy*dir.X-dx*dir.Y
  if self.RangeShape==1 then return x*x+y*y<=self.RangeSizeX*self.RangeSizeX end
  return math.abs(x)<=self.RangeSizeX and math.abs(y)<=self.RangeSizeY
 end
 function actor:IsActorTickEnabled()return self.tick==true end
 function actor:OSPlus_StartMove(x,y,z,generation)
  called('move');self.MoveGeneration=generation;self.MoveDestination={x=x,y=y,z=z};self.MoveActive=MOVE_REJECT~=true;self.tick=self.MoveActive
  if ON_MOVE then ON_MOVE(self)end;return self.MoveActive
 end
 function actor:OSPlus_StopMove()called('move_stop');self.MoveActive=false;self.tick=false;return true end
 function actor:OSPlus_Cancel()called('cancel');self.Active=false;self.RangeActive=false;self.RangeWarning=false;self.MoveActive=false;self.tick=false end
 function actor:K2_DestroyActor()called('destroy');self.destroying=true end
 HELPERS[#HELPERS+1]=actor
 return actor
end
function gameplay:FinishSpawningActor(actor)called('finish');return actor end
package.preload.UEHelpers=function()return {GetGameplayStatics=function()return gameplay end}end
function count(name)local n=0;for _,v in ipairs(CALLS)do if v==name then n=n+1 end end;return n end
function make()
 return MODULE.new({
  valid=function(o)return o and o.valid==true and not o.destroying end,
  context=function()return WORLD,PC,GM,GS,ROLE,REVISION end,
  partyIdentity=function()return PARTY end,
  controls=function()return {resolveTarget=function(_,token)
   local r=assert(ROSTER[token],'Roster expired');return WORLD,PC,GM,GS,r.ps,r.controller,r.pawn,ROLE,REVISION
  end}end,
  loadClass=function(path)called('load');if ON_LOAD then ON_LOAD()end;return CLASS end,
  instance=function()return INSTANCE end,
  log=function(message)if TRACE then TRACE[#TRACE+1]=message end end})
end
function spec(bot,trigger)
 return {bot_token=bot or 'bot1',action_slot=2,target_kind='participant',target_token='self',
  trigger_kind=trigger or 'manual',trigger_token='guest',trigger_slot=3,delay=0}
end
function rangeSpec(bot,trigger)
 local s=spec(bot,trigger or 'core_enter');s.target_kind='core';s.range_slot=s.action_slot;s.exit_lead=.15;return s
end
function rangeConfigured(trigger)
 local c=make();c:configure(rangeSpec('bot1',trigger));c:arm('bot1');return c,HELPERS[1]
end
function reactive(style,delay,token)
 local s=rangeSpec(token);s.ai=style or 1;s.delay=delay or 0;s.action_slot=1;s.range_slot=1
 return s
end
function practiceReturn(style,delay)
 GAME_THREAD=true;local c=make()
 ROSTER.self.pawn.position={X=610,Y=20,Z=92}
 ROSTER.self.pawn.CharacterMovement.Velocity={X=0,Y=0,Z=0}
 CORE.position={X=95,Y=20,Z=101}
 c:configure(reactive(style,delay));assert(c:arm('bot1'))
 return c,HELPERS[1]
end
function edge(c,h,kind,revision,core)
 h.RangeRevision=revision or h.RangeRevision+1
 if kind==1 then h.RangeInside=true;h.RangeEpisode=h.RangeEpisode+1;h.RangeWarning=false
 elseif kind==2 then h.RangeInside=true;h.RangeWarning=true;if h.RangeEpisode==0 then h.RangeEpisode=1 end
 elseif kind==3 then h.RangeInside=false;h.RangeWarning=false
 elseif kind==4 then h.RangeWarning=false end
 -- Exercise the registered bridge with the saved Blueprint's parameter order,
 -- not the internal Lua method's more convenient semantic argument order.
 HOOKS[CLASS_PATH..':OSPlus_RangeEvent'](h,h.RangeGeneration,h.RangeEpisode,kind,h.RangeRevision,core or h.RangeCore)
end
function committedAbility(token,slot)
 local actor=object(token..'Commit'..NEXT,'PMGameplayAbility')
 actor.ps=ROSTER[token].ps;actor.pawn=ROSTER[token].pawn;actor.AbilitySlot=slot
 function actor:IsA(base)return base==ABILITY_CLASS and self.kind=='PMGameplayAbility' end
 function actor:GetOwningPlayerState()return self.ps end
 function actor:GetOwningCharacter()return self.pawn end
 return actor
end
function failed(fn)local ok,why=pcall(fn);assert(not ok,'Expected rejection');return tostring(why)end
function configured(trigger)local c=make();c:configure(spec('bot1',trigger));return c end
function row(c,token)
 for _,v in ipairs(c:snapshot().rules)do if v.bot_token==(token or 'bot1')then return v end end
end
function replace(token)
 local r=ROSTER[token];local pawn=object(token..'Replacement'..NEXT,'PMCharacter')
 abilitySlots(pawn,token..'Replacement')
 pawn.CapsuleComponent=capsule()
 pawn.PlayerState=r.ps;pawn.controller=r.controller
 function pawn:GetController()return self.controller end
 r.pawn=pawn;r.ps.pawn=pawn;r.controller.Pawn=pawn;r.ps.AbilitySystemComponent.AvatarActor=pawn
 return pawn
end
'''

CASES = {
    'prepared_retry_rules_cannot_arm_after_an_edit': r"""
        local c=make();local s=rangeSpec()
        local accepted,generation=c:restoreRules({s},false)
        assert(accepted and generation and count('range_arm')==0)
        c:configure(spec())
        failed(function()c:armRestoredRules({s},generation)end)
        assert(count('range_arm')==0 and count('cast')==0)
    """,
    'prepared_group_arms_only_once_with_the_same_live_members': r"""
        local c=make();local specs={rangeSpec()}
        local _,generation=c:restoreRules(specs,false)
        assert(c:armRestoredRules(specs,generation) and count('range_arm')==1)
        failed(function()c:armRestoredRules(specs,generation)end)
        assert(count('range_arm')==1 and count('cast')==0)
    """,
    'prepared_group_arm_failure_retires_siblings': r"""
        local c=make();local specs={rangeSpec('bot1'),rangeSpec('bot2')}
        local _,generation=c:restoreRules(specs,false)
        ON_RANGE_ARM=function(h)if h.ConfiguredBot==ROSTER.bot2.pawn then h.RangeActive=false end end
        failed(function()c:armRestoredRules(specs,generation)end)
        assert(count('range_arm')==2 and count('cast')==0 and next(c.ranges)==nil)
    """,
    'scripted_native_rejection_logs_matching_slot_without_recasting': r'''
        TRACE={};CAST_REJECT=true
        local p=ROSTER.bot1
        local cooldown=object('GE_BlastCooldown','BlueprintGeneratedClass')
        p.pawn.abilities[3].CooldownGameplayEffectClass=cooldown
        p.ps.AbilityChargesInfos=array({{Slot=1},{Slot=3,CurrentCharges=0,MaxCharges=1,CurrentRechargeTime=7.75}})
        function p.ps.AbilitySystemComponent:GetGameplayEffectCount(effect,source,ongoing)
          assert(effect==cooldown and self==source and ongoing==false);return 1
        end
        local c=make();local s=spec();s.action_slot=3;c:configure(s);c:run('bot1');c:pump()
        assert(table.concat(TRACE,' '):find('slot=3 native_attempt=true own_cooldown_effects=1 slot_charges=0/1@7.750s',1,true))
        assert(count('cast')==1 and row(c).accepted==false)
    ''',
    'precondition_rejection_logged_separately_from_native_attempt': r'''
        TRACE={};CAST_REJECT=true;BLOCK_HELPER=true
        ROSTER.bot1.ps.AbilityChargesInfos=array({})
        local c=configured();c:run('bot1');c:pump()
        assert(table.concat(TRACE,' '):find('native_attempt=false',1,true))
        assert(count('cast')==1 and row(c).accepted==false)
    ''',
    'coordinator_may_serve_a_missing_core_but_must_never_bind_a_remote_one': r'''
        local c=make();local script=rangeSpec('bot1')
        GS.CurrentRock=nil
        failed(function()c:validateStart({script})end)
        local ready,needs=c:validateStart({script},true)
        assert(ready and needs and count('range_arm')==0)
        GS.CurrentRock=CORE;function CORE:HasAuthority()return false end
        failed(function()c:validateStart({script},true)end)
        assert(count('range_arm')==0)
    ''',
    'reactive_can_start_and_retry_without_core_until_first_serve': r"""
        GS.CurrentRock=nil;local c,h=practiceReturn(1,.18)
        local saved=c:captureRules()
        local ok,required=c:validateStart(saved);assert(ok and not required)
        assert(not next(c.ranges) and row(c).detail=='Waiting for the next Core')
        c:restoreRules(saved,false);assert(not c.reactive and row(c).state=='disarmed')
        c:restoreRules(saved,true);c:runManualRules();c:coreChanged();c:pump()
        assert(c.reactive and row(c).state=='armed' and not next(c.timers))
        for i=1,200 do c:pump()end
        assert(count('range_arm')==0 and count('cast')==0)
        GS.CurrentRock=CORE;c:coreChanged();c:pump()
        assert(h.RangeActive and count('range_arm')==1 and count('cast')==0)
        edge(c,h,1);c:timerElapsed(h,h.generation)
        assert(count('cast')==1 and h.LastCommand.target==CORE)
    """,
    'mixed_setup_preserves_immediate_script_core_preflight': r"""
        GS.CurrentRock=nil;local c=make()
        local a=reactive(2,.15);local b=rangeSpec('bot2')
        failed(function()c:validateStart({a,b})end)
        failed(function()c:validateStart({b,a})end)
        b.trigger_kind='manual';failed(function()c:validateStart({a,b})end)
        b.delay=.2;local ok,required=c:validateStart({a,b});assert(ok and not required)
        b.delay=0;GS.CurrentRock=CORE;ok,required=c:validateStart({a,b});assert(ok and required)
    """,
    'reactive_wait_for_serve_manual_stop_is_final': r"""
        GS.CurrentRock=nil;local c,h=practiceReturn(2)
        c:coreChanged();c:stopRules('Stopped');GS.CurrentRock=CORE;c:pump()
        c:coreChanged();c:pump()
        assert(not c.reactive and not h.RangeActive and row(c).state=='disarmed')
    """,
    'return_to_host_repeats_only_on_new_entries': r"""
        local c,h=practiceReturn();assert(c.reactive and row(c).state=='armed' and count('cast')==0)
        edge(c,h,1);assert(count('cast')==1 and row(c).state=='armed' and h.RangeActive)
        local cmd=h.LastCommand
        assert(cmd.slot==1 and cmd.target==CORE and cmd.x==610 and cmd.y==20 and cmd.z==92)
        c:observeRange(h,h.RangeGeneration,CORE,h.RangeEpisode,1,h.RangeRevision)
        assert(count('cast')==1)
        edge(c,h,3);ROSTER.self.pawn.position.Y=100;edge(c,h,1)
        assert(count('cast')==2 and h.LastCommand.y==100 and count('range_arm')==1 and not next(c.timers))
        c:stopRule('bot1','Stopped');edge(c,h,1);assert(count('cast')==2 and not h.RangeActive and not c.reactive)
    """,
    'mixed_angles_vary_and_stay_bounded_without_touching_shared_random': r"""
        math.random=function()error('Shared random stream')end
        local c,h=practiceReturn(2);local sides={}
        for i=1,25 do
            edge(c,h,1);local x,y=h.LastCommand.x-10,h.LastCommand.y-20
            local deg=math.deg(math.atan(y,x));assert(math.abs(deg)>8.9 and math.abs(deg)<23.1)
            sides[math.floor(deg+.5)]=true;edge(c,h,3)
        end
        assert(count('cast')==25 and next(sides,next(sides)))
    """,
    'read_host_lateral_motion_at_reaction_time': r"""
        local c,h=practiceReturn(3,.15);local v=ROSTER.self.pawn.CharacterMovement.Velocity
        for _,speed in ipairs({300,-300,150})do
            edge(c,h,1);v.Y=speed;c:timerElapsed(h,h.generation)
            assert((h.LastCommand.y-20)*speed<0)
            edge(c,h,3)
        end
        assert(count('cast')==3 and row(c).state=='armed')
    """,
    'narrow_footprint_uses_reachable_heading_or_skips_miss': r"""
        ROSTER.bot1.pawn.abilities[1].hitSize.Y=20
        local c,h=practiceReturn(2);ROSTER.self.pawn.position.Y=620
        edge(c,h,1);assert(count('cast')==1 and h.LastCommand.x==95 and h.LastCommand.y==20)
        edge(c,h,3);CORE.position.X=900;edge(c,h,1)
        assert(count('cast')==1 and row(c).detail=='Core left before reaction')
    """,
    'wait_for_fresh_contact_if_core_leaves_before_reaction': r"""
        local c,h=practiceReturn(1,.18);edge(c,h,1)
        assert(row(c).state=='scheduled' and h.delay==.18 and count('cast')==0)
        edge(c,h,3);c:timerElapsed(h,h.generation)
        assert(count('cast')==0 and row(c).detail=='Core left before reaction' and row(c).state=='armed')
        edge(c,h,1);c:timerElapsed(h,h.generation);c:timerElapsed(h,h.generation)
        assert(count('cast')==1 and row(c).state=='armed' and h.RangeActive)
    """,
    'rapid_reentry_replaces_pending_reaction_without_retiring_native_observer': r"""
        local c,h=practiceReturn(1,1);edge(c,h,1)
        for i=1,20 do
            local old=h.generation
            edge(c,h,3);edge(c,h,1)
            assert(h.generation~=old and h.RangeActive and h.delay==1)
            c:timerElapsed(h,old)
        end
        assert(count('cancel')==0 and count('cast')==0 and count('schedule')==21)
        c:timerElapsed(h,h.generation);assert(not next(c.timers) and count('cast')==1)
    """,
    'new_entry_before_fallback_drain_replaces_queued_timer': r"""
        local c,h=practiceReturn(1,.2);edge(c,h,1);GAME_THREAD=false
        local old=h.generation;c:timerElapsed(h,old);edge(c,h,3);edge(c,h,1);c:pump()
        assert(count('cast')==0 and h.generation~=old and row(c).state=='scheduled')
        c:timerElapsed(h,h.generation);c:pump();assert(count('cast')==1)
    """,
    'busy_or_rejected_return_never_forces_or_retries_a_native_cast': r"""
        local c,h=practiceReturn()
        local slot=ROSTER.bot1.ps.AbilitySystemComponent.ActivatableAbilities.Items[1]
        slot.ActiveCount=1;edge(c,h,1);slot.ActiveCount=0
        assert(count('cast')==0 and row(c).detail=='Return blocked')
        CAST_REJECT=true;edge(c,h,3);edge(c,h,1);CAST_REJECT=false
        assert(row(c).detail=='Return blocked' and count('cast')==1 and count('schedule')==0 and not c.castFailure)
        edge(c,h,3);edge(c,h,1);assert(count('cast')==2 and row(c).detail=='Return accepted')
    """,
    'temporarily_unavailable_host_does_not_retire_drill': r"""
        local c,h=practiceReturn();local host=ROSTER.self
        ROSTER.self=nil;edge(c,h,1);assert(row(c).detail=='Return blocked' and not h.LastCommand)
        ROSTER.self=host;host.pawn.dead=true;edge(c,h,3);edge(c,h,1)
        assert(row(c).state=='armed' and not h.LastCommand)
        host.pawn.dead=false;edge(c,h,3);edge(c,h,1);assert(count('cast')==1)
    """,
    'stop_from_cast_hook_never_rearms': r"""
        local c,h=practiceReturn()
        ON_CAST=function()c:stopRule('bot1','Edited')end
        edge(c,h,1);assert(not h.RangeActive and row(c).state=='disarmed')
        edge(c,h,1);assert(count('cast')==1 and not next(c.ranges))
    """,
    'return_does_not_scan_or_start_timers_during_idle': r"""
        local c,h=practiceReturn(3,.2);CALLS={}
        for i=1,200 do c:pump();c:snapshot()end
        assert(#CALLS==0 and row(c).state=='armed')
    """,
    'retry_restores_reactive_rule_without_running_suspended_steps': r"""
        local c,h=practiceReturn(2,.37);local specs=c:captureRules()
        specs[1].ui={steps={{kind='wait',seconds=15}}}
        edge(c,h,1);local stale=h.generation;c:restoreRules(specs,false);c:timerElapsed(h,stale)
        assert(not h.RangeActive and row(c).state=='disarmed' and not next(c.timers))
        c:restoreRules(specs,true);c:runManualRules()
        assert(row(c).state=='armed' and row(c).spec.ai==2 and count('cast')==0 and row(c).spec.steps==nil)
        edge(c,h,1);assert(h.delay==.37);c:timerElapsed(h,h.generation);assert(count('cast')==1)
    """,
    'score_replaces_only_active_reactive_observers': r"""
        local c,h=practiceReturn(1,.2);edge(c,h,1);local stale=h.generation
        c:configure(rangeSpec('bot2'));c:arm('bot2')
        c:coreChanged();c:pump();assert(count('range_arm')==2 and h.generation==stale)
        GS.CurrentRock=nil;c:coreChanged();c:pump();assert(not h.RangeActive and not next(c.timers))
        assert(row(c).detail=='Waiting for the next Core' and count('cast')==0)
        GS.CurrentRock=object('replacement','PMRock');c:coreChanged();c:pump()
        c:timerElapsed(h,stale);assert(count('range_arm')==3 and h.RangeCore==GS.CurrentRock and count('cast')==0)
        edge(c,h,1);c:timerElapsed(h,h.generation);assert(count('cast')==1 and h.LastCommand.target==GS.CurrentRock)
    """,
    'old_timer_at_score_waits_for_new_core_instead_of_casting': r"""
        local c,h=practiceReturn(1,.2);edge(c,h,1)
        GS.CurrentRock=object('replacement','PMRock');c:timerElapsed(h,h.generation);c:pump()
        assert(count('cast')==0 and row(c).state=='armed' and h.RangeCore==GS.CurrentRock)
        edge(c,h,1);c:timerElapsed(h,h.generation);assert(count('cast')==1)
    """,
    'retired_core_only_rebinds_before_stop': r"""
        local c,h=practiceReturn()
        GS.CurrentRock=nil;h.RangeActive=false;edge(c,h,4);c:pump()
        assert(row(c).detail=='Waiting for the next Core')
        GS.CurrentRock=object('replacement','PMRock');c:coreChanged();c:stopRules('Edited');c:pump()
        assert(row(c).state=='disarmed' and not h.RangeActive and count('range_arm')==1)
    """,
    'reactive_bots_require_host_and_matching_party_and_pawn': r"""
        local c,h=practiceReturn(2,.1);edge(c,h,1)
        ROLE='guest';c:timerElapsed(h,h.generation)
        assert(count('cast')==0 and row(c).state=='invalid')
        ROLE='host';c:arm('bot1');edge(c,h,1);PARTY='host';c:timerElapsed(h,h.generation)
        assert(count('cast')==0 and row(c).state=='invalid')
        PARTY='host,guest';c:arm('bot1');edge(c,h,1);replace('bot1');c:timerElapsed(h,h.generation)
        assert(count('cast')==0 and row(c).state=='invalid')
    """,
    'reactive_mode_rejects_untyped_or_conflicting_rules': r"""
        local c=make()
        for _,bad in ipairs({true,0,1.5,4,'1'})do failed(function()c:configure(reactive(bad))end)end
        for _,bad in ipairs({-.001,1.001})do failed(function()c:configure(reactive(1,bad))end)end
        local s=reactive(1);s.steps={{kind='wait',seconds=1}};failed(function()c:configure(s)end)
        s=reactive(1);s.action_slot=2;failed(function()c:configure(s)end)
        s=reactive(1);s.target_kind='participant';failed(function()c:configure(s)end)
        assert(count('range_arm')==0 and count('cast')==0)
    """,
    'six_reactive_bots_have_independent_timers_and_rebind_only_active_bots': r"""
        local c=make();GAME_THREAD=true;local old={}
        ROSTER.self.pawn.position={X=510,Y=20,Z=92}
        CORE.position={X=95,Y=20,Z=101}
        for i=1,6 do
            local key='bot'..i
            if i>2 then ROSTER[key]=player(key,true)end
            c:configure(reactive(1,.01*i,key));assert(c:arm(key))
            local h=HELPERS[i];edge(c,h,1);old[i]=h.generation
        end
        assert(c.reactive and count('schedule')==6)
        c:stopRule('bot3','Stopped');c:stopRule('bot6','Stopped')
        assert(c.reactive)
        GS.CurrentRock=object('newcore','PMRock');c:coreChanged();c:pump()
        assert(count('range_arm')==10 and count('cast')==0 and not next(c.timers))
        for i=1,6 do
            local h=HELPERS[i];c:timerElapsed(h,old[i])
            if i%3~=0 then
                edge(c,h,1);assert(h.delay==.01*i);c:timerElapsed(h,h.generation)
                assert(h.LastCommand.target==GS.CurrentRock and h.LastCommand.bot==ROSTER['bot'..i].pawn)
            else assert(not h.RangeActive and not h.LastCommand)end
        end
        assert(count('cast')==4);c:stopRules('Stop all')
        assert(not c.reactive and not next(c.timers) and not next(c.ranges))
    """,
    'stale_observer_receipt_cannot_cancel_reconfigured_return': r"""
        local c,h=practiceReturn();local old=h.RangeGeneration
        c:configure(reactive(2));assert(c:arm('bot1'))
        c:observeRange(h,old,CORE,1,1,2)
        assert(h.RangeActive and h.RangeGeneration~=old and count('cast')==0)
        edge(c,h,1);assert(count('cast')==1 and h.RangeActive)
    """,
    'standard_circle_accepts_cross_lane_return_even_if_core_was_behind': r"""
        local ability=ROSTER.bot1.pawn.abilities[1]
        ability.TargetingInfo.TargetingShape=1;ability.hitSize.X=250
        local c,h=practiceReturn(1,.06);CORE.position={X=-115,Y=20,Z=101}
        edge(c,h,1);c:timerElapsed(h,h.generation)
        assert(count('cast')==1 and h.LastCommand.x==610)
        edge(c,h,3);edge(c,h,1);CORE.position.X=-116;c:timerElapsed(h,h.generation)
        assert(count('cast')==1 and row(c).detail=='Core left before reaction')
    """,
    'closed_umbrella_rechecks_forward_offset_not_just_distance': r"""
        local ability=ROSTER.bot1.pawn.abilities[1]
        ability.TargetingInfo.ForwardPositionOffset=40;ability.hitSize={X=160,Y=70,Z=0}
        local c,h=practiceReturn(1,0)
        CORE.position={X=-109,Y=20,Z=101};edge(c,h,1)
        assert(count('cast')==1 and h.LastCommand.x==-109)
        edge(c,h,3);CORE.position.X=-111;edge(c,h,1)
        assert(count('cast')==1 and row(c).detail=='Core left before reaction')
    """,
    'start_fences_pending_pawn_change_before_dispatching_next_bot': r"""
        GAME_THREAD=true;local c=make()
        for i=1,2 do local key='bot'..i;c:configure(spec(key));c:arm(key)end
        local matched,insideDestroy
        ON_CAST=function()
            ON_CAST=nil;matched=c:participantChanged(ROSTER.bot2.ps)
            insideDestroy=count('destroy')
        end
        c:runManualRules()
        assert(matched and insideDestroy==0 and count('cast')==1 and row(c).accepted)
        assert(row(c,'bot2').state=='invalid' and not HELPERS[2].LastCommand)
        c:pump();assert(count('cast')==1 and not HELPERS[1].destroying and HELPERS[2].destroying)
    """,
    'pending_self_change_stops_chain_without_delaying_sibling': r"""
        GAME_THREAD=true;local c=make();local s=spec()
        local strike={kind='action',action_slot=1,target_kind='core'}
        s.steps={strike,strike};c:configure(s);c:arm('bot1')
        c:configure(spec('bot2'));c:arm('bot2')
        ON_CAST=function()ON_CAST=nil;c:participantChanged(ROSTER.bot1.pawn)end
        c:runManualRules()
        assert(count('cast')==2 and row(c).state=='invalid' and row(c).attempts==1)
        assert(row(c,'bot2').accepted and HELPERS[2].LastCommand)
        c:pump();assert(count('cast')==2 and HELPERS[1].destroying and not HELPERS[2].destroying)
    """,
    'nested_range_event_runs_after_native_return_and_before_maintenance': r"""
        GAME_THREAD=true
        for _,trigger in ipairs({'core_enter','core_exit_warning'})do
            local c=make();c:configure(spec());c:arm('bot1')
            c:configure(rangeSpec('bot2',trigger));c:arm('bot2')
            local h=HELPERS[#HELPERS];CALLS={}
            local inside
            ON_CAST=function()
                ON_CAST=nil;edge(c,h,trigger=='core_enter' and 1 or 2);inside=count('cast')
            end
            c:runManualRules()
            assert(inside==1 and count('cast')==2 and row(c,'bot2').accepted)
            assert(count('load')==0 and count('spawn')==0 and count('hook')==0)
            edge(c,h,3);c:pump()
            assert(count('cast')==2 and c:snapshot().pending==0 and count('range_arm')==0)
            c:stop('Done')
        end
    """,
    'nested_observation_does_not_consume_long_sequence_continuation': r"""
        GAME_THREAD=true;local c=make();local s=spec();s.steps={}
        for i=1,20 do s.steps[i]={kind='action',action_slot=1,target_kind='core'}end
        c:configure(s);c:arm('bot1');c:configure(rangeSpec('bot2'));c:arm('bot2')
        ON_CAST=function()ON_CAST=nil;edge(c,HELPERS[2],1)end
        c:runManualRules()
        assert(row(c,'bot2').accepted and count('cast')==17 and row(c).step_index==17)
        assert(c:snapshot().pending==1)
        c:pump();assert(count('cast')==21 and row(c).state=='complete')
    """,
    'fallback_pump_flushes_nested_game_thread_event_once': r"""
        local c=make();c:configure(spec());c:arm('bot1')
        c:configure(rangeSpec('bot2'));c:arm('bot2')
        c:runManualRules();assert(count('cast')==0)
        GAME_THREAD=true
        ON_CAST=function()ON_CAST=nil;edge(c,HELPERS[2],1)end
        c:pump()
        assert(count('cast')==2 and row(c,'bot2').accepted and c:snapshot().pending==0)
        c:pump();assert(count('cast')==2)
    """,
    'nested_exit_forecast_invalidated_before_return_is_not_executed': r"""
        GAME_THREAD=true;local c=make();c:configure(spec());c:arm('bot1')
        c:configure(rangeSpec('bot2','core_exit_warning'));c:arm('bot2')
        local h=HELPERS[2];ON_CAST=function()ON_CAST=nil;edge(c,h,2);edge(c,h,4)end
        c:runManualRules()
        assert(count('cast')==1 and row(c,'bot2').state=='armed' and c:snapshot().pending==0)
        edge(c,h,2);assert(count('cast')==2 and row(c,'bot2').accepted and count('range_arm')==1)
    """,
    'nested_timer_fences_changed_target_without_destroying_active_helper_in_cast': r"""
        GAME_THREAD=true;local c=make();local s=spec('bot2');s.delay=.1
        c:configure(s);c:run('bot2');local h=HELPERS[1]
        c:configure(spec());c:arm('bot1');local inside
        ON_CAST=function()
            ON_CAST=nil;c:participantChanged(ROSTER.bot1.ps)
            c:timerElapsed(h,h.generation);inside=count('destroy')
        end
        c:runManualRules()
        assert(inside==0 and count('cast')==2 and row(c,'bot2').accepted)
        c:pump();assert(not h.destroying and HELPERS[2].destroying and count('cast')==2)
    """,
    'scenario_capture_returns_independent_scalar_rules_without_arming': "local c=make();c:configure(rangeSpec());c:configure(spec('bot2'));local saved=c:captureRules();assert(#saved==2 and saved[1].bot_token=='bot1' and saved[2].bot_token=='bot2' and count('range_arm')==0 and count('cast')==0);saved[1].action_slot=3;assert(row(c).spec.action_slot==2)",
    'scenario_restore_replaces_extra_rules_and_keeps_group_stopped': "ROSTER.bot3=player('bot3',true);local c=make();c:configure(rangeSpec());c:configure(spec('bot2'));local saved=c:captureRules();c:configure(spec('bot3','ability'));c:arm('bot3');local changed=rangeSpec();changed.action_slot=3;changed.range_slot=3;c:configure(changed);c:arm('bot1');assert(c:restoreRules(saved,false));assert(#c:snapshot().rules==2 and row(c,'bot3')==nil and row(c).spec.action_slot==2 and row(c).state=='disarmed' and row(c,'bot2').state=='disarmed' and count('cast')==0 and next(c.ranges)==nil)",
    'scenario_restore_rearms_triggers_but_never_runs_manual_rule': "GAME_THREAD=true;local c=make();c:configure(rangeSpec());c:configure(spec('bot2'));local saved=c:captureRules();assert(c:restoreRules(saved,true));assert(row(c).state=='armed' and row(c,'bot2').state=='armed' and count('cast')==0);edge(c,HELPERS[1],1);assert(count('cast')==1 and row(c).accepted and row(c,'bot2').attempts==0)",
    'scenario_restore_cancels_old_timer_and_rejects_late_callback': "GAME_THREAD=true;local c=make();local s=spec();s.delay=.5;c:configure(s);local saved=c:captureRules();c:run('bot1');c:pump();local h=HELPERS[1];local old=h.generation;assert(c:restoreRules(saved,false));c:timerElapsed(h,old);c:pump();assert(count('cast')==0 and next(c.timers)==nil and row(c).state=='disarmed')",
    'scenario_restore_uses_current_core_instead_of_saved_observer_identity': "local c,h=rangeConfigured();local saved=c:captureRules();local old=h.RangeGeneration;GS.CurrentRock=object('replacementCore','PMRock');assert(c:restoreRules(saved,true));assert(h.RangeCore==GS.CurrentRock and h.RangeGeneration~=old and row(c).state=='armed');c:observeRange(h,old,CORE,1,1,2);c:pump();assert(count('cast')==0)",
    'scenario_restore_all_configurations_finish_before_any_arming': "local c=make();for i=1,2 do c:configure(rangeSpec('bot'..i))end;local saved=c:captureRules();ROSTER.bot2.pawn.abilities[2].InputCastType=2;failed(function()c:restoreRules(saved,true)end);assert(count('range_arm')==0 and count('cast')==0 and row(c,'bot1').state~='armed' and row(c,'bot2').state~='armed')",
    'scenario_restore_arm_failure_retires_already_armed_siblings': "local c=make();for i=1,2 do c:configure(rangeSpec('bot'..i))end;local saved=c:captureRules();ON_RANGE_ARM=function(h)if h.ConfiguredBot==ROSTER.bot2.pawn then h.RangeActive=false end end;failed(function()c:restoreRules(saved,true)end);assert(count('range_arm')==2 and count('cast')==0 and next(c.ranges)==nil and not HELPERS[1].RangeActive and not HELPERS[2].RangeActive);for _,r in ipairs(c:snapshot().rules)do assert(r.state~='armed' and r.state~='scheduled')end",
    'scenario_restore_empty_snapshot_removes_all_rules_without_removing_bots': "local c,h=rangeConfigured();assert(c:restoreRules({},true));assert(#c:snapshot().rules==0 and next(c.ranges)==nil and not h.RangeActive and not h.destroying and count('cast')==0)",
    'scenario_restore_rejects_duplicate_sparse_or_untyped_saved_sets': "local c,h=rangeConfigured();local s=rangeSpec();for _,saved in ipairs({{s,s},{[2]=s},{false}})do failed(function()c:restoreRules(saved,true)end)end;failed(function()c:restoreRules({s},nil)end);assert(row(c).state=='invalid' and not h.RangeActive and count('range_arm')==1 and count('cast')==0)",
    'scenario_rules_capture_and_restore_require_current_host': "local c=make();c:configure(spec());local saved=c:captureRules();ROLE='guest';failed(function()c:captureRules()end);failed(function()c:restoreRules(saved,true)end);assert(row(c).state=='disarmed' and count('cast')==0)",
    'participant_bot_change_is_queued_and_preserves_sibling_rules': "local c=make();for i=1,2 do c:configure(spec('bot'..i,'ability'));c:arm('bot'..i)end;local first=HELPERS[1];local second=HELPERS[2];CALLS={};assert(c:participantChanged(ROSTER.bot1.pawn));assert(#CALLS==0 and not first.destroying and row(c,'bot1').state=='armed');c:pump();assert(first.destroying and not second.destroying and row(c,'bot1').state=='invalid' and row(c,'bot2').state=='armed');c:observeAbility(ROSTER.guest.ps,3);c:pump();assert(count('cast')==1 and second.LastCommand.bot==ROSTER.bot2.pawn)",
    'participant_bot_playerstate_change_retires_only_matching_observer': "local c=make();for i=1,2 do c:configure(rangeSpec('bot'..i));c:arm('bot'..i)end;assert(c:participantChanged(ROSTER.bot1.ps));assert(HELPERS[1].RangeActive and HELPERS[2].RangeActive);c:pump();assert(not HELPERS[1].RangeActive and HELPERS[2].RangeActive and row(c,'bot1').state=='invalid' and row(c,'bot2').state=='armed')",
    'participant_foreign_identity_and_address_alias_are_ignored': "local c=configured('ability');c:arm('bot1');local foreign=object('foreign','PMCharacter');foreign.address=ROSTER.bot1.pawn.address;CALLS={};assert(not c:participantChanged(foreign));assert(not c:participantChanged(object('foreignPS','PMPlayerState')));c:pump();assert(#CALLS==0 and row(c).state=='armed')",
    'participant_connected_player_change_cancels_only_dependent_rules': "local c=make();c:configure(spec('bot1','ability'));c:arm('bot1');c:configure(rangeSpec('bot2'));c:arm('bot2');assert(c:participantChanged(ROSTER.guest.ps));c:pump();assert(row(c,'bot1').state=='invalid' and row(c,'bot2').state=='armed' and not HELPERS[1].destroying and not HELPERS[2].destroying);edge(c,HELPERS[2],1);c:pump();assert(count('cast')==1)",
    'participant_host_change_cancels_every_rule_that_uses_host': "local c=make();c:configure(spec('bot1','ability'));c:arm('bot1');local s=spec('bot2','ability');s.trigger_token='self';c:configure(s);c:arm('bot2');assert(c:participantChanged(ROSTER.self.pawn));c:pump();assert(row(c,'bot1').state=='invalid' and row(c,'bot2').state=='invalid' and count('cast')==0)",
    'participant_change_fences_queued_ability_before_immediate_event_drain': "local c=make();c:configure(spec('bot1','ability'));c:arm('bot1');c:configure(spec('bot2','ability'));c:arm('bot2');c:participantChanged(ROSTER.bot1.pawn);GAME_THREAD=true;c:observeAbility(ROSTER.guest.ps,3);assert(count('cast')==1 and HELPERS[2].LastCommand.bot==ROSTER.bot2.pawn and row(c,'bot1').state=='invalid')",
    'participant_repeated_lifecycle_notifications_are_deduplicated': "local c=configured('ability');c:arm('bot1');for i=1,50 do c:participantChanged(ROSTER.bot1.ps);c:participantChanged(ROSTER.bot1.pawn)end;local n=0;for _ in pairs(c.changes)do n=n+1 end;assert(n==1);c:pump();assert(count('destroy')==1 and row(c).state=='invalid')",
    'participant_replacement_drains_old_change_before_new_configuration': "local c,h=rangeConfigured();c:participantChanged(ROSTER.bot1.pawn);replace('bot1');c:configure(rangeSpec());assert(h.destroying and c:arm('bot1'));local fresh=HELPERS[#HELPERS];c:pump();assert(row(c).state=='armed' and fresh.RangeActive);edge(c,fresh,1);c:pump();assert(count('cast')==1 and row(c).accepted)",
    'participant_target_change_cancels_pending_action_timer': "local c=make();local s=spec();s.delay=.3;c:configure(s);c:run('bot1');c:pump();local h=HELPERS[1];local generation=h.generation;c:participantChanged(ROSTER.self.ps);c:pump();c:timerElapsed(h,generation);c:pump();assert(count('cast')==0 and row(c).state=='invalid' and next(c.timers)==nil)",
    'participant_unreadable_identity_does_not_throw_from_native_hook': "local c=configured();local ps=ROSTER.self.ps;function ps:GetFullName()error('Identity gone')end;CALLS={};assert(not c:participantChanged(ps));assert(#CALLS==0)",
    'range_availability_is_passive_before_and_after_configuration': "local c=make();CALLS={};local available,detail=c:rangeAvailability('bot1',2);assert(available and detail:find('configured') and #CALLS==0);c:configure(rangeSpec());CALLS={};available,detail=c:rangeAvailability('bot1',2);assert(available and detail:find('footprint') and #CALLS==0);c:snapshot();assert(#CALLS==0)",
    'range_rectangle_uses_native_full_dimensions_and_explicit_offset': "ROSTER.bot1.pawn.abilities[2].TargetingInfo.ForwardPositionOffset=12;local c,h=rangeConfigured();assert(h.RangeSizeX==300 and h.RangeSizeY==100 and h.RangeForwardOffset==12 and h.RangeShape==0 and h.RangeLeadSeconds==0 and count('range_arm')==1 and count('cast')==0)",
    'range_circle_uses_native_diameter_without_rectangle_width': "local a=ROSTER.bot1.pawn.abilities[2];a.TargetingInfo.TargetingShape=1;a.hitSize={X=800,Y=0};local c,h=rangeConfigured();assert(h.RangeSizeX==400 and h.RangeSizeY==0 and h.RangeShape==1)",
    'range_never_uses_projectile_travel_as_local_geometry': "ROSTER.bot1.pawn.abilities[2].TargetingInfo.TargetingMode=3;local c=make();failed(function()c:configure(rangeSpec())end);local available,why=c:rangeAvailability('bot1',2);assert(not available and why:find('Direction') and count('spawn')==0 and count('range_arm')==0)",
    'range_arc_and_creation_driven_geometry_are_explicitly_unavailable': "for _,field in ipairs({'arc','creation'})do local a=ROSTER.bot1.pawn.abilities[2];a.TargetingInfo.TargetingShape=field=='arc' and 2 or 0;a.TargetingInfo.bUseCreationLogic=field=='creation';local c=make();failed(function()c:configure(rangeSpec())end);assert(count('spawn')==0 and row(c)==nil)end",
    'range_shape_based_center_shift_is_not_guessed_even_at_zero_offset': "ROSTER.bot1.pawn.abilities[2].TargetingInfo.bIgnoreSizeForwardOffset=false;local c=make();local why=failed(function()c:configure(rangeSpec())end);assert(count('spawn')==0 and row(c)==nil and why:find('forward'))",
    'range_unreadable_settings_and_nonfinite_geometry_are_rejected': "local a=ROSTER.bot1.pawn.abilities[2];local c=make();for _,v in ipairs({0,-1,math.huge,0/0,'600'})do a.hitSize.X=v;failed(function()c:configure(rangeSpec())end)end;a.hitSize.X=600;a.TargetingInfo.bAffectedByCharacterSize=nil;failed(function()c:configure(rangeSpec())end);assert(count('spawn')==0 and count('range_arm')==0)",
    'range_requires_core_aim_and_native_slot_one_through_four': "local c=make();local s=rangeSpec();s.target_kind='participant';failed(function()c:configure(s)end);s=rangeSpec();s.range_slot=5;failed(function()c:configure(s)end);assert(count('spawn')==0 and count('range_arm')==0)",
    'range_prepare_does_not_bind_observer_or_begin_actions': "local c=make();c:configure(rangeSpec());assert(count('spawn')==1 and count('hook')==2 and count('range_arm')==0 and count('cast')==0 and next(c.ranges)==nil)",
    'range_registered_hook_unwraps_reflected_arguments_before_dispatch': "GAME_THREAD=true;local c,h=rangeConfigured();h.RangeInside=true;h.RangeEpisode=1;h.RangeRevision=2;HOOKS[CLASS_PATH..':OSPlus_RangeEvent'](REFERENCE(h),REFERENCE(h.RangeGeneration),REFERENCE(1),REFERENCE(1),REFERENCE(2),REFERENCE(CORE));assert(count('cast')==1 and row(c).accepted and not h.RangeActive)",
    'range_registered_exit_hook_unwraps_reflected_core_after_integer_pins': "GAME_THREAD=true;local c,h=rangeConfigured('core_exit_warning');h.RangeInside=true;h.RangeWarning=true;h.RangeEpisode=1;h.RangeRevision=2;HOOKS[CLASS_PATH..':OSPlus_RangeEvent'](REFERENCE(h),REFERENCE(h.RangeGeneration),REFERENCE(1),REFERENCE(2),REFERENCE(2),REFERENCE(CORE));assert(count('cast')==1 and row(c).accepted and not h.RangeActive)",
    'range_entry_cast_drains_on_game_thread_and_consumes_observer_once': "GAME_THREAD=true;local c,h=rangeConfigured();CALLS={};edge(c,h,1);assert(count('cast')==1 and count('range_stop')==1 and count('load')==0 and count('spawn')==0 and count('hook')==0 and row(c).accepted and next(c.ranges)==nil);edge(c,h,1);c:pump();assert(count('cast')==1)",
    'range_arm_while_already_inside_does_not_synthesize_entry': "local c=make();ON_RANGE_ARM=function(h)h.RangeInside=true;h.RangeEpisode=1 end;c:configure(rangeSpec());c:arm('bot1');local h=HELPERS[1];c:pump();assert(count('cast')==0 and row(c).state=='armed');edge(c,h,3);edge(c,h,1);c:pump();assert(count('cast')==1)",
    'range_off_thread_receipt_waits_for_existing_pump': "local c,h=rangeConfigured();edge(c,h,1);assert(count('cast')==0 and row(c).state=='armed');c:pump();assert(count('cast')==1 and row(c).accepted)",
    'range_exit_warning_uses_native_advance_without_action_timer': "GAME_THREAD=true;local c,h=rangeConfigured('core_exit_warning');assert(h.RangeLeadSeconds==.15);edge(c,h,2);assert(count('cast')==1 and count('schedule')==0 and row(c).accepted)",
    'range_delayed_entry_keeps_timer_after_observer_stops_and_core_leaves': "GAME_THREAD=true;local c=make();local s=rangeSpec();s.delay=.3;c:configure(s);c:arm('bot1');local h=HELPERS[1];edge(c,h,1);assert(count('range_stop')==1 and not h.RangeActive and count('schedule')==1 and count('cast')==0);edge(c,h,3);c:timerElapsed(h,h.generation);assert(count('cast')==1 and row(c).accepted)",
    'range_stop_cancels_delayed_action_and_late_callbacks': "local c=make();local s=rangeSpec();s.delay=.3;c:configure(s);c:arm('bot1');local h=HELPERS[1];edge(c,h,1);c:pump();local generation=h.generation;c:stopRule('bot1');c:timerElapsed(h,generation);edge(c,h,1);c:pump();assert(count('cast')==0 and next(c.ranges)==nil and next(c.timers)==nil)",
    'range_warning_invalidation_retires_stale_queued_forecast_but_keeps_waiting': "local c,h=rangeConfigured('core_exit_warning');edge(c,h,2);edge(c,h,4);c:pump();assert(count('cast')==0 and row(c).state=='armed');edge(c,h,2);c:pump();assert(count('cast')==1)",
    'range_initial_outside_redirect_invalidation_keeps_observer_armed': "local c,h=rangeConfigured('core_exit_warning');edge(c,h,4);assert(row(c).state=='armed' and h.RangeActive and count('cast')==0);edge(c,h,1);edge(c,h,2);c:pump();assert(count('cast')==1)",
    'range_exit_warning_can_react_when_armed_already_inside': "local c=make();ON_RANGE_ARM=function(h)h.RangeInside=true;h.RangeEpisode=1 end;c:configure(rangeSpec('bot1','core_exit_warning'));c:arm('bot1');local h=HELPERS[1];edge(c,h,2);c:pump();assert(count('cast')==1 and row(c).accepted)",
    'range_unreadable_callback_actor_identity_is_ignored': "local c,h=rangeConfigured();function h:GetFullName()error('Identity no longer readable')end;c:observeRange(h,h.RangeGeneration,CORE,1,1,2);assert(count('cast')==0 and row(c).state=='armed')",
    'range_warning_native_revision_is_rechecked_before_fallback_dispatch': "local c,h=rangeConfigured('core_exit_warning');edge(c,h,2);h.RangeRevision=h.RangeRevision+1;c:pump();assert(count('cast')==0 and row(c).state=='invalid')",
    'range_entry_delay_rejects_replacement_core': "local c=make();local s=rangeSpec();s.delay=.3;c:configure(s);c:arm('bot1');local h=HELPERS[1];edge(c,h,1);c:pump();GS.CurrentRock=object('newCore','PMRock');c:timerElapsed(h,h.generation);c:pump();assert(count('cast')==0 and row(c).state=='invalid')",
    'range_entry_rejects_changed_native_geometry_before_dispatch': "local c,h=rangeConfigured();edge(c,h,1);ROSTER.bot1.pawn.abilities[2].hitSize.X=700;c:pump();assert(count('cast')==0 and row(c).state=='invalid')",
    'range_entry_delay_rechecks_form_and_geometry_at_execution': "local c=make();local s=rangeSpec();s.delay=.3;c:configure(s);c:arm('bot1');local h=HELPERS[1];edge(c,h,1);c:pump();ROSTER.bot1.pawn.abilities[2].TargetingInfo.TargetingShape=1;c:timerElapsed(h,h.generation);c:pump();assert(count('cast')==0 and row(c).state=='invalid')",
    'range_same_pawn_ability_cdo_replacement_requires_reconfiguration': "local c,h=rangeConfigured();ROSTER.bot1.pawn.abilities[2]=ROSTER.bot2.pawn.abilities[2];edge(c,h,1);c:pump();assert(count('cast')==0 and row(c).state=='invalid')",
    'range_replaced_bot_cannot_reuse_old_observer': "local c,h=rangeConfigured();replace('bot1');edge(c,h,1);c:pump();assert(count('cast')==0 and row(c).state=='invalid' and next(c.ranges)==nil)",
    'range_reconfiguration_for_replacement_bot_prepares_new_exact_helper': "local c,old=rangeConfigured();replace('bot1');c:configure(rangeSpec());assert(c:arm('bot1'));local fresh=HELPERS[#HELPERS];edge(c,old,1);edge(c,fresh,1);c:pump();assert(count('cast')==1 and fresh.LastCommand.bot==ROSTER.bot1.pawn and old.destroying)",
    'range_wrong_core_and_scope_close_observation_without_cast': "local c,h=rangeConfigured();edge(c,h,1,nil,object('wrongCore','PMRock'));c:pump();assert(count('cast')==0 and row(c).state=='invalid' and count('range_stop')==1)",
    'range_party_change_still_cancels_exact_old_helper_binding': "local c,h=rangeConfigured();PARTY='host';edge(c,h,1);assert(count('range_stop')==1 and not h.RangeActive and row(c).state=='invalid' and count('cast')==0)",
    'range_helper_identity_generation_and_epoch_are_fenced': "local c,h=rangeConfigured();local old=h.RangeGeneration;c:observeRange(object('foreign','ModActor_C'),old,CORE,1,1,2);c:observeRange(h,old+1,CORE,1,1,2);h.Epoch=h.Epoch+1;edge(c,h,1);c:pump();assert(count('cast')==0 and row(c).state=='invalid' and count('range_stop')==0)",
    'range_helper_cannot_act_for_another_bound_native_bot': "local c,h=rangeConfigured();h.ConfiguredBot=ROSTER.bot2.pawn;edge(c,h,1);c:pump();assert(count('cast')==0 and row(c).state=='invalid')",
    'range_changed_native_advance_rejects_forecast_and_delayed_dispatch': "local c,h=rangeConfigured('core_exit_warning');h.RangeLeadSeconds=.2;edge(c,h,2);assert(count('cast')==0 and row(c).state=='invalid');local s=rangeSpec();s.delay=.3;c:configure(s);c:arm('bot1');edge(c,h,1);c:pump();h.RangeLeadSeconds=1;c:timerElapsed(h,h.generation);c:pump();assert(count('cast')==0 and row(c).state=='invalid')",
    'prepared_manual_helper_cannot_act_for_a_changed_native_controller': "local c=configured();HELPERS[1].ConfiguredController=ROSTER.guest.controller;c:run('bot1');c:pump();assert(count('cast')==0 and row(c).accepted==false)",
    'range_false_retirement_does_not_require_old_core_to_still_be_valid': "local c,h=rangeConfigured();CORE.valid=false;h.RangeActive=false;edge(c,h,4);assert(row(c).state=='invalid' and next(c.ranges)==nil and count('cast')==0)",
    'range_old_retirement_cannot_disarm_newly_rearmed_generation': "local c,h=rangeConfigured();local old=h.RangeGeneration;c:stopRule('bot1');c:arm('bot1');c:observeRange(h,old,CORE,0,4,3);assert(row(c).state=='armed' and h.RangeActive and count('cast')==0)",
    'range_duplicates_and_nested_cast_events_do_not_replay_action': "GAME_THREAD=true;local c,h=rangeConfigured();ON_CAST=function()edge(c,h,1)end;edge(c,h,1);assert(count('cast')==1 and row(c).state=='disarmed');c:pump();assert(count('cast')==1)",
    'scripted_rejection_reports_only_the_blocked_step_and_clears_on_retry': r'''
        local c=make();local s=spec();s.steps={{kind='action',action_slot=3,target_kind='participant',target_token='self'}}
        ROSTER.bot1.ps.ChosenCharacterData=object('data','PMCharacterData')
        ROSTER.bot1.ps.ChosenCharacterData.InGameName='Octavia'
        CAST_REJECT=true;c:configure(s);c:run('bot1');c:pump()
        local f=c.castFailure;assert(f and f.name=='Octavia' and f.slot==3 and f.step==1 and f.token=='bot1')
        assert(c.castNoticeRevision==1 and count('cast')==1)
        CAST_REJECT=false;c:run('bot1');c:pump()
        assert(not c.castFailure and c.castNoticeRevision==2 and count('cast')==2)
    ''',
    'first_accepted_second_refused_displays_the_second_ability_exactly_once':r'''
        GAME_THREAD=true;local c=make();local s=spec()
        s.steps={{kind='action',action_slot=1,target_kind='participant',target_token='self'},
                 {kind='action',action_slot=3,target_kind='participant',target_token='self'}}
        ON_CAST=function(actor) CAST_REJECT=true end
        c:configure(s);c:run('bot1');for i=1,5 do c:pump()end
        assert(count('cast')==2 and c.castFailure and c.castFailure.step==2 and c.castFailure.slot==3 and c.castNoticeRevision==1)
        assert(row(c).state=='stopped')
    ''',
    'only_a_blocked_manual_cast_surfaces_and_retirement_clears_it': r'''
        local c=configured();CAST_REJECT=true;c:run('bot1');c:pump()
        assert(c.castFailure.slot==2 and c.castFailure.step==1)
        c:invalidate('Map travel');assert(not c.castFailure and c.castNoticeRevision==2)
    ''',
    'range_native_rejection_stays_disarmed_without_retry': "CAST_REJECT=true;GAME_THREAD=true;local c,h=rangeConfigured();edge(c,h,1);for i=1,20 do c:pump()end;assert(count('cast')==1 and row(c).accepted==false and row(c).state=='disarmed')",
    'range_native_arm_rejection_leaves_no_active_observer': "RANGE_REJECT=true;local c=make();c:configure(rangeSpec());assert(not c:arm('bot1'));assert(next(c.ranges)==nil and row(c).state=='disarmed' and count('cast')==0)",
    'range_three_idle_observers_do_no_lua_maintenance_work': "ROSTER.bot3=player('bot3',true);local c=make();for i=1,3 do c:configure(rangeSpec('bot'..i));c:arm('bot'..i)end;CALLS={};for i=1,200 do c:pump()end;assert(#CALLS==0);c:retireBot('bot2');assert(not HELPERS[1].destroying and HELPERS[2].destroying and not HELPERS[3].destroying and row(c,'bot1').state=='armed' and row(c,'bot3').state=='armed')",
    'range_unsupported_bot_does_not_retire_another_armed_rule': "local c=make();c:configure(rangeSpec('bot2'));c:arm('bot2');ROSTER.bot1.pawn.abilities[2].TargetingInfo.TargetingMode=2;failed(function()c:configure(rangeSpec('bot1'))end);assert(row(c,'bot2').state=='armed' and HELPERS[1].RangeActive);edge(c,HELPERS[1],1);c:pump();assert(count('cast')==1 and HELPERS[1].LastCommand.bot==ROSTER.bot2.pawn)",
    'range_retire_bot_clears_only_its_capability_and_observer': "local c=make();for i=1,2 do c:configure(rangeSpec('bot'..i));c:arm('bot'..i)end;local h=HELPERS[1];local generation=h.RangeGeneration;c:retireBot('bot1');assert(c.rangePrepared.bot1==nil and c.rangeCapabilities.bot1==nil and c.rangePrepared.bot2~=nil);c:observeRange(h,generation,CORE,1,1,2);edge(c,HELPERS[2],1);c:pump();assert(count('cast')==1 and row(c,'bot1')==nil)",
    'range_guest_cannot_prepare_or_arm_native_observation': "ROLE='guest';local c=make();failed(function()c:configure(rangeSpec())end);assert(count('range_arm')==0 and count('spawn')==0)",
    'retire_bot_removes_only_selected_rule_helper_and_watch': "local c=make();for i=1,2 do c:configure(spec('bot'..i,'ability'));c:arm('bot'..i)end;local first=HELPERS[1];local second=HELPERS[2];assert(c:retireBot('bot1','Removed'));assert(row(c,'bot1')==nil and row(c,'bot2').state=='armed' and c.helpers.bot1==nil and c.helpers.bot2~=nil and first.destroying and not second.destroying and not ROSTER.bot1.pawn.destroying and not ROSTER.bot1.controller.destroying and c.watch[ROSTER.bot1.ps.address]==nil);c:observeAbility(ROSTER.guest.ps,3);c:pump();assert(count('cast')==1 and second.LastCommand.bot==ROSTER.bot2.pawn)",
    'retire_bot_cancels_its_delay_and_ignores_late_timer_receipt': "local c=make();for i=1,2 do local s=spec('bot'..i);s.delay=.5;c:configure(s);c:run('bot'..i)end;c:pump();local first=HELPERS[1];local second=HELPERS[2];local generation=first.generation;c:retireBot('bot1');c:timerElapsed(first,generation);c:timerElapsed(second,second.generation);c:pump();assert(count('cast')==1 and second.LastCommand.bot==ROSTER.bot2.pawn and row(c,'bot1')==nil)",
    'retire_bot_refuses_human_or_guest_authority': "local c=configured();failed(function()c:retireBot('self')end);ROLE='guest';failed(function()c:retireBot('bot1')end);assert(row(c)~=nil and not HELPERS[1].destroying and count('destroy')==0)",
    'retire_bot_does_not_destroy_foreign_helper_ownership': "local c=configured();HELPERS[1].owner=ROSTER.guest.controller;assert(c:retireBot('bot1'));assert(row(c)==nil and c.helpers.bot1==nil and not HELPERS[1].destroying and count('destroy')==0)",
    'commit_observer_early_scope_guard_makes_no_calls': "local c=make();local a=committedAbility('self',1);function a:IsA()error('Must not inspect outside prepared scope')end;c:observeCommitted(a,true);assert(c.eventSequence==0 and count('cast')==0)",
    'commit_return_must_be_strictly_true': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');local a=committedAbility('guest',3);for _,accepted in ipairs({false,0,1,'true'})do c:observeCommitted(a,accepted)end;c:observeCommitted(a,nil);c:observeCommitted(a,REFERENCE(false));assert(count('cast')==0 and row(c).state=='armed' and c.eventSequence==0)",
    'ability_preview_without_commit_does_not_trigger_rule': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');local preview=committedAbility('guest',3);for i=1,20 do c:pump()end;assert(count('cast')==0 and row(c).state=='armed' and c.eventSequence==0)",
    'exact_accepted_commit_drains_immediately_without_event_asset_lookup': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');local a=committedAbility('guest',3);function a:GetWorld()error('GameplayAbility UObject world must use its owning actors')end;local find=StaticFindObject;StaticFindObject=function(path)assert(path~='/Script/Prometheus.PMGameplayAbility','Event asset lookup prohibited');return find(path)end;CALLS={};c:observeCommitted(a,REFERENCE(true));assert(count('cast')==1 and count('load')==0 and count('spawn')==0 and count('hook')==0 and row(c).accepted and c.eventSequence==1)",
    'accepted_foreign_ability_type_does_not_trigger': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');local a=committedAbility('guest',3);a.kind='GameplayAbility';c:observeCommitted(a,true);assert(count('cast')==0 and c.eventSequence==0)",
    'accepted_invalid_ability_does_not_trigger': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');local a=committedAbility('guest',3);a.valid=false;c:observeCommitted(a,true);assert(count('cast')==0 and c.eventSequence==0)",
    'commit_from_unwatched_owner_does_not_trigger': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');ROSTER.stranger=player('stranger',false);c:observeCommitted(committedAbility('stranger',3),true);assert(count('cast')==0 and c.eventSequence==0)",
    'commit_playerstate_address_alias_does_not_trigger': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');local a=committedAbility('guest',3);a.ps=object('aliasedPS','PMPlayerState');a.ps.address=ROSTER.guest.ps.address;c:observeCommitted(a,true);assert(count('cast')==0 and c.eventSequence==0)",
    'commit_with_wrong_owning_pawn_does_not_trigger': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');local a=committedAbility('guest',3);a.pawn=ROSTER.self.pawn;c:observeCommitted(a,true);assert(count('cast')==0 and c.eventSequence==0)",
    'commit_from_replaced_trigger_pawn_does_not_trigger': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');local a=committedAbility('guest',3);replace('guest');c:observeCommitted(a,true);assert(count('cast')==0 and c.eventSequence==0)",
    'commit_with_owning_actor_in_wrong_world_does_not_trigger': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');local a=committedAbility('guest',3);a.pawn.world=object('foreignWorld','World');c:observeCommitted(a,true);assert(count('cast')==0 and c.eventSequence==0)",
    'commit_with_broken_roster_controller_links_does_not_trigger': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');local a=committedAbility('guest',3);ROSTER.guest.pawn.controller=ROSTER.self.controller;c:observeCommitted(a,true);assert(count('cast')==0 and c.eventSequence==0)",
    'commit_with_wrong_ability_system_avatar_does_not_trigger': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');local a=committedAbility('guest',3);ROSTER.guest.ps.AbilitySystemComponent.AvatarActor=ROSTER.self.pawn;c:observeCommitted(a,true);assert(count('cast')==0 and c.eventSequence==0)",
    'commit_with_unknown_or_unreadable_slot_does_not_trigger': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');local a=committedAbility('guest',3);for _,slot in ipairs({0,6,1.5,0/0,'3'})do a.AbilitySlot=slot;c:observeCommitted(a,true)end;a.AbilitySlot=nil;c:observeCommitted(a,true);assert(count('cast')==0 and c.eventSequence==0)",
    'nested_bot_commit_cannot_refire_consumed_host_rule': "GAME_THREAD=true;local c=make();local s=spec('bot1','ability');s.trigger_token='self';s.trigger_slot=1;c:configure(s);c:arm('bot1');ON_CAST=function()c:observeCommitted(committedAbility('bot1',2),true)end;c:observeCommitted(committedAbility('self',1),true);assert(count('cast')==1 and row(c).state=='disarmed' and row(c).accepted);c:pump();assert(count('cast')==1)",
    'known_single_press_input_types_remain_available': "for _,kind in ipairs({0,1})do ROSTER.bot1.pawn.abilities[2].InputCastType=kind;local c=configured();c:run('bot1');c:pump();assert(row(c).accepted and count('cast')==kind+1);c:stop('Done')end",
    'hold_release_configuration_is_rejected_before_helper_preparation': "ROSTER.bot1.pawn.abilities[2].InputCastType=2;local c=make();local why=failed(function()c:configure(spec())end);assert(count('spawn')==0 and count('load')==0 and count('cast')==0 and row(c)==nil and why:find('Hold/release'))",
    'missing_slot_cdo_is_rejected_before_helper_preparation': "ROSTER.bot1.pawn.abilities[2]=nil;local c=make();failed(function()c:configure(spec())end);assert(count('spawn')==0 and count('cast')==0 and row(c)==nil)",
    'invalid_slot_cdo_is_rejected_before_helper_preparation': "ROSTER.bot1.pawn.abilities[2].valid=false;local c=make();failed(function()c:configure(spec())end);assert(count('spawn')==0 and count('cast')==0)",
    'wrong_native_cdo_type_is_rejected_before_helper_preparation': "ROSTER.bot1.pawn.abilities[2].kind='PMCharacter';local c=make();failed(function()c:configure(spec())end);assert(count('spawn')==0 and count('cast')==0)",
    'unavailable_native_ability_class_is_rejected_before_helper_preparation': "ABILITY_CLASS.valid=false;local c=make();failed(function()c:configure(spec())end);assert(count('spawn')==0 and count('cast')==0)",
    'unknown_input_cast_enum_values_are_rejected': "for _,kind in ipairs({-1,3,1.5,math.huge,0/0,'1'})do ROSTER.bot1.pawn.abilities[2].InputCastType=kind;local c=make();failed(function()c:configure(spec())end);assert(row(c)==nil)end;ROSTER.bot1.pawn.abilities[2].InputCastType=nil;local c=make();failed(function()c:configure(spec())end);assert(count('spawn')==0 and count('cast')==0)",
    'unreadable_input_cast_type_rejects_without_helper_preparation': "local a=ROSTER.bot1.pawn.abilities[2];a.InputCastType=nil;setmetatable(a,{__index=function(_,key)if key=='InputCastType'then error('Property unavailable')end end});local c=make();local why=failed(function()c:configure(spec())end);assert(count('spawn')==0 and count('cast')==0 and row(c)==nil and why:find('Property unavailable'))",
    'wrapped_native_input_type_is_unwrapped': "ROSTER.bot1.pawn.abilities[2].InputCastType=REFERENCE(1);local c=configured();c:run('bot1');c:pump();assert(count('cast')==1 and row(c).accepted)",
    'rejected_rule_replacement_disarms_only_affected_bot': "local c=make();for i=1,2 do c:configure(spec('bot'..i,'ability'));c:arm('bot'..i)end;ROSTER.bot1.pawn.abilities[2].InputCastType=2;failed(function()c:configure(spec('bot1','ability'))end);assert(row(c,'bot1').state=='disarmed' and row(c,'bot2').state=='armed');c:observeAbility(ROSTER.guest.ps,3);c:pump();assert(count('cast')==1 and HELPERS[2].LastCommand.bot==ROSTER.bot2.pawn)",
    'rejected_configuration_retires_previous_delayed_action': "local c=make();local s=spec();s.delay=.5;c:configure(s);c:run('bot1');c:pump();local h=HELPERS[1];local generation=h.generation;ROSTER.bot1.pawn.abilities[2].InputCastType=2;failed(function()c:configure(spec())end);assert(count('cancel')==1 and next(c.timers)==nil);c:timerElapsed(h,generation);c:pump();assert(count('cast')==0 and row(c).state=='disarmed')",
    'same_pawn_form_change_to_hold_release_is_rechecked_before_native_cast': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');ROSTER.bot1.pawn.abilities[2].InputCastType=2;c:observeAbility(ROSTER.guest.ps,3);assert(count('cast')==0 and row(c).accepted==false and row(c).state=='disarmed' and row(c).detail:find('Hold/release'))",
    'same_pawn_slot_cdo_replacement_is_rechecked_at_delayed_execution': "GAME_THREAD=true;local c=make();local s=spec();s.delay=.5;c:configure(s);c:run('bot1');c:pump();local h=HELPERS[1];local replacement=object('replacementAbility','PMGameplayAbility');replacement.InputCastType=2;function replacement:IsA(base)return base==ABILITY_CLASS end;ROSTER.bot1.pawn.abilities[2]=replacement;c:timerElapsed(h,h.generation);assert(count('cast')==0 and row(c).accepted==false and row(c).state=='disarmed')",
    'same_pawn_slot_becomes_unavailable_before_execution': "local c=configured();c:run('bot1');ROSTER.bot1.pawn.abilities[2]=nil;c:pump();assert(count('cast')==0 and row(c).accepted==false and row(c).state=='disarmed')",
    'solo_authoritative_native_cast': "PARTY='host';local c=configured();c:run('bot1');c:pump();assert(count('cast')==1 and HELPERS[1].LastCommand.target==ROSTER.self.pawn and row(c).accepted)",
    'multiplayer_guest_trigger_executes_on_host_only': "local c=configured('ability');c:arm('bot1');c:observeAbility(ROSTER.guest.ps,3);assert(count('cast')==0);c:pump();assert(count('cast')==1)",
    'guest_runtime_rejects_mutation': "ROLE='guest';local c=make();failed(function()c:configure(spec())end);failed(function()c:place('bot1',{x=1,y=2,z=3},0)end);assert(count('spawn')==0 and count('cast')==0)",
    'server_connection_marks_guest_even_if_role_claims_host': "WORLD.NetDriver.ServerConnection=object('server','NetConnection');local c=make();failed(function()c:configure(spec())end);assert(count('cast')==0)",
    'no_work_during_idle_pumps': "local c=configured();c:run('bot1');c:pump();CALLS={};for i=1,200 do c:pump()end;assert(#CALLS==0)",
    'unwatched_playerstate_does_not_trigger': "local c=configured('ability');c:arm('bot1');local stranger=player('stranger',false);c:observeAbility(stranger.ps,3);c:pump();assert(count('cast')==0)",
    'wrong_trigger_slot_does_not_cast': "local c=configured('ability');c:arm('bot1');c:observeAbility(ROSTER.guest.ps,2);c:pump();assert(count('cast')==0 and row(c).state=='armed')",
    'roster_playerstate_identity_is_checked_on_hook': "local c=configured('ability');c:arm('bot1');local ps=object('otherPS','PMPlayerState');ps.address=ROSTER.guest.ps.address;c:observeAbility(ps,3);c:pump();assert(count('cast')==0)",
    'exact_pawn_links_reject_cross_owner': "ROSTER.bot1.pawn.controller=ROSTER.bot2.controller;local c=make();failed(function()c:configure(spec())end);assert(count('cast')==0)",
    'ability_avatar_mismatch_rejects_setup': "ROSTER.bot1.ps.AbilitySystemComponent.AvatarActor=ROSTER.bot2.pawn;local c=make();failed(function()c:configure(spec())end)",
    'world_swap_before_trigger_dispatch_fences_cast': "local c=configured('ability');c:arm('bot1');c:observeAbility(ROSTER.guest.ps,3);WORLD=object('next-world','World');WORLD.NetDriver=object('next-driver','NetDriver');c:pump();assert(count('cast')==0 and row(c).state=='invalid')",
    'party_swap_before_dispatch_fences_cast': "local c=configured();c:run('bot1');PARTY='host';c:pump();assert(count('cast')==0)",
    'trigger_pawn_replaced_before_dispatch_fences_cast': "local c=configured('ability');c:arm('bot1');c:observeAbility(ROSTER.guest.ps,3);replace('guest');c:pump();assert(count('cast')==0)",
    'target_pawn_swapped_during_prepared_helper_lookup_fences_cast': "local c=configured();c:run('bot1');ON_FIND=function()ON_FIND=nil;replace('self')end;c:pump();assert(count('cast')==0 and row(c).accepted==false)",
    'core_swapped_during_prepared_helper_lookup_fences_cast': "local c=make();local s=spec();s.target_kind='core';c:configure(s);c:run('bot1');ON_FIND=function()ON_FIND=nil;GS.CurrentRock=object('core2','PMRock')end;c:pump();assert(count('cast')==0)",
    'core_target_uses_current_authoritative_actor': "local c=make();local s=spec();s.target_kind='core';c:configure(s);c:run('bot1');c:pump();assert(HELPERS[1].LastCommand.target==CORE)",
    'point_aim_uses_scalar_destination': "local c=make();local s=spec();s.target_kind='point';s.point={x=100,y=200,z=92};c:configure(s);c:run('bot1');c:pump();local a=HELPERS[1].LastCommand;assert(a.x==100 and a.y==200 and a.target==nil)",
    'native_rejection_stays_disarmed': "CAST_REJECT=true;local c=configured();c:run('bot1');c:pump();c:pump();assert(count('cast')==1 and row(c).accepted==false and row(c).state=='disarmed')",
    'helper_configuration_rejected_before_cast': "CONFIGURE_REJECT=true;local c=make();failed(function()c:configure(spec())end);assert(count('cast')==0 and row(c)==nil and count('destroy')==1 and next(c.helpers)==nil)",
    'timer_elapsed_only_queues_until_game_thread_pump': "local c=make();local s=spec();s.delay=.5;c:configure(s);c:run('bot1');c:pump();local h=HELPERS[1];assert(count('cast')==0 and count('schedule')==1);c:timerElapsed(h,h.generation);assert(count('cast')==0);c:pump();assert(count('cast')==1)",
    'timer_callback_wrong_actor_or_generation_is_ignored': "local c=make();local s=spec();s.delay=.5;c:configure(s);c:run('bot1');c:pump();local h=HELPERS[1];c:timerElapsed(object('foreign','ModActor_C'),h.generation);c:timerElapsed(h,h.generation+1);c:pump();assert(count('cast')==0)",
    'late_timer_after_stop_never_casts': "local c=make();local s=spec();s.delay=.5;c:configure(s);c:run('bot1');c:pump();local h=HELPERS[1];local generation=h.generation;c:stopRule('bot1');c:timerElapsed(h,generation);c:pump();assert(count('cast')==0)",
    'timer_after_party_change_cannot_execute': "local c=make();local s=spec();s.delay=.5;c:configure(s);c:run('bot1');c:pump();local h=HELPERS[1];PARTY='host';c:timerElapsed(h,h.generation);c:pump();assert(count('cast')==0)",
    'distinct_bots_keep_independent_timers': "local c=make();for i=1,2 do local s=spec('bot'..i);s.delay=.5;c:configure(s);c:run('bot'..i)end;c:pump();assert(#HELPERS==2);for _,h in ipairs(HELPERS)do c:timerElapsed(h,h.generation)end;c:pump();assert(count('cast')==2)",
    'native_cast_hook_cannot_replay_rule': "local c=configured('ability');c:arm('bot1');ON_CAST=function()c:observeAbility(ROSTER.guest.ps,3);c:pump()end;c:observeAbility(ROSTER.guest.ps,3);c:pump();assert(count('cast')==1)",
    'game_thread_trigger_dispatches_without_maintenance_latency': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');CALLS={};c:observeAbility(ROSTER.guest.ps,3);assert(count('cast')==1 and count('load')==0 and count('spawn')==0 and count('hook')==0);c:pump();assert(count('cast')==1)",
    'game_thread_delay_starts_at_trigger_and_elapsed_dispatches_immediately': "GAME_THREAD=true;local c=make();local s=spec('bot1','ability');s.delay=.3;c:configure(s);c:arm('bot1');CALLS={};c:observeAbility(ROSTER.guest.ps,3);local h=HELPERS[1];assert(count('schedule')==1 and h.delay==.3 and count('cast')==0);c:timerElapsed(h,h.generation);assert(count('cast')==1 and count('load')==0 and count('spawn')==0 and count('hook')==0)",
    'missing_game_thread_probe_uses_safe_maintenance_fallback': "IsInGameThread=nil;local c=configured('ability');c:arm('bot1');c:observeAbility(ROSTER.guest.ps,3);assert(count('cast')==0);c:pump();assert(count('cast')==1)",
    'unprepared_helper_is_never_created_in_native_event': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');c.helpers.bot1=nil;CALLS={};c:observeAbility(ROSTER.guest.ps,3);assert(count('cast')==0 and count('load')==0 and count('spawn')==0 and row(c).state=='disarmed')",
    'event_boundary_invalidates_before_immediate_dispatch': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');c.boundary='Pawn changed';c:observeAbility(ROSTER.guest.ps,3);assert(count('cast')==0 and row(c).state=='invalid' and c.boundary==nil)",
    'prepared_helpers_are_created_only_once_during_setup': "local c=configured('ability');assert(count('spawn')==1 and count('hook')==1);GAME_THREAD=true;for i=1,20 do c:arm('bot1');c:observeAbility(ROSTER.guest.ps,3)end;assert(count('cast')==20 and count('spawn')==1 and count('hook')==1)",
    'game_thread_native_cast_reentry_cannot_replay_rule': "GAME_THREAD=true;local c=configured('ability');c:arm('bot1');ON_CAST=function()c:observeAbility(ROSTER.guest.ps,3)end;c:observeAbility(ROSTER.guest.ps,3);assert(count('cast')==1 and row(c).state=='disarmed')",
    'nested_event_retains_outer_no_helper_creation_guard': "GAME_THREAD=true;local c=make();for i=1,2 do c:configure(spec('bot'..i,'ability'));c:arm('bot'..i)end;CALLS={};local nested=false;ON_CAST=function(actor)if not nested then nested=true;local other=actor.Bot==ROSTER.bot1.pawn and 'bot2' or 'bot1';c.helpers[other]=nil;c:observeAbility(ROSTER.guest.ps,3)end end;c:observeAbility(ROSTER.guest.ps,3);assert(count('cast')==1 and count('load')==0 and count('spawn')==0)",
    'placement_uses_owned_native_bot_helper_and_capsule_center': "local c=configured();assert(c:place('bot1',{x=100,y=200,z=92},90));assert(count('place')==1 and ROSTER.bot1.pawn.position.X==100 and ROSTER.bot1.pawn.position.Z==184)",
    'collision_adjustment_reverts_exact_origin_and_heading': r"""
        local c=configured();local bot=ROSTER.bot1.pawn;bot.yaw=71
        ON_PLACE=function(actor)actor.Bot.position.X=125;ON_PLACE=nil end
        local problem=failed(function()c:place('bot1',{x=100,y=200,z=0},90)end)
        assert(problem:find('previous position retained')and count('place')==2)
        assert(bot.position.X==10 and bot.position.Y==20 and bot.position.Z==92 and bot.yaw==71)
    """,
    'rollback_blocked_never_claims_original_position_retained': r"""
        local c=configured();ON_PLACE=function(actor)actor.Bot.position.X=125 end
        local problem=failed(function()c:place('bot1',{x=100,y=200,z=0},90)end)
        assert(problem:find('could not be restored')and count('place')==2)
    """,
    'synchronous_replacement_does_not_write_to_new_pawn': r"""
        local c=configured();ON_PLACE=function()replace('bot1')end
        failed(function()c:place('bot1',{x=100,y=200,z=0},90)end)
        assert(count('place')==1 and not ROSTER.bot1.pawn.position)
    """,
    'failed_placement_keeps_original_position': "PLACE_REJECT=true;local c=configured();failed(function()c:place('bot1',{x=100,y=200,z=92},90)end);assert(ROSTER.bot1.pawn.position==nil)",
    'active_native_spec_prevents_cast': "local c=configured();ROSTER.bot1.ps.AbilitySystemComponent.ActivatableAbilities.Items[1].ActiveCount=1;c:run('bot1');c:pump();assert(count('cast')==0)",
    'ending_native_instance_prevents_cast': "local c=configured();local inst=object('ability','GameplayAbility');inst.bIsActive=false;inst.bIsAbilityEnding=true;ROSTER.bot1.ps.AbilitySystemComponent.ActivatableAbilities.Items[1].ReplicatedInstances=array({inst});c:run('bot1');c:pump();assert(count('cast')==0)",
    'unknown_native_instance_flags_do_not_bypass_cast_guard': "local c=configured();local inst=object('ability','GameplayAbility');inst.bIsActive=false;ROSTER.bot1.ps.AbilitySystemComponent.ActivatableAbilities.Items[1].ReplicatedInstances=array({inst});c:run('bot1');c:pump();assert(count('cast')==0)",
    'unknown_native_spec_flags_do_not_bypass_cast_guard': "local c=configured();ROSTER.bot1.ps.AbilitySystemComponent.ActivatableAbilities.Items[1].PendingRemove=nil;c:run('bot1');c:pump();assert(count('cast')==0)",
    'wrapped_native_false_flags_admit_idle_bot': "local c=configured();local item=ROSTER.bot1.ps.AbilitySystemComponent.ActivatableAbilities.Items[1];item.ActiveCount=REFERENCE(0);item.PendingRemove=REFERENCE(false);item.RemoveAfterActivation=REFERENCE(false);local inst=object('ability','GameplayAbility');inst.bIsActive=REFERENCE(false);inst.bIsAbilityEnding=REFERENCE(false);item.ReplicatedInstances=array({inst});c:run('bot1');c:pump();assert(count('cast')==1)",
    'invalid_activity_count_rejects_receipt_before_native_cast': "local c=configured();ROSTER.bot1.ps.AbilitySystemComponent.ActivatableAbilities.Items[1].ActiveCount=-1;assert(not c:run('bot1'));c:pump();assert(count('cast')==0)",
    'missing_capsule_cannot_place_bot': "local c=configured();ROSTER.bot1.pawn.CapsuleComponent=nil;failed(function()c:place('bot1',{x=100,y=200,z=0},90)end);assert(count('place')==0)",
    'invalid_collision_height_cannot_place_bot': "local c=configured();for _,height in ipairs({0,1000,math.huge,0/0})do ROSTER.bot1.pawn.CapsuleComponent.height=height;failed(function()c:place('bot1',{x=100,y=200,z=0},90)end)end;assert(count('place')==0)",
    'reconfigured_replacement_bot_cannot_reuse_old_bound_helper': "local c=configured();c:run('bot1');c:pump();local previous=HELPERS[1];local fresh=replace('bot1');c:configure(spec());c:run('bot1');c:pump();assert(count('cast')==2 and HELPERS[#HELPERS].LastCommand.bot==fresh and previous~=HELPERS[#HELPERS])",
    'stop_destroys_only_exact_owned_helper': "local c=configured();c:run('bot1');c:pump();c:stop('Exit');assert(count('destroy')==1);c:pump();assert(count('cast')==1)",
    'spoofed_helper_path_is_not_destroyed': "local c=configured();c:run('bot1');c:pump();local prior=HELPERS[1];local foreign=object(prior.name,'ModActor_C');c:stop('Exit');assert(not foreign.destroying and count('destroy')==0)",
}

sources = {PATH: PATH.read_text(encoding='utf-8-sig'), DOMAIN: DOMAIN.read_text(encoding='utf-8-sig')}
class ReferenceUserdata:
    def __init__(self, value):
        self.value = value

    def get(self, *args):
        return self.value

results = []
for name, body in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().REFERENCE = ReferenceUserdata
    try:
        lua.execute(SETUP)
        lua.globals().DOMAIN = lua.execute(sources[DOMAIN])
        lua.execute("package.preload.party_practice_bot_rules=function()return DOMAIN end")
        lua.globals().MODULE = lua.execute(sources[PATH])
        lua.execute(body)
        results.append({'name': name, 'passed': True})
    except Exception as exc:
        results.append({'name': name, 'passed': False, 'error': str(exc)})
receipt = {'passed': sum(item['passed'] for item in results), 'total': len(results), 'cases': results,
           'sources_sha256': {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                             for path in sources}}
print(json.dumps(receipt, indent=2))
raise SystemExit(0 if receipt['passed'] == receipt['total'] else 1)
