-- Development-only local Practice presentation; UE4SS 265115c0 / UE 5.1.0.
-- BP/native-owned: actual skin/nameplate class, widget ownership/component
-- attachment, team membership/color and the ring material instance.
-- Lua-owned: synchronous refresh guards/readback and primitive identities for
-- one attempted native skin-manager initialization per world/pawn/skin target.
-- Map Core-spawn pads synchronize to their native InGame hidden state at
-- admitted readiness edges; their actors, spawn tags and positions stay native.
-- Lua -> BP: ResolveNameplateClass(currentPawn) / ResolveBotNameplateClass(botPawn);
-- native widget/component and
-- material setters below reproduce the previously tested narrow cosmetic slice.
-- BP -> Lua: none. No timers, hooks, cached UObject wrappers or per-frame work.
-- Caller must invoke refresh(world, pc) on the game thread after the admitted
-- local session's initial/character readiness edge, only after the cooked
-- presentation BP's editor compile/null-target/soft-class controls pass.
-- Runtime gates still required: real class-return marshaling, a second skin,
-- widget identity/owner/space readback, material/color reuse, switch and return.
-- Local nameplates use the current local pawn only. inspectBots/refreshBots
-- separately cover native Practice roster bots at explicit spawn/reset edges;
-- refreshBotRings is a compatibility alias for the complete bot refresh.
-- Bot nameplates require the additive cooked resolver's compiled bot/null/
-- unrelated-target controls. Bot display content still needs runtime readback.
-- Full mesh team colors and camera parity remain outside this slice.
local H = require("UEHelpers")
local reactions = require("local_practice_reactions")
local hasAdapterContext, adapterContext = pcall(require, "practice_adapter_context")
local M = {}

local HELPER = "/Game/Mods/OSPlusDebugPracticePresentation/ModActor.ModActor_C"
local function helperPath() return hasAdapterContext and adapterContext.helperPath(HELPER) or HELPER end
local CHARACTER_BASE = "/Game/Prometheus/Blueprints/Core/Character_Base.Character_Base_C"
local RING_MATERIAL = "/Game/Prometheus/Commons/TeamIndicators/Materials/M_TeamIndicator.M_TeamIndicator"
local CORE_SPAWN_CLASS = "/Game/Prometheus/Maps/GameMap/LevelActors/RockSpawn_Blueprint.RockSpawn_Blueprint_C"
local AHTEN_PACKAGE = "/Game/Prometheus/Maps/GameMap/CompetitiveTerrains/MapAhtenCity"
local MAX_INSPECTED_ROSTER = 64 -- Bounded diagnostic inventory, not a gameplay limit.
local MAX_SKIN_PARTS = 64
local MAX_SKIN_TARGETS = 256
local skinScope, skinTargets, skinTargetCount = nil, {}, 0
local skinPartGroups = {
    {field="SyncedSkeletalMeshes", getter="GetSyncedMeshInstance", out="OutComponent", kind="synced"},
    {field="StaticMeshAttachments", getter="GetStaticAttachmentInstance", out="OutAttachment", kind="static"},
    {field="SkeletalMeshAttachments", getter="GetSkeletalAttachmentInstance", out="OutAttachment", kind="skeletal"},
}

local function valid(object) return object ~= nil and object:IsValid() end
local function class(object) return valid(object) and object:GetClass():GetFName():ToString() or "none" end
local function path(object) return valid(object) and object:GetFullName():match("^[^ ]+ (.+)$") or nil end
local function same(a, b) return valid(a) and valid(b) and a:GetAddress() == b:GetAddress() end

local function nativeValidity()
    -- Call the native Kismet predicate explicitly; UObject:IsValid shadows it
    -- with a weaker UE4SS wrapper check. These wrappers never leave refresh.
    local fn = StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")
    local library = H.GetKismetSystemLibrary()
    assert(valid(fn) and class(fn) == "Function" and valid(library), "Native validity unavailable")
    assert(fn(library, library) == true and fn(library, nil) == false, "Native validity controls failed")
    return function(object) return valid(object) and fn(library, object) == true end
end

local function loadAsset(assetPath, expectedClass)
    local asset = StaticFindObject(assetPath)
    if not valid(asset) then
        local package, assetName = assetPath:match("^(.+)%.([^%.]+)$")
        assert(package and assetName, "Unsupported presentation asset path")
        asset = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({
            PackageName=H.FindOrAddFName(package), AssetName=H.FindOrAddFName(assetName)})
    end
    assert(valid(asset) and path(asset) == assetPath, "Presentation asset unavailable: " .. assetPath)
    if expectedClass then assert(class(asset) == expectedClass, "Unexpected presentation asset type: " .. assetPath) end
    return asset
end

local function requireLocal(world, pc, engineValid, inspectionOnly, hostMode)
    local viewport = H.GetGameViewportClient()
    assert(engineValid(viewport), "Current viewport unavailable")
    local currentWorld, gameplay = viewport:GetWorld(), H.GetGameplayStatics()
    assert(engineValid(currentWorld) and engineValid(world) and same(currentWorld, world), "Presentation world changed")
    assert(engineValid(pc) and same(gameplay:GetPlayerController(world, 0), pc), "Presentation controller is not current local player")
    assert((hostMode and hasAdapterContext and adapterContext.validateHost(world, pc))
        or (not hostMode and ((world:GetFName():ToString() == "GameMapPractice" and not valid(world.NetDriver)
        and H.GetKismetSystemLibrary():IsStandalone(world))
        or (hasAdapterContext and adapterContext.validate(world, pc)))), "Presentation requires admitted local Practice")
    assert(class(pc) == "PlayerController_Practice_C" and pc:HasAuthority() and pc:IsLocalController()
        and same(pc:GetWorld(), world) and pc:IsInPracticeGameMode(), "Local Practice controller mismatch")
    local gs = gameplay:GetGameState(world)
    assert(engineValid(gs) and class(gs) == "GameState_Tutorial_C" and gs:HasAuthority()
        and gs.CurrentMatchPhase == 5, "Presentation requires native InGame readiness")
    local pawn, ps = pc.Pawn, pc.PlayerState
    assert(engineValid(pawn) and engineValid(ps), "Current local pawn/PlayerState unavailable")
    assert(same(pawn:GetWorld(), world) and same(ps:GetWorld(), world)
        and pawn:HasAuthority() and pawn:IsLocallyControlled()
        and ps:HasAuthority() and ps:IsLocalPlayer()
        and same(pawn.PlayerState, ps) and same(ps:GetPawn(), pawn), "Local presentation ownership mismatch")
    -- Inspection uses only the already loaded class and can observe a pawn
    -- during death/readiness transitions; it never loads or repairs content.
    local base
    if inspectionOnly then
        base = StaticFindObject(CHARACTER_BASE)
    else
        base = loadAsset(CHARACTER_BASE, "BlueprintGeneratedClass")
    end
    local mathLibrary = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
    assert(engineValid(base) and valid(mathLibrary) and mathLibrary:ClassIsChildOf(pawn:GetClass(), base), "Pawn does not inherit native Character_Base")
    assert(inspectionOnly or (not pawn:IsActorBeingDestroyed() and pawn:IsFullyInitialized()
        and not pawn:IsDead()), "Current local character is not ready")
    return pawn, ps
end

