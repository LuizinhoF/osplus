-- Sustained core presentation lifecycle adapter.
-- REQUIRES the newly cooked AddPracticeCoreBridge extension on the existing
-- OSPlusDebugPracticeEffects ModActor. Older cooked helpers are rejected.
-- UE 5.1.0 / UE4SS 265115c0. No activation occurs on require.
--
-- Synchronous game-thread API:
--   start(getContext, onCoreEnd) -> ok, errorOrNil
--     Call after effects.start has created/configured the exact-world helper.
--     Provider returns admitted current world, PC, GM, GS or raises. It must
--     retain only primitive session identities, never UObject wrappers.
--     Optional onCoreEnd(address,name) receives the admitted native EndPlay
--     edge for independent owned audio cleanup; it returns ok,errorOrNil.
--   refreshCurrentCore() -> ok, errorOrNil
--     Call after bounded native core spawn/reset/replacement readiness.
--     Missing CurrentRock is an ordinary waiting state, with old core unbound.
--     Same native core identity is checked without replaying ConfigureCore.
--     The existing VFX_Energized component is admitted once per identity;
--     missing initial trail is a waiting state for the caller's bounded wait.
--   stop(reason) -> ok, errorOrNil
--     Independent of effects.stop; clears admission before native StopCore.
--     Call before travel. A failed cleanup retains primitive retry identities.
--   cleanupTeleportIndicators() -> ok, errorOrNil
--     Call in admitted native core-spawn/reset PRE, before the old core dies.
--   status() -> fresh primitive-only values and native BP counter snapshots.
--
-- BP owns OnRockKnockedBack binding, current-world guards, native FHitData,
-- hit dispatch, PostPhysics trail orientation, reentry guard and counters. Lua
-- sees no FHitData. Exact helper POST events forward only invulnerability enum/
-- original PS and teleport POD vectors/rotation/original actor synchronously to
-- their actual Rock_Base BP cosmetics. No OnRep/RPC/gameplay replay, no initial
-- synthetic invulnerability/teleport event, no timer/tick or retained wrappers.
-- Do not activate alongside the diagnostic local_practice_core module: its
-- explicit hit replay would duplicate this native delegate-driven rendering.
local H = require("UEHelpers")
-- The standalone install has no party context module. An installed context
-- only admits an explicitly registered, single-player listen-host entry.
local hasAdapterContext, adapterContext = pcall(require, "practice_adapter_context")
if not hasAdapterContext then adapterContext = nil end
local M = {}

local HELPER = "/Game/Mods/OSPlusDebugPracticeEffects/ModActor.ModActor_C"
local CORE = "/Game/Prometheus/Blueprints/Core/Rock_Base.Rock_Base_C"
local CONFIGURE, STOP = "OSPlusDebug_ConfigureCore", "OSPlusDebug_StopCore"
local CONFIGURE_TRAIL = "OSPlusDebug_ConfigureCoreTrail"
local END_PLAY_EVENT = "OSPlusDebug_CoreEndPlayCosmetic"
local TELEPORT_VOLUME = "/Game/Prometheus/Blueprints/Gameplay/TeleportVolume.TeleportVolume_C"
local cosmeticDefinitions = {
    {key="invulnerability", event="OSPlusDebug_CoreInvulnerabilityCosmetic", method="InvulnerabilityStateChanged", prefix="CoreInvulnerability"},
    {key="beginTeleport", event="OSPlusDebug_CoreBeginTeleportCosmetic", method="OnBeginTeleport_Event", prefix="CoreBeginTeleport", transform=true},
    {key="teleportSucceeded", event="OSPlusDebug_CoreTeleportSucceededCosmetic", method="OnTeleportSucceeded_Event", prefix="CoreTeleportSucceeded"},
    {key="teleportFailed", event="OSPlusDebug_CoreTeleportFailedCosmetic", method="OnTeleportFailed_Event", prefix="CoreTeleportFailed", transform=true},
}
local counters = {
    callbacks="CoreCallbackCount", attempts="CoreAttemptCount", successes="CoreSuccessCount",
    reentrySkips="CoreReentrySkips", configurations="CoreConfigureCount", stops="CoreStopCount",
    trailConfigurations="CoreTrailConfigureCount", trailUpdates="CoreTrailUpdateCount",
    endPlayCallbacks="CoreEndPlayCallbackCount", endPlayForwards="CoreEndPlayForwardCount",
}
for _, definition in ipairs(cosmeticDefinitions) do
    for key, suffix in pairs({Callbacks="CallbackCount", Attempts="AttemptCount", Forwards="ForwardCount", ReentrySkips="ReentrySkips"}) do
        counters[definition.key .. key] = definition.prefix .. suffix
    end
