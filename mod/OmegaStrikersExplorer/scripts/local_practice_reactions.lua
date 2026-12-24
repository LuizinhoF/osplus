-- Development-only local Practice reaction bootstrap. The live account catalog
-- owns equipped choices; native PlayerState/HUD/character own runtime playback.
-- The existing presentation BP stages typed PrimaryAssetIds before one commit.
-- No equip requests, input remapping, timers or retained UObject wrappers.
local H = require("UEHelpers")
local hasAdapterContext, adapterContext = pcall(require, "practice_adapter_context")
local M = {}
local PANEL = "/Game/Prometheus/UI/Shared/WBP_ReactionButtonPanel.WBP_ReactionButtonPanel_C"
local CHARACTER = "/Game/Prometheus/Blueprints/Core/Character_Base.Character_Base_C"

local function valid(object) return object ~= nil and object:IsValid() end
local function same(a, b) return valid(a) and valid(b) and a:GetAddress() == b:GetAddress() end
local function class(object) return valid(object) and object:GetClass():GetFName():ToString() or "none" end
local function unwrap(value)
    if type(value) ~= "userdata" then return value end
    local ok, result = pcall(function() return value:get() end)
    return ok and result or value
end
local function str(value)
    if type(value) ~= "string" then value = value:ToString() end
    assert(type(value) == "string", "Reaction native string unavailable")
    return value
end
local function validNative(object)
    local fn = StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")
    assert(valid(fn), "Reaction native validity unavailable")
    return valid(object) and fn(H.GetKismetSystemLibrary(), object) == true
end
local function context(world, pc, hostMode, guestMode)
    local gameplay = H.GetGameplayStatics()
    assert(validNative(world) and same(H.GetGameViewportClient():GetWorld(), world)
        and ((guestMode and hasAdapterContext and adapterContext.validateGuest(world, pc))
        or (hostMode and hasAdapterContext and adapterContext.validateHost(world, pc))
        or (not guestMode and not hostMode and ((world:GetFName():ToString() == "GameMapPractice" and not valid(world.NetDriver)
        and H.GetKismetSystemLibrary():IsStandalone(world))
        or (hasAdapterContext and adapterContext.validate(world, pc))))), "Reactions require current admitted Practice")
    assert(validNative(pc) and same(gameplay:GetPlayerController(world, 0), pc)
        and class(pc) == "PlayerController_Practice_C" and pc:HasAuthority() == (not guestMode)
        and pc:IsLocalController() and pc:IsInPracticeGameMode(), "Reaction controller mismatch")
    local gs, ps, pawn = gameplay:GetGameState(world), pc.PlayerState, pc.Pawn
    assert(validNative(gs) and class(gs) == "GameState_Tutorial_C" and gs.CurrentMatchPhase == 5
        and validNative(ps) and validNative(pawn) and same(ps:GetWorld(), world)
        and same(pawn:GetWorld(), world) and same(pawn.PlayerState, ps) and same(ps:GetPawn(), pawn)
        and ps:HasAuthority() == (not guestMode) and pawn:HasAuthority() == (not guestMode)
        and gs:HasAuthority() == (not guestMode) and same(ps:GetOwner(), pc)
        and same(pawn:GetController(), pc) and ps:IsLocalPlayer() and pawn:IsLocallyControlled()
        and pawn:IsFullyInitialized() and not pawn:IsDead(), "Reaction player is not ready")
    return ps, pawn, gs
end
local function bindingCount(delegate, object, name)
    local count = 0
    for _, binding in pairs(delegate:GetBindings() or {}) do
        if validNative(binding.Object) and same(binding.Object, object)
            and str(binding.FunctionName) == name then count = count + 1 end
    end
    assert(count <= 1, "Duplicate native reaction binding: " .. name)
    return count
