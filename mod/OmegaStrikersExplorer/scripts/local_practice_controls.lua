-- Explicit Practice actions. The coordinator admits the session and supplies
-- already-prepared catalog assets. No tick, discovery sweep, native container
-- copy, cooldown-class removal, or retained UObject wrapper lives here.
-- Native/source receipts: .codex-work/practice-20260926/controls-r29/.
local H = require("UEHelpers")
local M = {}
local MAX_ROSTER = 12
local MAX_BOTS = 6 -- same bound as seamless map bot restoration
local SUDDEN_DEATH=2 -- EMatchEffectType::SuddenDeath in SharedGameplayEffects.MatchEffects
local SUDDEN_DEATH_CLASS="/Game/Prometheus/Blueprints/GameplayEffects/Status/GE_SuddenDeath.GE_SuddenDeath_C"
-- Exact shipping OnRemoved defects. CounterStrike omits its base handle;
-- both orb trainings test their handle but pass a literal invalid handle to
-- removal. Preserve every other native effect and all finite event effects.
local trainingRetirements = {
    ["/Game/Prometheus/Blueprints/Trainings/StrikeRock/TRN_CounterStrikeHitCD.TRN_CounterStrikeHitCD_C"] = {
        handle="BaseSpeedUpHandle", effect="BaseCDREffect",
        definition="/Game/Prometheus/Blueprints/GameplayEffects/Trainings/GE_CounterStrikeCDRBase.GE_CounterStrikeCDRBase_C"},
    ["/Game/Prometheus/Blueprints/Trainings/Passive/TRN_OrbEffectsIncreased.TRN_OrbEffectsIncreased_C"] = {
        handle="CheckPassiveHandle", effect="OrbsAwakeningCheckPassiveEffect",
        definition="/Game/Prometheus/Blueprints/GameplayEffects/Trainings/GE_EnhancedOrbsCheck.GE_EnhancedOrbsCheck_C"},
    ["/Game/Prometheus/Blueprints/Trainings/Passive/TRN_OrbShare.TRN_OrbShare_C"] = {
        handle="CheckEffectHandle", effect="OrbShareCheckEffect",
        definition="/Game/Prometheus/Blueprints/GameplayEffects/Trainings/GE_OrbsShareCheck.GE_OrbsShareCheck_C"},
}
local nextSession = 0
local maps = {GameMapPractice=true}
for _,row in ipairs(require("game_content_catalog").readMaps()) do
    assert(type(row.persistent_level)=="string" and row.persistent_level:match("^GameMap[A-Za-z0-9_]+$"),
        "Invalid Practice map catalog")
    maps[row.persistent_level]=true
end
M.eventPaths = {
    "/Script/Prometheus.PMPlayerState:OnPlayerLevelChanged",
    "/Script/Prometheus.PMPlayerState:OnRep_Level",
    "/Script/Prometheus.PMPlayerState:OnRep_ChosenCharacterData",
    "/Script/Prometheus.PMPlayerState:OnRep_AssignedTeam",
    "/Script/Prometheus.PMCharacter:OnAbilitiesInitialized",
    "/Script/Prometheus.PMCharacter:Respawn_Multicast",
    "/Script/Prometheus.PMGameState:MatchIntensityChanged",
    "/Script/Engine.Pawn:ReceiveUnpossessed",
}
local function unwrap(v)
    if type(v)=="userdata" then
        -- Indexed native containers can return a direct UObject as well as a
        -- reference wrapper. UObject lookup fabricates a callable `get`, so
        -- probing that member does not prove this is a reference wrapper.
        local ok,value=pcall(function() return v:get() end)
        if ok then return value end
    end
    return v
