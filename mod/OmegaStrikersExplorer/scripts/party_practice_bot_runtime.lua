-- Practice bot rules: Lua owns validated rules, participants and pending work.
-- BP owns native cast-data construction and cancellable engine timers. Native
-- game actors own movement/ability replication; guests issue no bot commands.
-- Callbacks retain scalar receipts only. Prepared rules drain synchronously on
-- verified game-thread events; the existing pump is the off-thread fallback.
local H=require("UEHelpers")
local domain=require("party_practice_bot_rules")
local M={}
local CLASS="/Game/Mods/OSPlusDebugPracticeBotRules/ModActor.ModActor_C"
M.helperClassPath=CLASS
local nextEpoch=0
local timerHookInstalled,rangeHookInstalled,moveHookInstalled,activeRuntime=false,false,false,nil
local function unwrap(v)
    if type(v)~="userdata"then return v end
    local ok,r=pcall(function()return v:get()end)
    if ok then return r end
    return v
end
local function text(v)return type(v)=="string"and v or v:ToString()end
local function path(v)return v:GetFullName():match("^[^ ]+ (.+)$")end
local function key(v)return v:GetFullName().."@"..v:GetAddress()end
local function vector(v)return {x=v.X,y=v.Y,z=v.Z}end
local function integer(v,lo,hi)return type(v)=="number"and v==math.floor(v)and v>=lo and v<=hi end
local function finite(v,lo,hi)return type(v)=="number"and v==v and v>=lo and v<=hi end
local function rangeTrigger(kind)return kind=="core_enter"or kind=="core_exit_warning"end
function M.new(d)
    local self={helpers={},timers={},moves={},watch={},ranges={},rangePrepared={},rangeCapabilities={},changes={},generation=0,eventSequence=0}
    local abilityClass=StaticFindObject("/Script/Prometheus.PMGameplayAbility")
    activeRuntime=self
    local engine,scope,inEvent,drainChanges,drainEvent,nestedEvent
    local function same(a,b)return d.valid(a)and d.valid(b)and key(a)==key(b)end
    local function live(o,w)return d.valid(o)and not o:IsActorBeingDestroyed()and same(o:GetWorld(),w)end
    local function current(w,pc,gm,gs,role,revision)
        if role==nil then w,pc,gm,gs,role,revision=d.context()end
        assert(role=="host"and pc:HasAuthority()and gs:HasAuthority()and gm:HasAuthority()
            and pc:IsLocalController()and pc:IsInPracticeGameMode()and gs.CurrentMatchPhase==5
            and live(pc,w)and live(gs,w)and live(gm,w)and d.valid(w.NetDriver)
            and not d.valid(w.NetDriver.ServerConnection),"Only the active Practice host controls bots")
        local ctx={active=true,role=role,session=revision,world=key(w),party=d.partyIdentity()}
        if scope then assert(scope.session==ctx.session and scope.world==ctx.world and scope.party==ctx.party,
            "Practice bot session changed")else scope=ctx end
        return ctx,w,pc,gm,gs
    end
    local function native(token)
        -- A synchronous cast can unpossess this bot or change a target
        -- before the current batch finishes. Fence its use immediately,
        -- but only tear down the helper after the native call has returned.
        if next(self.changes)then
            for _,pending in pairs(self.changes)do
                assert(pending.token~=token,"Practice participant changed")
            end
        end
        -- resolveTarget already admits the live host. Check our scope on
        -- that same observation, never cache a target across a dispatch.
        local rw,rpc,gm,rgs,ps,owner,pawn,role,revision=d.controls():resolveTarget(token)
        local _,w,pc,_,gs=current(rw,rpc,gm,rgs,role,revision)
        assert(same(rw,w)and live(ps,w)and live(owner,w)and live(pawn,w)
            and same(ps:GetPawn(),pawn)and same(pawn.PlayerState,ps)and same(pawn:GetController(),owner)
            and same(owner.PlayerState,ps)and same(ps:GetOwner(),owner),"Practice bot participant changed")
        return w,pc,gs,ps,owner,pawn
    end
    local function activeCast(asc)
        local items=asc.ActivatableAbilities.Items
        local count=items:GetArrayNum();assert(integer(count,0,128),"Practice abilities are unavailable")
        for i=1,count do
            local item=unwrap(items[i])
            local activeCount=unwrap(item.ActiveCount)
            assert(integer(activeCount,0,255),"Practice ability activity is unavailable")
            -- One blocker is decisive. A ready result still requires every
            -- spec and instance to pass on the same observation.
            if activeCount>0 or unwrap(item.PendingRemove)~=false or unwrap(item.RemoveAfterActivation)~=false then return true end
            for _,instances in ipairs({item.NonReplicatedInstances,item.ReplicatedInstances})do
                local n=instances:GetArrayNum();assert(integer(n,0,64),"Practice ability instances unavailable")
                for j=1,n do
                    local instance=unwrap(instances[j])
                    if not d.valid(instance)or unwrap(instance.bIsActive)~=false or unwrap(instance.bIsAbilityEnding)~=false then return true end
                end
            end
        end
        return false
    end
    local function receipt(token,checkCast)
        local _,_,_,ps,owner,pawn=native(token)
        local asc=ps.AbilitySystemComponent
        assert(d.valid(asc)and same(asc.OwnerActor,ps)and same(asc.AvatarActor,pawn),"Practice ability owner changed")
        local active
        if checkCast then active=activeCast(asc)end
        local r={token=token,identity=key(pawn),ps=key(ps),controller=key(owner),bot=ps:IsABot(),
            authority=pawn:HasAuthority()and ps:HasAuthority()and owner:HasAuthority(),
            ready=pawn:IsFullyInitialized()and not pawn:IsDead(),active_cast=active,
            position=vector(pawn:K2_GetActorLocation())}
        self.watch[ps:GetAddress()]={token=token,ps=r.ps,identity=r.identity,bot=r.bot}
        return r
    end
    -- Use a just-checked owner for an immediate helper lookup. Never reuse
    -- this set of objects after a cast, callback or change of frame.
    local function resolveHelper(token,expected,w,pc,ps,pawn)
        assert(ps:IsABot()and pawn:IsBotControlled()and (not expected or key(pawn)==expected),"Practice bot was replaced")
        local saved=self.helpers[token]
        assert(not inEvent or (saved and saved.pawn==key(pawn)),"Bot rule helper is not prepared for this pawn")
        if saved and saved.pawn~=key(pawn)then
            local old=StaticFindObject(saved.path)
            if d.valid(old)and key(old)==saved.identity and not old:IsActorBeingDestroyed()then old:OSPlus_Cancel();old:K2_DestroyActor()end
            for id,timer in pairs(self.timers)do if timer.helper==saved.identity then self.timers[id]=nil end end
            for id,move in pairs(self.moves)do if move.helper==saved.identity then self.moves[id]=nil end end
            for id,observer in pairs(self.ranges)do if observer.helper==saved.identity then self.ranges[id]=nil end end
            if self.rangePrepared[token]and self.rangePrepared[token].geometry.pawn~=key(pawn)then self.rangePrepared[token]=nil end
            if self.rangeCapabilities[token]and self.rangeCapabilities[token].pawn~=key(pawn)then self.rangeCapabilities[token]=nil end
            self.helpers[token]=nil;saved=nil
        end
        if saved then
            local actor=StaticFindObject(saved.path)
            assert(live(actor,w)and key(actor)==saved.identity and same(actor:GetOwner(),pc)
                and path(actor:GetClass())==CLASS and actor.Epoch==saved.epoch and actor.Configured==true
                and same(actor.ConfiguredBot,pawn)and same(actor.ConfiguredController,pc),"Practice bot helper changed")
            return actor
        end
        local cls=d.loadClass(CLASS)
        assert(d.valid(cls)and cls:IsAnyClass()and path(cls)==CLASS,"Bot rule helper is unavailable")
        local instance=d.instance(w)
        assert(d.valid(instance)and same(instance:GetWorld(),w),"Bot rule class owner changed")
        local refs=instance.ReferencedObjects;local count=refs:GetArrayNum()
        assert(integer(count,0,4095),"Bot rule reference ledger unavailable")
        local retained=false
        for i=1,count do if same(unwrap(refs[i]),cls)then retained=true;break end end
        if not retained then refs[count+1]=cls;assert(same(unwrap(refs[count+1]),cls),"Bot rule class retention failed")end
        nextEpoch=nextEpoch+1;assert(nextEpoch<2147483647,"Bot rule epoch exhausted")
        local epoch=nextEpoch
        local transform={Translation={X=0,Y=0,Z=0},Rotation={X=0,Y=0,Z=0,W=1},Scale3D={X=1,Y=1,Z=1}}
        local gameplay=H.GetGameplayStatics()
        local actor=gameplay:BeginDeferredActorSpawnFromClass(w,cls,transform,1,pc)
        assert(live(actor,w)and same(actor:GetOwner(),pc),"Bot rule helper spawn failed")
        actor=gameplay:FinishSpawningActor(actor,transform)
        local ok,why=pcall(function()
            assert(actor:OSPlus_Configure(pc,pawn,epoch)==true and actor.Configured==true
                and actor.Epoch==epoch and actor.bReplicates==false and same(actor.ConfiguredBot,pawn)
                and same(actor.ConfiguredController,pc),"Bot rule helper rejected configuration")
            if not timerHookInstalled then
                RegisterHook(CLASS..":OSPlus_TimerElapsed",function(subject,generation)
                    if activeRuntime then activeRuntime:timerElapsed(unwrap(subject),unwrap(generation))end
                end)
                timerHookInstalled=true
            end
            self.helpers[token]={path=path(actor),identity=key(actor),epoch=epoch,pawn=key(pawn),owner=key(pc),world=key(w)}
        end)
        if not ok then
            if live(actor,w)and same(actor:GetOwner(),pc)and path(actor:GetClass())==CLASS then actor:K2_DestroyActor()end
            error(why)
        end
        return actor
    end
    local function helperFor(token,expected)
        local w,pc,_,ps,_,pawn=native(token)
        return resolveHelper(token,expected,w,pc,ps,pawn)
    end
    local function checked(token,expected)
        local w,pc,gs,ps,owner,pawn=native(token)
        assert(key(pawn)==expected.identity and key(ps)==expected.ps and key(owner)==expected.controller,
            "Practice participant changed before execution")
        return w,pc,gs,ps,owner,pawn
    end
    local function singlePressAbility(pawn,slot)
        assert(integer(slot,1,5),"Practice bot ability slot is unavailable")
        local ability=pawn:GetAbilityCDOFromSlot(slot)
        assert(d.valid(abilityClass)and d.valid(ability)and ability:IsA(abilityClass),"Practice bot ability is unavailable")
        local castType=unwrap(ability.InputCastType)
        assert(integer(castType,0,2),"Practice bot ability input type is unavailable")
        assert(castType~=2,"Hold/release bot actions are not supported yet")
        return ability
    end
    -- A false helper result can precede the native activation attempt.
    -- Sample once on scripted failures only, never resend or infer the cause.
    local function logRejectedCast(command,bot,actor,before)
        local token,slot=command.bot_token,command.action_slot
        local ok,details=pcall(function()
            local w,_,_,ps,_,pawn=checked(token,bot)
            assert(live(actor,w)and ps:IsABot()and pawn:IsBotControlled())
            local after=unwrap(actor.CastCount)
            local attempted="unknown"
            if integer(before,0,2147483647)then
                if after==before+1 then attempted="true"elseif after==before then attempted="false"end
            end
            local component=ps.AbilitySystemComponent
            assert(d.valid(component)and same(component.OwnerActor,ps)and same(component.AvatarActor,pawn))
            local ability=singlePressAbility(pawn,slot)
            local cooldown=ability.CooldownGameplayEffectClass
            local count=d.valid(cooldown)and component:GetGameplayEffectCount(cooldown,component,false)or "unknown"
            local charges,infos={},ps.AbilityChargesInfos
            local n=infos:GetArrayNum();assert(integer(n,0,128))
            for i=1,n do
                local info=unwrap(infos[i])
                if unwrap(info.Slot)==slot then
                    charges[#charges+1]=string.format("%d/%d@%.3fs",unwrap(info.CurrentCharges),
                        unwrap(info.MaxCharges),unwrap(info.CurrentRechargeTime))
                end
            end
            return "native_attempt="..attempted.." own_cooldown_effects="..count
                .." slot_charges="..(#charges>0 and table.concat(charges,",")or "none")
        end)
        d.log("BOT_CAST rejected target="..token.." slot="..slot.." "..(ok and details or "state=unavailable"))
    end
    local function rangeGeometry(pawn,slot)
        assert(integer(slot,1,4),"This ability has no supported Core range footprint")
        local ability=singlePressAbility(pawn,slot)
        local info=ability.TargetingInfo
        local mode,shape=unwrap(info.TargetingMode),unwrap(info.TargetingShape)
        assert(mode==0,"Core range supports local Direction abilities only")
        assert(shape==0 or shape==1,"This ability's native range shape is not supported yet")
        assert(unwrap(info.bUseCreationLogic)==false,"Creation-driven ability ranges are not supported yet")
        local offset=unwrap(info.ForwardPositionOffset)
        assert(finite(offset,-10000,10000),"Native ability range offset is unavailable")
        local ignoreSize=unwrap(info.bIgnoreSizeForwardOffset)
        assert(ignoreSize==true,"Shape-based forward ability offsets are not supported yet")
        local size=ability:GetTargetingBasedHitVolumeSize(pawn,true)
        local x,y=unwrap(size.X),unwrap(size.Y)
        assert(finite(x,0,20000)and x>0,"Native ability range size is unavailable")
        if shape==0 then assert(finite(y,0,20000)and y>0,"Native ability range width is unavailable")end
        local affected,indicator=unwrap(info.bAffectedByCharacterSize),unwrap(info.bUseAbilityRangeForIndicators)
        assert(type(affected)=="boolean"and type(indicator)=="boolean","Native ability range settings are unavailable")
        -- Native GetTargetingBasedHitVolumeSize applies current character
        -- modifiers and returns full rectangle sizes or the circle diameter.
        -- Arcs and projectile travel are intentionally outside this footprint.
        return {pawn=key(pawn),ability=key(ability),slot=slot,mode=mode,shape=shape,
            x=x/2,y=shape==0 and y/2 or 0,offset=offset,ignoreSize=ignoreSize,
            affected=affected,indicator=indicator}
    end
    local function sameGeometry(a,b)
        if not a or not b then return false end
        for _,name in ipairs({"pawn","ability","slot","mode","shape","x","y","offset","ignoreSize","affected","indicator"})do
            if a[name]~=b[name]then return false end
        end
        return true
    end
    local function rangeActor(id)
        local record=self.ranges[id]
        if not record then return end
        local _,w,pc=current()
        local actor=StaticFindObject(record.path)
        assert(live(actor,w)and key(actor)==record.helper and same(actor:GetOwner(),pc)
            and path(actor:GetClass())==CLASS and unwrap(actor.Epoch)==record.epoch,"Practice Core range helper changed")
        return actor,record
    end
    local function nativeRangeGeometry(actor,geometry,generation,coreIdentity)
        return unwrap(actor.RangeGeneration)==generation and unwrap(actor.RangeSlot)==geometry.slot
            and unwrap(actor.RangeShape)==geometry.shape and unwrap(actor.RangeSizeX)==geometry.x
            and unwrap(actor.RangeSizeY)==geometry.y and unwrap(actor.RangeForwardOffset)==geometry.offset
            and d.valid(actor.RangeCore)and key(actor.RangeCore)==coreIdentity
    end
    local function cancelRange(id)
        local record=self.ranges[id]
        self.ranges[id]=nil
        if not record then return end
        local actor=StaticFindObject(record.path)
        -- Retirement remains safe after the session boundary closes. Stop
        -- only this exact helper, never a new actor occupying its old path.
        if d.valid(actor)and not actor:IsActorBeingDestroyed()and key(actor)==record.helper
            and d.valid(actor:GetOwner())and key(actor:GetOwner())==record.owner
            and d.valid(actor:GetWorld())and key(actor:GetWorld())==record.world
            and path(actor:GetClass())==CLASS and unwrap(actor.Epoch)==record.epoch
            and unwrap(actor.RangeGeneration)==record.generation then
            actor:OSPlus_StopRange()
        end
    end
    local returning={}
    local function changed(token,state,detail,generation,index,kind,slot,aim,ai,rejectedSlot)
        -- Only surface an actual native refusal. Reactive misses are expected.
        -- Resolve a display name on that edge only. Never retain a native object.
        if rejectedSlot and not ai then
            local ok,name=pcall(function()
                local _,_,_,ps=native(token)
                local data=ps.ChosenCharacterData
                if d.valid(data) then return text(data.InGameName) end
            end)
            self.castFailure={token=token,step=index or 1,slot=rejectedSlot,
                name=ok and type(name)=="string" and name~="" and name or nil}
            self.castNoticeRevision=(self.castNoticeRevision or 0)+1
        elseif self.castFailure and self.castFailure.token==token then
            self.castFailure=nil
            self.castNoticeRevision=self.castNoticeRevision+1
        end
        self.generation=self.generation+1
        returning[token]=ai and (state=="armed"or state=="scheduled")or nil
        self.reactive=next(returning)~=nil
        if d.log then
            -- One line per existing state transition. The Windows process clock
            -- helps compare dispatches within a run, not animation or contact.
            local step=kind and (" step="..index.." kind="..kind
                ..(slot and (" slot="..slot.." aim="..tostring(aim)) or "")) or ""
            d.log("BOT_RULE target="..token.." state="..state.." clock_ms="..math.floor(os.clock()*1000+.5)
                .." generation="..tostring(generation)..step.." detail="..tostring(detail or ""))
        end
    end
    local function cancelMove(id)
        local record=self.moves[id];self.moves[id]=nil
        if not record then return end
        local actor=StaticFindObject(record.path)
        if d.valid(actor)and not actor:IsActorBeingDestroyed()and key(actor)==record.helper
            and d.valid(actor:GetOwner())and key(actor:GetOwner())==record.owner
            and d.valid(actor:GetWorld())and key(actor:GetWorld())==record.world
            and path(actor:GetClass())==CLASS and unwrap(actor.Epoch)==record.epoch
            and unwrap(actor.MoveGeneration)==record.generation then actor:OSPlus_StopMove()end
    end
    local function cancelTimer(id)
        local timer=self.timers[id];self.timers[id]=nil
        if not timer then return end
        -- Cancellation must never resolve a new pawn or recreate a helper.
        -- OSPlus_Cancel also stops walking and range observation, so never
        -- send it to a later generation on the same actor.
        local actor=StaticFindObject(timer.path)
        if d.valid(actor)and not actor:IsActorBeingDestroyed()and key(actor)==timer.helper
            and d.valid(actor:GetOwner())and key(actor:GetOwner())==timer.owner
            and d.valid(actor:GetWorld())and key(actor:GetWorld())==timer.world
            and path(actor:GetClass())==CLASS and unwrap(actor.Epoch)==timer.epoch
            and unwrap(actor.ScheduledGeneration)==timer.generation then actor:OSPlus_Cancel()end
    end
    -- Read the host once, at reaction time. The native observer aims through
    -- the Core, but a narrow Strike can miss at a different angle. Check the
    -- intended return against the same helper's exact footprint first.
    local function returnAim(command,actor,bot,core)
        if unwrap(actor.RangeActive)~=true or unwrap(actor.RangeInside)~=true
            or unwrap(actor.RangeEpisode)~=command.episode then return nil,"Core left before reaction"end
        -- A temporary KO can make the host's roster resolution fail.
        -- Skip this return and keep the drill ready for the next entry.
        local available,_,_,_,ps,_,host=pcall(native,"self")
        if not available or ps:IsABot()or not host:IsFullyInitialized()or host:IsDead()then return nil,"Return blocked"end
        local pos=vector(host:K2_GetActorLocation())
        local b,c=bot.position,core.position
        local origin,position={X=b.x,Y=b.y,Z=b.z},{X=c.x,Y=c.y,Z=c.z}
        local function covers(x,y)
            return actor:OSPlus_RangeContains(position,origin,{X=x,Y=y,Z=0})==true
        end
        local dx,dy=pos.x-b.x,pos.y-b.y
        local distance=math.sqrt(dx*dx+dy*dy)
        if not finite(distance,1,20000)then return nil,"Return blocked"end
        local x,y=dx/distance,dy/distance
        local angle=0
        if command.ai==2 then
            -- Avoid reseeding or consuming the game's random stream.
            local saved=self.helpers[command.bot_token]
            local seed=saved.angleSeed or (math.floor(os.clock()*1000000)+saved.epoch)%2147483646+1
            saved.angleSeed=seed*48271%2147483647
            angle=(saved.angleSeed%2==0 and 1 or -1)*math.rad(9+saved.angleSeed%15)
        elseif command.ai==3 then
            -- Play away from the host's lateral momentum. Against a still
            -- player favor the free lane towards the center of the field.
            local movement=host.CharacterMovement
            assert(d.valid(movement)and same(movement:GetOwner(),host),"Practice host movement changed")
            local v=movement.Velocity
            local lateral=v.Y*x-v.X*y
            if math.abs(lateral)<30 then lateral=pos.y*x-pos.x*y end
            angle=(lateral>=0 and -1 or 1)*math.min(math.rad(23),math.atan(180/distance))
        end
        if angle~=0 then
            local cos,sin=math.cos(angle),math.sin(angle)
            local ax,ay=x*cos-y*sin,x*sin+y*cos
            if covers(ax,ay)then return {x=b.x+ax*distance,y=b.y+ay*distance,z=b.z}end
        end
        if covers(x,y)then return {x=pos.x,y=pos.y,z=b.z}end
        local cx,cy=c.x-b.x,c.y-b.y
        local length=math.sqrt(cx*cx+cy*cy)
        if length>0 and covers(cx/length,cy/length)then return c end
        return nil,"Core left before reaction"
    end
    engine=domain.new({
        context=function()return current()end,resolve=function(token)return receipt(token,true)end,
        gameTime=function()
            local _,w=current()
            return H.GetGameplayStatics():GetTimeSeconds(w)
        end,
        resolveParticipant=function(token)return receipt(token,false)end,
        resolveCore=function(_,optional)
            local _,w,_,_,gs=current();local core=gs.CurrentRock
            if optional and not live(core,w)then return nil end
            assert(live(core,w)and core:HasAuthority(),"Practice Core is unavailable")
            return {identity=key(core),ready=true,position=vector(core:K2_GetActorLocation()),core=true}
        end,
        execute=function(command,bot,aim)
            local w,pc,_,ps,_,pawn=checked(command.bot_token,bot)
            local actor=resolveHelper(command.bot_token,bot.identity,w,pc,ps,pawn)
            local target
            if command.target_kind=="participant"then
                local _,_,_,_,_,pawn=checked(command.target_token,aim);target=pawn
            elseif command.target_kind=="core"then
                local _,w,_,_,gs=current();target=gs.CurrentRock
                assert(live(target,w)and key(target)==aim.identity,"Practice Core changed before cast")
            end
            local p=aim.position;assert(p,"Bot aim position unavailable")
            if command.ai then
                local reason
                p,reason=returnAim(command,actor,bot,aim)
                if not p then return false,reason end
            end
            -- A form change can replace the slot on the same pawn after setup.
            -- Single Press rules must never begin an unowned held channel.
            local w,_,gs,_,_,pawn=checked(command.bot_token,bot)
            singlePressAbility(pawn,command.action_slot)
            if command.ai then
                assert(live(target,w)and same(gs.CurrentRock,target)and target:HasAuthority(),
                    "Practice Core changed before cast")
                if unwrap(actor.RangeActive)~=true or unwrap(actor.RangeInside)~=true
                    or unwrap(actor.RangeEpisode)~=command.episode then return false,"Core left before reaction"end
            end
            local before=not command.ai and d.log and unwrap(actor.CastCount)
            local accepted=actor:OSPlus_Cast(command.action_slot,p.x,p.y,p.z,target,1,false,0)==true
            assert(actor.LastCastAccepted==accepted,"Bot cast receipt differs from native return")
            if command.ai then return accepted,accepted and "Return accepted"or "Return blocked"end
            if not accepted and d.log then logRejectedCast(command,bot,actor,before)end
            return accepted,accepted and "Action accepted"or "Action rejected: cooldown, targeting or current ability state"
        end,
        startMove=function(command,bot,ctx,generation,callback)
            local w,pc,_,ps,_,pawn=checked(command.bot_token,bot)
            local p=command.point
            for _,axis in ipairs({"x","y","z"})do assert(finite(p[axis],-20000,20000),"Movement destination is outside the arena")end
            local movement=pawn.CharacterMovement
            assert(d.valid(movement)and same(movement:GetOwner(),pawn),"Bot movement component changed")
            local actor=resolveHelper(command.bot_token,bot.identity,w,pc,ps,pawn)
            local saved=self.helpers[command.bot_token]
            local id=saved.identity..":move:"..generation
            self.moves[id]={token=command.bot_token,path=saved.path,helper=saved.identity,epoch=saved.epoch,
                owner=key(pc),world=key(w),pawn=bot.identity,controller=bot.controller,generation=generation,
                session=ctx.session,party=ctx.party,point={x=p.x,y=p.y,z=p.z},callback=callback}
            local ok,accepted=pcall(function()
                return actor:OSPlus_StartMove(p.x,p.y,p.z,generation)==true and unwrap(actor.MoveActive)==true
                    and unwrap(actor.MoveGeneration)==generation and actor:IsActorTickEnabled()==true
            end)
            if not ok or not accepted then cancelMove(id);error(ok and "Native bot walking was rejected"or accepted)end
            return id
        end,
        cancelMove=cancelMove,
        place=function(bot,p,yaw)
            local _,_,_,_,_,pawn=checked(bot.token,bot)
            local capsule=pawn.CapsuleComponent
            assert(d.valid(capsule),"Bot collision capsule unavailable")
            local height=capsule:GetScaledCapsuleHalfHeight()
            assert(type(height)=="number"and height==height and height>0 and height<1000,"Bot collision height unavailable")
            local actor=helperFor(bot.token,bot.identity)
            checked(bot.token,bot)
            local original,heading=vector(pawn:K2_GetActorLocation()),pawn:K2_GetActorRotation().Yaw
            local function at(point,direction)
                local here=pawn:K2_GetActorLocation()
                return math.abs(here.X-point.x)<=1 and math.abs(here.Y-point.y)<=1 and math.abs(here.Z-point.z)<=1
                    and math.abs((pawn:K2_GetActorRotation().Yaw-direction+180)%360-180)<=1
            end
            local function place(point,direction)
                local ok=actor:OSPlus_Place(point.x,point.y,point.z,direction)
                checked(bot.token,bot)
                assert(d.valid(actor) and same(actor.ConfiguredBot,pawn),"Practice bot was replaced")
                return ok==true and actor.LastPlaceSucceeded==true and at(point,direction)
            end
            -- TeleportTo may report success after moving the pawn aside for
            -- collision. A different location is not the player's selection.
            if not place({x=p.x,y=p.y,z=p.z+height+2},yaw) then
                assert(at(original,heading) or place(original,heading),
                    "Placement was blocked and its previous position could not be restored")
                error("Bot placement was blocked; previous position retained")
            end
            return true
        end,
        schedule=function(seconds,callback,token,generation)
            local actor=helperFor(token)
            local helper=self.helpers[token]
            local id=helper.identity..":"..generation
            self.timers[id]={callback=callback,helper=helper.identity,generation=generation,
                owner=helper.owner,world=helper.world,epoch=helper.epoch,path=helper.path}
            local ok,accepted=pcall(function()return actor:OSPlus_Schedule(seconds,generation)end)
            if not ok or accepted~=true then
                cancelTimer(id);error(ok and "Bot timer was rejected"or accepted)
            end
            return id
        end,
        cancel=cancelTimer,
        forgetTimer=function(id)self.timers[id]=nil end,
        armRange=function(command,bot,core,ctx,generation)
            assert(command.target_kind=="core","Core range rules must aim at the Core")
            local _,_,_,_,_,pawn=checked(command.bot_token,bot)
            local geometry=rangeGeometry(pawn,command.range_slot)
            local prepared=self.rangePrepared[command.bot_token]
            assert(prepared and sameGeometry(prepared.geometry,geometry),"Practice ability range changed; configure this rule again")
            local actor=helperFor(command.bot_token,bot.identity)
            local _,w,pc,_,gs=current();local currentCore=gs.CurrentRock
            assert(live(currentCore,w)and currentCore:HasAuthority()and key(currentCore)==core.identity,
                "Practice trigger Core changed")
            local saved=self.helpers[command.bot_token]
            local id=saved.identity..":range:"..generation
            local lead=command.trigger_kind=="core_exit_warning"and command.exit_lead or 0
            local record={token=command.bot_token,path=saved.path,helper=saved.identity,epoch=saved.epoch,
                owner=key(pc),world=key(w),pawn=bot.identity,core=core.identity,generation=generation,
                slot=command.range_slot,lead=lead,session=ctx.session,party=ctx.party}
            self.ranges[id]=record
            prepared.observation=record
            local ok,accepted=pcall(function()
                return actor:OSPlus_ArmRange(currentCore,generation,geometry.slot,geometry.shape,geometry.x,geometry.y,geometry.offset,lead)==true
                    and unwrap(actor.RangeActive)==true and nativeRangeGeometry(actor,geometry,generation,core.identity)
                    and unwrap(actor.RangeLeadSeconds)==lead
            end)
            if not ok or not accepted then
                cancelRange(id);error(ok and "Native Core range observation was rejected"or accepted)
            end
            return id
        end,
        cancelRange=cancelRange,
        validateRange=function(command,bot,core,event)
            local _,_,_,_,_,pawn=checked(command.bot_token,bot)
            local geometry=rangeGeometry(pawn,command.range_slot)
            local prepared=self.rangePrepared[command.bot_token]
            assert(prepared and sameGeometry(prepared.geometry,geometry),"Practice ability range changed")
            local observed=prepared.observation
            assert(observed and observed.pawn==bot.identity and observed.core==core.identity
                and observed.generation==event.generation and observed.slot==event.slot,"Practice range observation changed")
            local actor=helperFor(command.bot_token,bot.identity)
            assert(nativeRangeGeometry(actor,geometry,event.generation,core.identity)
                and unwrap(actor.RangeLeadSeconds)==observed.lead,"Native Core range configuration changed")
            if command.trigger_kind=="core_exit_warning"then
                assert(unwrap(actor.RangeRevision)==event.revision and unwrap(actor.RangeInside)==true,
                    "Core exit forecast changed before action")
            end
            return true
        end,
        changed=changed,
    })
    local function prepare(spec,identity)
        local _,_,_,_,_,pawn=native(spec.bot_token)
        assert(key(pawn)==identity,"Practice bot was replaced")
        local prepared,capability,walk
        if spec.steps then
            local checkedSlots={}
            for index,step in ipairs(spec.steps)do
                if step.kind=="action"and not checkedSlots[step.action_slot]then
                    local ok,why=pcall(singlePressAbility,pawn,step.action_slot)
                    assert(ok,"Step "..index..": "..tostring(why))
                    checkedSlots[step.action_slot]=true
                elseif step.kind=="move"then
                    walk=true
                end
            end
        else singlePressAbility(pawn,spec.action_slot)end
        if rangeTrigger(spec.trigger_kind)then
            assert(spec.target_kind=="core","Core range rules must aim at the Core")
            prepared={geometry=rangeGeometry(pawn,spec.range_slot)}
            capability={slot=spec.range_slot,pawn=identity,available=true,
                reason="Native Core footprint; forecasts use current movement"}
        end
        -- Prepare on the coordinator pump, before any ability or timer callback.
        -- Event dispatch never loads assets, spawns helpers or registers hooks.
        helperFor(spec.bot_token,identity)
        if rangeTrigger(spec.trigger_kind)and not rangeHookInstalled then
            -- UE4SS follows reflected parameter order: the native event places
            -- Core after its four integer pins, unlike observeRange below.
            RegisterHook(CLASS..":OSPlus_RangeEvent",function(subject,generation,episode,edge,revision,core)
                if activeRuntime then activeRuntime:observeRange(unwrap(subject),unwrap(generation),unwrap(core),
                    unwrap(episode),unwrap(edge),unwrap(revision))end
            end)
            rangeHookInstalled=true
        end
        if walk and not moveHookInstalled then
            RegisterHook(CLASS..":OSPlus_MoveFinished",function(subject,generation,resultCode)
                if activeRuntime then activeRuntime:moveFinished(unwrap(subject),unwrap(generation),unwrap(resultCode))end
            end)
            moveHookInstalled=true
        end
        return prepared,capability
    end
    function self:configure(spec)
        drainChanges()
        local token=type(spec)=="table"and spec.bot_token
        -- Stop the old execution immediately but publish the new spec and
        -- preview together only after native validation and helper setup.
        local previous=type(token)=="string"and engine:stop(token,"Editing bot sequence")
        local prepared,capability,slot
        local ok,result=pcall(engine.configure,engine,spec,function(candidate,identity)
            slot=candidate.range_slot
            prepared,capability=prepare(candidate,identity)
        end)
        if not ok then
            if previous then engine:stop(token,tostring(result))end
            if slot and not self.rangePrepared[token]then
                self.rangeCapabilities[token]={slot=slot,available=false,reason=tostring(result)}
            end
            error(result)
        end
        self.rangePrepared[token],self.rangeCapabilities[token]=prepared,capability
        self.selected=token;return result
    end
    function self:place(token,p,yaw)drainChanges();return engine:place(token,p,yaw)end
    function self:arm(token)drainChanges();self.selected=token;return engine:arm(token)end
    function self:run(token)
        drainChanges();self.selected=token
        local accepted,why=engine:run(token)
        if accepted then drainEvent()end
        return accepted,why
    end
    function self:stopRules(reason)return engine:stop(nil,reason)end
    function self:stopRule(token,reason)return engine:stop(token,reason)end
    function self:coreChanged()engine:coreChanged()end
    function self:pump()
        drainChanges();engine:pump()
        if nestedEvent then drainEvent(true)end
    end
    function self:snapshot()return engine:snapshot()end
    function self:captureRules()
        drainChanges();current()
        local specs={}
        -- Domain snapshots are fresh scalar copies, never helper/pawn refs.
        for _,row in ipairs(engine:snapshot().rules)do specs[#specs+1]=row.spec end
        return specs
    end
    function self:validateStart(specs,willServe)
        -- Check only prerequisites for the instant Start is pressed. A later
        -- action can aim at a Core that spawns during a wait or a walk.
        local _,w,_,_,gs=current()
        for _,spec in ipairs(specs)do
            -- Reactive returns can wait between serves or begin on an empty
            -- field. A one-shot range script still binds its exact Core now.
            local needsCore=rangeTrigger(spec.trigger_kind)and not spec.ai
            if spec.trigger_kind=="manual"and spec.delay==0 then
                if spec.steps then
                    local walking=false
                    for _,step in ipairs(spec.steps)do
                        if step.kind=="move"then
                            if walking or not step.overlap then break end
                            walking=true
                        elseif step.kind=="wait"and step.seconds>0 then break end
                        if step.target_kind=="core"then needsCore=true;break end
                    end
                else needsCore=spec.target_kind=="core"end
            end
            if needsCore then
                local core=gs.CurrentRock
                -- Only the scenario coordinator can supply a missing Core
                -- before actual binding. Never accept a stale/remote pawn.
                assert(willServe==true and not d.valid(core) or live(core,w)and core:HasAuthority(),
                    "Practice Core is unavailable")
                return true,true
            end
        end
        return true,false
    end
    local function armGroup(specs)
        for _,spec in ipairs(specs)do
            local accepted,reason=self:arm(spec.bot_token)
            assert(accepted,reason or "Saved bot rule could not be armed")
        end
    end
    function self:armRestoredRules(specs,generation)
        drainChanges();current()
        -- The paused preparation pass must still own this complete group.
        -- Every arm resolves its live bot and targets again on this frame.
        assert(generation==self.generation,"Bot instructions changed during Retry")
        local ok,why=pcall(armGroup,specs)
        if not ok then engine:invalidate("Scenario rules could not be armed");error(why)end
        return true
    end
    function self:restoreRules(specs,arm)
        drainChanges();current()
        local ok,why=pcall(function()
            assert(type(specs)=="table"and type(arm)=="boolean","Saved bot rules are unavailable")
            local count,seen=0,{}
            for index,spec in pairs(specs)do
                assert(integer(index,1,12)and type(spec)=="table"and type(spec.bot_token)=="string"
                    and not seen[spec.bot_token],"Saved bot rules are invalid")
                seen[spec.bot_token]=true;count=count+1
            end
            assert(count==#specs,"Saved bot rules are incomplete")
            local prepared,capabilities={},{}
            engine:replace(specs,function(spec,identity)
                prepared[spec.bot_token],capabilities[spec.bot_token]=prepare(spec,identity)
            end)
            self.rangePrepared,self.rangeCapabilities=prepared,capabilities
            if arm then armGroup(specs)end
        end)
        if not ok then
            -- Teardown is also valid after a world/party boundary. Never leave
            -- a partially restored group observing or executing the scenario.
            engine:invalidate("Scenario rules could not be restored")
            error(why)
        end
        return true,self.generation
    end
    -- The scenario coordinator arms every observer while paused, resumes the
    -- arena, then calls this once. Manual recipes mean "on Start" in that flow.
    -- Dispatch the whole validated group together on the game thread. The
    -- maintenance pump remains the fallback for calls outside that thread.
    function self:runManualRules()
        drainChanges();current()
        local queued=false
        local ok,why=pcall(function()
            for _,row in ipairs(engine:snapshot().rules)do
                if row.state=="armed"and row.spec.trigger_kind=="manual"then
                    local accepted,reason=engine:run(row.bot_token)
                    assert(accepted,reason or "Bot sequence could not start")
                    queued=true
                end
            end
        end)
        if not ok then engine:invalidate("Starting bot sequences failed");error(why)end
        if queued then drainEvent()end
        return true
    end
    function self:rangeAvailability(token,slot)
        local capability=self.rangeCapabilities[token]
        if not capability or capability.slot~=slot then return true,"Range is checked when this rule is configured"end
        return capability.available,capability.reason
    end
    function self:rangePreview(token,slot)
        local prepared=self.rangePrepared[token]
        if not prepared or prepared.geometry.slot~=slot then
            return {available=false,reason="Range is available after configuring a Core range trigger"}
        end
        local ok,geometry=pcall(function()
            local _,_,_,_,_,pawn=native(token)
            local currentGeometry=rangeGeometry(pawn,slot)
            assert(sameGeometry(prepared.geometry,currentGeometry),"Practice ability range changed; configure this rule again")
            return prepared.geometry
        end)
        if not ok then return {available=false,reason=tostring(geometry)}end
        return {available=true,shape=geometry.shape,halfLength=geometry.x,halfWidth=geometry.y,
            radius=geometry.x,forwardOffset=geometry.offset,pawn=geometry.pawn,slot=slot,generation=self.generation}
    end
    drainChanges=function()
        if next(self.changes)==nil then return end
        local pending=self.changes;self.changes={}
        for _,change in pairs(pending)do
            engine:invalidateParticipant(change.token,change.identity,change.generations,"Practice participant changed")
            if change.bot then
                local record=self.helpers[change.token]
                if record and record.pawn==change.identity then
                    self.helpers[change.token]=nil
                    for id,timer in pairs(self.timers)do if timer.helper==record.identity then self.timers[id]=nil end end
                    for id,move in pairs(self.moves)do if move.helper==record.identity then cancelMove(id)end end
                    for id,observer in pairs(self.ranges)do if observer.helper==record.identity then cancelRange(id)end end
                    local actor=StaticFindObject(record.path)
                    if d.valid(actor)and not actor:IsActorBeingDestroyed()and key(actor)==record.identity
                        and d.valid(actor:GetOwner())and key(actor:GetOwner())==record.owner
                        and d.valid(actor:GetWorld())and key(actor:GetWorld())==record.world
                        and path(actor:GetClass())==CLASS and unwrap(actor.Epoch)==record.epoch then
                        actor:OSPlus_Cancel();actor:K2_DestroyActor()
                    end
                end
                local prepared=self.rangePrepared[change.token]
                if prepared and prepared.geometry.pawn==change.identity then self.rangePrepared[change.token]=nil end
                local capability=self.rangeCapabilities[change.token]
                if capability and (capability.pawn==nil or capability.pawn==change.identity)then self.rangeCapabilities[change.token]=nil end
            end
            for address,watched in pairs(self.watch)do
                if watched.token==change.token and watched.ps==change.ps and watched.identity==change.identity then self.watch[address]=nil end
            end
        end
    end
    function self:participantChanged(subject)
        if not scope or not d.valid(subject)then return false end
        local readable,identity=pcall(key,subject);if not readable then return false end
        local matched=false
        for _,watched in pairs(self.watch)do
            if identity==watched.ps or identity==watched.identity then
                local id=watched.ps..":"..watched.identity
                if not self.changes[id]then
                    local generations={}
                    for _,row in ipairs(engine:snapshot().rules)do
                        local spec=row.spec
                        local uses=spec.bot_token==watched.token or spec.trigger_token==watched.token or spec.target_token==watched.token
                        for _,step in ipairs(spec.steps or {})do
                            if step.target_kind=="participant"and step.target_token==watched.token then uses=true;break end
                        end
                        if uses then
                            generations[row.bot_token]=row.generation
                        end
                    end
                    self.changes[id]={token=watched.token,ps=watched.ps,identity=watched.identity,bot=watched.bot,generations=generations}
                end
                matched=true
            end
        end
        return matched
    end
    drainEvent=function(eventsOnly)
        if type(IsInGameThread)~="function"or IsInGameThread()~=true then return end
        -- A's cast may synchronously trigger B. Unwind native code before
        -- dispatching B, without waiting for the next maintenance tick.
        if inEvent or engine.busy then nestedEvent=true;return end
        inEvent=true
        local ok,why=(d.runEvent or pcall)(function()
            for pass=1,12 do -- at most one nested round per supported rule
                nestedEvent=false
                if self.boundary then engine:invalidate(self.boundary);self.boundary=nil;return end
                drainChanges();engine:pump(eventsOnly or pass>1)
                if not nestedEvent then break end
            end
        end)
        nestedEvent=false;inEvent=false
        if not ok then engine:invalidate(tostring(why));if d.log then d.log("BOT_RULE event failed: "..tostring(why))end end
    end
    function self:observeAbility(ps,slot)
        if not scope or not d.valid(ps)or not integer(slot,1,5)then return end
        local watched=self.watch[ps:GetAddress()]
        if not watched or key(ps)~=watched.ps then return end
        self.eventSequence=self.eventSequence+1
        local accepted=engine:capture({kind="ability",token=watched.token,identity=watched.identity,slot=slot,
            event_id=self.eventSequence,session=scope.session,world=scope.world,party=scope.party})
        if accepted then drainEvent()end
    end
    function self:observeCommitted(ability,accepted)
        if not scope or unwrap(accepted)~=true or not engine:hasAbilityTrigger()then return end
        local ok,ps,slot=pcall(function()
            ability=unwrap(ability)
            assert(d.valid(abilityClass)and d.valid(ability)and ability:IsA(abilityClass)==true)
            local owner=ability:GetOwningPlayerState()
            local pawn=ability:GetOwningCharacter()
            assert(d.valid(owner)and d.valid(pawn))
            local watched=self.watch[owner:GetAddress()]
            assert(watched and key(owner)==watched.ps and key(pawn)==watched.identity)
            local _,_,_,currentPS,_,currentPawn=native(watched.token)
            -- GameplayAbility is a UObject; its current world is established
            -- through both owning actors and their exact native roster links.
            assert(same(owner,currentPS)and same(pawn,currentPawn))
            local asc=owner.AbilitySystemComponent
            assert(d.valid(asc)and same(asc.OwnerActor,owner)and same(asc.AvatarActor,pawn))
            local currentSlot=unwrap(ability.AbilitySlot)
            assert(integer(currentSlot,1,5))
            return owner,currentSlot
        end)
        if ok then self:observeAbility(ps,slot)end
    end
    function self:observeRange(actor,generation,core,episode,edge,revision)
        if not scope or not d.valid(actor)or not integer(generation,1,2147483647)
            or not integer(edge,1,4)or not integer(revision,1,2147483647)then return end
        local readable,id=pcall(function()return key(actor)..":range:"..generation end)
        if not readable then return end
        local record=self.ranges[id];if not record then return end
        local valid,retired=pcall(function()
            assert(key(actor)==record.helper and not actor:IsActorBeingDestroyed()
                and d.valid(actor:GetOwner())and key(actor:GetOwner())==record.owner
                and d.valid(actor:GetWorld())and key(actor:GetWorld())==record.world
                and path(actor:GetClass())==CLASS and unwrap(actor.Epoch)==record.epoch
                and unwrap(actor.RangeGeneration)==generation and unwrap(actor.RangeSlot)==record.slot
                and unwrap(actor.RangeRevision)==revision and unwrap(actor.RangeLeadSeconds)==record.lead,
                "Core range observer changed")
            if edge==4 and unwrap(actor.RangeActive)==false then return true end
            local ctx,w,_,_,gs=current()
            assert(ctx.session==record.session and ctx.party==record.party and ctx.world==record.world,
                "Practice range scope changed")
            assert(live(core,w)and core:HasAuthority()and key(core)==record.core and same(core,gs.CurrentRock),
                "Practice trigger Core changed")
            local _,_,_,_,_,pawn=native(record.token)
            assert(key(pawn)==record.pawn and same(actor.ConfiguredBot,pawn)
                and d.valid(actor.ConfiguredController)and key(actor.ConfiguredController)==record.owner,
                "Practice bot pawn changed")
            local prepared=self.rangePrepared[record.token]
            assert(prepared and nativeRangeGeometry(actor,prepared.geometry,generation,record.core),
                "Native Core range configuration changed")
            assert(unwrap(actor.RangeActive)==true and integer(episode,0,2147483647)
                and unwrap(actor.RangeEpisode)==episode,"Native Core range episode changed")
            if edge==1 then assert(episode>0 and unwrap(actor.RangeInside)==true,"Core entry is unavailable")
            elseif edge==2 then assert(episode>0 and unwrap(actor.RangeInside)==true and unwrap(actor.RangeWarning)==true,
                "Core exit forecast is unavailable")
            elseif edge==4 then assert(unwrap(actor.RangeWarning)==false,"Core forecast invalidation is unavailable")end
            return false
        end)
        if not valid or retired then
            local readableCore,replaced=pcall(function()
                local _,w,_,_,gs=current()
                return not live(gs.CurrentRock,w)or key(gs.CurrentRock)~=record.core
            end)
            engine:retireRange(record.token,generation,not valid and tostring(retired)or "Core range observation became unavailable",
                readableCore and replaced)
            return
        end
        if edge==3 then return end
        local accepted=engine:captureRange({kind="core_range",bot_token=record.token,core_identity=record.core,
            generation=generation,slot=record.slot,episode=episode,revision=revision,
            edge=edge==1 and "enter"or edge==2 and "exit_warning"or "invalidated",
            session=record.session,world=record.world,party=record.party})
        if accepted then drainEvent()end
    end
    function self:timerElapsed(actor,generation)
        if not d.valid(actor)or not integer(generation,1,2147483647)then return end
        local readable,identity=pcall(key,actor);if not readable then return end
        local id=identity..":"..generation
        local timer=self.timers[id];if not timer then return end
        self.timers[id]=nil;timer.callback();drainEvent()
    end
    function self:moveFinished(actor,generation,resultCode)
        if not scope or not d.valid(actor)or not integer(generation,1,2147483647)or not integer(resultCode,1,4)then return end
        local readable,id=pcall(function()return key(actor)..":move:"..generation end)
        if not readable then return end
        local record=self.moves[id];if not record then return end
        local ok,why=pcall(function()
            assert(key(actor)==record.helper and not actor:IsActorBeingDestroyed()
                and d.valid(actor:GetOwner())and key(actor:GetOwner())==record.owner
                and d.valid(actor:GetWorld())and key(actor:GetWorld())==record.world
                and path(actor:GetClass())==CLASS and unwrap(actor.Epoch)==record.epoch
                and unwrap(actor.LastMoveGeneration)==generation and unwrap(actor.LastMoveResult)==resultCode
                and unwrap(actor.MoveGeneration)==generation and unwrap(actor.MoveActive)==false
                and actor:IsActorTickEnabled()==false,"Native walking completion changed")
            local ctx=current()
            assert(ctx.session==record.session and ctx.party==record.party and ctx.world==record.world,"Practice walking scope changed")
            local _,_,_,_,owner,pawn=native(record.token)
            assert(key(pawn)==record.pawn and key(owner)==record.controller and same(actor.ConfiguredBot,pawn),"Walking bot was replaced")
            if resultCode==1 then
                local p=vector(pawn:K2_GetActorLocation());local dx,dy=p.x-record.point.x,p.y-record.point.y
                assert(dx*dx+dy*dy<=30.01*30.01,"Bot has not reached its destination")
            end
        end)
        cancelMove(id)
        local details={[1]="Destination reached",[2]="Path blocked; move the destination or add a waypoint",
            [3]="Movement timed out; shorten the route",[4]="Walking bot is no longer ready"}
        record.callback(ok and resultCode==1,ok and details[resultCode]or tostring(why));drainEvent()
    end
    function self:invalidate(reason)
        engine:invalidate(reason)
        self.rangePrepared,self.rangeCapabilities,self.changes={},{},{}
    end
    function self:retireBot(token,reason)
        local _,pc,_,ps,_,pawn=native(token)
        assert(ps:IsABot()and pawn:IsBotControlled(),"Only a Practice bot can be removed")
        engine:remove(token,reason or "Bot removed")
        self.rangePrepared[token]=nil;self.rangeCapabilities[token]=nil
        local record=self.helpers[token]
        self.helpers[token]=nil
        if record then
            for id,timer in pairs(self.timers)do if timer.helper==record.identity then self.timers[id]=nil end end
            for id,move in pairs(self.moves)do if move.helper==record.identity then self.moves[id]=nil end end
            for id,observer in pairs(self.ranges)do if observer.helper==record.identity then self.ranges[id]=nil end end
            local actor=StaticFindObject(record.path)
            if d.valid(actor)and not actor:IsActorBeingDestroyed()and key(actor)==record.identity
                and same(actor:GetOwner(),pc)and path(actor:GetClass())==CLASS and actor.Epoch==record.epoch then
                actor:OSPlus_Cancel();actor:K2_DestroyActor()
            end
        end
        for address,watched in pairs(self.watch)do if watched.token==token then self.watch[address]=nil end end
        if self.selected==token then self.selected=nil end
        return true
    end
    function self:stop(reason)
        engine:invalidate(reason)
        for _,record in pairs(self.helpers)do
            local actor=StaticFindObject(record.path)
            if d.valid(actor)and not actor:IsActorBeingDestroyed()and key(actor)==record.identity then
                actor:OSPlus_Cancel();actor:K2_DestroyActor()
            end
        end
        self.helpers,self.timers,self.moves,self.watch,self.ranges,self.rangePrepared,self.rangeCapabilities,self.changes={},{},{},{},{},{},{},{}
        if activeRuntime==self then activeRuntime=nil end
    end
    return self
end
return M
