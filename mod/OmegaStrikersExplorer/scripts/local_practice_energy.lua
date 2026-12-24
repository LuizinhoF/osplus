-- Development-only local-player Practice energy presentation; UE4SS 265115c0.
-- BP owns the two native delegate bindings and skips equal OldValue/NewValue.
-- Lua owns entry admission, binding-inventory evidence and synchronous calls
-- to the actual nameplate BP cosmetics. No gameplay energy writes, Tick,
-- timer, OnRep replay or retained UObject wrappers. Stop restores only the
-- exact original widget bindings observed before this adapter took ownership.
local H = require("UEHelpers")
-- The standalone install has no party context module. An installed context
-- only admits an explicitly registered, single-player listen-host entry.
local hasAdapterContext, adapterContext = pcall(require, "practice_adapter_context")
if not hasAdapterContext then adapterContext = nil end
local M = {}
local HELPER = "/Game/Mods/OSPlusDebugPracticeEnergy/ModActor.ModActor_C"
local NAMEPLATE = "/Game/Prometheus/UI/InGame/WBP_CharacterNameplate_Base.WBP_CharacterNameplate_Base_C"
local definitions = {
    {key="energy", property="OnEnergyChanged", method="UpdateEnergy", callback="OSPlusDebug_EnergyChanged",
        event="OSPlusDebug_EnergyChangedCosmetic", prefix="Energy"},
    {key="maxEnergy", property="OnMaxEnergyChanged", method="UpdateMaxEnergy", callback="OSPlusDebug_MaxEnergyChanged",
        event="OSPlusDebug_MaxEnergyChangedCosmetic", prefix="MaxEnergy"},
}
local session, cleanup, last = nil, nil, {}
local generation, hooksByPath, busy = 0, {}, false

local function log(message)
    local line = "[LocalPracticeEnergy " .. os.date("%H:%M:%S") .. "] " .. message .. "\n"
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
local function unwrap(value)
    if type(value) ~= "userdata" then return value end
    local ok, result = pcall(function() return value:get() end)
    return ok and result or value
end
local function finite(value) return type(value) == "number" and value == value and math.abs(value) < math.huge end
local function nativeValidity()
    local fn, library = StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid"), H.GetKismetSystemLibrary()
    assert(valid(fn) and class(fn) == "Function" and valid(library), "Native energy validity unavailable")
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
local function actorInWorld(actor, s, engineValid)
    if not engineValid(actor) or actor:IsActorBeingDestroyed() then return false end
    local level = actor:GetLevel()
    return engineValid(level) and engineValid(level.OwningWorld) and matches(level.OwningWorld, s.world, s.worldName)