end
local function panelFor(world, pc, hostMode, guestMode)
    -- Home retains another panel for this same local player. Resolve the
    -- admitted in-game HUD's authored child, not every owned panel instance.
    local hud
    if hasAdapterContext and ((guestMode and adapterContext.validateGuest(world,pc))
        or (hostMode and adapterContext.validateHost(world,pc))
        or (not guestMode and not hostMode and adapterContext.validate(world,pc))) then
        -- Seamless travel can retain old widgets owned by the same local player.
        hud=adapterContext.nativeHud(world,pc)
    else
        for _, widget in ipairs(FindAllOf("WBP_InGameMenu_PC_C") or {}) do
            if validNative(widget) and same(widget:GetWorld(), world) and same(widget:GetOwningPlayer(), pc) then
                assert(not hud, "Multiple owned native Practice HUDs")
                hud = widget
            end
        end
    end
    assert(validNative(hud) and validNative(hud.AbilitiesVisualSwitcher), "Native Practice HUD unavailable")
    local panel = hud.WBP_ReactionButtonPanel
    local tree = hud.WidgetTree
    assert(validNative(panel) and class(panel) == "WBP_ReactionButtonPanel_C"
        and same(panel:GetWorld(), world) and same(panel:GetOwningPlayer(), pc)
        and validNative(tree) and same(panel:GetOuter(), tree) and same(tree:GetOuter(), hud)
        and validNative(panel.ReactionUniformGrid), "Native HUD reaction panel unavailable")
    return panel
end
local function idFromStruct(value)
    value = unwrap(value)
    local assetType = str(unwrap(value.PrimaryAssetType).Name)
    local assetName = str(value.PrimaryAssetName)
    if assetType == "None" or assetName == "None" then return "" end
    return assetType .. ":" .. assetName
end
local function currentIds(ps)
    local result, array = {}, ps.EquippedReactions
    local count = array:GetArrayNum()
    assert(count >= 0 and count <= 10, "Unexpected native reaction slot count")
    for index = 1, count do result[index] = idFromStruct(array[index]) end
    return result
end
local function ownedAssets(array, expectedClass)
    local result, count = {}, array:GetArrayNum()
    assert(count >= 0 and count <= 4096, "Unexpected owned reaction inventory size")
    for index = 1, count do
        local item = unwrap(array[index])
        if validNative(item) and validNative(item.DataAsset) then
            local asset = item.DataAsset
            assert(class(asset) == expectedClass, "Owned reaction asset type mismatch")
            result[str(asset:GetIdentifierString())] = true
        end
    end
    return result
end
local function loadout(world, ps)
    local uiLibrary = StaticFindObject("/Script/Prometheus.Default__PMUISubsystemBase")
    local gameplay = StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
    assert(validNative(uiLibrary) and validNative(gameplay), "Native reaction data accessors unavailable")
    local subsystem, model = uiLibrary:GetUISubsystem(world), uiLibrary:GetUIDataModel(world)
    assert(validNative(subsystem) and validNative(model) and same(subsystem.UIDataModel, model)
        and validNative(model.Catalog), "Current-world reaction catalog unavailable")
    local catalog, gi = model.Catalog, gameplay:GetPMGameInstance(world)
    assert(validNative(gi) and validNative(ps.ChosenCharacterData), "Reaction character/GameInstance unavailable")
    local character = str(ps.ChosenCharacterData:GetIdentifierString()):match("^[^:]+:(.+)$")
    assert(character and character ~= "", "Chosen native character identifier unavailable")
    local reactions
    catalog.ReactionsByCharacterId:ForEach(function(key, value)
        if str(unwrap(key)) == character then
            assert(not reactions, "Duplicate equipped character record")
            reactions = unwrap(value)
        end
    end)
    assert(validNative(reactions), "No equipped reaction record for current character: " .. character)
    local iconCount, emoteCount = gi:GetNumEmoticonsToEquip(), gi:GetNumEmotesToEquip()
    assert(iconCount >= 0 and emoteCount >= 0 and iconCount + emoteCount + 1 <= 10,
        "Native reaction counts exceed verified input slots")
    local assets, ids, slots, populated = {}, {}, 0, 0
    local function append(item, expectedClass, owned)
        slots = slots + 1
        item = unwrap(item)
        local asset, id
        if validNative(item) then
            asset = item.DataAsset
            assert(validNative(asset) and class(asset) == expectedClass, "Equipped reaction data asset unavailable")
            id = str(asset:GetIdentifierString())
            assert(id:find(":", 1, true), "Equipped reaction primary identifier unavailable")
            if owned and not owned[id] then asset, id = nil, nil end
        end
        assets[slots], ids[slots] = asset or false, id or ""
        if asset then populated = populated + 1 end
    end
    local function group(array, count, expectedClass, owned)
        local available = array:GetArrayNum()
        assert(available >= 0 and available <= 10, "Unexpected equipped reaction group size")
        for index = 1, count do append(index <= available and array[index] or nil, expectedClass, owned) end
    end
    -- Native response converter 0x1420C8980: fixed emoticon slots, fixed
    -- animated-emote slots, then exactly one organization slot. Missing slots
    -- remain invalid PrimaryAssetIds; compacting them changes native hotkeys.
    local ownedIcons = ownedAssets(catalog.OwnedEmoticons, "PMEmoticonData")
    group(reactions.Emoticons, iconCount, "PMEmoticonData", ownedIcons)
    group(reactions.Emotes, emoteCount, "PMEmoteData", ownedAssets(catalog.OwnedEmotes, "PMEmoteData"))
    append(reactions.OrganizationEmoticon, "PMEmoticonData", ownedIcons)
    return assets, ids, {character=character, slots=slots, populated=populated}
