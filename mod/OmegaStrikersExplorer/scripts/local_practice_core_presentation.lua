-- Development-only core initialization and mode cosmetics. No work on require.
-- Synchronous game-thread API:
--   start(getContext) / refreshCurrentCore() -> ok, errorOrNil
--     Provider returns admitted world, PC, GM, GS, retaining primitive session
--     identities only. Call refresh after the native core bridge is configured.
--     An absent CurrentRock is an ordinary waiting state; never spawn a core.
--   stop(reason) -> ok, errorOrNil; call before native travel and core rebind.
--   onCoreEnded(address,name) -> ok,errorOrNil; admitted scalar EndPlay edge
--     stops only this core's owned loop while preserving initialization latches.
--   status() -> fresh primitive diagnostics; it performs no engine operations.
-- Stop disables the global mode observer before attempting owned-loop cleanup.
-- No Lua Tick/timer, FHitData, Niagara/component-result reads, role changes,
-- gameplay setters, BeginPlay replay or blanket audio stop.
--
-- Source: decoded Rock_Base.json (2026-09-08) ExecuteUbergraph operations15-26,
-- 183-190,228; HandleCosmeticRockModeChanges; installed native UHT/dump.
-- Before the authored phase visual, InitialMeshScale must capture the current
-- mesh scale: the spawn timeline eventually restores that field. The native
-- phase stays5; MatchPhaseChanged(0,5) invokes only its authored spawn cosmetics.
-- HandleCosmeticRockModeChanges has no Authority guard; mode5 includes a
-- one-shot animation/VFX, so never poll or replay it for an unchanged mode.
-- Native Authority mode setter141FA0500 updates CurrentRockMode, calls native
-- OnRep141F99430, then the exact BP OnRockModeChanged event. That event's own
-- Authority branch returns; its /Game POST observer calls the cosmetic helper.
--
-- Loop start uses the exact authored Lib_Audio.AkEventActor(event,core,core).
-- Runtime dump91665-69 verifies its three UObject parameters and int32 result;
-- its undecoded library internals still require runtime validation. Store only
-- a nonzero int32 result as the candidate playing ID. Zero/unknown/failed audio
-- dispatch is logged without failing other presentation work or retrying it.
-- Stop uses AkGameplayStatics.ExecuteActionOnPlayingID(Stop=0,id,0,Linear=4),
-- whose signature/enums are in the installed UHT. No stop cue is invented and
-- no component stop-on-destroy default is assumed. Counters prove dispatch,
-- never audibility, playback liveness or cleanup completion inside Wwise.
local H = require("UEHelpers")
-- The standalone install has no party context module. An installed context
-- only admits an explicitly registered, single-player listen-host entry.
local hasAdapterContext, adapterContext = pcall(require, "practice_adapter_context")
if not hasAdapterContext then adapterContext = nil end
local M = {}

local CORE = "/Game/Prometheus/Blueprints/Core/Rock_Base.Rock_Base_C"
local MODE_HOOK = CORE .. ":OnRockModeChanged"
local AUDIO_LIBRARY = "/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C"
local LOOP = "/Game/WwiseAudio/Events/sfx/sfx_ball/sfx_rock_loop_start.sfx_rock_loop_start"
local AK_LIBRARY = "/Script/AkAudio.Default__AkGameplayStatics"
local AK_STOP = "/Script/AkAudio.AkGameplayStatics:ExecuteActionOnPlayingID"
local session, cleanup, last = nil, nil, {}
local hookAttempted, hookReady, busy, epoch = false, false, false, 0
local failedWorld, failedController, lastInitialization = nil, nil, nil

local function log(message)
    local line = "[LocalPracticeCorePresentation " .. os.date("%H:%M:%S") .. "] " .. message .. "\n"
    print(line)
    local trace = io.open("F:/SteamLibrary/steamapps/common/OmegaStrikers/OmegaStrikers/Binaries/Win64/Mods/OmegaStrikersExplorer/local-practice.log", "a")
    if trace then trace:write(line) trace:close() end
end
local function valid(object) return object ~= nil and object:IsValid() end
local function class(object) return valid(object) and object:GetClass():GetFName():ToString() or "none" end
local function path(object) return valid(object) and object:GetFullName():match("^[^ ]+ (.+)$") or nil end
local function matches(object, address, name)
    return valid(object) and object:GetAddress() == address and object:GetFullName() == name