end
local function current(s, engineValid)
    local world, pc, gm, gs = s.getContext()
    assert(engineValid(world) and matches(world, s.world, s.worldName)
        and matches(viewportWorld(engineValid), s.world, s.worldName)
        and matches(pc, s.controller, s.controllerName), "Energy world/controller changed")
    local gameplay = H.GetGameplayStatics()
    local guest = adapterContext and adapterContext.validateGuest(world, pc) == true
    local host = adapterContext and adapterContext.validateHost(world, pc) == true
    assert(actorInWorld(pc, s, engineValid) and actorInWorld(gs, s, engineValid)
        and same(gameplay:GetPlayerController(world, 0), pc) and same(gameplay:GetGameState(world), gs)
        and ((guest and not engineValid(gm) and not engineValid(gameplay:GetGameMode(world)))
            or (not guest and actorInWorld(gm, s, engineValid) and same(gameplay:GetGameMode(world), gm)
                and same(gm.PMGameState, gs) and class(gm) == "GameMode_Practice_C" and gm:HasAuthority()))
        and ((world:GetFName():ToString() == "GameMapPractice" and not valid(world.NetDriver)
            and H.GetKismetSystemLibrary():IsStandalone(world))
            or (adapterContext and adapterContext.validate(world, pc) == true) or host or guest)
        and class(pc) == "PlayerController_Practice_C"
        and pc:HasAuthority() == not guest and pc:IsLocalController() and pc:IsInPracticeGameMode()
        and class(gs) == "GameState_Tutorial_C" and gs:HasAuthority() == not guest and gs.CurrentMatchPhase == 5,
        "Energy requires the current admitted local Practice player")
    local ps, pawn = pc.PlayerState, pc.Pawn
    assert(actorInWorld(ps, s, engineValid) and actorInWorld(pawn, s, engineValid)
        and ps:HasAuthority() == not guest and ps:IsLocalPlayer()
        and pawn:HasAuthority() == not guest and pawn:IsLocallyControlled()
        and same(pawn.PlayerState, ps) and same(ps:GetPawn(), pawn) and same(pc:K2_GetPawn(), pawn),
        "Current energy player ownership mismatch")
    local component = pawn.CharacterNameplate
    assert(engineValid(component) and class(component) == "WidgetComponent" and same(component:GetOwner(), pawn),
        "Current energy nameplate component unavailable")
    local widget = component:GetUserWidgetObject()
    local nameplateClass = StaticFindObject(NAMEPLATE)
    local mathLibrary = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
    assert(engineValid(widget) and same(widget:GetOwningPlayer(), pc)
        and engineValid(nameplateClass) and engineValid(mathLibrary)
        and mathLibrary:ClassIsChildOf(widget:GetClass(), nameplateClass)
        and same(widget:GetNetOwnerPMPlayerState(), ps), "Current energy widget ownership mismatch")
    for _, definition in ipairs(definitions) do
        assert(valid(StaticFindObject(NAMEPLATE .. ":" .. definition.method)), "Actual nameplate energy callback unavailable")
    end
    return world, pc, ps, widget
end
local function findHelper(s, engineValid)
    local found
    for _, actor in ipairs(FindAllOf("Actor") or {}) do
        if engineValid(actor) and path(actor:GetClass()) == s.helperPath and actorInWorld(actor, s, engineValid) then
            assert(not found, "Duplicate exact-world energy helpers")
            assert(actor:HasAuthority() and actor.bReplicates == false and not actor:IsActorTickEnabled(),
                "Energy helper authority/no-Tick contract mismatch")
            found = actor
        end
    end
    if found and s.helper then assert(matches(found, s.helper, s.helperName), "Energy helper identity changed") end
    return found
end
local function resolveHelper(s, world, pc, engineValid)
    local helper = findHelper(s, engineValid)
    if not helper then
        local blueprintClass = StaticFindObject(s.helperPath)
        if not engineValid(blueprintClass) then
            -- Full map travel can release this class after its prior-world
            -- helper is destroyed. Reload the selected standalone/party root,
            -- matching the established effects and presentation load path.
            local packageName, assetName = s.helperPath:match("^(.+)%.([^%.]+)$")
            assert(packageName and assetName, "Unsupported energy helper class path")
            blueprintClass = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({
                PackageName=H.FindOrAddFName(packageName), AssetName=H.FindOrAddFName(assetName)})
        end
        assert(engineValid(blueprintClass) and class(blueprintClass) == "BlueprintGeneratedClass"
            and path(blueprintClass) == s.helperPath, "Exact cooked energy class unavailable")
        local transform = {Translation={X=0.0,Y=0.0,Z=0.0}, Rotation={X=0.0,Y=0.0,Z=0.0,W=1.0}, Scale3D={X=1.0,Y=1.0,Z=1.0}}
        local gameplay = H.GetGameplayStatics()
        helper = gameplay:BeginDeferredActorSpawnFromClass(world, blueprintClass, transform, 1, pc)
        assert(engineValid(helper), "Energy helper deferred spawn failed")
        s.helper, s.helperName = helper:GetAddress(), helper:GetFullName()
        gameplay:FinishSpawningActor(helper, transform)
        helper = findHelper(s, engineValid)
        assert(engineValid(helper), "Energy helper spawn inventory mismatch")
    end
    s.helper, s.helperName = helper:GetAddress(), helper:GetFullName()
    return helper
