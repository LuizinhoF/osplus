-- Free Practice coordinates local play and native parties.
-- Operational ownership: Lua owns admission, current-world epochs and file IPC.
-- BP owns host-local movement and ability HUD notification. Native game owns authority/replication.
-- Steam helper owns discovery, authenticated Steam connections and UDP packets.
-- No UObject wrapper is retained between callbacks. No gameplay packets in IPC.
-- Requires the separately cooked OSPlusDebugPartyPracticeBridge. UI bundles may
-- inject the UI and scoped presentation adapters. Native matchmaking owns queues.
local H = require("UEHelpers")
-- Legacy H1/U1 bundles omit presentation; the restoration bundle includes it.
local parityAvailable, parity = pcall(require, "party_practice_presentation")
local parityLoadProblem = not parityAvailable and tostring(parity) or nil
if not parityAvailable then parity=nil end
local networkAvailable, network = pcall(require, "party_practice_network")
if not networkAvailable then network=nil end -- Earlier private schemas remain usable.
local M = {}
local queueAvailable, queue = pcall(require, "party_practice_queue")
if not queueAvailable then queue=nil end -- Older private bundles have no queue UI.
local abilitySlotsAvailable, abilitySlots = pcall(require, "local_practice_ability_slots")
if not abilitySlotsAvailable then abilitySlots=nil end -- Added by schema eight.
local assetWarmupAvailable, assetWarmup = pcall(require, "local_practice_asset_warmup")
if not assetWarmupAvailable then assetWarmup=nil end -- Added by schema ten.
local controlsAvailable, controlsModule = pcall(require,"local_practice_controls")
if not controlsAvailable then controlsModule=nil end
local hotkeysAvailable, hotkeys = pcall(require,"practice_hotkeys")
if not hotkeysAvailable then hotkeys=nil end
local controls, controlsScope
local botRulesAvailable,botRulesFactory=pcall(require,"party_practice_bot_runtime")
if not botRulesAvailable then botRulesFactory=nil end
local botRules,botRulesScope
local savedSetup={}
savedSetup.available,savedSetup.factory=pcall(require,"party_practice_scenario_runtime")
if not savedSetup.available then savedSetup.factory=nil end
local botAbilityTriggerReady=false
local coreSpawnAvailable,coreSpawnFactory=pcall(require,"party_practice_core_spawn")
if not coreSpawnAvailable then coreSpawnFactory=nil end -- Added by schema thirteen.
local coreSpawn
local arenaServices={factories={},active={}}
for _,name in ipairs({"floor_presentation","obscura"})do
    local ok,factory=pcall(require,"party_practice_"..name)
    if ok then arenaServices.factories[name]=factory end
end
local MAP = "/Game/Prometheus/Maps/GameMap/GameMapPractice"
local PRACTICE_MODE = "/Game/Prometheus/Blueprints/Core/GameModes/GameMode_Practice.GameMode_Practice_C"
local ARENA_ROOT = "/Game/Prometheus/Maps/GameMap/"
local ARENAS = {GameMapPractice=true, GameMapAhtenCity=true, GameMapAtlasLab=true,
    GameMapDigitalWorld=true, GameMapMusicStage=true, GameMapNightMarket=true, GameMapOniVillage=true}
if controlsModule then
    for _,row in ipairs(require("game_content_catalog").readMaps()) do ARENAS[row.persistent_level]=true end
end
local BRIDGE = "/Game/Mods/OSPlusDebugPartyPracticeBridge/ModActor.ModActor_C"
local CHARACTER = "/Game/Prometheus/DataAssets/CharacterData/CD_FlexibleBrawler.CD_FlexibleBrawler"
local DATA = assert(os.getenv("LOCALAPPDATA"), "LOCALAPPDATA unavailable") .. "/OSPlus/PartyPractice"
local selections = {
    {"ChosenFormatData", "CurrentFormatData", "/Game/Prometheus/DataAssets/GameFormatData/GFD_Practice.GFD_Practice"},
    {"ChosenMapData", "CurrentMapData", "/Game/Prometheus/DataAssets/GameMapData/GMD_Practice.GMD_Practice"},
    {"ChosenOmegaModData", "CurrentOmegaModData", "/Game/Prometheus/DataAssets/OmegaModData/OMD_Empty.OMD_Empty"},
    {"ChosenTerrainData", "CurrentTerrainData", "/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/GTD_AhtenCity.GTD_AhtenCity"},
}
local state = {revision=os.time(), stage="home", port=0, requested=false, excluded="0"}
local entry, party, lastProblem, initialized, helperLaunched = nil, nil, nil, false, false
local expectedJoin, assignedTravel = false, false
local launcherCommand, stoppedAt, lastStatusAt, lastSession = nil, nil, nil, "0"
local cachedContext, contextUntil = nil, 0
local terminalLoggedRevision = nil
local practiceUI = nil
local progressFullMap, restoreMapPlayer, restoreMapBots, initializeGoalWalls, resetGoalWalls, ensureArenaAudio
local reportGoalState
local beginLoadingCover, loadingCoverShown, releaseLoadingCover, snapshotLoadingCover
local prepareLoadingHold, restoreLoadingHold
local progressLoadingPresentation
local restoreOniCoreCollision
local presentationPeers, presentationStatusAt
local lunaMovement = {}

local function log(message)
    local line = "[PartyPractice H1 " .. os.date("%H:%M:%S") .. "] " .. message .. "\n"
    print(line)
    local f = io.open(DATA .. "/practice.log", "a")
    if f then f:write(line) f:close() end
end
-- Only reflected /Script classes, functions and default objects may be
-- reused inside this synchronous reset. Dynamic actor paths always resolve
-- again, including the pause owner's controller, pawn and world.
function M.findStatic(key)
    local lookup=arenaServices.retryLookups
    if not lookup or key:sub(1,8)~="/Script/" then return StaticFindObject(key) end
    if not lookup[key] then lookup[key]=StaticFindObject(key) end
    return lookup[key]
end
local function valid(object)
    if object == nil or not object:IsValid() then return false end
    -- Retry crosses this boundary thousands of times. Reuse just the
    -- function and its CDO for the synchronous call. Pending-kill checks
    -- still run for every object, including immediately after native writes.
    local lookup=arenaServices.retryLookups
    if lookup then
        lookup.fn=lookup.fn or StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")
        lookup.library=lookup.library or H.GetKismetSystemLibrary()
        return lookup.fn(lookup.library,object)==true
    end
    return StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")(H.GetKismetSystemLibrary(), object) == true
end
local function class(object) return valid(object) and object:GetClass():GetFName():ToString() or "none" end
local function path(object) return valid(object) and object:GetFullName():match("^[^ ]+ (.+)$") or nil end
local function unwrap(value)
    if type(value) ~= "userdata" then return value end
    local ok, result = pcall(function() return value:get() end)
    return ok and result or value
end
local function field(value, key)
    if value == nil then return nil end
    local ok, result = pcall(function() return unwrap(value[key]) end)
    if ok then return result end
end
local function out(a, b, key)
    local result = field(a, key)
    if result == nil then result = field(b, key) end
    return result
end
local function text(value)
    if type(value) == "string" then return value end
    assert(value ~= nil, "Native string unavailable")
    return value:ToString()
end
local function identifier(value)
    local result = text(value)
    assert(#result > 0 and #result <= 128 and result ~= "None"
        and result:match("^[A-Za-z0-9_:%-]+$"), "Native identity is not an IPC-safe identifier")
    return result
end
local function context()
    local viewport = H.GetGameViewportClient()
    if not valid(viewport) then return end
    local world = viewport:GetWorld()
    if not valid(world) then return end
    return world, H.GetGameplayStatics():GetPlayerController(world, 0)
end
local function gi(world)
    local value = M.findStatic("/Script/Prometheus.Default__PMGameplayStatics"):GetPMGameInstance(world)
    assert(valid(value), "Current GameInstance unavailable")
    return value
end
local function serviceState(world, monitor)
    local services = M.findStatic("/Script/Prometheus.Default__PMServicesSubsystem")
    local model = services:GetMatchmakingModel(world)
    assert(valid(model) and valid(model.ServicesSubsystem)
        and valid(model.ServicesSubsystem.MatchmakingModel)
        and model.ServicesSubsystem.MatchmakingModel:GetAddress() == model:GetAddress(), "Matchmaking owner mismatch")
    local a, b = {}, {}
    model:GetCachedMatchmakingStatusV2(a, b)
    local status = out(a, b, "MatchmakingStatus")
    if field(status, "State") == nil then status = field(a, "State") ~= nil and a or b end
    local current = field(status, "State")
    assert(out(a, b, "WasCached") == true and type(current) == "number", "Successful matchmaking cache unavailable")
    local mode = current == 2 and field(field(status, "Queued"), "Queue") or nil
    if monitor then
        return current, services, mode, field(field(status,current == 1 and "Idle" or "Queued"),"Timestamp"), model
    end
    return current, services, mode
end
local function practiceQueueState(world)
    local value = serviceState(world)
    return value == 1 or queue ~= nil and value == 2
end
local function readParty(world, services)
    local model = services:GetGroupModel(world)
    assert(valid(model), "Current group model unavailable")
    local a, b = {}, {}
    model:GetCachedGroupStatusV2(a, b)
    local status = out(a, b, "GroupStatus") or (field(a, "IsInGroup") ~= nil and a or b)
    assert(out(a, b, "WasCached") == true and field(status, "IsInGroup") == true, "Native party cache unavailable")
    local group = field(field(status, "InGroup"), "Group")
    local players = field(group, "Players")
    assert(players ~= nil, "Native party roster unavailable")
    local count = type(players) == "table" and #players or players:GetArrayNum()
    assert(count >= 1 and count <= 3, "This test admits only the native party size")
    local subsystem = StaticFindObject("/Script/Engine.Default__SubsystemBlueprintLibrary")
        :GetGameInstanceSubsystem(world, StaticFindObject("/Script/Prometheus.PMIdentitySubsystem"))
    assert(valid(subsystem), "Current Steam identity subsystem unavailable")
    local c, d = {}, {}
    subsystem:GetAuthenticatedPlayerId(c, d)
    assert(out(c, d, "Valid") == true, "Authenticated local player unavailable")
    local current = {group=identifier(field(group, "GroupId")), leader=identifier(field(group, "GroupLeaderPlayerId")),
        player=identifier(out(c, d, "OutPlayerId")), steam=identifier(subsystem:GetSteamId()), members={}}
    assert(current.steam:match("^%d+$") and #current.steam == 17, "Local Steam identity unavailable")
    local seen, localMember, leaderMember = {}, false, false
    for i = 1, count do
        local id = identifier(field(unwrap(players[i]), "PlayerId"))
        assert(not seen[id], "Duplicate native party identity")
        seen[id] = true
        current.members[#current.members + 1] = id
        localMember, leaderMember = localMember or id == current.player, leaderMember or id == current.leader
    end
    assert(localMember and leaderMember, "Native party ownership mismatch")
    table.sort(current.members)
    current.key = table.concat({current.group, current.leader, current.player, current.steam, table.concat(current.members, ",")}, "|")
    return current
end
local function loadAsset(assetPath)
    local asset = StaticFindObject(assetPath)
    if not valid(asset) then
        local package, name = assetPath:match("^(.+)%.([^%.]+)$")
        asset = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({
            PackageName=H.FindOrAddFName(package), AssetName=H.FindOrAddFName(name)})
    end
    assert(valid(asset) and path(asset) == assetPath, "Required test asset unavailable")
    return asset
end
do
    local ok,factory=pcall(require,"party_practice_class_lifetime")
    if ok then arenaServices.classes=factory.new({current=context,valid=valid,loadClass=loadAsset,instance=gi,
        botClass=botRulesFactory and botRulesFactory.helperClassPath})end
end
local function stopArenaServices()
    local t=entry and entry.scenarioTiming and entry.scenarioTiming.retry
    if t then
        log(string.format("PERF action=retry samples=%d failed=%d mean_ms=%.2f max_ms=%.2f max_pass_ms=%.2f",
            t.count,t.failed,t.totalMs/t.count,t.maxMs,t.maxPassMs or t.maxMs))
        entry.scenarioTiming=nil
    end
    for _,service in pairs(arenaServices.active)do service:stop()end
    arenaServices.active={}
    if entry then entry.arenaServicesPrepared=nil end
end
-- Retain only our native loading task through the real GameInstance. Cross-tick
-- receipts contain scalar identities, never borrowed UObject wrappers.
local LOADING_TASK = "/Script/CommonLoadingScreen.LoadingProcessTask"
local LOADING_MANAGER = "/Script/CommonLoadingScreen.LoadingScreenManager"
local LOADING_HOLD_CVAR = "CommonLoadingScreen.HoldLoadingScreenAdditionalSecs"
local loadingCover, loadingCoverClearedSlot, loadingHold

local function loadingCoverIdentity(object, expectedPath, expectedAddress)
    return valid(object) and path(object) == expectedPath and object:GetAddress() == expectedAddress
end

local function loadingCoverReferenceAddress(value)
    value = unwrap(value)
    return value == nil and 0 or value:GetAddress()
end

local function currentLoadingCoverOwners(world)
    local instance = gi(world)
    local manager = StaticFindObject("/Script/Engine.Default__SubsystemBlueprintLibrary")
        :GetGameInstanceSubsystem(world, StaticFindObject(LOADING_MANAGER))
    assert(valid(instance) and valid(manager) and path(manager:GetClass()) == LOADING_MANAGER
        and valid(manager:GetOuter()) and manager:GetOuter():GetAddress() == instance:GetAddress(),
        "Native loading-screen manager ownership unavailable")
    return instance, manager
end

local function ownedLoadingCover(record, world)
    local instance, manager
    if world then instance, manager = currentLoadingCoverOwners(world)
    else instance, manager = StaticFindObject(record.giPath), StaticFindObject(record.managerPath) end
    assert(loadingCoverIdentity(instance, record.giPath, record.giAddress)
        and loadingCoverIdentity(manager, record.managerPath, record.managerAddress)
        and valid(manager:GetOuter()) and manager:GetOuter():GetAddress() == instance:GetAddress(),
        "Practice loading-screen owner changed")
    local task = StaticFindObject(record.taskPath)
    assert(loadingCoverIdentity(task, record.taskPath, record.taskAddress)
        and path(task:GetClass()) == LOADING_TASK and valid(task:GetOuter())
        and task:GetOuter():GetAddress() == manager:GetAddress(), "Practice loading token changed")
    return instance, manager, task
end

local function loadingCoverReferenceSlot(instance, taskAddress)
    local refs, found = instance.ReferencedObjects, nil
    local count = refs:GetArrayNum()
    assert(count >= 0 and count <= 32768, "Native GameInstance references are unbounded")
    for i=1,count do
        if loadingCoverReferenceAddress(refs[i]) == taskAddress then
            assert(not found, "Practice loading token has ambiguous retained references")
            found = i
        end
    end
    return found, count
end

beginLoadingCover = function(world, reason)
    assert(type(reason) == "string" and #reason > 0 and #reason <= 256 and not reason:find("%z"),
        "Practice loading reason is invalid")
    if loadingCover then
        local instance, _, task = ownedLoadingCover(loadingCover, world)
        assert(loadingCoverReferenceSlot(instance, loadingCover.taskAddress),
            "Practice loading token lost its strong reference")
        task:SetShowLoadingScreenReason(reason)
        loadingCover.reason = reason
        return false
    end
    local instance, manager = currentLoadingCoverOwners(world)
    local refs = instance.ReferencedObjects
    local count = refs:GetArrayNum()
    assert(count >= 0 and count < 32768, "Native GameInstance references are unbounded")
    local slot = count + 1
    local cleared = loadingCoverClearedSlot
    if cleared and cleared.giAddress == instance:GetAddress() and cleared.giPath == path(instance)
        and cleared.slot >= 1 and cleared.slot <= count
        and loadingCoverReferenceAddress(refs[cleared.slot]) == 0 then slot = cleared.slot end
    local before = {}
    for i=1,count do before[i] = loadingCoverReferenceAddress(refs[i]) end
    local cdo = StaticFindObject("/Script/CommonLoadingScreen.Default__LoadingProcessTask")
    assert(valid(cdo), "Native loading-process factory unavailable")
    local task = cdo:CreateLoadingScreenProcessTask(world, reason)
    assert(valid(task) and path(task:GetClass()) == LOADING_TASK and valid(task:GetOuter())
        and task:GetOuter():GetAddress() == manager:GetAddress(), "Native loading-process creation failed")
    -- Retain the primitive receipt before the append so a caller can release
    -- this exact task even if a subsequent retention/readback check fails.
    loadingCover = {giPath=path(instance), giAddress=instance:GetAddress(), managerPath=path(manager),
        managerAddress=manager:GetAddress(), taskPath=path(task), taskAddress=task:GetAddress(), reason=reason}
    refs[slot] = task
    local expected = slot > count and count+1 or count
    assert(refs:GetArrayNum() == expected and loadingCoverReferenceAddress(refs[slot]) == task:GetAddress(),
        "Native loading-process retention failed")
    for i=1,count do
        if i ~= slot then
            assert(loadingCoverReferenceAddress(refs[i]) == before[i],
                "Unrelated GameInstance reference changed during loading retention")
        end
    end
    loadingCoverClearedSlot = nil
    assert(loadingCoverReferenceSlot(instance, loadingCover.taskAddress) == slot,
        "Native loading-process retained slot is ambiguous")
    log("LOADING acquired reason=" .. reason)
    return true
end

loadingCoverShown = function(world)
    if not loadingCover then return false end
    local instance, manager = ownedLoadingCover(loadingCover, world)
    assert(loadingCoverReferenceSlot(instance, loadingCover.taskAddress),
        "Practice loading token lost its strong reference")
    local widget = unwrap(manager.LoadingScreenOdyWidget)
    -- Exact native Ody state: 0 NotShowing, 1 AnimatingIn, 2 Showing,
    -- 3 AnimatingOut. The manager itself waits for 2 before pending travel.
    -- It mounts the Slate widget directly, so IsInViewport is not this gate.
    if not valid(widget) or widget.DisplayState ~= 2 then
        loadingCover.shownFrame, loadingCover.shownWidget = nil, nil
        return false
    end
    local frame = H.GetKismetSystemLibrary():GetFrameCount()
    assert(type(frame) == "number" and frame >= 0, "Native loading frame counter unavailable")
    local identity = widget:GetAddress()
    if loadingCover.shownFrame == nil or loadingCover.shownWidget ~= identity then
        loadingCover.shownFrame, loadingCover.shownWidget = frame, identity
        return false
    end
    -- DisplayState can finish during the current Slate tick. A later engine
    -- frame gives the fully covered image a presentation opportunity first.
    return frame > loadingCover.shownFrame
end

releaseLoadingCover = function(reason)
    if not loadingCover then return false end
    local record = loadingCover
    local instance, _, task = ownedLoadingCover(record)
    -- Resolve the owned task from its stable GI/manager even during travel,
    -- and find its current slot rather than trusting an index across changes.
    loadingCoverReferenceSlot(instance, record.taskAddress)
    task:Unregister()
    instance = StaticFindObject(record.giPath)
    assert(loadingCoverIdentity(instance, record.giPath, record.giAddress),
        "Practice loading owner changed during release")
    local slot, count = loadingCoverReferenceSlot(instance, record.taskAddress)
    if slot then
        local refs = instance.ReferencedObjects
        refs[slot] = nil
        assert(refs:GetArrayNum() == count and loadingCoverReferenceAddress(refs[slot]) == 0,
            "Practice loading reference did not clear")
        loadingCoverClearedSlot = {giPath=record.giPath, giAddress=record.giAddress, slot=slot}
    else loadingCoverClearedSlot = nil end
    loadingCover = nil
    log("LOADING released reason=" .. tostring(reason))
    return true
end

snapshotLoadingCover = function(world)
    local result = {active=loadingCover ~= nil, display=-1, owner=false, retained=false, debugReason="unavailable"}
    local ok, failure = pcall(function()
        local instance, manager = currentLoadingCoverOwners(world)
        if loadingCover then
            ownedLoadingCover(loadingCover, world)
            result.owner = true
            result.retained = loadingCoverReferenceSlot(instance, loadingCover.taskAddress) ~= nil
            result.reason = loadingCover.reason
        end
        local widget = unwrap(manager.LoadingScreenOdyWidget)
        if valid(widget) then result.display = widget.DisplayState end
        local debugReason = manager:GetDebugReasonForShowingOrHidingLoadingScreen()
        result.debugReason = type(debugReason) == "string" and debugReason or debugReason:ToString()
        result.holdSeconds = H.GetKismetSystemLibrary():GetConsoleVariableFloatValue(LOADING_HOLD_CVAR)
    end)
    if not ok then result.error = tostring(failure) end
    return result
end

local function readLoadingHold()
    local value = H.GetKismetSystemLibrary():GetConsoleVariableFloatValue(LOADING_HOLD_CVAR)
    assert(type(value) == "number" and value == value and math.abs(value) < 1000000,
        "Native loading hold is not a finite bounded value")
    return value
end

local function writeLoadingHold(instance, value)
    local pc = H.GetGameplayStatics():GetPlayerController(instance, 0)
    assert(valid(pc), "Current local controller unavailable for loading hold")
    H.GetKismetSystemLibrary():ExecuteConsoleCommand(instance,
        LOADING_HOLD_CVAR .. " " .. string.format("%.9g", value), pc)
    assert(math.abs(readLoadingHold() - value) < 0.00001, "Native loading hold write did not apply")
end

prepareLoadingHold = function(world)
    assert(not loadingHold, "Previous Practice loading hold has not retired")
    local original = readLoadingHold()
    if original >= 1.0 then return false end
    local instance = gi(world)
    -- This native setting explicitly renders the covered world for texture
    -- streaming. Preserve a longer existing hold, otherwise use one second.
    -- Console writes restore the value, not its previous SetBy priority; see
    -- docs/engine/widgets.md, Practice transition cover.
    loadingHold = {giPath=path(instance), giAddress=instance:GetAddress(), original=original, applied=1.0}
    writeLoadingHold(instance, loadingHold.applied)
    log("LOADING covered warmup seconds=1 previous=" .. tostring(original))
    return true
end

restoreLoadingHold = function(reason)
    if not loadingHold then return false end
    local record = loadingHold
    if readLoadingHold() == record.applied then
        local instance = StaticFindObject(record.giPath)
        assert(loadingCoverIdentity(instance, record.giPath, record.giAddress),
            "Practice loading-hold owner changed")
        writeLoadingHold(instance, record.original)
        log("LOADING covered warmup restored=" .. tostring(record.original) .. " reason=" .. tostring(reason))
    else
        log("LOADING covered warmup changed externally; current value preserved")
    end
    loadingHold = nil
    return true
end

-- Only primitive cached text is used by the background heartbeat. It remains
-- valid for ten seconds after a game-thread observation, or until an explicitly
-- accepted entry's bounded loading deadline. No UObject access in that callback.
local function emitContext()
    if not cachedContext or os.time() > contextUntil then return false end
    local content = cachedContext:gsub("\nheartbeat=%d+\n", "\nheartbeat=" .. os.time() .. "\n", 1)
    local f = io.open(DATA .. "/context.txt", "w")
    if not f then return false end
    f:write(content) f:close()
    return true
end
local function writeContext()
    if not party then return end
    local lines = {"version=1", "revision=" .. state.revision, "heartbeat=" .. os.time(),
        "group_id=" .. party.group, "leader_player_id=" .. party.leader,
        "local_player_id=" .. party.player, "local_steam_id=" .. party.steam,
        "member_count=" .. #party.members, "request_host=" .. (state.requested and "1" or "0"),
        "host_port=" .. state.port, "stage=" .. state.stage, "exclude_session=" .. state.excluded}
    for i, id in ipairs(party.members) do lines[#lines + 1] = "member_" .. i .. "=" .. id end
    lines[#lines + 1] = "complete=1"
    cachedContext = table.concat(lines, "\n") .. "\n"
    contextUntil = os.time()+10
    if entry and entry.stage ~= "active" and state.stage ~= "stopped" and not assignedTravel then
        contextUntil = entry.deadline
    end
    -- The background callback is the sole context-file writer. New helpers wait
    -- for their explicit revision, so an older on-disk record cannot admit them.
    return true
end
local function readStatus()
    local f = io.open(DATA .. "/status.txt", "r")
    if not f then return end
    local content = f:read("*a") f:close()
    if #content > 8192 then return end
    local result = {}
    for key, value in content:gmatch("([a-z_0-9]+)=([^\r\n]*)") do result[key] = value end
    if result.version ~= "1" or tonumber(result.revision) ~= state.revision
        or not tonumber(result.heartbeat) or math.abs(os.time() - tonumber(result.heartbeat)) > 5 then return end
    return result
end
local function formatTransport(status)
    -- Fixed scalar allowlist only: never copy session, identities or context.
    local function scalar(value, numeric)
        if value == nil then return "unavailable" end
        if type(value) == "number" then value = string.format("%.0f", value) end
        if type(value) ~= "string" or #value > (numeric and 20 or 64)
            or not value:match(numeric and "^%-?%d+$" or "^[A-Za-z0-9_%-]+$") then return "invalid" end
        return value
    end
    local role = entry and entry.role or (party and (party.player == party.leader and "host" or "guest"))
    local parts = {"revision=" .. scalar(state.revision, true), "lua_stage=" .. scalar(state.stage),
        "entry_stage=" .. scalar(entry and entry.stage), "role=" .. scalar(role),
        "state=" .. scalar(status.state), "error=" .. scalar(status.error),
        "discovery_stage=" .. scalar(status.discovery_stage), "end_debug_kind=" .. scalar(status.end_debug_kind)}
    for _, key in ipairs({"last_connection_end_reason", "last_steam_result", "peer_count", "local_port",
        "search_count", "candidate_count", "packets_sent", "packets_received", "packets_dropped",
        "connections_rejected", "status_write_retries", "status_last_write_error",
        "relay", "auth", "relay_config", "any_relay", "connection_attempt_count", "incoming_connection_count",
        "accept_count", "connected_count", "callback_count", "connection_end_count", "last_callback_state",
        "last_connection_state", "last_connection_info_valid", "last_accept_result", "last_connection_flags",
        "network_identity_available", "network_identity_matches_user"}) do
        parts[#parts + 1] = key .. "=" .. scalar(status[key], true)
    end
    for _, key in ipairs({"member_metadata_unavailable", "member_metadata_oversized",
        "member_metadata_timeouts", "member_metadata_recovered"}) do
        parts[#parts + 1] = key .. "=" .. scalar(status[key], true)
    end
    parts[#parts + 1] = "last_member_metadata=" .. scalar(status.last_member_metadata)
    return table.concat(parts, " ")
end
local function logTerminalStatus(status)
    if not status or (status.state ~= "failed" and status.state ~= "stopped")
        or terminalLoggedRevision == state.revision then return end
    terminalLoggedRevision = state.revision
    -- Diagnostic failure must never delay cleanup or rearming.
    pcall(function() log("TRANSPORT terminal " .. formatTransport(status)) end)
end
local function prepareLauncher()
    if launcherCommand then return end
    -- The base mod and Free Practice have independent Lua states. Both can
    -- initialize the profile first, even before the sidecar has started.
    for _,dll in ipairs({[[.\Mods\OSPlus\sidecar\OSPlusLaunch.dll]],
                         [[.\ue4ss\Mods\OSPlus\sidecar\OSPlusLaunch.dll]]}) do
        local prepare = package.loadlib(dll, "Prepare")
        if prepare then
            assert(prepare(true), "Practice profile directory unavailable")
            local start = assert(package.loadlib(dll, "StartPractice"), "Incomplete OSPlus launcher")
            launcherCommand = function(revision)
                -- Never race the background context writer. The helper waits
                -- for the complete context matching this launch revision.
                local file = assert(io.open(DATA .. "/launch-revision.txt", "wb"),
                    "Cannot open Practice launch revision")
                local wrote = file:write(revision)
                local closed = file:close()
                assert(wrote and closed, "Cannot save Practice launch revision")
                return start(true)
            end
            return
        end
    end
    -- Only pre-existing standalone *developer* bundles can lack the base
    -- launcher. A damaged public package must not start a shell as fallback.
    assert(M.diagnostics == true, "OSPlus launcher missing. Reinstall the complete OSPlus package.")
    -- Omega Strikers and its Windows helper share the same Steam prefix.
    -- Match the OSPlus sidecar's environment check. Wine's wscript support
    -- varies, so keep the native helper, IPC files and Steam API in-prefix.
    local proton = os.getenv("STEAM_COMPAT_DATA_PATH") ~= nil
        or os.getenv("STEAM_COMPAT_CLIENT_INSTALL_PATH") ~= nil or os.getenv("WINEPREFIX") ~= nil
    for _, base in ipairs({"./Mods/OSPlusPartyPractice/", "./ue4ss/Mods/OSPlusPartyPractice/"}) do
        local f = io.open(base .. (proton and "native/party_practice_transport.exe" or "launch_hidden.vbs"), "rb")
        if f then
            f:close()
            if proton then
                -- UE4SS may also set its own directory as cwd. Resolve
                -- Win64 independently of which Mods directory we found.
                local bin = "%CD%"
                local game = io.open("./OmegaStrikers-Win64-Shipping.exe","rb")
                if not game and base=="./Mods/OSPlusPartyPractice/" then
                    game = io.open("../OmegaStrikers-Win64-Shipping.exe","rb")
                    bin = [[%CD%\..]]
                end
                assert(game, "Practice game directory unavailable")
                game:close()
                local dir = [[%LOCALAPPDATA%\OSPlus\PartyPractice]]
                local ok = os.execute('if not exist "'..dir..'" mkdir "'..dir..'"')
                assert(ok == true or ok == 0, "Practice profile directory unavailable")
                -- cmd expands %CD% before start changes directory. Use absolute
                -- paths for the transport's file checks, and run alongside
                -- steam_appid.txt. Only the numeric revision is appended later.
                local native = [[%CD%\]] .. base:sub(3):gsub("/", "\\") .. "native"
                launcherCommand = 'start "" /D "'..native..'" "'..native..[[\party_practice_transport.exe" --run]]
                    .. ' --dll "'..bin..[[\..\..\..\Engine\Binaries\ThirdParty\Steamworks\Steamv153\Win64\steam_api64.dll"]]
                    .. ' --game-exe "'..bin..[[\OmegaStrikers-Win64-Shipping.exe"]]
                    .. ' --context "'..dir..[[\context.txt" --status "]]..dir..[[\status.txt" --revision ]]
            else
                local script = 'wscript.exe "' .. base .. 'launch_hidden.vbs"'
                local ok = os.execute(script .. ' prepare')
                assert(ok == true or ok == 0, "Hidden transport launcher failed")
                launcherCommand = script .. ' run '
            end
            return
        end
    end
    error("Experimental transport launcher is missing")
end
local function launchHelper()
    if helperLaunched then return end
    prepareLauncher()
    assert(writeContext(), "Transport context could not be written")
    local revision = string.format("%.0f", state.revision)
    assert(#revision <= 15 and revision:match("^[1-9]%d*$"), "Invalid transport revision")
    local ok
    if type(launcherCommand) == "function" then
        ok = launcherCommand(revision)
    else
        assert(M.diagnostics == true, "Unexpected Practice launcher")
        ok = os.execute(launcherCommand .. revision)
    end
    assert(ok == true or ok == 0, "Practice transport launcher failed")
    helperLaunched, lastStatusAt = true, os.time()
    log("TRANSPORT helper launch requested; automatic Steam discovery")
end
local function stopMovement()
    local world = context()
    if not world then return end
    for _, actor in ipairs(FindAllOf("Actor") or {}) do
        if valid(actor) and path(actor:GetClass()) == BRIDGE and valid(actor:GetWorld())
            and actor:GetWorld():GetAddress() == world:GetAddress() then
            actor:OSPlusDebug_Stop()
            assert(actor.BridgeActive == false, "Host movement helper did not stop")
        end
    end
end
local function stopAbilitySlots()
    savedSetup.resumeAfterChange=nil
    if entry then entry.removedBots=nil end
    if hotkeys then pcall(hotkeys.stop) end
    if savedSetup.runtime then
        local ok,clean,why=pcall(savedSetup.runtime.stop,savedSetup.runtime,"Practice session ended")
        if ok and clean==true then savedSetup.runtime,savedSetup.scope=nil,nil
        else log("SCENARIO cleanup pending="..tostring(ok and why or clean))end
    end
    -- Guests track the replicated pause without owning a setup runtime.
    -- Release global input flags before travel even if the next UI pass stalls.
    if entry and entry.role=="guest" and practiceUI and practiceUI.setupPauseChanged then
        pcall(practiceUI.setupPauseChanged,false)
    end
    if botRules then pcall(botRules.stop,botRules,"Practice session ended");botRules,botRulesScope=nil,nil end
    if controls then controls:stop();controls,controlsScope=nil,nil end
    if lunaMovement.stop then lunaMovement.stop("session boundary") end
    if abilitySlots then abilitySlots.stop() end
    if entry then entry.abilitySlotsStarted=nil;entry.hotkeysToken=nil;entry.selectedBotRule=nil end
end
local function stopAssetPreparation()
    if not assetWarmup or not entry then return end
    local world, pc = context()
    for _, key in ipairs({"assets", "pendingAssets", "catalogAssets", "pendingBotAssets", "pendingSpawnAssets"}) do
        local record = entry[key]
        if record then
            local ok, problem = pcall(assetWarmup.retire,record,world,pc)
            if not ok then log("ASSETS cleanup unavailable: " .. tostring(problem)) end
            if ok and record.retired then entry[key] = nil end
        end
    end
    for _,record in pairs(entry.botAssets or {}) do
        local ok,problem=pcall(assetWarmup.retire,record,world,pc)
        if not ok then log("ASSETS bot cleanup unavailable: "..tostring(problem)) end
    end
    entry.botAssets,entry.botSelection,entry.botSpawn,entry.botSpawnPreparation,entry.botRemoval=nil,nil,nil,nil,nil
end
local function disarm(reason, forgetSearch)
    if coreSpawn then coreSpawn:stop();coreSpawn=nil end
    stopArenaServices()
    stopAssetPreparation()
    stopAbilitySlots()
    if queue then queue.stop(reason,forgetSearch) end
    if network then network.stop() end
    if restoreOniCoreCollision then
        local restored, problem = pcall(restoreOniCoreCollision, reason)
        if not restored then log("ONI collision cleanup unavailable: " .. tostring(problem)) end
    end
    if parity then
        local ok,err=pcall(parity.stop,reason)
        if not ok then log("PRESENTATION cleanup unavailable: " .. tostring(err)) end
    end
    if releaseLoadingCover then
        local released, failure = pcall(releaseLoadingCover, reason)
        if not released then log("LOADING cleanup unavailable: " .. tostring(failure)) end
    end
    if restoreLoadingHold then
        local restored, failure = pcall(restoreLoadingHold, reason)
        if not restored then log("LOADING hold cleanup unavailable: " .. tostring(failure)) end
    end
    if state.stage == "stopped" then return end
    stoppedAt = os.time()
    state.stage, state.requested, state.port = "stopped", false, 0
    if entry then entry.stage, entry.cancelDeadline = "failed", os.time()+90 end
    local cleaned, problem = pcall(stopMovement)
    if not cleaned then log("CLEANUP ERROR " .. tostring(problem)) end
    pcall(writeContext)
    log("STOP " .. reason .. "; no queue or Home request issued")
end
local function admitted()
    assert(entry and not assignedTravel, "No admitted test world or native match handoff underway")
    local world, pc = context()
    assert(world and valid(pc) and world:GetFName():ToString() == (entry.mapName or "GameMapPractice")
        and class(pc) == "PlayerController_Practice_C" and pc:IsLocalController()
        and gi(world):GetAddress() == entry.gi, "Outside admitted Practice")
    local gs, gm = H.GetGameplayStatics():GetGameState(world), H.GetGameplayStatics():GetGameMode(world)
    assert(class(gs) == "GameState_Tutorial_C" and valid(world.NetDriver), "Native networked Practice state unavailable")
    if entry.world then
        assert(world:GetAddress() == entry.world and pc:GetAddress() == entry.pc
            and world.NetDriver:GetAddress() == entry.driver, "Admitted world/controller/driver changed")
    end
    if entry.role == "host" then
        assert(pc:HasAuthority() and gs:HasAuthority() and class(gm) == "GameMode_Practice_C"
            and not valid(world.NetDriver.ServerConnection), "Expected native listen host")
    else
        assert(not pc:HasAuthority() and not gs:HasAuthority() and not valid(gm)
            and valid(world.NetDriver.ServerConnection), "Expected native remote guest")
    end
    assert(practiceQueueState(world), "Practice requires Idle or searching matchmaking")
    return world, pc, gm, gs
end
local function presentationContext()
    local world,pc,gm,gs=admitted()
    assert(entry.role=="host" and party and #party.members==1
        and world.NetDriver.ClientConnections:GetArrayNum()==0
        and presentationPeers==0 and presentationStatusAt and os.time()-presentationStatusAt<=5
        and entry.stage~="failed" and entry.stage~="returning" and entry.stage~="map_travel",
        "Presentation repairs require the admitted solo listen host")
    return world,pc,gm,gs
end
local function hostCosmeticContext()
    local world,pc,gm,gs=admitted()
    assert(entry.role=="host" and party and #party.members>=2 and #party.members<=3
        and world.NetDriver.ClientConnections:GetArrayNum()==#party.members-1
        and presentationPeers==#party.members-1 and presentationStatusAt and os.time()-presentationStatusAt<=5
        and entry.stage=="active" and not entry.mapSelection and not entry.menuExitRequested
        and gs.CurrentMatchPhase==5, "Host cosmetics require the active admitted party")
    return world,pc,gm,gs
end
local function guestReactionContext()
    local world,pc,gm,gs=admitted()
    assert(entry.role=="guest" and entry.stage=="active" and not entry.mapSelection and not entry.menuExitRequested
        and party and #party.members>=2 and #party.members<=3 and gs.CurrentMatchPhase==5,
        "Guest reactions require the active admitted party")
    return world,pc,gm,gs
end
local function seedHost(world, ready)
    -- Synchronous asset resolution can dispatch an official assignment.
    -- Resolve the whole set before touching any native map selectors.
    local assets = {}
    for i, spec in ipairs(selections) do assets[i] = loadAsset(spec[3]) end
    if not ready() then return false end
    local instance = gi(world)
    entry.previous = {}
    entry.selectionPaths = {}
    for i, spec in ipairs(selections) do
        local before = instance[spec[1]]
        entry.previous[i] = {path=path(before), written=false}
        entry.previous[i].written = true
        instance[spec[1]] = assets[i]
        entry.selectionPaths[i] = spec[3]
        assert(path(instance[spec[1]]) == spec[3], "Native Practice selection readback failed")
    end
    return true
end
local function readyPawn(pc)
    local ps, pawn = pc.PlayerState, pc.Pawn
    return valid(ps) and valid(pawn) and pawn:IsFullyInitialized() and not pawn:IsDead()
        and pawn:IsLocallyControlled() and valid(pawn.PlayerState)
        and pawn.PlayerState:GetAddress() == ps:GetAddress() and valid(ps:GetPawn())
        and ps:GetPawn():GetAddress() == pawn:GetAddress()
end
local function readyControlledPawn(pc)
    local ps, pawn = pc.PlayerState, pc.Pawn
    return valid(ps) and valid(pawn) and pawn:IsFullyInitialized() and not pawn:IsDead()
        and valid(pawn.PlayerState) and pawn.PlayerState:GetAddress()==ps:GetAddress()
        and valid(ps:GetPawn()) and ps:GetPawn():GetAddress()==pawn:GetAddress()
        and valid(pawn:GetController()) and pawn:GetController():GetAddress()==pc:GetAddress()
end
local function cooldownCleanupContext(pc)
    local world, localPC, _, gs = admitted()
    assert(entry.role == "host" and entry.stage == "active" and not entry.mapSelection
        and not entry.menuExitRequested and gs.CurrentMatchPhase == 5,
        "Cooldown cleanup requires active host Practice")
    assert(valid(pc) and class(pc) == "PlayerController_Practice_C" and pc:HasAuthority()
        and valid(pc:GetWorld()) and pc:GetWorld():GetAddress() == world:GetAddress()
        and valid(pc.Player), "Cooldown cleanup controller left Practice")
    local ps, pawn = pc.PlayerState, pc.Pawn
    assert(valid(ps) and ps:HasAuthority() and not ps:IsABot()
        and valid(ps:GetOwner()) and ps:GetOwner():GetAddress() == pc:GetAddress()
        and valid(ps:GetWorld()) and ps:GetWorld():GetAddress() == world:GetAddress(),
        "Cooldown cleanup PlayerState ownership changed")
    if pc:GetAddress() ~= localPC:GetAddress() then
        local connections = world.NetDriver.ClientConnections
        local count, owned = connections:GetArrayNum(), false
        assert(count >= 1 and count <= 2, "Unexpected Practice remote connection count")
        for index = 1, count do
            local connection = unwrap(connections[index])
            if valid(connection) and connection:GetAddress() == pc.Player:GetAddress() then owned = true end
        end
        assert(owned, "Cooldown cleanup remote controller is not a connected human")
    else
        assert(pc:IsLocalController() and ps:IsLocalPlayer(), "Cooldown cleanup local owner changed")
    end
    return world, ps, pawn
end
local function abilitySlotContext(pawn)
    assert(valid(pawn), "Ability slot pawn unavailable")
    local pc=pawn:GetController()
    local world,ps,currentPawn=cooldownCleanupContext(pc)
    assert(valid(currentPawn) and currentPawn:GetAddress()==pawn:GetAddress(), "Ability slot pawn was replaced")
    return world,pc,ps,ps.AbilitySystemComponent
end
-- LUNA MOVEMENT BEGIN: native setters deliberately skip ROLE_Authority, while
-- the native PC tick still computes Automatic movement. Bridge only the exact
-- authored getter -> setter calls; the existing BP helper consumes its result.
do
    local ABILITY="/Game/Prometheus/Characters/ChaoticRocketeer/Abilities/Juggernaut/GA_Juggernaut.GA_Juggernaut_C"
    local anchor,owned
    local function decoded(value)
        if type(value)~="userdata" then return value end
        local ok,result=pcall(function()return value:get()end)
        if ok then return result end
        return value
    end
    local function same(a,b)
        return valid(a) and valid(b) and a:GetAddress()==b:GetAddress() and path(a)==path(b)
    end
    local function finite(n) return type(n)=="number" and n==n and math.abs(n)<1000000 end
    local function vector(v)
        local result={X=v.X,Y=v.Y,Z=v.Z}
        assert(finite(result.X) and finite(result.Y) and finite(result.Z),"Invalid Luna movement direction")
        return result
    end
    local function equalVector(a,b)
        return math.abs(a.X-b.X)<0.000001 and math.abs(a.Y-b.Y)<0.000001 and math.abs(a.Z-b.Z)<0.000001
    end
    local function owner(pc,receipt,admission)
        local world,localPC=context()
        assert(valid(world) and same(pc,localPC) and pc:HasAuthority() and pc:IsLocalController(),
            "Luna movement requires the current local authority controller")
        local ps,pawn=pc.PlayerState,pc.Pawn
        assert(valid(ps) and valid(pawn) and class(pawn)=="C_ChaoticRocketeer_C"
            and same(pc:GetWorld(),world) and same(pawn:GetWorld(),world) and same(ps:GetWorld(),world)
            and same(pawn:GetController(),pc) and same(pawn.PlayerState,ps) and same(ps:GetPawn(),pawn)
            and same(ps:GetOwner(),pc) and not ps:IsABot(),"Luna movement owner changed")
        if admission then
            local admittedWorld,admittedPS,admittedPawn=cooldownCleanupContext(pc)
            assert(same(world,admittedWorld) and same(ps,admittedPS) and same(pawn,admittedPawn)
                and pawn:IsFullyInitialized() and not pawn:IsDead() and not pawn:IsActorBeingDestroyed(),
                "Luna movement is outside active Practice")
        end
        if receipt then
            assert(world:GetAddress()==receipt.world and path(world)==receipt.worldPath
                and pc:GetAddress()==receipt.pc and path(pc)==receipt.pcPath
                and ps:GetAddress()==receipt.ps and path(ps)==receipt.psPath
                and pawn:GetAddress()==receipt.pawn and path(pawn)==receipt.pawnPath,
                "Luna movement receipt owner was replaced")
        end
        return world,ps,pawn
    end
    local function source(subject,pc,receipt,active)
        assert(valid(subject) and path(subject:GetClass())==ABILITY,"Luna movement source changed")
        local world,ps,pawn=owner(pc,receipt,active==true)
        assert(same(subject:GetOwningCharacter(),pawn) and same(subject:GetOwningPlayerState(),ps),
            "Luna movement source owner changed")
        if receipt then
            assert(subject:GetAddress()==receipt.ability and path(subject)==receipt.abilityPath,
                "Luna dash invocation was replaced")
        end
        if active then
            assert(decoded(subject.bIsActive)==true and decoded(subject.bIsAbilityEnding)==false,
                "Luna dash is not active")
        end
        return world,ps,pawn
    end
    local function guarded(callback,...)
        local ok,problem=pcall(callback,...)
        if not ok then log("LUNA_MOVEMENT unavailable: "..tostring(problem)) end
    end
    function lunaMovement.getter(subjectValue,controllerValue)
        anchor=nil -- even a different ability's getter revokes an old anchor
        if not entry or entry.role~="host" or entry.stage~="active" then return end
        local subject,pc=unwrap(subjectValue),unwrap(controllerValue)
        if not valid(subject) or path(subject:GetClass())~=ABILITY or not valid(pc) or not pc:IsLocalController() then return end
        guarded(function()
            local world,ps,pawn=source(subject,pc,nil,false)
            local active=decoded(subject.bIsActive)==true and decoded(subject.bIsAbilityEnding)==false
            if not active and not (owned and subject:GetAddress()==owned.ability and path(subject)==owned.abilityPath) then return end
            anchor={world=world:GetAddress(),worldPath=path(world),pc=pc:GetAddress(),pcPath=path(pc),
                ps=ps:GetAddress(),psPath=path(ps),pawn=pawn:GetAddress(),pawnPath=path(pawn),
                ability=subject:GetAddress(),abilityPath=path(subject),at=os.clock()}
        end)
    end
    local function consume(controllerValue,active)
        local captured=anchor; anchor=nil
        if not captured or os.clock()-captured.at>0.25 then return end
        local pc=unwrap(controllerValue)
        if not valid(pc) or pc:GetAddress()~=captured.pc or path(pc)~=captured.pcPath then return end
        local subject=StaticFindObject(captured.abilityPath)
        source(subject,pc,captured,active)
        return captured,pc,subject
    end
    function lunaMovement.data(controllerValue,directionValue,turnValue)
        if not anchor then return end
        guarded(function()
            local captured,pc,subject=consume(controllerValue,true); if not captured then return end
            assert(not owned,"Luna automatic movement already has an owner")
            local direction,turn=vector(unwrap(directionValue)),unwrap(turnValue)
            assert(equalVector(direction,vector(subject.NormalizedCastDirection))
                and finite(turn) and turn>=0 and turn<=3600
                and math.abs(turn-subject.MaxTurnDegrees)<0.0001,"Luna setter arguments do not match the active dash")
            local length=direction.X*direction.X+direction.Y*direction.Y+direction.Z*direction.Z
            assert(math.abs(length-1)<0.001 and math.abs(direction.Z)<0.0001,"Luna dash direction is not planar normalized")
            assert(pc.CurrentMovementType==0 and finite(pc.AutomaticMovementTurnSpeedDegreesPerSecond),
                "Luna movement controller is already overridden")
            captured.previousTurn=pc.AutomaticMovementTurnSpeedDegreesPerSecond
            captured.previousMove=vector(pc.CurrentMoveVector)
            captured.direction,captured.turn,captured.mode=direction,turn,false
            owned=captured -- own partial writes before mutating reflected fields
            pc.CurrentMoveVector=direction
            pc.AutomaticMovementTurnSpeedDegreesPerSecond=turn
            assert(equalVector(vector(pc.CurrentMoveVector),direction)
                and math.abs(pc.AutomaticMovementTurnSpeedDegreesPerSecond-turn)<0.0001,"Luna movement seed readback failed")
        end)
    end
    function lunaMovement.stop(reason)
        anchor=nil
        local receipt=owned; owned=nil
        if not receipt then return end
        guarded(function()
            local pc=StaticFindObject(receipt.pcPath)
            owner(pc,receipt,false) -- same owner only; teardown may have left the admitted stage
            if math.abs(pc.AutomaticMovementTurnSpeedDegreesPerSecond-receipt.turn)>=0.0001 then return end
            if receipt.mode then
                if pc.CurrentMovementType~=1 then return end
                pc.CurrentMovementType=0
            else
                if pc.CurrentMovementType~=0 then return end
                if equalVector(vector(pc.CurrentMoveVector),receipt.direction) then pc.CurrentMoveVector=receipt.previousMove end
            end
            pc.AutomaticMovementTurnSpeedDegreesPerSecond=receipt.previousTurn
            log("LUNA_MOVEMENT restored reason="..tostring(reason))
        end)
    end
    function lunaMovement.mode(controllerValue,modeValue)
        if not anchor then return end
        guarded(function()
            local mode=unwrap(modeValue)
            local captured,pc,subject=consume(controllerValue,mode==1); if not captured or not owned then return end
            assert(captured.ability==owned.ability and captured.abilityPath==owned.abilityPath,
                "Luna mode setter belongs to another invocation")
            owner(pc,owned,mode==1)
            if mode==1 then
                assert(not owned.mode and pc.CurrentMovementType==0
                    and equalVector(vector(pc.CurrentMoveVector),owned.direction)
                    and math.abs(pc.AutomaticMovementTurnSpeedDegreesPerSecond-owned.turn)<0.0001,
                    "Luna movement mode sequence changed")
                pc.CurrentMovementType=1; owned.mode=true
                assert(pc.CurrentMovementType==1,"Luna automatic movement mode readback failed")
                log("LUNA_MOVEMENT automatic turn_degrees="..tostring(owned.turn))
            elseif mode==0 then
                assert(decoded(subject.bIsAbilityEnding)==true,"Luna normal-mode setter is outside dash end")
                lunaMovement.stop("native dash end")
            end
        end)
    end
    function lunaMovement.departure(controllerValue,requestedValue)
        if not owned then return end
        local pc,requested=unwrap(controllerValue),unwrap(requestedValue)
        if not valid(pc) or pc:GetAddress()~=owned.pc or path(pc)~=owned.pcPath then return end
        if valid(requested) and valid(pc.PlayerState) and path(pc.PlayerState.ChosenCharacterData)~=path(requested) then
            lunaMovement.stop("character departure")
        end
    end
    function lunaMovement.install()
        for _,route in ipairs({
            {"/Script/Prometheus.PMGameplayAbility:GetOwningController",lunaMovement.getter},
            {"/Script/Prometheus.PMPlayerControllerGame:SetAutomaticMovementData",lunaMovement.data},
            {"/Script/Prometheus.PMPlayerControllerGame:SetMovementType",lunaMovement.mode},
        }) do
            assert(valid(StaticFindObject(route[1])),"Luna movement native event unavailable")
            RegisterHook(route[1],function()end,route[2])
        end
    end
end
-- LUNA MOVEMENT END
local kazanFormAbilityClasses = {}
for _, relative in ipairs({
    "Strike_Umbrella_Closed/GA_Strike_Umbrella_Closed", "Strike_Umbrella_Open/GA_Strike_Umbrella_Open",
    "ShortDash/GA_ShortDash", "TopSpin/GA_TopSpin", "FloatSting/GA_Float",
    "UmbrellaHook/GA_UmbrellaHook", "FormSwap/GA_FormSwapToOpen", "FormSwap/GA_FormSwapToClose",
    "FloatSting/GA_Sting", "Strike_Umbrella_Closed/GA_Strike_Umbrella_Closed_Auto",
    "Strike_Umbrella_Open/GA_Strike_Umbrella_Open_Auto",
}) do
    local name = relative:match("([^/]+)$")
    kazanFormAbilityClasses["/Game/Prometheus/Characters/UmbrellaUser/Abilities/" .. relative .. "." .. name .. "_C"] = true
end
local function kazanFormSpecs(asc, wantedHandle)
    -- One bounded transition scan. Practice retains auxiliary specs across
    -- character selections, so an all-cast session can exceed 128 entries.
    local specs, result, seen = asc.ActivatableAbilities.Items, {}, {}
    local count = specs:GetArrayNum()
    assert(type(count) == "number" and count >= 0 and count <= 1024, "Unexpected Practice ability spec count")
    for index = 1, count do
        local spec = unwrap(specs[index])
        local handle = spec.Handle.Handle
        if wantedHandle == nil or handle == wantedHandle then
            local abilityClass = valid(spec.Ability) and path(spec.Ability:GetClass()) or nil
            if kazanFormAbilityClasses[abilityClass] then
                assert(type(handle) == "number" and handle > 0 and handle % 1 == 0 and not seen[handle],
                    "Invalid or duplicate Kazan ability handle")
                seen[handle] = true
                result[#result + 1] = {handle=handle, abilityClass=abilityClass,
                    input=spec.InputID, pending=spec.PendingRemove == true}
                assert(#result <= 128, "Kazan departure ability receipt limit exceeded")
            elseif wantedHandle ~= nil then
                error("Kazan departure ability handle changed class")
            end
        end
    end
    return result
end
local function currentGrantedAbilityHandles(pawn)
    local granted, visited, result = pawn.GrantedAbilities, 0, {}
    assert(#granted <= 16, "Unexpected destination granted ability count")
    granted:ForEach(function(slot, value)
        visited = visited + 1
        assert(visited <= 16, "Destination granted ability iteration limit exceeded")
        slot, value = slot:get(), value:get()
        assert(type(slot) == "number" and slot >= 0 and slot <= 5, "Unexpected destination ability slot")
        local handle = value.Handle
        assert(type(handle) == "number" and handle > 0 and handle % 1 == 0, "Invalid destination ability handle")
        result[handle] = true
    end)
    return result
end
local function observeKazanDeparture(controllerValue, requestedValue)
    if not entry or entry.role ~= "host" or entry.stage ~= "active" or assignedTravel
        or entry.mapSelection or entry.menuExitRequested then return end
    local ok, problem = pcall(function()
        local pc, requested = unwrap(controllerValue), unwrap(requestedValue)
        local world, ps, pawn = cooldownCleanupContext(pc)
        local key = pc:GetAddress()
        if entry.kazanCooldownDepartures then entry.kazanCooldownDepartures[key] = nil end
        if not valid(requested) or not valid(ps.ChosenCharacterData)
            or not readyControlledPawn(pc) or class(pawn) ~= "C_UmbrellaUser_C" then return end
        local chosenId, requestedId = text(ps.ChosenCharacterData:GetCharacterId()), text(requested:GetCharacterId())
        if chosenId ~= "CD_UmbrellaUser" or requestedId == chosenId then return end
        -- Store only scalar identities. The native character request can finish
        -- asynchronously; its new pawn must own this same ASC before cleanup.
        local asc = ps.AbilitySystemComponent
        assert(valid(asc) and valid(asc.OwnerActor) and valid(asc.AvatarActor)
            and asc.OwnerActor:GetAddress() == ps:GetAddress()
            and asc.AvatarActor:GetAddress() == pawn:GetAddress(), "Kazan ability owner changed")
        entry.kazanCooldownDepartures = entry.kazanCooldownDepartures or {}
        local count = 0
        for _ in pairs(entry.kazanCooldownDepartures) do count = count + 1 end
        assert(count < 3, "Kazan departure receipt limit exceeded")
        entry.kazanCooldownDepartures[key] = {revision=state.revision, world=world:GetAddress(),
            controller=path(pc), controllerAddress=key, ps=ps:GetAddress(), asc=asc:GetAddress(),
            oldPawn=path(pawn), requested=requestedId, deadline=os.time()+15, returned=false,
            formSpecs=kazanFormSpecs(asc)}
    end)
    if not ok then log("KAZAN_COOLDOWN observation unavailable: " .. tostring(problem)) end
end
local function finishKazanDepartureRequest(controllerValue)
    if not entry or not entry.kazanCooldownDepartures then return end
    local ok = pcall(function()
        local pc = unwrap(controllerValue)
        if not valid(pc) then return end
        local record = entry.kazanCooldownDepartures[pc:GetAddress()]
        if record and record.revision == state.revision then record.returned = true end
    end)
    if not ok then entry.kazanCooldownDepartures = nil end
end
local function progressKazanCooldownCleanup()
    if not entry or not entry.kazanCooldownDepartures then return end
    if assignedTravel or entry.stage ~= "active" or entry.role ~= "host"
        or entry.mapSelection or entry.menuExitRequested then entry.kazanCooldownDepartures = nil return end
    local session, pending = entry, entry.kazanCooldownDepartures
    for key, record in pairs(pending) do
        if entry ~= session or assignedTravel or entry.stage ~= "active" or entry.role ~= "host"
            or entry.mapSelection or entry.menuExitRequested then break end
        if record.revision ~= state.revision or record.world ~= entry.world or os.time() >= record.deadline then
            pending[key] = nil
        elseif record.returned then
            local ok, problem = pcall(function()
                local pc = StaticFindObject(record.controller)
                assert(valid(pc) and pc:GetAddress() == record.controllerAddress,
                    "Kazan departure controller was replaced")
                local world, ps, pawn = cooldownCleanupContext(pc)
                assert(world:GetAddress() == record.world and ps:GetAddress() == record.ps,
                    "Kazan departure PlayerState was replaced")
                if not readyControlledPawn(pc) or path(pawn) == record.oldPawn then return end
                assert(pawn:HasAuthority() and valid(ps.ChosenCharacterData)
                    and valid(pawn:GetWorld()) and pawn:GetWorld():GetAddress() == world:GetAddress()
                    and text(ps.ChosenCharacterData:GetCharacterId()) == record.requested
                    and record.requested ~= "CD_UmbrellaUser" and class(pawn) ~= "C_UmbrellaUser_C",
                    "Kazan departure destination changed")
                local asc = ps.AbilitySystemComponent
                assert(valid(asc) and asc:GetAddress() == record.asc and valid(asc.OwnerActor)
                    and valid(asc.AvatarActor) and asc.OwnerActor:GetAddress() == ps:GetAddress()
                    and asc.AvatarActor:GetAddress() == pawn:GetAddress(), "Kazan departure ability owner changed")
                local pawnAddress, pawnPath = pawn:GetAddress(), path(pawn)
                local function current()
                    -- Native ability/effect removal can broadcast delegates. A
                    -- callback may end Practice or replace possession before
                    -- control returns, so never continue using its old owners.
                    assert(entry == session and state.revision == record.revision
                        and entry.world == record.world and not assignedTravel,
                        "Kazan cleanup session changed during native call")
                    local currentPC = StaticFindObject(record.controller)
                    assert(valid(currentPC) and currentPC:GetAddress() == record.controllerAddress,
                        "Kazan cleanup controller changed during native call")
                    local currentWorld, currentPS, currentPawn = cooldownCleanupContext(currentPC)
                    assert(currentWorld:GetAddress() == record.world and currentPS:GetAddress() == record.ps
                        and readyControlledPawn(currentPC) and currentPawn:HasAuthority()
                        and currentPawn:GetAddress() == pawnAddress and path(currentPawn) == pawnPath
                        and valid(currentPawn:GetWorld()) and currentPawn:GetWorld():GetAddress() == record.world
                        and valid(currentPS.ChosenCharacterData)
                        and text(currentPS.ChosenCharacterData:GetCharacterId()) == record.requested,
                        "Kazan cleanup player changed during native call")
                    local currentASC = currentPS.AbilitySystemComponent
                    assert(valid(currentASC) and currentASC:GetAddress() == record.asc
                        and valid(currentASC.OwnerActor) and currentASC.OwnerActor:GetAddress() == record.ps
                        and valid(currentASC.AvatarActor) and currentASC.AvatarActor:GetAddress() == pawnAddress,
                        "Kazan cleanup ability owner changed during native call")
                end
                -- Retire before invoking native removal: an uncertain mutation
                -- must never be retried by the pump. No tags or other cooldowns
                -- are cleared. UE matches the exact effect class and instigator.
                pending[key] = nil
                local retiredSpecs = 0
                for _, captured in ipairs(record.formSpecs) do
                    current()
                    local protected = currentGrantedAbilityHandles(pawn)
                    current()
                    local remaining = kazanFormSpecs(asc, captured.handle)
                    if not protected[captured.handle] and #remaining == 1 then
                        assert(remaining[1].abilityClass == captured.abilityClass,
                            "Kazan departure recorded ability changed")
                        if not remaining[1].pending then
                            -- FormSwap grants native input-bound specs outside
                            -- the original character selection's handles. Clear
                            -- only captured departed-form specs; never a slot or
                            -- the destination character's GrantedAbilities.
                            asc:ClearAbility({Handle=captured.handle})
                            current()
                            local after = kazanFormSpecs(asc, captured.handle)
                            assert(#after == 0 or after[1].pending,
                                "Kazan departure ability removal did not retire its handle")
                            retiredSpecs = retiredSpecs + 1
                            log("KAZAN_ABILITY retired_handle=" .. captured.handle .. " class=" .. captured.abilityClass
                                .. " old_input=" .. tostring(remaining[1].input) .. " pending=" .. tostring(#after ~= 0))
                        end
                    end
                end
                log("KAZAN_ABILITY captured=" .. #record.formSpecs .. " retired=" .. retiredSpecs
                    .. " character=" .. record.requested)
                local removedClasses = 0
                for _, name in ipairs({"GE_StrikeUmbrella_Closed_Cooldown", "GE_StrikeUmbrella_Open_Cooldown"}) do
                    local classPath = "/Game/Prometheus/Blueprints/Abilities/Strike/" .. name .. "." .. name .. "_C"
                    local effectClass = StaticFindObject(classPath)
                    if valid(effectClass) then
                        assert(class(effectClass) == "BlueprintGeneratedClass" and path(effectClass) == classPath,
                            "Kazan cooldown class identity changed")
                        current()
                        local before = asc:GetGameplayEffectCount(effectClass, asc, false)
                        current()
                        assert(type(before) == "number" and before >= 0, "Kazan cooldown count unavailable")
                        if before > 0 then
                            asc:RemoveActiveGameplayEffectBySourceEffect(effectClass, asc, -1)
                            current()
                        end
                        local after = asc:GetGameplayEffectCount(effectClass, asc, false)
                        current()
                        log("KAZAN_COOLDOWN effect=" .. name .. " before=" .. tostring(before)
                            .. " after=" .. tostring(after) .. " character=" .. record.requested)
                        removedClasses = removedClasses + 1
                    end
                end
                log("KAZAN_COOLDOWN obsolete_classes_checked=" .. removedClasses
                    .. " character=" .. record.requested .. " local=" .. tostring(pc:IsLocalController()))
            end)
            if not ok then
                pending[key] = nil
                log("KAZAN_COOLDOWN cleanup unavailable: " .. tostring(problem))
            end
        end
    end
    if entry == session and (next(pending) == nil or assignedTravel or entry.stage ~= "active"
        or entry.role ~= "host" or entry.mapSelection or entry.menuExitRequested) then
        entry.kazanCooldownDepartures = nil
    end
end
local function terrainStreaming(world, terrain)
    if not valid(terrain) then return end
    assert(terrain:IsA(StaticFindObject("/Script/Prometheus.PMGameTerrainData")), "Unexpected Practice terrain data")
    local id = text(terrain.StreamingId)
    assert(id ~= "" and id ~= "None", "Practice terrain streaming identifier unavailable")
    local streaming = H.GetGameplayStatics():GetStreamingLevel(world, terrain.StreamingId)
    assert(valid(streaming), "Selected arena is not declared in the Practice level")
    return streaming
end
local function terrainReady(world, terrain)
    local streaming = terrainStreaming(world, terrain)
    if not valid(streaming) or not streaming:IsLevelLoaded() or not streaming:IsLevelVisible()
        or streaming:IsStreamingStatePending() then return false end
    local level = streaming:GetLoadedLevel()
    return valid(level) and valid(level.OwningWorld) and level.OwningWorld:GetAddress() == world:GetAddress()
end
local function hostPartyReady(world, host, gs, transport)
    -- Native phase publication targets the PlayerStates present at that instant.
    -- Fixed-party H1 must admit the entire party before its sole 0 -> 5 event.
    -- See docs/learnings/party-practice-shipping-code-boundaries.md.
    local expected = #party.members
    assert(entry.role == "host" and expected >= 1 and expected <= 3, "Unexpected host party size")
    local driver = world.NetDriver
    local connections = driver.ClientConnections
    local count = connections:GetArrayNum()
    assert(count <= expected-1, "Unexpected native client connection count")
    local peers = transport and tonumber(transport.peer_count) or 0
    local roster, controllers, states = {}, {}, {}
    for i = 1, gs.PlayerArray:GetArrayNum() do
        local ps = unwrap(gs.PlayerArray[i])
        if valid(ps) then roster[ps:GetAddress()] = true end
    end
    local function same(a, b) return valid(a) and valid(b) and a:GetAddress() == b:GetAddress() end
    local function playerReady(pc)
        if class(pc) ~= "PlayerController_Practice_C" or not pc:HasAuthority()
            or not same(pc:GetWorld(), world) then return false end
        local ps, pawn = pc.PlayerState, pc.Pawn
        if not valid(ps) or not ps:HasAuthority() or not same(ps:GetWorld(), world)
            or not same(ps:GetOwner(), pc) or not roster[ps:GetAddress()]
            or not valid(pawn) or not pawn:HasAuthority() or not same(pawn:GetWorld(), world)
            or not pawn:IsFullyInitialized() or pawn:IsDead()
            or not same(pawn.Controller, pc) or not same(pawn.PlayerState, ps)
            or not same(ps:GetPawn(), pawn) then return false end
        if controllers[pc:GetAddress()] or states[ps:GetAddress()] then return false end
        controllers[pc:GetAddress()], states[ps:GetAddress()] = true, true
        return true
    end
    local ready = host:IsLocalController() and playerReady(host) and 1 or 0
    for i = 1, count do
        local connection = unwrap(connections[i])
        if valid(connection) and same(connection.Driver, driver) then
            local pc = connection.OwningActor
            if class(pc) == "PlayerController_Practice_C" and not pc:IsLocalController() and same(pc.NetConnection, connection)
                and same(pc.Player, connection) and playerReady(pc) then ready = ready+1 end
        end
    end
    local transportReady = transport and transport.state == "connected"
    if expected == 1 then
        -- A solo listen host has no peer that could produce "connected".
        -- Still wait for the helper to discover the real game's UDP listener.
        local port = transport and tonumber(transport.local_port) or 0
        transportReady = transport and transport.state == "host_ready"
            and transport.discovery_stage == "hosting_ready" and port >= 1024 and port <= 65535
    end
    local complete = ready == expected and count == expected-1 and peers == expected-1 and transportReady
    local summary = "players=" .. ready .. "/" .. expected .. " connections=" .. count .. "/" .. (expected-1)
        .. " peers=" .. peers .. "/" .. (expected-1)
    if summary ~= entry.phaseBarrierSummary then
        entry.phaseBarrierSummary = summary
        log("PHASE " .. (complete and "party_ready " or "waiting_for_party ") .. summary)
    end
    return complete
end
local function reportReadiness(trigger, force)
    -- Read-only diagnosis of the r3 guest timeout. Keep the actual readiness
    -- gate unchanged; a visible host pawn does not prove client initialization.
    -- See docs/learnings/party-practice-shipping-code-boundaries.md.
    if not entry or not entry.world then return end
    if not force and (os.time() < (entry.nextReadinessAt or 0) or (entry.readinessCount or 0) >= 20) then return end
    entry.nextReadinessAt = os.time()+2
    -- Diagnostic errors must not stop entry or prevent timeout cleanup.
    pcall(function()
        local world, pc = context()
        if not world or world:GetAddress() ~= entry.world or not valid(pc)
            or pc:GetAddress() ~= entry.pc or not valid(world.NetDriver)
            or world.NetDriver:GetAddress() ~= entry.driver or gi(world):GetAddress() ~= entry.gi then return end
        local ps, pawn = pc.PlayerState, pc.Pawn
        local gs = H.GetGameplayStatics():GetGameState(world)
        local function same(a, b) return valid(a) and valid(b) and a:GetAddress() == b:GetAddress() end
        local parts = {}
        local function add(key, get)
            local ok, value = pcall(get)
            if not ok then value = "unavailable"
            elseif value == nil then value = "none"
            elseif type(value) ~= "string" then value = tostring(value) end
            parts[#parts+1] = key .. "=" .. value:gsub("[%c]", " "):sub(1, 240)
        end
        add("stage", function() return entry.stage end)
        add("role", function() return entry.role end)
        add("ps", function() return class(ps) end)
        add("pawn", function() return class(pawn) end)
        add("initialized", function() return valid(pawn) and pawn:IsFullyInitialized() end)
        add("dead", function() return valid(pawn) and pawn:IsDead() end)
        add("locally_controlled", function() return valid(pawn) and pawn:IsLocallyControlled() end)
        add("pawn_ps_matches", function() return valid(pawn) and same(pawn.PlayerState, ps) end)
        add("ps_pawn_matches", function() return valid(ps) and same(ps:GetPawn(), pawn) end)
        add("pawn_controller_matches", function() return valid(pawn) and same(pawn.Controller, pc) end)
        add("pc_character_matches", function() return same(pc.Character, pawn) end)
        add("acknowledged_pawn_matches", function() return same(pc.AcknowledgedPawn, pawn) end)
        add("ability_system", function() return valid(ps) and class(ps.AbilitySystemComponent) or "none" end)
        add("character", function() return valid(ps) and path(ps.ChosenCharacterData) or "none" end)
        add("skin", function() return valid(ps) and path(ps.ChosenSkinData) or "none" end)
        add("phase", function() return gs.CurrentMatchPhase end)
        add("phase_history_hex", function()
            if not valid(ps) then return "none" end
            local history = text(ps.MatchPhaseChangesListString)
            if #history == 0 then return "empty" end
            if #history > 32 then return "oversized" end
            return (history:gsub(".", function(value) return string.format("%02X", value:byte()) end))
        end)
        add("terrain", function() return path(gs.CurrentTerrainData) end)
        add("practice", function() return pc:IsInPracticeGameMode() end)
        local function streamValue(method)
            local level = terrainStreaming(world, gs.CurrentTerrainData)
            if not valid(level) then return "unavailable" end
            return method(level)
        end
        add("terrain_loaded", function() return streamValue(function(level) return level:IsLevelLoaded() end) end)
        add("terrain_visible", function() return streamValue(function(level) return level:IsLevelVisible() end) end)
        add("terrain_pending", function() return streamValue(function(level) return level:IsStreamingStatePending() end) end)
        add("loading_reason", function()
            local manager = StaticFindObject("/Script/Engine.Default__SubsystemBlueprintLibrary")
                :GetGameInstanceSubsystem(world, StaticFindObject("/Script/CommonLoadingScreen.LoadingScreenManager"))
            if not valid(manager) or not same(manager:GetOuter(), gi(world)) then return "unavailable" end
            return text(manager:GetDebugReasonForShowingOrHidingLoadingScreen())
        end)
        local record = table.concat(parts, " ")
        if force or record ~= entry.lastReadiness then
            entry.lastReadiness = record
            entry.readinessCount = (entry.readinessCount or 0)+1
            log("READINESS trigger=" .. trigger .. " " .. record)
        end
    end)
end
local RGM_CAMERA_TERRAINS = {
    ["/Game/Prometheus/DataAssets/GameTerrainData/RGMTerrains/GTD_AboutFaceXL.GTD_AboutFaceXL"]=true,
    ["/Game/Prometheus/DataAssets/GameTerrainData/RGMTerrains/GTD_BackToBackXL.GTD_BackToBackXL"]=true,
    ["/Game/Prometheus/DataAssets/GameTerrainData/RGMTerrains/GTD_CornerGoalXL.GTD_CornerGoalXL"]=true,
    ["/Game/Prometheus/DataAssets/GameTerrainData/RGMTerrains/GTD_FlippedXL.GTD_FlippedXL"]=true,
}
local function localCamera(world, pc, gs)
    assert(entry and entry.world == world:GetAddress() and entry.pc == pc:GetAddress()
        and valid(gs) and gs.CurrentMatchPhase == 5 and pc:IsLocalController(),
        "Camera requires the admitted local InGame controller")
    local ps = pc.PlayerState
    assert(valid(ps) and ps:IsLocalPlayer() and valid(ps:GetOwner())
        and ps:GetOwner():GetAddress() == pc:GetAddress()
        and (ps.AssignedTeam == 1 or ps.AssignedTeam == 2), "Local camera player/team mismatch")
    local function currentActor(actor)
        if not valid(actor) or actor:IsActorBeingDestroyed() then return false end
        -- Native level ownership avoids the UE4SS GetWorld outer-walk shortcut.
        local level = actor:GetLevel()
        return valid(level) and valid(level.OwningWorld)
            and level.OwningWorld:GetAddress() == world:GetAddress()
    end
    assert(currentActor(pc) and currentActor(ps) and currentActor(gs), "Local camera world mismatch")
    local camera = pc.GameCamera
    if not currentActor(camera) then return end
    local mapName, terrainPath = world:GetFName():ToString(), path(gs.CurrentTerrainData)
    local cameraClass = path(camera:GetClass())
    local expectedCamera = "/Game/Prometheus/Blueprints/Core/Camera_MapLarge.Camera_MapLarge_C"
    if mapName == "GameMapRGM" then
        -- GameMapRGM's authored camera spawn point selects this exact desktop
        -- class. It inherits Camera_Base's native phase/team path; keep its
        -- authored FOV, zoom configuration and transforms untouched.
        expectedCamera = path(gs.CurrentMapData) == "/Game/Prometheus/DataAssets/GameMapData/GMD_RGM.GMD_RGM"
            and RGM_CAMERA_TERRAINS[terrainPath]
            and "/Game/Prometheus/Blueprints/Core/Camera_MapXL.Camera_MapXL_C" or nil
    end
    assert(ARENAS[mapName] and mapName == (entry.mapName or "GameMapPractice")
        and expectedCamera and cameraClass == expectedCamera,
        "Unexpected Practice camera class=" .. tostring(cameraClass) .. " map=" .. tostring(mapName)
        .. " terrain=" .. tostring(terrainPath) .. " expected=" .. tostring(expectedCamera))
    local target = pc:GetViewTarget()
    if not currentActor(target) or target:GetAddress() ~= camera:GetAddress() then return end
    local component = camera.CameraComponent
    assert(valid(component) and valid(component:GetOwner())
        and component:GetOwner():GetAddress() == camera:GetAddress(), "Local camera component owner mismatch")
    return camera, ps
end
local function refreshCamera(world, pc, gs)
    local camera, ps = localCamera(world, pc, gs)
    if not camera then return false end
    local address, name = camera:GetAddress(), camera:GetFullName()
    if not entry.camera or entry.camera.address ~= address or entry.camera.name ~= name then
        entry.camera = {address=address, name=name, phaseAttempted=false, phaseReturned=false}
    end
    -- See docs/learnings/party-practice-shipping-code-boundaries.md.
    -- PlayerTeamChanged (0x141F5A730) skips Authority controllers. Its camera
    -- setter (0x141EFB890) only writes CurrentTargetTeam; native camera Tick
    -- selects the authored team rotation from that value. Restore only this
    -- local presentation input, also covering a missed guest initialization.
    -- Never rotate terrain, change gameplay teams or invent a camera angle.
    if camera.CurrentTargetTeam ~= ps.AssignedTeam then
        local before = camera.CurrentTargetTeam
        camera.CurrentTargetTeam = ps.AssignedTeam
        assert(camera.CurrentTargetTeam == ps.AssignedTeam, "Local camera team readback failed")
        log("CAMERA team_sync role=" .. entry.role .. " old=" .. tostring(before)
            .. " new=" .. tostring(ps.AssignedTeam) .. " view_target_matches=true")
    end
    if entry.role == "host" and not entry.camera.phaseAttempted then
        local changed = StaticFindObject("/Script/Prometheus.PMCameraActor:MatchPhaseChanged")
        assert(valid(changed) and class(changed) == "Function"
            and path(changed) == "/Script/Prometheus.PMCameraActor:MatchPhaseChanged",
            "Native camera phase function unavailable")
        -- BecomeViewTarget skips setup for the authoritative PC. This is the
        -- solo-tested native phase repair: InGame selects the native authored
        -- profile. Guest native phase bindings remain responsible for its zoom.
        entry.camera.phaseAttempted = true
        changed(camera, 0, 5)
        entry.camera.phaseReturned = true
        log("CAMERA host_phase_sync native_phase=5 returned=true")
    end
    return true
end
function M.cameraSnapshot()
    if not entry or not entry.world then return end
    local world, pc, _, gs = admitted()
    if gs.CurrentMatchPhase ~= 5 then return end
    local camera, ps = localCamera(world, pc, gs)
    if not camera then log("CAMERA snapshot waiting_for_current_view_target") return end
    local rotation = camera:K2_GetActorRotation()
    local constraint = camera:GetMidpointConstraintComponent()
    log("CAMERA snapshot role=" .. entry.role .. " assigned_team=" .. tostring(ps.AssignedTeam)
        .. " target_team=" .. tostring(camera.CurrentTargetTeam) .. " view_target_matches=true"
        .. " rotation=" .. rotation.Pitch .. "," .. rotation.Yaw .. "," .. rotation.Roll
        .. " fov=" .. tostring(camera.CameraComponent.FieldOfView)
        .. " midpoint_constraint_valid=" .. tostring(valid(constraint))
        .. " phase_returned=" .. tostring(entry.camera and entry.camera.phaseReturned == true))
end
local function configureMovement(world, pc)
    local helperClass = loadAsset(BRIDGE)
    local actor = world:SpawnActor(helperClass, {X=0,Y=0,Z=0}, {Pitch=0,Yaw=0,Roll=0})
    assert(valid(actor), "Host movement helper did not spawn")
    actor:SetOwner(pc)
    actor:OSPlusDebug_Configure(pc, world.NetDriver)
    assert(actor.BridgeActive == true and valid(actor.ConfiguredController)
        and actor.ConfiguredController:GetAddress() == pc:GetAddress(), "Host movement helper rejected context")
    entry.movement = true
end
local GOAL_POINT = "/Game/Prometheus/Blueprints/Gameplay/TP_GoalGateSpawnPoint.TP_GoalGateSpawnPoint_C"
local GOAL_WALL = "/Game/Prometheus/Blueprints/Gameplay/Terrain_MovingGoalWall.Terrain_MovingGoalWall_C"
local GOAL_BARRIER = "/Game/Prometheus/Blueprints/Gameplay/Terrain_Breakout_Base.Terrain_Breakout_Base_C"
local CORNER_GOAL_BARRIER = "/Game/Prometheus/Blueprints/Gameplay/Terrain_Breakout_CornerGoal.Terrain_Breakout_CornerGoal_C"

local function goalActorInWorld(actor, world)
    if not valid(actor) or actor:IsActorBeingDestroyed() then return false end
    local level = actor:GetLevel()
    return valid(level) and valid(level.OwningWorld)
        and level.OwningWorld:GetAddress() == world:GetAddress()
end

-- RockExitedSafeZone can dispatch Medals.OnGoalSave without checking Medals.
-- GameMode_Practice lacks GameMode_Game's Medal_Game component. The base
-- event has no Blueprint body, so this receiver never awards match medals.
-- The admitted GameMode owns it until world teardown, including Retry/Reset.
function arenaServices.ensureGoalSaveReceiver(world, gm)
    if not entry or entry.role ~= "host" then return end
    assert(valid(world) and world:GetAddress() == entry.world and goalActorInWorld(gm, world)
        and gm:HasAuthority() and class(gm) == "GameMode_Practice_C", "Practice goal owner changed")
    local base = StaticFindObject("/Script/Prometheus.PMMedalsComponent")
    assert(valid(base), "Practice goal receiver class unavailable")
    local function checkOwner(component)
        assert(valid(component) and component:IsA(base), "Invalid Practice goal receiver")
        local owner = component:GetOwner()
        assert(valid(owner) and owner:GetAddress() == gm:GetAddress(), "Practice goal receiver owner changed")
    end
    local component = gm.Medals
    local origin = "existing"
    if not valid(component) then
        local identity = {Translation={X=0,Y=0,Z=0}, Rotation={X=0,Y=0,Z=0,W=1}, Scale3D={X=1,Y=1,Z=1}}
        component = gm:GetComponentByClass(base)
        local create = not valid(component)
        if create then component = gm:AddComponentByClass(base, true, identity, true) end
        checkOwner(component)
        assert(component:GetClass():GetAddress() == base:GetAddress() and component.bReplicates == false,
            "Unexpected Practice goal receiver configuration")
        gm.Medals = component
        if create then gm:FinishAddComponent(component, true, identity) end
        origin = create and "base" or "reused"
    end
    checkOwner(component)
    local current, native = gm.Medals, gm:GetPMMedalsComponent()
    assert(valid(current) and valid(native) and current:GetAddress() == component:GetAddress()
        and native:GetAddress() == component:GetAddress(), "Practice goal receiver readback failed")
    if not entry.goalSaveReady or origin ~= "existing" then
        log("GOALS save_receiver=" .. origin .. " native_readback=true")
    end
    entry.goalSaveReady = true
end

local function goalVector(value)
    local result = {X=value.X, Y=value.Y, Z=value.Z}
    for _, v in pairs(result) do
        assert(type(v) == "number" and v == v and math.abs(v) < 10000000,
            "Goal marker has an invalid authored location")
    end
    return result
end

local function sameGoalLocation(a, b)
    return math.abs(a.X-b.X) < 0.1 and math.abs(a.Y-b.Y) < 0.1 and math.abs(a.Z-b.Z) < 0.1
end

local function initializeGoalBarrierCache(world, gs, neutralCorner)
    local barrierClass = loadAsset(GOAL_BARRIER)
    local count, teams, states = 0, {[1]=0, [2]=0}, {[1]={}, [2]={}, other={}}
    local cornerCount = 0
    for _, barrier in ipairs(FindAllOf("Terrain_Breakout_Base_C") or {}) do
        if goalActorInWorld(barrier, world) and barrier:IsA(barrierClass) then
            assert(barrier:HasAuthority(), "Goal barrier authority changed")
            local team, state = barrier.AssignedTeam, barrier.TerrainBreakoutState
            assert(type(team) == "number" and type(state) == "number",
                "Authored goal barrier team or state unavailable")
            local bucket = states[team] or states.other
            bucket[state] = (bucket[state] or 0) + 1
            if teams[team] then teams[team] = teams[team] + 1 end
            if neutralCorner and team == 0 and path(barrier:GetClass()) == CORNER_GOAL_BARRIER then
                cornerCount = cornerCount + 1
            end
            count = count + 1
        end
    end
    if neutralCorner then
        -- Corner Pocket has four neutral linked breakouts and no moving gates.
        -- Keep their native team/state and the same cache population/readback;
        -- neither missing actors nor another neutral layout is admitted here.
        assert(count == 4 and cornerCount == 4,
            "Authored Corner Pocket requires four neutral CornerGoal barriers; count=" .. count
            .. " matching=" .. cornerCount .. " team1=" .. teams[1] .. " team2=" .. teams[2])
    else
        assert(count <= 128 and teams[1] > 0 and teams[2] > 0,
            "Authored goal barriers unavailable for both teams")
    end
    local classes = gs.CachedActorClasses
    local originalCount, original, found = classes:GetArrayNum(), {}, false
    assert(originalCount >= 0 and originalCount <= 128, "Native cached actor classes are unbounded")
    for i=1,originalCount do
        local item = unwrap(classes[i])
        assert(valid(item), "Native cached actor class unavailable")
        original[i] = {path=path(item), address=item:GetAddress()}
        found = found or original[i].path == GOAL_BARRIER
    end
    -- Practice's authored list omits the barrier class present in GameState_Game.
    -- The pinned UE4SS supports indexed append, not whole-array assignment.
    if not found then classes[originalCount+1] = barrierClass end
    assert(classes:GetArrayNum() == originalCount + (found and 0 or 1),
        "Native barrier cache class append failed")
    for i, before in ipairs(original) do
        local item = unwrap(classes[i])
        assert(valid(item) and path(item) == before.path and item:GetAddress() == before.address,
            "Native cached actor class changed during append")
    end
    if not found then
        assert(path(unwrap(classes[originalCount+1])) == GOAL_BARRIER,
            "Native barrier cache class did not read back")
    end
    -- This native reset enumerates current world actors and retains its existing
    -- spawn delegate. Do not replay barrier state or match-phase initialization.
    gs:ResetCachedActorMaps()
    local matches, cached = 0, nil
    gs.CachedActorsByClass:ForEach(function(key, value)
        if path(unwrap(key)) == GOAL_BARRIER then
            matches = matches + 1
            cached = unwrap(value).ActorArray:GetArrayNum()
        end
    end)
    assert(matches == 1 and cached == count, "Native barrier cache does not match current world actors")
    local function summarize(bucket)
        local keys, result = {}, {}
        for state in pairs(bucket) do keys[#keys+1] = state end
        table.sort(keys)
        for _, state in ipairs(keys) do result[#result+1] = state .. ":" .. bucket[state] end
        return #result > 0 and table.concat(result, ",") or "none"
    end
    log("GOAL_CACHE class_appended=" .. tostring(not found) .. " classes=" .. classes:GetArrayNum()
        .. " barriers=" .. count .. " team1=" .. teams[1] .. " team2=" .. teams[2]
        .. " team1_states=" .. summarize(states[1]) .. " team2_states=" .. summarize(states[2])
        .. " other_states=" .. summarize(states.other))
    return {count=count, teamOne=teams[1], teamTwo=teams[2], classAppended=not found}
end

local function currentGoalSources(world, gs)
    local markerClass, wallClass = loadAsset(GOAL_POINT), loadAsset(GOAL_WALL)
    local mathLibrary = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
    assert(valid(mathLibrary), "Native class validation unavailable")
    local base, overrides, walls = {}, {}, {}
    local overrideTag = H.FindOrAddFName("GoalGateSpawnOverride")
    for _, marker in ipairs(FindAllOf("TP_GoalGateSpawnPoint_C") or {}) do
        if goalActorInWorld(marker, world) and marker:IsA(markerClass) then
            if marker:ActorHasTag(overrideTag) then
                overrides[#overrides+1] = marker
            else
                base[#base+1] = marker
            end
        end
    end
    -- Exact native selection rule: use all authored override markers if any,
    -- otherwise all ordinary markers. Native only reads spawn fields afterward;
    -- unused base markers cannot veto a complete override layout.
    local markers = #overrides > 0 and overrides or base
    local selected = {}
    local rgmDirection
    if valid(gs) and path(gs.CurrentMapData) == "/Game/Prometheus/DataAssets/GameMapData/GMD_RGM.GMD_RGM" then
        -- Shipping overrides use a signed movement magnitude, not just +/-1.
        -- Preserve only the audited terrain/class/team contracts here.
        local prefix = "/Game/Prometheus/DataAssets/GameTerrainData/RGMTerrains/"
        local authored = {
            [prefix .. "GTD_AboutFaceXL.GTD_AboutFaceXL"] = {0.17, -0.17,
                class="/Game/Prometheus/Blueprints/Gameplay/Terrain_MovingGoalWall_RotatedMovement.Terrain_MovingGoalWall_RotatedMovement_C"},
            [prefix .. "GTD_BackToBackXL.GTD_BackToBackXL"] = {0.6, -0.6, class=GOAL_WALL},
            [prefix .. "GTD_FlippedXL.GTD_FlippedXL"] = {-0.7, 0.7, class=GOAL_WALL},
        }
        rgmDirection = authored[path(gs.CurrentTerrainData)]
    end
    for _, marker in ipairs(markers) do
        assert(marker:HasAuthority(), "Goal marker authority changed")
        local gateClass, team, direction = marker.GoalGateClass, marker.TeamAffiliation, marker.MoveDirection
        assert(valid(gateClass) and mathLibrary:ClassIsChildOf(gateClass, wallClass),
            "Authored goal marker does not select a moving goal-wall class")
        assert(team == 1 or team == 2, "Authored goal marker has no playable team")
        assert(type(direction) == "number" and (math.abs(direction) == 1
            or (#overrides > 0 and rgmDirection and direction == rgmDirection[team]
                and path(gateClass) == rgmDirection.class)),
            "Authored goal marker has an unsupported direction")
        selected[#selected+1] = {marker=marker, path=path(marker), class=path(gateClass),
            team=team, direction=direction, location=goalVector(marker:K2_GetActorLocation())}
    end
    -- Corner Pocket's authored terrain has neutral breakouts and goal volumes but no
    -- moving-gate markers. Native SpawnGoalGates therefore creates no walls.
    -- Keep missing markers an error everywhere else, including unloaded maps.
    local nativeEmpty = #selected == 0 and valid(gs)
        and world:GetFName():ToString() == "GameMapRGM"
        and path(gs.CurrentMapData) == "/Game/Prometheus/DataAssets/GameMapData/GMD_RGM.GMD_RGM"
        and path(gs.CurrentTerrainData) == "/Game/Prometheus/DataAssets/GameTerrainData/RGMTerrains/GTD_CornerGoalXL.GTD_CornerGoalXL"
        and terrainReady(world, gs.CurrentTerrainData)
    assert((#selected > 0 or nativeEmpty) and #selected <= 16,
        "Authored goal markers unavailable or unbounded")
    table.sort(selected, function(a,b) return a.path < b.path end)
    for _, wall in ipairs(FindAllOf("Terrain_MovingGoalWall_C") or {}) do
        if goalActorInWorld(wall, world) and wall:IsA(wallClass) then
            walls[#walls+1] = wall
        end
    end
    assert(not nativeEmpty or #walls == 0, "Corner Pocket contains unexpected moving goal walls")
    return selected, walls, nativeEmpty
end

local function matchGoalWalls(world, gm, selected, walls)
    assert(#walls == #selected, "Partial or duplicate native goal-wall population")
    local used, records = {}, {}
    for _, source in ipairs(selected) do
        local found
        for _, wall in ipairs(walls) do
            local key = path(wall)
            if not used[key] and path(wall:GetClass()) == source.class
                and wall.GateTeam == source.team
                and wall.DefaultMoveDirection == source.direction
                and sameGoalLocation(goalVector(wall.InitialLocation), source.location) then
                assert(not found, "More than one goal wall matches an authored marker")
                assert(wall:HasAuthority() and valid(wall.Owner)
                    and wall.Owner:GetAddress() == gm:GetAddress(), "Goal-wall owner changed")
                found = wall
            end
        end
        assert(found, "An authored marker has no matching initialized goal wall")
        used[path(found)] = true
        records[#records+1] = {marker=source.path, actor=path(found), address=found:GetAddress(),
            class=source.class, team=source.team, direction=source.direction,
            x=source.location.X, y=source.location.Y}
    end
    return records
end

local function initializeNativeGoalWalls(world, gm, gs, receipt)
    assert(valid(world) and valid(gm) and valid(gs) and gm:HasAuthority()
        and goalActorInWorld(gm, world) and goalActorInWorld(gs, world)
        and gs.CurrentMatchPhase == 5, "Goal setup requires the admitted active authority world")
    local selected, walls, neutralCorner = currentGoalSources(world, gs)
    if receipt then
        assert(receipt.world == world:GetAddress() and receipt.gm == gm:GetAddress()
            and receipt.status == "ready", "Goal setup cannot replay an incomplete or old-world attempt")
        local actual = matchGoalWalls(world, gm, selected, walls)
        assert(#actual == #receipt.actors, "Goal population changed after setup")
        for i, row in ipairs(actual) do
            local old = receipt.actors[i]
            assert(row.marker == old.marker and row.actor == old.actor and row.address == old.address,
                "A goal wall was replaced after setup")
        end
        return receipt
    end
    -- Validate the complete existing native set instead of mixing old/new gates.
    -- A complete set may already have been initialized by the game; it is adopted.
    local result = {world=world:GetAddress(), gm=gm:GetAddress(), status="attempted", actors={}}
    local created = {}
    local ok, failure = pcall(function()
        if #walls > 0 then matchGoalWalls(world, gm, selected, walls) end
        result.barriers = initializeGoalBarrierCache(world, gs, neutralCorner)
        if #walls == 0 then
            local gameplay = H.GetGameplayStatics()
            for _, source in ipairs(selected) do
                assert(goalActorInWorld(source.marker, world), "Goal marker retired during setup")
                -- Copy the returned struct before deferred spawning can run
                -- native callbacks; no borrowed native struct spans that call.
                local authored = source.marker:GetTransform()
                local rotation = {X=authored.Rotation.X, Y=authored.Rotation.Y,
                    Z=authored.Rotation.Z, W=authored.Rotation.W}
                for _, component in pairs(rotation) do
                    assert(type(component) == "number" and component == component
                        and math.abs(component) <= 1.001, "Goal marker has an invalid authored rotation")
                end
                local transform = {Translation=goalVector(authored.Translation),
                    Scale3D=goalVector(authored.Scale3D), Rotation=rotation}
                local actor = gameplay:BeginDeferredActorSpawnFromClass(world,
                    source.marker.GoalGateClass, transform, 1, gm)
                assert(goalActorInWorld(actor, world), "Native deferred goal-wall spawn failed")
                -- Record immediately so even a pre-Finish failure is cleaned up.
                created[#created+1] = {actor=path(actor), address=actor:GetAddress()}
                actor.MoveDirection = source.direction
                actor.GateTeam = source.team
                -- Preserve the selected class's authored Ak Gate Open/Close.
                -- GameMode_Game's graph overwrites them from two unassigned
                -- object locals (nil); we intentionally retain native audio.
                local finished = gameplay:FinishSpawningActor(actor, transform)
                assert(goalActorInWorld(finished, world) and finished:GetAddress() == actor:GetAddress(),
                    "Native goal-wall completion failed")
                walls[#walls+1] = finished
            end
        end
        result.actors = matchGoalWalls(world, gm, selected, walls)
        -- Native normal-match phase 5 starts this self-owned barrier-check timer.
        -- Its Tutorial branch deliberately skips it, so Practice starts it once
        -- here. Do not replay ReceiveBeginPlay or the all-ready GameMode event.
        for _, wall in ipairs(walls) do wall:SetTimerToTryOpenGates() end
        result.status = "ready"
    end)
    if not ok then
        result.status = "failed"
        -- Only destroy actors created by this attempt; never touch adopted actors.
        -- Root should retain the failed receipt and end this entry, never retry it.
        for _, record in ipairs(created) do
            pcall(function()
                local actor = StaticFindObject(record.actor)
                if goalActorInWorld(actor, world) and actor:GetAddress() == record.address
                    and valid(actor.Owner) and actor.Owner:GetAddress() == gm:GetAddress() then
                    actor:K2_DestroyActor()
                end
            end)
        end
        return result, tostring(failure)
    end
    return result
end

-- Invoke only after a successful native Practice ResetAll completion in this
-- same admitted world. Native ResetAll resets the breakout barriers, not gates.
-- CloseGate retains the game's animation/replication; the timer is self-owned.
local function resetNativeGoalWalls(world, gm, gs, receipt)
    assert(receipt and receipt.status == "ready" and receipt.world == world:GetAddress()
        and receipt.gm == gm:GetAddress() and gm:HasAuthority() and gs.CurrentMatchPhase == 5,
        "Goal reset requires this entry's active native gates")
    local selected, walls = currentGoalSources(world, gs)
    local actual = matchGoalWalls(world, gm, selected, walls)
    assert(#actual == #receipt.actors, "Goal reset population changed")
    for i, record in ipairs(actual) do
        assert(record.actor == receipt.actors[i].actor and record.address == receipt.actors[i].address,
            "Goal reset actor was replaced")
    end
    for _, wall in ipairs(walls) do
        wall:CloseGate()
        wall:SetTimerToTryOpenGates()
    end
end

initializeGoalWalls = function(world, gm, gs)
    if entry.goals then
        assert(entry.goals.status == "ready", "Goal-wall startup failed; reenter before retrying")
        initializeNativeGoalWalls(world, gm, gs, entry.goals)
        return
    end
    local receipt, problem = initializeNativeGoalWalls(world, gm, gs)
    entry.goals = receipt
    assert(not problem, problem)
    log("GOALS native_markers_initialized=" .. #receipt.actors .. " barrier_timers=true")
    reportGoalState(world, "spawned")
    entry.goalProbeAt = os.time()+3
end
resetGoalWalls = function(world, gm, gs)
    resetNativeGoalWalls(world, gm, gs, entry.goals)
    log("GOALS native_reset_rearmed=" .. #entry.goals.actors)
end
reportGoalState = function(world, trigger)
    if not entry or not entry.goals then return end
    local function vector(value)
        return string.format("%.3f,%.3f,%.3f", value.X, value.Y, value.Z)
    end
    for i, record in ipairs(entry.goals.actors) do
        local ok, problem = pcall(function()
            local wall = StaticFindObject(record.actor)
            assert(goalActorInWorld(wall, world) and wall:GetAddress() == record.address, "Recorded gate is no longer live")
            log("GOAL_VIS trigger=" .. trigger .. " slot=" .. i .. " actor=" .. record.actor
                .. " hidden=" .. tostring(field(wall, "bHidden")) .. " game_hidden=" .. tostring(field(wall, "GameHidden"))
                .. " collision=" .. tostring(field(wall, "CollisionEnabled"))
                .. " opening=" .. tostring(field(wall, "IsCurrentlyOpening"))
                .. " tutorial=" .. tostring(field(wall, "KeepGateVisibleForTutorial"))
                .. " position=" .. vector(wall:K2_GetActorLocation()) .. " initial=" .. vector(wall.InitialLocation)
                .. " scale=" .. vector(wall:GetActorScale3D()) .. " direction=" .. tostring(wall.MoveDirection))
            for _, name in ipairs({"FullDetails", "Meshes_Base", "SM_Arena_GoalGates", "SM_Arena_GoalGates_Glow"}) do
                local component = field(wall, name)
                if valid(component) then
                    local t = component:K2_GetComponentToWorld()
                    local line = "GOAL_COMPONENT slot=" .. i .. " name=" .. name
                        .. " visible=" .. tostring(component:IsVisible())
                        .. " hidden=" .. tostring(field(component, "bHiddenInGame"))
                        .. " position=" .. vector(t.Translation) .. " scale=" .. vector(t.Scale3D)
                    if name == "SM_Arena_GoalGates" or name == "SM_Arena_GoalGates_Glow" then
                        line = line .. " owner_no_see=" .. tostring(field(component, "bOwnerNoSee"))
                            .. " only_owner=" .. tostring(field(component, "bOnlyOwnerSee"))
                            .. " main_pass=" .. tostring(field(component, "bRenderInMainPass"))
                    end
                    local mesh = field(component, "StaticMesh")
                    if valid(mesh) then
                        line = line .. " mesh=" .. tostring(path(mesh))
                        local count = component:GetNumMaterials()
                        assert(type(count) == "number" and count >= 0 and count <= 8, "Unexpected gate material count")
                        for m=0,count-1 do line = line .. " material" .. m .. "=" .. tostring(path(component:GetMaterial(m))) end
                    end
                    log(line)
                else log("GOAL_COMPONENT slot=" .. i .. " name=" .. name .. " unavailable=true") end
            end
        end)
        if not ok then log("GOAL_VIS unavailable slot=" .. i .. " detail=" .. tostring(problem)) end
    end
end

local function beginTravel(role, port)
    local world, pc = context()
    assert(world and world:GetFName():ToString() == "MainMenuMap" and valid(pc) and pc:IsLocalController()
        and not valid(world.NetDriver), "Practice entry requires available Home")
    local matchmaking, _, mode = serviceState(world)
    if assignedTravel or not (queue and queue.homeReady(world, matchmaking, mode)
        or not queue and matchmaking == 1) then return end
    if role == "guest" then
        assert(type(port) == "number" and port >= 1024 and port <= 65535, "Guest proxy port unavailable")
    end
    entry = {role=role, gi=gi(world):GetAddress(), originWorld=world:GetAddress(), originPc=pc:GetAddress(),
        stage="entry_cover", deadline=os.time()+90, guestPort=port, visualPending=true}
    beginLoadingCover(world, "Preparing Practice")
    writeContext()
    log("LOADING entry cover requested before native travel")
end
local function progressEntryCover()
    if not entry or entry.stage ~= "entry_cover" then return end
    assert(os.time() < entry.deadline, "Timed out waiting for Practice entry cover")
    local world, pc = context()
    assert(valid(world) and valid(pc) and world:GetAddress() == entry.originWorld
        and pc:GetAddress() == entry.originPc and gi(world):GetAddress() == entry.gi
        and world:GetFName():ToString() == "MainMenuMap" and not valid(world.NetDriver),
        "Practice entry changed before its loading cover")
    if not loadingCoverShown(world) then return end
    local session = entry
    local function ready()
        local activeWorld, activePC = context()
        if assignedTravel or entry ~= session or session.stage ~= "entry_cover"
            or not valid(activeWorld) or not valid(activePC)
            or activeWorld:GetAddress() ~= session.originWorld or activePC:GetAddress() ~= session.originPc
            or valid(activeWorld.NetDriver) or gi(activeWorld):GetAddress() ~= session.gi then return false end
        local matchmaking, services, mode, stamp, model = serviceState(activeWorld,true)
        if not (queue and queue.homeReady(activeWorld, matchmaking, mode)
            or not queue and matchmaking == 1) then return false end
        if readParty(activeWorld, services).key ~= party.key then return false end
        -- A ready cover can enter on the same pump as the Home click.
        if queue and queue.sync and matchmaking == 2 then
            queue.sync(activeWorld,activePC,party.player,matchmaking,mode,stamp,model,"travel")
        end
        return not assignedTravel and entry == session
    end
    if not ready() then return end
    if entry.role == "host" then
        loadAsset(BRIDGE)
        if not seedHost(world, ready) then return end
        entry.stage, entry.travelIssued = "travel", true
        writeContext()
        H.GetGameplayStatics():OpenLevel(pc, H.FindOrAddFName(MAP), true, "listen")
        log("HOST native listen travel requested")
    else
        local subsystem = StaticFindObject("/Script/Engine.Default__SubsystemBlueprintLibrary")
            :GetGameInstanceSubsystem(world, StaticFindObject("/Script/Prometheus.PMMultiplayerSubsystem"))
        assert(valid(subsystem), "Native client travel subsystem unavailable")
        if not ready() then return end
        expectedJoin = true
        entry.stage, entry.travelIssued = "travel", true
        writeContext()
        local ok, err = pcall(function() subsystem:JoinServerByUrl("127.0.0.1:" .. entry.guestPort) end)
        expectedJoin = false
        assert(ok, err)
        log("GUEST native travel to automatic loopback proxy requested")
    end
end
local function progress(transport)
    if not entry or entry.stage == "active" or entry.stage == "failed" or entry.stage == "returning" then return end
    if entry.stage == "entry_cover" or entry.stage == "map_cover" or entry.stage == "map_travel" then return end
    if os.time() >= entry.deadline then reportReadiness("timeout", true) end
    assert(os.time() < entry.deadline, "Timed out at " .. entry.stage)
    local world, pc = context()
    if not world or not valid(pc) or world:GetFName():ToString() == "MainMenuMap" then return end
    assert(world:GetFName():ToString() == (entry.mapName or "GameMapPractice"), "Travel reached another map")
    entry.arrived = true
    local gs = H.GetGameplayStatics():GetGameState(world)
    if class(pc) ~= "PlayerController_Practice_C" or not valid(pc.PlayerState) or class(gs) ~= "GameState_Tutorial_C"
        or not valid(world.NetDriver) then return end
    if entry.role == "guest" and not valid(world.NetDriver.ServerConnection) then return end
    local gm
    world, pc, gm, gs = admitted()
    if arenaServices.classes and not entry.runtimeClassesPrepared then
        local first=arenaServices.classes.prepare(world,pc)
        entry.runtimeClassesPrepared=true
        if first then log("PRESENTATION helper classes retained for game instance")end
        -- Move the optional class lookup under the entry cover. The runtime
        -- still validates it at first use and creates actors only on demand.
        if entry.role=="host" and botRulesFactory then
            local ok,why=pcall(arenaServices.classes.prepareBotRules,world,pc)
            if not ok then log("BOT_RULE class warmup deferred: "..tostring(why)) end
            world,pc,gm,gs=admitted()
        end
    end
    if not entry.world then
        entry.world, entry.pc, entry.driver = world:GetAddress(), pc:GetAddress(), world.NetDriver:GetAddress()
        entry.stage = "terrain"
        log("ADMITTED role=" .. entry.role .. " controller=" .. class(pc) .. " driver=" .. class(world.NetDriver))
        if entry.role == "host" then state.stage = "listening" writeContext() end
    end
    -- The stage label alone cannot identify which later prerequisite returned.
    reportReadiness("progress", false)
    if not valid(gs.CurrentTerrainData) or not pc:IsInPracticeGameMode() then return end
    if not terrainReady(world, gs.CurrentTerrainData) then return end
    if entry.role == "host" and not entry.goalSaveReady then arenaServices.ensureGoalSaveReceiver(world, gm) end
    if entry.role=="host" and coreSpawnFactory and not entry.coreServePrepared then
        if coreSpawn then coreSpawn:stop() end
        coreSpawn=coreSpawnFactory.new(function()
            assert(entry and entry.role=="host" and not entry.configurationFailed and not entry.menuExitRequested
                and entry.stage~="failed" and entry.stage~="returning" and entry.stage~="map_travel",
                "Core serve admission ended")
            local w,p,g,s=admitted()
            return w,p,g,s,state.revision
        end,state.revision)
        coreSpawn:prepare()
        entry.coreServePrepared=true
        local serving=coreSpawn:status()
        log("CORE_SERVE prepared count="..tostring(serving.count).." terrain="..tostring(serving.terrain))
    end
    if entry.role == "host" and not ensureArenaAudio(world, gs) then entry.stage = "arena_audio" return end
    if entry.mapSelection and not restoreMapPlayer(world, pc, gm, gs) then return end
    if not entry.mapSelection and not entry.characterRequested and not valid(pc.Pawn) then
        entry.characterRequested = true
        local character = loadAsset(CHARACTER)
        if entry.role == "host" and (not parity or #party.members~=1) then
            local defaultSkin = gi(world):GetDefaultSkinDataForCharacter(character)
            assert(valid(defaultSkin), "Native default skin unavailable")
            pc.PlayerState.ChosenSkinData = defaultSkin
        end
        pc:PracticeModeRequestChosenCharacter_Server(character)
        entry.stage = "pawn"
        log("CHARACTER native local-controller Practice request")
    end
    if not readyPawn(pc) then return end
    if assetWarmup and assetWarmup.beginContent then
        if not entry.catalogAssets then
            entry.catalogAssets=assetWarmup.beginContent(world,pc,state.revision)
            log("ASSETS preparing catalogs count="..entry.catalogAssets.count)
        end
        if not entry.catalogAssets.ready then
            entry.stage="catalog_assets"
            if not assetWarmup.poll(entry.catalogAssets,world,pc) then return end
            log("ASSETS catalogs ready count="..entry.catalogAssets.count)
        end
    end
    if assetWarmup and entry.role == "host" then
        if entry.assets and (entry.assets.world ~= world:GetAddress()
            or entry.assets.controller ~= pc:GetAddress()) then
            assetWarmup.retire(entry.assets,world,pc)
            entry.assets = nil
        end
        if not entry.assets then
            entry.assets = assetWarmup.begin(world,pc,pc.PlayerState.ChosenCharacterData,
                pc.PlayerState.ChosenSkinData,state.revision)
            log("ASSETS preparing character=" .. entry.assets.character .. " count=" .. entry.assets.count)
        end
        if not entry.assets.ready then
            entry.stage = "character_assets"
            if not assetWarmup.poll(entry.assets,world,pc) then return end
            log("ASSETS ready count=" .. entry.assets.count .. " seconds=" .. string.format("%.3f",entry.assets.seconds))
        end
    end
    if entry.role == "host" and gs.CurrentMatchPhase == 0 and not entry.phaseRequested then
        entry.stage = "party"
        if not hostPartyReady(world, pc, gs, transport) then return end
        entry.phaseRequested = true
        gm:RequestNewMatchPhase(5)
        log("HOST native InGame phase requested once after entire party ready")
    end
    if gs.CurrentMatchPhase ~= 5 then entry.stage = "phase" return end
    if not entry.arenaServicesPrepared then
        -- A phase change may have refreshed native component references.
        if entry.role == "host" then arenaServices.ensureGoalSaveReceiver(world, gm) end
        for name,factory in pairs(arenaServices.factories)do
          if name~="obscura"or entry.role=="host"then
            local service=arenaServices.active[name]
            if not service then
                service=factory.new(function()
                    assert(entry and not entry.configurationFailed and not entry.menuExitRequested
                        and entry.stage~="failed" and entry.stage~="returning" and entry.stage~="map_travel",
                        "Arena preparation admission ended")
                    local w,p,g,s=admitted();return w,p,g,s,state.revision
                end,state.revision)
                arenaServices.active[name]=service
            end
            if service:prepare()==false then entry.stage="arena_presentation";return end
          end
        end
        entry.arenaServicesPrepared=true
    end
    if entry.role == "host" and initializeGoalWalls then initializeGoalWalls(world, gm, gs) end
    if not refreshCamera(world, pc, gs) then entry.stage = "camera" return end
    if entry.role == "host" and not entry.movement then configureMovement(world, pc) end
    if entry.mapSelection then
        -- Phase, goals and camera callbacks run after the earlier restoration.
        -- Confirm their native work did not replace the promised selections.
        if not restoreMapPlayer(world, pc, gm, gs) then return end
        local selected = entry.mapSelection
        if entry.role=="host" and not restoreMapBots(world, pc, gm, gs) then entry.stage = "map_bots" return end
        -- Core spawn immediately awards experience and starts its earning timer.
        -- Finish exact player/bot/Overtime restoration before enabling either;
        -- no restoration callback may remain pending after this native award.
        if entry.role=="host" and selected.hadCore and not selected.coreRestored then
            selected.coreRestored = true
            pc:PracticeModeSpawnRock_Server()
            assert(valid(gs.CurrentRock) and valid(gm.CurrentRock)
                and gs.CurrentRock:GetAddress() == gm.CurrentRock:GetAddress(), "Native Core did not return after map travel")
        end
        log("MAP full_arena_ready=" .. selected.id .. " world=" .. entry.mapName
            .. " driver_preserved=true selections_restored=true core=" .. tostring(selected.hadCore)
            .. " bots=" .. #(selected.bots or {}) .. " role="..entry.role)
        entry.libraryPreview=selected.libraryPreview
        entry.mapSelection = nil
    end
    entry.stage, state.stage = "active", "active"
    reportReadiness("active", true)
    log("ACTIVE role=" .. entry.role .. " pawn=" .. class(pc.Pawn) .. (M.diagnostics==true and "; F6 snapshot" or "") .. "; native menu owns Core and exit")
end
local function restorePracticeSelections(world, allowPendingBootstrap)
    if not entry or not entry.previous or not valid(world)
        or gi(world):GetAddress() ~= entry.gi then return false end
    -- A queued local/seamless travel still needs the configuration it was
    -- given. Restore after its superseding native Join, or confirmed Home.
    if entry.handoffBootstrapPending and not allowPendingBootstrap then return false end
    local instance = gi(world)
    for i, spec in ipairs(selections) do
        local saved = entry.previous[i]
        if saved and saved.written then
            local expected = ((entry.selectionPaths or {})[i] or spec[3])
            if path(instance[spec[1]]) == expected then
                instance[spec[1]] = saved.path and loadAsset(saved.path) or nil
                assert(path(instance[spec[1]]) == saved.path, "Previous Practice selection restoration failed")
            end
            -- A native change releases our ownership too. Never restore this
            -- old receipt later if an official match happens to select it again.
            saved.written = false
        end
    end
    return true
end
local function restoreHandoffSelections(world, allowPendingBootstrap)
    local ok, problem = pcall(restorePracticeSelections, world, allowPendingBootstrap)
    if not ok and entry and tostring(problem) ~= entry.selectionRestoreProblem then
        entry.selectionRestoreProblem = tostring(problem)
        log("QUEUE selection restoration unavailable: " .. tostring(problem))
    end
end
local function restoreHome(world)
    if not entry or world:GetFName():ToString() ~= "MainMenuMap" or valid(world.NetDriver) then return end
    releaseLoadingCover("Home restored")
    restoreLoadingHold("Home restored")
    restorePracticeSelections(world, true)
    entry = nil
    log("HOME test ended; native party preserved")
end
-- Cancellation may occur before the destination world exists. Retire transport
-- immediately, then allow one Home request only on this entry's actual Practice
-- arrival. An observed official Join or found/assigned service cancels it.
local function returnHomeIfOwned(world, pc)
    if not entry or assignedTravel or not valid(pc) then return end
    if world:GetFName():ToString() == "MainMenuMap" and not valid(world.NetDriver) then
        -- A guest's pending connection can leave source Home visible. Cancel
        -- this entry with the normal native Home travel, rather than forgetting
        -- it while its pending connection can still complete. Wait for a fresh
        -- Home world before retiring the entry, even after issuing this return.
        if not entry.travelIssued or entry.arrived or world:GetAddress() ~= entry.originWorld then
            restoreHome(world)
        elseif not entry.homeRequested and world:GetAddress() == entry.originWorld
            and pc:GetAddress() == entry.originPc and gi(world):GetAddress() == entry.gi
            and practiceQueueState(world) then
            entry.homeRequested, entry.stage = true, "returning"
            StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics"):GoToMainMenu(pc)
            log("CANCEL native Home return supersedes this entry's pending travel")
        end
        return
    end
    if entry.homeRequested or os.time() > (entry.cancelDeadline or 0) then return end
    if not ARENAS[world:GetFName():ToString()] or class(pc) ~= "PlayerController_Practice_C"
        or not pc:IsLocalController() or gi(world):GetAddress() ~= entry.gi then return end
    entry.arrived = true
    if entry.world and (entry.world ~= world:GetAddress() or entry.pc ~= pc:GetAddress()) then
        -- A cancelled seamless change may finish after the old controller died.
        local transition = entry.mapSelection
        if not transition or world:GetFName():ToString() ~= transition.level
            or not valid(world.NetDriver) or world.NetDriver:GetAddress() ~= transition.driver then return end
    end
    if not practiceQueueState(world) then return end
    entry.homeRequested, entry.stage = true, "returning"
    StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics"):GoToMainMenu(pc)
    log("EXIT admitted Practice return requested once")
end
function M.start()
    local world, pc = context()
    assert(world and world:GetFName():ToString() == "MainMenuMap" and valid(pc) and pc:IsLocalController()
        and not valid(world.NetDriver), "Party Practice starts from Home outside native match travel")
    assert(not entry and party and party.player == party.leader, "Only the native party leader starts this test from Home")
    assert(#party.members >= 1 and #party.members <= 3, "Practice requires the current native party roster")
    assert(state.stage == "home", "Restart the test only after the previous transport stopped")
    if state.requested then return end
    local matchmaking, services, mode = serviceState(world)
    assert(not assignedTravel and (queue and queue.homeReady(world, matchmaking, mode)
        or not queue and matchmaking == 1), "Matchmaking changed before Practice entry")
    assert(readParty(world, services).key == party.key and not assignedTravel,
        "Native party changed before Practice entry")
    state.requested = true
    local ok, why = pcall(function()
        assert(writeContext(), "Transport context directory unavailable")
        launchHelper()
    end)
    if not ok then
        state.requested = false
        writeContext()
        error(why, 0)
    end
    log("START requested; waiting for Steam host readiness")
end
function M.exit()
    disarm("explicit Practice exit")
    local world, pc = context()
    if not world or not valid(pc) then return end
    returnHomeIfOwned(world, pc)
end
function M.spawnCore()
    M.requireSetupReleased()
    local _, pc, gm, gs = admitted()
    assert(entry.role == "host" and entry.stage == "active" and not entry.mapSelection and not entry.visualPending,
        "Only an active host outside map loading creates the test Core")
    if valid(gs.CurrentRock) or valid(gm.CurrentRock) then log("CORE already exists") return end
    pc:PracticeModeSpawnRock_Server()
    log("CORE native host spawn requested once")
end
-- Mutations always run on the host. Remote targets come only from a native
-- owner-only control actor, never from a player id supplied in a request.
local function configurationContext(targetPC)
    local world, localPC, gm, gs = admitted()
    local pc = targetPC or localPC
    assert(entry.stage == "active" and entry.role == "host", "Practice changes require the host")
    assert(valid(pc) and class(pc)=="PlayerController_Practice_C"
        and valid(pc:GetWorld()) and pc:GetWorld():GetAddress()==world:GetAddress(), "Configuration controller left Practice")
    assert(not entry.configurationFailed and not entry.characterSelection and not entry.botSelection and not entry.botSpawn and not entry.botRemoval and not entry.mapSelection and not entry.visualPending
        and gs.CurrentMatchPhase == 5 and readyControlledPawn(pc),
        "Configuration requires a ready living player; reenter after a failed change")
    local ps, pawn = pc.PlayerState, pc.Pawn
    assert(ps:HasAuthority() and not ps:IsABot() and valid(ps:GetOwner())
        and ps:GetOwner():GetAddress()==pc:GetAddress() and pc:HasAuthority() and pawn:HasAuthority()
        and valid(pawn:GetController()) and pawn:GetController():GetAddress() == pc:GetAddress(),
        "Configuration player authority/ownership mismatch")
    return world, pc, gm, gs, ps, pawn
end
local function localSelectionContext()
    local world,pc,gm,gs=admitted()
    assert(entry.stage=="active" and not entry.configurationFailed and not entry.characterSelection and not entry.botSelection and not entry.botSpawn and not entry.botRemoval
        and not entry.mapSelection and not entry.visualPending and gs.CurrentMatchPhase==5 and readyPawn(pc),
        "Practice selection requires a ready local player")
    return world,pc,gm,gs,pc.PlayerState,pc.Pawn
end
local function playerConfiguration(pc)
    assert(valid(pc.Player),"Practice configuration connection unavailable")
    entry.playerConfigurations=entry.playerConfigurations or {}
    local key=pc.Player:GetAddress()
    entry.playerConfigurations[key]=entry.playerConfigurations[key] or {}
    return entry.playerConfigurations[key]
end

local function currentCatalog(world)
    local library = StaticFindObject("/Script/Prometheus.Default__PMUISubsystemBase")
    local subsystem, model = library:GetUISubsystem(world), library:GetUIDataModel(world)
    assert(valid(subsystem) and valid(model) and valid(subsystem.UIDataModel)
        and subsystem.UIDataModel:GetAddress() == model:GetAddress() and valid(model.Catalog),
        "Current Practice catalog unavailable")
    return model.Catalog
end

local function refreshLocalHud(world, pc, gs)
    if not practiceUI or gs.CurrentMatchPhase ~= 5 or not readyPawn(pc)
        or not valid(pc.PlayerState.ChosenCharacterData) then return end
    local ps, host = pc.PlayerState, entry.role == "host"
    assert(pc:IsLocalController() and ps:IsLocalPlayer() and valid(ps:GetOwner())
        and ps:GetOwner():GetAddress() == pc:GetAddress()
        and ((host and pc:HasAuthority() and ps:HasAuthority() and gs:HasAuthority())
            or (entry.role == "guest" and not pc:HasAuthority() and not ps:HasAuthority() and not gs:HasAuthority())),
        "Native HUD readiness player ownership or authority mismatch")
    local pawnPath = path(pc.Pawn)
    if host and entry.hudPawn == pawnPath then return end
    local previousReady = entry.hudReadyPawn
    if not host then entry.hudReadyPawn, entry.hudReadyPlayerState = nil, nil end
    local menu, buttons = practiceUI.nativeHud(world, pc, ps)
    if not valid(menu) or #buttons == 0 then return end
    if not host then
        -- Guests receive native initialization/ability notifications through
        -- replication. Only read their current HUD; the host repair below also
        -- resets network telemetry and must never be replayed on a guest.
        if not valid(menu.AbilitiesVisualSwitcher) or menu.bAbilityButtonsHidden ~= false then return end
        for _, button in ipairs(buttons) do
            if not valid(button) or not valid(button.PlayerState)
                or button.PlayerState:GetAddress() ~= ps:GetAddress() then return end
        end
        entry.hudPawn, entry.hudReadyPawn, entry.hudReadyPlayerState = pawnPath, pawnPath, path(ps)
        if previousReady ~= pawnPath then
            log("HUD guest native readiness observed pawn=" .. pawnPath .. " ability_state_matches=" .. #buttons .. "/" .. #buttons)
        end
        return
    end
    assert(valid(menu.AbilitiesVisualSwitcher), "Current native Practice ability switcher is unavailable")
    local menuPath, menuAddress, buttonCount = path(menu), menu:GetAddress(), #buttons
    local function sameSurface(widget)
        return valid(widget) and path(widget) == menuPath and widget:GetAddress() == menuAddress
            and path(pc.Pawn) == pawnPath
    end
    -- Same bounded notification used by the tested standalone HUD adapter.
    -- It also resets native network telemetry; it is not a UI-only function.
    -- Record before dispatch so a failed call is not replayed every tick.
    -- See docs/learnings/practice-ui-runtime-attachment-and-callback-abort.md.
    entry.hudPawn, entry.hudReadyPawn, entry.hudReadyPlayerState = pawnPath, nil, nil
    pc:CheckForCharacterInitialized()
    menu, buttons = practiceUI.nativeHud(world, pc, pc.PlayerState)
    assert(sameSurface(menu), "Native HUD changed during readiness notification")
    if menu.bAbilityButtonsHidden then
        menu["Try Show Ability Buttons"](menu)
        menu, buttons = practiceUI.nativeHud(world, pc, pc.PlayerState)
    end
    assert(sameSurface(menu) and #buttons == buttonCount, "Native HUD changed while showing ability buttons")
    local matches = 0
    for _, button in ipairs(buttons) do
        if valid(button) and valid(button.PlayerState)
            and button.PlayerState:GetAddress() == pc.PlayerState:GetAddress() then matches = matches + 1 end
    end
    assert(sameSurface(menu) and not menu.bAbilityButtonsHidden
        and matches == buttonCount, "Native Practice ability HUD is not ready after notification")
    entry.hudReadyPawn, entry.hudReadyPlayerState = pawnPath, path(ps)
    log("HUD native character readiness forwarded pawn=" .. pawnPath
        .. " ability_state_matches=" .. matches .. "/" .. buttonCount)
end

-- U1 injects the production UI adapter into this isolated test. The UI owns no
-- transport and receives fresh engine references for this callback only.
function M.uiContext()
    if not entry or entry.stage ~= "active" or assignedTravel then return nil end
    local world, pc, _, gs = admitted()
    if entry.stage ~= "active" or gs.CurrentMatchPhase ~= 5
        or not valid(pc.PlayerState) then return nil end
    local ps = pc.PlayerState
    assert(ps:IsLocalPlayer() and valid(ps:GetOwner()) and ps:GetOwner():GetAddress() == pc:GetAddress(),
        "Practice UI player ownership mismatch")
    local pawn = pc.Pawn
    local mapReady = not entry.configurationFailed and not entry.mapSelection and terrainReady(world, gs.CurrentTerrainData)
    local ready = not entry.configurationFailed and mapReady and readyPawn(pc)
        and valid(pawn:GetController()) and pawn:GetController():GetAddress() == pc:GetAddress()
    local selection = entry.characterSelection
    if selection then
        if ready and not selection.preparingAssets and path(pawn) ~= selection.previousPawnPath and valid(ps.ChosenCharacterData)
            and text(ps.ChosenCharacterData:GetCharacterId()) == selection.id then
            if entry.pendingAssets then
                assert(path(ps.ChosenSkinData) == entry.pendingAssets.skin,
                    "Selected skin changed after asset preparation")
                assetWarmup.retire(entry.assets,world,pc)
                entry.assets, entry.pendingAssets = entry.pendingAssets, nil
            end
            entry.characterSelection = nil
            log("UI character initialized=" .. selection.id)
        elseif os.time() >= selection.deadline then
            if entry.pendingAssets then
                assetWarmup.retire(entry.pendingAssets,world,pc)
                entry.pendingAssets = nil
            end
            entry.characterSelection, entry.configurationFailed, ready = nil, true, false
            log("UI character initialization timed out; configuration disabled until reentry")
        else ready = false end
    end
    local host = entry.role == "host" and ps:HasAuthority()
    local solo = host and #party.members == 1 and world.NetDriver.ClientConnections:GetArrayNum() == 0
    local requestRejected=entry.networkRejected~=nil
    entry.networkRejected=nil
    local normalFormat = loadAsset("/Game/Prometheus/DataAssets/GameFormatData/GFD_Normal.GFD_Normal")
    if not entry.mapIdentifiersLogged then
        entry.mapIdentifiersLogged = true
        local ok, identifiers = pcall(function()
            return "format_type=" .. tostring(normalFormat.FormatType)
                .. " format=" .. text(normalFormat:GetIdentifierString())
                .. " terrain=" .. text(gs.CurrentTerrainData:GetIdentifierString())
        end)
        log("MAP native_identifiers " .. (ok and identifiers or "unavailable; asset-name keys are used"))
    end
    local setupHeld=M.setupHeld()
    -- Local level, team and awakening edits share the same ready channel.
    local personal=ready and not entry.visualPending and not entry.botSpawn and not entry.botSelection
        and not entry.botRemoval and (host or network and network.ready()) or false
    return {world=world, pc=pc, ps=ps, revision=state.revision, ready=ready, pawnPath=path(pawn),setupHeld=setupHeld,
        requestRejected=requestRejected,host=host,
        libraryPreviewPending=entry.libraryPreview~=nil and not entry.visualPending,
        characterHudReady=ready and entry.hudReadyPawn == path(pawn) and entry.hudReadyPlayerState == path(ps),
        canCharacter=ready and (host or not setupHeld) and not entry.visualPending and not entry.botSpawn and not entry.botSelection and not entry.botRemoval,
        canAwakening=personal,canPersonal=personal,
        canMap=host and ready and not entry.visualPending and not entry.botSpawn and not entry.botSelection and not entry.botRemoval and (solo or network and network.ready()),
        canQueue=queue ~= nil and host and party.player == party.leader,
        canManageShared=host and ready and not entry.visualPending and not entry.botSpawn and not entry.botSelection and not entry.botRemoval,
        mapReady=mapReady, mapData=mapReady and gs.CurrentTerrainData or nil, mapId=valid(gs.CurrentTerrainData) and text(gs.CurrentTerrainData:GetFName()) or nil,
        normalFormat=normalFormat,
        catalog=currentCatalog(world),
        trainingSetup=loadAsset("/Game/Prometheus/DataAssets/SharedGameData/TrainingsSetup.TrainingsSetup")}
end

function M.controlContext()
    assert(entry and not assignedTravel and not entry.configurationFailed,"Practice controls unavailable")
    local world,pc,gm,gs=admitted()
    return world,pc,gm,gs,entry.role,state.revision
end
function M.ensureControls()
    assert(controlsModule,"Practice controls not included")
    local world,pc=M.controlContext()
    local scope=state.revision..":"..world:GetAddress()..":"..pc:GetAddress()
    if not controls or controlsScope~=scope then
        if controls then controls:stop() end
        controls=controlsModule.new({context=M.controlContext,valid=valid,findStatic=M.findStatic,log=log,resolveCharacter=function(id)
            local w=context()
            local character,_,problem=require("practice_catalog").resolveCharacter(id,currentCatalog(w))
            assert(character,problem)
            local skin=gi(w):GetDefaultSkinDataForCharacter(character)
            assert(valid(skin),"Default bot skin unavailable")
            return character,skin
        end,resolveAwakening=function(id)
            local setup=loadAsset("/Game/Prometheus/DataAssets/SharedGameData/TrainingsSetup.TrainingsSetup")
            return require("practice_catalog").resolveAwakening(id,setup,entry.contentRotation)
        end,resolveBotBehavior=function()
            return loadAsset("/Game/Prometheus/AI/BT_Zombie.BT_Zombie")
        end})
        controlsScope=scope
    end
    return controls
end
local function observeTrainingDeparture(controllerValue,requestedValue)
    if not entry or entry.stage~="active" or entry.role~="host" or assignedTravel
        or entry.configurationFailed then return end
    local controller,requested=unwrap(controllerValue),unwrap(requestedValue)
    if not valid(controller) or class(controller)~="PlayerController_Practice_C"
        or not controller:HasAuthority() or not valid(requested)
        or not requested:IsA(StaticFindObject("/Script/Prometheus.PMCharacterData")) then return end
    local ok,problem=pcall(function()
        local world=admitted()
        if not valid(controller:GetWorld()) or controller:GetWorld():GetAddress()~=world:GetAddress()
            or not readyControlledPawn(controller) then return end
        local ps=controller.PlayerState
        -- PossessedBy rebuilds the same PS's native training list. Capture and
        -- retire the old instances before the native RPC destroys that pawn.
        -- The native RPC also rebuilds when the requested character is unchanged.
        -- The adapter validates host/local or exact connected guest ownership.
        M.ensureControls():retireTrainingEffects(ps)
    end)
    if not ok then
        entry.configurationFailed=true
        log("AWAKENING character retirement unavailable: "..tostring(problem))
    end
end
function M.setupSnapshot()
    local snapshot=M.ensureControls():snapshot()
    local bots=0
    local busy=entry.botSpawn~=nil or entry.botSelection~=nil or entry.botRemoval~=nil or entry.characterSelection~=nil
    snapshot.canManageShared=snapshot.canManageShared and not busy
    snapshot.pending=snapshot.pending or busy
    for _,row in ipairs(snapshot.roster) do
        if row.isBot then bots=bots+1 end
        if row.isBot and entry.botNames and entry.botNames[row.token]then
            row.customName=entry.botNames[row.token]
            row.name=row.customName
        end
        if busy then row.canEdit=false end
        local asset=row.characterPath and StaticFindObject(row.characterPath)
        if valid(asset) and asset:IsA(StaticFindObject("/Script/Prometheus.PMCharacterData"))
            and text(asset:GetCharacterId())==row.characterId then
            row.characterName=text(asset.InGameName)
            -- Same-callback native UI handoff only; the projection stores
            -- scalar signatures and BP owns loading/rendering its soft icon.
            row.characterData=asset
        end
    end
    snapshot.defaultBotTeam=entry.defaultBotTeam or 2
    snapshot.newBotToken=entry.lastCreatedBot
    snapshot.canSpawnBots=snapshot.canManageShared and bots<6 and #snapshot.roster<12
        and not entry.botSpawn and not entry.botSelection
    snapshot.status=entry.botSetupStatus or (bots>=6 and "Six bots are already in Practice"
        or #snapshot.roster>=12 and "The participant limit has been reached" or "Choose a character, team and floor position")
    return snapshot
end
function M.setupGeneration() return M.ensureControls().generation..":"..(entry.botSpawnGeneration or 0) end
-- A bot sequence may run outside Retry, on an ability or movement event.
-- Share static reflection lookups only until this dispatch unwinds.
function M.runBotEvent(dispatch)
    if arenaServices.retryLookups then return pcall(dispatch)end
    local started=os.clock()
    arenaServices.retryLookups={}
    local ok,why=pcall(dispatch)
    arenaServices.retryLookups=nil
    local now=os.clock()
    if now-started>=0.05 and entry and now>=(entry.nextSlowBotLog or 0)then
        entry.nextSlowBotLog=now+1
        log(string.format("PERF bot_event work_ms=%.2f completed=%s",(now-started)*1000,tostring(ok)))
    end
    return ok,why
end
function M.ensureBotRules()
    assert(botRulesFactory,"Bot rule controls are not included in this build")
    local world,pc,_,_,role=M.controlContext()
    assert(role=="host"and entry.stage=="active"and not entry.visualPending and not entry.mapSelection
        and not entry.characterSelection and not entry.botSelection and not entry.botSpawn and not entry.botRemoval,"Bot rule controls are busy")
    local scope=state.revision..":"..world:GetAddress()..":"..pc:GetAddress()..":"..party.key
    if not botRules or botRulesScope~=scope then
        if botRules then botRules:stop("Practice scope changed")end
        botRules=botRulesFactory.new({context=M.controlContext,controls=M.currentControls,valid=valid,loadClass=loadAsset,runEvent=M.runBotEvent,
            instance=gi,partyIdentity=function()return assert(party and party.key,"Native party is unavailable")end,log=log})
        botRulesScope=scope
    end
    return botRules
end
-- Each adapter operation re-admits the world through controlContext.
-- Avoid an additional admission just to fetch that same Lua adapter.
function M.currentControls()
    return controls or M.ensureControls()
end
function M.botRuleGeneration(rosterGeneration)
    return (botRules and botRules.generation or 0)..":"..(rosterGeneration or M.setupGeneration())
end
-- Use identical defaults on capture and restore. A partially populated
-- editor row must round-trip without creating an artificial unsaved edit.
function M.scenarioRuleSettings(spec)
    local slots={[1]=0,[3]=1,[2]=2,[4]=3}
    return {actionSlot=slots[spec.action_slot],target=spec.target_kind=="core" and 1 or spec.target_kind=="point" and 2 or 0,
        trigger=spec.trigger_kind=="ability" and 2 or spec.trigger_kind=="core_enter" and 3 or spec.trigger_kind=="core_exit_warning" and 4 or 0,
        triggerSlot=slots[spec.trigger_slot] or 0,delay=spec.delay,reactionMs=math.floor(spec.delay*1000+.5),
        exitLeadMs=math.floor((spec.exit_lead or .15)*1000+.5),ai=spec.ai}
end
function M.captureScenarioRules(starting)
    local invalid={}
    for token in pairs(entry.botRuleErrors or {})do invalid[#invalid+1]=token end
    table.sort(invalid)
    if invalid[1] then
        local token=invalid[1]
        local problem=entry.botRuleErrors[token]
        -- Keep the exact identity outside the diagnostic string. Preflight
        -- must not alter the scene or the accepted recipes to explain failure.
        entry.scenarioFailure={revision=state.revision,partyKey=party.key,botToken=token,
            reason="sequence_after_character_change",problem=problem}
        error("Review this bot's sequence before starting: "..problem)
    end
    local runtime=M.ensureBotRules()
    local specs=runtime:captureRules()
    local needsCore=false
    if starting==true and #specs>0 then
        -- Start prepares the native Core after
        -- validating every recipe, before binding range observers.
        local ready,required=runtime:validateStart(specs,true)
        assert(ready,"Bot sequence is not ready")
        needsCore=required==true or #specs>0
    end
    for _,spec in ipairs(specs)do
        local settings=entry.botRuleSettings and entry.botRuleSettings[spec.bot_token]
        spec.ui=M.scenarioRuleSettings(spec)
        if settings then
            -- Only the active policy reaches the executor. Keep the suspended
            -- script on the UI side of the snapshot across Start and Retry.
            if (settings.ai or 0)>0 then
                spec.ui.steps={}
                for i,step in ipairs(settings.steps or {})do
                    local detached={}
                    for key,value in pairs(step)do
                        if key=="point" then detached[key]={x=value.x,y=value.y,z=value.z}
                        else detached[key]=value end
                    end
                    spec.ui.steps[i]=detached
                end
            end
            for _,field in ipairs({"actionSlot","target","trigger","triggerSlot","delay","reactionMs","exitLeadMs","ai","aiReactionMs"})do
                if settings[field]~=nil then spec.ui[field]=settings[field]end
            end
        end
    end
    return specs,needsCore
end
function M.restoreScenarioRules(specs,arm)
    local _,generation=M.ensureBotRules():restoreRules(specs,arm)
    local settings,points={},{}
    for _,spec in ipairs(specs)do
        local row=M.scenarioRuleSettings(spec)
        row.steps=spec.steps
        if spec.ui then for field,value in pairs(spec.ui)do row[field]=value end end
        settings[spec.bot_token]=row
        if spec.point then points[spec.bot_token]={x=spec.point.x,y=spec.point.y,z=spec.point.z}end
    end
    entry.botRuleSettings,entry.botRulePoints,entry.botRuleErrors=settings,points,nil
    return true,generation
end
function M.setupHeld()
    if savedSetup.runtime then
        local snapshot=savedSetup.runtime:snapshot()
        if snapshot.waiting==true or snapshot.cleanupPending==true then return true end
    end
    -- Guests observe the host's replicated native pause; they do not own a
    -- saved-setup runtime. Guard native character RPCs before sending them.
    if entry and entry.role=="guest" then
        local world=admitted()
        return H.GetGameplayStatics():IsGamePaused(world)==true
    end
    return false
end
function M.queueChanging()
    local status=queue and queue.snapshot and queue.snapshot()
    return status and status.busy and (not status.recovering or (status.pending or "")~="")
end
function M.requireSetupReleased()
    assert(not entry or not entry.botRemoval,"A bot is being removed")
    if savedSetup.runtime then
        local snapshot=savedSetup.runtime:snapshot()
        assert(snapshot.cleanupPending~=true,"Practice reset cleanup is pending; select Start to resume Practice")
        assert(snapshot.busy~=true,"A Practice setup action is already running")
    end
    -- An owned setup pause permits edits. Native async replacement uses
    -- prepareSetupChange below, then returns to pause after readiness.
end
function M.prepareSetupChange()
    M.requireSetupReleased()
    if savedSetup.runtime and savedSetup.runtime:snapshot().waiting then
        savedSetup.resumeAfterChange=savedSetup.runtime:suspendEdit()==true
    end
end
function M.finishSetupChange()
    if not savedSetup.resumeAfterChange or not entry or entry.stage~="active" or assignedTravel
        or entry.visualPending or entry.characterSelection or entry.botSelection or entry.botSpawn or entry.botRemoval then return end
    local runtime=M.ensureScenario()
    runtime:edit();savedSetup.resumeAfterChange=nil
end
function M.queueRequest(mode)
    M.requireSetupReleased()
    return assert(queue,"Practice queue unavailable").request(mode)
end
function M.queueCancel()
    M.requireSetupReleased()
    return assert(queue,"Practice queue unavailable").cancel()
end
function M.openFriends(revision)
    assert(revision==state.revision and entry and entry.stage=="active" and not assignedTravel,
        "Friends are unavailable during travel")
    local world,pc=admitted()
    local router=StaticFindObject("/Script/OdyUI.OdyUIRouter:GetUIRouter")(
        StaticFindObject("/Script/OdyUI.Default__OdyUIRouter"),world)
    assert(valid(router)and valid(router:GetOwningPlayer())and router:GetOwningPlayer():GetAddress()==pc:GetAddress(),
        "Native Friends menu is unavailable")
    local data=loadAsset("/Game/Prometheus/UI/OutOfGame/Menus/MenuData/MenuData_Social.MenuData_Social")
    assert(text(data.MenuId)=="social","Native Friends menu changed")
    local menu=router:FindMenuByData(data)
    if not valid(menu)then menu=router:CreateMenu(data)end
    assert(valid(menu)and valid(menu:GetOwningPlayer())and menu:GetOwningPlayer():GetAddress()==pc:GetAddress(),
        "Native Friends menu could not open")
    -- Use the native modal stack so focus/back and its live service bindings
    -- retain normal behavior. Social browsing never pauses the shared arena.
    router:NavigateToMenu(menu,{},"",0)
    log("SOCIAL native Friends opened")
    return true
end
function M.ensureScenario()
    assert(savedSetup.factory,"Saved setups are not included in this build")
    local world,pc,_,_,role=M.controlContext()
    assert(role=="host" and entry.stage=="active" and not entry.visualPending and not entry.mapSelection
        and not entry.characterSelection and not entry.botSelection and not entry.botSpawn and not entry.botRemoval,"Practice setup is busy")
    local scope=state.revision..":"..world:GetAddress()..":"..pc:GetAddress()..":"..party.key
    if not savedSetup.runtime or savedSetup.scope~=scope then
        if savedSetup.runtime then
            local clean,why=savedSetup.runtime:stop("Practice scope changed")
            assert(clean==true,why or "Previous setup cleanup is still pending")
        end
        savedSetup.runtime=savedSetup.factory.new({context=M.controlContext,controls=M.currentControls,valid=valid,
            findStatic=M.findStatic,
            terrainReady=terrainReady,
            retryFrame=function(w)
                return H.GetKismetSystemLibrary():GetFrameCount(),H.GetGameplayStatics():GetRealTimeSeconds(w)
            end,
            setupPauseChanged=practiceUI and practiceUI.setupPauseChanged,
            layoutCheckpoint=M.layoutCheckpoint,captureBot=M.captureBot,
            partyKey=function()return assert(party and party.key,"Native party is unavailable")end,
            captureRules=M.captureScenarioRules,coreFloor=M.coreFloor,
            validateRetryRules=function(specs)return M.ensureBotRules():validateStart(specs,true)end,
            beforeRetry=function()
                local w,_,gm=M.controlContext()
                arenaServices.ensureGoalSaveReceiver(w,gm)
            end,
            goalMarkers=function()
                local goals=entry and entry.goals
                if goals and goals.status=="ready" and goals.world==entry.world then return goals.actors end
            end,
            stopRules=function(reason)if botRules then botRules:stopRules(reason)end end,
            restoreRules=M.restoreScenarioRules,retryPhase=M.retryPhase,
            armRetryRules=function(specs,generation)return M.ensureBotRules():armRestoredRules(specs,generation)end,
            startManualRules=function()return not botRules or botRules:runManualRules()end,
            drumPhase=function(...)assert(parity,"Practice presentation is unavailable");return parity.scenarioDrumPhase(...)end,
            log=log})
        savedSetup.scope=scope
    end
    return savedSetup.runtime
end
function M.scenarioGeneration()
    return (savedSetup.runtime and savedSetup.runtime.generation or 0)..":"..M.setupGeneration()
        ..":"..(botRules and botRules.castNoticeRevision or 0)
end
function M.scenarioSnapshot()
    local host=entry and entry.role=="host"
    local busy=not entry or entry.stage~="active" or assignedTravel or entry.visualPending or entry.mapSelection
        or entry.characterSelection or entry.botSelection or entry.botSpawn or entry.botRemoval or entry.configurationFailed
    if not host or busy then
        local current=host and savedSetup.runtime and savedSetup.runtime:snapshot(false)
        return {canSave=false,canRetry=false,canStart=false,busy=busy and true or false,readyToStart=false,
            retryHold=current and current.retryHold==true or false,heldRetry=false,
            saved=current and current.saved==true or false,
            setupPending=host and (savedSetup.resumeAfterChange==true or current and current.waiting==true),
            status=host and "Finish the current action before starting" or "Only the host controls saved setups"}
    end
    -- Display projection must not run the explicit Retry preflight: that
    -- includes a bounded creation inventory and belongs at action time only.
    local result=M.ensureScenario():snapshot(false)
    result.hasSequence=entry.botRuleSettings~=nil and next(entry.botRuleSettings)~=nil
    result.mapNotice=entry.mapNotice
    local failure=botRules and botRules.castFailure
    if failure and result.hasSequence and not result.paused and result.status=="Drill running" then
        result.castFailure={name=entry.botNames and entry.botNames[failure.token] or failure.name,
            step=failure.step,slot=failure.slot}
    end
    return result
end
function M.scenarioAction(kind,revision,forStart)
    assert(revision==state.revision and entry and entry.role=="host","Only the current Practice host controls saved setups")
    if kind=="cancelRetry" then
        return not savedSetup.runtime or savedSetup.runtime:cancelRetry()
    end
    local owner,world,started=entry,entry.world,os.clock()
    if kind~="coreValidate" then entry.scenarioFailure=nil end
    local saved=M.ensureScenario()
    local setting=kind=="retryMode" or kind=="coreSpeed" or kind=="coreReset" or kind=="coreLoad" or kind=="coreValidate"
    local retry=kind=="retry" or kind=="confirmRetry" or kind=="resumeBotRetry"
    assert(setting or kind=="save" or retry or kind=="start" or kind=="edit","Unsupported saved setup action")
    assert(kind=="start" or not M.queueChanging(),"Finish changing queues before starting or retrying")
    if setting then return saved:configure(kind,forStart)end
    if kind=="start" and not saved:snapshot(false).cleanupPending then
        -- Check before unpausing or restoring a moving Core. Never repair from
        -- a collision callback or from the HUD's read-only capability query.
        local world,_,gm=M.controlContext()
        arenaServices.ensureGoalSaveReceiver(world,gm)
    end
    -- All player entrypoints share the automatic resume path unless the host
    -- chose to stay paused at the restored checkpoint.
    local runNow=retry and saved.retryHold~=true
    if retry then
        assert(not arenaServices.retryLookups,"A setup reset is already running")
        arenaServices.retryLookups={}
    end
    local argument=kind=="resumeBotRetry" and forStart or runNow or kind=="save" and forStart==true
    local invoked,ok,why,plan=pcall(saved[kind],saved,argument)
    if retry then arenaServices.retryLookups=nil end
    if invoked and retry and not ok and (why=="confirmRetry" or why=="retryCancelled") then return false,why end
    if invoked and retry and not ok and why=="restoreBots" then
        if not saved:snapshot(false).waiting then saved:edit() end
        return M.restoreRemovedBots(plan,revision,1)
    end
    if invoked and ok then
        entry.scenarioFailure=nil
        -- A successful restore verified the exact same pawns, owners, skins,
        -- teams and tokens after respawn. Core rebinding runs independently.
        -- Real roster and skin changes still request their own refresh.
    end
    -- Count only game-thread work in action timing. Track the longest pass
    -- separately from the elapsed time spent waiting for frames.
    if owner==entry and world==entry.world and revision==state.revision then
        local metrics=entry.scenarioTiming
        if not metrics or metrics.world~=world or metrics.revision~=revision then
            metrics={world=world,revision=revision};entry.scenarioTiming=metrics
        end
        local metric=retry and "retry" or kind
        local t=metrics[metric] or {count=0,failed=0,maxMs=0}
        t.lastMs=math.max(0,(os.clock()-started)*1000)
        t.totalMs=(t.totalMs or 0)+t.lastMs
        t.maxMs=math.max(t.maxMs,t.lastMs)
        t.count=t.count+1
        if not invoked or not ok then t.failed=t.failed+1 end
        if retry then
            t.maxPassMs=math.max(t.maxPassMs or 0,t.lastMs)
            if invoked and ok and saved.retrying then
                t.pending={started=started,work=t.lastMs,peak=t.lastMs,passes=1,slowest="preflight",stepMs=t.lastMs}
            end
        end
        metrics[metric]=t
    end
    if not invoked then error(ok,0) end
    assert(ok,why or "Saved setup could not be restored")
    if retry and not saved.retrying and practiceUI and practiceUI.feedback then practiceUI.feedback("reset",revision) end
    return true
end
-- Attribute the longest operation without doing file I/O between steps.
function M.retryPhase(nextPhase)
    local pass=arenaServices.retryLookups
    local pending=pass and pass.pending
    if not pending then return end
    local now=os.clock()
    local ms=(now-pass.since)*1000
    if ms>pending.stepMs then pending.stepMs,pending.slowest=ms,pass.phase end
    if pass.phase=="manual" then pending.manualMs=ms end
    pass.since,pass.phase=now,nextPhase
end
function M.progressRetry()
    local saved=savedSetup.runtime
    if not saved or not saved.retrying then return end
    local owner,revision,started=entry,state.revision,os.clock()
    local metrics=owner and owner.scenarioTiming
    local t=metrics and metrics.retry
    local pending=t and t.pending
    -- Only static lookups can be reused, and only within this one pass.
    arenaServices.retryLookups={pending=pending,since=started,phase="admit"}
    local ok,done=pcall(function()
        assert(owner and owner.stage=="active" and owner.role=="host" and not assignedTravel
            and not owner.nativeJoinObserved and not owner.menuExitRequested and not owner.mapSelection
            and not owner.characterSelection and not owner.visualPending and not owner.botSelection
            and not owner.botSpawn and not owner.botRemoval and not M.queueChanging(),"Practice changed during Retry")
        return saved:progressRetry()
    end)
    M.retryPhase(nil)
    arenaServices.retryLookups=nil
    if not ok then
        if saved.retrying then pcall(saved.invalidate,saved,"Practice changed during Retry")end
        log("SCENARIO Retry stopped: "..tostring(done))
    end
    if entry~=owner or revision~=state.revision or saved~=savedSetup.runtime then return end
    if pending then
        local now=os.clock()
        local ms=math.max(0,(now-started)*1000)
        pending.passes=pending.passes+1
        pending.work=pending.work+ms
        pending.peak=math.max(pending.peak,ms)
        t.totalMs=t.totalMs+ms
        t.maxPassMs=math.max(t.maxPassMs,ms)
        t.lastMs=pending.work
        t.maxMs=math.max(t.maxMs,t.lastMs)
        if not ok or done then
            t.pending=nil
            if not ok then t.failed=t.failed+1 end
            log(string.format("PERF retry passes=%d work_ms=%.2f max_pass_ms=%.2f elapsed_ms=%.2f completed=%s"
                .." slowest_step=%s step_ms=%.2f final_pass_ms=%.2f manual_ms=%.2f",
                pending.passes,pending.work,pending.peak,(now-pending.started)*1000,tostring(ok),
                pending.slowest,pending.stepMs,ms,pending.manualMs or 0))
        end
    end
    if ok and done and practiceUI and practiceUI.feedback then pcall(practiceUI.feedback,"reset",revision) end
    return ok and done
end
function M.scenarioFailure(revision)
    local failure=entry and entry.scenarioFailure
    if revision~=state.revision or not entry or entry.role~="host" or entry.stage~="active"
        or not failure or failure.revision~=revision or not party or failure.partyKey~=party.key
        or not entry.botRuleErrors or entry.botRuleErrors[failure.botToken]~=failure.problem then return nil end
    -- No step index is retained by this validator. Do not guess one from the
    -- wrapped Lua error, or return an object from a retired pawn.
    return {revision=revision,botToken=failure.botToken,reason=failure.reason}
end
function M.scenePlacementContext(token,revision)
    M.requireSetupReleased()
    assert(not M.queueChanging(),"Finish changing queues before arranging the arena")
    assert(revision==state.revision and entry and entry.stage=="active"and entry.role=="host"
        and not assignedTravel and not entry.visualPending and not entry.mapSelection
        and not entry.characterSelection and not entry.botSelection and not entry.botSpawn,
        "Only the current Practice host can arrange the paused arena")
    M.setupSnapshot() -- Refresh the exact controls target ledger at selection.
    return M.ensureScenario():scenePlacementContext(token)
end
function M.placeScene(kind,token,point,revision)
    M.requireSetupReleased()
    assert(not M.queueChanging(),"Finish changing queues before arranging the arena")
    assert(revision==state.revision and entry and entry.stage=="active"and entry.role=="host"
        and not assignedTravel and not entry.visualPending and not entry.mapSelection
        and not entry.characterSelection and not entry.botSelection and not entry.botSpawn,
        "Only the current Practice host can arrange the paused arena")
    assert(kind==12 or kind==13,"Unsupported arena placement")
    local result=M.ensureScenario():placeScene(kind,token,point)
    if result and kind==12 then M.layoutPosition(token,point) end
    entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
    if result and practiceUI and practiceUI.feedback then practiceUI.feedback("place",revision) end
    return result
end
function M.botRuleSnapshot(token,setup)
    local row
    for _,candidate in ipairs((setup or M.setupSnapshot()).roster)do if candidate.token==token and candidate.isBot then row=candidate end end
    assert(row,"Selected bot left Practice")
    entry.selectedBotRule=token
    local result={token=token,name=row.name,allowed=row.ready,canManageShared=entry.role=="host",
        characterData=row.characterData,
        team=row.team,canRemove=entry.role=="host" and row.canEdit,canChangeTeam=entry.role=="host" and row.canEdit,
        actionSlot=0,target=0,trigger=0,triggerSlot=0,delay=0,reactionMs=0,exitLeadMs=150,
        status="Choose an action and start when ready"}
    if row.ready and entry.role=="host"then
        local _,_,_,gs,_,_,pawn=M.ensureControls():resolveTarget(token)
        result.pawn=pawn
        result.core=valid(gs.CurrentRock) and gs.CurrentRock or nil
        local capsule=pawn.CapsuleComponent
        result.previewRadius=valid(capsule) and capsule:GetScaledCapsuleRadius() or 0
    end
    result.coreEnterAvailable,result.coreExitAvailable=true,true
    result.rangeStatus="Range uses this action's aim footprint toward the Core"
    local saved=entry.botRuleSettings and entry.botRuleSettings[token]
    result.configured=false
    result.hasRecipe=saved~=nil
    local point=entry.botRulePoints and entry.botRulePoints[token]
    if point then result.point={x=point.x,y=point.y,z=point.z}end
    if saved then for _,field in ipairs({"actionSlot","target","trigger","triggerSlot","delay","reactionMs","exitLeadMs","steps","ai","aiReactionMs"})do
        if saved[field]~=nil then result[field]=saved[field]end end end
    if botRules then
        if botRules.rangeAvailability then
            local nativeSlots={[0]=1,[1]=3,[2]=2,[3]=4}
            local slot=(result.ai or 0)>0 and 1 or nativeSlots[result.actionSlot]
            local allowed,detail=botRules:rangeAvailability(token,slot)
            result.coreEnterAvailable,result.coreExitAvailable=allowed,allowed
            result.rangeStatus=detail or result.rangeStatus
            if botRules.rangePreview then result.rangePreview=botRules:rangePreview(token,slot)end
        end
        for _,rule in ipairs(botRules:snapshot().rules)do
            if rule.bot_token==token then
                result.configured=true
                result.hasRecipe=true
                result.status=rule.detail or rule.state;result.state=rule.state;result.attempts=rule.attempts
                if (result.ai or 0)==0 then result.steps=rule.spec and rule.spec.steps or saved and saved.steps end
                result.step_index,result.step_count=rule.step_index,rule.step_count
            end
        end
    end
    local problem=entry.botRuleErrors and entry.botRuleErrors[token]
    if problem then result.configured=false;result.status=problem end
    return result
end
local function botRuleSpec(token,rule)
    local function index(v,max)return type(v)=="number"and v==math.floor(v)and v>=0 and v<=max end
    assert(type(rule)=="table"and index(rule.actionSlot,3)and index(rule.target,2)and index(rule.trigger,4)
        and index(rule.triggerSlot,3)and type(rule.delay)=="number"and rule.delay==rule.delay
        and rule.delay>=0 and rule.delay<=10,"Invalid bot rule configuration")
    assert(index(rule.ai or 0,3) and index(rule.aiReactionMs or 180,1000),"Invalid reactive Strike settings")
    if (rule.ai or 0)>0 then
        return {bot_token=token,action_slot=1,trigger_kind="core_enter",target_kind="core",range_slot=1,
            trigger_slot=1,ai=rule.ai,delay=(rule.aiReactionMs or 180)/1000,exit_lead=.15}
    end
    local point=rule.point or entry.botRulePoints and entry.botRulePoints[token]
    if rule.target==2 and rule.trigger<3 and not rule.steps then assert(point,"Choose a marked aim point first")end
    assert(rule.trigger~=2 or botAbilityTriggerReady,"Player ability triggers are unavailable in this session")
    local reaction=rule.reactionMs
    if reaction==nil then reaction=math.floor(rule.delay*1000+.5) end
    local lead=rule.exitLeadMs or 150
    assert(index(reaction,10000) and index(lead,10000),"Bot timing must be between zero and ten thousand milliseconds")
    assert(rule.trigger~=4 or reaction==0,"Use Advance for exit timing; reaction must be zero")
    local nativeSlots={[0]=1,[1]=3,[2]=2,[3]=4}
    return {bot_token=token,action_slot=nativeSlots[rule.actionSlot],target_kind=rule.trigger>=3 and "core"or rule.target==0 and "participant"or rule.target==1 and "core"or "point",
        target_token=rule.target==0 and "self"or nil,point=point,
        trigger_kind=rule.trigger==2 and "ability"or rule.trigger==3 and "core_enter"or rule.trigger==4 and "core_exit_warning"or "manual",
        trigger_token=rule.trigger==2 and "self"or nil,trigger_slot=nativeSlots[rule.triggerSlot],
        range_slot=nativeSlots[rule.actionSlot],delay=reaction/1000,exit_lead=lead/1000,steps=rule.steps}
end
local function copyBotSteps(steps)
    if not steps then return nil end
    local result={}
    for i,step in ipairs(steps)do
        local row={};for name,value in pairs(step)do
            if name=="point"and type(value)=="table"then row.point={x=value.x,y=value.y,z=value.z}
            else row[name]=value end
        end;result[i]=row
    end
    return result
end
function M.botRuleAction(kind,token,rule,revision)
    M.requireSetupReleased()
    assert(revision==state.revision and entry and entry.stage=="active"and entry.role=="host",
        "Only the current Practice host controls bot rules")
    if kind==6 then
        assert(type(rule)=="table","Invalid bot spawn request")
        return M.spawnBot(rule.characterId,rule.team,{x=rule.x,y=rule.y,z=rule.z},revision)
    end
    local runtime=M.ensureBotRules()
    -- Populate and validate the exact native target ledger before command use.
    local setup=M.setupSnapshot()
    local snapshot=M.botRuleSnapshot(token,setup)
    assert(snapshot.allowed,"Selected bot is not ready")
    if kind==12 then
        assert(snapshot.canRemove==true and not setup.pending,"Selected bot is not editable")
        -- Removing the last step leaves an idle pawn in the arena. Its name,
        -- team, level, and any separately saved checkpoint remain untouched.
        runtime:retireBot(token,"Bot sequence cleared")
        if entry.botRuleSettings then entry.botRuleSettings[token]=nil end
        if entry.botRuleErrors then entry.botRuleErrors[token]=nil end
        if entry.botRulePoints then entry.botRulePoints[token]=nil end
        if entry.scenarioFailure and entry.scenarioFailure.botToken==token then entry.scenarioFailure=nil end
        entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
        return true
    end
    if kind==11 then
        assert(type(rule)=="table","Choose a floor position for the duplicate")
        local source
        for _,row in ipairs(setup.roster)do if row.token==token and row.isBot and row.canEdit then source=row;break end end
        assert(source,"Selected bot is not ready")
        local settings={}
        for _,field in ipairs({"actionSlot","target","trigger","triggerSlot","delay","reactionMs","exitLeadMs","ai","aiReactionMs"})do settings[field]=snapshot[field]end
        settings.steps=copyBotSteps(snapshot.steps)
        if snapshot.hasRecipe and not settings.steps then
            -- Legacy recipes keep a marked point under the source token.
            -- Canonicalize that action so a new bot owns a detached aim point.
            local nativeSlots={[0]=1,[1]=3,[2]=2,[3]=4}
            local step={kind="action",action_slot=nativeSlots[snapshot.actionSlot],
                target_kind=snapshot.target==0 and "participant"or snapshot.target==1 and "core"or "point",
                target_token=snapshot.target==0 and "self"or nil}
            if step.target_kind=="point"then
                local point=assert(snapshot.point,"Choose a marked aim point before duplicating this bot")
                step.point={x=point.x,y=point.y,z=point.z}
            end
            settings.steps={step}
        end
        local names={};for _,row in ipairs(setup.roster)do names[row.name]=true end
        local base=source.name
        local cutoff=utf8.offset(base,27);if cutoff then base=base:sub(1,cutoff-1)end
        local n=2;while names[base.." "..n]do n=n+1 end
        return M.spawnBot(source.characterId,source.team,{x=rule.x,y=rule.y,z=rule.z},revision,
            {name=base.." "..n,level=source.level,settings=snapshot.hasRecipe and settings or nil,
                awakenings=M.botAwakeningIds(token,revision)})
    end
    if kind==9 then
        local name=type(rule)=="table"and rule.name
        assert(type(name)=="string","Enter a bot name")
        name=name:match("^%s*(.-)%s*$")
        local length=utf8.len(name)
        assert(length and length>=1 and length<=32 and not name:find("[%z\1-\31\127]"),"Use a name of 1–32 characters")
        entry.botNames=entry.botNames or {};entry.botNames[token]=name
        entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
        return true
    end
    if kind==2 then
        assert(not M.setupHeld(),"Use Start to run the arranged drill")
        assert(snapshot.configured,"Add an action to this bot first")
    end
    if type(rule)=="table"then
        local previous=entry.botRuleSettings and entry.botRuleSettings[token]
        rule.steps=copyBotSteps(rule.steps or previous and previous.steps)
    end
    if kind==7 then
        runtime:stopRule(token,"Bot team changed")
        return M.ensureControls():setBotTeam(token,rule.team)
    elseif kind==8 then
        -- The controller expires on a running world tick. Validate the target
        -- and release our pause before retiring any helper or destroying a
        -- pawn. A refusal must not leave an untracked native operation.
        local adapter=M.ensureControls()
        local removed
        if not (rule and rule.layout)then
            for _,row in ipairs(setup.roster)do
                if row.token==token and row.isBot then
                    removed=M.captureRemoval(row)
                    break
                end
            end
            assert(removed,"Selected bot is not editable")
        end
        local ok,result=pcall(adapter.removeBot,adapter,token,function()
            M.prepareSetupChange()
            runtime:retireBot(token,"Bot removed")
        end)
        if not ok then M.finishSetupChange();error(result,0) end
        entry.botRemoval={token=token,receipt=result,layout=rule and rule.layout==true,removed=removed}
        entry.lastCreatedBot=nil
        entry.botSetupStatus="Removing bot"
        entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
        return result
    elseif kind==4 then
        runtime:place(token,{x=rule.x,y=rule.y,z=rule.z},snapshot.pawn and snapshot.pawn:K2_GetActorRotation().Yaw or 0)
        M.layoutPosition(token,rule)
        if savedSetup.runtime then savedSetup.runtime:noteSetupEdit("position",token)end
        if practiceUI and practiceUI.feedback then practiceUI.feedback("place",revision) end
        return
    elseif kind==5 or kind==10 then
        assert(type(rule.x)=="number"and rule.x==rule.x and math.abs(rule.x)<=100000
            and type(rule.y)=="number"and rule.y==rule.y and math.abs(rule.y)<=100000
            and type(rule.z)=="number"and rule.z==rule.z and math.abs(rule.z)<=100000,"Invalid aim point")
        if kind==5 then rule.point={x=rule.x,y=rule.y,z=rule.z}end
        if kind==10 then
            assert(type(rule.sequenceIndex)=="number" and rule.sequenceIndex%1==0 and rule.sequenceIndex>=0
                and rule.steps and rule.sequenceIndex<=#rule.steps,"Selected movement step changed")
            local index=rule.sequenceIndex==0 and #rule.steps+1 or rule.sequenceIndex
            local old=rule.steps[index]
            rule.steps[index]={kind="move",point={x=rule.x,y=rule.y,z=rule.z},
                overlap=old and old.kind=="move" and old.overlap or nil}
        elseif rule.steps and rule.sequenceIndex then
            local step=assert(rule.steps[rule.sequenceIndex],"Selected action changed")
            assert(step.kind=="action","Only an action can aim at a position")
            step.target_kind="point";step.target_token=nil;step.point={x=rule.x,y=rule.y,z=rule.z}
        else rule.target=2 end
    elseif kind==3 then return runtime:stopRule(token,"Stopped")
    else assert(kind==1 or kind==2,"Unsupported bot rule action")end
    local prior=entry.botRuleSettings and entry.botRuleSettings[token]
    local resuming=kind==1 and rule.resumeScript==true and prior and (prior.ai or 0)>0
    local repairing=(kind==1 or kind==5 or kind==10) and rule.editDraft==true and prior
        and (prior.ai or 0)==0 and entry.botRuleErrors and entry.botRuleErrors[token]
    local spec
    local function configure()
        spec=botRuleSpec(token,rule)
        runtime:configure(spec)
    end
    if (resuming or repairing) and (rule.ai or 0)==0 and prior.steps and #prior.steps>0 then
        -- A character change can invalidate multiple steps. Let the host repair
        -- them individually. A rejected draft has no executable runtime rule.
        local ok,why=pcall(configure)
        if not ok then
            runtime:retireBot(token,"Resume sequence for review")
            if repairing and rule.steps and #rule.steps>0 then
                prior.steps=copyBotSteps(rule.steps)
                if spec then
                    prior.trigger,prior.triggerSlot=rule.trigger,rule.triggerSlot
                    prior.target,prior.actionSlot=rule.target,rule.actionSlot
                    prior.delay,prior.reactionMs=spec.delay,math.floor(spec.delay*1000+.5)
                    prior.exitLeadMs=math.floor(spec.exit_lead*1000+.5)
                end
            end
            prior.ai=0
            entry.botRuleErrors=entry.botRuleErrors or {}
            entry.botRuleErrors[token]="Sequence needs review after character change: "..tostring(why)
            entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
            return true
        end
    else configure() end
    if kind==5 then
        entry.botRulePoints=entry.botRulePoints or {};entry.botRulePoints[token]=rule.point
    end
    if entry.botRuleErrors then entry.botRuleErrors[token]=nil end
    entry.botRuleSettings=entry.botRuleSettings or {}
    local reactive=(rule.ai or 0)>0
    local scriptDelay=reactive and rule.delay or spec.delay
    entry.botRuleSettings[token]={actionSlot=rule.actionSlot,target=rule.trigger>=3 and 1 or rule.target,trigger=rule.trigger,
        triggerSlot=rule.triggerSlot,delay=scriptDelay,reactionMs=math.floor(scriptDelay*1000+.5),
        exitLeadMs=reactive and (rule.exitLeadMs or 150) or math.floor(spec.exit_lead*1000+.5),
        ai=rule.ai,aiReactionMs=rule.aiReactionMs,steps=rule.steps or reactive and {} or nil}
    if kind==2 then
        local ok,why
        if spec.trigger_kind~="manual"then ok,why=runtime:arm(token)else ok,why=runtime:run(token)end
        assert(ok,why)
    elseif (kind==5 or kind==10) and practiceUI and practiceUI.feedback then
        practiceUI.feedback("place",revision)
    end
end
local function botSpawnContext(revision)
    M.requireSetupReleased()
    assert(revision==state.revision and entry and entry.role=="host" and entry.stage=="active"
        and not assignedTravel and not entry.configurationFailed and not entry.mapSelection and not entry.visualPending
        and not entry.characterSelection and not entry.botSelection and not entry.botSpawn,"Bot spawning unavailable")
    assert(M.setupSnapshot().canSpawnBots,"Practice supports up to six bots and twelve participants")
    return admitted()
end
function M.cancelBotSpawn(revision)
    if not entry or revision~=state.revision or entry.botSpawn then return end
    local prepared=entry.botSpawnPreparation
    if not prepared then return end
    local world,pc=admitted()
    assetWarmup.retire(entry.pendingSpawnAssets,world,pc)
    entry.botSpawnPreparation,entry.pendingSpawnAssets=nil,nil
    entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
end
function M.prepareBotSpawn(id,team,revision)
    assert(team==1 or team==2,"Choose a native playable bot team")
    local world,pc=botSpawnContext(revision)
    local existing=entry.botSpawnPreparation
    if existing and existing.id==id and existing.team==team and existing.revision==revision then return end
    M.cancelBotSpawn(revision)
    local asset,_,problem=require("practice_catalog").resolveCharacter(id,currentCatalog(world))
    assert(asset,problem)
    local skin=gi(world):GetDefaultSkinDataForCharacter(asset)
    assert(assetWarmup and valid(skin),"Bot asset preparation unavailable")
    entry.pendingSpawnAssets=assetWarmup.begin(world,pc,asset,skin,revision)
    entry.botSpawnPreparation={id=id,team=team,revision=revision}
    entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
end
function M.spawnBot(id,team,point,revision,duplicate)
    assert(type(point)=="table","Choose a floor position first")
    for _,axis in ipairs({"x","y","z"})do
        local v=point[axis]
        assert(type(v)=="number" and v==v and math.abs(v)<=100000,"Invalid bot placement")
    end
    M.prepareBotSpawn(id,team,revision) -- rechecks authority, capacity and session even for warm assets
    entry.defaultBotTeam=team
    entry.lastCreatedBot=nil
    entry.botSpawn={id=id,team=team,point={x=point.x,y=point.y,z=point.z},deadline=os.time()+45,duplicate=duplicate}
    entry.botSpawnPreparation=nil
    entry.botSetupStatus="Preparing and placing bot"
    entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
    -- The picker started warming this character before floor selection. Submit
    -- immediately if ready, but let the native world confirm the new pawn.
    M.progressBotSpawn(M.ensureControls())
    return {timeoutSeconds=45}
end
function M.readContentRotation(world)
    local rotation,problem=require("game_content_catalog").readRotation(world,H)
    if entry then entry.contentRotation=rotation end
    if not rotation then log("CATALOG current rotation unavailable: "..tostring(problem)) end
    return rotation
end
function M.setupAction(action,token,value,revision)
    M.requireSetupReleased()
    assert(revision==state.revision and entry and entry.stage=="active" and not assignedTravel
        and not entry.mapSelection and not entry.visualPending and not entry.characterSelection
        and not entry.botSelection and not entry.botSpawn,"Practice setup is busy or belongs to an old session")
    local adapter=M.ensureControls()
    if entry.role=="guest" then
        assert(network and network.ready(),"Practice host unavailable")
        if action==1 then
            local own=false
            for _,row in ipairs(adapter:snapshot().roster) do if row.token==token and row.isLocal then own=true end end
            assert(own and type(value)=="number" and value%1==0 and value>=0 and value<=100,"Guests can set only their own level")
            return network.request(6,tostring(value),false)
        elseif action==2 then return network.request(7,"",false)
        elseif action==3 then return network.request(8,"",false)
        else error("Only the host controls the Practice arena") end
    end
    if action==1 then
        local r=adapter:setLevel(token,value)
        local row=entry.savedLayout and entry.savedLayout.bots[token]
        if row and r and r.changed then row.levelEdited=r.level~=row.level end
        if r and r.changed and savedSetup.runtime then savedSetup.runtime:noteSetupEdit("level",token,r.rawProgression)end
        return r
    elseif action==2 then return adapter:resetCooldowns()
    elseif action==3 then return adapter:fillEnergy()
    elseif action==4 then
        local result=adapter:respawnCore()
        if result and result.applied and practiceUI and practiceUI.feedback then practiceUI.feedback("core",revision) end
        return result
    elseif action==5 then
        assert(value==0 or value==1,"Invalid Overtime state")
        local r=adapter:setOvertime(value==1)
        if r and r.changed and savedSetup.runtime then savedSetup.runtime:noteSetupEdit("overtime",nil,r.overtime)end
        return r
    else error("Unsupported Practice setup action") end
end
function M.hotkeyContext()
    if not entry or entry.stage~="active" or entry.visualPending or entry.mapSelection
        or entry.characterSelection or entry.botSelection or entry.botSpawn or entry.botRemoval or assignedTravel or entry.configurationFailed then return nil end
    local world,pc=admitted()
    return {world=world,pc=pc,revision=state.revision,token=state.revision..":"..world:GetAddress(),canEditArena=entry.role=="host"}
end
function M.hotkeyAction(kind,ctx)
    local current=M.hotkeyContext()
    assert(current and current.token==ctx.token and current.revision==ctx.revision,"Shortcut session changed")
    if kind:sub(1,5)=="open_" then
        if not practiceUI or (kind=="open_maps" or kind=="open_bot_studio" or kind=="open_train") and not current.canEditArena then return false end
        return practiceUI.openShortcut(kind,current)
    end
    if kind=="run_bot_rule" or kind=="retry_setup" then
        -- Keep the old INI key for existing bindings. Start always uses
        -- the entire drill, never a bot selected by a previous menu visit.
        assert(current.canEditArena,"Only the host controls saved setups")
        if M.queueChanging() then return false end
        local saved=M.ensureScenario():snapshot(false)
        if saved.busy or saved.retryPending or saved.cleanupPending and kind~="run_bot_rule" then return false end
        if kind=="run_bot_rule" then
            if not (saved.readyToStart or saved.paused and saved.canStart~=false) then return false end
            return M.scenarioAction("start",ctx.revision)
        end
        local ok,why=M.scenarioAction("retry",ctx.revision)
        return ok or why=="confirmRetry"
    end
    M.requireSetupReleased()
    if kind=="switch_team" then return M.swapTeam() end
    if kind=="stop_bot_rules"then return M.ensureBotRules():stopRules("Stopped by shortcut")end
    local actions={reset_cooldowns=2,fill_energy=3,respawn_core=4}
    return M.setupAction(assert(actions[kind],"Unknown Practice shortcut"),"self",0,ctx.revision)
end
function M.chooseBotCharacter(token,id,revision)
    M.requireSetupReleased()
    assert(revision==state.revision and entry and entry.role=="host" and entry.stage=="active"
        and not entry.mapSelection and not entry.visualPending and not entry.characterSelection and not entry.botSelection and not entry.botSpawn,"Bot selection unavailable")
    local adapter=M.ensureControls()
    local target
    for _,row in ipairs(adapter:snapshot().roster) do if row.token==token and row.isBot and row.canEdit then target=row end end
    assert(target,"Selected bot left Practice")
    if target.characterId==id then return {unchanged=true} end
    local previousRule
    if botRules then
        for _,spec in ipairs(botRules:captureRules())do
            if spec.bot_token==token then previousRule=spec;break end
        end
    end
    if not previousRule and entry.botRuleSettings and entry.botRuleSettings[token]then
        previousRule=botRuleSpec(token,entry.botRuleSettings[token])
    end
    local _,_,_,_,_,_,pawn=adapter:resolveTarget(token)
    local location,rotation=pawn:K2_GetActorLocation(),pawn:K2_GetActorRotation()
    local height=pawn.CapsuleComponent:GetScaledCapsuleHalfHeight()
    assert(type(height)=="number" and height>0 and height<1000,"Bot collision height unavailable")
    local point={x=location.X,y=location.Y,z=location.Z-height-2}
    for _,value in ipairs({point.x,point.y,point.z,rotation.Yaw})do
        assert(type(value)=="number" and value==value and math.abs(value)<=100000,"Bot placement unavailable")
    end
    local world,pc=admitted()
    local asset,_,problem=require("practice_catalog").resolveCharacter(id,currentCatalog(world))
    assert(asset,problem)
    local skin=gi(world):GetDefaultSkinDataForCharacter(asset)
    assert(assetWarmup and valid(skin),"Bot asset preparation unavailable")
    entry.pendingBotAssets=assetWarmup.begin(world,pc,asset,skin,state.revision)
    entry.botSelection={token=token,id=id,deadline=os.time()+45,rule=previousRule,
        point=point,yaw=rotation.Yaw,pawnAddress=pawn:GetAddress(),pawnName=pawn:GetFullName()}
    entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
    return {timeoutSeconds=45}
end
function M.progressSetup()
    if not controlsModule or not entry or entry.stage~="active" or assignedTravel then return end
    if entry.mapNoticeUntil and os.time()>=entry.mapNoticeUntil then
        entry.mapNotice,entry.mapNoticeUntil=nil,nil
        entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
    end
    M.finishSetupChange()
    if hotkeys then
        local ctx=M.hotkeyContext()
        if ctx and entry.hotkeysToken~=ctx.token then hotkeys.start(ctx);entry.hotkeysToken=ctx.token
        elseif not ctx and entry.hotkeysToken then hotkeys.stop();entry.hotkeysToken=nil end
    end
    if entry.botRemoval or entry.botSpawn or entry.botSelection then
        M.progressBotTransition()
        if entry.botRemoval then return end
    end
    -- Ability initialization can run inside possession. Reconcile on the
    -- next stable host pass, never by mutating effects inside the hook.
    if controls and controls.overtimeDirty and entry.role=="host" and not entry.configurationFailed
        and not entry.botSpawn and not entry.botSelection and not entry.characterSelection
        and not entry.mapSelection and not entry.visualPending then
        local ok,why=pcall(controls.syncOvertime,controls)
        if not ok then log("OVERTIME roster refresh unavailable: "..tostring(why)) end
    end
    if botRules then
        if botRules.boundary then botRules:invalidate(botRules.boundary);botRules.boundary=nil end
        local ok,why=pcall(botRules.pump,botRules)
        if not ok then botRules:invalidate(tostring(why));log("BOT_RULE unavailable: "..tostring(why))end
    end
end
-- This fast path is only for a host with a live asynchronous operation. It
-- never scans hotkeys, steps a drill or runs session-wide maintenance.
function M.progressBotTransition()
    if not controlsModule or not entry or entry.stage~="active" or assignedTravel or entry.role~="host"
        or not (entry.botRemoval or entry.botSpawn or entry.botSelection) then return end
    local adapter=M.ensureControls()
    adapter:progress()
    local removal=entry.botRemoval
    if removal then
        local status,result=adapter:selectionStatus(removal.receipt)
        if status=="ready" then
            local token=removal.token
            local world,pc=admitted()
            if entry.botAssets then assetWarmup.retire(entry.botAssets[token],world,pc);entry.botAssets[token]=nil end
            if entry.botRuleSettings then entry.botRuleSettings[token]=nil end
            if entry.botRulePoints then entry.botRulePoints[token]=nil end
            if entry.botRuleErrors then entry.botRuleErrors[token]=nil end
            if entry.botNames then entry.botNames[token]=nil end
            if entry.selectedBotRule==token then entry.selectedBotRule=nil end
            entry.botRemoval=nil;entry.botSetupStatus="Bot removed"
            entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
            if removal.removed then
                local history=entry.removedBots or {}
                entry.removedBots=history
                history[#history+1]=removal.removed
                if #history>6 then table.remove(history,1) end
                if savedSetup.runtime then savedSetup.runtime:participantRemoved(token,removal.removed.name) end
            end
            if parity then parity.requestRefresh()end
            M.finishSetupChange()
            if not removal.layout and practiceUI and practiceUI.feedback then practiceUI.feedback("remove",state.revision) end
        elseif status=="failed" then
            entry.botRemoval=nil
            entry.botSetupStatus="Bot removal failed. Leave Practice before trying again."
            entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
            log("SETUP bot removal unavailable: "..tostring(result and result.error))
            M.finishSetupChange()
        else return end
    end
    if entry.botSpawn then M.progressBotSpawn(adapter)
    elseif entry.botSelection then M.progressBotSelection(adapter) end
end
function M.progressBotSpawn(adapter)
    local spawn=entry.botSpawn
    if spawn then
        local world,pc=admitted()
        local ok,problem=pcall(function()
            assert(os.time()<spawn.deadline,"Bot spawn timed out")
            if not spawn.receipt then
                if not assetWarmup.poll(entry.pendingSpawnAssets,world,pc) then return end
                M.prepareSetupChange()
                spawn.receipt=adapter:spawnBot(spawn.id,spawn.team,spawn.point)
            end
            local status,result=adapter:selectionStatus(spawn.receipt)
            assert(status~="failed",result and result.error or "Bot spawn failed")
            if status~="ready" then return end
            local token=adapter:spawnedBotToken(spawn.receipt)
            entry.botAssets=entry.botAssets or {}
            entry.botAssets[token]=entry.pendingSpawnAssets
            entry.pendingSpawnAssets,entry.botSpawn=nil,nil
            entry.lastCreatedBot=token
            local runtime=M.ensureBotRules()
            local duplicate=spawn.duplicate
            if duplicate then
                adapter:setLevel(token,duplicate.level)
                if duplicate.awakenings then adapter:setBotAwakenings(token,duplicate.awakenings) end
            end
            local placed,placementError=pcall(runtime.place,runtime,token,spawn.point,duplicate and duplicate.yaw or 0)
            if duplicate then
                entry.botNames=entry.botNames or {};entry.botNames[token]=duplicate.name
                if duplicate.settings then
                    local restored,why=pcall(M.botRuleAction,1,token,duplicate.settings,state.revision)
                    if not restored then
                        -- Keep an already spawned bot editable if one of its
                        -- source recipe's targets disappeared during loading.
                        entry.botRuleSettings=entry.botRuleSettings or {};entry.botRuleSettings[token]=duplicate.settings
                        entry.botRuleErrors=entry.botRuleErrors or {};entry.botRuleErrors[token]="Sequence needs review after character change: "..tostring(why)
                        if duplicate.layout then error(why,0) end
                    end
                end
            end
            if parity then parity.requestRefresh()end
            assert(placed,placementError)
            entry.botSetupStatus="Bot ready"
            entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
            if not (duplicate and duplicate.layout) and practiceUI and practiceUI.feedback then
                practiceUI.feedback("spawn",state.revision)
            end
            log("SETUP bot spawned="..spawn.id.." team="..spawn.team.." token="..token)
        end)
        if not ok then
            log("SETUP bot spawn unavailable: "..tostring(problem))
            pcall(assetWarmup.retire,entry.pendingSpawnAssets,world,pc)
            entry.pendingSpawnAssets,entry.botSpawn=nil,nil
            local why=tostring(problem)
            entry.botSetupStatus=why:find("Bot placement was blocked",1,true)
                and "Bot spawned, but placement was blocked. Use Place Bot to choose a clear position."
                or spawn.receipt and "Bot setup failed. Check the roster before adding another bot."
                or "Bot assets could not be prepared. Try again."
            entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
        end
        if not entry.botSpawn then
            M.finishSetupChange()
            local restore=spawn.duplicate and spawn.duplicate.restore
            if restore and entry.lastCreatedBot then
                local finished,why=pcall(M.finishBotRestoration,restore,entry.lastCreatedBot,ok)
                if not finished then
                    log("SETUP bot restoration stopped: "..tostring(why))
                    entry.botSetupStatus="Bot setup failed. Check the roster before adding another bot."
                end
            end
        end
    end
end
function M.progressBotSelection(adapter)
    local selection=entry.botSelection
    if not selection then return end
    local world,pc=admitted()
    local ok,problem=pcall(function()
        assert(os.time()<selection.deadline,"Bot selection timed out")
        if not selection.receipt then
            if not assetWarmup.poll(entry.pendingBotAssets,world,pc) then return end
            local _,_,_,_,_,_,pawn=adapter:resolveTarget(selection.token)
            assert(pawn:GetAddress()==selection.pawnAddress and pawn:GetFullName()==selection.pawnName,
                "Selected bot changed while preparing its character")
            selection.receipt=adapter:chooseBotCharacter(selection.token,selection.id,function()
                M.prepareSetupChange()
                if botRules then botRules:retireBot(selection.token,"Bot character changed")end
                selection.replacing=true
                if selection.rule then
                    entry.botRuleErrors=entry.botRuleErrors or {}
                    entry.botRuleErrors[selection.token]="Sequence is waiting for the bot's new character"
                end
            end)
        end
        local status,result=adapter:selectionStatus(selection.receipt)
        assert(status~="failed",result and result.error or "Bot selection failed")
        if status=="ready" then
            entry.botAssets=entry.botAssets or {}
            assetWarmup.retire(entry.botAssets[selection.token],world,pc)
            entry.botAssets[selection.token]=entry.pendingBotAssets
            entry.pendingBotAssets,entry.botSelection=nil,nil
            M.ensureBotRules():place(selection.token,selection.point,selection.yaw)
            local _,_,_,_,_,_,pawn=adapter:resolveTarget(selection.token)
            local placed=pawn:K2_GetActorLocation()
            local expectedZ=selection.point.z+pawn.CapsuleComponent:GetScaledCapsuleHalfHeight()+2
            local yawDifference=(pawn:K2_GetActorRotation().Yaw-selection.yaw+180)%360-180
            assert(math.abs(placed.X-selection.point.x)<2 and math.abs(placed.Y-selection.point.y)<2
                and math.abs(placed.Z-expectedZ)<2 and math.abs(yawDifference)<1,
                "The new character could not fit at the bot's saved position; place the bot again")
            log("SETUP bot character initialized="..selection.id)
            if selection.rule then
                -- The native pawn changed, so rebuild its helper and validate
                -- the same recipe against the new abilities. Configure never
                -- arms or runs it; Start remains the only drill transition.
                local restored,why=pcall(function()M.ensureBotRules():configure(selection.rule)end)
                entry.botRuleErrors=entry.botRuleErrors or {}
                entry.botRuleErrors[selection.token]=not restored
                    and ("Sequence needs review after character change: "..tostring(why))or nil
                if not restored then log("BOT_RULE restore unavailable: "..tostring(why))end
                entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
            end
            if parity then parity.requestRefresh() end
        end
    end)
    if not ok then
        log("SETUP bot selection unavailable: "..tostring(problem))
        if selection.replacing and selection.rule then
            entry.botRuleErrors=entry.botRuleErrors or {}
            entry.botRuleErrors[selection.token]="Sequence needs review after character change: "..tostring(problem)
        end
        pcall(assetWarmup.retire,entry.pendingBotAssets,world,pc)
        entry.pendingBotAssets,entry.botSelection=nil,nil
        entry.networkRejected=6
    end
    if not entry.botSelection then
        entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
        M.finishSetupChange()
    end
end

local function checkUIRevision(revision)
    assert(type(revision) == "number" and revision == state.revision,
        "Practice selection belongs to a previous session")
end

function M.chooseCharacter(id, revision)
    M.requireSetupReleased()
    checkUIRevision(revision)
    assert(entry.role=="host" or not M.setupHeld(),"The host must Start before you change character")
    local world, pc, _, _, ps = localSelectionContext()
    local asset, _, err = require("practice_catalog").resolveCharacter(id, currentCatalog(world))
    assert(asset, err)
    if valid(ps.ChosenCharacterData) and text(ps.ChosenCharacterData:GetCharacterId()) == id then
        return {unchanged=true}
    end
    M.prepareSetupChange()
    if botRules then botRules:invalidate("Player character changed")end
    local previousPawnPath = assert(path(pc.Pawn), "Current Practice pawn path unavailable")
    -- Closing a picker cancels its UI intent, not an already issued native
    -- async load. Keep the operational exclusion until the new pawn is ready.
    if assetWarmup and entry.role == "host" then
        local skin
        if parity and #party.members == 1 then skin=parity.resolveSkin(presentationContext,asset)
        else skin=gi(world):GetDefaultSkinDataForCharacter(asset) end
        assert(valid(skin), "Selected character skin is unavailable")
        local record = assetWarmup.begin(world,pc,asset,skin,state.revision)
        entry.pendingAssets = record
        entry.characterSelection = {id=id,previousPawnPath=previousPawnPath,preparingAssets=true,
            character=path(asset),previousCharacter=path(ps.ChosenCharacterData),deadline=os.time()+45}
        log("ASSETS preparing character=" .. record.character .. " count=" .. record.count)
        return {previousPawnPath=previousPawnPath,timeoutSeconds=45}
    end
    entry.characterSelection = {id=id, previousPawnPath=previousPawnPath, deadline=os.time()+15}
    -- This is the existing native Practice selection operation, also exercised
    -- by the r5 guest. Native character initialization completes asynchronously.
    pc:PracticeModeRequestChosenCharacter_Server(asset)
    log("UI character requested=" .. id .. " revision=" .. revision)
    return {previousPawnPath=previousPawnPath}
end
local function progressCharacterAssets(world,pc)
    local selection = entry and entry.characterSelection
    if not assetWarmup or not selection or not selection.preparingAssets then return end
    assert(entry.stage == "active" and entry.role == "host" and not assignedTravel
        and not entry.mapSelection and not entry.configurationFailed
        and path(pc.PlayerState.ChosenCharacterData) == selection.previousCharacter,
        "Practice changed before selected character assets became ready")
    if not readyPawn(pc) then return end
    if not assetWarmup.poll(entry.pendingAssets,world,pc) then return end
    local asset = loadAsset(selection.character)
    local skin
    if parity and #party.members == 1 then skin=parity.resolveSkin(presentationContext,asset)
    else skin=gi(world):GetDefaultSkinDataForCharacter(asset) end
    assert(path(skin) == entry.pendingAssets.skin, "Equipped skin changed during character preparation")
    selection.preparingAssets, selection.deadline = false, os.time()+15
    log("ASSETS ready count=" .. entry.pendingAssets.count
        .. " seconds=" .. string.format("%.3f",entry.pendingAssets.seconds))
    pc:PracticeModeRequestChosenCharacter_Server(asset)
    log("UI character requested=" .. selection.id .. " revision=" .. state.revision)
end
local function configureTeamRespawns(world, gm, gs)
    local streaming = terrainStreaming(world, gs.CurrentTerrainData)
    assert(terrainReady(world, gs.CurrentTerrainData), "Team respawns require the admitted loaded arena")
    local level = streaming:GetLoadedLevel()
    assert(valid(level) and valid(level.OwningWorld) and level.OwningWorld:GetAddress() == world:GetAddress(),
        "Team respawn terrain ownership mismatch")
    local specs = {{field="TeamOneRespawn", tag=gm.TeamOneRespawnTag},
        {field="TeamTwoRespawn", tag=gm.TeamTwoRespawnTag}}
    local starts = FindAllOf("PlayerStart") or {}
    local chosen, groups, seen = {}, {}, {}
    for i, spec in ipairs(specs) do
        groups[i] = {}
        assert(text(spec.tag) ~= "None" and text(spec.tag) ~= "", "Missing native team respawn tag")
        for _, actor in ipairs(starts) do
            if valid(actor) and not actor:IsActorBeingDestroyed() and valid(actor:GetLevel())
                and actor:GetLevel():GetAddress() == level:GetAddress() and actor:ActorHasTag(spec.tag) then
                assert(not seen[actor:GetAddress()], "Respawn marker belongs to more than one team")
                seen[actor:GetAddress()] = true
                groups[i][#groups[i]+1] = actor
            end
        end
        assert(#groups[i] > 0 and #groups[i] <= 16, "Native team respawn marker group unavailable")
        table.sort(groups[i], function(a, b) return path(a) < path(b) end)
        local current = gm[spec.field]
        if valid(current) then
            for _, actor in ipairs(groups[i]) do
                if current:GetAddress() == actor:GetAddress() then chosen[i] = actor end
            end
            assert(chosen[i], "Existing native team respawn differs from the loaded terrain group")
        else chosen[i] = groups[i][1] end
    end
    assert(chosen[1]:GetAddress() ~= chosen[2]:GetAddress(), "Both teams resolved to one respawn marker")
    -- Same two assignments as the preserved solo collector repair. These
    -- caches serve KO respawn; live false-respawn instead uses StartSpot.
    for i, spec in ipairs(specs) do
        if not valid(gm[spec.field]) then gm[spec.field] = chosen[i] end
        assert(valid(gm[spec.field]) and gm[spec.field]:GetAddress() == chosen[i]:GetAddress(),
            "Native team respawn cache readback failed")
    end
    return chosen, groups
end
-- Full-map travel uses UE's seamless route so the helper's UDP endpoint stays
-- alive. The first full-arena candidate is solo-only; party travel is untested.
local equippedAwakeningPaths, sameAwakeningPaths
local function streamVisible(world, id)
    local stream = H.GetGameplayStatics():GetStreamingLevel(world, H.FindOrAddFName(id))
    if not valid(stream) or not stream:IsLevelLoaded() or not stream:IsLevelVisible()
        or stream:IsStreamingStatePending() then return false end
    local level = stream:GetLoadedLevel()
    return valid(level) and valid(level.OwningWorld) and level.OwningWorld:GetAddress() == world:GetAddress()
end
ensureArenaAudio = function(world, gs)
    local map = gs.CurrentMapData
    if not valid(map) then return false end
    local name = text(map.AudioLevelName)
    assert(name ~= "None" and name ~= "", "Native map audio level unavailable")
    if entry.audioRequested then
        assert(entry.audioRequested.world == world:GetAddress() and entry.audioRequested.name == name,
            "Audio map changed while loading")
    end
    if streamVisible(world, name) then return true end
    if not entry.audioRequested then
        local stream = H.GetGameplayStatics():GetStreamingLevel(world, H.FindOrAddFName(name))
        assert(valid(stream), "Native map audio stream is not declared by the arena")
        entry.audioRequested = {world=world:GetAddress(), name=name}
        -- PMPlayerState.StreamAudioLevel skips all authority instances. Restore
        -- only the authored host stream request; the engine completes loading.
        -- No latent completion callback or player-ready flag is synthesized.
        stream:SetShouldBeLoaded(true)
        stream:SetShouldBeVisible(true)
        log("MAP host_audio_requested=" .. name)
    end
    return false
end
local function arenaReady(world, gs, team)
    -- Seamless guests can possess a ready pawn before AssignedTeam replicates.
    -- TeamZero has no authored scenery layer; retain the existing cover and
    -- deadline until the host's native team assignment arrives. A real team's
    -- missing/duplicate layer remains a catalog error, not a loading retry.
    if team == 0 then return false end
    assert(team == 1 or team == 2, "Native arena team is invalid")
    local map, layer = gs.CurrentMapData, nil
    if not valid(map) then return false end
    map.PerTeamLayerStreamingId:ForEach(function(key, value)
        if unwrap(key) == team then
            assert(not layer, "Duplicate native arena layer for team")
            layer = text(unwrap(value))
        end
    end)
    assert(layer and layer ~= "None" and layer ~= "", "Native arena scenery layer unavailable")
    local audio = text(map.AudioLevelName)
    assert(audio ~= "None" and audio ~= "", "Native arena audio layer unavailable")
    return terrainReady(world, gs.CurrentTerrainData) and streamVisible(world, layer) and streamVisible(world, audio)
end
local function currentMapActor(actor, world)
    local level = valid(actor) and actor:GetLevel() or nil
    return valid(level) and valid(level.OwningWorld) and level.OwningWorld:GetAddress() == world:GetAddress()
        and not actor:IsActorBeingDestroyed()
end
local ONI_FOLIAGE_MESH = "/Game/Prometheus/Maps/EnvironmentArt/Arenas/OniVillage/Meshes/LOD0/SM_Arena_OniVillage_Foliage_LOD0.SM_Arena_OniVillage_Foliage_LOD0"
local oniCoreCollisions = {} -- Scalar identities/original responses, never UObject wrappers.
restoreOniCoreCollision = function(reason)
    if not next(oniCoreCollisions) then return end
    local world = context()
    for key, saved in pairs(oniCoreCollisions) do
        if valid(world) and world:GetAddress() == saved.world then
            local component = StaticFindObject(saved.path)
            local owner = valid(component) and component:GetOwner() or nil
            if valid(component) and component:GetAddress() == saved.component
                and currentMapActor(owner, world) and owner:GetAddress() == saved.owner
                and class(owner) == "BP_Arena_OniVillage_LOD0_C"
                and class(component) == "StaticMeshComponent" and path(component.StaticMesh) == ONI_FOLIAGE_MESH
                and component:GetCollisionResponseToChannel(saved.channel) == 0 then
                component:SetCollisionResponseToChannel(saved.channel, saved.previous)
                assert(component:GetCollisionResponseToChannel(saved.channel) == saved.previous,
                    "Oni original collision response did not restore")
                log("ONI foliage_core_collision restored reason=" .. reason)
            end
        end
        oniCoreCollisions[key] = nil -- Unloaded/replaced objects need no cleanup.
    end
end
local function repairOniCoreCollision(world, pc, gm, gs)
    if world:GetFName():ToString() ~= "GameMapOniVillage" then
        restoreOniCoreCollision("Oni arena scope ended")
        return true
    end
    local admittedWorld, admittedPC, admittedGM, admittedGS = admitted()
    assert(valid(world) and valid(pc) and valid(gs) and valid(world.NetDriver)
        and admittedWorld:GetAddress() == world:GetAddress() and admittedPC:GetAddress() == pc:GetAddress()
        and admittedGS:GetAddress() == gs:GetAddress() and pc:IsLocalController(),
        "Oni collision repair requires the current admitted local player")
    local host = entry.role == "host"
    assert((host and pc:HasAuthority() and gs:HasAuthority() and class(gm) == "GameMode_Practice_C"
            and valid(admittedGM) and admittedGM:GetAddress() == gm:GetAddress()
            and not valid(world.NetDriver.ServerConnection))
        or (entry.role == "guest" and not pc:HasAuthority() and not gs:HasAuthority()
            and not valid(gm) and not valid(admittedGM) and valid(world.NetDriver.ServerConnection)),
        "Oni collision repair role or authority mismatch")
    local masters = {}
    for _, actor in ipairs(FindAllOf("BP_Arena_OniVillage_Master_C") or {}) do
        if currentMapActor(actor, world) then masters[#masters+1] = actor end
    end
    assert(#masters <= 1, "Ambiguous current Oni scenery master")
    if #masters == 0 then return false end -- Native arena/quality loading is asynchronous.
    local master, lod = masters[1], masters[1].SpawnedArenaLOD
    if not currentMapActor(lod, world) then return false end
    assert(valid(lod:GetOwner()) and lod:GetOwner():GetAddress() == master:GetAddress(),
        "Oni scenery LOD owner mismatch")
    if class(lod) == "BP_Arena_OniVillage_LOD1_C" then return true end -- No foliage in this authored LOD.
    assert(class(lod) == "BP_Arena_OniVillage_LOD0_C", "Unexpected Oni scenery LOD")
    local foliage = lod.SM_Arena_OniVillage_Foliage_LOD0
    assert(valid(foliage) and class(foliage) == "StaticMeshComponent"
        and foliage:GetFName():ToString() == "SM_Arena_OniVillage_Foliage_LOD0"
        and valid(foliage:GetOwner()) and foliage:GetOwner():GetAddress() == lod:GetAddress()
        and path(foliage.StaticMesh) == ONI_FOLIAGE_MESH, "Oni foliage identity mismatch")
    -- Read the native Core channel even when no Core has been spawned yet.
    -- GetCDO is the pinned UE4SS UClass API; never mutate the class defaults.
    local core = gs.CurrentRock
    if not currentMapActor(core, world) then
        -- A guest has no GameMode actor. The admitted Practice class supplies
        -- the same read-only native Core default before its first replication.
        local defaults = gm
        if not host then
            local modeClass = loadAsset(PRACTICE_MODE)
            assert(valid(modeClass) and path(modeClass) == PRACTICE_MODE, "Native Practice GameMode class unavailable")
            defaults = modeClass:GetCDO()
        end
        assert(valid(defaults) and class(defaults) == "GameMode_Practice_C" and valid(defaults.RockClass),
            "Native Practice Core class unavailable")
        core = defaults.RockClass:GetCDO()
    else
        assert(core:HasAuthority() == host, "Practice Core authority differs from the admitted role")
    end
    assert(valid(core) and core:IsA(StaticFindObject("/Script/Prometheus.PMRockCharacter"))
        and valid(core.CapsuleComponent), "Native Core collision capsule unavailable")
    local channel = core.CapsuleComponent:GetCollisionObjectType()
    assert(type(channel) == "number" and channel >= 0 and channel < 32 and channel % 1 == 0,
        "Native Core collision channel unavailable")
    local before = foliage:GetCollisionResponseToChannel(channel)
    if before ~= 0 then
        local key = path(foliage)
        oniCoreCollisions[key] = {world=world:GetAddress(), path=key, component=foliage:GetAddress(),
            owner=lod:GetAddress(), channel=channel, previous=before}
        -- The live sweep hit this decorative mesh at X890.748, before the
        -- reflective wall at X910. Ignore only the Core, preserving all other
        -- channels, scenery visuals, the floor and native bounce physics.
        foliage:SetCollisionResponseToChannel(channel, 0)
        assert(foliage:GetCollisionResponseToChannel(channel) == 0, "Oni Core collision response did not apply")
        log("ONI foliage_core_collision component=" .. path(foliage)
            .. " channel=" .. channel .. " previous=" .. tostring(before) .. " response=0")
    end
    return true
end
-- Keep the map-only helpers out of the coordinator's main local scope.
do
local function currentMapBotActors(world, pc)
    local controllers, pawns = {}, {}
    for _, controller in ipairs(FindAllOf("PMAIController") or {}) do
        if currentMapActor(controller, world) then controllers[#controllers+1] = controller end
    end
    for _, pawn in ipairs(FindAllOf("PMCharacter") or {}) do
        if currentMapActor(pawn, world) and pawn:GetAddress() ~= pc.Pawn:GetAddress() then
            if pawn:IsBotControlled() then pawns[#pawns+1] = pawn
            else
                local owner=pawn:GetController()
                assert(currentMapActor(owner,world) and class(owner)=="PlayerController_Practice_C"
                    and owner:HasAuthority() and valid(owner.Player) and valid(owner.Pawn)
                    and owner.Pawn:GetAddress()==pawn:GetAddress(), "Unowned player prevents arena travel")
            end
        end
    end
    assert(#controllers <= 6 and #pawns <= 6, "Practice enemy inventory exceeds supported roster")
    return controllers, pawns
end
local function mapCharacterProgression(ps)
    -- Preserve exact native points, including partial progress below the first
    -- displayed level. StartingLevel is not the minimum permitted progression.
    local points,maximum=ps:GetCharacterLevel(),ps:GetMaxCharacterLevel()
    assert(type(points)=="number" and points==math.floor(points) and type(maximum)=="number"
        and maximum==math.floor(maximum) and maximum>=1 and maximum<=2147483647
        and points>=0 and points<=maximum,"Native character progression is not ready for map travel")
    return points
end
-- The picker works with a floor hit, not the capsule centre. Keep only
-- numbers across native callbacks, including when capturing a moving bot.
local function botPose(pawn)
    local capsule=pawn.CapsuleComponent
    assert(valid(capsule) and valid(capsule:GetOwner()) and capsule:GetOwner():GetAddress()==pawn:GetAddress(),
        "Practice bot collision capsule changed")
    local height=capsule:GetScaledCapsuleHalfHeight()
    assert(type(height)=="number" and height>0 and height<1000,"Bot collision height unavailable")
    local location=pawn:K2_GetActorLocation()
    local point={x=location.X,y=location.Y,z=location.Z-height-2}
    local yaw=pawn:K2_GetActorRotation().Yaw
    assert(math.abs(point.x)<=20000 and math.abs(point.y)<=20000 and math.abs(point.z)<=20000
        and math.abs(yaw)<=360,"Bot placement unavailable")
    return point,yaw,height
end
local function destinationFloor(actor,point)
    -- The native arena trace writes the FVector into the table directly.
    -- Never trust the vertical coordinate of a file or a different map.
    local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
    local trace=StaticFindObject("/Script/Prometheus.PMGameplayStatics:FindFloorLocation")
    if not valid(library) or class(trace)~="Function" then return nil end
    local output={X=0,Y=0,Z=0}
    local z=actor:K2_GetActorLocation().Z
    local ok,found=pcall(trace,library,actor,{X=point.x,Y=point.y,Z=z+500},{X=point.x,Y=point.y,Z=z-1000},output)
    if not ok then log("SETUP floor trace unavailable: "..tostring(found));return nil end
    if found==true and type(output.X)=="number" and type(output.Y)=="number" and type(output.Z)=="number"
        and math.abs(output.X-point.x)<=1 and math.abs(output.Y-point.y)<=1 and math.abs(output.Z)<=20000 then
        return {x=point.x,y=point.y,z=output.Z}
    end
end
function M.coreFloor(point)
    local _,pc=M.controlContext()
    assert(readyControlledPawn(pc),"Wait for the host to respawn")
    return destinationFloor(pc.Pawn,point)
end
local function botRecipe(token)
    local settings=entry.botRuleSettings and entry.botRuleSettings[token]
    if not settings then return nil end
    local copy={}
    for _,field in ipairs({"actionSlot","target","trigger","triggerSlot","reactionMs","exitLeadMs","ai","aiReactionMs"}) do
        copy[field]=settings[field]
    end
    copy.reactionMs=copy.reactionMs or math.floor((settings.delay or 0)*1000+.5)
    copy.exitLeadMs=copy.exitLeadMs or 150
    copy.delay=copy.reactionMs/1000
    copy.steps=copyBotSteps(settings.steps)
    if not copy.steps then
        -- The legacy single-action form keeps the marked point under its old
        -- token. Normalize it before that scope and its controls disappear.
        local spec=botRuleSpec(token,settings)
        local step={kind="action",action_slot=spec.action_slot,target_kind=spec.target_kind}
        if step.target_kind=="point" then step.point={x=spec.point.x,y=spec.point.y,z=spec.point.z}
        elseif step.target_kind=="participant" then step.target_token=spec.target_token end
        copy.steps={step}
    end
    for _,step in ipairs(copy.steps) do
        assert(not step.target_token or step.target_token=="self","Practice bot has a target from a different setup")
    end
    return copy
end
local function botLayoutContext(revision,readOnly)
    checkUIRevision(revision)
    M.requireSetupReleased()
    assert(entry and entry.role=="host" and entry.stage=="active" and not assignedTravel and not entry.mapSelection
        and not entry.visualPending and not entry.mapBotEdits and not entry.characterSelection
        and not entry.botSelection and not entry.botRemoval and not entry.botSpawn
        and not entry.configurationFailed and (readOnly or M.setupHeld()),
        "Pause Setup before editing bots")
    assert(not M.queueChanging(),"Finish changing queues before arranging the arena")
    local adapter=M.ensureControls()
    local snapshot=adapter:snapshot()
    assert(snapshot.canManageShared and not snapshot.pending,"Practice setup is busy")
    return adapter,snapshot.roster
end
function M.botAwakeningIds(token,revision)
    -- Duplicating a bot may read its current loadout during free play.
    -- Changing that loadout still requires the host's setup pause.
    local adapter=botLayoutContext(revision,true)
    return adapter:botAwakeningIds(token)
end
function M.botAwakenings(token,revision)
    local selected={}
    for _,id in ipairs(M.botAwakeningIds(token,revision)) do selected[id]=true end
    return selected
end
function M.chooseBotAwakening(token,id,equipped,revision)
    local adapter=botLayoutContext(revision)
    assert(type(equipped)=="boolean" and type(id)=="string","Invalid bot awakening request")
    local ids=adapter:botAwakeningIds(token)
    local saved=entry.savedLayout and entry.savedLayout.bots[token]
    -- Older files leave the current loadout intact.
    if saved and not saved.awakenings then saved.awakenings={table.unpack(ids)} end
    local found
    for i,current in ipairs(ids) do if current==id then found=i;break end end
    if found and not equipped then table.remove(ids,found)
    elseif not found and equipped then ids[#ids+1]=id
    elseif not found then adapter:validateBotAwakenings({id});return true
    else return true end
    adapter:setBotAwakenings(token,ids)
    if saved then saved.powersEdited=not sameAwakeningPaths(saved.awakenings,ids) end
    -- Size and range can change without replacing the pawn. Republish the
    -- preview now. Start validates again before arming any actual observers.
    local settings=entry.botRuleSettings and entry.botRuleSettings[token]
    if settings and ((settings.ai or 0)>0 or settings.trigger>=3)
        and not (entry.botRuleErrors and entry.botRuleErrors[token]) then
        local ok,why=pcall(function()M.ensureBotRules():configure(botRuleSpec(token,settings))end)
        if not ok then
            entry.botRuleErrors=entry.botRuleErrors or {}
            entry.botRuleErrors[token]="Review the bot's range after changing awakenings"
            log("BOT_RULE range refresh unavailable: "..tostring(why))
        end
    end
    return true
end
-- The checkpoint owns the original pose and loadout. Sequence data already
-- lives in checkpointRules, separate from the native spawn description.
function M.captureBot(row)
    local adapter=M.currentControls()
    local _,_,_,_,_,_,pawn=adapter:resolveTarget(row.token)
    local point,yaw=botPose(pawn)
    return {characterId=row.characterId,team=row.team,level=row.level,point=point,yaw=yaw,
        name=entry.botNames and entry.botNames[row.token],awakenings=adapter:botAwakeningIds(row.token)}
end
function M.captureRemoval(row)
    local item=M.captureBot(row)
    item.settings=botRecipe(row.token)
    assert(require("practice_presets").validateBot(item),"Cannot undo this bot removal")
    return {token=row.token,name=item.name or row.characterName or row.name or "Bot",row=item}
end
function M.removalUndo(revision)
    if not entry or entry.role~="host" or revision~=state.revision or entry.stage~="active"
        or assignedTravel or entry.mapSelection or entry.configurationFailed then return end
    local history=entry.removedBots
    local removed=history and history[#history]
    if removed then
        return {token=removed.token,name=removed.name,enabled=not entry.botSpawn and not entry.botRemoval
            and not entry.botSelection and not entry.characterSelection and not entry.visualPending}
    end
end
function M.undoRemoval(revision,token)
    local undo=M.removalUndo(revision)
    assert(undo and undo.enabled and undo.token==token,"Bot removal is no longer available")
    local removed=entry.removedBots[#entry.removedBots]
    M.spawnLayoutBot(removed.row,revision,{revision=revision,token=token})
    return true
end
-- Native spawning needs live world ticks. Chain one receipt at a time,
-- with the same world, host, queue, pause and capacity checks as Load.
function M.restoreRemovedBots(plan,revision,index)
    local item=plan[index]
    if not item then return M.scenarioAction("resumeBotRetry",revision,plan) end
    if index==1 then
        local rows={}
        for i,bot in ipairs(plan)do rows[i]=bot.row end
        M.validateBotLayout(rows,revision)
    end
    M.spawnLayoutBot(item.row,revision,{revision=revision,token=item.token,plan=plan,index=index})
    return true
end
function M.finishBotRestoration(restore,token,placed)
    checkUIRevision(restore.revision)
    -- Once a new pawn exists, another click must never duplicate it, even
    -- when placement failed. Leave that pawn available for manual correction.
    local history=entry.removedBots or {}
    for i,item in ipairs(history)do
        if item.token==restore.token then table.remove(history,i);break end
    end
    local saved=entry.savedLayout and entry.savedLayout.bots
    if saved and saved[restore.token] then
        saved[token],saved[restore.token]=saved[restore.token],nil
    end
    local scenario=M.ensureScenario()
    local ok,rebound=pcall(scenario.participantRecreated,scenario,restore.token,token,restore.plan)
    if restore.plan then
        assert(ok and rebound==true,ok and "Retry participant changed" or rebound)
        if placed then M.restoreRemovedBots(restore.plan,restore.revision,restore.index+1)end
    elseif not ok then
        -- Undo also works for a striker edited since Start. Its new loadout
        -- may legitimately be incompatible with the last run.
        log("SETUP removed bot restored with changed configuration: "..tostring(rebound))
    end
end
local function captureLayoutRows(adapter,roster,bots,assignments)
    local result={}
    for _,row in ipairs(roster) do
        if row.isBot then
            assert(row.canEdit and row.ready,"Wait for all participants to respawn")
            local _,_,_,_,ps,owner,pawn=adapter:resolveTarget(row.token)
            local point,yaw=botPose(pawn)
            local item={characterId=row.characterId,team=row.team,level=row.level,point=point,yaw=yaw,
                name=entry.botNames and entry.botNames[row.token],settings=botRecipe(row.token),
                awakenings=adapter:botAwakeningIds(row.token)}
            if bots then
                local match
                for _,bot in ipairs(bots) do
                    if bot.playerState==ps:GetAddress() and bot.controller==owner:GetAddress() and bot.pawn==pawn:GetAddress() then
                        match=bot;break
                    end
                end
                assert(match and not match.layout,"Practice enemy changed while preparing arena travel")
                match.layout=item
            else
                assert(require("practice_presets").validateBot(item),"Invalid Practice bot setup")
                if assignments then assignments[#assignments+1]={token=row.token,row=item} end
            end
            result[#result+1]=item
        end
    end
    assert(not bots or #result==#bots,"Practice bot roster changed")
    return result
end
-- A saved file and the Retry checkpoint have independent lifetimes. Keep
-- detached editor values on the session so rebuilding the HUD loses neither.
-- Ordinary movement and XP must never count as edits to the saved lineup.
function M.rememberLayout(id,map,core,assignments)
    local saved={id=id,map=map,core=core,bots={},count=#assignments}
    for _,item in ipairs(assignments)do
        local row=item.row
        saved.bots[item.token]={characterId=row.characterId,name=row.name,team=row.team,
            level=row.level,x=row.point.x,y=row.point.y,awakenings=row.awakenings,
            settings=botRecipe(item.token)}
    end
    entry.savedLayout=saved
end
function M.forgetLayout(id)
    if entry.savedLayout and (not id or id==entry.savedLayout.id) then entry.savedLayout=nil end
end
function M.layoutPosition(token,point)
    local row=entry.savedLayout and entry.savedLayout.bots[token]
    if row then row.moved=math.abs(row.x-point.x)>1 or math.abs(row.y-point.y)>1 end
end
function M.layoutCheckpoint(restoring)
    if entry then entry.removedBots=nil end
    if not entry or not entry.savedLayout then return end
    for _,row in pairs(entry.savedLayout.bots)do
        if restoring then
            row.moved,row.levelEdited=row.retryMoved,row.retryLevel
        else
            row.retryMoved,row.retryLevel=row.moved,row.levelEdited
        end
    end
end
function M.layoutChanged(map,core,roster)
    local saved=entry.savedLayout
    if not saved or saved.map~=map then return true end
    -- Only the bounded portable recipe and launch, never execution cursors,
    -- actors, status messages, Retry mode or the library's preview selection.
    local function same(a,b)
        if a==b then return true end
        if type(a)~="table" or type(b)~="table" then return false end
        for k,v in pairs(a)do if not same(v,b[k])then return false end end
        for k in pairs(b)do if a[k]==nil then return false end end
        return true
    end
    if not same(core,saved.core)then return true end
    local count=0
    for _,row in ipairs(roster)do
        if row.isBot then
            count=count+1
            local old=saved.bots[row.token]
            if not old or old.characterId~=row.characterId or old.team~=row.team or old.name~=row.customName
                or old.levelEdited or old.moved or old.powersEdited
                or not same(old.settings,botRecipe(row.token))then return true end
        end
    end
    return count~=saved.count
end
function M.beginBotLayout(revision)
    botLayoutContext(revision)
    local result=M.ensureScenario():beginBotLayout()
    entry.removedBots=nil
    return result
end
function M.captureBotLayout(revision)
    -- Bind tokens in the same pass as the captured file. Roster ordering
    -- can change, and tokens must never enter the portable data.
    local adapter,roster=botLayoutContext(revision)
    local assignments={}
    return captureLayoutRows(adapter,roster,nil,assignments),assignments
end
local function checkedLayoutPlacement(row,pawn)
    assert(require("practice_presets").validateBot(row),"Invalid Practice bot setup")
    return assert(destinationFloor(pawn,row.point),"Bot placement was blocked; previous position retained")
end
function M.validateBotLayout(rows,revision,removals)
    local adapter,roster=botLayoutContext(revision)
    assert(type(rows)=="table" and #rows>=1 and #rows<=6,"Invalid Practice bot setup")
    for key in pairs(rows) do
        assert(type(key)=="number" and key%1==0 and key>=1 and key<=#rows,"Invalid Practice bot setup")
    end
    local world,_,_,_,_,_,pawn=adapter:resolveTarget("self")
    local catalog=currentCatalog(world)
    local host
    for _,r in ipairs(roster) do if r.isLocal then host=r end end
    for i=1,#rows do
        local row=rows[i]
        checkedLayoutPlacement(row,pawn)
        if row.awakenings then adapter:validateBotAwakenings(row.awakenings) end
        assert(host and row.level>=host.minLevel and row.level<=host.maxLevel,"Invalid Practice level")
        assert(require("practice_catalog").resolveCharacter(row.characterId,catalog),"Bot character is unavailable")
    end
    -- Reused bots must be idle to reposition too. Check both sets before
    -- replacing the checkpoint or removing a single pawn.
    local checked={}
    for _,token in ipairs(removals or {}) do
        adapter:validateBotRemoval(token)
        checked[token]=true
    end
    for _,r in ipairs(roster) do
        if r.isBot and not checked[r.token] then adapter:validateBotRemoval(r.token) end
    end
    return true
end
function M.removeLayoutBot(token,revision)
    -- Native removal runs across frames. Recheck the paused host, queue and
    -- world every time, then use the same guarded path as Remove bot.
    botLayoutContext(revision)
    return M.botRuleAction(8,token,{layout=true},revision)
end
function M.spawnLayoutBot(row,revision,restore)
    local adapter,roster=botLayoutContext(revision)
    local _,_,_,_,_,_,pawn=adapter:resolveTarget("self")
    local point=checkedLayoutPlacement(row,pawn)
    if row.awakenings then adapter:validateBotAwakenings(row.awakenings) end
    for _,r in ipairs(roster) do
        if r.isLocal then assert(row.level>=r.minLevel and row.level<=r.maxLevel,"Invalid Practice level") end
    end
    local settings
    if row.settings then
        settings={};for k,v in pairs(row.settings) do settings[k]=k=="steps" and copyBotSteps(v) or v end
    end
    return M.spawnBot(row.characterId,row.team,point,revision,
        {layout=true,restore=restore,name=row.name,level=row.level,yaw=row.yaw,settings=settings,
            awakenings=row.awakenings and {table.unpack(row.awakenings)}})
end
function M.applyLayoutBot(token,row,revision)
    local adapter,roster=botLayoutContext(revision)
    local old
    for _,r in ipairs(roster) do if r.token==token and r.isBot and r.canEdit then old=r;break end end
    assert(old,"Selected bot is not ready")
    local _,_,_,_,ps,_,pawn=adapter:resolveTarget(token)
    local point=checkedLayoutPlacement(row,pawn)
    assert(old.team==row.team and row.characterId==old.characterId,"Selected bot changed")
    assert(row.level>=old.minLevel and row.level<=old.maxLevel,"Invalid Practice level")
    local original,heading=botPose(pawn)
    local previousIds,changed
    if row.awakenings then
        adapter:validateBotAwakenings(row.awakenings)
        previousIds=adapter:botAwakeningIds(token)
    end
    local address,name=pawn:GetAddress(),path(pawn)
    local function check()
        local _,_,_,_,_,_,current=adapter:resolveTarget(token)
        assert(current:GetAddress()==address and path(current)==name and M.setupHeld(),"Selected bot changed")
    end
    local runtime=M.ensureBotRules()
    local placed
    local applied,why=pcall(function()
        check()
        if row.level~=old.level then adapter:setLevel(token,row.level);check() end
        if previousIds then changed=adapter:setBotAwakenings(token,row.awakenings);check() end
        runtime:place(token,point,row.yaw)
        placed=true
        check()
        -- botRuleAction detaches the steps on its input. Give it a separate
        -- container too, so editor mutations never rewrite the loaded file.
        local settings={}
        for k,v in pairs(row.settings or {}) do settings[k]=v end
        M.botRuleAction(row.settings and 1 or 12,token,settings,revision)
    end)
    if not applied then
        -- A rejected cast type must not silently reposition an existing bot.
        check()
        if changed then adapter:setBotAwakenings(token,previousIds);check() end
        if row.level~=old.level then adapter:restoreProgression(ps,old.rawProgression);check() end
        if placed then runtime:place(token,original,heading) end
        error(why,0)
    end
    entry.botNames=entry.botNames or {};entry.botNames[token]=row.name
    if entry.botRulePoints then entry.botRulePoints[token]=nil end
    entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
    return true
end
-- A native spawn briefly releases pause. Earlier bots can gain a level or
-- be pushed while later pawns initialize. Reconcile once, under the final
-- pause, only after proving the entire exact lineup still matches.
function M.finishBotLayout(assignments,revision)
    local adapter,roster=botLayoutContext(revision)
    assert(type(assignments)=="table" and #assignments>=1 and #assignments<=6,"Invalid Practice bot setup")
    local function indexBots(rows)
        local index,count={},0
        for _,r in ipairs(rows) do
            if r.isBot then index[r.token]=r;count=count+1 end
        end
        assert(count==#assignments,"Practice lineup changed")
        return index
    end
    local index=indexBots(roster)
    local function resolve(item)
        local token,row=item.token,item.row
        local _,_,_,_,ps,_,pawn=adapter:resolveTarget(token)
        assert(M.setupHeld() and ps:IsABot() and ps.AssignedTeam==row.team
            and valid(ps.ChosenCharacterData) and text(ps.ChosenCharacterData:GetCharacterId())==row.characterId
            and pawn:GetAddress()==item.address and path(pawn)==item.path
            and (entry.botNames and entry.botNames[token])==row.name
            and not (entry.botRuleErrors and entry.botRuleErrors[token]),"Practice lineup changed")
        local point,yaw=botPose(pawn)
        local atTarget=math.abs(point.x-row.point.x)<=1 and math.abs(point.y-row.point.y)<=1
            and math.abs((yaw-row.yaw+180)%360-180)<=1
        return atTarget,pawn
    end
    local plan={}
    for i=1,#assignments do
        local a=assignments[i]
        local r=index[a.token]
        assert(r and r.ready and r.canEdit and require("practice_presets").validateBot(a.row),"Practice lineup changed")
        assert(a.row.level>=r.minLevel and a.row.level<=r.maxLevel,"Invalid Practice level")
        index[a.token]=nil
        local _,_,_,_,_,_,pawn=adapter:resolveTarget(a.token)
        if a.row.awakenings then adapter:validateBotAwakenings(a.row.awakenings) end
        local item={token=a.token,row=a.row,level=r.level,address=pawn:GetAddress(),path=path(pawn)}
        resolve(item)
        plan[i]=item
    end
    for _,item in ipairs(plan) do
        local atTarget,pawn=resolve(item)
        if item.level~=item.row.level then
            adapter:setLevel(item.token,item.row.level)
            atTarget,pawn=resolve(item)
        end
        if item.row.awakenings and adapter:setBotAwakenings(item.token,item.row.awakenings) then
            atTarget,pawn=resolve(item)
        end
        if not atTarget then
            local point=checkedLayoutPlacement(item.row,pawn)
            resolve(item)
            M.ensureBotRules():place(item.token,point,item.row.yaw)
        end
    end
    index=indexBots(adapter:snapshot().roster)
    for _,item in ipairs(plan) do
        local r=index[item.token]
        assert(r and r.ready and r.canEdit and r.level==item.row.level,"Practice lineup changed")
        assert(resolve(item),"Bot placement was blocked; previous position retained")
        if item.row.awakenings then
            assert(sameAwakeningPaths(adapter:botAwakeningIds(item.token),item.row.awakenings),
                "Bot awakenings changed while arranging the lineup")
        end
    end
    return true
end
local function snapshotMapBots(world, pc, gs)
    local controllers, pawns = currentMapBotActors(world, pc)
    local roster, pawnSet, rows, ready = {}, {}, {}, #controllers == #pawns
    for _, pawn in ipairs(pawns) do pawnSet[pawn:GetAddress()] = true end
    for index=1,gs.PlayerArray:GetArrayNum() do
        local ps = unwrap(gs.PlayerArray[index])
        if currentMapActor(ps, world) and ps:IsABot() then
            assert(ps:IsABot() and not ps:IsLocalPlayer() and ps:HasAuthority(), "Unexpected player in solo arena roster")
            assert(not roster[ps:GetAddress()], "Duplicate Practice enemy PlayerState")
            roster[ps:GetAddress()] = true
        end
    end
    for _, controller in ipairs(controllers) do
        local ps, pawn = controller.PlayerState, controller:K2_GetPawn()
        if not currentMapActor(ps, world) or not currentMapActor(pawn, world)
            or not pawn:IsFullyInitialized() or pawn:IsDead() then return nil end
        local owner, pawnPS, psPawn = ps:GetOwner(), pawn.PlayerState, ps:GetPawn()
        assert(controller:HasAuthority() and pawn:HasAuthority() and roster[ps:GetAddress()]
            and pawnSet[pawn:GetAddress()] and valid(owner) and owner:GetAddress() == controller:GetAddress()
            and valid(pawnPS) and pawnPS:GetAddress() == ps:GetAddress()
            and valid(psPawn) and psPawn:GetAddress() == pawn:GetAddress()
            and valid(pawn:GetController()) and pawn:GetController():GetAddress() == controller:GetAddress(),
            "Practice enemy ownership changed before arena travel")
        local row = {controller=controller:GetAddress(), pawn=pawn:GetAddress(), playerState=ps:GetAddress(),
            character=path(ps.ChosenCharacterData), skin=path(ps.ChosenSkinData),
            behavior=path(controller.BehaviorTree), team=ps.AssignedTeam, rawProgression=mapCharacterProgression(ps),
            trainingPaths=equippedAwakeningPaths(ps)}
        row.point,row.yaw=botPose(pawn)
        assert(row.character and row.skin and row.behavior and (row.team == 1 or row.team == 2),
            "Practice enemy selections are not ready")
        assert(row.behavior == "/Game/Prometheus/AI/BT_Zombie.BT_Zombie",
            "Practice enemy behavior is not supported for arena travel")
        rows[#rows+1], roster[row.playerState], pawnSet[row.pawn] = row, nil, nil
    end
    if next(roster) or next(pawnSet) or not ready then return nil end
    table.sort(rows, function(a,b) return a.controller < b.controller end)
    return rows
end
local function sameMapBot(a, b)
    return a.character == b.character and a.skin == b.skin and a.behavior == b.behavior and a.team == b.team
end
local function snapshotMapPlayers(world, gs)
    local rows,seen={},{}
    for i=1,gs.PlayerArray:GetArrayNum() do
        local ps=unwrap(gs.PlayerArray[i])
        if currentMapActor(ps,world) and not ps:IsABot() then
            local pc=ps:GetOwner()
            assert(currentMapActor(pc,world) and class(pc)=="PlayerController_Practice_C" and pc:HasAuthority()
                and valid(pc.Player) and valid(pc.Player.PlayerController)
                and pc.Player.PlayerController:GetAddress()==pc:GetAddress()
                and readyControlledPawn(pc), "Wait for every player to finish respawning")
            if not pc:IsLocalController() then
                assert(valid(pc.NetConnection) and pc.NetConnection:GetAddress()==pc.Player:GetAddress()
                    and valid(pc.Player.OwningActor) and pc.Player.OwningActor:GetAddress()==pc:GetAddress(),
                    "Remote player connection owner changed before map preparation")
            end
            local key=pc.Player:GetAddress()
            assert(not seen[key],"Duplicate player connection in arena roster")
            seen[key]=true
            rows[#rows+1]={player=key,controller=pc:GetAddress(),character=assert(path(ps.ChosenCharacterData)),
                skin=assert(path(ps.ChosenSkinData)),team=ps.AssignedTeam,awakenings=equippedAwakeningPaths(ps),
                rawProgression=mapCharacterProgression(ps)}
            assert(ps.AssignedTeam==1 or ps.AssignedTeam==2,"Party member has no playable team")
        end
    end
    assert(#rows==#party.members,"Wait for the whole party before changing maps")
    table.sort(rows,function(a,b) return a.player<b.player end)
    return rows
end
local function mapPlayerControllers(world)
    local result={}
    for _,pc in ipairs(FindAllOf("PlayerController_Practice_C") or {}) do
        if currentMapActor(pc,world) and pc:HasAuthority() and valid(pc.Player) then
            assert(valid(pc.Player.PlayerController) and pc.Player.PlayerController:GetAddress()==pc:GetAddress(),
                "Destination player connection has not been handed over")
            if not pc:IsLocalController() then
                assert(valid(pc.NetConnection) and pc.NetConnection:GetAddress()==pc.Player:GetAddress()
                    and valid(pc.Player.OwningActor) and pc.Player.OwningActor:GetAddress()==pc:GetAddress(),
                    "Destination remote connection owner changed")
            end
            local key=pc.Player:GetAddress()
            assert(not result[key],"Duplicate destination connection owner")
            result[key]=pc
        end
    end
    return result
end
function M.chooseMap(id, revision, preview)
    M.requireSetupReleased()
    checkUIRevision(revision)
    local world, pc, gm, gs, ps, pawn = configurationContext()
    assert(arenaReady(world, gs, ps.AssignedTeam), "Current arena is still loading")
    local terrain, row, problem = require("practice_catalog").resolveMap(id,
        loadAsset("/Game/Prometheus/DataAssets/GameFormatData/GFD_Normal.GFD_Normal"))
    assert(terrain, problem)
    if path(gs.CurrentTerrainData) == row.asset_path and path(gs.CurrentMapData) == row.map_path
        and world:GetFName():ToString() == row.persistent_level then return {unchanged=true} end
    assert(ARENAS[row.persistent_level] and row.persistent_level ~= "GameMapPractice", "Unsupported complete arena")
    local map = loadAsset(row.map_path)
    assert(map:IsA(StaticFindObject("/Script/Prometheus.PMGameMapData"))
        and text(map.PersistentLevelName) == row.persistent_level, "Native arena wrapper mismatch")
    loadAsset(PRACTICE_MODE)
    local bots = assert(snapshotMapBots(world, pc, gs), "Practice enemy is still respawning; try switching maps again shortly")
    if #bots>0 then
        local adapter=M.ensureControls()
        captureLayoutRows(adapter,adapter:snapshot().roster,bots)
    end
    local selected = {id=id, level=row.persistent_level, map=row.map_path, terrain=row.asset_path,
        oldWorld=world:GetAddress(), oldController=pc:GetAddress(),
        driver=world.NetDriver:GetAddress(), localPlayer=pc.Player:GetAddress(),
        character=assert(path(ps.ChosenCharacterData)), skin=assert(path(ps.ChosenSkinData)),
        team=ps.AssignedTeam, awakenings=equippedAwakeningPaths(ps),
        hadCore=valid(gs.CurrentRock) or valid(gm.CurrentRock), overtime=gs.CurrentMatchIntensity==1, bots=bots, deadline=os.time()+90,
        players=snapshotMapPlayers(world,gs),members=#party.members}
    if preview then
        assert(M.setupHeld() and not M.queueChanging() and not assignedTravel and not entry.menuExitRequested
            and not entry.nativeJoinObserved,"Practice changed during map selection")
        -- Carry a preview through this host's exact travel only. No live actors,
        -- roster, edit confirmation or instruction to apply a lineup survives.
        selected.libraryPreview={revision=revision,party=party.key,map=id,deadline=selected.deadline,
            slot=preview.slot,bytes=preview.bytes,creator=preview.creator,query=preview.query,page=preview.page}
    end
    assert(selected.team == 1 or selected.team == 2, "Native team unavailable")
    if #party.members>1 then assert(network,"Party map changes require the multiplayer control helper") end
    -- A validation failure must leave the player's paused arrangement intact.
    -- Only release our pause once the initial poses and selections are owned.
    M.prepareSetupChange()
    if #party.members>1 then
        local ok,serial=pcall(network.beginTravel,selected.id)
        if not ok then M.finishSetupChange();error(serial,0) end
        selected.travelSerial=serial
    end
    -- Install the lock before changing anything. UI close cannot cancel travel.
    entry.libraryPreview=nil
    entry.mapSelection, entry.stage, entry.deadline = selected, "map_cover", selected.deadline
    -- Old participant tokens cannot identify any destination player. The
    -- captured rows own independent scalar copies of accepted edits.
    entry.botNames,entry.botRuleSettings,entry.botRulePoints,entry.botRuleErrors=nil,nil,nil,nil
    entry.mapBotEdits,entry.scenarioFailure,entry.lastCreatedBot,entry.botSetupStatus=nil,nil,nil,nil
    entry.mapNotice,entry.mapNoticeUntil=nil,nil
    if coreSpawn then coreSpawn:stop();coreSpawn=nil end
    stopArenaServices()
    entry.coreServePrepared=nil
    stopAssetPreparation()
    local returnToSetup=savedSetup.resumeAfterChange
    stopAbilitySlots()
    savedSetup.resumeAfterChange=returnToSetup
    if parity then parity.stop("map change") end
    entry.visualPending = true
    beginLoadingCover(world, "Preparing Practice arena")
    assert(writeContext(), "Map preparation transport lease could not be renewed")
    log("LOADING map cover requested destination=" .. selected.level)
    return {}
end
function M.takeLibraryPreview(ctx)
    if not entry or entry.stage~="active" or entry.visualPending or not entry.libraryPreview then return end
    local preview=entry.libraryPreview
    entry.libraryPreview=nil
    if assignedTravel or entry.menuExitRequested or entry.nativeJoinObserved or entry.role~="host"
        or not party or party.key~=preview.party or preview.revision~=state.revision or ctx.revision~=state.revision
        or os.time()>=preview.deadline or ctx.mapId~=preview.map or ctx.world:GetAddress()~=entry.world
        or ctx.pc:GetAddress()~=entry.pc or not M.setupHeld() then return end
    return preview
end
local function issueFullMapTravel(selected)
    local world, pc, gm, gs = admitted()
    local ps, pawn = pc.PlayerState, pc.Pawn
    assert(world:GetAddress() == selected.oldWorld and world.NetDriver:GetAddress() == selected.driver
        and valid(pc.Player) and pc.Player:GetAddress() == selected.localPlayer
        and readyPawn(pc) and path(ps.ChosenCharacterData) == selected.character
        and path(ps.ChosenSkinData) == selected.skin and ps.AssignedTeam == selected.team
        and sameAwakeningPaths(equippedAwakeningPaths(ps), selected.awakenings),
        "Practice selections changed before map loading")
    if not loadingCoverShown(world) then return false end
    if selected.travelSerial and not network.travelCovered(selected.travelSerial) then return false end
    local players=snapshotMapPlayers(world,gs)
    assert(#players==#selected.players,"Practice player roster changed during map preparation")
    for i,row in ipairs(players) do
        local saved=selected.players[i]
        assert(row.player==saved.player and row.controller==saved.controller
            and row.character==saved.character and row.skin==saved.skin
            and row.team==saved.team and sameAwakeningPaths(row.awakenings,saved.awakenings),
            "A player's selections changed while preparing map travel")
    end
    local map, terrain = loadAsset(selected.map), loadAsset(selected.terrain)
    local bots = assert(snapshotMapBots(world, pc, gs), "Practice enemy changed while preparing arena travel")
    assert(#bots == #selected.bots, "Practice enemy roster changed while preparing arena travel")
    for index, bot in ipairs(bots) do
        local saved = selected.bots[index]
        assert(sameMapBot(bot, saved) and sameAwakeningPaths(bot.trainingPaths,saved.trainingPaths)
            and bot.controller == saved.controller and bot.pawn == saved.pawn
            and bot.playerState == saved.playerState, "Practice enemy changed while preparing arena travel")
    end
    -- The cover/party acknowledgments can take several native earning ticks.
    -- Commit the latest authoritative points only after the entire unchanged
    -- roster/selection proof, immediately before teardown. Destination restore
    -- still requires these exact points in the same native callback.
    for i, row in ipairs(players) do selected.players[i].rawProgression=row.rawProgression end
    for i, bot in ipairs(bots) do selected.bots[i].rawProgression=bot.rawProgression end
    -- Keep all heavy mutation behind the native completed fade-in boundary.
    entry.stage = "map_travel"
    stopMovement()
    for _,controller in pairs(mapPlayerControllers(world)) do
        controller.Pawn.CharacterMovement:StopMovementImmediately()
        controller.Pawn.CharacterMovement:SetMovementMode(0,0)
    end
    if #selected.bots > 0 then
        -- Native cleanup destroys each AI controller and its pawn together.
        -- Destroying only pawns leaves respawn timers alive across seamless travel.
        pc:PracticeModeDestroyAllBots_Server()
        local controllers, pawns = currentMapBotActors(world, pc)
        local remaining = snapshotMapBots(world, pc, gs)
        assert(#controllers == 0 and #pawns == 0 and remaining and #remaining == 0,
            "Native Practice enemy removal did not finish")
        log("MAP enemies_removed=" .. #selected.bots)
    end
    if selected.hadCore then
        pc:PracticeModeDestroyRock_Server()
        assert(not valid(gs.CurrentRock) and not valid(gm.CurrentRock), "Native Core removal did not finish")
    end
    local instance = gi(world)
    instance.ChosenMapData, instance.ChosenTerrainData = map, terrain
    entry.selectionPaths[2], entry.selectionPaths[4] = selected.map, selected.terrain
    assert(path(instance.ChosenMapData) == selected.map and path(instance.ChosenTerrainData) == selected.terrain,
        "Native destination selections did not persist")
    gm.bUseSeamlessTravel = true
    assert(gm.bUseSeamlessTravel == true, "Native seamless travel was not enabled")
    assert(writeContext(), "Map travel transport lease could not be renewed")
    -- Fixed allowlisted package and class; no user-supplied command or URL.
    H.GetKismetSystemLibrary():ExecuteConsoleCommand(world,
        "ServerTravel " .. ARENA_ROOT .. selected.level .. "?game=" .. PRACTICE_MODE, pc)
    log("MAP full_arena_requested=" .. selected.id .. " target=" .. selected.level .. " players="..selected.members.." seamless=true")
    return true
end
progressFullMap = function()
    local selected = entry and entry.mapSelection
    if not selected or (entry.stage ~= "map_cover" and entry.stage ~= "map_travel") then return end
    assert(#party.members == selected.members and os.time() < selected.deadline,
        "Full arena travel timed out or party changed")
    if entry.stage == "map_cover" then
        if entry.role=="host" then issueFullMapTravel(selected)
        else
            local oldWorld=context()
            if oldWorld and loadingCoverShown(oldWorld) then entry.stage="map_travel" end
        end
        return
    end
    local world, pc = context()
    if not world or not valid(pc) or world:GetAddress() == selected.oldWorld
        or pc:GetAddress() == selected.oldController then return end
    -- Seamless travel visits a transient transition world. Admit only the exact
    -- selected destination with the original driver and local-player owner.
    if world:GetFName():ToString() ~= selected.level then return end
    local gs, gm = H.GetGameplayStatics():GetGameState(world), H.GetGameplayStatics():GetGameMode(world)
    if class(pc) ~= "PlayerController_Practice_C" or class(gs) ~= "GameState_Tutorial_C"
        or not valid(pc.PlayerState) then return end
    assert(pc:IsLocalController() and gi(world):GetAddress() == entry.gi and valid(world.NetDriver)
        and world.NetDriver:GetAddress() == selected.driver and valid(pc.Player)
        and pc.Player:GetAddress() == selected.localPlayer, "Full arena travel lost the admitted local connection")
    if entry.role=="host" then
        assert(class(gm)=="GameMode_Practice_C" and pc:HasAuthority() and not valid(world.NetDriver.ServerConnection)
            and world.NetDriver.ClientConnections:GetArrayNum()==selected.members-1,"Party host connections changed during travel")
    else
        assert(not valid(gm) and not pc:HasAuthority() and valid(world.NetDriver.ServerConnection),
            "Party guest connection changed during travel")
    end
    entry.mapName, entry.world, entry.pc, entry.driver = selected.level, world:GetAddress(), pc:GetAddress(), selected.driver
    entry.stage, entry.characterRequested, entry.phaseRequested, entry.movement = "terrain", nil, nil, nil
    entry.camera, entry.hudPawn, entry.hudReadyPawn, entry.hudReadyPS = nil, nil, nil, nil
    entry.lastReadiness, entry.phaseBarrierSummary = nil, nil
    entry.goals, entry.mapIdentifiersLogged, entry.audioRequested, entry.goalProbeAt = nil, nil, nil, nil
    entry.goalSaveReady = nil
    log("MAP destination_admitted=" .. selected.level .. " driver_preserved=true controller=" .. class(pc))
end
local function restoreOneMapPlayer(world, pc, gm, gs, selected)
    -- UE 5.1 GameModeBase replaces the PC after that client has loaded the map.
    -- The carried old PC must not consume the destination's one-shot request.
    if pc:GetAddress() == selected.controller then return false end
    local ps=pc.PlayerState
    if not valid(ps) then return false end
    assert(pc:HasAuthority() and ps:HasAuthority() and not ps:IsABot()
        and valid(ps:GetOwner()) and ps:GetOwner():GetAddress()==pc:GetAddress(),"Destination player owner changed")
    if not selected.characterRequested then
        local character, skin = loadAsset(selected.character), loadAsset(selected.skin)
        assert(character:IsA(StaticFindObject("/Script/Prometheus.PMCharacterData"))
            and skin:IsA(StaticFindObject("/Script/Prometheus.PMSkinData")), "Saved character or skin is unavailable")
        selected.characterRequested = true
        ps.ChosenSkinData = skin
        pc:PracticeModeRequestChosenCharacter_Server(character)
        log("MAP restoring_character=" .. text(character:GetFName()))
        return false
    end
    if not readyControlledPawn(pc) then return false end
    assert(path(ps.ChosenCharacterData) == selected.character and path(ps.ChosenSkinData) == selected.skin,
        "Character or equipped skin changed across map travel")
    if not selected.playerRestored then
        selected.playerRestored = true -- never replay a partially completed mutation
        local oldTeam = ps.AssignedTeam
        if oldTeam ~= selected.team then
            ps.AssignedTeam = selected.team
            ps:OnRep_AssignedTeam(oldTeam)
            ps:ForceNetUpdate()
        end
        local wanted, current = selected.awakenings, equippedAwakeningPaths(ps)
        if not sameAwakeningPaths(current, wanted) then
            local assets = {}
            for i, assetPath in ipairs(wanted) do
                assets[i] = loadAsset(assetPath)
                assert(assets[i]:IsA(StaticFindObject("/Script/Prometheus.PMTrainingData")), "Saved awakening unavailable")
            end
            -- Retire only the three source-proven orphan handles before the
            -- native all-training rebuild loses their owning instances.
            if ps.BuffManagerComponent.ActiveTrainings:GetArrayNum()>0 then
                assert(gs.CurrentMatchPhase==5,"Unexpected live trainings before destination gameplay; no rebuild made")
                M.ensureControls():retireTrainingEffects(ps)
            end
            ps.EquippedTrainings:Empty()
            for i, asset in ipairs(assets) do ps.EquippedTrainings[i] = asset end
            ps:OnRep_EquippedTrainings()
            ps:ForceNetUpdate()
        end
        assert(sameAwakeningPaths(equippedAwakeningPaths(ps), wanted)
            and ps.BuffManagerComponent.ActiveTrainings:GetArrayNum() == #wanted, "Saved awakening rebuild differs")
        local saved=playerConfiguration(pc).awakenings
        if saved then saved.ps=ps:GetAddress() end
        local starts = configureTeamRespawns(world, gm, gs)
        local marker = starts[selected.team]
        assert(pc.Pawn:K2_TeleportTo(marker:K2_GetActorLocation(), marker:K2_GetActorRotation()),
            "New arena rejected the authored team spawn")
        pc.Pawn:ForceNetUpdate()
    end
    assert(ps.AssignedTeam == selected.team, "Saved team changed during map restoration")
    assert(sameAwakeningPaths(equippedAwakeningPaths(ps), selected.awakenings)
        and valid(ps.BuffManagerComponent)
        and ps.BuffManagerComponent.ActiveTrainings:GetArrayNum() == #selected.awakenings,
        "Saved awakening state changed during map restoration")
    if gs.CurrentMatchPhase==5 then
        if not selected.levelRequested then
            selected.levelRequested=true -- never replay a partially completed level mutation
            M.ensureControls():restoreProgression(ps,selected.rawProgression)
        end
        assert(mapCharacterProgression(ps)==selected.rawProgression,"Saved player progression changed during map restoration")
    end
    return true
end
restoreMapPlayer = function(world, pc, gm, gs)
    local selected=entry.mapSelection
    assert(selected and os.time()<selected.deadline,"Map restoration timed out")
    assert(path(gs.CurrentMapData)==selected.map and path(gs.CurrentTerrainData)==selected.terrain,
        "Native destination consumed different arena selections")
    if entry.role=="guest" then
        -- The host restores all players before advancing the native match
        -- phase. Guest selection replicas may arrive after the world itself.
        return readyPawn(pc) and arenaReady(world,gs,pc.PlayerState.AssignedTeam)
    end
    local owners=mapPlayerControllers(world)
    local expected={}
    for _,saved in ipairs(selected.players) do expected[saved.player]=true end
    for key in pairs(owners) do assert(expected[key],"Unexpected player connection in the destination arena") end
    local complete=true
    for _,saved in ipairs(selected.players) do
        local target=owners[saved.player]
        if not target or not restoreOneMapPlayer(world,target,gm,gs,saved) then complete=false end
    end
    if not complete then return false end
    selected.playerRestored=true
    return arenaReady(world,gs,pc.PlayerState.AssignedTeam)
end

local function restoreMapOvertime(gs,selected)
    assert(type(selected.overtime)=="boolean","Saved Overtime state is unavailable")
    if not selected.overtimeRequested then
        selected.overtimeRequested=true
        M.ensureControls():setOvertime(selected.overtime)
    end
    assert((gs.CurrentMatchIntensity==1)==selected.overtime,"Saved Overtime state changed during map restoration")
    return true
end
local function restoreBotPose(world,selected,bot,ps,pawnAddress)
    local receipt=bot.restoredOwner
    local function current()
        assert(entry and entry.mapSelection==selected and entry.role=="host" and not assignedTravel
            and currentMapActor(ps,world) and ps:IsABot() and ps:HasAuthority()
            and ps:GetAddress()==receipt.playerState and path(ps)==receipt.playerStateName,
            "Restored bot player changed")
        local owner,pawn=ps:GetOwner(),ps:GetPawn()
        assert(currentMapActor(owner,world) and owner:HasAuthority()
            and owner:GetAddress()==receipt.controller and path(owner)==receipt.controllerName
            and currentMapActor(pawn,world) and pawn:HasAuthority() and pawn:GetAddress()==pawnAddress
            and pawn:IsFullyInitialized() and not pawn:IsDead() and pawn:IsBotControlled()
            and valid(pawn.PlayerState) and pawn.PlayerState:GetAddress()==receipt.playerState
            and valid(pawn:GetController()) and pawn:GetController():GetAddress()==receipt.controller,
            "Restored bot owner changed during placement")
        return pawn
    end
    local pawn=current()
    local floor=destinationFloor(pawn,bot.point)
    if not floor then return false end
    local original,yaw,height=botPose(current())
    local function at(point,angle)
        local p,r=botPose(current())
        return math.abs(p.x-point.x)<=1 and math.abs(p.y-point.y)<=1 and math.abs(p.z-point.z)<=1
            and math.abs((angle-r+180)%360-180)<=1
    end
    local function place(point,angle)
        local ok=current():K2_TeleportTo({X=point.x,Y=point.y,Z=point.z+height+2},{Pitch=0,Yaw=angle,Roll=0})
        current()
        return ok==true and at(point,angle)
    end
    local movement=pawn.CharacterMovement
    assert(valid(movement) and valid(movement:GetOwner()) and movement:GetOwner():GetAddress()==pawnAddress,
        "Restored bot movement owner changed")
    movement:StopMovementImmediately()
    local placed=place(floor,bot.yaw)
    -- Fall back to this world's own valid native spawn when a new wall,
    -- participant or hazard occupies the old coordinates. Never force overlap.
    if not placed and not at(original,yaw) then
        local restored=place(original,yaw)
        if not restored then log("MAP native collision adjusted bot fallback") end
    end
    current():ForceNetUpdate()
    current()
    return placed
end
-- The bot rule runtime deliberately requires the cover to have closed. Carry
-- only the exact new tokens and recipes to that boundary, never a native object.
function M.finishMapBotEdits()
    local edits=entry.mapBotEdits
    if not edits or entry.visualPending or entry.stage~="active" or entry.role~="host" or assignedTravel then return end
    entry.mapBotEdits=nil
    local session=entry
    for _,token in ipairs(edits.tokens) do
        local settings=session.botRuleSettings[token]
        local ok,why=pcall(function() M.ensureBotRules():configure(botRuleSpec(token,settings)) end)
        if entry~=session or assignedTravel or entry.stage~="active" then return end
        if not ok then
            entry.botRuleErrors=entry.botRuleErrors or {}
            entry.botRuleErrors[token]="Review bot sequences after changing maps."
            entry.mapNotice=entry.botRuleErrors[token]
            log("MAP bot_recipe_unavailable token="..token.." reason="..tostring(why))
        end
    end
    if edits.blocked then entry.mapNotice="Bot position blocked on this map. Reposition in Bots." end
    if entry.mapNotice then entry.mapNoticeUntil=os.time()+12 end
    entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1
    log("MAP bot_edits_rebound="..#edits.tokens.." blocked="..tostring(edits.blocked==true))
end
restoreMapBots = function(world, pc, gm, gs)
    local selected = entry.mapSelection
    assert(selected and selected.playerRestored and gs.CurrentMatchPhase == 5
        and os.time() < selected.deadline, "Practice enemy restoration lost its ready arena")
    if #selected.bots == 0 then return restoreMapOvertime(gs,selected) end
    if not selected.botsRequested then
        local controllers, pawns = currentMapBotActors(world, pc)
        local existing = snapshotMapBots(world, pc, gs)
        assert(#controllers == 0 and #pawns == 0 and existing and #existing == 0,
            "Unexpected Practice enemy survived arena travel")
        local starts = configureTeamRespawns(world, gm, gs)
        local assets = {}
        for index, bot in ipairs(selected.bots) do
            local character, skin, behavior = loadAsset(bot.character), loadAsset(bot.skin), loadAsset(bot.behavior)
            assert(character:IsA(StaticFindObject("/Script/Prometheus.PMCharacterData"))
                and skin:IsA(StaticFindObject("/Script/Prometheus.PMSkinData"))
                and behavior:IsA(StaticFindObject("/Script/AIModule.BehaviorTree")), "Saved Practice enemy assets unavailable")
            assets[index] = {character, skin, behavior}
        end
        selected.botsRequested = true -- Never duplicate partially completed native spawns.
        local restoredOwners={}
        for index, bot in ipairs(selected.bots) do
            local saved = assets[index]
            -- The native Practice menu creates its dummy with respawn enabled.
            pc:PracticeModeSpawnBot_Server(saved[1], saved[2], saved[3],
                starts[bot.team]:K2_GetActorLocation(), bot.team, true)
            -- The native RPC creates its AI controller/PlayerState before
            -- ConfirmChosenCharacter can defer class loading. Capture that
            -- exact owner now: identical-looking bots can have different levels.
            local created
            for rosterIndex=1,gs.PlayerArray:GetArrayNum() do
                local ps=unwrap(gs.PlayerArray[rosterIndex])
                if currentMapActor(ps,world) and ps:IsABot() and not restoredOwners[ps:GetAddress()] then
                    local owner=ps:GetOwner()
                    assert(not created and ps:HasAuthority() and not ps:IsLocalPlayer()
                        and currentMapActor(owner,world) and owner:HasAuthority()
                        and owner:IsA(StaticFindObject("/Script/Prometheus.PMAIController"))
                        and valid(owner.PlayerState) and owner.PlayerState:GetAddress()==ps:GetAddress(),
                        "Native bot spawn did not return one new authoritative owner")
                    created={playerState=ps:GetAddress(),playerStateName=path(ps),controller=owner:GetAddress(),controllerName=path(owner)}
                end
            end
            assert(created,"Native bot spawn has no new PlayerState")
            bot.restoredOwner=created
            restoredOwners[created.playerState]=true
        end
        log("MAP enemies_requested=" .. #selected.bots)
        return false
    end
    local current = snapshotMapBots(world, pc, gs)
    if not current or #current < #selected.bots then return false end
    assert(#current == #selected.bots, "Unexpected Practice enemy count after arena travel")
    local used,byState = {},{}
    for _, bot in ipairs(current) do
        local match
        for index, saved in ipairs(selected.bots) do
            local owner=saved.restoredOwner
            if not used[index] and owner and owner.playerState==bot.playerState and owner.controller==bot.controller
                and sameMapBot(bot, saved) then match=index break end
        end
        assert(match, "Native Practice enemy returned with different selections")
        used[match] = true
        local saved,ps=selected.bots[match]
        byState[bot.playerState]=saved
        for rosterIndex=1,gs.PlayerArray:GetArrayNum() do
            local candidate=unwrap(gs.PlayerArray[rosterIndex])
            if currentMapActor(candidate,world) and candidate:GetAddress()==bot.playerState then ps=candidate break end
        end
        local owner=valid(ps) and ps:GetOwner() or nil
        assert(valid(ps) and path(ps)==saved.restoredOwner.playerStateName and valid(owner)
            and path(owner)==saved.restoredOwner.controllerName,"Restored bot owner identity changed")
        if not saved.levelRequested then
            saved.levelRequested=true
            local adapter=M.ensureControls()
            adapter:restoreProgression(ps,saved.rawProgression)
            if saved.layout and saved.layout.awakenings then
                adapter:restoreBotAwakenings(ps,saved.layout.awakenings)
            end
        end
        assert(mapCharacterProgression(ps)==saved.rawProgression,"Saved bot progression changed during map restoration")
        assert(sameAwakeningPaths(equippedAwakeningPaths(ps),saved.trainingPaths),
            "Bot awakenings changed during map restoration")
        if not saved.placementRequested then
            saved.placementRequested=true
            saved.placed=restoreBotPose(world,selected,saved,ps,bot.pawn)
            log("MAP bot_placement index="..match.." x="..saved.point.x.." y="..saved.point.y
                .." yaw="..saved.yaw.." restored="..tostring(saved.placed))
        end
        assert(saved.placed~=nil,"Restored bot placement did not finish")
    end
    if not selected.editsStaged then
        local adapter=M.ensureControls()
        local edits={tokens={}}
        for _,row in ipairs(adapter:snapshot().roster) do
            if row.isBot then
                local _,_,_,_,ps,owner=adapter:resolveTarget(row.token)
                local saved=assert(byState[ps:GetAddress()],"Restored bot selection changed")
                assert(path(ps)==saved.restoredOwner.playerStateName and path(owner)==saved.restoredOwner.controllerName,
                    "Restored bot identity changed")
                byState[ps:GetAddress()]=nil
                if not saved.placed then edits.blocked=true end
                if saved.layout and saved.layout.name then
                    entry.botNames=entry.botNames or {};entry.botNames[row.token]=saved.layout.name
                end
                if saved.layout and saved.layout.settings then
                    entry.botRuleSettings=entry.botRuleSettings or {}
                    entry.botRuleSettings[row.token]=saved.layout.settings
                    edits.tokens[#edits.tokens+1]=row.token
                end
            end
        end
        assert(not next(byState),"Restored bot roster changed")
        selected.editsStaged=true
        entry.mapBotEdits=edits
    end
    log("MAP enemies_restored=" .. #current)
    return restoreMapOvertime(gs,selected)
end

progressLoadingPresentation = function()
    if not entry or not entry.visualPending or assignedTravel or state.stage == "stopped" then return end
    assert(os.time() < entry.deadline, "Practice presentation did not become ready under the loading cover")
    if entry.stage ~= "active" then return end
    local world, pc, gm, gs = admitted()
    if entry.visualFinishing then
        local cover = snapshotLoadingCover(world)
        assert(not cover.error, "Native loading exit state unavailable: " .. tostring(cover.error))
        if cover.display == 0 or cover.display == -1 then
            restoreLoadingHold("Native exit finished")
            entry.visualPending, entry.visualFinishing, entry.visualWait = false, nil, nil
            -- Fast input dispatch can precede the next maintenance tick. Do
            -- not expose Start with a half-restored formation in that gap.
            if entry.mapBotEdits then M.finishMapBotEdits() end
            if savedSetup.resumeAfterChange then M.finishSetupChange() end
            log("LOADING native exit finished; Practice controls ready")
        end
        return
    end
    if not readyPawn(pc) or not arenaReady(world, gs, pc.PlayerState.AssignedTeam) then return end
    if not repairOniCoreCollision(world, pc, gm, gs) then return end
    if not loadingCoverShown(world) then return end
    if practiceUI then
        local ready, reason = practiceUI.isPresentationReady(world, pc, pc.PlayerState, state.revision)
        if not ready then
            if entry.visualWait ~= reason then log("LOADING presentation waiting=" .. tostring(reason)) end
            entry.visualWait = reason
            return
        end
        if entry.role == "host" and #party.members == 1 and entry.hudReadyPawn ~= path(pc.Pawn) then return end
    end
    -- Request a finite residency window only for this arena's live actors.
    -- PrestreamTextures is asynchronous; this is not a full-mip completion test.
    -- The native manager renders its own additional hold before fading out.
    local camera = pc.PlayerCameraManager
    assert(valid(camera), "Practice camera unavailable for texture prefetch")
    pc:ClientAddTextureStreamingLoc(camera:GetCameraLocation(), 5.0, false)
    local prefetched = 0
    for _, actor in ipairs(FindAllOf("Actor") or {}) do
        if goalActorInWorld(actor, world) then
            actor:PrestreamTextures(5.0, true, 0)
            prefetched = prefetched + 1
        end
    end
    prepareLoadingHold(world)
    local cover = snapshotLoadingCover(world)
    log("LOADING presentation ready prefetched_actors=" .. prefetched
        .. " native_hold_seconds=" .. tostring(cover.holdSeconds))
    releaseLoadingCover("Practice arena, player and HUD ready")
    entry.visualFinishing, entry.visualWait = true, nil
end

end -- map restoration

local function applyTeam(targetPC, desiredTeam)
    local world, pc, gm, gs, ps, pawn = configurationContext(targetPC)
    local oldTeam = ps.AssignedTeam
    assert(oldTeam == 1 or oldTeam == 2, "Only native playable teams may be switched")
    local starts = configureTeamRespawns(world, gm, gs)
    local newTeam = desiredTeam or (oldTeam == 1 and 2 or 1)
    assert(newTeam==1 or newTeam==2,"Only native playable teams may be selected")
    if newTeam==oldTeam then return end
    local destination = starts[newTeam]:K2_GetActorLocation()
    local rotation = starts[newTeam]:K2_GetActorRotation()
    entry.configurationFailed = true -- No retry after a partially completed mutation.
    -- Shipping debug RPC validation rejects. Its lower native operation notifies
    -- team relationships then respawns this pawn. The private baseline fallback
    -- is not written; this experiment keeps AssignedTeam nonzero (TeamOne/Two).
    -- See docs/learnings/party-practice-shipping-code-boundaries.md.
    ps.AssignedTeam = newTeam
    ps:OnRep_AssignedTeam(oldTeam)
    assert(ps.AssignedTeam == newTeam and readyControlledPawn(pc)
        and pc.Pawn:GetAddress() == pawn:GetAddress(), "Team notification changed player readiness")
    ps:ForceNetUpdate()
    pawn:Respawn_Multicast(false)
    assert(ps.AssignedTeam == newTeam and readyControlledPawn(pc)
        and pc.Pawn:GetAddress() == pawn:GetAddress(), "Team or pawn changed during native respawn")
    -- False-respawn resets natively but may reuse the old unreflected StartSpot.
    -- Its placement and K2_TeleportTo both dispatch the actor's native teleport
    -- implementation. Use the authored team marker with collision checks here;
    -- no raw StartSpot write, global spawn override or death-respawn semantics.
    assert(pawn:K2_TeleportTo(destination, rotation) == true, "Native team spawn teleport was rejected")
    pawn:ForceNetUpdate()
    entry.configurationFailed, entry.testTeam = false, newTeam
    if pc:IsLocalController() then refreshCamera(world, pc, gs) end
    log("TEAM old=" .. oldTeam .. " new=" .. newTeam
        .. " native_notifications=true native_respawn=true authored_team_teleport=true"
        .. " marker=" .. destination.X .. "," .. destination.Y .. "," .. destination.Z)
    -- A local respawn can replace the nameplate without changing the pawn.
    -- Keep the detailed diagnostics, including actor inventories, on F6.
    if pc:IsLocalController() and parity then parity.requestRefresh() end
end
function M.swapTeam(revision,expectedTeam)
    if revision~=nil then
        assert(revision==state.revision and not assignedTravel,"Practice team request belongs to an old session")
    end
    M.requireSetupReleased()
    local _,pc=localSelectionContext()
    if revision~=nil then
        assert((expectedTeam==1 or expectedTeam==2) and expectedTeam==pc.PlayerState.AssignedTeam,
            "Practice team changed")
    end
    if entry.role=="guest" then
        assert(network and network.ready(),"Multiplayer configuration helper unavailable")
        return network.request(2,tostring(pc.PlayerState.AssignedTeam==1 and 2 or 1),false)
    end
    return applyTeam()
end
-- Native training removal/reinitialization owns the entire explicitly selected list.
equippedAwakeningPaths = function(ps)
    local result, seen = {}, {}
    local count = ps.EquippedTrainings:GetArrayNum()
    assert(count <= 128, "Unexpected native training count; no configuration change made")
    for i = 1, count do
        local asset = unwrap(ps.EquippedTrainings[i])
        assert(valid(asset) and asset:IsA(StaticFindObject("/Script/Prometheus.PMTrainingData")),
            "Equipped list contains an invalid training asset")
        local assetPath = assert(path(asset), "Equipped training path unavailable")
        assert(not seen[assetPath], "Native training baseline contains duplicates")
        seen[assetPath], result[#result + 1] = true, assetPath
    end
    return result, seen
end
sameAwakeningPaths = function(a, b)
    if #a ~= #b then return false end
    for i, value in ipairs(a) do if value ~= b[i] then return false end end
    return true
end
local function awakeningMetrics(ps)
    assert(valid(ps.AttributeSet) and valid(ps.BuffManagerComponent), "Native training owners unavailable")
    local size = field(ps.AttributeSet.Size, "CurrentValue")
    local haste = field(ps.AttributeSet.AbilityHaste, "CurrentValue")
    assert(type(size) == "number" and type(haste) == "number", "Native training attribute read failed")
    local metrics = {size=size, haste=haste, active=ps.BuffManagerComponent.ActiveTrainings:GetArrayNum(),
        classes={}, classPaths={}, primary="unavailable"}
    for i = 1, metrics.active do
        local training = unwrap(ps.BuffManagerComponent.ActiveTrainings[i])
        assert(valid(training) and valid(training:GetOuter())
            and training:GetOuter():GetAddress() == ps.BuffManagerComponent:GetAddress(),
            "Active training has an unexpected native owner")
        metrics.classes[#metrics.classes + 1] = class(training)
        metrics.classPaths[#metrics.classPaths + 1] = path(training:GetClass())
    end
    for i = 1, ps.AbilityChargesInfos:GetArrayNum() do
        local info = unwrap(ps.AbilityChargesInfos[i])
        -- Rapid Fire's authored getter checks EAbilitySlot::Ability3 (3).
        if field(info, "Slot") == 3 then
            metrics.primary = "original:" .. tostring(field(info, "OriginalRechargeTime"))
                .. ",modified:" .. tostring(field(info, "ModifiedRechargeTime"))
                .. ",remaining:" .. tostring(field(info, "CurrentRechargeTime"))
            break
        end
    end
    return metrics
end
function M.awakeningSnapshot(trigger, targetPC)
    local _, localPC = admitted()
    local pc=targetPC or localPC
    if not valid(pc.PlayerState) then return end
    local paths = equippedAwakeningPaths(pc.PlayerState)
    local metrics = awakeningMetrics(pc.PlayerState)
    log("AWAKENING snapshot=" .. (trigger or "F6") .. " preset="
        .. tostring(playerConfiguration(pc).awakenings and playerConfiguration(pc).awakenings.index or "untouched")
        .. " equipped=" .. #paths .. " active=" .. metrics.active
        .. " size=" .. metrics.size .. " haste=" .. metrics.haste
        .. " primary=" .. metrics.primary .. " classes=" .. table.concat(metrics.classes, ",")
        .. " assets=" .. table.concat(paths, ","))
end
local function applyAwakeningPreset(index, desiredId, desiredEquipped, revision, targetPC)
    if desiredId and not targetPC then checkUIRevision(revision) end
    local world, pc, _, _, ps = configurationContext(targetPC)
    local config=playerConfiguration(pc)
    local current = equippedAwakeningPaths(ps)
    local before = awakeningMetrics(ps)
    local saved = config.awakenings
    if not saved then
        saved = {ps=ps:GetAddress(), baseline=current, expected=current, index=0}
    end
    assert(saved.ps == ps:GetAddress() and sameAwakeningPaths(current, saved.expected),
        "Training state changed outside this test; reenter before another edit")
    assert(before.active == #current, "Native training list and live instances differ before edit")
    local wanted, wantedSet = {}, {}
    local source = desiredId and current or saved.baseline
    local desiredPath
    if desiredId then
        assert(type(desiredEquipped) == "boolean", "Awakening request requires an explicit equipped value")
        local setup = loadAsset("/Game/Prometheus/DataAssets/SharedGameData/TrainingsSetup.TrainingsSetup")
        local asset, row, err = require("practice_catalog").resolveAwakening(desiredId, setup,entry.contentRotation)
        assert(asset, err)
        desiredPath = row.asset_path
    end
    for _, assetPath in ipairs(source) do
        if assetPath ~= desiredPath or desiredEquipped then
        wanted[#wanted + 1], wantedSet[assetPath] = assetPath, true
        end
    end
    if desiredPath and desiredEquipped and not wantedSet[desiredPath] then
        wanted[#wanted + 1], wantedSet[desiredPath] = desiredPath, true
    end
    assert(desiredId or index == 0, "Only explicit awakening selection or baseline restore is supported")
    -- Resolve everything before touching the live list. UObject pointer array
    -- Empty/index writes use the verified 265115c0 TArray wrapper directly;
    -- no soft-class or UFunction array-parameter marshaling is involved.
    local assets = {}
    for i, assetPath in ipairs(wanted) do
        assets[i] = loadAsset(assetPath)
        assert(assets[i]:IsA(StaticFindObject("/Script/Prometheus.PMTrainingData")), "Training asset type differs")
    end
    if sameAwakeningPaths(current, wanted) then
        saved.index, config.awakenings = index, saved
        log("AWAKENING preset unchanged; native rebuild skipped")
        M.awakeningSnapshot("unchanged",pc)
        return
    end
    -- Native OnRemoved leaves three exact authored handles behind. Complete
    -- their owned retirement before changing the selected data/native list.
    local retired, retirement = pcall(function() return M.ensureControls():retireTrainingEffects(ps) end)
    if not retired then entry.configurationFailed=true error(retirement,0) end
    config.awakenings, entry.configurationFailed = saved, true
    local list = ps.EquippedTrainings
    list:Empty()
    for i, asset in ipairs(assets) do list[i] = asset end
    assert(sameAwakeningPaths(equippedAwakeningPaths(ps), wanted), "Native equipped training write readback failed")
    -- This is the native remove/recreate/initialize path used by the shipping
    -- debug implementation. The reflected debug RPC itself is disabled.
    ps:OnRep_EquippedTrainings()
    ps:ForceNetUpdate()
    local after = awakeningMetrics(ps)
    assert(after.active == #wanted, "Native training rebuild did not create the expected instance count")
    -- Compare every created training against its authored class, including
    -- stateful awakenings. Never construct training objects outside the manager.
    local expectedClasses = {}
    for _, assetPath in ipairs(wanted) do
        local id = assetPath:match("%.(TD_[A-Za-z0-9_]+)$")
        local row = id and require("game_content_catalog").resolveAwakening(id,entry.contentRotation)
        if row and row.class_path then
            expectedClasses[row.class_path] = (expectedClasses[row.class_path] or 0) + 1
        end
    end
    for classPath, expected in pairs(expectedClasses) do
        local found = 0
        for _, activePath in ipairs(after.classPaths) do if activePath == classPath then found = found + 1 end end
        assert(found == expected, "Native awakening class readback differs: " .. classPath)
    end
    assert(sameAwakeningPaths(equippedAwakeningPaths(ps), wanted), "Native rebuild changed the requested training list")
    saved.expected, saved.index, entry.configurationFailed = wanted, index, false
    local label = desiredId and (desiredId .. " equipped=" .. tostring(desiredEquipped))
        or "baseline"
    log("AWAKENING applied=" .. label .. " size_before=" .. before.size .. " size_after=" .. after.size
        .. " primary_before=" .. before.primary .. " primary_after=" .. after.primary
        .. " all_training_instances_rebuilt=true")
    -- This native display reads EquippedTrainings on explicit refresh. Keep
    -- already-bound native widgets; creating a new selector belongs after C1.
    local refreshed = 0
    for _, widget in ipairs(FindAllOf("WBP_PlayerIngameInventory_C") or {}) do
        if valid(widget) and valid(widget:GetWorld()) and widget:GetWorld():GetAddress() == world:GetAddress()
            and valid(widget:GetOwningPlayer()) and widget:GetOwningPlayer():GetAddress() == pc:GetAddress()
            and valid(widget.OwningPlayerState) and widget.OwningPlayerState:GetAddress() == ps:GetAddress() then
            local ok, err = pcall(function() widget:RefreshInventory() end)
            if ok then refreshed = refreshed + 1 else log("AWAKENING native inventory refresh failed: " .. tostring(err)) end
        end
    end
    log("AWAKENING native_inventory_refreshed=" .. refreshed)
    M.awakeningSnapshot("after-change",pc)
end
function M.chooseAwakening(id, equipped, revision)
    M.requireSetupReleased()
    checkUIRevision(revision)
    localSelectionContext()
    if entry.role=="guest" then
        assert(network,"Multiplayer configuration helper unavailable")
        return network.request(3,id,equipped)
    end
    applyAwakeningPreset(nil, id, equipped, revision)
end
function M.restoreAwakenings()
    M.requireSetupReleased()
    localSelectionContext()
    if entry.role=="guest" then return assert(network,"Multiplayer configuration helper unavailable").request(5,"",false) end
    applyAwakeningPreset(0)
end
local coreReflectionTrace, coreReflectionHooks = nil, {}
local function coreTraceContext()
    if not entry or entry.stage ~= "active" or entry.role ~= "host" or not party
        or #party.members ~= 1 or presentationPeers ~= 0 then return end
    local world, pc = context()
    if not valid(world) or not valid(pc) or not pc:HasAuthority() or not valid(world.NetDriver)
        or valid(world.NetDriver.ServerConnection) or world.NetDriver.ClientConnections:GetArrayNum() ~= 0 then return end
    local gs = H.GetGameplayStatics():GetGameState(world)
    local core = valid(gs) and gs.CurrentRock or nil
    if not valid(gs) or gs.CurrentMatchPhase ~= 5 or not valid(core) or not core:HasAuthority()
        or not valid(core:GetWorld()) or core:GetWorld():GetAddress() ~= world:GetAddress() then return end
    return world, core
end
local function observeCoreReflection(stage, self, other, hit, normal)
    if not coreReflectionTrace then return end
    local ok, problem = pcall(function()
        local trace = coreReflectionTrace
        if os.time() >= trace.untilTime or trace.records >= 24 then coreReflectionTrace = nil return end
        local world, core = coreTraceContext()
        if not world or state.revision ~= trace.revision or world:GetAddress() ~= trace.world
            or core:GetAddress() ~= trace.core then return end
        local caller, actor = unwrap(self), unwrap(other)
        local reflectedCore = stage == "should_reflect_pre" and actor or caller
        local wall = stage == "should_reflect_pre" and caller or actor
        if not valid(reflectedCore) or reflectedCore:GetAddress() ~= trace.core then return end
        if valid(wall) and (not valid(wall:GetWorld()) or wall:GetWorld():GetAddress() ~= trace.world) then return end
        local hitNormal = normal and unwrap(normal) or field(unwrap(hit), "ImpactNormal")
        local function vector(v) return v and string.format("%.3f,%.3f,%.3f", v.X, v.Y, v.Z) or "none" end
        trace.records = trace.records + 1
        log("CORE_REFLECTION stage=" .. stage .. " record=" .. trace.records
            .. " position=" .. vector(core:K2_GetActorLocation()) .. " velocity=" .. vector(core:GetVelocity())
            .. " previous=" .. vector(core.PreviousVelocity) .. " last_redirect=" .. vector(core.LastRedirectKnockBack)
            .. " normal=" .. vector(hitNormal) .. " reflect_actor=" .. class(wall))
    end)
    if not ok then
        coreReflectionTrace = nil
        pcall(log, "CORE_REFLECTION retired: " .. tostring(problem))
    end
end
local function armCoreReflectionTrace()
    coreReflectionTrace = nil
    local ok, problem = pcall(function()
        local world, core = coreTraceContext()
        if not world then return end
        -- Native hook's first callback is PRE; Blueprint hook's first callback is POST.
        local callbacks = {
            {"/Script/Prometheus.PMReflectWall:ShouldReflect", function(self, other, hit)
                observeCoreReflection("should_reflect_pre", self, other, hit)
            end},
            {"/Game/Prometheus/Blueprints/Core/Rock_Base.Rock_Base_C:OnReflected", function(self, actor, location, normal)
                observeCoreReflection("reflected_post", self, actor, nil, normal)
            end},
        }
        for _, hook in ipairs(callbacks) do
            if not coreReflectionHooks[hook[1]] and valid(StaticFindObject(hook[1])) then
                RegisterHook(hook[1], hook[2])
                coreReflectionHooks[hook[1]] = true
            end
        end
        coreReflectionTrace = {world=world:GetAddress(), core=core:GetAddress(), revision=state.revision,
            untilTime=os.time()+20, records=0}
        log("CORE_REFLECTION armed seconds=20 records=24 wall_pre=" .. tostring(coreReflectionHooks[callbacks[1][1]] == true)
            .. " core_post=" .. tostring(coreReflectionHooks[callbacks[2][1]] == true))
    end)
    if not ok then coreReflectionTrace = nil pcall(log, "CORE_REFLECTION unavailable: " .. tostring(problem)) end
end
local function snapshotCoreMotion(world, pc, gs, explicitF6)
    -- F6 diagnostics only: read the admitted host's current objects, never
    -- retain wrappers, load assets, change collisions, or touch gameplay tags.
    if not entry or entry.stage ~= "active" or entry.role ~= "host" or not valid(gs)
        or gs.CurrentMatchPhase ~= 5 or not valid(pc) or not pc:HasAuthority() then return end
    local core = gs.CurrentRock
    if not valid(core) then log("CORE_MOTION core=none") return end
    assert(valid(core:GetWorld()) and core:GetWorld():GetAddress() == world:GetAddress()
        and core:HasAuthority(), "Core motion snapshot world/authority changed")
    local function read(fn)
        local ok, result = pcall(fn)
        return ok and tostring(result) or ("error:" .. tostring(result):gsub("[\r\n]", " "):sub(1, 180))
    end
    local function vector(v) return string.format("%.3f,%.3f,%.3f", v.X, v.Y, v.Z) end
    log("CORE_MOTION core=" .. tostring(path(core))
        .. " position=" .. read(function() return vector(core:K2_GetActorLocation()) end)
        .. " velocity=" .. read(function() return vector(core:GetVelocity()) end)
        .. " previous=" .. read(function() return vector(core.PreviousVelocity) end)
        .. " last_redirect=" .. read(function() return vector(core.LastRedirectKnockBack) end)
        .. " modifier_count=" .. read(function() return #core.ExternalMovementModifiers end)
        .. " modifier_multiplier=" .. read(function() return core.ExternalMovementModifiersMultiplier end)
        .. " max_reflect_angle=" .. read(function() return core.MaximumReflectAngle end)
        .. " frictionless=" .. read(function()
            local abilitySystem = core.AbilitySystemComponent
            assert(valid(abilitySystem), "Core ability system unavailable")
            return abilitySystem:GetGameplayTagCount({TagName=H.FindOrAddFName("Status.Frictionless")})
        end))
    local movement = core.CharacterMovement
    if valid(movement) then
        log("CORE_MOVEMENT class=" .. class(movement)
            .. " velocity=" .. read(function() return vector(movement.Velocity) end)
            .. " mode=" .. read(function() return movement.MovementMode end)
            .. " custom_mode=" .. read(function() return movement.CustomMovementMode end)
            .. " ground_friction=" .. read(function() return movement.GroundFriction end)
            .. " braking=" .. read(function() return movement.BrakingDecelerationWalking end)
            .. " walk_off_ledges=" .. read(function() return movement.bCanWalkOffLedges end)
            .. " plane_constrained=" .. read(function() return movement.bConstrainToPlane end)
            .. " plane_normal=" .. read(function() return vector(movement.PlaneConstraintNormal) end)
            .. " floor_component=" .. read(function()
                return path(movement.CurrentFloor.HitResult.Component:Get()) or "none"
            end))
    end
    for _, name in ipairs({"CapsuleComponent", "ScoreCollisionCapsule"}) do
        local capsule = core[name]
        if valid(capsule) then
            log("CORE_CAPSULE component=" .. name
                .. " profile=" .. read(function() return text(capsule:GetCollisionProfileName()) end)
                .. " enabled=" .. read(function() return capsule:GetCollisionEnabled() end)
                .. " radius=" .. read(function() return capsule:GetScaledCapsuleRadius() end)
                .. " half_height=" .. read(function() return capsule:GetScaledCapsuleHalfHeight() end)
                .. " responses_0_to_31=" .. read(function()
                    local responses = {}
                    for channel = 0, 31 do responses[#responses + 1] = tostring(capsule:GetCollisionResponseToChannel(channel)) end
                    return table.concat(responses, ",")
                end))
        end
    end
    if not explicitF6 or world:GetFName():ToString() ~= "GameMapOniVillage" then return end
    local capsule, position, hit = core.CapsuleComponent, core:K2_GetActorLocation(), {}
    assert(valid(capsule), "Core sweep capsule unavailable")
    local direction = position.X < 0 and -1 or 1
    local start = {X=position.X-100*direction, Y=position.Y, Z=position.Z}
    local finish = {X=position.X+180*direction, Y=position.Y, Z=position.Z}
    local clear = {R=0,G=0,B=0,A=0}
    local blocked = H.GetKismetSystemLibrary():CapsuleTraceSingleByProfile(core, start, finish,
        capsule:GetScaledCapsuleRadius(), capsule:GetScaledCapsuleHalfHeight(),
        capsule:GetCollisionProfileName(), false, {}, 0, hit, true, clear, clear, 0)
    log("CORE_SWEEP blocked=" .. tostring(blocked) .. " start=" .. vector(start) .. " finish=" .. vector(finish))
    if blocked then
        local component = hit.Component:Get()
        assert(valid(component), "Core sweep hit component unavailable")
        local owner = component:GetOwner()
        log("CORE_SWEEP_HIT owner_class=" .. class(owner) .. " owner=" .. tostring(path(owner))
            .. " component=" .. tostring(path(component))
            .. " profile=" .. read(function() return text(component:GetCollisionProfileName()) end)
            .. " object_type=" .. read(function() return component:GetCollisionObjectType() end)
            .. " core_response=" .. read(function() return component:GetCollisionResponseToChannel(capsule:GetCollisionObjectType()) end)
            .. " impact=" .. read(function() return vector(hit.ImpactPoint) end)
            .. " normal=" .. read(function() return vector(hit.ImpactNormal) end)
            .. " distance=" .. read(function() return hit.Distance end))
    end
    local boosts = {}
    for _, actor in ipairs(FindAllOf("Actor") or {}) do
        if valid(actor) and not actor:IsActorBeingDestroyed() and valid(actor:GetWorld())
            and actor:GetWorld():GetAddress() == world:GetAddress() then
            local actorClass = class(actor)
            if actorClass:find("Conveyer", 1, true) or actorClass:find("SpeedZone", 1, true) then
                boosts[#boosts + 1] = actor
                if #boosts == 16 then break end
            end
        end
    end
    log("CORE_BOOSTS filter=Conveyer_or_SpeedZone current_world_count=" .. #boosts .. " limit=16")
    for i, boost in ipairs(boosts) do
        log("CORE_BOOST slot=" .. i .. " class=" .. class(boost) .. " actor=" .. tostring(path(boost))
            .. " position=" .. read(function() return vector(boost:K2_GetActorLocation()) end)
            .. " overlaps_core=" .. read(function() return boost:IsOverlappingActor(core) end))
    end
end
local function snapshotAbilityGates(world, pc)
    -- F6 only. All fields below are reflected in the shipping GameplayAbility /
    -- GameplayAbilitySpec / PMCharacter schemas. GetGameplayTagCount is the
    -- read-only native count-map lookup, not an activation attempt.
    assert(valid(world) and valid(pc) and valid(pc.PlayerState) and valid(pc.Pawn),
        "Current local ability owner unavailable")
    local ps, pawn = pc.PlayerState, pc.Pawn
    assert(ps:IsLocalPlayer() and pawn:GetWorld():GetAddress() == world:GetAddress(),
        "Ability snapshot owner is not the current local player")
    local asc = ps.AbilitySystemComponent
    assert(valid(asc) and valid(asc.OwnerActor) and valid(asc.AvatarActor)
        and asc.OwnerActor:GetAddress() == ps:GetAddress()
        and asc.AvatarActor:GetAddress() == pawn:GetAddress(), "Ability system owner changed")
    local function read(label, fn)
        local ok, result = pcall(fn)
        if not ok then log("ABILITY_GATE " .. label .. " unavailable=" .. tostring(result)) end
    end
    local function arrayCount(values, limit)
        local count = values:GetArrayNum()
        assert(type(count) == "number" and count >= 0 and count <= limit,
            "Unexpected ability diagnostic array size")
        return count
    end
    local function tags(slot, ability, name)
        local values = ability[name].GameplayTags
        local count = arrayCount(values, 32)
        log("ABILITY_GATE slot=" .. slot .. " tags=" .. name .. " count=" .. count)
        for index = 1, count do
            local tag = unwrap(values[index])
            local tagName = text(tag.TagName)
            assert(#tagName <= 256, "Unexpected gameplay tag name size")
            log("ABILITY_GATE slot=" .. slot .. " tags=" .. name .. " tag=" .. tagName
                .. " owned_count=" .. tostring(asc:GetGameplayTagCount({TagName=tag.TagName})))
        end
    end
    read("system", function()
        log("ABILITY_GATE inhibited=" .. tostring(asc:GetUserAbilityActivationInhibited())
            .. " strike_cooldown_count=" .. tostring(asc:GetGameplayTagCount(
                {TagName=H.FindOrAddFName("CoolDown.Strike")})))
    end)
    read("cooldown_effects", function()
        local effects = asc.ActiveGameplayEffects.GameplayEffects_Internal
        local count = arrayCount(effects, 128)
        log("ABILITY_GATE active_effects=" .. count)
        for index = 1, count do
            read("effect_index=" .. index, function()
                local effect = unwrap(effects[index])
                local spec = effect.Spec
                local definition = path(spec.Def)
                if definition and definition:find("Cooldown", 1, true) then
                    log("ABILITY_GATE cooldown_effect=" .. definition
                        .. " duration=" .. tostring(spec.Duration)
                        .. " duration_locked=" .. tostring(spec.bDurationLocked)
                        .. " start_world=" .. tostring(effect.StartWorldTime)
                        .. " start_server=" .. tostring(effect.StartServerWorldTime)
                        .. " stack=" .. tostring(spec.StackCount))
                end
            end)
        end
    end)
    local granted = {}
    read("granted", function()
        local values, visited = pawn.GrantedAbilities, 0
        assert(#values <= 16, "Unexpected granted ability map size")
        values:ForEach(function(slot, handle)
            visited = visited + 1
            assert(visited <= 16, "Granted ability iteration limit exceeded")
            -- TMap callback values are RemoteUnrealParam wrappers; unwrap
            -- explicitly instead of using an and/or fallback for false values.
            slot, handle = slot:get(), handle:get()
            assert(type(slot) == "number" and slot >= 0 and slot <= 5,
                "Unexpected granted ability slot")
            local id = handle.Handle
            assert(type(id) == "number", "Invalid granted ability handle")
            granted[slot] = id
            log("ABILITY_GATE granted_slot=" .. slot .. " handle=" .. id)
        end)
    end)
    local specs, byHandle, inputs = asc.ActivatableAbilities.Items, {}, {}
    local specCount = arrayCount(specs, 1024)
    log("ABILITY_GATE specs=" .. specCount)
    for index = 1, specCount do
        read("spec_index=" .. index, function()
            local spec = unwrap(specs[index])
            byHandle[spec.Handle.Handle] = spec
            local input = spec.InputID
            if type(input) == "number" and input >= 0 and input <= 5 and input % 1 == 0
                and spec.PendingRemove ~= true and spec.RemoveAfterActivation ~= true then
                local summary = inputs[input] or {count=0, handles={}}
                summary.count = summary.count + 1
                if #summary.handles < 16 then summary.handles[#summary.handles + 1] = tostring(spec.Handle.Handle) end
                inputs[input] = summary
            end
        end)
    end
    for input = 0, 5 do
        local summary = inputs[input]
        if summary then
            log("ABILITY_GATE input_id=" .. input .. " spec_count=" .. summary.count
                .. " handles=" .. table.concat(summary.handles, ",") .. " handle_limit=16")
        end
    end
    for slot = 0, 5 do
        local handle = granted[slot]
        if handle ~= nil then
            read("slot=" .. slot, function()
                local spec = byHandle[handle]
                if not spec then
                    log("ABILITY_GATE slot=" .. slot .. " handle=" .. handle .. " spec_missing=true")
                    return
                end
                log("ABILITY_GATE slot=" .. slot .. " handle=" .. handle
                    .. " ability=" .. tostring(path(spec.Ability)) .. " input_id=" .. tostring(spec.InputID)
                    .. " active_count=" .. tostring(spec.ActiveCount)
                    .. " input_pressed=" .. tostring(spec.InputPressed)
                    .. " pending_remove=" .. tostring(spec.PendingRemove)
                    .. " remove_after_activation=" .. tostring(spec.RemoveAfterActivation))
                for _, name in ipairs({"NonReplicatedInstances", "ReplicatedInstances"}) do
                    read("slot=" .. slot .. " instances=" .. name, function()
                        local instances = spec[name]
                        local count = arrayCount(instances, 8)
                        log("ABILITY_GATE slot=" .. slot .. " instances=" .. name .. " count=" .. count)
                        for index = 1, count do
                            local instance = unwrap(instances[index])
                            if valid(instance) then
                                log("ABILITY_GATE slot=" .. slot .. " instance=" .. tostring(path(instance))
                                    .. " active=" .. tostring(instance.bIsActive)
                                    .. " ending=" .. tostring(instance.bIsAbilityEnding))
                            end
                        end
                    end)
                end
                if valid(spec.Ability) then
                    for _, name in ipairs({"ActivationBlockedTags", "ActivationRequiredTags", "ActivationOwnedTags"}) do
                        read("slot=" .. slot .. " tags=" .. name, function() tags(slot, spec.Ability, name) end)
                    end
                    read("slot=" .. slot .. " cooldown", function()
                        log("ABILITY_GATE slot=" .. slot
                            .. " cooldown_class=" .. tostring(path(spec.Ability.CooldownGameplayEffectClass)))
                    end)
                end
            end)
        end
    end
end
local function snapshotAbilityHud(world, pc)
    log("ABILITY_UI inspect=local_player")
    if not practiceUI or not valid(pc) or not valid(pc.PlayerState) then return end
    local ps = pc.PlayerState
    if not ps:IsLocalPlayer() then return end
    local enabledSlots, heldSlots = {}, {}
    local inputOk, inputError = pcall(function()
        -- Read the native controller separately from HUD availability. A preview
        -- can respond to a mouse press while a held/buffered cast cannot complete.
        log("ABILITY_INPUT mode=" .. text(pc.InputModeString)
            .. " pressed_slot=" .. tostring(pc.CurrentAbilityPressed)
            .. " buffered_slot=" .. tostring(pc.BufferedAbilityToActivate)
            .. " buffered_event=" .. tostring(pc.CurrentBufferedInputEvent)
            .. " overridden=" .. tostring(pc.bCurrentAbilityInputOverridden)
            .. " any_ability_down=" .. tostring(pc:IsAnyAbilityButtonDown())
            .. " hold_release=" .. tostring(pc:IsCurrentAbilityPressedAnActiveHoldAndRelease())
            .. " auto_strike=" .. tostring(pc:HasRequestedAutoStrike())
            .. " hold_to_strike=" .. tostring(pc:GetHoldToStrikeModeEnabled()))
        log("ABILITY_INPUT auto_requested_local=" .. tostring(pc.bHasRequestedAutoStrikeOnLocalPlayer)
            .. " auto_enabled_server=" .. tostring(pc.bHasAutoStrikeEnabledOnServer)
            .. " auto_paused_server=" .. tostring(pc.bHasAutoStrikePausedOnServer)
            .. " auto_events_bound=" .. tostring(pc.bAutoStrikeEventsBound))
        for _, keyName in ipairs({"LeftMouseButton", "RightMouseButton", "LeftShift"}) do
            log("ABILITY_INPUT key=" .. keyName
                .. " down=" .. tostring(pc:IsInputKeyDown({KeyName=H.FindOrAddFName(keyName)})))
        end
        for _, pair in ipairs({{"enabled", pc.AbilityInputEnabledStates, enabledSlots},
            {"held", pc.CurrentAbilityInputStates, heldSlots}}) do
            local mapOk, mapError = pcall(function()
                pair[2]:ForEach(function(slot, value)
                    -- ForEach supplies RemoteUnrealParam wrappers. Preserve false;
                    -- the generic unwrap's and/or fallback returns its wrapper.
                    slot, value = slot:get(), value:get()
                    if type(slot) == "number" and slot >= 0 and slot <= 5 and type(value) == "boolean" then
                        pair[3][slot] = value
                    else
                        log("ABILITY_INPUT map=" .. pair[1] .. " unexpected_slot=" .. tostring(slot)
                            .. " slot_type=" .. type(slot) .. " value=" .. tostring(value)
                            .. " value_type=" .. type(value))
                    end
                end)
            end)
            if not mapOk then log("ABILITY_INPUT map=" .. pair[1] .. " unavailable=" .. tostring(mapError)) end
        end
    end)
    -- An optional controller reading must not suppress the existing HUD snapshot.
    if not inputOk then log("ABILITY_INPUT snapshot unavailable: " .. tostring(inputError)) end
    log("ABILITY_UI inspect=source_arrays")
    local infos, charges = ps.AbilityLocalUIInfos, ps.AbilityChargesInfos
    local count, chargeCount = infos:GetArrayNum(), charges:GetArrayNum()
    assert(count >= 0 and count <= 32 and chargeCount >= 0 and chargeCount <= 32,
        "Unexpected native ability UI array size")
    log("ABILITY_UI inspect=native_hierarchy source_slots=" .. count .. " charge_slots=" .. chargeCount)
    local _, buttons = practiceUI.nativeHud(world, pc, ps)
    log("ABILITY_UI source_slots=" .. count .. " charge_slots=" .. chargeCount
        .. " current_buttons=" .. #buttons)
    for _, button in ipairs(buttons) do
        local index = button.ButtonId
        if type(index) == "number" and index >= 0 and index < count then
            local info = unwrap(infos[index + 1])
            log("ABILITY_UI slot=" .. index .. " source_active=" .. tostring(info.bActivationState)
                .. " remaining=" .. tostring(info.RemainingCooldown)
                .. " duration=" .. tostring(info.CooldownDuration)
                .. " widget_enabled=" .. tostring(button.IsEnabled)
                .. " widget_off_cooldown=" .. tostring(button.OffCooldown))
            local abilitySlot = button.AbilitySlot -- ButtonId is a HUD index, not EAbilitySlot.
            if type(abilitySlot) == "number" and abilitySlot >= 1 and abilitySlot <= 5 then
                -- Read the map directly: the shipping getter can dereference a
                -- missing key, and adds no information to this diagnostic.
                log("ABILITY_INPUT ui_index=" .. index .. " ability_slot=" .. abilitySlot
                    .. " input_enabled=" .. tostring(enabledSlots[abilitySlot])
                    .. " held=" .. tostring(heldSlots[abilitySlot]))
            else
                log("ABILITY_INPUT ui_index=" .. index .. " unexpected_ability_slot=" .. tostring(abilitySlot))
            end
        end
    end
end
function M.snapshot(armReflectionTrace)
    if armReflectionTrace and hotkeys and hotkeys.status then
        local input=hotkeys.status()
        if input and input.attachments then
            log(string.format("PERF trigger=F6 action=controls_attachment session_samples=%d first_ms=%.2f max_ms=%.2f",
                input.attachments,input.firstAttachMs,input.maxAttachMs))
        end
    end
    local metrics=armReflectionTrace and entry and entry.scenarioTiming
    if metrics and metrics.world==entry.world and metrics.revision==state.revision then
        for _,kind in ipairs({"edit","save","start","retry"})do
            local t=metrics[kind]
            if t then
                log(string.format("PERF trigger=F6 action=%s samples=%d failed=%d last_ms=%.2f max_ms=%.2f",
                    kind,t.count,t.failed,t.lastMs,t.maxMs))
            end
        end
    end
    if botRules then
        local rules=botRules:snapshot()
        log("BOT_RULE snapshot pending="..rules.pending.." dropped="..rules.dropped.." rules="..#rules.rules)
        for _,rule in ipairs(rules.rules)do
            local spec=rule.spec
            log("BOT_RULE target="..rule.bot_token.." action_slot="..spec.action_slot
                .." aim="..spec.target_kind.." trigger="..spec.trigger_kind
                .." trigger_slot="..tostring(spec.trigger_slot or "none").." delay="..spec.delay
                .." exit_lead="..tostring(spec.exit_lead or 0).." range_slot="..tostring(spec.range_slot or "none")
                .." state="..rule.state.." accepted="..tostring(rule.accepted).." attempts="..rule.attempts
                .." detail="..tostring(rule.detail or "none"))
        end
    end
    if savedSetup.runtime then
        local saved=savedSetup.runtime:snapshot()
        log("SCENARIO snapshot saved="..tostring(saved.saved).." ready_to_start="..tostring(saved.readyToStart)
            .." busy="..tostring(saved.busy).." attempts="..tostring(saved.retryCount).." status="..tostring(saved.status))
    end
    for name,service in pairs(arenaServices.active)do
        local fields={}
        for k,v in pairs(service:status())do
            if type(v)=="string"or type(v)=="number"or type(v)=="boolean"then fields[#fields+1]=k.."="..tostring(v)end
        end
        table.sort(fields);log("ARENA "..name.." "..table.concat(fields," "))
    end
    if coreSpawn then
        local fields={}
        for k,v in pairs(coreSpawn:status()) do fields[#fields+1]=k.."="..tostring(v) end
        table.sort(fields)
        log("CORE_SERVE "..table.concat(fields," "))
    end
    if entry and entry.assets then
        log("ASSETS snapshot ready=" .. tostring(entry.assets.ready == true)
            .. " count=" .. entry.assets.count .. " character=" .. entry.assets.character
            .. " preparation_seconds=" .. tostring(entry.assets.seconds or 0)
            .. " pending=" .. tostring(entry.pendingAssets ~= nil))
    end
    if abilitySlots then
        local slotStatus=abilitySlots.status()
        log("ABILITY_SLOT active="..tostring(slotStatus.active).." observed="..tostring(slotStatus.observed or 0)
            .." retired="..tostring(slotStatus.retired or 0).." pending="..tostring(slotStatus.pending or 0)
            .." teardown_observed="..tostring(slotStatus.teardownObserved or 0)
            .." teardown_retired="..tostring(slotStatus.teardownRetired or 0)
            .." expired="..tostring(slotStatus.expired or 0).." errors="..tostring(slotStatus.errors or 0))
    end
    if armReflectionTrace then armCoreReflectionTrace() end
    if parity then parity.snapshot(log) end
    if network then
        local ok, result = pcall(network.snapshot)
        if ok then
            log("CONTROL snapshot ready=" .. tostring(result.ready) .. " pending=" .. tostring(result.pending)
                .. " travel=" .. tostring(result.travel) .. " world=" .. tostring(result.world))
        else log("CONTROL snapshot unavailable: " .. tostring(result)) end
    end
    reportReadiness("F6", true)
    local transport = readStatus()
    if transport then
        pcall(function() log("TRANSPORT " .. formatTransport(transport)) end)
    else log("TRANSPORT current status unavailable or expired") end
    local world, pc = context()
    if not world then log("SNAPSHOT travelling") return end
    local cover = snapshotLoadingCover(world)
    log("LOADING snapshot active=" .. tostring(cover.active) .. " display=" .. tostring(cover.display)
        .. " owner=" .. tostring(cover.owner) .. " retained=" .. tostring(cover.retained)
        .. " hold_seconds=" .. tostring(cover.holdSeconds)
        .. " reason=" .. tostring(cover.debugReason) .. " error=" .. tostring(cover.error or "none"))
    local gs = H.GetGameplayStatics():GetGameState(world)
    log("SNAPSHOT map=" .. world:GetFName():ToString() .. " pc=" .. class(pc)
        .. " state=" .. state.stage .. " role=" .. tostring(entry and entry.role)
        .. " driver=" .. class(world.NetDriver) .. " members=" .. tostring(party and #party.members or 0)
        .. " players=" .. tostring(valid(gs) and gs.PlayerArray:GetArrayNum() or 0)
        .. " local_pawn=" .. class(valid(pc) and pc.Pawn or nil))
    if valid(gs) and class(gs) == "GameState_Tutorial_C" then
        log("GAME phase=" .. tostring(gs.CurrentMatchPhase) .. " core=" .. class(gs.CurrentRock))
        if entry and entry.role=="host" and entry.stage=="active" and entry.world==world:GetAddress() then
            local ok, result=pcall(function()
                local gm=H.GetGameplayStatics():GetGameMode(world)
                if class(gm)~="GameMode_Practice_C" then return "unavailable" end
                local receiver=gm:GetPMMedalsComponent()
                local owner=valid(receiver) and receiver:GetOwner() or nil
                return class(receiver).." owner_matches="..tostring(valid(owner) and owner:GetAddress()==gm:GetAddress())
            end)
            log("GOALS snapshot save_receiver="..(ok and result or "unavailable"))
        end
        local transition = entry and entry.mapSelection
        log("MAP snapshot current=" .. tostring(path(gs.CurrentTerrainData))
            .. " pending=" .. tostring(transition and transition.id or "none")
            .. " loaded=" .. tostring(terrainReady(world, gs.CurrentTerrainData)))
        for i = 1, gs.PlayerArray:GetArrayNum() do
            local ps = unwrap(gs.PlayerArray[i])
            if valid(ps) then
                local pawn = ps:GetPawn()
                local nativeId, profileId = text(ps.PMPlayerId), text(ps.GamePlayerInfo.PlayerId)
                local rosterMatch = false
                for _, id in ipairs(party and party.members or {}) do rosterMatch = rosterMatch or nativeId == id end
                log("PLAYER slot=" .. i .. " local=" .. tostring(ps:IsLocalPlayer()) .. " authority=" .. tostring(ps:HasAuthority())
                    .. " team=" .. tostring(ps.AssignedTeam) .. " pawn=" .. class(pawn)
                    .. " initialized=" .. tostring(valid(pawn) and pawn:IsFullyInitialized())
                    .. " native_id_matches_roster=" .. tostring(rosterMatch)
                    .. " profile_matches_local=" .. tostring(party and profileId == party.player))
            end
        end
    end
    if entry and entry.stage == "active" then
        if practiceUI then practiceUI.snapshot() end
        if queue and entry and entry.stage == "active" and not assignedTravel then
            local queueOK, queueError = pcall(function()
                local rows, observed = queue.catalog()
                log("QUEUE snapshot state=" .. tostring(observed.state) .. " mode=" .. tostring(observed.queue)
                    .. " can_control=" .. tostring(observed.can_control) .. " busy=" .. tostring(observed.busy)
                    .. " modes=" .. #rows)
                for _, row in ipairs(rows) do
                    log("QUEUE mode=" .. row.id .. " name=" .. row.name:gsub("[\r\n]", " ")
                        .. " locked=" .. tostring(row.locked) .. " selected=" .. tostring(row.equipped))
                end
            end)
            if not queueOK then log("QUEUE snapshot unavailable: " .. tostring(queueError)) end
        end
        local coreOk, coreError = pcall(snapshotCoreMotion, world, pc, gs, armReflectionTrace)
        if not coreOk then log("CORE_MOTION snapshot unavailable: " .. tostring(coreError)) end
        if armReflectionTrace then
            local gateOk, gateError = pcall(snapshotAbilityGates, world, pc)
            if not gateOk then log("ABILITY_GATE snapshot unavailable: " .. tostring(gateError)) end
        end
        local abilityOk, abilityError = pcall(snapshotAbilityHud, world, pc)
        if not abilityOk then log("ABILITY_UI snapshot unavailable: " .. tostring(abilityError)) end
        reportGoalState(world, "F6")
        M.cameraSnapshot()
        local awakeningOk, awakeningError = pcall(M.awakeningSnapshot, "F6")
        if not awakeningOk then log("AWAKENING snapshot unavailable: " .. tostring(awakeningError)) end
        if valid(pc.PlayerState) and valid(pc.Pawn) then
            local location = pc.Pawn:K2_GetActorLocation()
            log("CONFIG team=" .. tostring(pc.PlayerState.AssignedTeam)
                .. " requested_team=" .. tostring(entry.testTeam or "unchanged")
                .. " own_half=" .. tostring(pc.PlayerState:IsOnTheirTeamsSideOfTheArena())
                .. " position=" .. location.X .. "," .. location.Y .. "," .. location.Z)
        end
    end
end
local function networkContext()
    if not entry or not entry.world or entry.stage=="failed" or entry.stage=="returning" or assignedTravel then return end
    local world,pc=context()
    if not valid(world) or not valid(pc) or world:GetAddress()~=entry.world or pc:GetAddress()~=entry.pc then return end
    local currentWorld,currentPC=admitted()
    return {world=currentWorld,pc=currentPC,driver=currentWorld.NetDriver,role=entry.role,
        stage=entry.stage,members=#party.members,revision=state.revision}
end
local function prepareGuestMap(id,serial)
    local world,pc,_,gs=admitted()
    assert(entry.role=="guest" and entry.stage=="active" and not entry.mapSelection,
        "Guest map preparation lost the current Practice session")
    local _,found,problem=require("practice_catalog").resolveMap(id,
        loadAsset("/Game/Prometheus/DataAssets/GameFormatData/GFD_Normal.GFD_Normal"))
    assert(found,problem)
    local level=found.persistent_level
    assert(ARENAS[level] and level~="GameMapPractice","Host requested an unsupported arena")
    stopAssetPreparation()
    stopAbilitySlots()
    if parity then parity.stop("guest map change") end
    stopArenaServices()
    local selected={id=found.id,level=level,map=found.map_path,terrain=found.asset_path,
        oldWorld=world:GetAddress(),oldController=pc:GetAddress(),
        driver=world.NetDriver:GetAddress(),localPlayer=pc.Player:GetAddress(),
        members=#party.members,travelSerial=serial,deadline=os.time()+90}
    entry.mapSelection,entry.stage,entry.deadline=selected,"map_cover",selected.deadline
    entry.characterSelection=nil
    entry.visualPending,entry.visualFinishing=true,nil
    beginLoadingCover(world,"Preparing Practice arena")
    log("MAP guest_cover_requested="..level.." serial="..serial)
end
local function dispatchPlayerRequest(pc,kind,id,enabled)
    M.requireSetupReleased()
    configurationContext(pc)
    if kind==2 then
        assert(id=="1" or id=="2","Invalid requested team")
        applyTeam(pc,tonumber(id))
    elseif kind==3 then applyAwakeningPreset(nil,id,enabled,nil,pc)
    elseif kind==5 then applyAwakeningPreset(0,nil,nil,nil,pc)
    elseif kind==6 then
        assert(type(id)=="string" and id:match("^%d%d?%d?$") and tonumber(id)<=100 and enabled==false,"Invalid requested level")
        local r=M.ensureControls():setLevel("self",tonumber(id),pc)
        if r and r.changed and savedSetup.runtime then savedSetup.runtime:noteSetupEdit("level",nil,r.rawProgression,pc)end
    elseif kind==7 then assert(id=="" and enabled==false,"Invalid cooldown request");M.ensureControls():resetCooldowns(pc)
    elseif kind==8 then assert(id=="" and enabled==false,"Invalid energy request");M.ensureControls():fillEnergy(pc)
    else error("Unsupported Practice configuration request") end
end
local function prepareQueueHandoff()
    -- Latch before teardown; stale reset/map/return callbacks cannot race the
    -- native HomeHub's per-player acceptance and assigned-server travel.
    assignedTravel = true
    if not entry then
        -- A Home request may still be waiting for Steam before local travel.
        -- There is no admitted connection to preserve in that case.
        if state.stage ~= "stopped" then disarm("native match superseded pending Practice entry") end
        return
    end
    if entry.handoffPrepared then return end
    entry.handoffBootstrapPending = entry.travelIssued and not entry.arrived
        or entry.mapSelection ~= nil and (entry.stage ~= "map_cover" or entry.role == "guest")
    entry.handoffPrepared, entry.stage = true, "handoff"
    stopAssetPreparation()
    entry.characterSelection, entry.menuExitRequested = nil, false
    -- Keep mapSelection as a receipt only. An already-issued seamless travel
    -- can visit a transient world and reach its destination after this latch.
    if queue then queue.stop("native match found",true) end
    if network then network.stop() end
    stopAbilitySlots()
    if parity then pcall(parity.stop, "native match found") end
    pcall(stopMovement)
    pcall(releaseLoadingCover, "native match found")
    pcall(restoreLoadingHold, "native match found")
    local world = context()
    if world then restoreHandoffSelections(world, entry.nativeJoinObserved == true) end
    log("QUEUE native handoff prepared; transport retained until native assignment travel")
end
local function pendingHandoffPracticeTravel(world, pc)
    if not entry or entry.nativeJoinObserved then return false end
    if entry.travelIssued and not entry.arrived and world:GetAddress() == entry.originWorld
        and valid(pc) and pc:GetAddress() == entry.originPc then return true end
    local transition = entry.mapSelection
    -- Native seamless travel preserves the driver even in its transient world.
    return entry.handoffBootstrapPending and transition ~= nil and valid(world.NetDriver)
        and world.NetDriver:GetAddress() == transition.driver and gi(world):GetAddress() == entry.gi
end
local function handoffRecoveryReady(world, matchmaking)
    if not entry or entry.nativeJoinObserved then return false end
    local agreed = false
    if matchmaking == 1 or matchmaking == 2 then
        local ok, result = pcall(function()
            local library = StaticFindObject("/Script/Prometheus.Default__PMUISubsystemBase")
            local subsystem, model = library:GetUISubsystem(world), library:GetUIDataModel(world)
            return valid(subsystem) and valid(model) and valid(subsystem.UIDataModel)
                and subsystem.UIDataModel:GetAddress() == model:GetAddress() and valid(model.MatchmakingData)
                and model.MatchmakingData:GetMatchmakingState() == matchmaking
        end)
        agreed = ok and result == true
    end
    if not agreed then entry.handoffStableAt, entry.handoffStableState, entry.handoffStableWorld = nil, nil, nil return false end
    local address = world:GetAddress()
    if entry.handoffStableState ~= matchmaking or entry.handoffStableWorld ~= address then
        entry.handoffStableState, entry.handoffStableWorld, entry.handoffStableAt = matchmaking, address, os.time()
        return false
    end
    return os.time() - entry.handoffStableAt >= 2
end
local function tick()
    local world, pc = context()
    if not world then return end
    local matchmaking, services, mode, stamp, model = serviceState(world,true)
    if queue and (entry or state.requested) and (matchmaking >= 3 or assignedTravel
        or state.stage ~= "stopped" and queue.handingOff(state.revision)) then
        prepareQueueHandoff()
        if entry and handoffRecoveryReady(world, matchmaking) then
            -- Native matching abandoned its found/starting state. Retire this
            -- frozen Practice epoch; never restart it or send another queue
            -- request. Returning Home while Queued uses the native travel path
            -- without Unqueue; queue continuity still needs the live check.
            disarm("native match returned to " .. (matchmaking == 1 and "Idle" or "Queued"))
            assignedTravel = false
            returnHomeIfOwned(world, pc)
            return
        end
        -- Keep the old game's connection alive while each client obtains its
        -- own assignment. No Start, StopMatchmaking, Accept or Home request.
        if state.stage ~= "stopped" then writeContext() end
        if entry and world:GetFName():ToString() == "MainMenuMap" and not valid(world.NetDriver)
            and not pendingHandoffPracticeTravel(world, pc) then
            disarm("native matchmaking returned Home")
            restoreHome(world)
        elseif state.stage ~= "stopped" and world:GetFName():ToString() ~= "MainMenuMap"
            and valid(pc) and valid(world.NetDriver) and not pendingHandoffPracticeTravel(world, pc)
            and (not ARENAS[world:GetFName():ToString()] or class(pc) ~= "PlayerController_Practice_C") then
            if entry then entry.nativeJoinObserved = true end
            restoreHandoffSelections(world, true)
            disarm("native assigned world observed")
        end
        return
    end
    if matchmaking ~= 1 and not (queue and matchmaking == 2) then
        -- The stopped helper remains recorded until Home. Never run the
        -- teardown (or log a discarded queue operation) on every match tick.
        if state.stage ~= "stopped" and (helperLaunched or entry or state.requested) then
            assignedTravel = true
            disarm("official matchmaking activity; H1 stops without travelling Home",true)
        end
        return
    end
    if state.stage == "stopped" then
        writeContext()
        -- Preserve the last native group until the previous helper has closed.
        -- Never overwrite its stop with a new party/revision in the same tick.
        if entry then
            if assignedTravel then
                if world:GetFName():ToString() == "MainMenuMap" then restoreHome(world) end
            else returnHomeIfOwned(world, pc) end
        end
        local status = readStatus()
        logTerminalStatus(status)
        local acknowledged = status and (status.state == "stopped" or status.state == "failed")
        if not entry and world:GetFName():ToString() == "MainMenuMap" and not valid(world.NetDriver)
            and os.time()-(stoppedAt or os.time()) >= (acknowledged and 1 or 7) then
            state.revision, state.stage, state.excluded = state.revision+1, "home", lastSession
            terminalLoggedRevision = nil
            helperLaunched, lastStatusAt, assignedTravel, stoppedAt = false, nil, false, nil
            party = nil
            log("REARM previous transport retired; waiting for native party leader")
        else return end
    end
    local current = readParty(world, services)
    if party and current.key ~= party.key then
        disarm("native party changed",true)
        return
    end
    party = current
    if queue and queue.sync and not assignedTravel then
        local location = "travel"
        if entry and entry.stage == "active" and not entry.mapSelection and not entry.menuExitRequested
            and entry.world == world:GetAddress() then location = "practice"
        elseif not entry and state.stage == "home" and not state.requested
            and world:GetFName():ToString() == "MainMenuMap" then location = "home" end
        local ok, problem = pcall(queue.sync,world,pc,party.player,matchmaking,mode,stamp,model,location)
        if not ok and not state.queueSyncFailed then log("QUEUE status unavailable: "..tostring(problem)) end
        state.queueSyncFailed = not ok
    end
    if not helperLaunched and state.stage == "home" and world:GetFName():ToString() == "MainMenuMap" then launchHelper() end
    writeContext()
    local status = readStatus()
    if status then
        presentationPeers,presentationStatusAt=tonumber(status.peer_count),os.time()
        lastStatusAt = os.time()
        if status.session and status.session:match("^[a-f0-9]+$") and #status.session == 32 then lastSession = status.session end
        if status.state == "failed" or status.state == "stopped" then
            logTerminalStatus(status)
            disarm("transport " .. status.state .. ": " .. tostring(status.error or "unspecified")) return
        end
    elseif helperLaunched and os.time()-(lastStatusAt or os.time()) > 10 then
        disarm("transport status expired") return
    end
    if queue and not entry and state.stage == "home" then
        queue.homeTick(world, pc, state.revision, party, matchmaking, mode,
            helperLaunched and not assignedTravel and not state.requested)
    end
    if not entry and state.stage == "home" and status then
        if state.requested and status.state == "host_ready" then beginTravel("host")
        elseif party.player ~= party.leader and status.state == "join_ready" then beginTravel("guest", tonumber(status.local_port)) end
    end
    if entry and entry.role == "host" and status and tonumber(status.local_port) and tonumber(status.local_port) > 0 then
        state.port = tonumber(status.local_port)
    end
    if entry and entry.stage == "entry_cover" then progressEntryCover() end
    local networkStarted = os.clock()
    if network then network.tick() end
    local networkSeconds = os.clock() - networkStarted
    if entry and (entry.stage == "map_cover" or entry.stage == "map_travel") then progressFullMap() end
    if entry and entry.stage == "active" then
        if world:GetFName():ToString() == "MainMenuMap" and not valid(world.NetDriver) then
            disarm("native menu return observed") restoreHome(world) return
        end
        assert(not entry.goalResetError, "Goal reset failed: " .. tostring(entry.goalResetError))
        local activeWorld, activePC, activeGM, activeGS = admitted()
        progressCharacterAssets(activeWorld,activePC)
        if abilitySlots and entry.role=="host" and not entry.abilitySlotsStarted then
            entry.abilitySlotsStarted=true
            local started,problem=abilitySlots.start(abilitySlotContext,log)
            if not started then log("ABILITY_SLOT unavailable: "..tostring(problem)) end
        end
        if entry.goalProbeAt and os.time() >= entry.goalProbeAt then
            entry.goalProbeAt = nil
            reportGoalState(activeWorld, "settled")
        end
        refreshCamera(activeWorld, activePC, activeGS)
        if queue then
            local ok, problem = pcall(queue.tick)
            if not ok and tostring(problem) ~= entry.queueProblem then log("QUEUE unavailable: " .. tostring(problem)) end
            entry.queueProblem = not ok and tostring(problem) or nil
        end
        repairOniCoreCollision(activeWorld, activePC, activeGM, activeGS)
        if practiceUI then
            local hudOK, hudError = pcall(refreshLocalHud, activeWorld, activePC, activeGS)
            if not hudOK and tostring(hudError) ~= entry.hudProblem then
                entry.hudProblem = tostring(hudError)
                log("HUD readiness unavailable: " .. entry.hudProblem)
            end
        end
        if parity and practiceUI and entry.role=="host" and #party.members==1
            and activeWorld.NetDriver.ClientConnections:GetArrayNum()==0 and presentationPeers==0
            and entry.hudReadyPawn==path(activePC.Pawn) then
            local ok,problem=pcall(parity.tick,presentationContext,log,practiceUI.nativeHud,botRules)
            if not ok then
                if entry.parityProblem~=tostring(problem) then
                    entry.parityProblem=tostring(problem)
                    log("PRESENTATION unavailable: " .. entry.parityProblem)
                end
            end
        elseif parity and practiceUI and entry.role=="host" and #party.members>=2
            and entry.hudReadyPawn==path(activePC.Pawn) then
            local ok,problem=pcall(parity.tickHost,hostCosmeticContext,log,practiceUI.nativeHud,botRules)
            if not ok and entry.parityProblem~=tostring(problem) then
                entry.parityProblem=tostring(problem)
                log("PRESENTATION host unavailable: " .. entry.parityProblem)
            end
        elseif parity and practiceUI and entry.role=="guest" and entry.hudReadyPawn==path(activePC.Pawn) then
            local ok,problem=pcall(parity.tickGuest,guestReactionContext,log,practiceUI.nativeHud)
            if not ok and entry.parityProblem~=tostring(problem) then
                entry.parityProblem=tostring(problem)
                log("PRESENTATION guest reactions unavailable: " .. entry.parityProblem)
            end
        end
    end
    progress(status)
    if entry and (entry.stage == "returning" or entry.stage == "failed") then restoreHome(world) end
    writeContext()
    return networkSeconds
end
function M.init(ui)
    assert(not initialized, "Party Practice already initialized")
    assert(type(LoopInGameThreadWithDelay) == "function", "Persistent game-thread scheduler unavailable")
    initialized = true
    practiceUI = ui
    if practiceUI then
        practiceUI.init({context=M.uiContext, chooseCharacter=M.chooseCharacter,
            trialKeys=hotkeys and hotkeys.trialKeys,
            playAccess=hotkeys and hotkeys.playAccess,
            chooseAwakening=M.chooseAwakening, chooseMap=M.chooseMap, takeLibraryPreview=M.takeLibraryPreview, log=log,
            botAwakenings=M.botAwakenings,chooseBotAwakening=M.chooseBotAwakening,
            queue=queue and {catalog=queue.catalog,snapshot=queue.snapshot,request=M.queueRequest,
                cancel=M.queueCancel,setRole=queue.setRole} or nil,
            readRotation=controlsModule and M.readContentRotation or nil,
            setupSnapshot=controlsModule and M.setupSnapshot or nil,setupGeneration=M.setupGeneration,
            scenePlacementContext=M.scenePlacementContext,placeScene=M.placeScene,
            setupAction=M.setupAction,swapTeam=M.swapTeam,chooseBotCharacter=M.chooseBotCharacter,
            prepareBotSpawn=M.prepareBotSpawn,spawnBot=M.spawnBot,cancelBotSpawn=M.cancelBotSpawn,
            removalUndo=M.removalUndo,undoRemoval=M.undoRemoval,
            beginBotLayout=M.beginBotLayout,captureBotLayout=M.captureBotLayout,validateBotLayout=M.validateBotLayout,
            rememberLayout=M.rememberLayout,forgetLayout=M.forgetLayout,layoutChanged=M.layoutChanged,
            removeLayoutBot=M.removeLayoutBot,spawnLayoutBot=M.spawnLayoutBot,applyLayoutBot=M.applyLayoutBot,finishBotLayout=M.finishBotLayout,
            botRuleSnapshot=botRulesFactory and M.botRuleSnapshot or nil,
            botRuleAction=botRulesFactory and M.botRuleAction or nil,botRuleGeneration=M.botRuleGeneration,
            scenarioSnapshot=savedSetup.factory and M.scenarioSnapshot or nil,scenarioGeneration=M.scenarioGeneration,
            scenarioAction=M.scenarioAction,scenarioFailure=M.scenarioFailure,openFriends=M.openFriends})
        if queue then
            queue.init({valid=valid, log=log, readMode=practiceUI.readQueueMode,
                current=context, instance=gi, loadClass=loadAsset, homeStart=function(world,pc,revision,mode,expected)
                    if state.revision ~= revision or state.stage ~= "home" or entry or assignedTravel
                        or state.requested or hotkeys and hotkeys.status().capturing
                        or practiceUI.inputBlocked(world, pc) then return end
                    local matchmaking, _, currentMode = serviceState(world)
                    if matchmaking == expected and (matchmaking == 1 and mode == nil
                        or matchmaking == 2 and currentMode and text(currentMode) == mode) then
                        M.start()
                        return state.requested
                    end
                end, context=function()
                    if not entry then return nil end
                    local world, pc = context()
                    return {world=world, pc=pc, revision=state.revision, role=entry.role,
                        stage=entry.stage, handoff=assignedTravel}
                end})
        end
    end
    if controlsModule then
        for _,hookPath in ipairs(controlsModule.eventPaths) do
            local ok,problem=pcall(RegisterHook,hookPath,function()end,function(subject)
                if controls then controls:observe(unwrap(subject),hookPath) end
                if botRules and (hookPath=="/Script/Engine.Pawn:ReceiveUnpossessed"
                    or hookPath=="/Script/Prometheus.PMPlayerState:OnRep_ChosenCharacterData")then
                    botRules:participantChanged(unwrap(subject))
                end
            end)
            if not ok then log("SETUP event unavailable "..hookPath..": "..tostring(problem)) end
        end
    end
    if botRulesFactory then
        -- Native post hooks pass the original ReturnValue immediately after
        -- Context. A successful commit excludes previews and rejected casts.
        local ok,why=pcall(RegisterHook,"/Script/GameplayAbilities.GameplayAbility:K2_CommitAbility",function()end,
            function(subject,result)
                if botRules then botRules:observeCommitted(unwrap(subject),unwrap(result))end
            end)
        botAbilityTriggerReady=ok
        if not ok then log("BOT_RULE gameplay trigger unavailable: "..tostring(why))end
    end
    if hotkeys then hotkeys.init({diagnostics=M.diagnostics==true,context=M.hotkeyContext,inputBlocked=function(world,pc,menuAction)
        return not practiceUI or practiceUI.inputBlocked(world,pc,menuAction)
    end,request=M.hotkeyAction,log=log}) end
    if network then
        network.init({context=networkContext,valid=valid,loadAsset=loadAsset,log=log,
            dispatch=dispatchPlayerRequest,prepareTravel=prepareGuestMap,
            coverReady=function()
                local ctx=networkContext()
                return ctx and entry.mapSelection and loadingCoverShown(ctx.world)
            end,
            rejected=function(kind)
                if entry then entry.networkRejected=kind end
            end})
    end
    local function shortcut(fn)
        local world, pc = context()
        if practiceUI and practiceUI.inputBlocked(world, pc) then return end
        fn()
    end
    -- Scalar timings only; exclude entry/travel and explicit diagnostic actions.
    -- One automatic report after 60 steady passes, then only on F6. These
    -- measure our maintenance callback, not renderer frame time or GPU work.
    local performance
    local function reportPerformance(trigger)
        if not performance or performance.samples == 0 or not entry
            or entry.world ~= performance.world or state.revision ~= performance.revision then return end
        local fields = {"PERF trigger=" .. trigger, "samples=" .. performance.samples}
        for _, name in ipairs({"coordinator", "network", "ui", "loading", "total"}) do
            local metric = performance[name]
            fields[#fields+1] = string.format("%s_avg_ms=%.2f %s_max_ms=%.2f",
                name, metric.sum/performance.samples, name, metric.max)
        end
        log(table.concat(fields, " "))
    end
    local function recordPerformance(revision, world, durations)
        if not performance or performance.revision ~= revision or performance.world ~= world then
            performance = {revision=revision, world=world, samples=0}
        end
        performance.samples = performance.samples+1
        for name, duration in pairs(durations) do
            local metric = performance[name] or {sum=0, max=0}
            local milliseconds = math.max(0, duration*1000)
            metric.sum, metric.max = metric.sum+milliseconds, math.max(metric.max, milliseconds)
            performance[name] = metric
        end
        if performance.samples == 60 then reportPerformance("steady") end
    end
    -- Only these scalar requests can cross into the fixed game-thread
    -- pump. Repeated input coalesces while rendering/loading is blocked. The
    -- pinned UE4SS deferred-action API transfers callbacks onto the shared hook
    -- Lua stack before locking, so never enqueue engine callbacks off-thread.
    local actions = {
        snapshot=function() reportPerformance("F6") M.snapshot(true) end,
        team=function() shortcut(M.swapTeam) end,
        restore=function() shortcut(M.restoreAwakenings) end,
        native_join=function()
            if not assignedTravel then return end
            local world = context()
            if world then restoreHandoffSelections(world, true) end
            disarm("native assignment travel observed")
        end,
        native_exit=function()
            if entry and entry.menuExitRequested then
                local exited, problem = pcall(M.exit)
                if not exited then log("MENU exit unavailable: " .. tostring(problem)) end
            end
        end,
    }
    local pendingActions, pendingOrder, pendingCaptures = {}, {}, {}
    local function defer(kind)
        assert(actions[kind], "Unknown Practice action")
        if pendingActions[kind] == nil then pendingOrder[#pendingOrder + 1] = kind end
        pendingActions[kind] = state.revision
        if hotkeys and kind=="restore" then
            pendingCaptures[kind]=hotkeys.status().captureGeneration
        end
    end
    local function drainActions()
        local batch, order, captures = pendingActions, pendingOrder, pendingCaptures
        pendingActions, pendingOrder, pendingCaptures = {}, {}, {} -- requests raised by this pass wait for the next one
        for _, kind in ipairs(order) do
            if batch[kind] == state.revision then
                local capture=hotkeys and kind=="restore" and hotkeys.status()
                if not capture or not capture.capturing and capture.captureGeneration==captures[kind] then
                    local ok, err = pcall(actions[kind])
                    if not ok then log("ERROR " .. tostring(err)) end
                end
            end
        end
    end
    if M.diagnostics==true then
        RegisterKeyBind(0x75, function()
            if hotkeys and hotkeys.status().capturing then return end
            defer("snapshot")
        end)
    end
    if not hotkeys then RegisterKeyBind(0x79, {ModifierKey.CONTROL}, function() defer("team") end) end
    RegisterKeyBind(0x7A, {ModifierKey.CONTROL, ModifierKey.SHIFT}, function()
        if hotkeys and hotkeys.status().capturing then return end
        defer("restore")
    end)
    RegisterHook("/Script/Prometheus.PMMultiplayerSubsystem:JoinServerByUrl", function()
        if not expectedJoin and (entry or state.requested) then
            assignedTravel = true
            if entry then entry.nativeJoinObserved = true end
            -- Mark immediately; epoch-checked cleanup runs in the next pump pass.
            defer("native_join")
        end
    end)
    if coreSpawnFactory then
        RegisterHook(coreSpawnFactory.spawnPath,function(self)
            if not coreSpawn or not entry or entry.role~="host" or assignedTravel then return end
            local ok,problem=pcall(function()
                local _,pc=admitted()
                local requester=unwrap(self)
                if not valid(requester) or requester:GetAddress()~=pc:GetAddress() then return end
                coreSpawn:beforeSpawn(requester)
                local serving=coreSpawn:status()
                log("CORE_SERVE selected="..tostring(serving.x)..","..tostring(serving.y)..","..tostring(serving.z))
            end)
            if not ok then log("CORE_SERVE unavailable: "..tostring(problem)) end
        end,function()end)
    end
    RegisterHook("/Script/Prometheus.PMPlayerControllerGame:PracticeModeResetAll_Server", function() end, function(self)
        -- Observe actual completed Reset All; do not replace its gameplay work.
        if not entry or entry.stage ~= "active" or entry.role ~= "host" or not entry.goals then return end
        local controller = unwrap(self)
        local ok, problem = pcall(function()
            local world, pc, gm, gs = admitted()
            if not valid(controller) or controller:GetAddress() ~= pc:GetAddress() then return end
            resetGoalWalls(world, gm, gs)
            if parity then parity.requestRefresh() end
        end)
        if not ok then
            entry.goalResetError = tostring(problem)
        end
    end)
    lunaMovement.install()
    RegisterHook("/Script/Prometheus.PMPlayerControllerGame:PracticeModeRequestChosenCharacter_Server",
        function(controllerValue,requestedValue)
            observeTrainingDeparture(controllerValue,requestedValue)
            lunaMovement.departure(controllerValue,requestedValue)
            observeKazanDeparture(controllerValue,requestedValue)
            if abilitySlots then abilitySlots.observeDeparture(controllerValue,requestedValue) end
        end,
        function(controllerValue)
            finishKazanDepartureRequest(controllerValue)
            if abilitySlots then abilitySlots.finishDeparture(controllerValue) end
        end)
    if parity then
        RegisterHook("/Script/Prometheus.PMPlayerControllerGame:PracticeModeRequestChosenCharacter_Server",function(self,requested)
            if not entry or entry.role~="host" or not party or #party.members~=1 then return end
            -- Map travel restores its captured skin separately.
            if entry.mapSelection then return end
            local ok,result=pcall(function()
                local _,pc=presentationContext()
                if not valid(unwrap(self)) or unwrap(self):GetAddress()~=pc:GetAddress() then return end
                return parity.seedSkin(presentationContext,unwrap(requested))
            end)
            if ok and result then
                entry.skinProblem=nil
                log("SKIN equipped character=" .. result.character .. " skin=" .. result.skin)
            elseif not ok then
                entry.skinProblem=tostring(result)
                log("SKIN unavailable: " .. entry.skinProblem)
            end
        end)
        RegisterHook("/Script/Prometheus.PMPlayerControllerGame:PracticeModeSpawnBot_Server",function() end,function(self)
            if entry and entry.stage=="active" then
                local _,pc=context()
                if valid(pc) and valid(unwrap(self)) and unwrap(self):GetAddress()==pc:GetAddress() then parity.requestRefresh() end
            end
        end)
    end
    RegisterHook("/Script/Prometheus.PMPlayerControllerGame:EndGame_Server",function(self)
            if not entry then return end
            local _,pc=context()
            if valid(pc) and valid(unwrap(self)) and unwrap(self):GetAddress()==pc:GetAddress()
                and entry.stage=="active" and not entry.menuExitRequested then
                local ok=pcall(admitted)
                if not ok then return end
                entry.menuExitRequested=true
                stopAssetPreparation()
                stopAbilitySlots()
                if parity then parity.stop("native Quit Match") end
                defer("native_exit")
            end
    end)
    LoopAsync(500, function()
        -- Continue the bounded lease during synchronous map loading, when the
        -- game thread cannot process another party observation yet.
        pcall(emitContext)
        return false
    end)
    -- Register once during initialization. Each interval reuses this callback;
    -- no recurring cross-stack callback transfer or deferred registry mutation.
    -- Keep the original half-second maintenance cadence. Between passes the
    -- only work at idle is a clock and scalar flags. No UObject lookup, network
    -- refresh or presentation repair is driven by the shorter input interval.
    local nextMaintenance, nextTransition = 0, 0
    LoopInGameThreadWithDelay(30, function()
        local now = os.clock()
        -- Retry progresses even between maintenance ticks and without UI input.
        local resumed=savedSetup.runtime and savedSetup.runtime.retrying and M.progressRetry()
        if not entry and queue and queue.takeHomeIntent and queue.takeHomeIntent() then nextMaintenance = 0 end
        if now < nextMaintenance and nextMaintenance - now <= 0.5 then
            -- setupPauseChanged already restored input. Leave the pane's
            -- pending refresh for the next tick after the opening bot action.
            if resumed then return end
            if not practiceUI or not entry or entry.stage ~= "active" or assignedTravel
                or entry.nativeJoinObserved or entry.menuExitRequested or entry.mapSelection
                or entry.visualPending or entry.characterSelection or #pendingOrder > 0 then return end
            local refresh = practiceUI.takeIntent and practiceUI.takeIntent()
            if now >= nextTransition and (entry.botSpawn or entry.botSelection or entry.botRemoval) then
                nextTransition = now + 0.1
                local ok, why = pcall(M.progressBotTransition)
                if not ok then
                    -- The normal pass owns error recovery and cleanup.
                    nextMaintenance = 0
                    log("SETUP transition deferred: " .. tostring(why))
                    return
                end
                if not entry or entry.stage ~= "active" or assignedTravel then return end
                if not (entry.botSpawn or entry.botSelection or entry.botRemoval) then refresh = true end
            end
            if refresh then practiceUI.tick() end
            return
        end
        nextMaintenance, nextTransition = now + 0.5, now + 0.1
        if practiceUI and practiceUI.takeIntent then practiceUI.takeIntent() end
        local diagnosticAction = pendingActions.snapshot ~= nil
        drainActions()
        local measured = not diagnosticAction and entry and entry.stage == "active"
            and not entry.visualPending and not entry.characterSelection and not entry.mapSelection
            and not assignedTravel and entry.world
        local measuredRevision = state.revision
        local ok, err = pcall(function()
            if hotkeys then hotkeys.prepare() end
            local started = os.clock()
            local networkSeconds = tick()
            progressKazanCooldownCleanup()
            if abilitySlots then abilitySlots.pulse() end
            M.progressSetup()
            local coordinated = os.clock()
            if practiceUI then practiceUI.tick() end
            local uiFinished = os.clock()
            progressLoadingPresentation()
            local finished = os.clock()
            if measured and entry and entry.world == measured and state.revision == measuredRevision
                and entry.stage == "active" and not entry.visualPending and not entry.characterSelection
                and not entry.mapSelection and not assignedTravel then
                recordPerformance(measuredRevision, measured, {coordinator=coordinated-started,
                    network=type(networkSeconds) == "number" and networkSeconds or 0,
                    ui=uiFinished-coordinated, loading=finished-uiFinished, total=finished-started})
            end
        end)
        if not ok then
            local problem = tostring(err)
            if problem ~= lastProblem then log("WAIT " .. problem) lastProblem = problem end
            if state.stage ~= "stopped" and (helperLaunched or entry or state.requested) then disarm(problem) end
        else lastProblem = nil end
    end)
    log("READY Free Practice from Home for solo or party leader; native menu owns Core and exit; Practice shortcuts in Esc Controls; Ctrl+Shift+F11 restore awakenings; network_controls="..tostring(network~=nil))
    if parityLoadProblem then log("PRESENTATION modules not included: " .. parityLoadProblem) end
end
return M
