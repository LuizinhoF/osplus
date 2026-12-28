-- Authoritative, same-session Practice setup adapter. Verify health after
-- native respawn. Explicit goal/hazard adapters preserve supported arena phases.
-- Evidence: shipped UHT PMCharacter/PMPlayerState/PMPredictedActor headers,
-- controls-r29 native-reset-cooldowns/native-fill-energy and respawn receipts.
local domain=require("party_practice_scenario")
local goalFactory=require("party_practice_scenario_goals")
local hazardFactory=require("party_practice_scenario_hazards")
local pauseFactory=require("party_practice_scenario_pause")
local H=require("UEHelpers")
local M={}
local placementRuntimeSerial=0
-- Yield between native operations, never through one. A single operation can
-- exceed the budget. The poll limit also covers a stopped world clock.
local RETRY_PASS_SECONDS,RETRY_TIMEOUT_SECONDS,RETRY_MAX_POLLS=0.008,10,320
local function unwrap(v)
    if type(v)=="userdata"then local ok,r=pcall(function()return v:get()end);if ok then return r end end
    return v
end
local function number(v,lo,hi,label)
    v=unwrap(v);assert(type(v)=="number"and v==v and v>=lo and v<=hi,"Invalid setup "..label);return v
end
local function integer(v,lo,hi,label)v=number(v,lo,hi,label);assert(v%1==0,"Invalid setup "..label);return v end
local function vector(v)return {x=number(v.X,-100000,100000,"X"),y=number(v.Y,-100000,100000,"Y"),z=number(v.Z,-100000,100000,"Z")}end
local function nativeVector(v)return {X=v.x,Y=v.y,Z=v.z}end
local function rotation(v)return {pitch=number(v.Pitch,-360,360,"pitch"),yaw=number(v.Yaw,-360,360,"yaw"),roll=number(v.Roll,-360,360,"roll")}end
local function nativeRotation(v)return {Pitch=v.pitch,Yaw=v.yaw,Roll=v.roll}end
local function near(a,b,t)return math.abs(a.x-b.x)<=t and math.abs(a.y-b.y)<=t and math.abs(a.z-b.z)<=t end
local function sameRotation(a,b)
    for _,axis in ipairs({"pitch","yaw","roll"})do if math.abs((a[axis]-b[axis]+180)%360-180)>0.1 then return false end end
    return true