end
local function unwrap(value)
    if type(value) ~= "userdata" then return value end
    local ok, result = pcall(function() return value:get() end)
    return ok and result or value
end
local function finite(value)
    return type(value) == "number" and value == value and math.abs(value) < math.huge
end
local function nativeValidity()
    local fn = StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")
    local library = H.GetKismetSystemLibrary()
    assert(valid(fn) and class(fn) == "Function" and valid(library), "Native validity unavailable")
    assert(fn(library, library) == true and fn(library, nil) == false, "Native validity controls failed")
    return function(object) return valid(object) and fn(library, object) == true end
end
local function admitted(s, engineValid)
    local world, pc, gm, gs = s.getContext()
    assert(engineValid(world) and engineValid(pc) and engineValid(gm) and engineValid(gs), "Admitted presentation context unavailable")
    assert(matches(world, s.world, s.worldName) and matches(pc, s.controller, s.controllerName), "Admitted world/controller changed")
    local viewport = H.GetGameViewportClient()
    assert(engineValid(viewport) and matches(viewport:GetWorld(), s.world, s.worldName), "Current viewport world changed")
    assert(((world:GetFName():ToString() == "GameMapPractice" and not valid(world.NetDriver)
            and H.GetKismetSystemLibrary():IsStandalone(world))
            or (adapterContext and adapterContext.validate(world, pc) == true))
        and class(pc) == "PlayerController_Practice_C"
        and pc:HasAuthority() and pc:IsLocalController() and pc:IsInPracticeGameMode()
        and class(gm) == "GameMode_Practice_C" and gm:HasAuthority()
        and class(gs) == "GameState_Tutorial_C" and gs:HasAuthority() and gs.CurrentMatchPhase == 5,
        "Outside current standalone authoritative Practice")
    local gameplay = H.GetGameplayStatics()
    local nowPC, nowGM, nowGS = gameplay:GetPlayerController(world, 0), gameplay:GetGameMode(world), gameplay:GetGameState(world)
    assert(engineValid(nowPC) and matches(nowPC, s.controller, s.controllerName)
        and engineValid(nowGM) and nowGM:GetAddress() == gm:GetAddress()
        and engineValid(nowGS) and nowGS:GetAddress() == gs:GetAddress(), "Provider actors differ from native current actors")
    local ps = pc.PlayerState
    assert(engineValid(ps) and ps:HasAuthority() and ps:IsLocalPlayer(), "Local authority PlayerState unavailable")
    return world, pc, gm, gs
end
local function currentCore(s, gs, engineValid)
    local core = gs.CurrentRock
    if not engineValid(core) then return nil end
    assert(path(core:GetClass()) == CORE and core:HasAuthority() and not core:IsActorBeingDestroyed(), "Current core is not reviewed live authority Rock_Base")
    local level = core:GetLevel()
    assert(engineValid(level) and engineValid(level.OwningWorld)
        and matches(level.OwningWorld, s.world, s.worldName), "Current core belongs to another world")
    return core
end
local function rockMode(core)
    local mode = core.CurrentRockMode
    assert(finite(mode) and mode == math.floor(mode) and mode >= 0 and mode <= 6, "Unexpected native rock mode")
    return mode
end
local function summary(s)
    return {active=s.active == true, epoch=s.epoch or 0, waitingForCore=s.waiting == true,
        waitingForComponents=s.waitingComponents == true,
        core=s.core or 0, coreName=s.coreName or "none", initialized=s.initialized == true,
        initializationAttempted=s.initializationAttempted == true,
        initializations=s.initializations or 0, phaseCalls=s.phaseCalls or 0,
        modeCalls=s.modeCalls or 0, modeObservations=s.modeObservations or 0,
        modeSkips=s.modeSkips or 0, busySkips=s.busySkips or 0, lastMode=s.lastMode or -1,
        loopCalls=s.loopCalls or 0, loopStops=s.loopStops or 0, loopId=s.loopId or 0,
        loopAttempted=s.loopAttempted == true, audioError=s.audioError,
        stopError=s.stopError, error=s.error, failed=s.failed == true,
        cleanupSkippedWorld=s.cleanupSkippedWorld == true}