end
local function bindingKey(object, name)
    return tostring(object:GetAddress()) .. "|" .. object:GetFullName() .. "|" .. name
end
local function inventory(ps, definition, engineValid)
    -- Pinned XDelegateProperty.GetBindings returns Object + FName FunctionName.
    -- Copy primitives immediately; never store delegate/UObject wrappers.
    local entries = ps[definition.property]:GetBindings()
    assert(entries == nil or type(entries) == "table", "Native delegate inventory unavailable")
    local result, count = {}, 0
    for index, binding in pairs(entries or {}) do
        assert(type(index) == "number" and index >= 1 and index == math.floor(index)
            and type(binding) == "table", "Malformed native delegate inventory")
        count = count + 1
        assert(count <= 64, "Unexpected energy delegate inventory size")
        local object, name = binding.Object, binding.FunctionName
        if type(name) ~= "string" then name = name:ToString() end
        assert(type(name) == "string" and name ~= "", "Malformed native delegate callback name")
        if engineValid(object) then
            local key = bindingKey(object, name)
            result[key] = (result[key] or 0) + 1
        end
    end
    return result
end
local function assertInventory(actual, expected)
    for key, count in pairs(expected) do assert(actual[key] == count, "Energy listener missing/changed: " .. key) end
    for key, count in pairs(actual) do assert(expected[key] == count, "Unexpected energy listener: " .. key) end
end
local function expectedBindings(s, definition, filtered)
    local original = s.bindings[definition.key]
    local result = {}
    for key, count in pairs(original.before) do result[key] = count end
    if original.owned and filtered then
        result[original.widgetKey] = nil
        result[original.helperKey] = 1
    end
    return result
end
local function readBP(s, helper)
    s.bpActive, s.bpOwnsBindings = helper.EnergyActive, helper.EnergyOwnsBindings
    assert(type(s.bpActive) == "boolean" and type(s.bpOwnsBindings) == "boolean", "Energy helper state unavailable")
    for _, name in ipairs({"EnergyLastResult", "EnergyConfigureCount", "EnergyStopCount",
        "EnergyCallbackCount", "EnergyEqualSkipped", "EnergyForwardCount",
        "MaxEnergyCallbackCount", "MaxEnergyEqualSkipped", "MaxEnergyForwardCount"}) do
        local value = helper[name]
        assert(finite(value) and value >= 0 and value == math.floor(value), "Invalid energy helper counter: " .. name)
        s[name] = value
    end
end
local function summary(s)
    local result = {active=s.active == true, stopped=s.stopped == true, failed=s.failed == true,
        epoch=s.epoch or 0, helper=s.helper or 0, widget=s.widget or 0, widgetName=s.widgetName or "none",
        ownsBindings=s.bpOwnsBindings == true, bpActive=s.bpActive == true,
        refreshes=s.refreshes or 0, rebindings=s.rebindings or 0, error=s.error, stopError=s.stopError,
        energyReturned=s.energyReturned or 0, maxEnergyReturned=s.maxEnergyReturned or 0,
        bindingReadback=s.bindingReadback == true, restorationReadback=s.restorationReadback == true,
        retirementReadback=s.retirementReadback == true, retirements=s.retirements or 0,
        cleanupWorldChanged=s.cleanupWorldChanged == true, cleanupEvidenceError=s.cleanupEvidenceError}
    for key, value in pairs(s) do if key:match("^Energy") or key:match("^MaxEnergy") then result[key] = value end end
    return result
