-- Development-only missing native orb-pool adapter. No activation on require.
-- Synchronous game-thread API: start(getContext), stop(reason), status().
-- The provider returns admitted current world, PC, GM, GS; it retains no UObject.
-- Only primitive identities/positions survive callbacks. Native APMPowerUp owns
-- its enable timer, collision, pickup rewards, effects and destruction.
-- This replaces only the absent unreflected FPowerUpSpawnData pool. Native pools
-- take precedence. It never writes those arrays or replays BeginPlay/OnEnabled.
-- Uniform free-slot choice uses the stock global RNG, not GM's private stream.
-- Pulse timing uses world game time, starting at adapter admission. Fixed
-- game-thread timers drain scalar work; they are inert without admission.
local H = require("UEHelpers")
-- The standalone install has no party context module. An installed context
-- only admits an explicitly registered, single-player listen-host entry.
local hasAdapterContext, adapterContext = pcall(require, "practice_adapter_context")
if not hasAdapterContext then adapterContext = nil end
local M = {}
local TERRAIN_PACKAGE = "/Game/Prometheus/Maps/GameMap/CompetitiveTerrains/MapAhtenCity"
local PRESENTATION_HELPER = "/Game/Mods/OSPlusDebugPracticePresentation/ModActor.ModActor_C"
local GREEN_CLASS = "/Game/Prometheus/Blueprints/Core/PowerUp_Green.PowerUp_Green_C"
local ENABLED_HOOK = "/Game/Prometheus/Blueprints/Core/PowerUp_Base.PowerUp_Base_C:OnEnabled"
local PICKUP_HOOK = "/Script/Prometheus.PMGameState:ShowPowerUpPickedUpInfo_Multicast"
local AUDIO_LIBRARY = "/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C"
local AUDIO_LOCATION = "/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:AkEventLocation"
local SPAWNER_MATERIAL = "/Game/Prometheus/Maps/EnvironmentArt/ArenaMain6/Arena/Materials/MI_Arena_Spawner.MI_Arena_Spawner"
local MAX_SOURCES, MAX_SECONDS = 64, 3600
local session, cleanup, last = nil, nil, {}
local generation = 0
local enabledHookAttempted, enabledHookReady, enabledHookAddress = false, false, nil
local enabledFunctionReloads = 0
local pickupHookAttempted, pickupHookReady, pickupHookAddress = false, false, nil
local visualQueue, timerReady = {}, false

local function log(message)
    local line = "[LocalPracticeOrbs " .. os.date("%H:%M:%S") .. "] " .. message .. "\n"
    print(line)
    local trace = io.open("F:/SteamLibrary/steamapps/common/OmegaStrikers/OmegaStrikers/Binaries/Win64/Mods/OmegaStrikersExplorer/local-practice.log", "a")
    if trace then trace:write(line) trace:close() end
end
local function valid(object) return object ~= nil and object:IsValid() end
local function class(object) return valid(object) and object:GetClass():GetFName():ToString() or "none" end
local function path(object) return valid(object) and object:GetFullName():match("^[^ ]+ (.+)$") or nil end
local function same(a, b) return valid(a) and valid(b) and a:GetAddress() == b:GetAddress() end
local function matches(object, address, name)
    return valid(object) and object:GetAddress() == address and object:GetFullName() == name
end
local function finite(value) return type(value) == "number" and value == value and math.abs(value) < math.huge end
local function integer(value, minimum, maximum, label)
    assert(finite(value) and value == math.floor(value) and value >= minimum and value <= maximum,
        "Invalid native orb " .. label)
    return value
end
local function nativeString(value)
    if type(value) ~= "string" then value = value:ToString() end
    assert(type(value) == "string" and value ~= "" and value ~= "None", "Empty native orb tag")
    return value
end
local function unwrap(value)
    local ok, result = pcall(function() return value:get() end)
    return ok and result or value
end
local function nativeValidity()
    local fn, library = StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid"), H.GetKismetSystemLibrary()
    assert(valid(fn) and class(fn) == "Function" and valid(library), "Native orb validity unavailable")
    assert(fn(library, library) == true and fn(library, nil) == false, "Native validity controls failed")
    return function(object) return valid(object) and fn(library, object) == true end
end
local function viewportWorld(engineValid)
    local viewport = H.GetGameViewportClient()
    assert(engineValid(viewport), "Current orb viewport unavailable")
    local world = viewport:GetWorld()
    assert(engineValid(world), "Current orb world unavailable")
    return world
end
local function inWorld(actor, s, engineValid)
    if not engineValid(actor) or actor:IsActorBeingDestroyed() then return false end
    local level = actor:GetLevel()
    return engineValid(level) and engineValid(level.OwningWorld) and matches(level.OwningWorld, s.world, s.worldName)
end
local function current(s, engineValid)
    local world, pc, gm, gs = s.getContext()
    assert(engineValid(world) and matches(world, s.world, s.worldName)
        and matches(viewportWorld(engineValid), s.world, s.worldName)
        and matches(pc, s.controller, s.controllerName) and matches(gm, s.gameMode, s.gameModeName)
        and matches(gs, s.gameState, s.gameStateName), "Orb session identity changed")
    local gameplay = H.GetGameplayStatics()
    assert(inWorld(pc, s, engineValid) and inWorld(gm, s, engineValid) and inWorld(gs, s, engineValid)
        and same(gameplay:GetPlayerController(world, 0), pc) and same(gameplay:GetGameMode(world), gm)
        and same(gameplay:GetGameState(world), gs) and same(gm.PMGameState, gs)
        and ((world:GetFName():ToString() == "GameMapPractice" and not valid(world.NetDriver)
            and H.GetKismetSystemLibrary():IsStandalone(world))
            or (adapterContext and adapterContext.validate(world, pc) == true))
        and class(pc) == "PlayerController_Practice_C"
        and pc:HasAuthority() and pc:IsLocalController() and pc:IsInPracticeGameMode()
        and class(gm) == "GameMode_Practice_C" and class(gs) == "GameState_Tutorial_C"
        and gm:HasAuthority() and gs:HasAuthority() and gs.CurrentMatchPhase == 5,
        "Orbs require current standalone authoritative Practice")
    local ps = pc.PlayerState
    assert(inWorld(ps, s, engineValid) and ps:HasAuthority() and ps:IsLocalPlayer(), "Orb local player unavailable")
    -- Native pickup dereferences this component without a null check.
    local progression, progressionClass = gm.ProgressionTracking, StaticFindObject("/Script/Prometheus.PMProgressionTrackingComponent")
    assert(engineValid(progression) and engineValid(progressionClass) and progression:IsA(progressionClass),
        "Native pickup progression component unavailable")
    assert(same(progression:GetOwner(), gm), "Native pickup progression owner mismatch")
    return world, pc, gm, gs