end
local session, cleanup, last = nil, nil, {}
local epoch, failedWorld, failedController = 0, nil, nil
local cosmeticHooksByPath, cosmeticBusy = {}, false
local cleanupIndicators

local function log(message, warning)
    -- Standalone probes retain verbose traces. Practice reads counters via
    -- status() and only emits warnings on the game thread.
    if warning or not adapterContext then
        print("[LocalPracticeCoreBridge " .. os.date("%H:%M:%S") .. "] " .. message .. "\n")
    end
end
local function valid(object) return object ~= nil and object:IsValid() end
local function class(object) return valid(object) and object:GetClass():GetFName():ToString() or "none" end
local function path(object) return valid(object) and object:GetFullName():match("^[^ ]+ (.+)$") or nil end
local function identity(object) return object:GetAddress(), object:GetFullName() end
local function matches(object, address, name)
    return valid(object) and object:GetAddress() == address and object:GetFullName() == name
end
local function unwrap(value)
    if type(value) ~= "userdata" then return value end
    local ok, result = pcall(function() return value:get() end)
    return ok and result or value
end
local function nativeValidity()
    local fn = StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")
    local library = H.GetKismetSystemLibrary()
    assert(valid(fn) and class(fn) == "Function" and valid(library), "Native validity unavailable")
    assert(fn(library, library) == true and fn(library, nil) == false, "Native validity controls failed")
    return function(object) return valid(object) and fn(library, object) == true end
end
local function viewportWorld(engineValid)
    local viewport = H.GetGameViewportClient()
    assert(engineValid(viewport), "Current viewport unavailable")
    local world = viewport:GetWorld()
    assert(engineValid(world), "Current viewport world unavailable")
    return world
end
local function admitted(s, engineValid)
    local world, pc, gm, gs = s.getContext()
    assert(engineValid(world) and engineValid(pc) and engineValid(gm) and engineValid(gs), "Admitted core context unavailable")
    assert(matches(world, s.world, s.worldName) and matches(pc, s.controller, s.controllerName)
        and matches(viewportWorld(engineValid), s.world, s.worldName), "Admitted core world/controller changed")
    assert(((world:GetFName():ToString() == "GameMapPractice" and not valid(world.NetDriver)
            and H.GetKismetSystemLibrary():IsStandalone(world))
            or (adapterContext and adapterContext.validate(world, pc) == true))
        and class(pc) == "PlayerController_Practice_C"
        and pc:HasAuthority() and pc:IsLocalController() and pc:IsInPracticeGameMode()
        and class(gm) == "GameMode_Practice_C" and class(gs) == "GameState_Tutorial_C"
        and gm:HasAuthority() and gs:HasAuthority() and gs.CurrentMatchPhase == 5,
        "Core bridge requires current standalone authoritative Practice")
    local gameplay = H.GetGameplayStatics()
    local currentPC, currentGM, currentGS = gameplay:GetPlayerController(world, 0), gameplay:GetGameMode(world), gameplay:GetGameState(world)
    assert(engineValid(currentPC) and matches(currentPC, s.controller, s.controllerName)
        and engineValid(currentGM) and currentGM:GetAddress() == gm:GetAddress()
        and engineValid(currentGS) and currentGS:GetAddress() == gs:GetAddress()
        and engineValid(gm.PMGameState) and gm.PMGameState:GetAddress() == gs:GetAddress(),
        "Core provider returned mismatched native actors")
    local ps = pc.PlayerState
    assert(engineValid(ps) and ps:HasAuthority() and ps:IsLocalPlayer(), "Current local authority PlayerState unavailable")
    return world, pc, gm, gs