end
local function stopNative(s)
    if not s.helper then s.stopped = true return end
    local engineValid = nativeValidity()
    local world = viewportWorld(engineValid)
    if not matches(world, s.world, s.worldName) then
        s.stopped, s.bpActive, s.bpOwnsBindings, s.cleanupWorldChanged = true, false, false, true
        return -- The departed world owns destruction; never touch old wrappers.
    end
    local helper = findHelper(s, engineValid)
    assert(engineValid(helper), "Energy helper unavailable before cleanup")
    local originalPS, originalWidget, beforeStop
    local evidenceOK, evidenceError = pcall(function()
      if s.bindings then
        for _, ps in ipairs(FindAllOf("PMPlayerState") or {}) do
            if engineValid(ps) and matches(ps, s.playerState, s.playerStateName)
                and actorInWorld(ps, s, engineValid) then originalPS = ps break end
        end
        for _, widget in ipairs(FindAllOf("PMCharacterNameplate") or {}) do
            if engineValid(widget) and matches(widget, s.widget, s.widgetName) then originalWidget = widget break end
        end
        if originalPS then
            beforeStop = {}
            for _, definition in ipairs(definitions) do beforeStop[definition.key] = inventory(originalPS, definition, engineValid) end
        end
      end
    end)
    if not evidenceOK then beforeStop = nil s.cleanupEvidenceError = tostring(evidenceError) end
    -- A character swap can leave the previous UserWidget alive with the same
    -- PlayerState. Restoring its listener resurrects a hidden full-energy cue
    -- on the new pawn. Only normal cleanup restores the current widget.
    if s.retireWidget then
        assert(valid(StaticFindObject(s.helperPath .. ":OSPlusDebug_RetireEnergy")),
            "Energy helper retirement API unavailable")
        helper:OSPlusDebug_RetireEnergy()
    else helper:OSPlusDebug_StopEnergy() end
    readBP(s, helper)
    assert(not s.bpActive and not s.bpOwnsBindings, "Energy Stop did not release its bindings")
    -- Reacquire only live original objects. A replaced/destroyed widget needs
    -- no rebinding; the BP Stop also checks the original widget-owner pair.
    if s.bindings and originalPS and beforeStop then
        local restore = not s.retireWidget and originalWidget and same(originalWidget:GetNetOwnerPMPlayerState(), originalPS)
            and engineValid(originalWidget:GetOwningPlayer())
            and matches(originalWidget:GetOwningPlayer(), s.controller, s.controllerName)
        if restore then
            for _, definition in ipairs(definitions) do
                local expected, binding = beforeStop[definition.key], s.bindings[definition.key]
                expected[binding.helperKey] = nil
                if binding.owned then expected[binding.widgetKey] = 1 end
                assertInventory(inventory(originalPS, definition, engineValid), expected)
            end
            s.restorationReadback = true
        elseif s.retireWidget then
            for _, definition in ipairs(definitions) do
                local expected, binding = beforeStop[definition.key], s.bindings[definition.key]
                expected[binding.helperKey] = nil
                if binding.owned then expected[binding.widgetKey] = nil end
                assertInventory(inventory(originalPS, definition, engineValid), expected)
            end
            s.retirementReadback = true
        end
    end
    s.stopped = true
end
function M.stop(reason)
    local s = session or cleanup
    if not s then return true end
    session, cleanup = nil, nil
    s.active, s.getContext = false, nil -- Disarm Lua before native delegate cleanup.
    local ok, err = pcall(stopNative, s)
    s.stopError = not ok and tostring(err) or nil
    if not ok then cleanup = s end
    last = summary(s)
    log("epoch=" .. s.epoch .. " stop=" .. tostring(ok) .. " reason=" .. tostring(reason)
        .. " restoration_readback=" .. tostring(s.restorationReadback == true)
        .. (ok and "" or " error=" .. tostring(err)))
    return ok, not ok and tostring(err) or nil