end
local function stopLoop(s)
    if not s.loopId or s.loopId == 0 then return true end
    local ok, err = pcall(function()
        local engineValid = nativeValidity()
        local viewport = H.GetGameViewportClient()
        assert(engineValid(viewport), "Viewport unavailable for owned loop Stop")
        local world = viewport:GetWorld()
        assert(engineValid(world), "Current world unavailable for owned loop Stop")
        if not matches(world, s.world, s.worldName) then
            s.cleanupSkippedWorld = true
            log("epoch=" .. s.epoch .. " owned_loop_stop_skipped=world_changed; engine cleanup unverified")
            s.loopId = nil
            return
        end
        local library, fn = StaticFindObject(AK_LIBRARY), StaticFindObject(AK_STOP)
        assert(engineValid(library) and valid(fn) and class(fn) == "Function", "Exact owned-playing-ID Stop unavailable")
        log("epoch=" .. s.epoch .. " before_owned_loop_stop id=" .. s.loopId)
        fn(library, 0, s.loopId, 0, 4)
        s.loopStops = s.loopStops + 1
        if lastInitialization and lastInitialization.world == s.world
            and lastInitialization.core == s.loopCore and lastInitialization.coreName == s.loopCoreName then
            lastInitialization.audioStopped = true
        end
        s.loopId = nil
        log("epoch=" .. s.epoch .. " owned_loop_stop_returned")
    end)
    s.stopError = not ok and tostring(err) or nil
    if not ok then log("epoch=" .. s.epoch .. " owned_loop_stop_error=" .. tostring(err)) end
    return ok, not ok and tostring(err) or nil
end
function M.stop(reason)
    local s = session or cleanup
    if not s then return true end
    session, cleanup = nil, nil
    s.active, s.getContext = false, nil
    local ok, err = stopLoop(s)
    if not ok then cleanup = s end -- only primitive IDs/state remain
    last = summary(s)
    log("epoch=" .. s.epoch .. " stopped=" .. tostring(ok) .. " reason=" .. tostring(reason or "requested"))
    return ok, err
end
function M.onCoreEnded(address, name)
    local s = session
    if not s or not s.active or s.core ~= address or s.coreName ~= name then return true end
    -- The bridge admitted this exact native EndPlay edge. Only scalar identity
    -- reaches here; a live CurrentRock lookup would reject a dying core.
    s.waiting, s.suspended, s.waitingComponents = true, true, false
    return stopLoop(s) -- retain uncertain attempts and any failed owned-ID Stop
end
local function fail(s, reason)
    s.failed, s.error = true, tostring(reason)
    failedWorld, failedController = s.world, s.controller
    M.stop("failure: " .. s.error)
end
local function startLoop(s, core, engineValid)
    if s.loopAttempted or s.loopId then return end
    s.loopAttempted = true -- uncertain calls are never replayed for this bind
    if lastInitialization and lastInitialization.world == s.world and lastInitialization.core == s.core
        and lastInitialization.coreName == s.coreName then
        lastInitialization.audioAttempted, lastInitialization.audioStopped = true, false
    end
    local ok, err = pcall(function()
        local library, event = StaticFindObject(AUDIO_LIBRARY), StaticFindObject(LOOP)
        assert(engineValid(library) and class(library) == "Lib_Audio_C", "Authored audio library unavailable")
        assert(engineValid(event) and class(event) == "AkAudioEvent" and path(event) == LOOP, "Exact authored core loop event unavailable")
        local fn = StaticFindObject("/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:AkEventActor")
        assert(valid(fn) and class(fn) == "Function", "Exact AkEventActor function unavailable")
        -- Core is the Actor and __WorldContext in the authored BeginPlay call.
        -- Do not replace it with the local pawn or invent an instigator.
        s.loopCalls = s.loopCalls + 1
        log("epoch=" .. s.epoch .. " before_authored_loop_start core=" .. s.coreName)
        local id = fn(library, event, core, core)
        if finite(id) and id == math.floor(id) and id >= -2147483648 and id <= 2147483647 and id ~= 0 then
            s.loopId, s.audioError = id, nil
            s.loopCore, s.loopCoreName = s.core, s.coreName
            log("epoch=" .. s.epoch .. " authored_loop_returned id=" .. id .. "; audibility unverified")
        else
            s.audioError = "Authored loop returned zero or unknown playing ID: " .. tostring(id)
            log("epoch=" .. s.epoch .. " " .. s.audioError .. "; continuing visual presentation")
        end
    end)
    if not ok then
        s.audioError = tostring(err)
        log("epoch=" .. s.epoch .. " loop_start_error=" .. s.audioError .. "; continuing visual presentation")
    end