end
local function findHelper(s, world, engineValid)
    -- Inventory the exact class once per world. Retry replaces the Core,
    -- while the helper remains owned by effects.start. Resolve its path
    -- afresh and reject a replacement even if its object name was reused.
    if s.helper then
        local actor = StaticFindObject(s.helperObjectPath)
        assert(engineValid(actor) and matches(actor, s.helper, s.helperName)
            and path(actor:GetClass()) == s.helperPath, "Recorded effects helper identity changed")
        local level = actor:GetLevel()
        assert(engineValid(level) and engineValid(level.OwningWorld)
            and matches(level.OwningWorld, s.world, s.worldName)
            and matches(world, s.world, s.worldName), "Recorded effects helper world changed")
        assert(actor:HasAuthority() and not actor:IsActorBeingDestroyed(), "Effects helper is not live authority")
        return actor
    end
    local found
    for _, actor in ipairs(FindAllOf("Actor") or {}) do
        if engineValid(actor) and path(actor:GetClass()) == s.helperPath then
            local level = actor:GetLevel()
            if engineValid(level) and engineValid(level.OwningWorld)
                and matches(level.OwningWorld, s.world, s.worldName) then
                assert(not found, "Duplicate exact-world effects helpers")
                assert(actor:HasAuthority() and not actor:IsActorBeingDestroyed(), "Effects helper is not live authority")
                found = actor
            end
        end
    end
    assert(found, "Effects helper missing; call effects.start before core bridge start")
    return found
end
local function number(value)
    assert(type(value) == "number" and value == value and value >= 0 and value < math.huge
        and value == math.floor(value), "Unexpected native core counter")
    return value
end
local function readBP(s, helper)
    local active, busy, trailActive, tickEnabled = helper.CoreActive, helper.CoreBusy, helper.CoreTrailActive, helper:IsActorTickEnabled()
    assert(type(active) == "boolean" and type(busy) == "boolean" and type(trailActive) == "boolean"
        and type(tickEnabled) == "boolean", "Cooked core bridge booleans unavailable")
    s.bpActive, s.bpBusy, s.bpTrailActive, s.bpTickEnabled = active, busy, trailActive, tickEnabled
    assert(type(helper.CoreInvulnerabilityBusy) == "boolean" and type(helper.CoreTeleportBusy) == "boolean", "Cooked cosmetic guards unavailable")
    s.bpInvulnerabilityBusy, s.bpTeleportBusy = helper.CoreInvulnerabilityBusy, helper.CoreTeleportBusy
    s.lastResult = number(helper.CoreLastResult)
    s.bp = s.bp or {}
    for key, property in pairs(counters) do s.bp[key] = number(helper[property]) end
end
local function summary(s)
    local result = {active=s.active == true, epoch=s.epoch or 0, waitingForCore=s.waiting == true,
        waitingForTrail=s.waitingTrail == true, trailActive=s.bpTrailActive == true, tickEnabled=s.bpTickEnabled == true,
        bound=s.bpActive == true, busy=s.bpBusy == true, failed=s.failed == true,
        core=s.core or 0, coreName=s.coreName or "none", helper=s.helper or 0,
        trail=s.trail or 0, trailName=s.trailName or "none",
        lastResult=s.lastResult or 0, refreshes=s.refreshes or 0,
        error=s.error, stopError=s.stopError, stopped=s.stopped == true}
    result.teleportPending, result.cosmeticHooksReady = s.teleportPending == true, cosmeticHooksByPath[s.helperPath] == "ready"
    result.teleportCleanups, result.cosmeticSkips = s.teleportCleanups or 0, s.cosmeticSkips or 0
    result.teleportCleanupSkippedWorld = s.teleportCleanupSkippedWorld == true
    result.coreEndAudioError = s.coreEndAudioError
    for _, definition in ipairs(cosmeticDefinitions) do result[definition.key .. "Returned"] = s[definition.key .. "Returned"] or 0 end
    for key in pairs(counters) do
        result[key] = s.bp and s.bp[key] or 0
        result[key .. "SinceStart"] = result[key] - (s.baseline and s.baseline[key] or result[key])
    end
    return result