end
local function nativePools(s, gm)
    s.nativeNormal = integer(gm.PowerUpsSpawnData:GetArrayNum(), 0, MAX_SOURCES, "normal pool size")
    s.nativeGoalie = integer(gm.GoaliePowerUpsSpawnData:GetArrayNum(), 0, MAX_SOURCES, "goalie pool size")
    return s.nativeNormal > 0 or s.nativeGoalie > 0
end
local function settings(gm)
    local result = {
        interval=integer(gm.PowerUpTimeBetweenActiveSpawns, 1, MAX_SECONDS, "spawn interval"),
        initial=integer(gm.PowerUpInitialActivationTime, 0, MAX_SECONDS, "initial activation time"),
        normal=integer(gm.NumPowerUpsToSpawn, 0, MAX_SOURCES, "normal attempts"),
        goalie=integer(gm.NumGoaliePowerUpsToSpawnPerTeam, 0, MAX_SOURCES, "goalie attempts"),
        goalieCap=integer(gm.MaxGoaliePowerUpsAlivePerTeam, 0, MAX_SOURCES, "goalie live cap"),
        enable=gm.PowerUpEnableTime,
    }
    assert(finite(result.enable) and result.enable >= 0 and result.enable <= MAX_SECONDS, "Invalid native orb enable delay")
    assert(result.normal > 0 or result.goalie > 0, "Native orb spawn counts are both zero")
    return result
end
local function terrainLevel(s, world, gs, engineValid)
    local terrain = gs.CurrentTerrainData
    assert(engineValid(terrain), "Current orb terrain unavailable")
    local streamId = nativeString(terrain.StreamingId)
    assert(streamId ~= "" and streamId ~= "None", "Native orb terrain streaming identifier unavailable")
    local stream = H.GetGameplayStatics():GetStreamingLevel(world, terrain.StreamingId)
    assert(engineValid(stream) and stream:IsLevelLoaded() and stream:IsLevelVisible() and not stream:IsStreamingStatePending(),
        "Orb terrain is not loaded and visible")
    local package = nativeString(stream:GetWorldAssetPackageFName())
    if s.hostAdapter then
        -- Host admission already verifies the selected supported world. Use
        -- its declared terrain stream and actual tagged sources; never borrow
        -- Ahten coordinates or infer a package from another arena's name.
        assert(package:sub(1, 6) == "/Game/", "Native orb terrain package unavailable")
    else
        assert(streamId == "MapAhtenCity" and package == TERRAIN_PACKAGE, "Unexpected standalone orb terrain")
    end
    if s.terrain then
        assert(matches(terrain, s.terrain, s.terrainName) and streamId == s.streamId and package == s.terrainPackage,
            "Orb terrain selection changed; stop the old pool before changing maps")
    else
        s.terrain, s.terrainName, s.streamId, s.terrainPackage = terrain:GetAddress(), terrain:GetFullName(), streamId, package
    end
    local level = stream:GetLoadedLevel()
    assert(engineValid(level) and engineValid(level.OwningWorld) and matches(level.OwningWorld, s.world, s.worldName),
        "Orb terrain native level owner mismatch")
    if s.level then assert(matches(level, s.level, s.levelName), "Orb terrain level changed") end
    return level