end
local function applyMode(s, core, reason)
    local mode = rockMode(core)
    if s.lastMode == mode then s.modeSkips = s.modeSkips + 1 return end
    s.lastMode = mode -- one-shot Flip visuals must not replay after uncertainty
    if lastInitialization and lastInitialization.world == s.world and lastInitialization.core == s.core
        and lastInitialization.coreName == s.coreName then lastInitialization.lastMode = mode end
    s.modeCalls = s.modeCalls + 1
    log("epoch=" .. s.epoch .. " before_authored_mode mode=" .. mode .. " reason=" .. reason)
    core:HandleCosmeticRockModeChanges()
    log("epoch=" .. s.epoch .. " authored_mode_returned mode=" .. mode)
end
local function refresh(s)
    local engineValid = nativeValidity()
    local _, _, _, gs = admitted(s, engineValid)
    local core = currentCore(s, gs, engineValid)
    if not core then
        -- Preserve the most recent core's initialization latch across a brief
        -- native CurrentRock=null edge; stop only the owned loop.
        stopLoop(s)
        s.waiting, s.suspended, s.waitingComponents = true, true, false
        return
    end
    local same = matches(core, s.core, s.coreName)
    if not same then
        local stopped = stopLoop(s)
        -- A cleanup failure preserves its owned ID; visual work may continue,
        -- but another loop cannot start until that ID is successfully stopped.
        s.core, s.coreName = core:GetAddress(), core:GetFullName()
        s.initialized, s.initializationAttempted, s.lastMode = false, false, nil
        s.loopAttempted = not stopped
        -- A stop/start in the same native world/core may resume audio but must
        -- not replay an already-attempted spawn animation or Flip one-shot.
        if lastInitialization and lastInitialization.world == s.world and lastInitialization.worldName == s.worldName
            and lastInitialization.core == s.core and lastInitialization.coreName == s.coreName then
            s.initialized = lastInitialization.initialized
            s.initializationAttempted = lastInitialization.attempted
            s.lastMode = lastInitialization.lastMode
            s.loopAttempted = not stopped or (lastInitialization.audioAttempted == true and lastInitialization.audioStopped ~= true)
        end
    elseif s.suspended and not s.loopId and lastInitialization and lastInitialization.world == s.world
        and lastInitialization.core == s.core and lastInitialization.coreName == s.coreName
        and (lastInitialization.audioAttempted ~= true or lastInitialization.audioStopped == true) then
        -- Resume only a known owned ID whose explicit Stop returned. A prior
        -- zero/unknown result or exception remains latched across null/resume.
        -- A new core blocked only by an older core's cleanup has no attempted
        -- loop of its own and can start once that pending ID has been stopped.
        s.loopAttempted = false
    end
    s.waiting, s.suspended, s.waitingComponents = false, false, false
    local mesh, trail = core.Mesh, core.VFX_Energized
    if not engineValid(mesh) or not engineValid(trail) then
        assert(not s.initializationAttempted, "Initialized core lost required cosmetic components")
        s.waiting, s.waitingComponents = true, true
        return -- native startup is pending; no cosmetic dispatch or failure latch
    end
    assert(matches(mesh:GetOwner(), s.core, s.coreName) and matches(trail:GetOwner(), s.core, s.coreName),
        "Core cosmetic components have another owner")
    if s.initialized then
        startLoop(s, core, engineValid)
        applyMode(s, core, "refresh")
        return
    end
    if rockMode(core) == 4 then s.waiting = true return end -- scored core is retiring
    assert(not s.initializationAttempted, "Core initialization was already attempted; do not replay")
    local scale = mesh.RelativeScale3D
    local captured = {X=scale.X,Y=scale.Y,Z=scale.Z}
    for _, value in pairs(captured) do assert(finite(value) and value > 0, "Core initial mesh scale is not positive finite") end
    for _, method in ipairs({"SetFloatingTextReferences", "HandleCosmeticRockModeChanges", "MatchPhaseChanged"}) do
        local fn = StaticFindObject(CORE .. ":" .. method)
        assert(valid(fn) and class(fn) == "Function", "Authored core presentation method unavailable: " .. method)
    end
    s.initializationAttempted = true
    lastInitialization = {world=s.world, worldName=s.worldName, core=s.core, coreName=s.coreName,
        attempted=true, initialized=false}
    log("epoch=" .. s.epoch .. " before_core_init core=" .. s.coreName)
    core.InitialMeshScale = captured
    core.TimeAtPreviousSuperHit = -1.0
    core:SetFloatingTextReferences()
    startLoop(s, core, engineValid)
    applyMode(s, core, "initial")
    s.phaseCalls = s.phaseCalls + 1
    log("epoch=" .. s.epoch .. " before_authored_phase_visual old=0 new=5")
    core:MatchPhaseChanged(0, 5)
    s.initialized = true
    lastInitialization.initialized = true
    s.initializations = s.initializations + 1
    log("epoch=" .. s.epoch .. " core_init_returned; native phase unchanged, spawn presentation unverified")