end
function M.new(deps)
    assert(type(deps)=="table" and type(deps.context)=="function","Practice controls context is required")
    local findStatic=deps.findStatic or StaticFindObject
    local valid=deps.valid or function(v)
        return v~=nil and v:IsValid()
            and StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")(H.GetKismetSystemLibrary(),v)==true
    end
    local function same(a,b) return valid(a) and valid(b) and a:GetAddress()==b:GetAddress() end
    local function identity(v) return valid(v) and {address=v:GetAddress(),name=v:GetFullName()} or nil end
    local function matches(v,key) return key and valid(v) and v:GetAddress()==key.address and v:GetFullName()==key.name end
    local function path(v) return valid(v) and v:GetFullName():match("^[^ ]+ (.+)$") or nil end
    local function text(v) return type(v)=="string" and v or v:ToString() end
    local function integer(v,minimum,maximum)
        assert(type(v)=="number" and v==v and v==math.floor(v) and v>=minimum and v<=maximum,"Invalid Practice integer")
        return v
    end
    local function actorIn(v,world)
        return valid(v) and not v:IsActorBeingDestroyed() and same(v:GetWorld(),world)
    end
    local function typeIs(v,name) return valid(v) and v:IsA(findStatic("/Script/Prometheus."..name)) end
    local function ready(pawn) return valid(pawn) and pawn:IsFullyInitialized() and not pawn:IsDead() end
    local function levelBounds(ps)
        -- Level/GetCharacterLevel and LevelCap are progression points. Native
        -- DetermineLevelMilestonesGained divides them by LevelMilestone for the
        -- displayed level. StartingLevel is initial progression, not a lower bound
        -- (shipping Practice starts at 100 points with StartingLevel=600).
        local maximum=integer(ps:GetMaxCharacterLevel(),1,2147483647)
        local milestone=integer(ps.LevelMilestone,1,2147483647)
        local raw=integer(ps:GetCharacterLevel(),0,maximum)
        local displayedMaximum=integer(math.floor(maximum/milestone),0,1000)
        return 0,displayedMaximum,math.floor(raw/milestone),raw,maximum,milestone
    end
    local function owned(ps,controller,pawn,world,authority)
        assert(actorIn(ps,world) and actorIn(controller,world) and actorIn(pawn,world)
            and typeIs(ps,"PMPlayerState") and typeIs(pawn,"PMCharacter")
            and same(ps:GetOwner(),controller) and same(controller.PlayerState,ps)
            and same(controller:K2_GetPawn(),pawn) and same(ps:GetPawn(),pawn)
            and same(pawn.PlayerState,ps) and same(pawn:GetController(),controller),"Practice target ownership changed")
        if authority then assert(ps:HasAuthority() and controller:HasAuthority() and pawn:HasAuthority(),"Practice target is not authoritative") end
    end

    nextSession=nextSession+1
    local tokenPrefix="target_"..nextSession.."_"
    local self={generation=0,tokens={},nextToken=0,stopped=false,pending=nil,busy=false,nextSelection=0}
    local scope
    local function context(mutation)
        assert(not self.stopped,"Practice controls stopped")
        local world,pc,gm,gs,role,revision=deps.context()
        assert(valid(world) and maps[world:GetFName():ToString()] and actorIn(pc,world)
            and pc:IsLocalController() and pc:IsInPracticeGameMode() and actorIn(gs,world)
            and gs:GetClass():GetFName():ToString()=="GameState_Tutorial_C"
            and gs.CurrentMatchPhase==5 and valid(world.NetDriver)
            and (role=="host" or role=="guest"),"Practice controls session is not active")
        if role=="host" then
            assert(not valid(world.NetDriver.ServerConnection) and pc:HasAuthority() and gs:HasAuthority()
                and actorIn(gm,world) and gm:HasAuthority()
                and gm:GetClass():GetFName():ToString()=="GameMode_Practice_C","Practice host authority changed")
        else
            assert(valid(world.NetDriver.ServerConnection) and not pc:HasAuthority() and not gs:HasAuthority(),"Practice guest authority changed")
        end
        if mutation then assert(role=="host","Practice actions must execute on the host") end
        if scope then
            assert(matches(world,scope.world) and matches(pc,scope.pc) and matches(world.NetDriver,scope.driver)
                and role==scope.role and revision==scope.revision,"Practice controls session changed")
        else scope={world=identity(world),pc=identity(pc),driver=identity(world.NetDriver),role=role,revision=revision} end
        return world,pc,gm,gs,role,revision
    end
    local function roster(gs,world)
        local list=gs.PlayerArray
        local count=integer(list:GetArrayNum(),1,MAX_ROSTER)
        local result,seen={},{}
        for index=1,count do
            local ps=unwrap(list[index])
            assert(actorIn(ps,world) and typeIs(ps,"PMPlayerState") and not seen[ps:GetAddress()],"Practice roster changed")
            seen[ps:GetAddress()]=true
            result[#result+1]=ps
        end
        return result
    end
    local function isConnected(controller,world,localPC)
        if same(controller,localPC) then return controller:IsLocalController() end
        if controller:IsLocalController() then return false end
        local list=world.NetDriver.ClientConnections
        for index=1,integer(list:GetArrayNum(),0,2) do
            local connection=unwrap(list[index])
            if valid(connection) and same(connection.PlayerController,controller) and same(controller.Player,connection) then return true end
        end
        return false
    end
    -- For a player just enumerated by roster() in this synchronous read.
    -- Keep ownership, authority and connection checks per participant without
    -- walking and type-checking the whole PlayerArray again for every row.
    local function resolveMember(ps,world,localPC)
        local controller,pawn=ps:GetOwner(),ps:GetPawn()
        owned(ps,controller,pawn,world,true)
        assert(ready(pawn),"Practice target must be alive and ready")
        if ps:IsABot() then
            assert(typeIs(controller,"PMAIController") and not ps:IsLocalPlayer() and pawn:IsBotControlled(),"Practice bot owner changed")
        else
            assert(controller:GetClass():GetFName():ToString()=="PlayerController_Practice_C"
                and valid(controller.Player) and isConnected(controller,world,localPC),"Practice player is no longer connected")
        end
        return controller,pawn
    end
    local function resolvePS(ps,world,localPC,gs)
        for _,current in ipairs(roster(gs,world)) do
            if same(current,ps) then return resolveMember(ps,world,localPC) end
        end
        error("Practice target left the current roster")
    end
    local function receipt(ps,controller,pawn)
        return {ps=identity(ps),controller=identity(controller),pawn=identity(pawn)}
    end
    local function receiptMatches(r,ps,controller,pawn)
        return matches(ps,r.ps) and matches(controller,r.controller) and matches(pawn,r.pawn)
    end
    local function rowMatches(r,ps,controller)
        return matches(ps,r.ps) and matches(controller,r.controller)
    end
    local function target(token,requesterPC)
        local world,localPC,gm,gs,role,revision=context(true)
        local ps,controller,pawn
        if requesterPC~=nil then
            assert(token=="self" and actorIn(requesterPC,world),"Guests can change only themselves")
            ps=requesterPC.PlayerState
        elseif token=="self" then ps=localPC.PlayerState
        else
            local r=assert(self.tokens[token],"Practice target selection expired")
            for _,current in ipairs(roster(gs,world)) do if matches(current,r.ps) then ps=current break end end
            assert(ps,"Practice target selection expired")
            controller,pawn=resolveMember(ps,world,localPC)
        end
        if not controller then controller,pawn=resolvePS(ps,world,localPC,gs) end
        if requesterPC then assert(not ps:IsABot() and same(controller,requesterPC),"Guest request owner changed") end
        if token~="self" then assert(rowMatches(self.tokens[token],ps,controller),"Practice target selection expired") end
        -- Let other host adapters check their own scope against this exact
        -- admission without a second matchmaking query for the same read.
        return world,localPC,gm,gs,ps,controller,pawn,role,revision
    end
    local function verify(r)
        local world,localPC,_,gs=context(true)
        for _,ps in ipairs(roster(gs,world)) do
            if matches(ps,r.ps) then
                local controller,pawn=resolveMember(ps,world,localPC)
                assert(receiptMatches(r,ps,controller,pawn),"Practice target changed during action")
                return ps,controller,pawn
            end
        end
        error("Practice target left during action")
    end
    local function action(callback)
        assert(not self.failed and not self.busy and not self.pending and not self.retiringTrainings,
            "Another Practice change is pending or needs a session restart")
        self.busy=true
        local ok,result=pcall(callback)
        self.busy=false
        if not ok then error(result,0) end
        self.generation=self.generation+1
        return result
    end
    local function applyProgression(ps,controller,pawn,desired)
        local _,_,_,old,maximum,milestone=levelBounds(ps)
        integer(desired,0,maximum)
        if old==desired then return {changed=false,level=math.floor(old/milestone),rawProgression=old} end
        local r=receipt(ps,controller,pawn)
        if not ps:IsABot() then
            -- Unlike the PlayerState debug RPC (validator=false), this PC RPC
            -- explicitly validates Practice then calls native SetLevel.
            controller:DebugSetCharacterLevel_Server(desired)
        elseif desired>old and desired>=integer(ps.StartingLevel,0,maximum) then
            ps:IncrementCharacterLevel(desired-old)
        else
            -- The shipping bot has no admitted exact SetLevel RPC. Its positive
            -- IncrementCharacterLevel also clamps to StartingLevel, so exact
            -- increases below that floor need the same path as decreases.
            -- Reproduce native SetLevel's owned smart-buff dispatch before the
            -- reflected write; bot OnRep_Level skips that dispatch and owns the
            -- level/milestone callbacks, delegate and replicated UI refresh.
            local manager=ps.BuffManagerComponent
            assert(valid(manager) and same(manager:GetOwner(),ps),"Bot buff manager owner changed")
            local buffs={}
            for _,list in ipairs({manager.ActiveTrainings,manager.ActiveRuntimeSmartBuffs}) do
                for index=1,integer(list:GetArrayNum(),0,128) do
                    local buff=unwrap(list[index])
                    if valid(buff) then
                        assert(same(buff:GetOwnerPlayerState(),ps),"Bot level buff owner changed")
                        buffs[#buffs+1]=buff
                    end
                end
            end
            for _,buff in ipairs(buffs) do
                verify(r)
                assert(valid(buff) and same(buff:GetOwnerPlayerState(),ps),"Bot level buff changed during dispatch")
                buff:OnLevelChanged(old,desired,desired==maximum)
            end
            verify(r)
            assert(ps:GetCharacterLevel()==old,"Bot level changed during buff dispatch")
            ps.Level=desired
            ps:ForceNetUpdate()
            ps:OnRep_Level(old)
        end
        verify(r)
        assert(ps:GetCharacterLevel()==desired,"Native level readback differs from request")
        return {changed=true,level=math.floor(desired/milestone),rawProgression=desired}
    end
    local function applyLevel(ps,controller,pawn,desired)
        local minimum,maximum,_,_,_,milestone=levelBounds(ps)
        integer(desired,minimum,maximum)
        return applyProgression(ps,controller,pawn,desired*milestone)
    end
    function self:snapshot()
        local world,localPC,gm,gs,role=context(false)
        local rows,nextTokens={},{}
        for _,ps in ipairs(roster(gs,world)) do
            local pawn,controller=ps:GetPawn(),ps:GetOwner()
            local minimum,maximum,level,rawProgression=levelBounds(ps)
            local localPlayer=same(ps,localPC.PlayerState)
            local bot=ps:IsABot()
            local r=receipt(ps,controller,pawn)
            local token
            for key,prior in pairs(self.tokens) do if rowMatches(prior,ps,controller) then token=key break end end
            if not token then self.nextToken=self.nextToken+1 token=tokenPrefix..self.nextToken end
            nextTokens[token]=r
            local canEdit=ready(pawn) and not self.pending and not self.failed and (role=="host" or localPlayer)
            if role=="host" and canEdit then canEdit=pcall(resolveMember,ps,world,localPC) end
            if role=="guest" and canEdit then
                canEdit=not bot and same(controller,localPC) and pcall(owned,ps,controller,pawn,world,false)
            end
            rows[#rows+1]={token=token,name=text(ps:GetPlayerName()),characterPath=path(ps.ChosenCharacterData),
                characterId=valid(ps.ChosenCharacterData) and text(ps.ChosenCharacterData:GetCharacterId()) or nil,
                level=level,minLevel=minimum,maxLevel=maximum,rawProgression=rawProgression,
                isLocal=localPlayer,isBot=bot,canEdit=canEdit,team=ps.AssignedTeam,
                ready=ready(pawn) and not self.pending and not self.failed}
        end
        self.tokens=nextTokens
        return {roster=rows,overtime=gs.CurrentMatchIntensity==1,canManageShared=role=="host" and not self.pending and not self.failed,
            generation=self.generation,pending=self.pending~=nil,error=self.failed}
    end
    function self:setLevel(token,desired,requesterPC)
        return action(function()
            local _,_,_,_,ps,controller,pawn=target(token,requesterPC)
            return applyLevel(ps,controller,pawn,desired)
        end)
    end
    -- Exact current roster resolution for other authoritative Practice domains.
    -- Callers must keep scalar receipts, never these temporary native wrappers.
    function self:resolveTarget(token)
        assert(not self.stopped and not self.failed
            and (not self.pending or self.pending.kind=="spawn" or self.pending.token~=token) and not self.retiringTrainings,
            "Practice participant is changing")
        return target(token)
    end
    function self:restoreLevel(targetPS,desired)
        return action(function()
            local world,localPC,_,gs=context(true)
            local controller,pawn=resolvePS(targetPS,world,localPC,gs)
            return applyLevel(targetPS,controller,pawn,desired)
        end)
    end
    function self:restoreProgression(targetPS,rawProgression)
        return action(function()
            local world,localPC,_,gs=context(true)
            local controller,pawn=resolvePS(targetPS,world,localPC,gs)
            return applyProgression(targetPS,controller,pawn,rawProgression)
        end)
    end
    function self:retireTrainingEffects(targetPS)
        -- Retirement is a synchronous boundary inside native character changes
        -- too. It may run while a different bot's async selection is pending;
        -- its own guard prevents reentry without weakening target ownership.
        assert(not self.failed and not self.retiringTrainings,"Training retirement is pending or failed")
        self.retiringTrainings=true
        local ok,result=pcall(function()
            local world,localPC,_,gs=context(true)
            local controller,pawn=resolvePS(targetPS,world,localPC,gs)
            local r=receipt(targetPS,controller,pawn)
            local manager,asc=targetPS.BuffManagerComponent,targetPS.AbilitySystemComponent
            assert(valid(manager) and same(manager:GetOwner(),targetPS)
                and valid(asc) and same(asc.OwnerActor,targetPS) and same(asc.AvatarActor,pawn),
                "Training retirement owners changed")
            local managerKey,ascKey=identity(manager),identity(asc)
            local function current()
                local ps=verify(r)
                assert(matches(ps.BuffManagerComponent,managerKey) and matches(ps.AbilitySystemComponent,ascKey)
                    and same(manager:GetOwner(),ps) and same(asc.OwnerActor,ps) and same(asc.AvatarActor,pawn),
                    "Training retirement owners changed during removal")
            end
            local function scalarHandle(value)
                value=unwrap(value)
                local handle=integer(unwrap(value.Handle),-1,2147483647)
                local passed=unwrap(value.bPassedFiltersAndWasExecuted)
                assert(type(passed)=="boolean","Native training effect handle is unavailable")
                return {Handle=handle,bPassedFiltersAndWasExecuted=passed}
            end
            local records={}
            for index=1,integer(manager.ActiveTrainings:GetArrayNum(),0,128) do
                local training=unwrap(manager.ActiveTrainings[index])
                assert(valid(training) and same(training:GetOuter(),manager)
                    and same(training:GetOwnerPlayerState(),targetPS),"Native training owner differs")
                local classPath=path(training:GetClass())
                local rule=trainingRetirements[classPath]
                if rule then
                    local effect=training[rule.effect]
                    assert(valid(effect) and path(effect)==rule.definition,"Native training effect definition differs")
                    records[#records+1]={training=identity(training),classPath=classPath,
                        effect=identity(effect),handle=scalarHandle(training[rule.handle]),field=rule.handle}
                end
            end
            if #records==0 then return {checked=0,removed=0,effects={}} end
            current()
            local library=StaticFindObject("/Script/GameplayAbilities.Default__AbilitySystemBlueprintLibrary")
            assert(valid(library),"Native effect handle readback library unavailable")
            local function resolve(record)
                current()
                local found
                for index=1,integer(manager.ActiveTrainings:GetArrayNum(),0,128) do
                    local training=unwrap(manager.ActiveTrainings[index])
                    if matches(training,record.training) then assert(not found,"Duplicate retiring training");found=training end
                end
                assert(found and same(found:GetOuter(),manager) and same(found:GetOwnerPlayerState(),targetPS)
                    and path(found:GetClass())==record.classPath,"Retiring native training changed")
                local rule=trainingRetirements[record.classPath]
                local effect=found[rule.effect]
                local handle=scalarHandle(found[record.field])
                assert(matches(effect,record.effect) and handle.Handle==record.handle.Handle
                    and handle.bPassedFiltersAndWasExecuted==record.handle.bPassedFiltersAndWasExecuted,
                    "Retiring native training handle changed")
                return effect
            end
            local function containsHandle(record,effect)
                -- The reflected native query limits both owner ASC and effect
                -- definition. Never infer ownership from a global handle alone.
                local handles=asc:GetActiveEffects({EffectDefinition=effect})
                local found=false
                -- Reflected return arrays are copied Lua tables in the pinned
                -- UE4SS build; native container views expose GetArrayNum.
                local count=type(handles)=="table" and #handles or handles:GetArrayNum()
                for index=1,integer(count,0,128) do
                    local handle=scalarHandle(handles[index])
                    if handle.Handle==record.handle.Handle then found=true end
                end
                current()
                return found
            end
            local result={checked=#records,removed=0,effects={}}
            for _,record in ipairs(records) do
                local effect=resolve(record)
                local before=integer(library:GetActiveGameplayEffectStackCount(record.handle),0,2147483647)
                effect=resolve(record)
                local belongs=containsHandle(record,effect)
                assert((before>0)==belongs,"Retiring effect handle does not belong to its recorded owner and definition")
                local removed=false
                if before>0 then
                    resolve(record)
                    removed=asc:RemoveActiveGameplayEffect(record.handle,-1)
                    current()
                    assert(removed==true,"Native training effect did not retire")
                end
                local after=integer(library:GetActiveGameplayEffectStackCount(record.handle),0,2147483647)
                effect=resolve(record)
                assert(after==0 and not containsHandle(record,effect),"Native training effect remains after retirement")
                result.removed=result.removed+(removed and 1 or 0)
                result.effects[#result.effects+1]={classPath=record.classPath,effect=record.effect.name,
                    handle=record.handle.Handle,before=before,after=after,removed=removed}
            end
            if deps.log then deps.log("AWAKENING exact_retirements="..result.removed.." checked="..result.checked) end
            return result
        end)
        self.retiringTrainings=false
        if not ok then self.failed=tostring(result) error(result,0) end
        self.generation=self.generation+1
        return result
    end
    function self:resetCooldowns(requesterPC)
        return action(function()
            local _,_,_,_,ps,controller,pawn=target("self",requesterPC)
            local r=receipt(ps,controller,pawn)
            ps:PracticeModeClearAllCoolDowns_Server()
            verify(r)
            return {applied=true}
        end)
    end
    function self:fillEnergy(requesterPC)
        return action(function()
            local _,_,_,_,ps,controller,pawn=target("self",requesterPC)
            local r=receipt(ps,controller,pawn)
            local attributes=ps.AttributeSet
            assert(typeIs(attributes,"PMAttributeSet"),"Practice energy attributes unavailable")
            controller:PracticeModeAddEnergyAsRatioOfMax_Server(1)
            verify(r)
            assert(same(ps.AttributeSet,attributes),"Practice energy attributes changed")
            local energy,maximum=attributes.Energy.CurrentValue,attributes.MaxEnergy.CurrentValue
            assert(type(energy)=="number" and energy==energy and type(maximum)=="number"
                and maximum>0 and maximum<math.huge and math.abs(energy-maximum)<0.001,"Native energy fill readback differs")
            return {applied=true,energy=energy,maxEnergy=maximum}
        end)
    end
    -- GameMode_Practice extends native PMGameModeTutorial, so it never runs
    -- GameMode_Game's HandleMatchIntensityChangedBlueprint. Its missing step
    -- is a single match effect on each striker (RockKnockbackAmp on hits).
    -- Core launch velocity, movement and other sources of knockback stay native.
    local function overtimeState(gm,gs,intensity)
        local world,pc,currentGM,currentGS=context(true)
        assert(same(gm,currentGM) and same(gs,currentGS) and gm.CurrentMatchIntensity==intensity
            and gs.CurrentMatchIntensity==intensity,"Native overtime readback differs")
        local effect=StaticFindObject(SUDDEN_DEATH_CLASS)
        assert(path(effect)==SUDDEN_DEATH_CLASS and effect:GetClass():GetFName():ToString()=="BlueprintGeneratedClass",
            "Overtime effect is unavailable")
        local state={min=math.huge,max=0,players=0}
        for _,ps in ipairs(roster(gs,world)) do
            if not unwrap(ps.bIsSpectator) and not unwrap(ps.bOnlySpectator) then
                local asc=ps.AbilitySystemComponent
                assert(ps:HasAuthority() and typeIs(asc,"PMAbilitySystemComponent") and same(asc.OwnerActor,ps),
                    "Overtime ability owner changed")
                -- AggregateByTarget can retain a previous instigator across
                -- possession. Count this exact class from every source.
                local n=integer(asc:GetGameplayEffectCount(effect,nil,false),0,100)
                state.min,state.max=math.min(state.min,n),math.max(state.max,n)
                state.players=state.players+1
                if same(ps,pc.PlayerState) and typeIs(ps.AttributeSet,"PMAttributeSet") then
                    state.amp=ps.AttributeSet.RockKnockbackAmp.CurrentValue
                end
            end
        end
        assert(state.players>0,"Overtime participants unavailable")
        return state
    end
    local function adjustOvertime(gm,gs,from,to,before)
        local current=before
        if from~=to then
            gm:RequestNewMatchIntensity(to)
            current=overtimeState(gm,gs,to)
        end
        if current.min==to and current.max==to then return current end
        -- The native methods address the whole roster. When one new bot
        -- lacks the effect, normalize the existing stacks before adding one.
        if current.max>0 then
            gm:RemoveMatchEffect(SUDDEN_DEATH,-1)
            current=overtimeState(gm,gs,to)
            assert(current.max==0,"Overtime effect removal failed")
        end
        if to==1 then
            gm:ApplyMatchEffect(SUDDEN_DEATH,1)
            current=overtimeState(gm,gs,to)
            assert(current.min==1 and current.max==1,"Overtime did not reach every striker")
        end
        return current
    end
    function self:setOvertime(enabled)
        return action(function()
            assert(type(enabled)=="boolean","Overtime requires an explicit on/off value")
            local _,_,gm,gs=context(true)
            local previous,desired=integer(gs.CurrentMatchIntensity,0,1),enabled and 1 or 0
            assert(gm.CurrentMatchIntensity==previous,"Native match intensity differs")
            self.overtimeDirty=nil
            if previous==0 and desired==0 then return {changed=false,overtime=false} end
            local before=overtimeState(gm,gs,previous)
            if previous==desired and before.min==desired and before.max==desired then
                return {changed=false,overtime=enabled}
            end
            local ok,result=pcall(adjustOvertime,gm,gs,previous,desired,before)
            if not ok then
                if previous~=desired then
                    -- Compensate a partial toggle only in the original world
                    -- with both native intensity readbacks still at our request.
                    local restored,why=pcall(function()
                        adjustOvertime(gm,gs,desired,previous,overtimeState(gm,gs,desired))
                    end)
                    if not restored and deps.log then deps.log("OVERTIME rollback unavailable: "..tostring(why)) end
                end
                error(result,0)
            end
            if deps.log then
                deps.log("OVERTIME intensity="..desired.." players="..result.players.." stacks="..result.min
                    .." host_rock_knockback_amp="..tostring(before.amp).."->"..tostring(result.amp))
            end
            return {changed=true,overtime=enabled}
        end)
    end
    function self:syncOvertime()
        self.overtimeDirty=nil
        local _,_,_,gs=context(true)
        if gs.CurrentMatchIntensity==1 then return self:setOvertime(true) end
    end
    function self:respawnCore()
        return action(function()
            local world,pc,gm,gs=context(true)
            local old=identity(gs.CurrentRock)
            pc:PracticeModeSpawnRock_Server()
            local _,_,currentGM,currentGS=context(true)
            assert(same(gm,currentGM) and same(gs,currentGS) and actorIn(gs.CurrentRock,world) and same(gs.CurrentRock,gm.CurrentRock)
                and not matches(gs.CurrentRock,old),"Native Core respawn readback differs")
            return {applied=true}
        end)
    end
    local function idleAbilities(ps,pawn)
        local asc=ps.AbilitySystemComponent
        assert(valid(asc) and same(asc.OwnerActor,ps) and same(asc.AvatarActor,pawn),"Bot ability owner changed")
        local items=asc.ActivatableAbilities.Items
        for index=1,integer(items:GetArrayNum(),0,128) do
            local spec=unwrap(items[index])
            assert(integer(spec.ActiveCount,0,255)==0 and spec.PendingRemove==false
                and spec.RemoveAfterActivation==false,"Wait for the bot's current ability to finish")
            for _,instances in ipairs({spec.NonReplicatedInstances,spec.ReplicatedInstances}) do
                for instanceIndex=1,integer(instances:GetArrayNum(),0,64) do
                    local instance=unwrap(instances[instanceIndex])
                    assert(valid(instance) and unwrap(instance.bIsActive)==false
                        and unwrap(instance.bIsAbilityEnding)==false,"Wait for the bot's current ability to finish")
                end
            end
        end
    end
    -- No UObject references survive an edit, asynchronous character replacement
    -- or travel. Always resolve the ordered list through the host's catalog.
    local function botAssets(ids)
        assert(type(ids)=="table" and not getmetatable(ids) and #ids<=128,"Invalid bot awakenings")
        local assets,classes,seen={},{},{}
        for key in pairs(ids) do integer(key,1,#ids) end
        for i=1,#ids do
            local id=ids[i]
            assert(type(id)=="string" and #id<=128 and id:match("^TD_[A-Za-z0-9_]+$") and not seen[id],
                "Invalid bot awakening")
            local asset,row=deps.resolveAwakening(id)
            assert(typeIs(asset,"PMTrainingData") and text(asset:GetTrainingId())==id
                and row and row.id==id and path(asset)==row.asset_path and type(row.class_path)=="string",
                "Bot awakening is unavailable: "..id)
            assets[i],seen[id]=asset,true
            classes[row.class_path]=(classes[row.class_path] or 0)+1
        end
        return assets,classes
    end
    local function checkAssets(ps,assets)
        local list=ps.EquippedTrainings
        assert(list:GetArrayNum()==#assets,"Bot awakening count changed")
        for i,asset in ipairs(assets) do
            assert(same(unwrap(list[i]),asset),"Bot awakening readback differs")
        end
    end
    local function checkInstances(ps,pawn,classes,count)
        local manager,asc=ps.BuffManagerComponent,ps.AbilitySystemComponent
        assert(valid(manager) and same(manager:GetOwner(),ps)
            and valid(asc) and same(asc.OwnerActor,ps) and same(asc.AvatarActor,pawn),"Bot awakening owner changed")
        local instances=manager.ActiveTrainings
        assert(instances:GetArrayNum()==count,"Bot awakening rebuild is incomplete")
        for i=1,count do
            local instance=unwrap(instances[i])
            assert(valid(instance) and same(instance:GetOuter(),manager)
                and same(instance:GetOwnerPlayerState(),ps),"Bot awakening instance owner changed")
            local class=path(instance:GetClass())
            assert((classes[class] or 0)>0,"Bot awakening class readback differs")
            classes[class]=classes[class]-1
        end
    end
    local function readBotAssets(ps,pawn)
        assert(ps:IsABot(),"Select a bot to edit its awakenings")
        local ids,list={},ps.EquippedTrainings
        for i=1,integer(list:GetArrayNum(),0,128) do
            local asset=unwrap(list[i])
            assert(typeIs(asset,"PMTrainingData"),"Bot has an invalid awakening")
            ids[i]=text(asset:GetTrainingId())
        end
        local assets,classes=botAssets(ids)
        checkAssets(ps,assets)
        checkInstances(ps,pawn,classes,#ids)
        return ids,assets
    end
    local function equipBot(ps,controller,pawn,ids)
        local r=receipt(ps,controller,pawn)
        local original,before=readBotAssets(ps,pawn)
        local assets,classes=botAssets(ids)
        verify(r)
        if table.concat(original,",")==table.concat(ids,",") then return false end
        idleAbilities(ps,pawn)
        local manager,asc=identity(ps.BuffManagerComponent),identity(ps.AbilitySystemComponent)
        local function current()
            verify(r)
            assert(matches(ps.BuffManagerComponent,manager) and matches(ps.AbilitySystemComponent,asc),
                "Bot awakening components changed")
        end
        -- Same native rebuild as a player's loadout. A failure after retiring
        -- owned effects leaves an uncertain native state, so block later writes.
        local ok,reason=pcall(function()
            self:retireTrainingEffects(ps)
            current()
            checkAssets(ps,before)
            local list=ps.EquippedTrainings
            list:Empty()
            for i,asset in ipairs(assets) do list[i]=asset end
            checkAssets(ps,assets)
            ps:OnRep_EquippedTrainings()
            current()
            ps:ForceNetUpdate()
            current()
            checkAssets(ps,assets)
            checkInstances(ps,pawn,classes,#ids)
            current()
        end)
        if not ok then self.failed=tostring(reason);error(reason,0) end
        return true
    end
    function self:validateBotAwakenings(ids)
        botAssets(ids)
        return true
    end
    function self:botAwakeningIds(token)
        assert(not self.failed and not self.busy and not self.pending and not self.retiringTrainings,
            "Practice participant is changing")
        local _,_,_,_,ps,controller,pawn=target(token)
        local r=receipt(ps,controller,pawn)
        local ids=readBotAssets(ps,pawn)
        verify(r)
        return ids
    end
    function self:setBotAwakenings(token,ids)
        return action(function()
            local _,_,_,_,ps,controller,pawn=target(token)
            return equipBot(ps,controller,pawn,ids)
        end)
    end
    function self:restoreBotAwakenings(ps,ids)
        return action(function()
            local world,localPC,_,gs=context(true)
            local controller,pawn=resolvePS(ps,world,localPC,gs)
            return equipBot(ps,controller,pawn,ids)
        end)
    end
    local function selectionResult(p,status,pawn,reason)
        return {id=p.id,token=p.token,characterId=p.characterId,status=status,
            pawn=identity(pawn),ps=p.ps,team=p.team,kind=p.kind,
            level=p.level,rawProgression=p.rawProgression,changed=p.changed,error=reason}
    end
    function self:spawnBot(characterId,team,location)
        integer(team,1,2)
        assert(type(location)=="table","Choose a bot placement first")
        for _,axis in ipairs({"x","y","z"}) do
            local v=location[axis]
            assert(type(v)=="number" and v==v and math.abs(v)<=100000,"Invalid bot placement")
        end
        return action(function()
            local world,pc,_,gs=context(true)
            assert(type(deps.resolveCharacter)=="function" and type(deps.resolveBotBehavior)=="function",
                "Practice bot assets unavailable")
            local character,skin=deps.resolveCharacter(characterId)
            local behavior=deps.resolveBotBehavior()
            assert(typeIs(character,"PMCharacterData") and text(character:GetCharacterId())==characterId
                and typeIs(skin,"PMSkinData") and text(skin.CharacterId)==characterId
                and valid(behavior) and path(behavior)=="/Game/Prometheus/AI/BT_Zombie.BT_Zombie",
                "Prepared bot assets differ")
            local before,bots={},0
            local list=roster(gs,world)
            for _,ps in ipairs(list) do
                before[#before+1]=identity(ps)
                if ps:IsABot() then bots=bots+1 end
            end
            assert(bots<MAX_BOTS and #list<MAX_ROSTER,"Practice supports up to six bots and twelve participants")
            self.nextSelection=self.nextSelection+1
            local p={id=self.nextSelection,kind="spawn",characterId=characterId,team=team,
                before=before,character=identity(character),skin=identity(skin),behavior=identity(behavior),
                started=os.time(),changed=true}
            self.pending=p -- one request; never replay the native spawn RPC
            local ok,problem=pcall(function()
                pc:PracticeModeSpawnBot_Server(character,skin,behavior,
                    {X=location.x,Y=location.y,Z=location.z},team,true)
            end)
            if not ok then
                self.failed=tostring(problem);self.lastSelection=selectionResult(p,"failed",nil,self.failed)
                self.pending=nil;error(problem,0)
            end
            return selectionResult(p,"pending")
        end)
    end
    function self:setBotTeam(token,desired)
        integer(desired,1,2)
        return action(function()
            local _,_,_,_,ps,controller,pawn=target(token)
            assert(ps:IsABot(),"Only a bot's team can be changed here")
            idleAbilities(ps,pawn)
            local old=integer(ps.AssignedTeam,1,2)
            if old==desired then return {changed=false,team=desired} end
            local r=receipt(ps,controller,pawn)
            -- Native OnRep owns team relationships, pawn/team delegate and
            -- presentation updates. Keep the placed bot and progression intact.
            local ok,problem=pcall(function()
                ps.AssignedTeam=desired
                ps:OnRep_AssignedTeam(old)
                verify(r)
                assert(ps.AssignedTeam==desired,"Native bot team readback differs")
                ps:ForceNetUpdate()
                pawn:ForceNetUpdate()
            end)
            if not ok then self.failed=tostring(problem);error(problem,0) end
            return {changed=true,team=desired}
        end)
    end
    local function removalTarget(token)
        local world,_,_,_,ps,controller,pawn=target(token)
        assert(ps:IsABot(),"Only a bot can be removed here")
        idleAbilities(ps,pawn)
        return world,ps,controller,pawn
    end
    -- Read-only preflight for the entire outgoing lineup. Do not bump the
    -- setup generation or invalidate the host's pending confirmation.
    function self:validateBotRemoval(token)
        assert(not self.failed and not self.busy and not self.pending and not self.retiringTrainings,
            "Another Practice change is pending or needs a session restart")
        removalTarget(token)
        return true
    end
    function self:removeBot(token,beforeRemoval)
        return action(function()
            local world,ps,controller,pawn=removalTarget(token)
            local r=receipt(ps,controller,pawn)
            -- Retiring the bot helper needs a live pawn and is destructive.
            -- Refused requests (e.g. a cast in progress) must leave it intact.
            if beforeRemoval then beforeRemoval() end
            -- AController::K2_DestroyActor is deliberately a no-op in UE5.1.
            -- Its inherited lifespan timer calls native Destroy instead, whose
            -- controller cleanup owns PlayerState removal and replication.
            -- Keep scalar receipts until that deferred cleanup is observed.
            self.nextSelection=self.nextSelection+1
            local p={id=self.nextSelection,kind="remove",token=token,ps=r.ps,
                controller=r.controller,pawn=r.pawn,started=os.time(),changed=true}
            self.pending=p
            local ok,problem=pcall(function()
                verify(r)
                pawn:K2_DestroyActor()
                assert(not actorIn(pawn,world),"Native bot pawn removal was rejected")
                assert(actorIn(controller,world) and matches(controller,r.controller)
                    and same(controller.PlayerState,ps) and matches(ps,r.ps),"Bot controller changed during removal")
                assert(not actorIn(controller:K2_GetPawn(),world),"Bot controller acquired another pawn during removal")
                controller:SetLifeSpan(0.01)
                local remaining=controller:GetLifeSpan()
                assert(type(remaining)=="number" and remaining>0 and remaining<=0.1,
                    "Native bot controller retirement was rejected")
            end)
            if not ok then
                self.failed=tostring(problem);self.lastSelection=selectionResult(p,"failed",nil,self.failed)
                self.pending=nil;error(problem,0)
            end
            return selectionResult(p,"pending")
        end)
    end
    function self:chooseBotCharacter(token,characterId,beforeReplacement)
        return action(function()
            assert(type(characterId)=="string" and #characterId>0 and #characterId<=80,"Invalid bot character selection")
            local _,_,_,_,ps,controller,pawn=target(token)
            assert(ps:IsABot(),"Character selection is available only for bots")
            assert(type(deps.resolveCharacter)=="function","Practice character resolver unavailable")
            local character,skin=deps.resolveCharacter(characterId)
            assert(typeIs(character,"PMCharacterData") and text(character:GetCharacterId())==characterId
                and typeIs(skin,"PMSkinData") and text(skin.CharacterId)==characterId,"Prepared bot character assets differ")
            local r=receipt(ps,controller,pawn)
            verify(r)
            local _,_,level,rawProgression=levelBounds(ps)
            self.nextSelection=self.nextSelection+1
            local p={id=self.nextSelection,token=token,characterId=characterId,ps=r.ps,controller=r.controller,
                pawn=r.pawn,character=identity(character),skin=identity(skin),level=level,rawProgression=rawProgression,
                team=ps.AssignedTeam,behavior=identity(controller.BehaviorTree),started=os.time(),changed=true}
            if same(ps.ChosenCharacterData,character) then
                p.changed=false
                self.lastSelection=selectionResult(p,"ready",pawn)
                return selectionResult(p,"ready",pawn)
            end
            idleAbilities(ps,pawn)
            if deps.resolveAwakening then p.awakenings=readBotAssets(ps,pawn) end
            self:retireTrainingEffects(ps)
            verify(r)
            if beforeReplacement then beforeReplacement();verify(r) end
            self.pending=p -- arm before native async/synchronous completion
            local ok,reason=pcall(function() controller:ConfirmChosenCharacter(character,skin) end)
            if not ok then
                self.failed=tostring(reason)
                self.lastSelection=selectionResult(p,"failed",nil,self.failed)
                self.pending=nil
                error(reason,0)
            end
            return selectionResult(p,"pending")
        end)
    end
    function self:progress()
        local p=self.pending
        if not p or self.busy or self.retiringTrainings then return false end
        local gsOvertime
        self.busy=true
        local ok,result=pcall(function()
            local world,localPC,_,gs=context(true)
            gsOvertime=gs.CurrentMatchIntensity==1
            if p.kind=="remove" then
                assert(os.time()-p.started<=5,"Bot removal timed out")
                local controller=StaticFindObject(assert(p.controller.name:match("^[^ ]+ (.+)$")))
                if valid(controller) then
                    assert(matches(controller,p.controller),"Bot controller identity changed during removal")
                    if actorIn(controller,world) then
                        -- Do not let a delayed native timer destroy a new pawn
                        -- if some other owner repurposed this controller.
                        if actorIn(controller:K2_GetPawn(),world) then
                            controller:SetLifeSpan(0)
                            error("Bot controller acquired another pawn during removal")
                        end
                        assert(matches(controller.PlayerState,p.ps) and controller:HasAuthority()
                            and typeIs(controller,"PMAIController"),"Bot controller ownership changed during removal")
                        return false
                    end
                end
                local list=gs.PlayerArray
                for index=1,integer(list:GetArrayNum(),1,MAX_ROSTER) do
                    if matches(unwrap(list[index]),p.ps) then return false end
                end
                self.tokens[p.token]=nil
                return selectionResult(p,"ready")
            end
            assert(os.time()-p.started<=15,"Bot character replacement timed out")
            if p.kind=="spawn" then
                local additions={}
                for _,current in ipairs(roster(gs,world)) do
                    local prior=false
                    for _,key in ipairs(p.before) do if matches(current,key) then prior=true break end end
                    if not prior then additions[#additions+1]=current end
                end
                if #additions==0 then return false end
                assert(#additions==1,"Practice roster changed during bot spawn")
                local ps=additions[1]
                assert(ps:IsABot() and matches(ps.ChosenCharacterData,p.character)
                    and matches(ps.ChosenSkinData,p.skin) and ps.AssignedTeam==p.team,
                    "Spawned bot does not match the request")
                local pawn=ps:GetPawn()
                if not valid(pawn) or not ready(pawn) then return false end
                local controller,currentPawn=resolvePS(ps,world,localPC,gs)
                assert(same(pawn,currentPawn) and matches(controller.BehaviorTree,p.behavior)
                    and matches(pawn:GetSkinData(),p.skin),"Spawned bot ownership or assets differ")
                p.ps,p.controller=identity(ps),identity(controller)
                return selectionResult(p,"ready",pawn)
            end
            local ps
            for _,current in ipairs(roster(gs,world)) do if matches(current,p.ps) then ps=current break end end
            assert(ps and ps:IsABot(),"Selected bot left the current roster")
            local controller=ps:GetOwner()
            assert(actorIn(controller,world) and matches(controller,p.controller) and typeIs(controller,"PMAIController")
                and same(controller.PlayerState,ps) and controller:HasAuthority() and ps:HasAuthority()
                and not ps:IsLocalPlayer(),"Selected bot owner changed")
            assert(matches(ps.ChosenCharacterData,p.character) and matches(ps.ChosenSkinData,p.skin),"Bot character request was superseded")
            assert(ps.AssignedTeam==p.team and (p.behavior and matches(controller.BehaviorTree,p.behavior)
                or not p.behavior and not valid(controller.BehaviorTree)),"Bot team or behavior changed")
            local pawn=ps:GetPawn()
            if matches(pawn,p.pawn) or not valid(pawn) or not ready(pawn) then return false end
            local currentController,currentPawn=resolvePS(ps,world,localPC,gs)
            assert(same(currentController,controller) and same(currentPawn,pawn) and matches(pawn:GetSkinData(),p.skin),
                "Replacement bot is not initialized with the requested skin")
            idleAbilities(ps,pawn)
            applyProgression(ps,controller,pawn,p.rawProgression)
            -- PossessedBy normally preserves the list. Do not double-rebuild.
            if p.awakenings then equipBot(ps,controller,pawn,p.awakenings) end
            return selectionResult(p,"ready",pawn)
        end)
        self.busy=false
        if not ok then
            self.failed=tostring(result)
            self.lastSelection=selectionResult(p,"failed",nil,self.failed)
            self.pending=nil
            self.generation=self.generation+1
            return true
        end
        if result then
            self.lastSelection=result
            self.pending=nil
            if p.kind~="remove" and gsOvertime then self.overtimeDirty=true end
            self.generation=self.generation+1
            return true
        end
        return false
    end
    function self:selectionStatus(selection)
        assert(type(selection)=="table","Bot selection receipt is required")
        local p=self.pending or self.lastSelection
        if not p or selection.id~=p.id or selection.token~=p.token or selection.characterId~=p.characterId then
            return "failed",{error="Bot selection receipt expired"}
        end
        if self.pending then return "pending",selectionResult(p,"pending") end
        local r=self.lastSelection
        return r.status,{id=r.id,token=r.token,characterId=r.characterId,status=r.status,level=r.level,rawProgression=r.rawProgression,
            changed=r.changed,error=r.error,team=r.team,kind=r.kind,ps=r.ps,
            pawn=r.pawn and {address=r.pawn.address,name=r.pawn.name} or nil}
    end
    function self:spawnedBotToken(selection)
        local status,result=self:selectionStatus(selection)
        assert(status=="ready" and result.kind=="spawn" and result.ps and result.pawn,
            "Bot spawn has not completed")
        self:snapshot() -- refresh the bounded scalar ledger, including new PS
        for token,r in pairs(self.tokens) do
            if r.ps and r.ps.address==result.ps.address and r.ps.name==result.ps.name then
                local _,_,_,_,ps,controller,pawn=target(token)
                assert(ps:IsABot() and matches(pawn,result.pawn) and rowMatches(r,ps,controller),
                    "Spawned bot changed before placement")
                return token
            end
        end
        error("Spawned bot left the roster")
    end
    function self:observe(subject,hookPath)
        if self.stopped or not valid(subject) then return false end
        local ok,changed=pcall(function()
            -- ReceiveUnpossessed is shared by pawns, not by transient effect
            -- actors. Existing scalar receipts also cover a pawn whose native
            -- controller/player-state backlinks are already being cleared.
            local known=false
            for _,r in pairs(self.tokens) do
                if matches(subject,r.ps) or matches(subject,r.pawn) or matches(subject,r.controller) then known=true break end
            end
            if not known and not typeIs(subject,"PMCharacter") and not typeIs(subject,"PMGameState") then return false end
            local world,_,_,gs,role=context(false)
            assert(same(subject:GetWorld(),world),"Observed Practice actor left its world")
            if role=="host" and gs.CurrentMatchIntensity==1 then
                if hookPath=="/Script/Prometheus.PMPlayerState:OnRep_ChosenCharacterData" and known then
                    self.overtimeDirty=true
                elseif (hookPath=="/Script/Prometheus.PMCharacter:OnAbilitiesInitialized"
                    or hookPath=="/Script/Prometheus.PMCharacter:Respawn_Multicast")
                    and actorIn(subject,world) and actorIn(subject.PlayerState,world)
                    and same(subject.PlayerState:GetPawn(),subject) then
                    self.overtimeDirty=true
                end
            end
            if known or same(subject,gs) then self.generation=self.generation+1 return true end
            local ps=subject.PlayerState
            if actorIn(subject,world) and actorIn(ps,world) and typeIs(ps,"PMPlayerState") and same(ps:GetPawn(),subject) then
                self.generation=self.generation+1 return true
            end
            return false
        end)
        return ok and changed==true
    end
    function self:stop()
        if self.pending then self.lastSelection=selectionResult(self.pending,"failed",nil,"Practice controls stopped") end
        self.stopped=true self.tokens={} self.pending=nil
    end
    context(false)
    return self
end
return M