end
local function collectSources(s, world, gm, gs, engineValid)
    local level, sourceClass = terrainLevel(s, world, gs, engineValid), StaticFindObject("/Script/Engine.TargetPoint")
    assert(engineValid(sourceClass), "Native orb TargetPoint class unavailable")
    s.level, s.levelName = level:GetAddress(), level:GetFullName()
    s.tags = {nativeString(gm.PowerUpSpawnTag), nativeString(gm.GoaliePowerUpSpawnTag),
        nativeString(gm.TeamOnePowerUpTag), nativeString(gm.TeamTwoPowerUpTag)}
    assert(s.tags[1] ~= s.tags[2] and s.tags[3] ~= s.tags[4], "Ambiguous native orb tags")
    s.slots, s.sourceCounts, s.duplicateSources = {}, {0, 0, 0}, 0
    local positions = {}
    for _, actor in ipairs(FindAllOf("TargetPoint") or {}) do
        if inWorld(actor, s, engineValid) and actor:IsA(sourceClass) and same(actor:GetLevel(), level) then
            local neutral = actor:ActorHasTag(H.FindOrAddFName(s.tags[1]))
            local goalie = actor:ActorHasTag(H.FindOrAddFName(s.tags[2]))
            if neutral or goalie then
                local one, two = actor:ActorHasTag(H.FindOrAddFName(s.tags[3])), actor:ActorHasTag(H.FindOrAddFName(s.tags[4]))
                assert(not (neutral and goalie) and not (one and two) and (not neutral or not (one or two))
                    and (not goalie or one or two), "Ambiguous tagged orb source")
                local position, team = actor:K2_GetActorLocation(), one and 1 or two and 2 or 0
                assert(finite(position.X) and finite(position.Y) and finite(position.Z)
                    and (math.abs(position.X) > 0.0001 or math.abs(position.Y) > 0.0001 or math.abs(position.Z) > 0.0001),
                    "Invalid native orb source position")
                local key = string.format("%.17g|%.17g|%.17g", position.X, position.Y, position.Z)
                assert(#s.slots + s.duplicateSources < MAX_SOURCES, "Excessive native orb sources")
                local existing = positions[key]
                if existing then
                    -- Bass Drop authors two identical markers at each goalie
                    -- location. A physical pickup slot needs only one owner;
                    -- conflicting team/pool assignments still fail closed.
                    assert(existing.team == team and existing.goalie == goalie, "Conflicting native orb source roles")
                    s.duplicateSources = s.duplicateSources + 1
                else
                    local slot = {source=actor:GetAddress(), sourceName=actor:GetFullName(), sourcePath=path(actor),
                        x=position.X, y=position.Y, z=position.Z, team=team, goalie=goalie}
                    positions[key] = slot
                    s.slots[#s.slots + 1] = slot
                    s.sourceCounts[team + 1] = s.sourceCounts[team + 1] + 1
                end
            end
        end
    end
    assert((s.settings.normal == 0 or s.sourceCounts[1] > 0)
        and (s.settings.goalie == 0 or (s.sourceCounts[2] > 0 and s.sourceCounts[3] > 0)), "Native orb sources missing")
end
local function orbClass(s, gs, engineValid)
    local data, base = gs.CurrentPowerUpData, StaticFindObject("/Script/Prometheus.PMPowerUp")
    assert(engineValid(data) and engineValid(base), "Current native orb data/class unavailable")
    local result = s.classPath and StaticFindObject(s.classPath)
    if not matches(data, s.data, s.dataName) or not engineValid(result) then
        -- Keep the game's typed soft reference inside native Blueprint. Lua
        -- passes only the actual selected data object and receives a UClass.
        assert(valid(StaticFindObject(s.helperPath .. ":ResolveOrbClass")), "Cooked orb resolver unavailable")
        local helper
        for _, actor in ipairs(FindAllOf("Actor") or {}) do
            if inWorld(actor, s, engineValid) and path(actor:GetClass()) == s.helperPath then
                assert(not helper, "Multiple current orb resolver helpers")
                helper = actor
            end
        end
        assert(engineValid(helper) and helper:HasAuthority() and helper.bReplicates == false
            and not helper:IsActorTickEnabled(), "Current inactive orb resolver helper unavailable")
        if adapterContext then
            local world, pc = current(s, engineValid)
            adapterContext.admitHelper(helper, world, pc)
        end
        result = helper:ResolveOrbClass(data)
        log("CLASS data=" .. data:GetFullName() .. " native_valid=" .. tostring(engineValid(result))
            .. " result=" .. (engineValid(result) and result:GetFullName() or "none"))
        assert(engineValid(result), "Typed native orb resolver returned no class")
        assert(class(result) == "Class" or class(result) == "BlueprintGeneratedClass", "Orb resolver returned a non-class")
        s.data, s.dataName, s.classPath = data:GetAddress(), data:GetFullName(), path(result)
    end
    local mathLibrary = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
    assert(engineValid(mathLibrary) and mathLibrary:ClassIsChildOf(result, base), "Current orb class changed hierarchy")
    return result
end
local function ownedActor(s, slot, engineValid)
    if not slot.actor then return nil end
    local actor = StaticFindObject(slot.actorPath)
    if not matches(actor, slot.actor, slot.actorName) or not engineValid(actor) or actor:IsActorBeingDestroyed() then return nil end
    assert(inWorld(actor, s, engineValid) and path(actor:GetClass()) == slot.actorClass and actor:HasAuthority()
        and matches(actor:GetOwner(), s.gameMode, s.gameModeName), "Owned orb identity/owner changed")
    return actor
end
local function recount(s, engineValid)
    s.alive, s.aliveByTeam = 0, {0, 0, 0}
    for _, slot in ipairs(s.slots or {}) do
        if ownedActor(s, slot, engineValid) then
            s.alive = s.alive + 1
            s.aliveByTeam[slot.team + 1] = s.aliveByTeam[slot.team + 1] + 1
        elseif slot.actor then
            s.retired = (s.retired or 0) + 1
            slot.actor, slot.actorName, slot.actorPath, slot.actorClass = nil, nil, nil, nil
        end
    end
end
local function cleanupOwned(s)
    local engineValid, failures = nativeValidity(), {}
    local world = viewportWorld(engineValid)
    if not matches(world, s.world, s.worldName) then
        s.cleanupSkippedWorld = true
        log("epoch=" .. s.epoch .. " cleanup skipped: world changed; old-world disposal is native")
        return
    end
    for _, slot in ipairs(s.slots or {}) do
        local ok, err = pcall(function()
            local actor = ownedActor(s, slot, engineValid)
            if actor then
                actor:K2_DestroyActor()
                assert(not engineValid(actor) or actor:IsActorBeingDestroyed(), "Owned orb destruction did not start")
                s.destroyed = (s.destroyed or 0) + 1
            end
            slot.actor, slot.actorName, slot.actorPath, slot.actorClass = nil, nil, nil, nil
        end)
        if not ok then failures[#failures + 1] = tostring(err) end
    end
    s.alive, s.aliveByTeam = 0, {0, 0, 0}
    assert(#failures == 0, table.concat(failures, "; "))
end
local function summary(s)
    return {active=s.active == true, epoch=s.epoch or 0, nativeManaged=s.nativeManaged == true,
        failed=s.failed == true, pulses=s.pulses or 0, attempts=s.attempts or 0, spawned=s.spawned or 0,
        retired=s.retired or 0, destroyed=s.destroyed or 0, alive=s.alive or 0,
        neutralAlive=s.aliveByTeam and s.aliveByTeam[1] or 0, teamOneAlive=s.aliveByTeam and s.aliveByTeam[2] or 0,
        teamTwoAlive=s.aliveByTeam and s.aliveByTeam[3] or 0,
        duplicateSources=s.duplicateSources or 0,
        neutralSources=s.sourceCounts and s.sourceCounts[1] or 0, teamOneSources=s.sourceCounts and s.sourceCounts[2] or 0,
        teamTwoSources=s.sourceCounts and s.sourceCounts[3] or 0,
        nativeNormal=s.nativeNormal or 0, nativeGoalie=s.nativeGoalie or 0,
        interval=s.settings and s.settings.interval or 0, initial=s.settings and s.settings.initial or 0,
        enable=s.settings and s.settings.enable or 0, classPath=s.classPath or "none", error=s.error,
        visualPrepared=s.visualPrepared or 0, enableHookEntries=s.enableHookEntries or 0,
        enableEvents=s.enableEvents or 0, earlyEnableEvents=s.earlyEnableEvents or 0,
        scaleAttempts=s.scaleAttempts or 0, scaleStarted=s.scaleStarted or 0,
        duplicateEnableEvents=s.duplicateEnableEvents or 0, enabledHookReady=enabledHookReady,
        enabledFunctionReloads=enabledFunctionReloads,
        pickupHookReady=pickupHookReady, pickupHookEntries=s.pickupHookEntries or 0,
        pickupEvents=s.pickupEvents or 0, pickupAudioAttempts=s.pickupAudioAttempts or 0,
        pickupAudioReturns=s.pickupAudioReturns or 0, pickupNativeListenerSkips=s.pickupNativeListenerSkips or 0,
        pickupAudioDisabled=s.pickupAudioDisabled == true, pickupAudioError=s.pickupAudioError,
        pickupAudioDisabledSkips=s.pickupAudioDisabledSkips or 0,
        pickupAudioLastPlayingId=s.pickupAudioLastPlayingId or 0, pickupAudioZeroReturns=s.pickupAudioZeroReturns or 0,
        pickupOwnerSkips=s.pickupOwnerSkips or 0, pickupNoCueSkips=s.pickupNoCueSkips or 0,
        pickupWithoutCachedOverlap=s.pickupWithoutCachedOverlap or 0,
        stopError=s.stopError, cleanupSkippedWorld=s.cleanupSkippedWorld == true}
end
function M.stop(reason)
    local s = session or cleanup
    generation = generation + 1
    session = nil
    if not s then return true end
    s.active, s.getContext, cleanup = false, nil, s
    local ok, err = pcall(cleanupOwned, s)
    s.stopError = not ok and tostring(err) or nil
    last = summary(s)
    if ok then cleanup = nil end
    log("STOP reason=" .. tostring(reason) .. " destroyed=" .. (s.destroyed or 0) .. " cleanup=" .. tostring(ok))
    return ok, s.stopError
end
local function fail(reason, epoch)
    local s = session
    if not s or s.epoch ~= epoch then return end
    s.failed, s.error = true, tostring(reason)
    log("FAILED " .. s.error)
    M.stop("orb failure")
end
local function hasNativePickupListener(gs, engineValid)
    -- Read-only inventory; leave every existing listener untouched.
    local entries = gs.OnPowerUpPickedUp:GetBindings()
    assert(entries == nil or type(entries) == "table", "Native pickup delegate inventory unavailable")
    local count, found = 0, false
    for index, binding in pairs(entries or {}) do
        assert(type(index) == "number" and index >= 1 and index == math.floor(index)
            and type(binding) == "table", "Malformed native pickup delegate inventory")
        count = count + 1
        assert(count <= 64, "Unexpected native pickup listener count")
        local object, name = binding.Object, binding.FunctionName
        if type(name) ~= "string" then name = name:ToString() end
        assert(type(name) == "string" and name ~= "", "Malformed native pickup callback name")
        if engineValid(object) and same(object, gs) and name == "PlayPowerUpPickedUpAudio" then found = true end
    end
    return found
end
local function pickupPost(contextValue, creditedValue, audioValue)
    local s = session
    if not s or not s.active or s.pickupBusy then return end
    local epoch = s.epoch
    s.pickupHookEntries = (s.pickupHookEntries or 0) + 1
    if s.pickupAudioDisabled then
        s.pickupAudioDisabledSkips = (s.pickupAudioDisabledSkips or 0) + 1
        return
    end
    s.pickupBusy = true
    local ok, err = pcall(function()
        local engineValid = nativeValidity()
        local owner = unwrap(contextValue)
        if not engineValid(owner) or not matches(owner, s.gameState, s.gameStateName) then return end
        local _, pc, gm, gs = current(s, engineValid)
        if nativePools(s, gm) then s.nativeManaged = true M.stop("native orb pool became available") return end
        local ps, cue = unwrap(creditedValue), unwrap(audioValue)
        local psClass = StaticFindObject("/Script/Prometheus.PMPlayerState")
        if not inWorld(ps, s, engineValid) or not engineValid(psClass) or not ps:IsA(psClass)
            or not ps:HasAuthority() then return end
        local count, member = integer(gs.PlayerArray:GetArrayNum(), 0, 8, "pickup roster size"), false
        for index = 1, count do
            local candidate = unwrap(gs.PlayerArray[index])
            if engineValid(candidate) and same(candidate, ps) then member = true break end
        end
        if not member then return end
        local pawn, characterClass = ps:GetPawn(), StaticFindObject("/Script/Prometheus.PMCharacter")
        if not inWorld(pawn, s, engineValid) or not engineValid(characterClass) or not pawn:IsA(characterClass)
            or not pawn:HasAuthority() or not same(pawn.PlayerState, ps) then return end
        local controller = pawn:GetController()
        if not inWorld(controller, s, engineValid) or not controller:HasAuthority()
            or not same(controller.PlayerState, ps) or not same(controller:K2_GetPawn(), pawn) then return end
        if same(ps, pc.PlayerState) then
            if not same(controller, pc) or not pawn:IsLocallyControlled() then return end
        else
            local aiClass = StaticFindObject("/Script/Prometheus.PMAIController")
            if not engineValid(aiClass) or not controller:IsA(aiClass) or not ps:IsABot()
                or ps:IsLocalPlayer() or not pawn:IsBotControlled() then return end
        end
        s.pickupEvents = (s.pickupEvents or 0) + 1
        if not engineValid(cue) then s.pickupNoCueSkips = (s.pickupNoCueSkips or 0) + 1 return end
        local audioClass = StaticFindObject("/Script/AkAudio.AkAudioEvent")
        assert(engineValid(audioClass) and cue:IsA(audioClass), "Native pickup cue is not AkAudioEvent")
        local owned, overlap = false, false
        for _, slot in ipairs(s.slots) do
            local actor = ownedActor(s, slot, engineValid)
            if actor and path(actor:GetClass()) == GREEN_CLASS and same(actor.PickUpAudio, cue) then
                owned = true
                if actor:IsOverlappingActor(pawn) then overlap = true end
            end
        end
        if not owned then s.pickupOwnerSkips = (s.pickupOwnerSkips or 0) + 1 return end
        -- Native pickup also expands recipients through component overlap
        -- queries. Cached actor overlap is diagnostic, not a reward decision.
        if not overlap then s.pickupWithoutCachedOverlap = (s.pickupWithoutCachedOverlap or 0) + 1 end
        if hasNativePickupListener(gs, engineValid) then
            s.pickupNativeListenerSkips = (s.pickupNativeListenerSkips or 0) + 1
            return
        end
        local audio, atLocation = StaticFindObject(AUDIO_LIBRARY), StaticFindObject(AUDIO_LOCATION)
        assert(engineValid(audio) and path(audio) == AUDIO_LIBRARY
            and engineValid(atLocation) and class(atLocation) == "Function" and path(atLocation) == AUDIO_LOCATION,
            "Authored pickup audio library unavailable")
        -- Tutorial derives from native PMGameStateTutorial, not GameState_Game:
        -- its instance has no PlayPowerUpPickedUpAudio method. Invoke the
        -- original handler's static audio leaf on its own library CDO, with
        -- the actual cue, credited pawn/location and current GS world context.
        -- No reward, multicast or BeginPlay is replayed.
        -- See docs/learnings/local-practice-authority-missing-bootstrap.md.
        local cueName, position = cue:GetFullName(), pawn:K2_GetActorLocation()
        assert(finite(position.X) and finite(position.Y) and finite(position.Z), "Invalid pickup audio position")
        s.pickupAudioAttempts = (s.pickupAudioAttempts or 0) + 1
        local playingId = atLocation(audio, cue, position, pawn, gs)
        if session ~= s or not s.active then return end
        s.pickupAudioReturns = (s.pickupAudioReturns or 0) + 1
        s.pickupAudioLastPlayingId = integer(playingId, -2147483648, 2147483647, "pickup playing ID")
        if playingId == 0 then s.pickupAudioZeroReturns = (s.pickupAudioZeroReturns or 0) + 1 end
        log("PICKUP audio epoch=" .. epoch .. " returned=" .. s.pickupAudioReturns .. " cue=" .. cueName
            .. " playing_id=" .. playingId .. " cached_overlap=" .. tostring(overlap) .. " native_listener=false")
    end)
    s.pickupBusy = false
    if not ok and session == s and s.active then
        -- Do not retry an uncertain cosmetic call in this session. Spawning,
        -- enable timing and native pickup rewards continue independently.
        s.pickupAudioDisabled, s.pickupAudioError = true, tostring(err)
        log("PICKUP audio_disabled epoch=" .. epoch .. " error=" .. s.pickupAudioError .. "; orb pool remains active")
    end
end
local function ensurePickupHook(engineValid)
    local fn = StaticFindObject(PICKUP_HOOK)
    assert(engineValid(fn) and class(fn) == "Function" and path(fn) == PICKUP_HOOK,
        "Native pickup notification unavailable")
    if pickupHookReady then
        -- Unlike the BP enabled hook, pinned native hooks retain a UFunction
        -- pointer. The native /Script function must remain the same object.
        assert(fn:GetAddress() == pickupHookAddress, "Native pickup function identity changed")
        return
    end
    assert(not pickupHookAttempted, "Prior pickup hook registration failed; fresh process required")
    pickupHookAttempted = true
    -- Pinned RegisterHook native signature: callback two is PRE, three POST.
    -- POST arguments remain on the native stack; consume them synchronously.
    RegisterHook(PICKUP_HOOK, function() end, pickupPost)
    pickupHookAddress, pickupHookReady = fn:GetAddress(), true
end
local function visualComponent(actor, field, expectedClass, engineValid)
    local component, componentClass = actor[field], StaticFindObject("/Script/Engine." .. expectedClass)
    assert(engineValid(component) and engineValid(componentClass) and component:IsA(componentClass)
        and same(component:GetOwner(), actor), "Owned orb visual component unavailable: " .. field)
    return component
end
local function visualAdmission(s, slot, engineValid)
    local _, _, gm = current(s, engineValid)
    if nativePools(s, gm) then
        s.nativeManaged = true
        M.stop("native orb pool became available")
        return nil
    end
    local actor = ownedActor(s, slot, engineValid)
    if not actor then return nil end
    -- The material color and timelines below are from this exact shipped class.
    assert(path(actor:GetClass()) == GREEN_CLASS, "Unreviewed orb cosmetic class")
    return actor
end
local function startScaleVisual(epoch, index, address, name)
    local s = session
    if not s or not s.active or s.epoch ~= epoch then return end
    local slot = s.slots[index]
    if not slot or slot.actor ~= address or slot.actorName ~= name then return end
    slot.enableQueued = false
    if not slot.visualPrepared or not slot.enableObserved or slot.scaleStarted then return end
    local ok, err = pcall(function()
        local engineValid = nativeValidity()
        local actor = visualAdmission(s, slot, engineValid)
        if not actor then return end
        local mesh = visualComponent(actor, "PowerUpMesh", "StaticMeshComponent", engineValid)
        local timeline = visualComponent(actor, "ScaleTimeline", "TimelineComponent", engineValid)
        assert(mesh.bHiddenInGame == false, "Orb enable body has not revealed its mesh")
        -- Latch before native timeline playback, whose update calls stay in BP.
        slot.scaleStarted = true
        s.scaleAttempts = (s.scaleAttempts or 0) + 1
        timeline:PlayFromStart()
        if session ~= s or not s.active then return end
        if not engineValid(actor) or actor:IsActorBeingDestroyed() then return end
        assert(engineValid(timeline) and timeline:IsPlaying(), "Native orb rise timeline did not start")
        s.scaleStarted = (s.scaleStarted or 0) + 1
        log("VISUAL enabled epoch=" .. epoch .. " actor=" .. address .. " rise_native=true")
    end)
    if not ok then fail(err, epoch) end
end
local function enabledPost(contextValue)
    local s = session
    if not s or not s.active then return end
    local epoch = s.epoch
    s.enableHookEntries = (s.enableHookEntries or 0) + 1
    local ok, err = pcall(function()
        -- Exact BP OnEnabled has only its calling context. UE4SS registers BP
        -- callbacks as POST; neither the native event nor its body is replayed.
        local unwrapped, actor = pcall(function() return contextValue:get() end)
        if not unwrapped then actor = contextValue end
        local engineValid = nativeValidity()
        if not engineValid(actor) or actor:IsActorBeingDestroyed() then return end
        local address, name = actor:GetAddress(), actor:GetFullName()
        for index, slot in ipairs(s.slots) do
            if slot.actor == address and slot.actorName == name then
                if not visualAdmission(s, slot, engineValid) then return end
                s.enableEvents = (s.enableEvents or 0) + 1
                if slot.enableObserved then
                    s.duplicateEnableEvents = (s.duplicateEnableEvents or 0) + 1
                    return
                end
                slot.enableObserved = true
                if not slot.visualPrepared then s.earlyEnableEvents = (s.earlyEnableEvents or 0) + 1 end
                slot.enableQueued = true
                -- Only primitives survive the callback. A zero-delay enable
                -- can arrive inside FinishSpawning, before the setup below.
                visualQueue[index] = {epoch=epoch, index=index, address=address, name=name}
                return
            end
        end
    end)
    if not ok then fail(err, epoch) end
end
local function ensureVisualHook(engineValid)
    local fn = StaticFindObject(ENABLED_HOOK)
    assert(engineValid(fn) and class(fn) == "Function" and path(fn) == ENABLED_HOOK,
        "Native orb enabled event unavailable")
    if enabledHookReady then
        -- Pinned LuaMod.cpp matches BP hooks by the full outer-chain FNames,
        -- not a UFunction pointer. Package reload is safe for this registration;
        -- registering again would append a duplicate callback to the same name.
        if fn:GetAddress() ~= enabledHookAddress then
            enabledFunctionReloads = enabledFunctionReloads + 1
            enabledHookAddress = fn:GetAddress()
            log("HOOK native enabled function reloaded; existing name registration retained count=" .. enabledFunctionReloads)
        end
        return
    end
    assert(not enabledHookAttempted, "Prior orb enabled hook registration failed; fresh process required")
    enabledHookAttempted = true
    RegisterHook(ENABLED_HOOK, enabledPost)
    enabledHookAddress, enabledHookReady = fn:GetAddress(), true
end
local function prepareVisuals(s, slot, actor, engineValid)
    assert(not slot.visualPrepared, "Owned orb cosmetic setup was already applied")
    if not visualAdmission(s, slot, engineValid) then return false end
    local pad = visualComponent(actor, "SM_PowerUp_Spawner", "StaticMeshComponent", engineValid)
    local plane = visualComponent(actor, "TimePlane", "StaticMeshComponent", engineValid)
    local growth = visualComponent(actor, "Spawner_IncreaseScale", "TimelineComponent", engineValid)
    local timer = visualComponent(actor, "Timer", "TimelineComponent", engineValid)
    visualComponent(actor, "PowerUpMesh", "StaticMeshComponent", engineValid)
    visualComponent(actor, "ScaleTimeline", "TimelineComponent", engineValid)
    local source = StaticFindObject(SPAWNER_MATERIAL)
    if not engineValid(source) then
        local registry = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers")
        assert(engineValid(registry), "Native orb material registry unavailable")
        local package, assetName = SPAWNER_MATERIAL:match("^(.+)%.([^%.]+)$")
        source = registry:GetAsset({PackageName=H.FindOrAddFName(package), AssetName=H.FindOrAddFName(assetName)})
    end
    if session ~= s or not s.active then return false end
    if not engineValid(actor) or actor:IsActorBeingDestroyed() then return true end
    assert(engineValid(pad) and engineValid(plane), "Owned orb changed during material load")
    assert(engineValid(source) and class(source) == "MaterialInstanceConstant" and path(source) == SPAWNER_MATERIAL,
        "Native orb platform material unavailable")
    -- Shipped PowerUp_Green.SetTimerColorByOrbType supplies this exact color.
    -- Its parent returns on Authority, so restore only the skipped material
    -- setup; native TimelineComponent owns every animated update afterward.
    -- See docs/learnings/local-practice-authority-missing-bootstrap.md.
    local color = {R=0.0,G=1.0,B=0.02317100018262863,A=1.0}
    plane:SetVectorParameterValueOnMaterials(H.FindOrAddFName("Color Max"), {X=color.R,Y=color.G,Z=color.B})
    local planeMaterial = plane:GetMaterial(0)
    assert(engineValid(planeMaterial) and class(planeMaterial) == "MaterialInstanceDynamic"
        and same(planeMaterial:GetOuter(), plane), "Orb timer material unavailable")
    local planeColor = planeMaterial:K2_GetVectorParameterValue(H.FindOrAddFName("Color Max"))
    for _, channel in ipairs({"R", "G", "B"}) do
        assert(finite(planeColor[channel]) and math.abs(planeColor[channel] - color[channel]) < 0.00001,
            "Orb timer color readback failed")
    end
    local material = pad:CreateDynamicMaterialInstance(0, source, H.FindOrAddFName("None"))
    assert(engineValid(material) and class(material) == "MaterialInstanceDynamic" and same(material:GetOuter(), pad),
        "Owned orb platform material creation failed")
    actor.SpawnMaterial = material
    pad:SetMaterial(0, material)
    local function setColor(parameter, value)
        local key = H.FindOrAddFName(parameter)
        material:SetVectorParameterValue(key, value)
        local actual = material:K2_GetVectorParameterValue(key)
        for _, channel in ipairs({"R", "G", "B", "A"}) do
            assert(finite(actual[channel]) and math.abs(actual[channel] - value[channel]) < 0.00001,
                "Orb material color readback failed: " .. parameter)
        end
    end
    setColor("ColorSet_Secondary_Accent_2", color)
    for _, parameter in ipairs({"ColorSet_Emissive_Opacity", "RotationSpeed"}) do
        local key = H.FindOrAddFName(parameter)
        material:SetScalarParameterValue(key, 0.0)
        assert(material:K2_GetScalarParameterValue(key) == 0.0, "Orb material scalar readback failed: " .. parameter)
    end
    setColor("ColorSet_Emissive_Default", color)
    setColor("ColorSet_Emissive_Default_Falloff", {R=color.R*color.R,G=color.G*color.G,B=color.B*color.B,A=color.A*color.A})
    assert(same(actor.SpawnMaterial, material) and same(pad:GetMaterial(0), material), "Orb material attachment readback failed")
    pad:SetHiddenInGame(false, false)
    growth:PlayFromStart()
    if session ~= s or not s.active then return false end
    if not engineValid(actor) or actor:IsActorBeingDestroyed() then return true end
    assert(engineValid(timer), "Owned orb changed during platform playback")
    timer:PlayFromStart()
    if session ~= s or not s.active then return false end
    if not engineValid(actor) or actor:IsActorBeingDestroyed() then return true end
    assert(engineValid(pad) and pad.bHiddenInGame == false
        and growth:IsPlaying() and timer:IsPlaying(), "Native orb platform timelines did not start")
    slot.visualPrepared = true
    s.visualPrepared = (s.visualPrepared or 0) + 1
    log("VISUAL prepared epoch=" .. s.epoch .. " actor=" .. slot.actor .. " material=true platform_native=true")
    if slot.enableObserved then
        for index, candidate in ipairs(s.slots) do
            if candidate == slot then startScaleVisual(s.epoch, index, slot.actor, slot.actorName) break end
        end
    end
    return session == s and s.active
end
local function visualSnapshot(s, engineValid)
    local report = {visiblePlatforms=0, raisedMeshes=0, enabledMeshes=0, visibleTimers=0,
        playingRiseTimelines=0, pendingEnableVisuals=0}
    for _, slot in ipairs(s.slots) do
        local actor = ownedActor(s, slot, engineValid)
        if actor then
            local pad = visualComponent(actor, "SM_PowerUp_Spawner", "StaticMeshComponent", engineValid)
            local mesh = visualComponent(actor, "PowerUpMesh", "StaticMeshComponent", engineValid)
            local plane = visualComponent(actor, "TimePlane", "StaticMeshComponent", engineValid)
            local rise = visualComponent(actor, "ScaleTimeline", "TimelineComponent", engineValid)
            local padScale, meshScale, meshLocation = pad.RelativeScale3D, mesh.RelativeScale3D, mesh.RelativeLocation
            if pad.bHiddenInGame == false and padScale.X > 0 and padScale.Y > 0 and padScale.Z > 0 then
                report.visiblePlatforms = report.visiblePlatforms + 1
            end
            if mesh.bHiddenInGame == false then report.enabledMeshes = report.enabledMeshes + 1 end
            if mesh.bHiddenInGame == false and math.abs(meshLocation.Z) < 0.001
                and math.abs(meshScale.X - 0.3) < 0.001 and math.abs(meshScale.Y - 0.3) < 0.001
                and math.abs(meshScale.Z - 0.3) < 0.001 then report.raisedMeshes = report.raisedMeshes + 1 end
            if plane.bHiddenInGame == false then report.visibleTimers = report.visibleTimers + 1 end
            if rise:IsPlaying() then report.playingRiseTimelines = report.playingRiseTimelines + 1 end
            if slot.enableObserved and not slot.scaleStarted then report.pendingEnableVisuals = report.pendingEnableVisuals + 1 end
        end
    end
    return report
end
local function discardCancelledSpawn(s, slot, actor, engineValid)
    if session == s and s.active then return false end
    -- A synchronous native callback may cancel before the deferred actor was
    -- reserved. Dispose of this exact actor while its original world is current.
    -- If travel already completed, its old world owns disposal instead.
    local hasWorld, world = pcall(viewportWorld, engineValid)
    if hasWorld and matches(world, s.world, s.worldName) then
        if engineValid(actor) and not actor:IsActorBeingDestroyed() then
            assert(matches(actor, slot.actor, slot.actorName) and inWorld(actor, s, engineValid)
                and matches(actor:GetOwner(), s.gameMode, s.gameModeName)
                and path(actor:GetClass()) == slot.actorClass, "Cancelled partial orb ownership mismatch")
            actor:K2_DestroyActor()
            assert(not engineValid(actor) or actor:IsActorBeingDestroyed(), "Cancelled partial orb destruction did not start")
        end
    else
        log("epoch=" .. s.epoch .. " cancelled partial orb: native old-world disposal")
    end
    slot.actor, slot.actorName, slot.actorPath, slot.actorClass = nil, nil, nil, nil
    return true
end
local function spawnAt(s, slot, world, gm, selectedClass, engineValid)
    local source = StaticFindObject(slot.sourcePath)
    assert(matches(source, slot.source, slot.sourceName) and inWorld(source, s, engineValid)
        and matches(source:GetLevel(), s.level, s.levelName), "Recorded orb source changed")
    local position = source:K2_GetActorLocation()
    assert(position.X == slot.x and position.Y == slot.y and position.Z == slot.z, "Recorded orb source moved")
    local transform = {Translation={X=slot.x,Y=slot.y,Z=slot.z}, Rotation={X=0.0,Y=0.0,Z=0.0,W=1.0}, Scale3D={X=1.0,Y=1.0,Z=1.0}}
    local gameplay = H.GetGameplayStatics()
    s.attempts = (s.attempts or 0) + 1
    local actor = gameplay:BeginDeferredActorSpawnFromClass(world, selectedClass, transform, 1, gm)
    assert(engineValid(actor), "Native orb deferred spawn failed")
    -- Reserve immediately, including partial spawns, so failure cleanup owns it.
    slot.actor, slot.actorName, slot.actorPath, slot.actorClass = actor:GetAddress(), actor:GetFullName(), path(actor), path(selectedClass)
    slot.visualPrepared, slot.enableObserved, slot.enableQueued, slot.scaleStarted = false, false, false, false
    if discardCancelledSpawn(s, slot, actor, engineValid) then return false end
    assert(inWorld(actor, s, engineValid) and same(actor:GetOwner(), gm) and actor:HasAuthority(), "Deferred orb ownership mismatch")
    actor.TimeToEnable = s.settings.enable
    assert(finite(actor.TimeToEnable) and math.abs(actor.TimeToEnable - s.settings.enable) <= 0.00001, "Native orb enable-delay readback failed")
    local finished = gameplay:FinishSpawningActor(actor, transform)
    if discardCancelledSpawn(s, slot, actor, engineValid) then return false end
    assert(matches(finished, slot.actor, slot.actorName), "Native orb FinishSpawning returned another actor")
    -- With zero enable delay, a player already on the pad can pick up the
    -- actor during FinishSpawning's native overlap updates.
    if not engineValid(finished) or finished:IsActorBeingDestroyed() then
        s.spawned, s.retired = (s.spawned or 0) + 1, (s.retired or 0) + 1
        slot.actor, slot.actorName, slot.actorPath, slot.actorClass = nil, nil, nil, nil
        return false
    end
    assert(inWorld(finished, s, engineValid), "Native orb FinishSpawning changed world")
    if not prepareVisuals(s, slot, finished, engineValid) then return false end
    -- Native pickup can also finish while the cosmetic timelines are started.
    -- It is successful native retirement, not a cosmetic setup failure.
    if not engineValid(finished) or finished:IsActorBeingDestroyed() then
        s.spawned, s.retired = (s.spawned or 0) + 1, (s.retired or 0) + 1
        slot.actor, slot.actorName, slot.actorPath, slot.actorClass = nil, nil, nil, nil
        return false
    end
    s.spawned = (s.spawned or 0) + 1
    return true
end
local function pulse(epoch)
    if not session or session.epoch ~= epoch or not session.active then return end
    local ok, err = pcall(function()
        local s, engineValid = session, nativeValidity()
        local world, _, gm, gs = current(s, engineValid)
        if nativePools(s, gm) then s.nativeManaged = true M.stop("native orb pool became available") return end
        terrainLevel(s, world, gs, engineValid)
        local observed = settings(gm)
        for key, value in pairs(s.settings) do assert(observed[key] == value, "Native orb settings changed: " .. key) end
        for i, field in ipairs({"PowerUpSpawnTag", "GoaliePowerUpSpawnTag", "TeamOnePowerUpTag", "TeamTwoPowerUpTag"}) do
            assert(nativeString(gm[field]) == s.tags[i], "Native orb tag changed")
        end
        local time = H.GetGameplayStatics():GetTimeSeconds(world)
        assert(finite(time), "Native orb game clock unavailable")
        if H.GetGameplayStatics():IsGamePaused(world) or time + 0.001 < s.nextDue then
            return
        end
        local selectedClass = orbClass(s, gs, engineValid)
        recount(s, engineValid)
        local mathLibrary = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
        assert(engineValid(mathLibrary), "Native random-source library unavailable")
        local function attempt(team, goalie)
            if session ~= s or not s.active or s.epoch ~= epoch then return end
            if goalie and s.settings.goalieCap > 0 and s.aliveByTeam[team + 1] >= s.settings.goalieCap then return end
            local free = {}
            for _, slot in ipairs(s.slots) do
                if slot.team == team and slot.goalie == goalie and not slot.actor then free[#free + 1] = slot end
            end
            if #free == 0 then return end
            local index = integer(mathLibrary:RandomIntegerInRange(1, #free), 1, #free, "random index")
            if spawnAt(s, free[index], world, gm, selectedClass, engineValid) then
                s.alive, s.aliveByTeam[team + 1] = s.alive + 1, s.aliveByTeam[team + 1] + 1
            end
        end
        for _ = 1, s.settings.normal do attempt(0, false) end
        for _ = 1, s.settings.goalie do attempt(1, true) attempt(2, true) end
        if session ~= s or not s.active or s.epoch ~= epoch then return end
        s.pulses, s.nextDue = (s.pulses or 0) + 1, time + s.settings.interval
        log("PULSE epoch=" .. epoch .. " count=" .. s.pulses .. " spawned=" .. (s.spawned or 0) .. " alive=" .. s.alive
            .. " teams=" .. table.concat(s.aliveByTeam, ","))
    end)
    if not ok then fail(err, epoch) end
end
local function visualTick()
    local s = session
    if not next(visualQueue) then return end
    if not s or not s.active then visualQueue = {} return end
    -- Swap before draining: an enable event during spawning must wait until
    -- FinishSpawning/setup has returned. Epoch/address checks reject stale work.
    local queued = visualQueue
    visualQueue = {}
    local ok, err = pcall(function()
        for _, item in pairs(queued) do
            if item.epoch == s.epoch then
                startScaleVisual(item.epoch, item.index, item.address, item.name)
            end
        end
    end)
    if not ok then fail(err, s.epoch) end
end
local function timerTick()
    local s = session
    if not s or not s.active then return end
    local ok, err = pcall(function()
        if session ~= s or not s.active then return end
        -- Waiting only reads the current world's clock. The due pulse still
        -- reacquires full session/role admission before touching the orb pool.
        local world = viewportWorld(nativeValidity())
        if session ~= s or not s.active then return end
        assert(matches(world, s.world, s.worldName), "Native orb timer world changed")
        local time = H.GetGameplayStatics():GetTimeSeconds(world)
        assert(finite(time), "Native orb game clock unavailable")
        if time + 0.001 >= s.nextDue then pulse(s.epoch) end
    end)
    if not ok then fail(err, s.epoch) end
end
function M.start(getContext)
    if session then return false, "Orb adapter already started" end
    if cleanup then return false, "Prior owned orb cleanup is still pending" end
    if type(getContext) ~= "function" then return false, "Orb context provider is required" end
    generation = generation + 1
    local s = {epoch=generation, getContext=getContext, active=false, slots={},
        helperPath=adapterContext and adapterContext.helperPath(PRESENTATION_HELPER) or PRESENTATION_HELPER}
    session = s
    local ok, err = pcall(function()
        assert(timerReady, "Native persistent game-thread timer unavailable")
        local engineValid = nativeValidity()
        local world, pc, gm, gs = getContext()
        assert(engineValid(world) and engineValid(pc) and engineValid(gm) and engineValid(gs), "Initial orb context unavailable")
        s.world, s.worldName, s.controller, s.controllerName = world:GetAddress(), world:GetFullName(), pc:GetAddress(), pc:GetFullName()
        s.gameMode, s.gameModeName, s.gameState, s.gameStateName = gm:GetAddress(), gm:GetFullName(), gs:GetAddress(), gs:GetFullName()
        current(s, engineValid)
        s.hostAdapter = adapterContext and adapterContext.validate(world, pc) == true or false
        if nativePools(s, gm) then
            s.nativeManaged, s.getContext = true, nil
            last, session = summary(s), nil
            log("START skipped: existing native orb pool owns lifecycle")
            return
        end
        s.settings = settings(gm)
        collectSources(s, world, gm, gs, engineValid)
        orbClass(s, gs, engineValid)
        assert(s.classPath == GREEN_CLASS, "Unreviewed orb cosmetic class")
        ensureVisualHook(engineValid)
        ensurePickupHook(engineValid)
        -- Refuse a parallel pool if native/external orb actors already exist.
        for _, actor in ipairs(FindAllOf("PMPowerUp") or {}) do
            assert(not inWorld(actor, s, engineValid), "Existing native orb actor without populated native pool")
        end
        local time = H.GetGameplayStatics():GetTimeSeconds(world)
        assert(finite(time), "Native orb game clock unavailable")
        s.nextDue, s.active = time + s.settings.initial, true
        log("START epoch=" .. s.epoch .. " sources=" .. table.concat(s.sourceCounts, ",")
            .. " initial=" .. s.settings.initial .. " interval=" .. s.settings.interval .. " enable=" .. s.settings.enable
            .. " normal_attempts=" .. s.settings.normal .. " goalie_attempts=" .. s.settings.goalie .. " class=" .. s.classPath)
    end)
    if not ok then fail(err, s.epoch) return false, tostring(err) end
    return true
end
function M.status()
    local s = session or cleanup
    if not s then
        local result = {}
        for key, value in pairs(last) do result[key] = value end
        return result
    end
    local result, visuals = summary(s), nil
    local ok, err = pcall(function()
        local engineValid = nativeValidity()
        if s.active then
            local _, _, gm = current(s, engineValid)
            nativePools(s, gm)
        end
        recount(s, engineValid)
        if s.active then visuals = visualSnapshot(s, engineValid) end
    end)
    if ok then
        result = summary(s)
        for key, value in pairs(visuals or {}) do result[key] = value end
    end
    result.nativeSnapshotValid, result.snapshotError = ok, not ok and tostring(err) or nil
    return result
end
-- Register at module load, outside action dispatch. Pinned UE4SS265115c0
-- moves ExecuteInGameThread callbacks onto its shared hook Lua stack before
-- locking it. Reusing native timers avoids that recurring async transfer.
if type(LoopInGameThreadWithDelay) == "function" then
    -- Drain visuals first so an enable emitted by pulse waits until the next
    -- game tick, keeping the previous next-tick cosmetic timing.
    LoopInGameThreadWithDelay(1, visualTick)
    LoopInGameThreadWithDelay(250, timerTick)
    timerReady = true
end
return M