local function coreSpawnPads(world, pc, hide, hostMode)
    local engineValid = nativeValidity()
    requireLocal(world, pc, engineValid, true, hostMode)
    local gameplay = H.GetGameplayStatics()
    local gs = gameplay:GetGameState(world)
    local terrain = gs.CurrentTerrainData
    local hostAdapter = hasAdapterContext and (hostMode and adapterContext.validateHost(world, pc)
        or (not hostMode and adapterContext.validate(world, pc)))
    assert(engineValid(terrain) and (hostAdapter or terrain.StreamingId:ToString() == "MapAhtenCity"), "Unexpected Core-spawn terrain")
    local stream = gameplay:GetStreamingLevel(world, terrain.StreamingId)
    assert(engineValid(stream) and stream:IsLevelLoaded() and stream:IsLevelVisible()
        and not stream:IsStreamingStatePending()
        and (hostAdapter or stream:GetWorldAssetPackageFName():ToString() == AHTEN_PACKAGE),
        "Core-spawn terrain is not ready")
    local level = stream:GetLoadedLevel()
    assert(engineValid(level) and engineValid(level.OwningWorld) and same(level.OwningWorld, world),
        "Core-spawn level owner mismatch")
    local spawnClass = StaticFindObject(CORE_SPAWN_CLASS)
    assert(engineValid(spawnClass) and class(spawnClass) == "BlueprintGeneratedClass", "Core-spawn class unavailable")
    local tag, candidates = H.FindOrAddFName("RockSpawn"), {}
    -- A streamed actor's GetWorld may follow its level outer; use the loaded
    -- level and its OwningWorld. Preflight all three before changing any pad.
    for _, actor in ipairs(FindAllOf("RockSpawn_Blueprint_C") or {}) do
        if engineValid(actor) and not actor:IsActorBeingDestroyed() and same(actor:GetClass(), spawnClass)
            and same(actor:GetLevel(), level) then
            assert(actor:HasAuthority() and actor:ActorHasTag(tag), "Unexpected Core-spawn marker")
            assert(type(actor.bHidden) == "boolean", "Core-spawn hidden flag unavailable")
            candidates[#candidates + 1] = actor
        end
    end
    assert((hostAdapter and #candidates <= 16) or #candidates == 3, "Unexpected native Core-spawn marker count")
    local setHidden = hide and StaticFindObject("/Script/Engine.Actor:SetActorHiddenInGame") or nil
    assert(not hide or (engineValid(setHidden) and class(setHidden) == "Function"), "Native actor visibility setter unavailable")
    local report = {count=#candidates, hiddenBefore=0, hidden=0, changed=0, tagged=0}
    for _, actor in ipairs(candidates) do
        assert(engineValid(actor) and not actor:IsActorBeingDestroyed() and same(actor:GetLevel(), level),
            "Core-spawn marker changed during visibility sync")
        if actor.bHidden then report.hiddenBefore = report.hiddenBefore + 1 end
        if hide and not actor.bHidden then
            -- Native InGame's shrink-finished state. Keep the native actor,
            -- transform and tags; do not replay BeginPlay or client timelines.
            -- See docs/engine/rock-and-strike.md#core-spawn-pad-visibility-in-standalone-practice.
            setHidden(actor, true)
            report.changed = report.changed + 1
        end
        assert(engineValid(actor) and not actor:IsActorBeingDestroyed() and actor:ActorHasTag(tag),
            "Core-spawn marker identity/tag changed")
        report.tagged = report.tagged + 1
        if actor.bHidden then report.hidden = report.hidden + 1 end
    end
    requireLocal(world, pc, engineValid, true, hostMode)
    assert(not hide or report.hidden == report.count, "Core-spawn visibility readback failed")
    return report
end

local function skinManagerTarget(pawn, engineValid)
    local skin, manager, mesh = pawn:GetSkinData(), pawn.SkinDataManager, pawn.Mesh
    assert(engineValid(skin) and engineValid(manager) and engineValid(mesh), "Native skin-manager target unavailable")
    assert(class(manager) == "PMSkinDataManagerComponent" and same(manager:GetOwner(), pawn)
        and same(mesh:GetOwner(), pawn), "Native skin-manager component owner mismatch")
    return skin, manager, mesh
end

local function inspectSkinParts(pawn, skin, mesh, engineValid)
    local report = {skinManagerPartsDeclared=0, skinManagerPartsResolved=0, skinManagerPartsWithMesh=0,
        skinManagerPartsVisible=0, skinManagerPartDetails=""}
    local details = {}
    -- Only map keys cross Lua. Do not copy a skin's soft-reference or struct
    -- values: native InitData resolves those within the game's own layouts.
    for _, group in ipairs(skinPartGroups) do
        local keys = {}
        local map = skin[group.field]
        assert(#map <= MAX_SKIN_PARTS, "Skin part map exceeds inspection bound")
        map:ForEach(function(key)
            local name = key:get():ToString()
            assert(type(name) == "string", "Skin part key is not an FName string")
            keys[#keys+1] = name
            assert(#keys <= MAX_SKIN_PARTS, "Skin part iteration exceeds inspection bound")
        end)
        table.sort(keys)
        for _, name in ipairs(keys) do
            local output = {}
            local found = pawn[group.getter](pawn, H.FindOrAddFName(name), output)
            assert(type(found) == "boolean", "Native skin part getter did not return bool")
            report.skinManagerPartsDeclared = report.skinManagerPartsDeclared + 1
            local detail = group.kind .. ":" .. name .. " found=" .. tostring(found)
            if found then
                local component = output[group.out]
                assert(engineValid(component) and same(component:GetOwner(), pawn), "Native skin part owner/readback mismatch")
                local asset
                if group.kind == "static" then asset = component.StaticMesh
                else asset = component:GetSkeletalMeshAsset() end
                local visible = component:IsVisible()
                report.skinManagerPartsResolved = report.skinManagerPartsResolved + 1
                if engineValid(asset) then report.skinManagerPartsWithMesh = report.skinManagerPartsWithMesh + 1 end
                if visible then report.skinManagerPartsVisible = report.skinManagerPartsVisible + 1 end
                detail = detail .. " mesh=" .. (engineValid(asset) and path(asset) or "none")
                    .. " visible=" .. tostring(visible) .. " root_attached=" .. tostring(same(component:GetAttachParent(), mesh))
                    .. " socket=" .. component:GetAttachSocketName():ToString()
            end
            details[#details+1] = detail
        end
    end
    -- Absent shadow/outline or intentionally empty authored entries are an
    -- observation, not grounds for a replacement mesh or visibility override.
    report.skinManagerPartDetails = table.concat(details, "; ")
    return report
end

local function restoreMeshVisibility(record, pawn, mesh, engineValid, requireCurrentTarget)
    if record.visibilityAttempted then
        assert(record.visibilityReturned, "Main-mesh visibility was attempted without confirmed return; not retried")
        return record.visibilityResult
    end
    local function desiredVisible()
        requireCurrentTarget()
        local alwaysHidden = mesh:ComponentHasTag(pawn.AlwaysHiddenTag)
        requireCurrentTarget()
        local localVisible = pawn:GetCurrentLocalVisibility()
        requireCurrentTarget()
        assert(type(localVisible) == "boolean" and type(alwaysHidden) == "boolean"
            and type(pawn.bMeshVisibility) == "boolean" and type(pawn.bHidden) == "boolean",
            "Native main-mesh visibility state unavailable")
        return localVisible and pawn.bMeshVisibility and not pawn.bHidden and not alwaysHidden
    end
    -- InitData installs mesh/animation/parts but leaves Vyce's authored hidden
    -- main component intact. Reproduce only the root-component visibility slice
    -- from PMCharacter 141EF97F0 / 141EEFE10, using its current native intent.
    -- Children, actor visibility, stealth state, animation and ticking stay native.
    if not desiredVisible() then return "native-hidden" end
    local visible = mesh:IsVisible()
    requireCurrentTarget()
    assert(type(mesh.bHiddenInGame) == "boolean" and type(visible) == "boolean",
        "Main-mesh visibility readback unavailable")
    if not desiredVisible() then return "native-hidden" end
    if not mesh.bHiddenInGame and visible then
        record.visibilityAttempted, record.visibilityReturned, record.visibilityResult = true, true, "already-visible"
        return record.visibilityResult
    end
    local setHidden = StaticFindObject("/Script/Engine.SceneComponent:SetHiddenInGame")
    local setVisible = StaticFindObject("/Script/Engine.SceneComponent:SetVisibility")
    assert(engineValid(setHidden) and class(setHidden) == "Function"
        and engineValid(setVisible) and class(setVisible) == "Function", "Native main-mesh visibility setters unavailable")
    if not desiredVisible() then return "native-hidden" end
    record.visibilityAttempted, record.visibilityReturned = true, false -- Latch before native dispatch.
    if mesh.bHiddenInGame then setHidden(mesh, false, false) end
    if desiredVisible() then
        visible = mesh:IsVisible()
        requireCurrentTarget()
        if not desiredVisible() then
            record.visibilityReturned, record.visibilityResult = true, "native-state-changed"
            return record.visibilityResult
        end
        if not visible then setVisible(mesh, true, false) end
        if desiredVisible() then
            visible = mesh:IsVisible()
            requireCurrentTarget()
            if desiredVisible() then
                assert(mesh.bHiddenInGame == false and visible == true, "Main-mesh visibility correction did not apply")
                record.visibilityResult = "restored"
            else record.visibilityResult = "native-state-changed" end
        else record.visibilityResult = "native-state-changed" end
    else record.visibilityResult = "native-state-changed" end
    record.visibilityReturned = true
    return record.visibilityResult
end

local function restoreMeshScale(record, pawn, mesh, engineValid, requireCurrentTarget)
    if record.meshScaleResult then return record.meshScaleResult end
    assert(not record.meshScaleAttempted, "Mesh scale dispatch did not finish; not retried")
    requireCurrentTarget()
    assert(type(pawn.DidMeshAdjustment) == "boolean", "Native mesh adjustment state unavailable")
    if pawn.DidMeshAdjustment then return "native-adjusted" end
    local platformFn = StaticFindObject("/Script/OdyUtils.OdyUtilsStatics:GetPlatformType")
    local platformLibrary = StaticFindObject("/Script/OdyUtils.Default__OdyUtilsStatics")
    local setter = StaticFindObject("/Script/Engine.SceneComponent:SetRelativeScale3D")
    assert(engineValid(platformFn) and class(platformFn) == "Function" and engineValid(platformLibrary)
        and engineValid(setter) and class(setter) == "Function", "Native mesh scale functions unavailable")
    local platform = platformFn(platformLibrary)
    requireCurrentTarget()
    -- Character_Base.AdjustMeshScale: PC=0, Mobile=1 and Nintendo=2.
    -- Its other platform branches deliberately do nothing. Read current pawn
    -- multipliers rather than copying base defaults into every character.
    local multiplier
    if platform == 0 then multiplier = pawn.PCMeshMult
    elseif platform == 1 or platform == 2 then multiplier = pawn.MobileMeshMult
    else return "native-platform-skip" end
    local function positive(value)
        return type(value) == "number" and value > 0 and value < math.huge
    end
    local scale = mesh.RelativeScale3D
    assert(positive(multiplier) and scale and positive(scale.X) and positive(scale.Y) and positive(scale.Z),
        "Native mesh multiplier/relative scale unavailable")
    local desired = {X=scale.X*multiplier, Y=scale.Y*multiplier, Z=scale.Z*multiplier}
    assert(positive(desired.X) and positive(desired.Y) and positive(desired.Z), "Mesh scale overflow")
    requireCurrentTarget()
    if pawn.DidMeshAdjustment then return "native-adjusted" end
    record.meshScaleAttempted = true
    -- Restore only the excluded cosmetic tail at the existing skin-readiness
    -- edge. Actor/capsule scale and gameplay size remain native. The shipping
    -- flag prevents double multiplication across subsequent refresh/skin edges.
    setter(mesh, desired)
    requireCurrentTarget()
    local actual = mesh.RelativeScale3D
    assert(math.abs(actual.X-desired.X) < 0.0001 and math.abs(actual.Y-desired.Y) < 0.0001
        and math.abs(actual.Z-desired.Z) < 0.0001, "Mesh scale readback differs")
    pawn.DidMeshAdjustment = true
    record.meshScaleResult, record.meshScaleError = "restored", nil
    return record.meshScaleResult
end

local function restoreSkinManager(world, pc, pawn, ps, engineValid, hostMode, currentTarget)
    local function requireTarget()
        if currentTarget then
            assert(hostMode == true, "Remote skin manager requires explicit host admission")
            return currentTarget()
        end
        return requireLocal(world, pc, engineValid, false, hostMode)
    end
    local skin, manager, mesh = skinManagerTarget(pawn, engineValid)
    local scope = tostring(world:GetAddress()) .. "|" .. world:GetFullName()
        .. "|" .. tostring(pc:GetAddress()) .. "|" .. pc:GetFullName()
    if skinScope ~= scope then skinScope, skinTargets, skinTargetCount = scope, {}, 0 end
    local key = tostring(pawn:GetAddress()) .. "|" .. pawn:GetFullName()
        .. "|" .. tostring(skin:GetAddress()) .. "|" .. skin:GetFullName()
        .. "|" .. tostring(manager:GetAddress()) .. "|" .. manager:GetFullName()
        .. "|" .. tostring(mesh:GetAddress()) .. "|" .. mesh:GetFullName()
    local record, initializedNow = skinTargets[key], false
    if record then
        assert(record.returned, "Skin-manager initialization was already attempted without confirmed return; not retried")
    else
        assert(skinTargetCount < MAX_SKIN_TARGETS, "Skin-manager target bound reached; return and re-enter Practice")
        local kismet = H.GetKismetSystemLibrary()
        local gameplay = StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        local init = StaticFindObject("/Script/Prometheus.PMSkinDataManagerComponent:InitData")
        assert(engineValid(gameplay) and valid(init) and class(init) == "Function", "Native skin-manager initialization unavailable")
        local shadowQuality = kismet:GetConsoleVariableIntValue("pm.CharacterShadowQuality")
        local outlineQuality = kismet:GetConsoleVariableIntValue("pm.CharacterOutlineQuality")
        assert(type(shadowQuality) == "number" and type(outlineQuality) == "number"
            and type(pawn.bShowShadows) == "boolean" and type(pawn.bShowOutlines) == "boolean", "Native skin graphics flags unavailable")
        local shadow = shadowQuality > 0 and pawn.bShowShadows
        local outline = outlineQuality > 0 and pawn.bShowOutlines
        local category = gameplay:GetGameLoadCategory(pawn)
        assert(category == 1, "Skin-manager initialization requires native InGame load category")
        local currentPawn, currentPS = requireTarget()
        local currentSkin, currentManager, currentMesh = skinManagerTarget(currentPawn, engineValid)
        assert(same(currentPawn, pawn) and same(currentPS, ps) and same(currentSkin, skin)
            and same(currentManager, manager) and same(currentMesh, mesh), "Skin-manager target changed before initialization")
        record = {returned=false, shadow=shadow, outline=outline, category=category}
        skinTargets[key], skinTargetCount = record, skinTargetCount+1 -- Latch before native dispatch.
        -- HandleSkinDataChanged141EE1384-13F3 client slice. Authority only
        -- installs the base mesh/anim and skips this manager. Native InitData
        -- owns loading, rebuilding, attachment, authored visibility and cleanup.
        -- Do not replay HandleSkinDataChanged/OnSkinInitialized/PossessedBy.
        -- See docs/learnings/local-practice-authority-missing-bootstrap.md.
        init(manager, skin, mesh, shadow, outline, nil, category)
        record.returned, initializedNow = true, true
    end
    local function requireCurrentTarget()
        local currentPawn, currentPS = requireTarget()
        local currentSkin, currentManager, currentMesh = skinManagerTarget(currentPawn, engineValid)
        assert(same(currentPawn, pawn) and same(currentPS, ps) and same(currentSkin, skin)
            and same(currentManager, manager) and same(currentMesh, mesh), "Skin-manager target changed after initialization")
        return currentPawn, currentSkin, currentMesh
    end
    requireCurrentTarget()
    local visibilityResult = restoreMeshVisibility(record, pawn, mesh, engineValid, requireCurrentTarget)
    local scaleResult = record.meshScaleError
    if not scaleResult then
        local scaleOK
        scaleOK, scaleResult = pcall(restoreMeshScale, record, pawn, mesh, engineValid, requireCurrentTarget)
        if not scaleOK then record.meshScaleError = tostring(scaleResult) end
    end
    local currentPawn, currentSkin, currentMesh = requireCurrentTarget()
    local report = inspectSkinParts(currentPawn, currentSkin, currentMesh, engineValid)
    report.skinManagerMeshVisibility = visibilityResult
    report.skinManagerMeshScale = record.meshScaleError and "unavailable" or scaleResult
    report.skinManagerMeshScaleError = record.meshScaleError
    report.skinManagerInitializedNow, report.skinManagerInitReturned = initializedNow, record.returned
    report.skinManagerShadow, report.skinManagerOutline, report.skinManagerCategory = record.shadow, record.outline, record.category
    return report
end

local function helpers(world, engineValid)
    local result = {}
    -- Several logic mods share ModActor_C; short-name lookup is insufficient.
    for _, actor in ipairs(FindAllOf("Actor") or {}) do
        if engineValid(actor) and path(actor:GetClass()) == helperPath() and same(actor:GetWorld(), world) then
            result[#result + 1] = actor
        end
    end
    return result
end

local function resolveHelper(world, pc, engineValid, hostMode, guestMode)
    local actors = helpers(world, engineValid)
    assert(#actors <= 1, "Duplicate presentation helpers require inspection")
    local actor = actors[1]
    if not actor then
        local blueprintClass = loadAsset(helperPath(), "BlueprintGeneratedClass")
        assert(valid(StaticFindObject(helperPath() .. ":ResolveNameplateClass")), "Cooked nameplate resolver method unavailable")
        local transform = {Translation={X=0.0,Y=0.0,Z=0.0},
            Rotation={X=0.0,Y=0.0,Z=0.0,W=1.0}, Scale3D={X=1.0,Y=1.0,Z=1.0}}
        local gameplay = H.GetGameplayStatics()
        actor = gameplay:BeginDeferredActorSpawnFromClass(world, blueprintClass, transform, 1, pc)
        assert(engineValid(actor), "Presentation helper deferred spawn failed")
        gameplay:FinishSpawningActor(actor, transform)
        actors = helpers(world, engineValid)
        assert(#actors == 1 and same(actors[1], actor), "Presentation helper spawn inventory mismatch")
    end
    assert(engineValid(actor) and path(actor:GetClass()) == helperPath() and same(actor:GetWorld(), world)
        and actor:HasAuthority() and actor.bReplicates == false and not actor:IsActorTickEnabled(),
        "Presentation helper class/world/inactive contract mismatch")
    if guestMode then adapterContext.admitGuestHelper(actor, world, pc)
    elseif hostMode then adapterContext.admitHostHelper(actor, world, pc)
    elseif hasAdapterContext then adapterContext.admitHelper(actor, world, pc) end
    return actor
end

local function validateWidget(widget, widgetClass, world, pc, ps, engineValid)
    assert(engineValid(widget) and same(widget:GetClass(), widgetClass), "Existing nameplate class differs from actual skin; preserved")
    assert(same(widget:GetWorld(), world) and same(widget:GetOwningPlayer(), pc), "Nameplate local player/world mismatch; preserved")
    local owner = widget:GetNetOwnerBasePlayerState()
    assert(engineValid(owner) and same(owner, ps), "Existing nameplate PlayerState owner mismatch; preserved")
end

local function inspectNameplate(pawn, ps, world, pc, engineValid)
    local report = {componentValid=false, widgetValid=false, widgetClass="none", widgetClassPath="none"}
    local component = pawn.CharacterNameplate
    if not engineValid(component) then return report end
    assert(class(component) == "WidgetComponent" and same(component:GetOwner(), pawn)
        and same(component:GetWorld(), world), "Inspected nameplate component owner/world mismatch")
    report.componentValid = true
    report.componentVisible = component:IsVisible()
    report.componentHiddenInGame = component.bHiddenInGame
    report.componentWidgetSpace = component:GetWidgetSpace()
    report.componentDrawAtDesiredSize = component:GetDrawAtDesiredSize()
    local widget = component:GetUserWidgetObject()
    if not engineValid(widget) then return report end
    report.widgetValid = true
    report.widgetClass = class(widget)
    report.widgetClassPath = path(widget:GetClass())
    report.widgetVisibility = widget:GetVisibility()
    report.widgetRenderOpacity = widget:GetRenderOpacity()
    local ownerPC, ownerPS = widget:GetOwningPlayer(), widget:GetNetOwnerBasePlayerState()
    report.widgetOwnerPCMatches = engineValid(ownerPC) and same(ownerPC, pc)
    report.widgetNetOwnerPSMatches = engineValid(ownerPS) and same(ownerPS, ps)
    return report
end

local function inspect(world, pc, hostMode)
    local engineValid = nativeValidity()
    local pawn, ps = requireLocal(world, pc, engineValid, true, hostMode)
    local report = inspectNameplate(pawn, ps, world, pc, engineValid)
    report.pawn, report.pawnClass = pawn:GetAddress(), class(pawn)
    report.pawnInitialized, report.pawnDead = pawn:IsFullyInitialized(), pawn:IsDead()
    local skin, _, mesh = skinManagerTarget(pawn, engineValid)
    for key, value in pairs(inspectSkinParts(pawn, skin, mesh, engineValid)) do report[key] = value end
    return report
end

-- A bounded read-only observation of the main mesh, separate from the skin
-- attachment counts above. Call only at a presentation edge or explicit F6;
-- missing optional fields must not conceal the remaining observations.
local function inspectMesh(world, pc, hostMode)
    local engineValid = nativeValidity()
    local pawn, ps = requireLocal(world, pc, engineValid, true, hostMode)
    local mesh, skin = pawn.Mesh, pawn:GetSkinData()
    local meshClass = StaticFindObject("/Script/Engine.SkeletalMeshComponent")
    assert(engineValid(mesh) and engineValid(meshClass) and mesh:IsA(meshClass)
        and same(mesh:GetOwner(), pawn) and same(mesh:GetWorld(), world)
        and not pawn:IsActorBeingDestroyed(), "Current main mesh ownership unavailable")
    local report = {pawn=path(pawn), mesh=path(mesh)}
    local function read(key, getter)
        local ok, value = pcall(getter)
        local kind = type(value)
        if ok and (kind == "string" or kind == "number" or kind == "boolean") then report[key]=value
        else report[key]="unavailable" end
    end
    local function objectName(object) return engineValid(object) and path(object) or "none" end
    read("skin", function() return objectName(skin) end)
    read("asset", function() return objectName(mesh:GetSkeletalMeshAsset()) end)
    read("anim_class", function() return objectName(mesh.AnimClass) end)
    read("mode", function() return mesh:GetAnimationMode() end)
    read("visible", function() return mesh:IsVisible() end)
    read("hidden", function() return mesh.bHiddenInGame end)
    read("actor_hidden", function() return pawn.bHidden end)
    read("native_mesh_visible", function() return pawn.bMeshVisibility end)
    read("local_visible", function() return pawn:GetCurrentLocalVisibility() end)
    read("always_hidden", function() return mesh:ComponentHasTag(pawn.AlwaysHiddenTag) end)
    read("tick", function() return mesh:IsComponentTickEnabled() end)
    for key, field in pairs({pause="bPauseAnims", no_skeleton_update="bNoSkeletonUpdate",
        autonomous_pose_only="bOnlyAllowAutonomousTickPose", rate="GlobalAnimRateScale",
        visibility_tick="VisibilityBasedAnimTickOption", update_rate_optimization="bEnableUpdateRateOptimizations"}) do
        read(key, function() return mesh[field] end)
    end
    local anim
    read("anim_instance", function() anim=mesh:GetAnimInstance(); return objectName(anim) end)
    local function requireAnim()
        assert(engineValid(anim) and same(mesh:GetAnimInstance(), anim)
            and same(anim:GetOwningComponent(), mesh) and same(anim:GetOwningActor(), pawn),
            "Animation instance does not own current main mesh")
    end
    read("anim_owned", function() requireAnim(); return true end)
    read("anim_instance_class", function() requireAnim(); return objectName(anim:GetClass()) end)
    read("montage", function() requireAnim(); return objectName(anim:GetCurrentActiveMontage()) end)
    local function requirePMAnim()
        requireAnim()
        local base = StaticFindObject("/Script/Prometheus.PMAnimInstance")
        assert(engineValid(base) and anim:IsA(base), "Current animation instance is not PMAnimInstance")
    end
    read("speed", function() requirePMAnim(); return anim.Speed end)
    read("special_movement", function() requirePMAnim(); return anim.bSpecialMovementEnabled end)
    local materialCount
    read("material_count", function()
        materialCount=mesh:GetNumMaterials()
        assert(type(materialCount)=="number" and materialCount>=0 and materialCount<=256
            and materialCount==math.floor(materialCount), "Unexpected material count")
        return materialCount
    end)
    if type(report.material_count)=="number" then
        for index=0,math.min(materialCount,2)-1 do
            read("material"..index, function() return objectName(mesh:GetMaterial(index)) end)
        end
    end
    local currentPawn, currentPS = requireLocal(world, pc, engineValid, true, hostMode)
    assert(same(currentPawn,pawn) and same(currentPS,ps) and engineValid(mesh)
        and same(pawn.Mesh,mesh) and same(mesh:GetOwner(),pawn) and same(mesh:GetWorld(),world)
        and not pawn:IsActorBeingDestroyed()
        and ((not engineValid(skin) and not engineValid(pawn:GetSkinData())) or same(pawn:GetSkinData(),skin)),
        "Character or main mesh changed during diagnostic observation")
    return report
end

local function nameplateComponent(pawn, world, engineValid)
    local component = pawn.CharacterNameplate
    assert(engineValid(component) and class(component) == "WidgetComponent"
        and same(component:GetOwner(), pawn) and same(component:GetWorld(), world), "Nameplate component owner/world mismatch")
    return component
end

-- One native attachment sequence for both the current local pawn and admitted
-- bots. The local PC is the viewer/UMG owner; ps is the character's net owner.
local function attachNameplate(component, widgetClass, world, pc, ps, engineValid)
    local widget = component:GetUserWidgetObject()
    local created = not engineValid(widget)
    if created then
        local library = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
        assert(engineValid(library), "Widget creation library unavailable")
        widget = library:Create(pc, widgetClass, pc)
        assert(engineValid(widget) and same(widget:GetClass(), widgetClass)
            and same(widget:GetOwningPlayer(), pc), "Actual skin nameplate creation failed")
        component:SetWidgetSpace(1) -- EWidgetSpace::Screen, same native cosmetic branch.
        component:SetDrawAtDesiredSize(true)
        component:SetWidget(widget)
        widget:SetNetOwnerPlayerState(ps) -- Native OdyWidget setter, not its BP event.
    else
        validateWidget(widget, widgetClass, world, pc, ps, engineValid)
        if component:GetWidgetSpace() ~= 1 then component:SetWidgetSpace(1) end
        if not component:GetDrawAtDesiredSize() then component:SetDrawAtDesiredSize(true) end
    end
    validateWidget(widget, widgetClass, world, pc, ps, engineValid)
    assert(same(component:GetUserWidgetObject(), widget) and component:GetWidgetSpace() == 1
        and component:GetDrawAtDesiredSize(), "Nameplate attachment/space readback failed")
    return created
end

local function colorValues(value)
    local result = {R=value.R, G=value.G, B=value.B, A=value.A}
    for _, key in ipairs({"R", "G", "B", "A"}) do
        local scalar = result[key]
        assert(type(scalar) == "number" and scalar == scalar and math.abs(scalar) < math.huge, "Invalid native team color")
    end
    return result
end

local function sameColor(a, b)
    for _, key in ipairs({"R", "G", "B", "A"}) do
        if math.abs(a[key] - b[key]) > 0.0001 then return false end
    end
    return true
end

local function refreshRing(ring, material, nativeColor, engineValid)
    local color = colorValues(nativeColor)
    local dynamic = ring:GetMaterial(0)
    local created = not (engineValid(dynamic) and class(dynamic) == "MaterialInstanceDynamic"
        and same(dynamic:GetBaseMaterial(), material) and same(dynamic:GetOuter(), ring))
    if created then dynamic = ring:CreateDynamicMaterialInstance(0, material, H.FindOrAddFName("None")) end
    assert(engineValid(dynamic) and class(dynamic) == "MaterialInstanceDynamic"
        and same(dynamic:GetBaseMaterial(), material) and same(dynamic:GetOuter(), ring), "Ring material contract mismatch")
    local parameter = H.FindOrAddFName("Color")
    local changed = not sameColor(colorValues(dynamic:K2_GetVectorParameterValue(parameter)), color)
    if changed then dynamic:SetVectorParameterValue(parameter, nativeColor) end
    if not same(ring:GetMaterial(0), dynamic) then ring:SetMaterial(0, dynamic) end
    assert(same(ring:GetMaterial(0), dynamic)
        and sameColor(colorValues(dynamic:K2_GetVectorParameterValue(parameter)), color), "Ring material/color readback failed")
    return created, changed
end

local function actorInWorld(actor, world, engineValid)
    if not engineValid(actor) then return false end
    local level = actor:GetLevel()
    if not engineValid(level) then return false end
    local owner = level.OwningWorld
    return engineValid(owner) and same(owner, world)
end

local function inspectBot(ps, world, pc, engineValid)
    assert(actorInWorld(ps, world, engineValid) and ps:HasAuthority()
        and not ps:IsLocalPlayer(), "Bot PlayerState world/local-authority mismatch")
    local report = {playerState=ps:GetAddress(), team=ps.AssignedTeam,
        relation=ps:GetRelationshipToLocalPlayer(), isBot=ps:IsABot(), localPlayer=ps:IsLocalPlayer(),
        ready=false, pawn=0, pawnClass="none", ringValid=false, materialClass="none"}
    local color = colorValues(ps:GetTeamColor())
    report.teamColorR, report.teamColorG, report.teamColorB, report.teamColorA = color.R, color.G, color.B, color.A
    if not report.isBot then report.pending="nonlocal PlayerState is not a native bot" return report end
    if report.team ~= 1 and report.team ~= 2 then report.pending="native bot team not assigned" return report end
    local pawn = ps:GetPawn()
    if not engineValid(pawn) then report.pending="pawn unavailable" return report end
    report.pawn, report.pawnClass = pawn:GetAddress(), class(pawn)
    local base = StaticFindObject(CHARACTER_BASE)
    local mathLibrary = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
    assert(engineValid(base) and engineValid(mathLibrary)
        and mathLibrary:ClassIsChildOf(pawn:GetClass(), base), "Bot pawn does not inherit Character_Base")
    if not actorInWorld(pawn, world, engineValid) or not pawn:HasAuthority()
        or not same(pawn.PlayerState, ps) then report.pending="pawn ownership not ready" return report end
    report.botControlled = pawn:IsBotControlled()
    local controller = pawn:GetController()
    local aiClass = StaticFindObject("/Script/Prometheus.PMAIController")
    if not engineValid(controller) or not engineValid(aiClass)
        or not mathLibrary:ClassIsChildOf(controller:GetClass(), aiClass)
        or not actorInWorld(controller, world, engineValid) or not controller:HasAuthority()
        or not report.botControlled or not same(controller.PlayerState, ps)
        or not same(controller:K2_GetPawn(), pawn) or not same(ps:GetOwner(), controller) then
        report.pending="AI controller ownership not ready" return report
    end
    report.controllerClass, report.controller = class(controller), controller:GetAddress()
    report.initialized, report.dead = pawn:IsFullyInitialized(), pawn:IsDead()
    for key, value in pairs(inspectNameplate(pawn, ps, world, pc, engineValid)) do report[key] = value end
    local ring = pawn.TeamIndicator
    if not engineValid(ring) then report.pending="ring unavailable" return report end
    assert(same(ring:GetOwner(), pawn) and same(ring:GetWorld(), world), "Bot ring owner/world mismatch")
    report.ringValid, report.ring = true, ring:GetAddress()
    local dynamic = ring:GetMaterial(0)
    if engineValid(dynamic) then
        report.materialClass, report.materialPath = class(dynamic), path(dynamic)
        local baseMaterial = dynamic:GetBaseMaterial()
        report.baseMaterialPath = engineValid(baseMaterial) and path(baseMaterial) or "none"
        report.ringOwnedMID = class(dynamic) == "MaterialInstanceDynamic" and same(dynamic:GetOuter(), ring)
        if class(dynamic) == "MaterialInstanceDynamic" and report.baseMaterialPath == RING_MATERIAL then
            local actual = colorValues(dynamic:K2_GetVectorParameterValue(H.FindOrAddFName("Color")))
            report.materialColorR, report.materialColorG, report.materialColorB, report.materialColorA = actual.R, actual.G, actual.B, actual.A
            report.colorMatchesTeam = sameColor(actual, color)
        end
    end
    report.ready = report.initialized and not report.dead and report.componentValid
    if not report.componentValid then report.pending="nameplate component unavailable"
    elseif not report.ready then report.pending="pawn initialization/death transition" end
    return report
end

local function botInventory(world, pc, engineValid, hostMode)
    local _, localPS = requireLocal(world, pc, engineValid, true, hostMode)
    local gs = H.GetGameplayStatics():GetGameState(world)
    local count = gs.PlayerArray:GetArrayNum()
    assert(count <= MAX_INSPECTED_ROSTER, "Practice roster exceeds bounded presentation inventory")
    local psClass = StaticFindObject("/Script/Prometheus.PMPlayerState")
    local mathLibrary = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
    assert(engineValid(psClass) and engineValid(mathLibrary), "Native bot roster schema unavailable")
    local result = {localTeam=localPS.AssignedTeam, count=0, readyCount=0, pendingCount=0, nonBotCount=0, bots={}}
    local candidates, seen = {}, {}
    for index=1,count do
        local ps = gs.PlayerArray[index]
        if type(ps) == "userdata" then
            local ok, value = pcall(function() return ps:get() end)
            if ok then ps = value end
        end
        if engineValid(ps) and mathLibrary:ClassIsChildOf(ps:GetClass(), psClass)
            and not same(ps, localPS) and actorInWorld(ps, world, engineValid)
            and ps:HasAuthority() and not ps:IsLocalPlayer() then
            local address = ps:GetAddress()
            assert(not seen[address], "Duplicate native bot PlayerState in roster")
            seen[address] = true
            local report = inspectBot(ps, world, pc, engineValid)
            result.bots[#result.bots+1] = report
            candidates[#candidates+1] = ps -- This call only; no UObject is returned publicly.
            result.count = result.count+1
            if not report.isBot then result.nonBotCount=result.nonBotCount+1 end
            if report.ready then result.readyCount=result.readyCount+1
            elseif report.isBot then result.pendingCount=result.pendingCount+1 end
        end
    end
    return result, candidates
end

local function inspectBots(world, pc, hostMode)
    local report = botInventory(world, pc, nativeValidity(), hostMode)
    return report
end

local function refreshBots(world, pc, hostMode)
    local engineValid = nativeValidity()
    local result, candidates = botInventory(world, pc, engineValid, hostMode)
    result.appliedCount, result.nameplatesCreated, result.skinManagersInitialized = 0, 0, 0
    if result.readyCount == 0 then return result end
    local material = loadAsset(RING_MATERIAL, "Material")
    local helper = resolveHelper(world, pc, engineValid, hostMode)
    assert(valid(StaticFindObject(helperPath() .. ":ResolveBotNameplateClass")), "Cooked bot nameplate resolver unavailable")
    for index, ps in ipairs(candidates) do
        if result.bots[index].ready then
            -- Re-read native identity before and after class loading, then use
            -- the local viewer PC and the bot's own PS. Teams stay native.
            requireLocal(world, pc, engineValid, true, hostMode)
            local before = inspectBot(ps, world, pc, engineValid)
            assert(before.ready and before.pawn == result.bots[index].pawn, "Bot changed during presentation preparation")
            local pawn = ps:GetPawn()
            local skin = pawn:GetSkinData()
            assert(engineValid(skin), "Native bot skin unavailable")
            local function currentBot()
                requireLocal(world, pc, engineValid, false, hostMode)
                assert(engineValid(pawn) and not pawn:IsActorBeingDestroyed()
                    and engineValid(ps) and not ps:IsActorBeingDestroyed(), "Bot presentation target is retiring")
                local roster = H.GetGameplayStatics():GetGameState(world).PlayerArray
                local count, present = roster:GetArrayNum(), false
                assert(count <= MAX_INSPECTED_ROSTER, "Bot roster changed beyond inspection bound")
                for slot=1,count do
                    local member = roster[slot]
                    if type(member) == "userdata" then
                        local ok, value = pcall(function() return member:get() end)
                        if ok then member = value end
                    end
                    if same(member, ps) then present = true end
                end
                assert(present, "Bot left the current native roster")
                local now = inspectBot(ps, world, pc, engineValid)
                assert(now.ready and now.pawn == before.pawn and now.controller == before.controller
                    and now.team == before.team and same(ps:GetPawn(), pawn) and same(pawn:GetSkinData(), skin),
                    "Bot changed during skin-manager preparation")
                return pawn, ps
            end
            -- Authority skips the same native skin-manager and PC mesh-size
            -- tail for AI pawns as for human pawns. Reuse that cosmetic slice,
            -- with fresh native-bot/AI ownership checks at every boundary.
            local skinReport = restoreSkinManager(world, pc, pawn, ps, engineValid, true, currentBot)
            currentBot()
            local widgetClass = helper:ResolveBotNameplateClass(pawn)
            assert(engineValid(widgetClass), "Actual bot skin nameplate class did not resolve; no fallback used")
            local prepared = inspectBot(ps, world, pc, engineValid)
            assert(prepared.ready and prepared.pawn == before.pawn and prepared.controller == before.controller
                and prepared.team == before.team and same(pawn:GetSkinData(), skin), "Bot changed during skin resolution")
            requireLocal(world, pc, engineValid, true, hostMode)
            local component = nameplateComponent(pawn, world, engineValid)
            local nameplateCreated = attachNameplate(component, widgetClass, world, pc, ps, engineValid)
            local attached = inspectBot(ps, world, pc, engineValid)
            assert(attached.ready and attached.pawn == before.pawn and attached.controller == before.controller
                and attached.team == before.team, "Bot changed during nameplate notification")
            local created, changed = refreshRing(pawn.TeamIndicator, material, ps:GetTeamColor(), engineValid)
            local after = inspectBot(ps, world, pc, engineValid)
            assert(after.ready and after.pawn == before.pawn and after.team == before.team
                and after.colorMatchesTeam == true and after.widgetValid and after.widgetOwnerPCMatches
                and after.widgetNetOwnerPSMatches and after.widgetClassPath == path(widgetClass), "Bot nameplate/team-color readback failed")
            after.skin, after.nameplateClass, after.nameplateCreated = path(skin), path(widgetClass), nameplateCreated
            for key, value in pairs(skinReport) do after[key] = value end
            after.ringCreated, after.ringColorChanged = created, changed
            result.bots[index] = after
            result.appliedCount = result.appliedCount+1
            if nameplateCreated then result.nameplatesCreated = result.nameplatesCreated+1 end
            if skinReport.skinManagerInitializedNow then result.skinManagersInitialized = result.skinManagersInitialized+1 end
        end
    end
    return result
end

local function refresh(world, pc, hostMode)
    local engineValid = nativeValidity()
    local pawn, ps = requireLocal(world, pc, engineValid, false, hostMode)
    local skinManagerReport = restoreSkinManager(world, pc, pawn, ps, engineValid, hostMode)
    local actor = resolveHelper(world, pc, engineValid, hostMode)
    local widgetClass = actor:ResolveNameplateClass(pawn)
    assert(engineValid(widgetClass), "Actual skin nameplate class did not resolve; no fallback used")
    local skin = pawn:GetSkinData()
    assert(engineValid(skin), "Current character skin unavailable")

    -- Preflight both owned components before changing either presentation.
    local component, ring = nameplateComponent(pawn, world, engineValid), pawn.TeamIndicator
    assert(engineValid(ring) and same(ring:GetOwner(), pawn) and same(ring:GetWorld(), world), "Local team-ring component mismatch")
    local material = loadAsset(RING_MATERIAL, "Material")
    local nativeColor = ps:GetTeamColor()
    local color = colorValues(nativeColor)
    local widget = component:GetUserWidgetObject()
    local nameplateCreated = not engineValid(widget)
    if not nameplateCreated then validateWidget(widget, widgetClass, world, pc, ps, engineValid) end

    local currentPawn, currentPS = requireLocal(world, pc, engineValid, false, hostMode)
    assert(same(currentPawn, pawn) and same(currentPS, ps), "Character changed during presentation preparation")
    nameplateCreated = attachNameplate(component, widgetClass, world, pc, ps, engineValid)

    currentPawn, currentPS = requireLocal(world, pc, engineValid, false, hostMode)
    assert(same(currentPawn, pawn) and same(currentPS, ps), "Character changed during nameplate notification")
    local ringCreated, ringColorChanged = refreshRing(ring, material, nativeColor, engineValid)
    -- Reacquire for readback after all mutations. Only primitive diagnostic
    -- values leave inspect; no widget/pawn reference is retained by the module.
    local report = inspect(world, pc, hostMode)
    for key, value in pairs(skinManagerReport) do report[key] = value end
    assert(report.pawn == pawn:GetAddress(), "Character changed before final presentation readback")
    report.skin, report.nameplateClass, report.nameplateCreated = path(skin), path(widgetClass), nameplateCreated
    report.ringCreated, report.ringColorChanged = ringCreated, ringColorChanged
    report.team, report.color = ps.AssignedTeam, color
    local reactionRefresh = hostMode and reactions.refreshPartyHost or reactions.refresh
    local reactionsReady, reactionReport = reactionRefresh(world, pc, actor)
    assert(reactionsReady, "Equipped reaction refresh failed: " .. tostring(reactionReport))
    for key, value in pairs(reactionReport) do report["reactions_" .. key] = value end
    return report
end

-- Map-pad refresh is separate so a cosmetic lookup failure cannot stop the
-- working session. No references or timers survive these synchronous calls.
function M.refreshCoreSpawns(world, pc)
    local ok, result = pcall(coreSpawnPads, world, pc, true)
    if not ok then return false, tostring(result) end
    return true, result
end

function M.inspectCoreSpawns(world, pc)
    local ok, result = pcall(coreSpawnPads, world, pc, false)
    if not ok then return false, tostring(result) end
    return true, result
end

-- Read-only, synchronous, pcall-contained. A missing component/widget is a
-- successful observation with its Valid field false; dependent fields are
-- absent rather than fabricated. Scope/lookup failures return false,error.
-- Every successful field is a number, boolean or string. No loads/setters.
function M.inspect(world, pc)
    local ok, result = pcall(inspect, world, pc)
    if not ok then return false, tostring(result) end
    return true, result
end

function M.inspectMesh(world, pc, hostMode)
    local ok, result = pcall(inspectMesh, world, pc, hostMode)
    if not ok then return false, tostring(result) end
    return true, result
end

-- Both bot APIs reacquire the native roster and return tables of primitive
-- values only. inspectBots performs no loads/setters. refreshBots attaches the
-- skin's nameplate and refreshes ready bots' owned rings; caller owns retries.
-- Empty inventory is an observation, not proof that a requested spawn completed.
function M.inspectBots(world, pc, hostMode)
    local ok, result = pcall(inspectBots, world, pc, hostMode)
    if not ok then return false, tostring(result) end
    return true, result
end

function M.refreshBots(world, pc, hostMode)
    local ok, result = pcall(refreshBots, world, pc, hostMode)
    if not ok then return false, tostring(result) end
    return true, result
end

-- Existing session callers automatically receive the complete bot refresh.
M.refreshBotRings = M.refreshBots

-- Synchronous and pcall-contained. The caller owns logging and readiness
-- retries; success is engine readback, not a claim of visual/runtime parity.
function M.refresh(world, pc)
    local ok, result = pcall(refresh, world, pc)
    if not ok then return false, tostring(result) end
    return true, result
end

-- Explicit multiplayer-host display pass. The viewer is always the current
-- local controller; remote human PlayerStates remain the nameplates' net owners.
-- Existing solo/bot entrypoints do not acquire this wider presentation scope.
function M.refreshPartyHost(world, pc)
    local ok, result = pcall(function()
        local engineValid = nativeValidity()
        local _, localPS = requireLocal(world, pc, engineValid, false, true)
        local report = refresh(world, pc, true)
        local helper = resolveHelper(world, pc, engineValid, true)
        assert(helper.OSPlusPartyHostPresentation == true,
            "Remote nameplate resolver requires explicit host admission")
        local gs = H.GetGameplayStatics():GetGameState(world)
        local count = gs.PlayerArray:GetArrayNum()
        assert(count >= 2 and count <= MAX_INSPECTED_ROSTER, "Unexpected host Practice roster")
        local material = loadAsset(RING_MATERIAL, "Material")
        local humanCount, localCount, pending, remoteCount, seen = 0, 0, 0, 0, {}
        local remoteSkinInitialized, remoteSkinDeclared, remoteSkinResolved = 0, 0, 0
        local details = {}
        for index = 1, count do
            local ps = gs.PlayerArray[index]
            if type(ps) == "userdata" then
                local unwrapped, value = pcall(function() return ps:get() end)
                if unwrapped then ps = value end
            end
            if engineValid(ps) and not ps:IsActorBeingDestroyed() then
                assert(same(ps:GetWorld(), world) and ps:HasAuthority(), "Host roster contains an unrelated PlayerState")
                local key = ps:GetAddress()
                assert(not seen[key], "Duplicate host Practice PlayerState")
                seen[key] = true
                if not ps:IsABot() then
                    humanCount = humanCount + 1
                    assert(humanCount <= 3, "Host human roster exceeds the native party size")
                    if same(ps, localPS) then
                        localCount = localCount + 1
                    else
                        assert(not ps:IsLocalPlayer(), "Remote PlayerState reports local ownership")
                        local pawn, controller = ps:GetPawn(), ps:GetOwner()
                        if not engineValid(pawn) or pawn:IsActorBeingDestroyed()
                            or not pawn:IsFullyInitialized() or pawn:IsDead() then
                            pending = pending + 1
                        else
                            local function sameRemote()
                                return engineValid(pawn) and engineValid(ps) and engineValid(controller)
                                    and not pawn:IsActorBeingDestroyed() and pawn:IsFullyInitialized() and not pawn:IsDead()
                                    and same(pawn:GetWorld(), world) and same(controller:GetWorld(), world)
                                    and class(controller) == "PlayerController_Practice_C"
                                    and pawn:HasAuthority() and controller:HasAuthority()
                                    and not pawn:IsLocallyControlled() and not controller:IsLocalController()
                                    and controller:IsInPracticeGameMode()
                                    and same(pawn.PlayerState, ps) and same(ps:GetPawn(), pawn)
                                    and same(pawn:GetController(), controller) and same(ps:GetOwner(), controller)
                                    and same(controller.PlayerState, ps) and same(controller.Pawn, pawn)
                            end
                            assert(sameRemote(), "Remote human pawn/controller/PlayerState mismatch")
                            local function currentRemote()
                                requireLocal(world, pc, engineValid, false, true)
                                assert(sameRemote(), "Remote human changed during skin-manager preparation")
                                return pawn, ps
                            end
                            -- Every authoritative human skips native skin-manager
                            -- attachment initialization, including the host's view
                            -- of guests. Reuse the same once-per-target repair with
                            -- this freshly validated remote owner, never the local pawn.
                            local skinReport = restoreSkinManager(world, pc, pawn, ps, engineValid, true, currentRemote)
                            if skinReport.skinManagerInitializedNow then remoteSkinInitialized = remoteSkinInitialized + 1 end
                            remoteSkinDeclared = remoteSkinDeclared + skinReport.skinManagerPartsDeclared
                            remoteSkinResolved = remoteSkinResolved + skinReport.skinManagerPartsResolved
                            local widgetClass = helper:OSPlusParty_ResolveRemotePlayerNameplateClass(pawn)
                            assert(engineValid(widgetClass), "Remote human skin nameplate class did not resolve")
                            local component, ring = nameplateComponent(pawn, world, engineValid), pawn.TeamIndicator
                            assert(engineValid(ring) and same(ring:GetOwner(), pawn) and same(ring:GetWorld(), world),
                                "Remote human team-ring component mismatch")
                            local color = ps:GetTeamColor()
                            colorValues(color)
                            requireLocal(world, pc, engineValid, false, true)
                            assert(sameRemote(), "Remote human changed during nameplate preparation")
                            local created = attachNameplate(component, widgetClass, world, pc, ps, engineValid)
                            local ringCreated, ringChanged = refreshRing(ring, material, color, engineValid)
                            assert(sameRemote(), "Remote human changed during presentation notification")
                            local listenerOK, listener = reactions.refreshRemoteHostListeners(world, pc, ps, pawn)
                            assert(listenerOK, "Remote emote listeners: " .. tostring(listener))
                            local after = inspectNameplate(pawn, ps, world, pc, engineValid)
                            assert(after.widgetValid and after.widgetOwnerPCMatches and after.widgetNetOwnerPSMatches
                                and after.widgetClassPath == path(widgetClass), "Remote human nameplate readback failed")
                            remoteCount = remoteCount + 1
                            details[#details + 1] = class(pawn) .. ":team=" .. tostring(ps.AssignedTeam)
                                .. ",created=" .. tostring(created) .. ",ring=" .. tostring(ringCreated or ringChanged)
                        end
                    end
                end
            end
        end
        assert(localCount == 1 and humanCount >= 2, "Current local player is not in the host human roster")
        requireLocal(world, pc, engineValid, false, true)
        report.humanCount, report.remoteNameplates, report.pendingCount = humanCount, remoteCount, pending
        report.remoteSkinManagersInitialized = remoteSkinInitialized
        report.remoteSkinPartsDeclared, report.remoteSkinPartsResolved = remoteSkinDeclared, remoteSkinResolved
        report.remoteDetails = table.concat(details, ";")
        report.centerPads = coreSpawnPads(world, pc, true, true).hidden
        return report
    end)
    if not ok then return false, tostring(result) end
    return true, result
end

function M.refreshPartyGuestReactions(world, pc)
    local ok, result = pcall(function()
        assert(hasAdapterContext and adapterContext.validateGuest(world, pc), "Guest reactions require current admission")
        local helper = resolveHelper(world, pc, nativeValidity(), false, true)
        assert(helper.OSPlusPartyGuestReactions == true, "Guest reaction helper admission failed")
        local success, report = reactions.refreshPartyGuest(world, pc, helper)
        assert(success, tostring(report))
        return report
    end)
    if not ok then return false, tostring(result) end
    return true, result
end

-- Character_Base binds these cosmetic delegates only on non-authority actors.
-- Shipping PMCharacter multicast implementations still broadcast on authority:
-- Begin 141ed2bb0, Failed 141ed9370, Succeeded 141f022e0 (shipping exe 2100f77f).
-- Observe those existing events; never replay teleport movement or its RPC.
-- Only POD transforms cross Lua. The authored callbacks own templates/colors.
M.characterEvents = {}
do
    local events, attempted, installed, busy = nil, {}, {}, false
    local volumePath = "/Game/Prometheus/Blueprints/Gameplay/TeleportVolume.TeleportVolume_C"
    local routes = {
        {key="begin", native="BeginTeleport_Multicast", callback="OnBeginTeleport_Event"},
        {key="failed", native="FailedTeleport_Multicast", callback="OnTeleportFailed_Event"},
        {key="succeeded", native="TeleportTo_Multicast", callback="OnTeleportSucceeded_Event"},
    }
    local fields = {"TeleportDestinationIndicatorVFX", "TeleportOriginIndicatorVFX"}
    local function value(v)
        if type(v) ~= "userdata" then return v end
        local ok, result = pcall(function() return v:get() end)
        return ok and result or v
    end
    local function identity(o) return {address=o:GetAddress(), name=o:GetFullName(), path=path(o)} end
    local function matches(o, id, engineValid)
        return engineValid(o) and o:GetAddress()==id.address and o:GetFullName()==id.name
    end
    local function worldNow(s, engineValid)
        local view=H.GetGameViewportClient()
        local world=engineValid(view) and view:GetWorld() or nil
        return matches(world,s.world,engineValid) and world or nil
    end
    local function cleanup(s, record, engineValid)
        if not worldNow(s,engineValid) then s.cleanupWorldChanged=true return end
        for _, id in ipairs(record.components or {}) do
            local component=StaticFindObject(id.path)
            if matches(component,id,engineValid) and same(component:GetWorld(),worldNow(s,engineValid)) then
                -- ActorComponent::K2_DestroyComponent explicitly accepts itself
                -- as Object. Only exact components created by this repair qualify.
                component:K2_DestroyComponent(component)
                s.cleaned=s.cleaned+1
            end
        end
    end
    local function admittedCharacter(s, actor, engineValid)
        if not engineValid(actor) or not actor:HasAuthority() or actor:IsActorBeingDestroyed() then return nil end
        local world,pc,_,gs=s.provider()
        if not matches(world,s.world,engineValid) then return nil end
        local pawn,ps=requireLocal(world,pc,engineValid,true,s.host)
        if not actor:IsFullyInitialized() or not same(actor:GetWorld(),world) then return nil end
        if same(actor,pawn) then return world end
        if not s.host then return nil end
        local remotePS,owner=actor.PlayerState,actor:GetController()
        if not engineValid(remotePS) or not engineValid(owner) or remotePS:IsABot()
            or remotePS:IsLocalPlayer() or owner:IsLocalController() or actor:IsLocallyControlled()
            or class(owner)~="PlayerController_Practice_C" or not owner:IsInPracticeGameMode()
            or not owner:HasAuthority() or not remotePS:HasAuthority()
            or not same(owner:GetWorld(),world) or not same(remotePS:GetWorld(),world)
            or not same(remotePS:GetPawn(),actor) or not same(remotePS:GetOwner(),owner)
            or not same(owner.PlayerState,remotePS) or not same(owner.Pawn,actor) then return nil end
        local connection,driver=owner.NetConnection,world.NetDriver
        if not engineValid(connection) or not engineValid(driver)
            or not same(owner.Player,connection) or not same(connection.PlayerController,owner)
            or not same(connection.OwningActor,owner) or not same(connection.Driver,driver) then return nil end
        local connections,connectionMatches=driver.ClientConnections:GetArrayNum(),0
        if connections<1 or connections>2 then return nil end
        for i=1,connections do if same(value(driver.ClientConnections[i]),connection) then connectionMatches=connectionMatches+1 end end
        if connectionMatches~=1 then return nil end
        local count,found=gs.PlayerArray:GetArrayNum(),0
        assert(count<=MAX_INSPECTED_ROSTER,"Teleport presentation roster is out of bounds")
        for i=1,count do if same(value(gs.PlayerArray[i]),remotePS) then found=found+1 end end
        return found==1 and world or nil
    end
    local function observed(route, context, locationValue, rotationValue, instigatorValue)
        local s=events
        if not s or not s.active or busy or s.disabled[route.key] then return end
        busy=true
        local ok,err=pcall(function()
            local engineValid=nativeValidity()
            local actor,instigator=value(context),value(instigatorValue)
            local world=admittedCharacter(s,actor,engineValid)
            local volumeClass=StaticFindObject(volumePath)
            local mathLibrary=StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
            if not world or not engineValid(instigator) or not engineValid(volumeClass)
                or not mathLibrary:ClassIsChildOf(instigator:GetClass(),volumeClass)
                or not same(instigator:GetWorld(),world) then s.skipped=s.skipped+1 return end
            local key=tostring(actor:GetAddress()).."|"..actor:GetFullName()
            local fn=StaticFindObject(CHARACTER_BASE..":"..route.callback)
            assert(valid(fn) and class(fn)=="Function","Authored character teleport callback unavailable")
            local record=s.pending[key]
            if route.key=="begin" then
                if record or engineValid(actor[fields[1]]) or engineValid(actor[fields[2]]) then
                    s.skipped=s.skipped+1 return
                end
                local count=0 for _ in pairs(s.pending) do count=count+1 end
                assert(count<3,"Teleport presentation pending bound exceeded")
                record={actor=identity(actor),volume=identity(instigator),components={}}
                s.pending[key]=record
            elseif not record or not matches(instigator,record.volume,engineValid) then
                s.skipped=s.skipped+1 return
            end
            local called,problem=pcall(function()
                if route.key=="succeeded" then fn(actor,instigator)
                else
                    local a,b=value(locationValue),value(rotationValue)
                    for _,n in ipairs({a.X,a.Y,a.Z,b.Pitch,b.Yaw,b.Roll}) do
                        assert(type(n)=="number" and n==n and math.abs(n)<math.huge,"Invalid native teleport transform")
                    end
                    fn(actor,{X=a.X,Y=a.Y,Z=a.Z},{Pitch=b.Pitch,Yaw=b.Yaw,Roll=b.Roll},instigator)
                end
            end)
            if route.key=="begin" and engineValid(actor) and worldNow(s,engineValid) then
                for _,field in ipairs(fields) do
                    local component=actor[field]
                    if engineValid(component) then record.components[#record.components+1]=identity(component) end
                end
            end
            if not called or route.key~="begin" or not s.active then
                cleanup(s,record,engineValid)
                s.pending[key]=nil
            end
            assert(called,problem)
            s[route.key]=s[route.key]+1
        end)
        busy=false
        if not ok then s.disabled[route.key]=true s.errors=s.errors+1 s.lastError=tostring(err) end
    end
    function M.characterEvents.start(provider,host)
        local ok,err=pcall(function()
            assert(not events or not events.active,"Character events already active")
            local world,pc=provider()
            local engineValid=nativeValidity()
            assert(not events or not next(events.pending) or not matches(world,events.world,engineValid),
                "Previous character teleport cleanup is incomplete")
            requireLocal(world,pc,engineValid,false,host==true)
            events={provider=provider,world=identity(world),host=host==true,active=false,
                pending={},disabled={},begin=0,failed=0,succeeded=0,skipped=0,errors=0,cleaned=0}
            for _,route in ipairs(routes) do
                local target="/Script/Prometheus.PMCharacter:"..route.native
                if not installed[target] then
                    assert(not attempted[target],"Uncertain character-event hook installation is not retried")
                    assert(valid(StaticFindObject(target)),"Native character teleport event unavailable")
                    attempted[target]=true
                    RegisterHook(target,function()end,function(...) observed(route,...) end)
                    installed[target]=true
                end
            end
            events.active=true
        end)
        return ok,ok and nil or tostring(err)
    end
    function M.characterEvents.refresh()
        local s=events
        if not s or not s.active then return true end
        local ok,err=pcall(function()
            local engineValid=nativeValidity()
            for key,record in pairs(s.pending) do
                local actor=StaticFindObject(record.actor.path)
                local called,admitted=pcall(admittedCharacter,s,actor,engineValid)
                if not matches(actor,record.actor,engineValid) or not called or not admitted then
                    cleanup(s,record,engineValid) s.pending[key]=nil
                end
            end
        end)
        return ok,ok and nil or tostring(err)
    end
    function M.characterEvents.stop()
        local s=events
        if not s then return true end
        s.active=false
        local ok,err=pcall(function()
            local engineValid=nativeValidity()
            for key,record in pairs(s.pending) do cleanup(s,record,engineValid) s.pending[key]=nil end
        end)
        return ok,ok and nil or tostring(err)
    end
    function M.characterEvents.status()
        local result={active=events and events.active or false,pending=0}
        if events then
            for _,key in ipairs({"begin","failed","succeeded","skipped","errors","cleaned","lastError","cleanupWorldChanged"}) do result[key]=events[key] end
            for _ in pairs(events.pending) do result.pending=result.pending+1 end
        end
        return result
    end
end

return M