end
local function cosmeticPost(definition, contextValue, oldValue, newValue, widgetValue, playerStateValue)
    local s = session
    if not s or not s.active or busy then return end
    busy = true
    local ok, err = pcall(function()
        local engineValid = nativeValidity()
        local helper = unwrap(contextValue)
        if not engineValid(helper) or not matches(helper, s.helper, s.helperName) then return end
        -- Native character replacement can precede the bounded readiness
        -- refresh. Skip old-widget notifications without disabling the adapter.
        local _, currentPC = s.getContext()
        local pawn = currentPC.Pawn
        if not engineValid(pawn) or not engineValid(pawn.CharacterNameplate) then return end
        local currentWidget = pawn.CharacterNameplate:GetUserWidgetObject()
        if not engineValid(currentWidget) or not matches(currentWidget, s.widget, s.widgetName) then return end
        local _, _, ps, widget = current(s, engineValid)
        assert(actorInWorld(helper, s, engineValid) and helper.EnergyActive == true
            and helper.EnergyBusy == true and same(helper.EnergyWidget, widget) and same(helper.EnergyPlayerState, ps)
            and matches(ps, s.playerState, s.playerStateName) and matches(widget, s.widget, s.widgetName)
            and same(unwrap(widgetValue), widget) and same(unwrap(playerStateValue), ps), "Energy callback target changed")
        local old, new = unwrap(oldValue), unwrap(newValue)
        assert(finite(old) and finite(new) and old ~= new, "Unexpected equal/nonfinite forwarded energy values")
        local sequence = helper[definition.prefix .. "ForwardCount"]
        assert(finite(sequence) and sequence == math.floor(sequence), "Energy forward counter unavailable")
        local key = definition.key .. "LastForward"
        if sequence <= (s[key] or -1) then return end
        s[key] = sequence -- An uncertain cosmetic dispatch is never retried.
        -- Resolve on the current widget, matching the original name-bound
        -- delegate even when a skin supplies an override of the base method.
        widget[definition.method](widget, old, new)
        s[definition.key .. "Returned"] = (s[definition.key .. "Returned"] or 0) + 1
    end)
    busy = false
    if not ok then
        s.failed, s.error = true, tostring(err)
        M.stop("callback failure: " .. tostring(err))
    end
end
local function ensureHooks(helperPath)
    if hooksByPath[helperPath] == "ready" then return end
    assert(not hooksByPath[helperPath], "Energy hook installation previously failed; fresh launch required")
    hooksByPath[helperPath] = "attempted"
    for _, definition in ipairs(definitions) do
        local selected = definition
        assert(valid(StaticFindObject(helperPath .. ":" .. selected.event)), "Cooked energy forwarding event unavailable")
        RegisterHook(helperPath .. ":" .. selected.event, function(...) cosmeticPost(selected, ...) end)
    end
    hooksByPath[helperPath] = "ready"