end
local function modePost(contextValue, oldModeValue)
    local s = session
    if not s or not s.active then return end
    if busy then s.busySkips = s.busySkips + 1 return end
    busy = true
    local ok, err = pcall(function()
        local core = unwrap(contextValue)
        if not valid(core) or not matches(core, s.core, s.coreName) or not s.initialized then return end
        local engineValid = nativeValidity()
        local _, _, _, gs = admitted(s, engineValid)
        local nowCore = currentCore(s, gs, engineValid)
        if not nowCore or not matches(nowCore, s.core, s.coreName) then return end
        s.modeObservations = s.modeObservations + 1
        applyMode(s, nowCore, "native_mode_post")
    end)
    busy = false
    if not ok then fail(s, err) end
end
function M.refreshCurrentCore()
    local s = session
    if not s or not s.active then return false, "Core presentation is not started" end
    if busy then return false, "Core presentation callback is busy" end
    busy = true
    local ok, err = pcall(refresh, s)
    busy = false
    if not ok then fail(s, err) return false, tostring(err) end
    return true
end
function M.start(getContext)
    if busy or session then return false, "Core presentation is already active or busy" end
    local stopped, stopError = M.stop("before start")
    if not stopped then return false, stopError end
    local s
    local ok, err = pcall(function()
        assert(type(getContext) == "function", "Synchronous admitted-context provider required")
        local engineValid = nativeValidity()
        local world, pc = getContext()
        assert(engineValid(world) and engineValid(pc), "Initial presentation context unavailable")
        assert(world:GetAddress() ~= failedWorld or pc:GetAddress() ~= failedController,
            "Core presentation failed in this world/controller; return and re-enter before retry")
        epoch = epoch + 1
        s = {epoch=epoch, active=false, getContext=getContext, world=world:GetAddress(), worldName=world:GetFullName(),
            controller=pc:GetAddress(), controllerName=pc:GetFullName(), initializations=0, phaseCalls=0,
            modeCalls=0, modeObservations=0, modeSkips=0, busySkips=0, loopCalls=0, loopStops=0}
        session = s
        admitted(s, engineValid)
        if not hookReady then
            assert(not hookAttempted, "Mode observer registration failed earlier; restart required")
            local fn = StaticFindObject(MODE_HOOK)
            if not valid(fn) then
                local registry = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers")
                assert(engineValid(registry), "Asset registry unavailable for exact core class")
                local loaded = registry:GetAsset({PackageName=H.FindOrAddFName("/Game/Prometheus/Blueprints/Core/Rock_Base"),
                    AssetName=H.FindOrAddFName("Rock_Base_C")})
                assert(engineValid(loaded) and path(loaded) == CORE, "Exact core class load failed")
                fn = StaticFindObject(MODE_HOOK)
            end
            assert(valid(fn) and class(fn) == "Function", "Exact core mode event unavailable")
            hookAttempted = true
            RegisterHook(MODE_HOOK, modePost) -- exact /Game hook is POST
            hookReady = true
        end
        s.active = true
    end)
    if not ok then
        if s and session == s then fail(s, err) end
        return false, tostring(err)
    end
    return M.refreshCurrentCore()
end
function M.status()
    local result = session and summary(session) or {}
    if not session then for key, value in pairs(last) do result[key] = value end result.active = false end
    result.hookReady, result.cleanupPending = hookReady, cleanup ~= nil
    return result
end

return M