end
local function equalIds(a, b)
    if #a ~= #b then return false end
    for index = 1, #a do if a[index] ~= b[index] then return false end end
    return true
end
local function refresh(world, pc, helper, hostMode, guestMode)
    local ps, pawn, gs = context(world, pc, hostMode, guestMode)
    assert(validNative(helper) and same(helper:GetWorld(), world), "Reaction presentation helper unavailable")
    local assets, expected, report = loadout(world, ps)
    local panel = panelFor(world, pc, hostMode, guestMode)
    report.panelBindingAdded = bindingCount(ps.OnEquippedReactionsChanged, panel, "OnEquippedReactionsChanged") == 0
    if report.panelBindingAdded then
        assert(valid(StaticFindObject(PANEL .. ":OnLocalPMPlayerStateAndPMGameStateReady")), "Native reaction ready method unavailable")
        panel:OnLocalPMPlayerStateAndPMGameStateReady(ps, gs)
        assert(bindingCount(ps.OnEquippedReactionsChanged, panel, "OnEquippedReactionsChanged") == 1,
            "Native reaction panel binding was not restored")
    end
    report.emoteBindingAdded = bindingCount(ps.OnShowEmote, pawn, "OnShowEmote") == 0
    if report.emoteBindingAdded then
        assert(valid(StaticFindObject(CHARACTER .. ":InitEmotes")), "Native character emote initializer unavailable")
        pawn:InitEmotes(ps)
        assert(bindingCount(ps.OnShowEmote, pawn, "OnShowEmote") == 1, "Native character emote binding was not restored")
    end
    report.loadoutChanged = not equalIds(currentIds(ps), expected)
    if report.loadoutChanged then
        local ok, err = pcall(function()
            assert((guestMode and helper:OSPlusParty_GuestBeginReactions(ps) or (not guestMode and helper:BeginReactions(ps))) == true, "Reaction transaction begin rejected")
            for index = 1, #assets do
                assert((guestMode and helper:OSPlusParty_GuestAppendReaction(assets[index] or nil) or (not guestMode and helper:AppendReaction(assets[index] or nil))) == true, "Reaction staging rejected slot " .. index)
            end
            local currentPS, currentPawn = context(world, pc, hostMode, guestMode)
            assert(same(currentPS, ps) and same(currentPawn, pawn), "Character changed before reaction commit")
            assert((guestMode and helper:OSPlusParty_GuestCommitReactions() or (not guestMode and helper:CommitReactions())) == true, "Reaction transaction commit rejected")
        end)
        if not ok then
            pcall(function() if guestMode then helper:OSPlusParty_GuestAbortReactions() else helper:AbortReactions() end end)
            error(err)
        end
    end
    assert(equalIds(currentIds(ps), expected), "Native equipped reaction readback differs from current loadout")
    -- RepNotify owns asset-readiness polling and broadcasts. Do not force a
    -- second rebuild or spoof an input event while native loading completes.
    report.buttons = panel.ReactionUniformGrid:GetChildrenCount()
    report.pawn, report.playerState = pawn:GetAddress(), ps:GetAddress()
    return report