end
local function stopNative(s)
    -- Indicator cleanup and delegate/Tick cleanup are independent attempts.
    local indicatorsCleaned, indicatorError = pcall(cleanupIndicators, s)
    if not s.helper then
        s.stopped, s.bpActive, s.bpBusy, s.bpTrailActive, s.bpTickEnabled = true, false, false, false, false
        if not indicatorsCleaned then error(indicatorError) end
        return
    end
    local engineValid = nativeValidity()
    local world = viewportWorld(engineValid)
    if not matches(world, s.world, s.worldName) then
        -- The old world owns its actors/delegates. Never call an old wrapper
        -- after travel or find a same-name helper in the new world.
        s.stopped, s.bpActive, s.bpBusy, s.bpTrailActive, s.bpTickEnabled = true, false, false, false, false
        if not indicatorsCleaned then error(indicatorError) end
        return
    end
    local helper = findHelper(s, world, engineValid)
    log("epoch=" .. s.epoch .. " before_StopCore")
    helper[STOP](helper)
    readBP(s, helper)
    assert(not s.bpActive and not s.bpBusy and not engineValid(helper.ConfiguredCore)
        and not engineValid(helper.CoreController) and not s.bpTrailActive and not s.bpTickEnabled
        and not engineValid(helper.CoreTrailComponent) and not s.bpInvulnerabilityBusy and not s.bpTeleportBusy, "Core Stop readback failed")
    s.stopped = true
    if not indicatorsCleaned then error(indicatorError) end
end
function M.stop(reason)
    local s = session or cleanup
    if not s then return true end
    session, cleanup = nil, nil
    s.active, s.waiting, s.waitingTrail, s.getContext, s.onCoreEnd = false, false, false, nil, nil
    local ok, err = pcall(stopNative, s)
    s.stopError = not ok and tostring(err) or nil
    s.core, s.coreName = nil, nil
    s.trail, s.trailName = nil, nil
    if not ok then cleanup = s end -- primitive identities/counters only
    last = summary(s)
    log("epoch=" .. s.epoch .. " stop=" .. tostring(ok) .. " reason=" .. tostring(reason or "requested")
        .. " callbacks=" .. last.callbacks .. " attempts=" .. last.attempts .. " successes=" .. last.successes
        .. (ok and "" or " error=" .. tostring(err)), not ok or s.failed)
    return ok, not ok and tostring(err) or nil
end
local function fail(s, reason)
    s.failed, s.error = true, tostring(reason)
    failedWorld, failedController = s.world, s.controller
    M.stop("failure: " .. s.error)
end

local function actorInWorld(object, s, engineValid)
    if not engineValid(object) then return false end
    local level = object:GetLevel()
    return engineValid(level) and engineValid(level.OwningWorld) and matches(level.OwningWorld, s.world, s.worldName)
end

cleanupIndicators = function(s, dyingCore)
    if not s.teleportPending then return end
    local engineValid = nativeValidity()
    local world = viewportWorld(engineValid)
    if not matches(world, s.world, s.worldName) then
        s.teleportCleanupSkippedWorld, s.teleportPending = true, false
        log("epoch=" .. s.epoch .. " teleport_cleanup_skipped=world_changed; old-world cleanup unverified", true)
        return
    end
    local recorded = dyingCore
    if not recorded then
        recorded = StaticFindObject(assert(s.teleportCoreName:match("^[^ ]+ (.+)$")))
    end
    assert(engineValid(recorded) and matches(recorded, s.teleportCore, s.teleportCoreName)
        and path(recorded:GetClass()) == CORE and actorInWorld(recorded, s, engineValid)
        and recorded:HasAuthority() and (dyingCore ~= nil or not recorded:IsActorBeingDestroyed()),
        "Owned teleport core unavailable for cleanup before replacement")
    -- Native helpers IsValid their stored component, destroy it and clear the
    -- BP field. WorldSettings owns these components, so no current-core test.
    for _, method in ipairs({"Destroy Teleport Destination Indicator VFX", "Destroy Teleport Origin Indicator VFX"}) do
        local fn = StaticFindObject(CORE .. ":" .. method)
        assert(valid(fn) and class(fn) == "Function", "Authored teleport cleanup helper unavailable")
        fn(recorded)
    end
    s.teleportPending = false
    s.teleportCleanups = (s.teleportCleanups or 0) + 1
    log("epoch=" .. s.epoch .. " authored_teleport_cleanup_returned")