end
function M.refreshCurrentWidget()
    local s = session
    if not s then return true end
    local ok, err = pcall(function()
        local engineValid = nativeValidity()
        local world, pc, ps, widget = current(s, engineValid)
        local helper = resolveHelper(s, world, pc, engineValid)
        ensureHooks(s.helperPath) -- Class loading must precede reflected event lookup.
        if s.widget and matches(widget, s.widget, s.widgetName) and matches(ps, s.playerState, s.playerStateName) then
            readBP(s, helper)
            local owns = s.bindings.energy.owned or s.bindings.maxEnergy.owned
            assert(s.bpActive == owns and s.bpOwnsBindings == owns, "Current energy ownership changed")
            local rebound = false
            for _, definition in ipairs(definitions) do
                local actual, binding = inventory(ps, definition, engineValid), s.bindings[definition.key]
                if binding.owned then
                    assert((actual[binding.widgetKey] or 0) <= 1 and (actual[binding.helperKey] or 0) <= 1,
                        "Duplicate current energy bindings")
                    -- Native HUD initialization can re-add the same widget's
                    -- original listener. Restore/reinventory this exact pair;
                    -- keep unrelated delegate subscribers in place.
                    assert(actual[binding.widgetKey] == 1 or actual[binding.helperKey] == 1,
                        "Current energy bindings disappeared")
                    rebound = rebound or actual[binding.widgetKey] == 1
                else
                    assert(not actual[binding.helperKey], "Energy helper took an unowned channel")
                    rebound = rebound or actual[binding.widgetKey] == 1
                end
            end
            if not rebound then return end
            s.rebindings = (s.rebindings or 0) + 1
        end
        if s.widget then
            -- current() has proved the new pawn's exact nameplate belongs to
            -- this admitted controller/world. Same-widget rebinds still restore.
            s.retireWidget = not matches(widget, s.widget, s.widgetName)
                or not matches(ps, s.playerState, s.playerStateName)
            s.active = false
            stopNative(s)
            if s.retireWidget then s.retirements = (s.retirements or 0)+1 end
            s.bindings, s.stopped, s.restorationReadback = nil, false, false
            s.retireWidget = false
        end
        local bindings = {}
        for _, definition in ipairs(definitions) do
            local before = inventory(ps, definition, engineValid)
            local widgetKey, helperKey = bindingKey(widget, definition.method), bindingKey(helper, definition.callback)
            assert(not before[helperKey], "Energy helper callback already bound before takeover")
            assert((before[widgetKey] or 0) <= 1, "Duplicate original widget energy bindings")
            bindings[definition.key] = {before=before, widgetKey=widgetKey, helperKey=helperKey, owned=before[widgetKey] == 1}
        end
        s.widget, s.widgetName = widget:GetAddress(), widget:GetFullName()
        s.playerState, s.playerStateName = ps:GetAddress(), ps:GetFullName()
        s.bindings, s.bindingReadback = bindings, false
        if adapterContext then adapterContext.admitEnergyHelper(helper, world, pc) end
        helper:OSPlusDebug_ConfigureEnergy(pc, ps, widget, bindings.energy.owned, bindings.maxEnergy.owned)
        readBP(s, helper)
        local owns = bindings.energy.owned or bindings.maxEnergy.owned
        assert(s.bpActive == owns and s.bpOwnsBindings == owns, "Energy Configure ownership readback failed")
        for _, definition in ipairs(definitions) do
            assertInventory(inventory(ps, definition, engineValid), expectedBindings(s, definition, true))
        end
        s.bindingReadback, s.active = true, true
        s.refreshes = (s.refreshes or 0) + 1
        log("epoch=" .. s.epoch .. " configured widget=" .. s.widgetName
            .. " energy_original=" .. tostring(bindings.energy.owned) .. " max_original=" .. tostring(bindings.maxEnergy.owned)
            .. " other_listeners_preserved=true")
    end)
    if not ok then
        s.failed, s.error = true, tostring(err)
        M.stop("refresh failure: " .. tostring(err))
    end
    return ok, not ok and tostring(err) or nil
end
function M.start(getContext)
    local stopped, stopError = M.stop("new entry")
    if not stopped then return false, stopError end
    local s
    local ok, err = pcall(function()
        assert(type(getContext) == "function", "Energy entry provider unavailable")
        local world, pc = getContext()
        generation = generation + 1
        s = {epoch=generation, getContext=getContext, world=world:GetAddress(), worldName=world:GetFullName(),
            controller=pc:GetAddress(), controllerName=pc:GetFullName(), active=false,
            helperPath=adapterContext and adapterContext.helperPath(HELPER) or HELPER}
        session = s
        local refreshed, refreshError = M.refreshCurrentWidget()
        assert(refreshed, refreshError)
    end)
    if not ok and session then
        s.failed, s.error = true, tostring(err)
        M.stop("activation failure: " .. tostring(err))
    end
    return ok, not ok and tostring(err) or nil
end
function M.status()
    local s = session or cleanup
    if not s then return last end
    local ok, err = pcall(function()
        local engineValid = nativeValidity()
        if matches(viewportWorld(engineValid), s.world, s.worldName) then
            local helper = findHelper(s, engineValid)
            if helper then readBP(s, helper) end
        end
    end)
    local result = summary(s)
    if not ok then result.snapshotError = tostring(err) end
    return result
end
return M