end
function M.refresh(world, pc, helper)
    local ok, result = pcall(refresh, world, pc, helper)
    if not ok then return false, tostring(result) end
    return true, result
end
function M.refreshPartyHost(world, pc, helper)
    local ok, result = pcall(refresh, world, pc, helper, true)
    if not ok then return false, tostring(result) end
    return true, result
end
function M.refreshPartyGuest(world, pc, helper)
    local ok, result = pcall(refresh, world, pc, helper, false, true)
    if not ok then return false, tostring(result) end
    return true, result
end
-- Remote host listeners use native gameplay-owned events; they never read or
-- replace another account's equipped catalog.
function M.refreshRemoteHostListeners(world, pc, ps, pawn)
    local ok, result = pcall(function()
        context(world, pc, true)
        local owner = ps:GetOwner()
        assert(validNative(ps) and validNative(pawn) and validNative(owner)
            and same(ps:GetWorld(), world) and same(pawn:GetWorld(), world) and same(owner:GetWorld(), world)
            and ps:HasAuthority() and pawn:HasAuthority() and owner:HasAuthority()
            and not ps:IsABot() and not ps:IsLocalPlayer() and not pawn:IsLocallyControlled()
            and class(owner) == "PlayerController_Practice_C" and not owner:IsLocalController()
            and owner:IsInPracticeGameMode() and same(owner.PlayerState, ps) and same(owner.Pawn, pawn)
            and same(ps:GetPawn(), pawn) and same(pawn.PlayerState, ps) and same(pawn:GetController(), owner)
            and pawn:IsFullyInitialized() and not pawn:IsDead(), "Remote emote listener owner mismatch")
        local found, gs = 0, H.GetGameplayStatics():GetGameState(world)
        assert(gs.PlayerArray:GetArrayNum() <= 64, "Remote reaction roster exceeds inspection bound")
        for index = 1, gs.PlayerArray:GetArrayNum() do
            if same(unwrap(gs.PlayerArray[index]), ps) then found = found + 1 end
        end
        assert(found == 1, "Remote emote PlayerState is not a unique current roster member")
        local added = bindingCount(ps.OnShowEmote, pawn, "OnShowEmote") == 0
        if added then
            assert(valid(StaticFindObject(CHARACTER .. ":InitEmotes")), "Native emote initializer unavailable")
            pawn:InitEmotes(ps)
        end
        assert(bindingCount(ps.OnShowEmote, pawn, "OnShowEmote") == 1, "Remote emote listener readback failed")
        return {emoteBindingAdded=added}
    end)
    if not ok then return false, tostring(result) end
    return true, result
end
function M.inspect(world, pc)
    local ok, result = pcall(function()
        local ps, pawn = context(world, pc)
        local panel, ids = panelFor(world, pc), currentIds(ps)
        local populated = 0
        for _, id in ipairs(ids) do if id ~= "" then populated = populated + 1 end end
        return {slots=#ids, populated=populated, buttons=panel.ReactionUniformGrid:GetChildrenCount(),
            panelBound=bindingCount(ps.OnEquippedReactionsChanged, panel, "OnEquippedReactionsChanged") == 1,
            emoteBound=bindingCount(ps.OnShowEmote, pawn, "OnShowEmote") == 1}
    end)
    if not ok then return false, tostring(result) end
    return true, result
end
return M