end
local function sameList(a,b)if #a~=#b then return false end;for i,v in ipairs(a)do if v~=b[i]then return false end end;return true end
function M.new(d)
    placementRuntimeSerial=placementRuntimeSerial+1
    local placementRuntimeId=placementRuntimeSerial
    for _,name in ipairs({"context","controls","valid","partyKey","captureRules","stopRules","restoreRules"})do
        assert(type(d[name])=="function","Practice setup runtime dependency missing: "..name)
    end
    local function valid(v)return d.valid(v)==true end
    local function key(v)assert(valid(v),"Practice setup object disappeared");return tostring(v:GetAddress()).."|"..v:GetFullName()end
    local function same(a,b)return valid(a)and valid(b)and a:GetAddress()==b:GetAddress()end
    local function path(v)return valid(v)and v:GetFullName():match("^[^ ]+ (.+)$")or nil end
    local function live(v,w)
        if not valid(v)or v:IsActorBeingDestroyed()then return false end
        local level=v:GetLevel();return valid(level)and same(level.OwningWorld,w)
    end
    local admittedScope
    local releaseGeneration,nativeOperation=0,nil
    local function checkCancellation()
        assert(nativeOperation==nil or nativeOperation==releaseGeneration,"Practice setup reset was cancelled")
    end
    local function context(projectScope,w,pc,gm,gs,role,revision)
        checkCancellation()
        if role==nil then w,pc,gm,gs,role,revision=d.context()end
        assert(role=="host"and valid(w)and live(pc,w)and live(gm,w)and live(gs,w)
            and pc:IsLocalController()and pc:IsInPracticeGameMode()and pc:HasAuthority()
            and gm:HasAuthority()and gs:HasAuthority()and gs.CurrentMatchPhase==5
            and gm:GetClass():GetFName():ToString()=="GameMode_Practice_C"
            and gs:GetClass():GetFName():ToString()=="GameState_Tutorial_C"
            and valid(w.NetDriver)and not valid(w.NetDriver.ServerConnection),"Only the active Practice host manages setups")
        local party=d.partyKey()
        if not admittedScope then
            admittedScope={world=key(w),pc=key(pc),gm=key(gm),gs=key(gs),driver=key(w.NetDriver),
                terrain=key(gs.CurrentTerrainData),session=revision,party=party}
        else
            local s=admittedScope
            assert(s.session==revision and s.party==party and s.world==key(w)and s.pc==key(pc)
                and s.gm==key(gm)and s.gs==key(gs)and s.driver==key(w.NetDriver)
                and s.terrain==key(gs.CurrentTerrainData),"Practice setup session changed during action")
        end
        -- Most callers only guard a write. The domain and placement UI
        -- request a detached scope so neither can mutate admission state.
        return w,pc,gm,gs,projectScope and {active=true,role=role,session=revision,world=admittedScope.world,party=party}
    end
    -- UE 5.1 GameplayStatics uses the world's class iterator. FindAllOf
    -- searches the global object registry, including old streamed worlds.
    -- Keep inventories fresh across pause, callbacks and release. Never
    -- retain out-array references or reuse an actor list after a mutation.
    local function findStatic(path)
        if d.findStatic then return d.findStatic(path) end
        return StaticFindObject(path)
    end
    local function actorsInWorld(short,w,classPath)
        local cls=findStatic(classPath)
        if valid(cls)then
            local list={}
            local ok=pcall(function()
                H.GetGameplayStatics():GetAllActorsOfClass(w,cls,list)
                for i=1,#list do
                    local actor=unwrap(list[i])
                    assert(valid(actor) and actor:IsA(cls))
                    list[i]=actor
                end
            end)
            if ok then return list end
        end
        -- Optional gate classes may be absent. Preserve the existing
        -- validation if this runtime cannot resolve the typed collector.
        return FindAllOf(short)or {}
    end
    local native={context=function()local w,pc,gm,gs=context();return w,pc,gm,gs end,
        valid=d.valid,findAll=actorsInWorld,findObject=findStatic,name=H.FindOrAddFName,
        drumPhase=d.drumPhase,
        -- Hazard calls already resolve and verify their UFunction. Invoke
        -- that same function immediately, without a second registry lookup.
        invoke=function(fn,receiver,...)
            if type(fn)=="string"then fn=findStatic(fn)end
            return fn(receiver,...)
        end}
    local goals,hazards,pause=goalFactory.new(native),hazardFactory.new(native),pauseFactory.new(native)
    local heldCore,heldVelocity,heldArena
    -- Floor coordinates, target and world-unit speed only. Never retain a
    -- World, pawn, volume, FTransform or borrowed vector between UI actions.
    local launch
    local placementSerial,placementReceipt=0,nil
    -- Keep only explicit editor changes. Looking at live actors on Retry
    -- would treat movement, level-ups and every shot as unsaved edits.
    local edits
    local function resetSceneEdits(saved)
        placementReceipt=nil
        edits={controllers={},levels={},positions={}}
        for _,row in ipairs(saved and saved.participants or {})do
            edits.controllers[row.token]=row.controller
        end
    end
    local function botRebound(old,new,restoring)
        -- Undo restores the edited bot. Keep its explicit edits visible to
        -- Discard & Retry, without attributing normal movement or XP to it.
        edits.controllers[old.token],edits.controllers[new.token]=nil,new.controller
        for _,values in ipairs({edits.levels,edits.positions})do
            local prior=values[old.controller]
            values[old.controller],values[new.controller]=nil,nil
            if not restoring then values[new.controller]=prior end
        end
    end
    resetSceneEdits()
    local function retryEdits(saved)
        local diff={}
        if edits.launch and launch then
            local old=saved.launch or {}
            -- A default serve has no explicit X/Y, but Reset can choose a
            -- different native spawn. Compare that accepted origin only.
            local p=launch.origin.position
            local moved=not saved.core.present or not near(p,saved.core.position,1)
            local stoppedShot=not saved.launch and saved.core.present
                and not near(saved.core.velocity,{x=0,y=0,z=0},0.01)
            if moved or stoppedShot or old.x~=launch.x or old.y~=launch.y or old.z~=launch.z
                or old.aimX~=launch.aimX or old.aimY~=launch.aimY or (old.speed or 0)~=launch.speed then
                diff.launch={x=launch.x,y=launch.y,z=launch.z,aimX=launch.aimX,aimY=launch.aimY,
                    speed=launch.speed,origin={x=p.x,y=p.y,z=p.z}}
            end
        end
        if edits.overtime~=nil and edits.overtime~=saved.overtime then diff.overtime=edits.overtime end
        for _,row in ipairs(saved.participants)do
            local level=edits.levels[row.controller]
            if level and level~=row.progression then
                diff.levels=diff.levels or {}
                diff.levels[row.token]=level
            end
            local point=edits.positions[row.controller]
            if point and not near(point,row.position,1)then
                diff.positions=diff.positions or {}
                diff.positions[row.token]={x=point.x,y=point.y,z=point.z}
            end
        end
        return diff
    end
    local function release()
        -- A native call may synchronously cancel the setup without travelling.
        -- Invalidate its remaining writes before releasing the world pause.
        releaseGeneration=releaseGeneration+1
        placementReceipt=nil
        heldCore,heldVelocity,heldArena=nil,nil,nil
        local failures={}
        -- Release each independently: one changed hazard must not strand the
        -- entire world in pause. Each adapter owns only its exact receipts.
        for _,a in ipairs({goals,hazards,pause})do
            local ok,result,why=pcall(a.stop,a)
            if not ok or result~=true then failures[#failures+1]=tostring(ok and why or result)end
        end
        if #failures>0 and d.log then d.log("SCENARIO cleanup="..table.concat(failures,"; "))end
        return #failures==0,table.concat(failures,"; ")
    end
    local function transaction(operation)
        assert(nativeOperation==nil,"A native setup action is already running")
        nativeOperation=releaseGeneration
        local ok,result=pcall(function()
            local value=operation();context();return value
        end)
        nativeOperation=nil
        assert(ok,result)
        return result
    end
    local function idle(ps,pawn)
        local asc=ps.AbilitySystemComponent
        assert(valid(asc)and same(asc.OwnerActor,ps)and same(asc.AvatarActor,pawn),"Practice ability owner changed")
        local items=asc.ActivatableAbilities.Items
        for i=1,integer(items:GetArrayNum(),0,128,"ability count")do
            local spec=unwrap(items[i])
            assert(integer(spec.ActiveCount,0,255,"active abilities")==0 and unwrap(spec.PendingRemove)==false
                and unwrap(spec.RemoveAfterActivation)==false,"Wait for the current ability to finish")
            for _,list in ipairs({spec.NonReplicatedInstances,spec.ReplicatedInstances})do
                for j=1,integer(list:GetArrayNum(),0,64,"ability instances")do
                    local instance=unwrap(list[j])
                    assert(valid(instance)and unwrap(instance.bIsActive)==false and unwrap(instance.bIsAbilityEnding)==false,
                        "Wait for the current ability to finish")
                end
            end
        end
        assert(integer(ps.DelayedProjectiles:GetArrayNum(),0,256,"delayed projectiles")==0
            and integer(ps.DelayedHitVolumes:GetArrayNum(),0,256,"delayed hit volumes")==0,
            "Wait for delayed abilities to finish")
    end
    local function trainings(ps)
        local result={}
        local list=ps.EquippedTrainings
        for i=1,integer(list:GetArrayNum(),0,128,"awakenings")do
            result[#result+1]=assert(path(unwrap(list[i])),"Practice awakening disappeared")
        end
        table.sort(result);return result
    end
    local function ownedCreations(saved,w)
        local result,owners,seen={},{},{}
        for _,row in ipairs(saved.participants)do owners[row.ps]=row end
        -- PS.PredictedActors is a client-prediction registry, not the host's
        -- creations. Enumerate only at Save/Retry or a new run checkpoint;
        -- no all-Actor sweep, retained wrapper or idle background discovery.
        local actors=actorsInWorld("PMPredictedActor",w,"/Script/Prometheus.PMPredictedActor")
        assert(#actors<=4096,"Too many active projectiles to reset this setup")
        for _,raw in ipairs(actors)do
            local actor=unwrap(raw)
            if live(actor,w)and actor:HasAuthority()and unwrap(actor.bDisabledAndMarkedForDestruction)~=true then
                local owner=actor:GetOwnerPlayerState()
                local row=valid(owner)and owners[key(owner)]or nil
                if row then
                    local instigator=actor:GetInstigatorCharacter()
                    assert(valid(instigator)and key(instigator)==row.pawn,
                        "A saved participant's creation has an unknown instigator; wait for it to clear")
                    local id=key(actor)
                    if not seen[id]then
                        result[#result+1]={id=id,path=path(actor),owner=row.ps,pawn=row.pawn,token=row.token}
                        seen[id]=true
                    end
                end
            end
        end
        return result
    end
    local function participant(token,requireIdle,expected,allowDead)
        local w,pc,gm,gs,role,revision
        local ps,controller,pawn
        if allowDead and expected then
            w,pc,gm,gs=context()
            -- The ordinary controls resolver deliberately excludes KO'd pawns.
            -- Retry may reset that same authoritative pawn, but cannot replace
            -- missing pawns or bind a saved setup to a new controller/owner.
            for i=1,integer(gs.PlayerArray:GetArrayNum(),1,12,"roster")do
                local candidate=unwrap(gs.PlayerArray[i])
                if live(candidate,w)and key(candidate)==expected.ps then ps=candidate;break end
            end
            assert(ps,"Saved participant left Practice")
            controller,pawn=ps:GetOwner(),ps:GetPawn()
            assert(live(controller,w)and live(pawn,w)and key(controller)==expected.controller and key(pawn)==expected.pawn
                and same(controller.PlayerState,ps)and same(controller:K2_GetPawn(),pawn)
                and same(pawn.PlayerState,ps)and same(pawn:GetController(),controller)
                and ps:HasAuthority()and controller:HasAuthority()and pawn:HasAuthority(),"Saved participant ownership changed")
            if ps:IsABot()then assert(pawn:IsBotControlled(),"Saved bot ownership changed")
            elseif not same(controller,pc)then
                local connected=false;local list=w.NetDriver.ClientConnections
                for i=1,integer(list:GetArrayNum(),0,2,"connections")do
                    local connection=unwrap(list[i])
                    if valid(connection)and same(connection.PlayerController,controller)and same(controller.Player,connection)then connected=true;break end
                end
                assert(connected,"Saved participant is no longer connected")
            end
        else
            w,pc,gm,gs,ps,controller,pawn,role,revision=d.controls():resolveTarget(token)
            w=context(false,w,pc,gm,gs,role,revision)
        end
        assert(live(ps,w)and live(controller,w)and live(pawn,w)and pawn:IsFullyInitialized()and(allowDead or not pawn:IsDead()),
            "Wait for all participants to respawn")
        if requireIdle and not pawn:IsDead()then idle(ps,pawn)end
        local attrs=ps.AttributeSet
        assert(valid(attrs)and valid(pawn.CharacterMovement)and same(pawn.CharacterMovement:GetOwner(),pawn),
            "Practice participant attributes or movement changed")
        local energy=number(attrs.Energy.CurrentValue,0,1000000,"energy")
        local maxEnergy=number(attrs.MaxEnergy.CurrentValue,0.001,1000000,"maximum energy")
        assert(energy<=maxEnergy+0.01,"Practice energy is outside its normal range")
        local row={token=token,ps=key(ps),controller=key(controller),pawn=key(pawn),character=assert(path(ps.ChosenCharacterData)),
            skin=assert(path(pawn:GetSkinData())),team=integer(ps.AssignedTeam,1,2,"team"),bot=ps:IsABot(),
            trainings=trainings(ps),energy=energy,energyOverride=unwrap(ps.bUseTutorialGlobalEnergyOverride),
            energyOverrideValue=number(ps.TutorialGlobalEnergyOverride,-1000000,1000000,"energy override")}
        -- Require only presentation components that were present at capture.
        -- Some custom skins legitimately have no animation instance.
        if d.retryFrame and not expected and valid(pawn.Mesh)then
            row.hadMesh=valid(pawn.Mesh:GetSkeletalMeshAsset())
            row.hadAnimation=row.hadMesh and valid(pawn.Mesh:GetAnimInstance())
        end
        -- resolveSaved rechecks ownership and configuration after native writes.
        -- Transforms and progression change during those writes. Read them at
        -- capture, preflight and placement, not at every intermediate guard.
        if not expected or requireIdle then
            row.progression=integer(ps:GetCharacterLevel(),0,2147483647,"progression")
            row.position=vector(pawn:K2_GetActorLocation())
            row.rotation=rotation(pawn:K2_GetActorRotation())
        end
        return row,ps,controller,pawn
    end
    local function sameParticipant(a,b)
        for _,name in ipairs({"token","ps","controller","pawn","character","skin","team","bot","energyOverride","energyOverrideValue"})do
            if a[name]~=b[name]then return false,"Participants or their configuration changed. Start a new setup."end
        end
        if not sameList(a.trainings,b.trainings)then return false,"Awakenings changed. Start a new setup."end
        return true
    end
    local function temporaryCore(core)
        return unwrap(core.CurrentRockMode)~=0 or unwrap(core.InvulnerabilityState.Type)~=0
            or #core.ExternalMovementModifiers~=0
    end
    local function coreReceipt(gs,w,plan)
        local core=gs.CurrentRock
        if valid(core)then
            assert(live(core,w)and core:HasAuthority()and valid(core.CharacterMovement)
                and same(core.CharacterMovement:GetOwner(),core),"Practice Core changed")
        end
        -- A placed serve is authoritative even after a goal or during a
        -- temporary Core effect. Do not snapshot the last shot in its place.
        if plan and plan.x then
            assert(plan.terrain==key(gs.CurrentTerrainData),"Arena changed. Start a new setup.")
            return {present=true,position=plan.origin.position,rotation=plan.origin.rotation}
        end
        if not valid(core)then return {present=false}end
        assert(not temporaryCore(core),"Wait for Core Flip or temporary Core effects to end")
        return {present=true,position=vector(core:K2_GetActorLocation()),rotation=rotation(core:K2_GetActorRotation()),
            velocity=vector(core.CharacterMovement.Velocity)}
    end
    local function validateLevel(row,ps)
        -- Raw points include progress inside the displayed level.
        assert(row.progression<=integer(ps:GetMaxCharacterLevel(),1,2147483647,"level cap")
            and row.levelMilestone==integer(ps.LevelMilestone,1,2147483647,"level milestone"),
            "Level limits changed. Start a new setup.")
    end
    local function validate(saved,mode)
        local w,_,gm,gs=context()
        goals:validate(saved.goals,mode);hazards:validate(saved.hazards,mode)
        assert(key(gs.CurrentTerrainData)==saved.terrain,"Arena changed. Start a new setup.")
        assert(unwrap(gm.bCoolDownsDisabled)==saved.noCooldowns and unwrap(gs.bCoolDownsDisabled)==saved.noCooldowns,
            "Practice options changed. Start a new setup.")
        if mode=="start"then
            local intensity=saved.overtime and 1 or 0
            assert(gm.CurrentMatchIntensity==intensity and gs.CurrentMatchIntensity==intensity,
                "Overtime changed after Retry. Start a new setup.")
        end
        local rows=d.controls():snapshot().roster
        assert(#rows==#saved.participants,"Participants changed. Start a new setup.")
        local current={};for _,row in ipairs(rows)do current[row.token]=true end
        for _,s in ipairs(saved.participants)do
            assert(current[s.token],"Participants changed. Start a new setup.")
            local now,ps,_,pawn=participant(s.token,true,s,mode=="retry");assert(sameParticipant(s,now))
            validateLevel(s,ps)
            if mode=="start"then
                assert(now.progression==s.progression,"A participant's level changed after Retry. Start a new setup.")
                assert(math.abs(now.energy-s.energy)<0.05,"A participant's energy changed after Retry. Start a new setup.")
                assert(near(now.position,s.position,1)and sameRotation(now.rotation,s.rotation),
                    "A participant moved after Retry. Start a new setup.")
                assert(number(ps.AttributeSet.Damage.CurrentValue,0,1000000,"damage")<=0.05
                    and near(vector(pawn.CharacterMovement.Velocity),{x=0,y=0,z=0},0.1),
                    "A participant's state changed after Retry. Start a new setup.")
            end
        end
        local actors=ownedCreations(saved,w)
        if mode=="save"then assert(#actors==0,"Wait for projectiles and creations to clear")end
        if mode=="start"then assert(#actors==0,"An ability was used after Retry; retry the setup before starting")end
        if mode=="start"then
            pause:requireOwned()
            local core=gs.CurrentRock
            assert((not saved.core.present and not valid(core))or(saved.core.present and heldCore and live(core,w)and key(core)==heldCore
                and near(vector(core:K2_GetActorLocation()),saved.core.position,1)
                and near(vector(core.CharacterMovement.Velocity),{x=0,y=0,z=0},0.1)),
                "Core moved after Retry; retry the setup before starting")
        end
        return true
    end
    local function resolveSaved(s,allowDead)
        checkCancellation()
        local now,ps,controller,pawn=participant(s.token,false,s,allowDead);assert(sameParticipant(s,now))
        return ps,controller,pawn
    end
    local function rebindBot(saved,oldToken,newToken)
        -- Only the editor's confirmed removal and spawn receipts enter here.
        -- Never infer a replacement from a matching striker or roster order.
        local world,_,_,gs=context()
        assert(key(gs.CurrentTerrainData)==saved.terrain,"Arena changed. Start a new setup.")
        local fresh=participant(newToken,true)
        local old
        for _,row in ipairs(saved.participants)do
            assert(row.token~=newToken and row.ps~=fresh.ps and row.controller~=fresh.controller
                and row.pawn~=fresh.pawn,"Replacement bot already belongs to the setup")
            if row.token==oldToken then old=row end
        end
        assert(old and old.bot and fresh.bot,"Only a removed Practice bot can be restored")
        for i=1,integer(gs.PlayerArray:GetArrayNum(),1,12,"roster")do
            local ps=unwrap(gs.PlayerArray[i])
            assert(not live(ps,world)or key(ps)~=old.ps,"Previous Practice bot is still present")
        end
        -- Keep the checkpoint's transform, progression, energy, layout and
        -- presentation requirements. Only the native identities are new.
        local replacement={}
        for k,v in pairs(old)do replacement[k]=v end
        replacement.token,replacement.ps,replacement.controller,replacement.pawn=newToken,fresh.ps,fresh.controller,fresh.pawn
        assert(sameParticipant(replacement,fresh))
        validateLevel(replacement,resolveSaved(replacement,true))
        return replacement
    end
    local function syncOvertime()
        local controls=d.controls()
        if controls.syncOvertime then
            pause:requireOwned()
            controls:syncOvertime()
            context();pause:requireOwned()
        end
    end
    local function resetBotCooldowns(row)
        -- The Practice RPC validates a PMPlayerControllerGame owner. Bots
        -- have AI controllers. Use the authority-side cooldown tag operation
        -- and mirror the native reset of the two recharging fields only.
        local function owner()
            local ps,controller,pawn=resolveSaved(row)
            pause:requireOwned()
            assert(row.bot and ps:IsABot()and pawn:IsBotControlled()and ps:HasAuthority()
                and controller:HasAuthority()and pawn:HasAuthority(),"Saved bot ownership changed")
            local asc=ps.AbilitySystemComponent
            assert(valid(asc)and same(asc.OwnerActor,ps)and same(asc.AvatarActor,pawn),"Practice ability owner changed")
            return ps,asc
        end
        local ps,asc=owner()
        local cooldown={TagName=H.FindOrAddFName("CoolDown")}
        local before=integer(asc:GetGameplayTagCount(cooldown),0,2147483647,"bot cooldowns")
        ps:ClearCoolDownsForTag(cooldown)
        -- Effect removal can fire callbacks. Revalidate before reading any
        -- charge rows. Alternate forms can share a slot, so visit every row.
        local current,component=owner()
        assert(same(asc,component),"Practice ability owner changed")
        local after=integer(component:GetGameplayTagCount(cooldown),0,2147483647,"bot cooldowns")
        local charges=current.AbilityChargesInfos
        local count=integer(charges:GetArrayNum(),0,128,"bot charge rows")
        local refilled,pending=0,0
        for i=1,count do
            local info=unwrap(charges[i])
            local max=integer(info.MaxCharges,0,2147483647,"max charges")
            if unwrap(info.CurrentCharges)~=max or unwrap(info.CurrentRechargeTime)~=0 then
                info.CurrentCharges=max
                info.CurrentRechargeTime=0
                refilled=refilled+1
                local check=unwrap(charges[i])
                if unwrap(check.CurrentCharges)~=max or unwrap(check.CurrentRechargeTime)~=0 then pending=pending+1 end
            end
        end
        if d.log then d.log("SCENARIO bot_cooldowns participant="..row.token.." before="..before.." after="..after
            .." charge_rows="..count.." refilled="..refilled.." pending="..pending)end
        return after==0 and pending==0
    end
    local function restoreHealth(row,ps,pawn)
        local damage=number(ps.AttributeSet.Damage.CurrentValue,0,1000000,"damage")
        if damage<=0.05 then return true end
        -- Respawn_Multicast may leave recent damage on a living striker.
        -- ApplyHeal is declared by the native CanBeKnockedBack interface.
        -- Call that reflected function on a verified PMCharacter, never
        -- overwrite an attribute or try to heal an unverified receiver.
        local character=StaticFindObject("/Script/Prometheus.PMCharacter")
        local defaultCharacter=StaticFindObject("/Script/Prometheus.Default__PMCharacter")
        local interface=StaticFindObject("/Script/Prometheus.CanBeKnockedBack")
        local implements=StaticFindObject("/Script/Engine.KismetSystemLibrary:DoesImplementInterface")
        local heal=StaticFindObject("/Script/Prometheus.CanBeKnockedBack:ApplyHeal")
        -- UE 5.1 UFunction::Invoke looks up the native interface pointer.
        -- A Blueprint-only implementation on a skin is insufficient. Verify
        -- the native base as well as the live receiver before dispatch.
        local kismet=H.GetKismetSystemLibrary()
        if valid(character)and valid(defaultCharacter)and same(defaultCharacter:GetClass(),character)
            and valid(kismet)and valid(interface)and valid(implements)and valid(heal)
            and pawn:IsA(character)and implements(kismet,defaultCharacter,interface)==true
            and implements(kismet,pawn,interface)==true then
            local _
            context();pause:requireOwned();ps,_,pawn=resolveSaved(row)
            local called=pcall(heal,pawn,damage)
            context();pause:requireOwned();ps,_,pawn=resolveSaved(row)
            local after=number(ps.AttributeSet.Damage.CurrentValue,0,1000000,"damage")
            if d.log then d.log("SCENARIO heal participant="..row.token.." damage="..damage.." remaining="..after
                .." dispatched="..tostring(called))end
            if called and after<=0.05 then
                if ps:IsStaggered()then
                    context();pause:requireOwned()
                    ps:ForceClearStaggeredState()
                    context();pause:requireOwned();ps,_,pawn=resolveSaved(row)
                end
                if not ps:IsStaggered()then return true end
            end
            damage=after
        end
        return false,"Health restoration did not finish participant="..row.token.." damage="..tostring(damage)
    end
    local function setCoreMotion(core,value)
        local movement
        local function check()
            local w,_,gm,gs=context()
            movement=movement or core.CharacterMovement
            assert(live(core,w)and same(gs.CurrentRock,core)and same(gm.CurrentRock,core)
                and same(movement,core.CharacterMovement)and same(movement:GetOwner(),core)
                and core:HasAuthority(),"Placement target changed; select it again")
        end
        check()
        movement:StopMovementImmediately();check()
        movement.Velocity=nativeVector(value);check()
        core.PreviousVelocity=nativeVector(value);check()
        core:ForceNetUpdate();check()
        assert(near(vector(movement.Velocity),value,0.01)and near(vector(core.PreviousVelocity),value,0.01),
            "Core motion readback differs from saved setup")
    end
    local function prepareServe(force)
        local w,_,gm,gs=context()
        pause:requireOwned()
        assert(valid(gm.CurrentRock)==valid(gs.CurrentRock) and
            (not valid(gs.CurrentRock)or same(gs.CurrentRock,gm.CurrentRock)),"Practice Core changed")
        if valid(gs.CurrentRock)then
            assert(live(gs.CurrentRock,w)and gs.CurrentRock:HasAuthority(),"Practice Core changed")
            if not force then
                assert(coreReceipt(gs,w).present,"Practice Core changed")
                return gs.CurrentRock
            end
        end
        -- The normal Practice spawn awards progression to the roster.
        -- Automated serves must not level anyone up. Use the same verified
        -- native restore as Retry, including progress within a level.
        local controls=d.controls()
        local members={}
        for _,row in ipairs(controls:snapshot().roster)do
            local _,_,_,_,ps=controls:resolveTarget(row.token)
            members[#members+1]={token=row.token,ps=key(ps),
                progression=integer(ps:GetCharacterLevel(),0,2147483647,"progression")}
        end
        context();pause:requireOwned()
        controls:respawnCore()
        context();pause:requireOwned()
        local core=gs.CurrentRock
        assert(live(core,w)and same(core,gm.CurrentRock)and core:HasAuthority(),"Core reset did not finish")
        for _,row in ipairs(members)do
            local _,_,_,_,ps=controls:resolveTarget(row.token)
            assert(key(ps)==row.ps,"Practice participant changed during serve")
            if ps:GetCharacterLevel()~=row.progression then
                controls:restoreProgression(ps,row.progression)
                context();pause:requireOwned()
            end
        end
        assert(same(gs.CurrentRock,core)and same(gm.CurrentRock,core)and coreReceipt(gs,w).present,"Core reset did not finish")
        setCoreMotion(core,{x=0,y=0,z=0})
        heldCore,heldVelocity=nil,nil
        return core
    end
    local function goalPoint(pc,gm,gs,position)
        local team=integer(pc.PlayerState.AssignedTeam,1,2,"team")
        -- The score volume can supply several smart targets on a goal.
        -- Use their center, so rotated variants need no hardcoded angles.
        local targets
        if team==1 then targets=gs.TeamTwoGoalSmartTargets else targets=gs.TeamOneGoalSmartTargets end
        if targets then
            local count=integer(targets:GetArrayNum(),0,128,"goal targets")
            if count>0 then
                local x,y=0,0
                for i=1,count do
                    local v=vector(unwrap(targets[i]));x=x+v.x;y=y+v.y
                end
                return x/count,y/count
            end
        end
        -- Practice can omit smart targets. The detached gate anchors retain
        -- the authored aim center even while a barrier is moving or open.
        local x,y,count=0,0,0
        for _,marker in ipairs(d.goalMarkers and d.goalMarkers()or {})do
            if marker.team==3-team then
                x,y,count=x+marker.x,y+marker.y,count+1
            end
        end
        if count>0 then return x/count,y/count end
        -- Corner Pocket has no gates. Fall back to the opposing team's
        -- authored spawn direction, then forward if no markers are available.
        local marker
        if team==1 then marker=gm.TeamTwoRespawn else marker=gm.TeamOneRespawn end
        if valid(marker) and not marker:IsActorBeingDestroyed()then
            local v=vector(marker:K2_GetActorLocation())
            return v.x,v.y
        end
        return position.x,position.y+(team==1 and 1000 or -1000)
    end
    local function distinct(x,y,ax,ay)
        if x and ax then assert((ax-x)^2+(ay-y)^2>1,"Aim away from the Core's starting point")end
    end
    local function flight(plan,position)
        if not plan or plan.speed==0 then return {x=0,y=0,z=0}end
        local _,pc,gm,gs=context()
        local x,y=plan.aimX,plan.aimY
        if not x then x,y=goalPoint(pc,gm,gs,position)end
        distinct(position.x,position.y,x,y)
        local dx,dy=x-position.x,y-position.y
        local factor=plan.speed/math.sqrt(dx*dx+dy*dy)
        return {x=dx*factor,y=dy*factor,z=0}
    end
    local function checkedLaunch(spec)
        local _,_,_,gs=context()
        assert(type(spec)=="table"and not getmetatable(spec),"Invalid Core launch")
        local out={terrain=key(gs.CurrentTerrainData),speed=integer(spec.speed,0,3000,"Core speed")}
        for _,pair in ipairs({{"x","y"},{"aimX","aimY"}})do
            local x,y=pair[1],pair[2]
            if spec[x]~=nil or spec[y]~=nil then
                out[x],out[y]=number(spec[x],-20000,20000,"Core X"),number(spec[y],-20000,20000,"Core Y")
                -- Never trust a Z value supplied by an imported file.
                local point=assert(d.coreFloor({x=out[x],y=out[y]}),"Core placement is blocked")
                context();pause:requireOwned()
                if x=="x"then out.z=number(point.z,-20000,20000,"Core floor")end
            end
        end
        distinct(out.x,out.y,out.aimX,out.aimY)
        return out
    end
    local function coreHeight(core)
        local capsule=core.CapsuleComponent
        assert(valid(capsule)and same(capsule:GetOwner(),core),"Practice collision capsule changed")
        return number(capsule:GetScaledCapsuleHalfHeight(),0.001,1000,"Core height")+2
    end
    local function moveServe(core,plan)
        local w,_,gm,gs=context()
        local function check()
            context();pause:requireOwned()
            assert(live(core,w)and same(gs.CurrentRock,core)and same(gm.CurrentRock,core)
                and key(gs.CurrentTerrainData)==plan.terrain,"Practice Core changed")
        end
        check()
        local original=vector(core:K2_GetActorLocation())
        local target=plan.x and {x=plan.x,y=plan.y,z=plan.z+coreHeight(core)} or original
        distinct(target.x,target.y,plan.aimX,plan.aimY)
        if not near(original,target,0.01)then
            local facing=rotation(core:K2_GetActorRotation())
            local accepted=core:RockTeleport(nativeVector(target),nativeRotation(facing))
            check()
            local now=vector(core:K2_GetActorLocation())
            if accepted~=true or not near(now,target,1)then
                if not near(now,original,1)then
                    local returned=core:RockTeleport(nativeVector(original),nativeRotation(facing))
                    check()
                    assert(returned and near(vector(core:K2_GetActorLocation()),original,1),
                        "Core placement is blocked and its previous position could not be restored")
                end
                error("Core placement is blocked")
            end
        end
        setCoreMotion(core,{x=0,y=0,z=0});check()
        heldCore,heldVelocity=nil,nil
        return target
    end
    local function prepareLaunch(required,hasRules)
        local _,_,_,gs=context()
        -- A plain solo sandbox can deliberately have no Core. Bots without
        -- rules are still useful as stationary targets for a served Core.
        if not required and not hasRules and not launch and not valid(gs.CurrentRock)then
            for _,member in ipairs(d.controls():snapshot().roster)do
                if member.isBot then hasRules=true;break end
            end
        end
        if not required and not hasRules and not launch then return false end
        if not launch and valid(gs.CurrentRock)then
            -- An in-progress Core Flip can be paused mid-effect. Let the
            -- game resume it unchanged; only a checkpoint needs a plain Core.
            local w,_,gm=context()
            assert(live(gs.CurrentRock,w)and same(gs.CurrentRock,gm.CurrentRock)
                and gs.CurrentRock:HasAuthority(),"Practice Core changed")
            return true
        end
        return transaction(function()
            -- A paused Core Flip cannot expire. A configured serve starts
            -- with a fresh native Core rather than editing the active effect.
            local core=prepareServe(launch and valid(gs.CurrentRock)and temporaryCore(gs.CurrentRock))
            if launch then
                local origin=moveServe(core,launch)
                heldCore,heldVelocity=key(core),flight(launch,origin)
            end
            return true
        end)
    end
    local function captureScene(implicit)
        local w,_,gm,gs=context()
        assert(gm.CurrentMatchIntensity==gs.CurrentMatchIntensity,"Native Overtime state differs")
        -- Start has already placed and launched the Core while paused. Record
        -- the actual vector once, even when the smart goal targets move. Only
        -- an explicit snapshot taken before launch needs to project the serve.
        local s={launch=launch,terrain=key(gs.CurrentTerrainData),overtime=gs.CurrentMatchIntensity==1,
            noCooldowns=unwrap(gm.bCoolDownsDisabled),core=coreReceipt(gs,w,not implicit and launch),participants={},requiresStart=true,
            goals=goals:capture(implicit),hazards=hazards:capture()}
        if not implicit and launch and s.core.present and (launch.x or H.GetGameplayStatics():IsGamePaused(w))then
            s.core.velocity=flight(launch,s.core.position)
        end
        for _,row in ipairs(d.controls():snapshot().roster)do
            local member,ps=participant(row.token,true)
            member.levelMilestone=integer(ps.LevelMilestone,1,2147483647,"level milestone")
            if row.isBot and d.captureBot then member.botLayout=d.captureBot(row)end
            s.participants[#s.participants+1]=member
        end
        return s
    end
    local function restoreCore(s,w,pc,gm,gs,progress)
        -- Native positive-delay disable first stops collision/presentation
        -- and schedules native destruction. Zero takes a different direct
        -- destruction branch and skips that lifecycle; do not use it.
        local creations=ownedCreations(s,w)
        for _,r in ipairs(creations)do
            context()
            local actor=StaticFindObject(r.path)
            assert(live(actor,w)and actor:HasAuthority()and key(actor)==r.id
                and valid(actor:GetOwnerPlayerState())and key(actor:GetOwnerPlayerState())==r.owner
                and valid(actor:GetInstigatorCharacter())and key(actor:GetInstigatorCharacter())==r.pawn,
                "Practice creation changed before reset")
            actor:DisableAndScheduleDestruction(0.1)
            context()
            assert(not live(actor,w)or unwrap(actor.bDisabledAndMarkedForDestruction)==true,
                "A creation did not accept its native reset")
        end
        -- The post-pause inventory is already definitive if no disable
        -- callback ran. Keep the second scan after any native dispatch.
        if #creations>0 then
            assert(#ownedCreations(s,w)==0,"A new creation appeared while resetting; wait for it to finish")
        end
        -- Native Core spawning grants progression, so restore exact saved
        -- progression after this request, never before it.
        -- A saved field can predate its first serve. For automatic play,
        -- include the bot drill's new Core in the readiness checks. Only
        -- this attempt's detached scene changes, never the checkpoint.
        local serve=false
        if progress and progress.play and not s.core.present then
            serve=progress.hasRules or s.launch~=nil
            for _,row in ipairs(s.participants)do if row.bot then serve=true;break end end
        end
        if s.core.present or serve then
            d.controls():respawnCore()
            context();assert(live(gs.CurrentRock,w)and same(gs.CurrentRock,gm.CurrentRock),"Core reset did not finish")
            setCoreMotion(gs.CurrentRock,{x=0,y=0,z=0})
            if serve then
                local origin=s.launch and moveServe(gs.CurrentRock,s.launch)
                s.core=coreReceipt(gs,w)
                if origin then s.core.velocity=flight(s.launch,origin)end
            end
        elseif valid(gs.CurrentRock)then
            pc:PracticeModeDestroyRock_Server();context()
            assert(not valid(gs.CurrentRock)and not valid(gm.CurrentRock),"Core removal did not finish")
        end
        d.controls():setOvertime(s.overtime)
        context()
    end
    -- Check the frame budget between writes even for a single striker.
    -- Only a phase name survives a yield. Re-resolve ownership on every
    -- step, including after a synchronous native callback.
    local function restoreParticipant(row,step)
        if step.action=="respawn"then
            local _,_,pawn=resolveSaved(row,true)
            pawn:Respawn_Multicast(false)
            step.action="level"
            return
        elseif step.action=="level"then
            local ps=resolveSaved(row)
            d.controls():restoreProgression(ps,row.progression)
            step.action="cooldowns"
            return
        elseif step.action=="cooldowns"then
            if row.bot then
                if not resetBotCooldowns(row)then step.cooldownIssue=step.cooldownIssue or row.token end
            else
                local ps=resolveSaved(row)
                ps:PracticeModeClearAllCoolDowns_Server()
            end
            step.action="health"
            return
        elseif step.action=="health"then
            local ps,_,pawn=resolveSaved(row)
            local delta=row.energy-number(ps.AttributeSet.Energy.CurrentValue,0,1000000,"current energy")
            if delta~=0 then
                ps:AddEnergy(delta)
                ps,_,pawn=resolveSaved(row)
                assert(math.abs(ps.AttributeSet.Energy.CurrentValue-row.energy)<0.05,"Energy restoration did not finish")
            end
            local healthy,why=restoreHealth(row,ps,pawn)
            if not healthy then step.healthIssue=step.healthIssue or why end
            step.action="position"
            return
        end
        local ps,_,pawn=resolveSaved(row)
        pawn.CharacterMovement:StopMovementImmediately()
        ps,_,pawn=resolveSaved(row)
        assert(pawn:K2_TeleportTo(nativeVector(row.position),nativeRotation(row.rotation))==true,
            "Saved player position is blocked; reset stopped")
        ps,_,pawn=resolveSaved(row)
        assert(near(vector(pawn:K2_GetActorLocation()),row.position,1),"Saved player position was adjusted by collision")
        pawn:ForceNetUpdate();context();ps:ForceNetUpdate();context()
        step.action="respawn"
        step.index=step.index+1
    end
    local function finishRestore(s,step,resetPending,w,gs)
        syncOvertime()
        if s.core.present then
            local core=gs.CurrentRock
            assert(live(core,w)and core:RockTeleport(nativeVector(s.core.position),nativeRotation(s.core.rotation))==true,
                "Saved Core position is blocked; reset stopped")
            context()
            assert(same(gs.CurrentRock,core)and near(vector(core:K2_GetActorLocation()),s.core.position,1),
                "Saved Core position was adjusted by collision")
            setCoreMotion(core,{x=0,y=0,z=0});heldCore=key(core);heldVelocity=s.core.velocity
        end
        -- The native spawn initially puts the Core at a map marker.
        -- Finish placing it, even if a participant is still recovering.
        -- Keep it stationary and leave all rules disarmed in that case.
        if step.cooldownIssue then
            resetPending("Bot skills are still recovering. Retry shortly.")
            error("Bot cooldown reset did not finish participant="..step.cooldownIssue)
        end
        if step.healthIssue then resetPending("Health is recovering. Retry shortly.");error(step.healthIssue)end
        if d.afterRestore then d.afterRestore()end
    end

    -- Sample only the current world and the saved roster. A paused world
    -- cannot advance a gameplay timer or an animation to signal readiness.
    local function participantsReady(w,gs,participants,verifyPositions)
        local players=gs.PlayerArray
        local count=integer(players:GetArrayNum(),0,12,"roster")
        assert(count==#participants,"Participants changed during Retry")
        local byId={}
        for i=1,count do
            local ps=unwrap(players[i])
            if not live(ps,w)then return false end
            byId[key(ps)]=ps
        end
        for _,row in ipairs(participants)do
            local ps=assert(byId[row.ps],"Saved participant left Practice")
            local pawn=ps:GetPawn()
            if not live(pawn,w)then return false end
            assert(key(pawn)==row.pawn,"Saved participant changed during Retry")
            if not pawn:IsFullyInitialized()or pawn:IsDead()or not valid(pawn.CharacterMovement)
                or not valid(pawn:GetSkinData())then return false end
            if verifyPositions then
                assert(near(vector(pawn:K2_GetActorLocation()),row.position,1),"A participant moved after Retry")
            end
            if row.hadMesh then
                local mesh=pawn.Mesh
                if not valid(mesh)or not valid(mesh:GetSkeletalMeshAsset())
                    or row.hadAnimation and not valid(mesh:GetAnimInstance())then return false end
            end
        end
        return true
    end
    local function fieldReady(s,verified)
        local w,_,gm,gs=context()
        if not d.terrainReady(w,gs.CurrentTerrainData)then return false end
        if s.core.present then
            local core=gs.CurrentRock
            if not live(core,w)or not same(core,gm.CurrentRock)or not valid(core.CharacterMovement)then return false end
            assert(key(core)==heldCore and near(vector(core:K2_GetActorLocation()),s.core.position,1),
                "Practice Core changed during Retry")
        else
            assert(not valid(gs.CurrentRock),"Practice Core changed during Retry")
        end
        return participantsReady(w,gs,s.participants,verified)
    end

    -- Never yield with UE objects or borrowed structs on the stack. Each
    -- dispatch re-enters the transaction and proves ownership of the pause.
    local function restore(s,_,resetPending,progress)
        local step=progress or {}
        return transaction(function()
            local w,pc,gm,gs=context()
            local frame,now
            if progress then frame,now=d.retryFrame(w)end
            if not step.phase then
                pause:acquire()
                w,pc,gm,gs=context()
                heldCore,heldVelocity=nil,nil
                step.phase="core"
                if progress then
                    step.frame,step.started,step.polls=frame,now,0
                    return false
                end
            else
                step.polls=step.polls+1
                assert(now>=step.started and now-step.started<RETRY_TIMEOUT_SECONDS and step.polls<RETRY_MAX_POLLS,
                    "Practice Retry timed out during "..step.phase)
                if frame==step.frame then return false end
                step.frame=frame
                pause:requireOwned()
            end
            local started=os.clock()
            repeat
                if progress and d.retryPhase then d.retryPhase(step.action or step.phase)end
                if step.phase=="core"then
                    restoreCore(s,w,pc,gm,gs,progress)
                    step.phase="goals"
                elseif step.phase=="goals"then
                    heldArena=true
                    goals:restore(s.goals,true,progress~=nil)
                    context()
                    step.phase="hazards"
                elseif step.phase=="hazards"then
                    hazards:restore(s.hazards,true)
                    context()
                    step.phase="players";step.index=1;step.action="respawn"
                elseif step.phase=="players"then
                    restoreParticipant(s.participants[step.index],step)
                    if step.index>#s.participants then step.phase="place";step.action=nil end
                elseif step.phase=="place"then
                    finishRestore(s,step,resetPending,w,gs)
                    launch=s.launch
                    if not progress then return true end
                    step.phase="ready"
                    return false
                else
                    -- Give the expensive full check a frame of its own. If
                    -- anything stops being ready, require a fresh stable pair.
                    if not fieldReady(s,step.verified)then step.verified=nil;return false end
                    if step.verified then return true end
                    if d.retryPhase then d.retryPhase("verify")end
                    step.verified=validate(s,"start")
                    return false
                end
            until progress and os.clock()-started>=RETRY_PASS_SECONDS
            return false
        end)
    end
    local lastPause=false
    local self=domain.new({
        context=function()local _,_,_,_,ctx=context(true);return ctx end,
        capture=function(markMutation)
            local w,_,gm,gs=context()
            if H.GetGameplayStatics():IsGamePaused(w)then
                pause:requireOwned()
                -- Ordinary editing holds no separate goal or hazard timers.
                -- A read-only refusal here must not close Setup or fault Retry.
                if not heldArena and not heldCore then return captureScene()end
                coreReceipt(gs,w,launch)
                -- The world remains paused while owned timer pauses are
                -- normalized for a fresh checkpoint. No hazard phase advances.
                if markMutation then markMutation()end
                local clean,why=goals:stop();assert(clean,why)
                clean,why=hazards:stop();assert(clean,why)
                if heldCore and valid(gs.CurrentRock)and key(gs.CurrentRock)==heldCore
                    and near(vector(gs.CurrentRock.CharacterMovement.Velocity),{x=0,y=0,z=0},0.01)then
                    setCoreMotion(gs.CurrentRock,heldVelocity)
                end
                heldCore,heldVelocity,heldArena=nil,nil,nil
            end
            return captureScene()
        end,
        captureRun=function()return captureScene(true)end,prepareLaunch=prepareLaunch,
        retryEdits=retryEdits,resetSceneEdits=resetSceneEdits,layoutCheckpoint=d.layoutCheckpoint,
        rebindBot=rebindBot,botRebound=botRebound,
        validate=validate,beforeRetry=d.beforeRetry,log=d.log,validateRetryRules=d.validateRetryRules,
        restore=restore,stageRetry=d.retryFrame~=nil,retryPhase=d.retryPhase,armRetryRules=d.armRetryRules,
        startCore=function(s)
            return transaction(function()
            local _,_,_,gs=context()
            pause:requireOwned()
            context()
            if s.core.present then
                assert(heldCore and key(gs.CurrentRock)==heldCore
                    and near(vector(gs.CurrentRock:K2_GetActorLocation()),s.core.position,1),
                    "Restored Core changed before Start")
                setCoreMotion(gs.CurrentRock,s.core.velocity)
            end
            goals:start(s.goals);context();hazards:start(s.hazards);context()
            pause:release();heldCore,heldVelocity,heldArena=nil,nil,nil;return true
            end)
        end,
        beginEdit=function()
            local _,_,_,gs=context()
            local keepsLive=hazardFactory.keepsLive and hazardFactory.keepsLive(path(gs.CurrentTerrainData))
            return transaction(function()pause:acquire();return true end),keepsLive
        end,
        validateEdit=function(restoredParticipants)
            local w,_,_,gs=context()
            pause:requireOwned()
            -- Start can follow a held Retry much later. Recheck presentation
            -- without comparing the newly edited positions or Core launch.
            if restoredParticipants then
                assert(d.terrainReady(w,gs.CurrentTerrainData),"Wait for the arena to finish loading")
                assert(participantsReady(w,gs,restoredParticipants,false),"Wait for all participants to respawn")
            end
            return true
        end,
        resume=function(beforeResume)
            return transaction(function()
                local _,_,_,gs=context();pause:requireOwned()
                -- Placement, levels and recipes may have changed since Retry.
                -- Resume the arrangement actually visible to the player.
                if heldCore and valid(gs.CurrentRock)and key(gs.CurrentRock)==heldCore
                    and near(vector(gs.CurrentRock.CharacterMovement.Velocity),{x=0,y=0,z=0},0.01)then
                    setCoreMotion(gs.CurrentRock,heldVelocity)
                end
                local clean,why=goals:stop();assert(clean,why);context()
                clean,why=hazards:stop();assert(clean,why);context()
                -- Capture after the held Core/timers have been normalized,
                -- before physics advances or any manual bot input is sent.
                if beforeResume then
                    syncOvertime()
                    local scene=beforeResume()
                    context();pause:requireOwned()
                    -- Start and Retry must see the same goals. Keep native
                    -- writes outside the recoverable capture refusal path.
                    if scene and scene.goals.resetForRun then
                        assert(goals:restore(scene.goals,false),"Practice goal reset failed")
                        context();pause:requireOwned()
                        if d.log then d.log("SCENARIO goals_reset=start barriers="..#scene.goals.barriers.." gates="..#scene.goals.gates)end
                    end
                end
                pause:release();heldCore,heldVelocity,heldArena=nil,nil,nil;return true
            end)
        end,
        release=release,
        captureRules=d.captureRules,stopRules=d.stopRules,restoreRules=d.restoreRules,
        startManualRules=d.startManualRules,
        changed=function(snapshot)
            local paused=snapshot.waiting==true or snapshot.cleanupPending==true
            if paused~=lastPause and d.setupPauseChanged then
                lastPause=paused
                d.setupPauseChanged(paused)
            end
            if d.log then
                local source=snapshot.canRetry and (snapshot.retryFromRun and "start"or "save")or "none"
                d.log("SCENARIO status="..snapshot.status.." attempts="..snapshot.retryCount.." retry="..source
                    .." participants="..snapshot.participantCount.." hazards_live="..tostring(snapshot.retryKeepsHazards)
                    .." goals_live="..tostring(snapshot.retryKeepsGoals)
                    ..(snapshot.retryUnavailableReason and " reason="..snapshot.retryUnavailableReason or ""))
            end
        end,
    })
    function self:noteSetupEdit(kind,token,value,pc)
        if kind=="overtime"then
            edits.overtime=value
        elseif kind=="level"then
            -- A guest edits through a controller. The host can edit the same
            -- player by roster token. Both must update the same entry.
            local id=pc and key(pc)or edits.controllers[token]or(token=="self"and admittedScope and admittedScope.pc)
            if id then edits.levels[id]=value end
        elseif kind=="position"then
            local row=participant(token,false)
            edits.positions[row.controller]=row.position
        else error("Unsupported setup edit")end
        self.generation=self.generation+1
    end
    local function commitLaunch(plan,reset)
        local core=prepareServe(reset)
        plan.height=coreHeight(core)
        moveServe(core,plan)
        local w,_,_,gs=context()
        plan.origin=coreReceipt(gs,w)
        launch=plan
        edits.launch=true
    end
    function self:configure(kind,value)
        assert(not self.busy and nativeOperation==nil,"A Practice setup action is already running")
        local state=self:snapshot(false)
        assert(state.waiting and state.canEdit,"Pause Setup before arranging a serve")
        context();pause:requireOwned()
        self.busy=true
        local ok,why=pcall(transaction,function()
            if kind=="retryMode"then
                assert(type(value)=="boolean","Invalid Retry mode")
                self.retryHold=value
            elseif kind=="coreValidate"then
                checkedLaunch(value)
            elseif kind=="coreLoad" or kind=="coreReset"then
                local spec=value
                if kind=="coreReset"then spec={speed=0}end
                local plan=checkedLaunch(spec)
                commitLaunch(plan,kind=="coreReset"or not plan.x)
            else
                assert(kind=="coreSpeed","Unsupported setup action")
                local old=launch or {}
                local plan=checkedLaunch({speed=value,x=old.x,y=old.y,aimX=old.aimX,aimY=old.aimY})
                commitLaunch(plan,false)
            end
            return true
        end)
        self.busy=false
        assert(ok,why)
        if kind~="coreValidate"then
            placementReceipt=nil
            self.generation=self.generation+1
        end
        return true
    end
    local snapshot=self.snapshot
    function self:snapshot(checkAvailability)
        local result=snapshot(self,checkAvailability)
        local plan=launch or {}
        result.coreX,result.coreY,result.corePositioned=plan.x,plan.y,plan.x~=nil
        result.coreAimX,result.coreAimY,result.coreAimed=plan.aimX,plan.aimY,plan.aimX~=nil
        result.coreSpeed=plan.speed or 0
        return result
    end
    local function placementTarget(token,expected)
        local w,pc,gm,gs,ctx=context(true)
        local snapshot=self:snapshot(false)
        assert(snapshot.waiting and not snapshot.cleanupPending,"Pause Setup before placing an arena object")
        pause:requireOwned()
        local actor,ps,controller,character,kind,missing
        if token=="core"or token=="coreAim"then
            missing=not coreReceipt(gs,w).present
            assert(missing and not valid(gm.CurrentRock)or same(gs.CurrentRock,gm.CurrentRock),
                "Practice Core is unavailable")
            -- A read-only marker can project before the first serve. Bind
            -- the host pawn only as an anchor, never as a teleport target.
            actor,kind=missing and pc:K2_GetPawn()or gs.CurrentRock,13
            assert(live(actor,w)and actor:HasAuthority(),"Practice Core placement unavailable")
        else
            local row
            row,ps,controller,actor=participant(token,true)
            assert(ps:HasAuthority()and controller:HasAuthority()and actor:HasAuthority(),"Practice placement authority changed")
            character,kind=ps.ChosenCharacterData,12
        end
        local capsule=actor.CapsuleComponent
        assert(valid(capsule)and same(capsule:GetOwner(),actor),"Practice collision capsule changed")
        local radius=number(capsule:GetScaledCapsuleRadius(),0.001,1000,"placement radius")
        local height=number(capsule:GetScaledCapsuleHalfHeight(),0.001,1000,"placement height")
        local now={kind=kind,token=token,missing=missing,terrain=key(gs.CurrentTerrainData),actor=key(actor),capsule=key(capsule),height=height,radius=radius,
            ps=ps and key(ps),controller=controller and key(controller),character=character and key(character),
            world=ctx.world,session=ctx.session,party=ctx.party,generation=self.generation,release=releaseGeneration}
        if expected then
            for name,value in pairs(now)do assert(expected[name]==value,"Placement target changed; select it again")end
        end
        return now,actor,ps,character
    end
    function self:scenePlacementContext(token)
        assert(not self.busy and nativeOperation==nil,"A Practice setup action is already running")
        assert(type(token)=="string"and token~="","Choose an arena object to place")
        local receipt,actor,_,character=placementTarget(token)
        placementSerial=placementSerial+1
        receipt.serial=tostring(placementRuntimeId)..":"..tostring(placementSerial)
        placementReceipt=receipt
        -- Native wrappers are returned only for immediate Blueprint projection;
        -- the confirmation ledger above retains scalar identities exclusively.
        local origin={}
        if receipt.kind==13 then
            if launch and launch.x then
                origin={x=launch.x,y=launch.y,z=launch.z+launch.height}
            elseif receipt.missing then
                local _,_,gm=context()
                origin=vector(gm.NextRockSpawnPoint)
                origin.z=origin.z+102 -- Preview only. The actual capsule owns placement.
            else origin=vector(actor:K2_GetActorLocation())end
            receipt.origin=origin
        end
        return {kind=receipt.kind,token=token,receipt=receipt.serial,pawn=actor,
            originX=origin.x,originY=origin.y,originZ=origin.z,
            core=receipt.kind==13 and not receipt.missing and actor or nil,
            characterData=character,radius=receipt.missing and 47.5 or receipt.radius}
    end
    function self:placeScene(kind,token,point)
        assert(not self.busy and nativeOperation==nil,"A Practice setup action is already running")
        assert(type(point)=="table","Choose an arena floor position")
        local receipt=placementReceipt
        assert(receipt and point.receipt==receipt.serial and kind==receipt.kind and token==receipt.token,
            "Placement target changed; select it again")
        local destination={x=number(point.x,-100000,100000,"placement X"),
            y=number(point.y,-100000,100000,"placement Y"),z=number(point.z,-100000,100000,"placement Z")+receipt.height+2}
        placementTarget(token,receipt)
        placementReceipt=nil;self.busy=true
        local ok,result=pcall(transaction,function()
            local _,actor,ps=placementTarget(token,receipt)
            if kind==13 then
                local old=launch or {}
                local plan={x=old.x,y=old.y,z=old.z,aimX=old.aimX,aimY=old.aimY,
                    terrain=receipt.terrain,speed=old.speed or 0}
                local x,y=number(point.x,-20000,20000,"Core X"),number(point.y,-20000,20000,"Core Y")
                if token=="coreAim"then
                    plan.aimX,plan.aimY=x,y
                    if plan.speed==0 then plan.speed=1000 end
                    if not plan.x then
                        -- Pin the exact origin that was projected. Native
                        -- spawning may select a different serve marker.
                        local from=receipt.origin
                        plan.x,plan.y,plan.z=from.x,from.y,from.z-(receipt.missing and 102 or coreHeight(actor))
                    end
                else
                    plan.x,plan.y,plan.z=x,y,number(point.z,-20000,20000,"Core floor")
                end
                distinct(plan.x,plan.y,plan.aimX,plan.aimY)
                commitLaunch(plan,false)
                return true
            end
            local original=vector(actor:K2_GetActorLocation())
            local facing=rotation(actor:K2_GetActorRotation())
            local function check()
                local _,fresh,freshPS=placementTarget(token,receipt)
                assert(same(fresh,actor)and(not ps or same(freshPS,ps)),"Placement target changed")
            end
            local function teleport(position)
                check()
                local accepted=actor:K2_TeleportTo(nativeVector(position),nativeRotation(facing))
                check();return accepted==true
            end
            local accepted=teleport(destination)
            if not accepted or not near(vector(actor:K2_GetActorLocation()),destination,1)then
                -- TeleportTo may return a collision-adjusted location. Never
                -- silently accept it as the position selected by the player.
                if not near(vector(actor:K2_GetActorLocation()),original,1)then
                    assert(teleport(original)and near(vector(actor:K2_GetActorLocation()),original,1),
                        "Placement was blocked and its previous position could not be restored")
                end
                error("Placement is blocked; choose a clear floor position")
            end
            check()
            local movement=actor.CharacterMovement
            assert(valid(movement)and same(movement:GetOwner(),actor),"Practice movement component changed")
            movement:StopMovementImmediately();check()
            assert(near(vector(movement.Velocity),{x=0,y=0,z=0},0.01),"Placement could not stop the object's motion")
            actor:ForceNetUpdate();check()
            if ps then ps:ForceNetUpdate();check()end
            return true
        end)
        self.busy=false
        assert(ok,result)
        if kind==12 then edits.positions[receipt.controller]=destination end
        self.generation=self.generation+1
        return result
    end
    return self
end
return M