end

function M.cleanupTeleportIndicators()
    local s = session or cleanup
    if not s then return true end
    local ok, err = pcall(cleanupIndicators, s)
    if not ok then s.stopError = tostring(err) return false, tostring(err) end
    return true
end

local function cosmeticPost(definition, contextValue, ...)
    local s = session
    if not s or not s.active then return end
    if cosmeticBusy then s.cosmeticSkips = (s.cosmeticSkips or 0) + 1 return end
    cosmeticBusy = true
    local args = {...} -- Borrowed callback parameters stay in this synchronous call only.
    local ok, err = pcall(function()
        local engineValid = nativeValidity()
        local helper = unwrap(contextValue)
        if not engineValid(helper) or not matches(helper, s.helper, s.helperName) or path(helper:GetClass()) ~= s.helperPath then return end
        local world, _, _, gs = admitted(s, engineValid)
        assert(actorInWorld(helper, s, engineValid) and helper:HasAuthority() and helper.CoreActive == true, "Cosmetic helper admission changed")
        local core = unwrap(args[#args])
        assert(engineValid(core) and matches(core, s.core, s.coreName) and path(core:GetClass()) == CORE
            and actorInWorld(core, s, engineValid) and core:HasAuthority() and not core:IsActorBeingDestroyed()
            and matches(gs.CurrentRock, s.core, s.coreName) and matches(helper.ConfiguredCore, s.core, s.coreName), "Cosmetic source is not current configured core")
        local guard
        if definition.key == "invulnerability" then guard = helper.CoreInvulnerabilityBusy else guard = helper.CoreTeleportBusy end
        assert(guard == true, "Cosmetic helper event was not reached from its typed delegate")
        local sequence = number(helper[definition.prefix .. "ForwardCount"])
        s.lastForwards = s.lastForwards or {}
        if sequence <= (s.lastForwards[definition.key] or -1) then s.cosmeticSkips = (s.cosmeticSkips or 0) + 1 return end
        s.lastForwards[definition.key] = sequence -- uncertain dispatch is never retried
        local fn = StaticFindObject(CORE .. ":" .. definition.method)
        assert(valid(fn) and class(fn) == "Function", "Actual authored core cosmetic callback unavailable")
        if definition.key == "invulnerability" then
            local invulnerabilityType, player = unwrap(args[1]), unwrap(args[2])
            assert(type(invulnerabilityType) == "number" and invulnerabilityType == math.floor(invulnerabilityType)
                and invulnerabilityType >= 0 and invulnerabilityType <= 5, "Unexpected native invulnerability enum")
            if valid(player) then
                assert(actorInWorld(player, s, engineValid) and player:HasAuthority(), "Original invulnerability player is invalid or outside the current world")
            else
                -- The authored callback queries actual native state before it
                -- dereferences the original PS. No instigator is manufactured.
                local actualType = core.InvulnerabilityState.Type
                if invulnerabilityType ~= 0 or actualType ~= 0 then s.cosmeticSkips = (s.cosmeticSkips or 0) + 1 return end
                player = nil
            end
            fn(core, invulnerabilityType, player)
        else
            local instigator = unwrap(args[definition.transform and 3 or 1])
            local volumeClass = StaticFindObject(TELEPORT_VOLUME)
            local mathLibrary = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
            if not engineValid(instigator) or not engineValid(volumeClass) or not engineValid(mathLibrary)
                or not mathLibrary:ClassIsChildOf(instigator:GetClass(), volumeClass) then
                s.cosmeticSkips = (s.cosmeticSkips or 0) + 1 return -- same authored failed-cast behavior
            end
            assert(actorInWorld(instigator, s, engineValid), "Original teleport volume belongs to another world")
            if definition.key == "beginTeleport" and s.teleportPending then
                s.cosmeticSkips = (s.cosmeticSkips or 0) + 1 return -- do not overwrite owned indicator handles
            end
            local location, rotation
            if definition.transform then
                location, rotation = unwrap(args[1]), unwrap(args[2])
                assert(type(location) == "userdata" and location:type() == "UScriptStruct"
                    and type(rotation) == "userdata" and rotation:type() == "UScriptStruct", "Original teleport transform is not typed POD userdata")
                for _, value in ipairs({location.X, location.Y, location.Z, rotation.Pitch, rotation.Yaw, rotation.Roll}) do
                    assert(type(value) == "number" and value == value and math.abs(value) < math.huge, "Native teleport transform is not finite")
                end
            end
            if definition.key == "beginTeleport" then
                s.teleportPending, s.teleportCore, s.teleportCoreName = true, s.core, s.coreName
            end
            if definition.transform then fn(core, location, rotation, instigator) else fn(core, instigator) end
            if definition.key ~= "beginTeleport" then s.teleportPending = false end
        end
        local key = definition.key .. "Returned"
        s[key] = (s[key] or 0) + 1
        log("epoch=" .. s.epoch .. " authored_cosmetic_returned=" .. definition.key .. " count=" .. s[key])
    end)
    cosmeticBusy = false
    if not ok then fail(s, err) end
end

local function endPlayPost(contextValue, actorValue, reasonValue)
    local s = session
    if not s or not s.active then return end
    local ok, err = pcall(function()
        local engineValid = nativeValidity()
        local helper, core = unwrap(contextValue), unwrap(actorValue)
        if not engineValid(helper) or not matches(helper, s.helper, s.helperName) or path(helper:GetClass()) ~= s.helperPath then return end
        local world = viewportWorld(engineValid)
        local pc = H.GetGameplayStatics():GetPlayerController(world, 0)
        -- Cleanup is allowed during native EndPlay before garbage marking. It
        -- needs the admitted world/local controller and exact recorded actor,
        -- rather than InGame/current-core readiness that destruction ends.
        assert(matches(world, s.world, s.worldName)
            and ((world:GetFName():ToString() == "GameMapPractice"
                and H.GetKismetSystemLibrary():IsStandalone(world) and not valid(world.NetDriver))
                or (adapterContext and adapterContext.validate(world, pc) == true))
            and engineValid(pc) and matches(pc, s.controller, s.controllerName) and pc:HasAuthority() and pc:IsLocalController(),
            "EndPlay cleanup outside admitted local Practice context")
        assert(engineValid(core) and matches(core, s.core, s.coreName) and path(core:GetClass()) == CORE
            and actorInWorld(core, s, engineValid) and core:HasAuthority() and actorInWorld(helper, s, engineValid)
            and helper.CoreActive == true and matches(helper.ConfiguredCore, s.core, s.coreName), "EndPlay source differs from configured core")
        local sequence = number(helper.CoreEndPlayForwardCount)
        if sequence <= (s.lastEndPlay or -1) then return end
        s.lastEndPlay = sequence
        local onCoreEnd = s.onCoreEnd
        local indicatorsOK, indicatorsError = pcall(cleanupIndicators, s, core)
        -- Both cleanups get an attempt even if one fails. The BP event still
        -- performs its targeted Stop after this POST callback returns.
        if onCoreEnd then
            local called, cleaned, audioError = pcall(onCoreEnd, s.core, s.coreName)
            if not called or cleaned ~= true then
                s.coreEndAudioError = tostring(called and audioError or cleaned)
                log("epoch=" .. s.epoch .. " core_end_audio_cleanup_failed=" .. s.coreEndAudioError, true)
            else s.coreEndAudioError = nil end
        end
        if not indicatorsOK then error(indicatorsError) end
        s.core, s.coreName, s.trail, s.trailName = nil, nil, nil, nil
        s.waiting, s.waitingTrail = true, false
        log("epoch=" .. s.epoch .. " native_end_play_cleanup_returned reason=" .. tostring(unwrap(reasonValue)))
    end)
    if not ok then fail(s, err) end
end
local function refreshTrail(s, helper, core, engineValid)
    -- This is an authored Rock_Base BP property, deliberately absent from the
    -- native schema. Never retain its wrapper or create another component.
    local component = core.VFX_Energized
    if not engineValid(component) then
        assert(not s.trail and not helper.CoreTrailActive, "Current core lost its admitted trail component")
        s.waitingTrail = true
        log("epoch=" .. s.epoch .. " waiting for native VFX_Energized; no automatic sampling")
        return
    end
    local niagaraClass = StaticFindObject("/Script/Niagara.NiagaraComponent")
    assert(engineValid(niagaraClass) and class(niagaraClass) == "Class" and component:IsA(niagaraClass),
        "Current core trail is not native NiagaraComponent")
    local owner = component:GetOwner()
    assert(engineValid(owner) and matches(owner, s.core, s.coreName), "Current core trail has another owner")
    -- refresh() just checked the BP state for this same binding.
    if matches(component, s.trail, s.trailName) then
        assert(s.bpTrailActive and s.bpTickEnabled and engineValid(helper.CoreTrailComponent)
            and matches(helper.CoreTrailComponent, s.trail, s.trailName), "Same-trail native bridge is inactive; no reconfigure retry")
        s.waitingTrail = false
        return
    end
    local address, name = identity(component)
    local before = s.bp.trailConfigurations
    s.trail, s.trailName, s.waitingTrail = address, name, false
    log("epoch=" .. s.epoch .. " before_ConfigureCoreTrail component=" .. name)
    helper[CONFIGURE_TRAIL](helper, component)
    readBP(s, helper)
    assert(s.bpActive and s.bpTrailActive and s.bpTickEnabled and s.lastResult == 0
        and s.bp.trailConfigurations == before + 1 and engineValid(helper.CoreTrailComponent)
        and matches(helper.CoreTrailComponent, address, name), "Native core trail Configure readback failed; result=" .. s.lastResult)
    log("epoch=" .. s.epoch .. " trail_active=true; native BP owns PostPhysics orientation")
end
local function refresh(s)
    local engineValid = nativeValidity()
    local world, pc, _, gs = admitted(s, engineValid)
    local helper = findHelper(s, world, engineValid)
    assert(helper.EffectsActive == true and engineValid(helper.ConfiguredController)
        and matches(helper.ConfiguredController, s.controller, s.controllerName), "Following-effects helper admission changed")
    local core = gs.CurrentRock
    s.refreshes = s.refreshes + 1
    if not engineValid(core) or core:IsActorBeingDestroyed() then
        -- A native destroy/reset edge can temporarily leave no core. Stop is
        -- safe without the old core and never changes gameplay or spawns one.
        if s.core or helper.CoreActive == true then stopNative(s) end
        s.core, s.coreName, s.waiting, s.stopped = nil, nil, true, false
        s.trail, s.trailName, s.waitingTrail = nil, nil, false
        readBP(s, helper)
        assert(not s.bpActive, "Core remains bound while CurrentRock is absent")
        log("epoch=" .. s.epoch .. " waiting for native CurrentRock; no automatic sampling")
        return
    end
    assert(path(core:GetClass()) == CORE and core:HasAuthority() and not core:IsActorBeingDestroyed(), "Current core is not reviewed live Rock_Base")
    local level = core:GetLevel()
    assert(engineValid(level) and engineValid(level.OwningWorld)
        and matches(level.OwningWorld, s.world, s.worldName), "Current core belongs to another world")
    if matches(core, s.core, s.coreName) then
        readBP(s, helper)
        assert(s.bpActive and not s.bpBusy and engineValid(helper.ConfiguredCore)
            and matches(helper.ConfiguredCore, s.core, s.coreName), "Same-core native bridge is no longer active; no reconfigure retry")
        refreshTrail(s, helper, core, engineValid)
        return
    end
    local address, name = identity(core)
    cleanupIndicators(s)
    local before = number(helper.CoreConfigureCount)
    -- Latch the attempted identity before invoking Blueprint. A failed or
    -- uncertain call stops this entry instead of silently replaying it.
    s.core, s.coreName, s.waiting, s.stopped = address, name, false, false
    s.trail, s.trailName, s.waitingTrail = nil, nil, false
    log("epoch=" .. s.epoch .. " before_ConfigureCore core=" .. name)
    if adapterContext then adapterContext.admitHelper(helper, world, pc) end
    helper[CONFIGURE](helper, pc, core)
    readBP(s, helper)
    assert(s.bpActive and not s.bpBusy and s.lastResult == 0 and s.bp.configurations == before + 1
        and engineValid(helper.ConfiguredCore) and matches(helper.ConfiguredCore, address, name)
        and engineValid(helper.CoreController) and matches(helper.CoreController, s.controller, s.controllerName),
        "Native core Configure readback failed; result=" .. s.lastResult)
    log("epoch=" .. s.epoch .. " bound=true core=" .. name .. "; native BP owns hit callbacks/data")
    refreshTrail(s, helper, core, engineValid)
end
function M.refreshCurrentCore()
    local s = session
    if not s or not s.active then return false, "Core bridge is not started" end
    local ok, err = pcall(refresh, s)
    if not ok then fail(s, err) return false, tostring(err) end
    return true
end
function M.start(getContext, onCoreEnd)
    if session then return false, "Core bridge already started; stop before another entry" end
    local stopped, stopError = M.stop("before start")
    if not stopped then return false, stopError end
    local s
    local ok, err = pcall(function()
        assert(type(getContext) == "function", "Core bridge requires an admitted-context provider")
        local engineValid = nativeValidity()
        local world, pc = getContext()
        assert(engineValid(world) and engineValid(pc), "Initial core context unavailable")
        assert(world:GetAddress() ~= failedWorld or pc:GetAddress() ~= failedController,
            "Core bridge failed in this world/controller; return and re-enter before retry")
        epoch = epoch + 1
        assert(onCoreEnd == nil or type(onCoreEnd) == "function", "Core EndPlay callback must be callable")
        s = {epoch=epoch, active=false, getContext=getContext, onCoreEnd=onCoreEnd, refreshes=0, baseline={},
            helperPath=adapterContext and adapterContext.helperPath(HELPER) or HELPER}
        s.world, s.worldName = identity(world)
        s.controller, s.controllerName = identity(pc)
        session = s
        world, pc = admitted(s, engineValid)
        local helper = findHelper(s, world, engineValid)
        s.helperObjectPath = assert(path(helper), "Effects helper path unavailable")
        s.helper, s.helperName = identity(helper)
        for _, method in ipairs({CONFIGURE, CONFIGURE_TRAIL, STOP}) do
            local fn = StaticFindObject(s.helperPath .. ":" .. method)
            assert(engineValid(fn) and class(fn) == "Function", "New cooked core bridge method missing: " .. method)
        end
        local hookState = cosmeticHooksByPath[s.helperPath]
        if hookState ~= "ready" then
            assert(not hookState, "Core cosmetic hook registration failed earlier; restart required")
            cosmeticHooksByPath[s.helperPath] = "attempted"
            for _, definition in ipairs(cosmeticDefinitions) do
                local fn = StaticFindObject(s.helperPath .. ":" .. definition.event)
                assert(engineValid(fn) and class(fn) == "Function", "New cooked scalar cosmetic event missing: " .. definition.event)
                RegisterHook(s.helperPath .. ":" .. definition.event, function(context, ...) cosmeticPost(definition, context, ...) end)
            end
            local endPlay = StaticFindObject(s.helperPath .. ":" .. END_PLAY_EVENT)
            assert(engineValid(endPlay) and class(endPlay) == "Function", "New cooked native EndPlay cleanup event missing")
            RegisterHook(s.helperPath .. ":" .. END_PLAY_EVENT, endPlayPost)
            cosmeticHooksByPath[s.helperPath] = "ready"
        end
        readBP(s, helper)
        for key, value in pairs(s.bp) do s.baseline[key] = value end
        -- Clear any old targeted binding before admitting the new lifecycle.
        stopNative(s)
        s.stopped, s.active = false, true
        refresh(s)
    end)
    if not ok then
        if s and session == s then fail(s, err) end
        return false, tostring(err)
    end
    return true
end
function M.status()
    local s = session
    if not s then
        local result = next(last) == nil and summary({}) or {}
        for key, value in pairs(last) do result[key] = value end
        result.active, result.cleanupPending = false, cleanup ~= nil
        return result
    end
    local ok, err = pcall(function()
        local engineValid = nativeValidity()
        local world = admitted(s, engineValid)
        readBP(s, findHelper(s, world, engineValid))
    end)
    local result = summary(s)
    result.cleanupPending, result.nativeSnapshotValid = false, ok
    result.statusError = not ok and tostring(err) or nil
    return result
end

return M
