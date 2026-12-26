--[[
    OSPlus — Emote Loadout (feature: native-emote tab rework, v1)
    ==============================================================
    Production override module for the customize-page Emote sub-tab.

    When the user clicks the Emote sub-tab on the customize page, this module
    redirects display from the native WBP_Panel_StrikerEmoticons panel to our
    cooked WBP_OSPlusEmoteLoadout widget. Native Skins and Goal Explosion
    sub-tabs are untouched.

    Mechanism: RegisterCustomEvent on the pure-BP SetActivePanel function;
    when fired with the native Emoticons panel as target, construct (or reuse)
    an OSPlus widget instance as a child of CosmeticsPanelSwitcher and
    recursively call SetActivePanel with the OSPlus instance. Recursion guard
    prevents infinite re-entry on the inner call.

    Data path:
      Lua pushes scalar IDs, text and icon paths from catalog.lua into the
      cooked widget. Equipped slots appear immediately. Owned tiles and
      filter chips follow in bounded slices while this sub-tab is active.

    References:
      docs/features/emote-loadout-ui-improvement.md (Design section)
      docs/learnings/customize-page-tab-routing-architecture.md
      docs/learnings/ue4ss-registerhook-vs-registercustomevent.md
      docs/learnings/ue4ss-3.0.1-tarray-tmap-lua-api.md
      docs/decisions/0004-emote-loadout-as-osplus-layer.md (revised 2026-05-16)
--]]

local M = {}
local log = require("log")
local catalog = require("catalog")
local i18n = require("localization")
local H = require("UEHelpers")

local PREFIX = "[EmoteLoadout]"

-- Cooked widget class short name. Used to filter the OSPlus_OnEmoteEquipRequested
-- RegisterCustomEvent callback so it only fires for our widget (the event is
-- pure-BP and RegisterCustomEvent matches by short name globally).
local OSPLUS_WIDGET_CLASS_SHORT = "WBP_OSPlusEmoteLoadout_C"
-- ============================================================================
-- Asset constants
-- ============================================================================

-- Cooked OSPlus widget shipped via OSPlus.pak (LogicMods, BPModLoaderMod).
-- Class path matches what ue-assets/package_logicmod.ps1 mounts at.
local OSPLUS_WIDGET_CLASS_PATH = "/Game/Mods/OSPlus/UI/WBP_OSPlusEmoteLoadout.WBP_OSPlusEmoteLoadout_C"

-- The native parent class whose SetActivePanel we hook. SetActivePanel exists
-- on multiple classes in the routing chain (WBP_Menu_Striker_C also has one
-- for the Affinity/Overview/Cosmetics top-level tabs); the class filter is
-- mandatory because RegisterCustomEvent matches by short name globally.
local PARENT_PANEL_CLASS = "WBP_Panel_StrikerCosmetics_C"

-- The native sub-panel we replace in display. Only this target class triggers
-- the redirect; Skins and Goal Explosion fire SetActivePanel too but pass a
-- different class as arg[2], so the redirect is filtered by panel target.
local NATIVE_EMOTICONS_CLASS = "WBP_Panel_StrikerEmoticons_C"

-- ============================================================================
-- State
-- ============================================================================

-- Scalar widget identities keyed by parent. Re-resolve across engine ticks.
local osplusInstancesByParent = {}

-- Cached UClass for our cooked widget. Resolved once on first need.
local cachedOSPlusClass = nil

-- Recursion guard for the SetActivePanel redirect — the inner recursive call
-- must not re-fire this hook.
local inRedirect = false

-- Per-widget character UObject. Cached at push time keyed by widget full name
-- so the equip-request callback can pass the right character into
-- catalog.equipEmoticonToSlot.
local widgetCharacterByKey = {}

-- Per-widget map of emote id (string) -> UPMEmoticonUIData UObject. Built at
-- pushOwnedEmotesOnce time. The equip-request callback receives the FName id
-- from BP and resolves it through this map (BP doesn't have the UObject —
-- it only has the primitive display data we pushed).
local widgetEmoteByIdByKey = {}

-- Per-widget "owned emotes pushed" flag. The owned list is static within a
-- session — push once per widget instance, not on every sub-tab navigation.
-- Cleared with the instance cache on rebuild.
local widgetOwnedPushedByKey = {}
local activeWidgetKey
local gridJob, gridTimer

-- Per-widget selected emote id, tracked so refresh-after-equip can preserve
-- the footer inspection state instead of reverting to the localized empty copy.
local widgetSelectedEmoteIdByKey = {}

local localizedTextFunctionMissingLogged = false

local pushSelectedEmoteDetails

-- ============================================================================
-- Widget discovery / construction
-- ============================================================================

local function isValidObj(o)
    if not o then return false end
    local v = false
    pcall(function() v = o:IsValid() end)
    return v
end

local function widgetKey(widget)
    local key = nil
    pcall(function() key = widget:GetFullName() end)
    return key
end

local function liveWidget(ref)
    if not ref or not ref.path then return nil end
    local widget = StaticFindObject(ref.path)
    if not isValidObj(widget) or widget:GetAddress() ~= ref.address
        or not StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")(H.GetKismetSystemLibrary(), widget)
        or widgetKey(widget) ~= ref.key then return nil end
    local parent = widget:GetParent()
    if isValidObj(parent) and parent:GetAddress() == ref.switcher then return widget end
end

-- ModActor references WBP_OSPlusEmoteLoadout as a hard class reference, so
-- UE's loader loads it transitively when ModActor's CDO loads at level load
-- (BPModLoaderMod → SpawnActor on map load). The class is memory-resident
-- by the time any user interaction triggers our hook — StaticFindObject
-- resolves on first call, no LoadAsset / dynamic-load API gymnastics.
local function getOSPlusWidgetClass()
    if isValidObj(cachedOSPlusClass) then return cachedOSPlusClass end
    cachedOSPlusClass = nil

    local cls = nil
    pcall(function() cls = StaticFindObject(OSPLUS_WIDGET_CLASS_PATH) end)
    if isValidObj(cls) then
        cachedOSPlusClass = cls
        return cls
    end

    log.log(PREFIX .. " widget class not found at " .. OSPLUS_WIDGET_CLASS_PATH ..
        " — confirm ModActor holds a hard class reference to it (otherwise the loader won't pull it in)")
    return nil
end

-- The native Emoticons panel is already a child of this switcher. Avoid a
-- global UObject scan, especially when more than one striker menu exists.
local function findSwitcher(parentPanel, panel)
    local ok, direct = pcall(function() return panel:GetParent() end)
    if ok and isValidObj(direct) and (widgetKey(direct) or ""):match("[.:]CosmeticsPanelSwitcher$") then
        return direct
    end

    -- Older builds may not expose GetParent during routing. Only accept a
    -- live switcher belonging to this parent, never a template or stale menu.
    local path = parentPanel:GetFullName():match("^%S+ (.+)$")
    if not path then return nil end
    local switchers = nil
    pcall(function() switchers = FindAllOf("WidgetSwitcher") end)
    if not switchers then return nil end
    for _, s in ipairs(switchers) do
        local name = isValidObj(s) and widgetKey(s)
        if name and name:match("[.:]CosmeticsPanelSwitcher$")
            and (name:find(path .. ".", 1, true) or name:find(path .. ":", 1, true)) then
            return s
        end
    end
end

local function getOrConstructInstance(parentPanel, panel)
    local key = nil
    pcall(function() key = parentPanel:GetFullName() end)
    if not key then return nil end

    local cached = osplusInstancesByParent[key]
    if cached then
        local widget = liveWidget(cached)
        if widget and cached.owner == parentPanel:GetAddress() then return widget, cached end
        widgetCharacterByKey[cached.key], widgetEmoteByIdByKey[cached.key] = nil, nil
        widgetSelectedEmoteIdByKey[cached.key], widgetOwnedPushedByKey[cached.key] = nil, nil
        osplusInstancesByParent[key] = nil
    end

    local cls = getOSPlusWidgetClass()
    if not cls then
        log.log(PREFIX .. " widget class not loaded: " .. OSPLUS_WIDGET_CLASS_PATH)
        return nil
    end

    local switcher = findSwitcher(parentPanel, panel)
    if not switcher then
        log.log(PREFIX .. " CosmeticsPanelSwitcher not found in parent")
        return nil
    end

    local owningPlayer = nil
    pcall(function() owningPlayer = parentPanel:GetOwningPlayer() end)
    if not owningPlayer then
        log.log(PREFIX .. " no owning player on parent panel")
        return nil
    end

    local wbLib = nil
    pcall(function() wbLib = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary") end)
    if not wbLib then
        log.log(PREFIX .. " WidgetBlueprintLibrary CDO not found")
        return nil
    end

    local instance = nil
    local ok, err = pcall(function() instance = wbLib:Create(owningPlayer, cls, nil) end)
    if not ok or not instance then
        log.log(string.format("%s widget construction FAILED: %s", PREFIX, tostring(err)))
        return nil
    end

    local addOk, addErr = pcall(function() switcher:AddChild(instance) end)
    if not addOk then
        log.log(string.format("%s AddChild to switcher FAILED: %s", PREFIX, tostring(addErr)))
        return nil
    end

    local name = widgetKey(instance)
    if not name then return nil end
    local ref = {key=name, path=name:match("^%S+ (.+)$"), address=instance:GetAddress(),
        switcher=switcher:GetAddress(), owner=parentPanel:GetAddress()}
    osplusInstancesByParent[key] = ref
    log.log(PREFIX .. " OSPlus widget constructed and added to CosmeticsPanelSwitcher")
    return instance, ref
end

-- ============================================================================
-- Data push
-- ============================================================================

local function applyLocalizedText(widget, strikerName)
    if not isValidObj(widget) then return end

    local ownedHeading = ""
    if strikerName and strikerName ~= "" then
        ownedHeading = i18n.text("emote_loadout.owned_heading", "EMOTES", { striker = strikerName })
    else
        ownedHeading = i18n.text("emote_loadout.owned_heading_fallback", "EMOTES")
    end

    local ok, err = pcall(function()
        widget:OSPlus_SetLocalizedText(
            i18n.text("emote_loadout.search_hint", "Search emotes"),
            i18n.text("emote_loadout.equipped_heading", "EQUIPPED EMOTES"),
            ownedHeading,
            i18n.text("emote_loadout.footer.empty_title", "Select an emote"),
            i18n.text("emote_loadout.footer.empty_kind", "EMOTE"),
            i18n.text("emote_loadout.footer.empty_description", "Choose a slot, then pick an owned emote."),
            i18n.text("emote_loadout.equip", "Equip"),
            ""
        )
    end)
    if not ok and not localizedTextFunctionMissingLogged then
        localizedTextFunctionMissingLogged = true
        log.log(string.format("%s static text localization skipped: %s", PREFIX, tostring(err)))
    end
end

local function addEquippedSlot(widget, slotIndex, d)
    widget:OSPlus_AddEquippedSlot(
        slotIndex,
        FName(d.Id or ""),
        d.Name or "",
        d.Icon or "",
        d.Description or "",
        d.TagsPacked or "[]",
        d.SearchText or "",
        d.Source or "native",
        d.VisualAssetPath or d.Icon or ""
    )
end

local function addOwnedEmote(widget, d)
    widget:OSPlus_AddOwnedEmote(
        FName(d.Id or ""),
        d.Name or "",
        d.Icon or "",
        d.Description or "",
        d.TagsPacked or "[]",
        d.SearchText or "",
        d.Source or "native",
        d.VisualAssetPath or d.Icon or ""
    )
end

local iconClassLogged = false
local function pushStrikerContext(widget, character, reactions)
    if not character then
        log.log(PREFIX .. " pushStrikerContext skipped: missing character")
        return false
    end

    local charDisplay = catalog.getCharacterDisplay(character)
    if not charDisplay then
        log.log(PREFIX .. " pushStrikerContext: getCharacterDisplay returned nil")
        return false
    end

    -- One-shot: log the icon path string we're about to push to BP, so we
    -- can verify the asset path is what we expect.
    if not iconClassLogged and charDisplay.icon then
        iconClassLogged = true
        log.log(string.format("%s icon path = %s", PREFIX, tostring(charDisplay.icon)))
    end

    -- Drip-feed API: scalar-only BP calls because UE4SS 3.0.1 doesn't marshal
    -- Lua tables to TArray in-params (per issue #378 + sub-agent research —
    -- both TArray<FStruct> and TArray<primitive> silently arrive empty
    -- BP-side). One header call + per-element calls; BP owns the resulting
    -- container of tile widgets.
    --
    -- FName params: UE4SS 3.0.1 does NOT auto-coerce Lua strings to FName for
    -- BP UFunction inputs (it does for FString). Passing a raw Lua string into
    -- a NameProperty slot writes 12 bytes of garbage and corrupts alignment
    -- for the next param → silent process termination, no pcall-catchable
    -- error. EmoteId in AddEquippedSlot/AddOwnedEmote is NameProperty, so we
    -- MUST wrap with FName(...). See docs/learnings/ue4ss-3.0.1-fname-param.md.
    local headerOk, headerErr = pcall(function()
        widget:OSPlus_SetStrikerHeader(charDisplay.name or "", charDisplay.icon or "")
    end)
    if not headerOk then
        log.log(string.format("%s OSPlus_SetStrikerHeader FAILED: %s", PREFIX, tostring(headerErr)))
        return false
    end
    applyLocalizedText(widget, charDisplay.name or "")

    -- Clear + repopulate the equipped row.
    pcall(function() widget:OSPlus_BeginEquippedRow() end)

    local equippedDisplays, equipped = catalog.getEquippedEmoteDisplays(reactions)
    local key = widgetKey(widget)
    if key then
        local byId = widgetEmoteByIdByKey[key] or {}
        for id, emote in pairs(equipped) do byId[id] = emote end
        widgetEmoteByIdByKey[key] = byId
    end
    local equippedPushed = 0
    for i, d in ipairs(equippedDisplays) do
        addEquippedSlot(widget, i, d)
        equippedPushed = equippedPushed + 1
    end

    local selectedEmoteId = key and widgetSelectedEmoteIdByKey[key] or nil
    if key then
        local previousCharacter = widgetCharacterByKey[key]
        if previousCharacter and previousCharacter ~= character then
            selectedEmoteId = nil
            widgetSelectedEmoteIdByKey[key] = nil
        end
        widgetCharacterByKey[key] = character
    end
    log.log(string.format("%s striker context pushed (name=%q, equipped=%d/%d)",
        PREFIX, charDisplay.name or "", equippedPushed, #equippedDisplays))

    if selectedEmoteId and pushSelectedEmoteDetails then
        pushSelectedEmoteDetails(widget, selectedEmoteId)
    end

    return true
end

-- Creating a tile can synchronously resolve its icon inside BP. Limit the
-- work between paints, even on a cold cache. One BP call is indivisible.
local MAX_PER_FRAME, FRAME_BUDGET = 10, 0.0015

local function stopGrid()
    if gridJob and gridTimer then PauseDelayedAction(gridTimer) end
    gridJob = nil
end

local function leaveEmotes()
    activeWidgetKey = nil
    stopGrid()
end

local function hasFilter(widget)
    local filter = widget.ActiveFilterKey
    if filter and type(filter) ~= "string" then filter = filter:ToString() end
    if filter and filter ~= "" then return true end
    return widget.SearchBox:GetText():ToString() ~= ""
end

local function fillGrid(job, widget)
    local start = os.clock()
    local added = false
    if not job.chips then
        -- The native TArray may move. Never retain a TArray or a widget
        -- pointer in a delayed callback.
        local owned = catalog.getOwnedEmoticons()
        local count = owned and owned:GetArrayNum() or 0
        if count == 0 then return stopGrid() end
        if count ~= job.count then
            if job.count then
                if job.restarted then return stopGrid() end
                job.restarted = true
            end
            job.count, job.next, job.displays = count, 1, {}
            widget:OSPlus_BeginOwnedGrid()
            widget:OSPlus_BeginFilterChips()
        end
        local byId = widgetEmoteByIdByKey[job.key]
        for i = job.next, math.min(count, job.next + MAX_PER_FRAME - 1) do
            local emote = owned[i]
            local d = catalog.getEmoteTile(emote)
            if d then
                if d.Id ~= "" then byId[d.Id] = emote end
                job.displays[#job.displays + 1] = d
                addOwnedEmote(widget, d)
                added = true
            end
            job.next = i + 1
            if gridJob ~= job or os.clock() - start >= FRAME_BUDGET then break end
        end
        -- BP still owns search/chip state. Re-apply it only for new tiles
        -- while filtered, avoiding a full filter pass on every normal batch.
        if gridJob ~= job then return end
        if added then
            local ok, filtered = pcall(hasFilter, widget)
            if (ok and filtered) or (not ok and job.next > count) then widget:RefreshOwnedFilter() end
        end
        if job.next > count then
            job.chips = catalog.getEmoteFilterChips(job.displays)
            job.next = 1
        end
    else
        for i = job.next, math.min(#job.chips, job.next + MAX_PER_FRAME - 1) do
            local chip = job.chips[i]
            widget:OSPlus_AddFilterChip(chip.Key or "", chip.Label or "")
            job.next = i + 1
            if gridJob ~= job or os.clock() - start >= FRAME_BUDGET then break end
        end
        if gridJob == job and job.next > #job.chips then
            widgetOwnedPushedByKey[job.key] = true
            stopGrid()
        end
    end
    job.slices = job.slices + 1
    job.slowest = math.max(job.slowest, os.clock() - start)
    if widgetOwnedPushedByKey[job.key] then
        log.log(string.format("%s owned=%d chips=%d slices=%d max_work_ms=%.2f",
            PREFIX, #job.displays, #job.chips, job.slices, job.slowest * 1000))
    end
end

local function onGridFrame()
    local job = gridJob
    if not job then return end
    local ok, err = pcall(function()
        local widget = liveWidget(job.ref)
        if not widget then return leaveEmotes() end
        fillGrid(job, widget)
    end)
    if not ok then
        stopGrid()
        log.log(PREFIX .. " owned emotes interrupted: " .. tostring(err))
    end
end

local function pushOwnedEmotesOnce(widget, ref)
    local key = ref.key
    if gridJob and gridJob.ref == ref then return end
    stopGrid()
    activeWidgetKey = key
    if widgetOwnedPushedByKey[key] then return end
    widgetEmoteByIdByKey[key] = widgetEmoteByIdByKey[key] or {}
    local job = {key=key, ref=ref, slices=0, slowest=0}
    gridJob = job
    -- Make the first tiles immediately usable. Unsupported engine builds
    -- keep the synchronous path rather than getting stuck with a partial grid.
    local ok, err = pcall(function()
        fillGrid(job, widget)
        if gridJob == job and gridTimer and ref.path and UnpauseDelayedAction(gridTimer) then return end
        while gridJob == job do fillGrid(job, widget) end
    end)
    if not ok then
        stopGrid()
        log.log(PREFIX .. " owned emotes unavailable: " .. tostring(err))
    end
end

local function refreshLocalizedWidgets(locale)
    log.log(string.format("%s refreshing localized widget text (locale=%s)", PREFIX, tostring(locale)))

    stopGrid()
    widgetOwnedPushedByKey = {}
    for _, ref in pairs(osplusInstancesByParent) do
        local key = ref.key
        local widget = key == activeWidgetKey and liveWidget(ref)
        if widget then
            local character = widgetCharacterByKey[key]
            if isValidObj(character) then
                local reactions = catalog.getReactionsForCharacter(character)
                pushStrikerContext(widget, character, reactions)
            else
                applyLocalizedText(widget, "")
            end

            pushOwnedEmotesOnce(widget, ref)
        else
            -- Hidden tabs receive the fresh header/equipped row on reopen.
            widgetCharacterByKey[key] = nil
        end
    end
end

-- ============================================================================
-- Hook callback: SetActivePanel
-- ============================================================================

local function onSetActivePanelFire(...)
    if inRedirect then return end

    local n = select("#", ...)
    if n < 2 then return end

    local Context = select(1, ...)
    local self_ = nil
    pcall(function() self_ = Context:get() end)
    if not self_ then return end

    local cls = nil
    pcall(function() cls = self_:GetClass():GetFName():ToString() end)
    if cls ~= PARENT_PANEL_CLASS and cls ~= "WBP_Menu_Striker_C" then return end

    local PanelParam = select(2, ...)
    local panel = nil
    pcall(function() panel = PanelParam:get() end)
    if not panel then return end

    local panelCls = nil
    pcall(function() panelCls = panel:GetClass():GetFName():ToString() end)
    if cls == "WBP_Menu_Striker_C" then
        if panelCls ~= PARENT_PANEL_CLASS then leaveEmotes() end
        return
    end
    if panelCls ~= NATIVE_EMOTICONS_CLASS then
        if panelCls ~= OSPLUS_WIDGET_CLASS_SHORT then leaveEmotes() end
        return
    end

    local osplusWidget, ref = getOrConstructInstance(self_, panel)
    if not osplusWidget then
        log.log(PREFIX .. " redirect SKIPPED: could not get OSPlus widget")
        return
    end

    -- Striker switch fires SetActivePanel BEFORE OnUIDataSet, so self_.UIData
    -- here is the PREVIOUS striker's. Pushing context now would flash the old
    -- data into the widget for one frame before OnUIDataSet corrects it. Skip
    -- the context push if we already pushed for this widget — OnUIDataSet owns
    -- subsequent updates. The first-visit case (no cached character yet) still
    -- pushes here so the widget isn't blank on opening.
    local wkey = widgetKey(osplusWidget)
    if wkey and not widgetCharacterByKey[wkey] then
        local character = nil
        pcall(function() character = self_.UIData end)
        local reactions = character and catalog.getReactionsForCharacter(character) or nil
        pushStrikerContext(osplusWidget, character, reactions)
    end
    pushOwnedEmotesOnce(osplusWidget, ref)

    log.log(PREFIX .. " redirecting native Emoticons → OSPlus widget")
    inRedirect = true
    local ok, err = pcall(function() self_:SetActivePanel(osplusWidget) end)
    inRedirect = false
    if not ok then
        leaveEmotes()
        log.log(string.format("%s redirect FAILED: %s", PREFIX, tostring(err)))
    end
end

-- ============================================================================
-- Hook callback: OnUIDataSet on parent panel
-- ============================================================================

-- The customize page fires SetActivePanel on a sub-tab BEFORE the parent
-- panel's UIData reflects the newly-selected striker. Our SetActivePanel
-- callback then sees stale character data. Fix: hook OnUIDataSet, the BP-
-- implementable callback UOdyWidget exposes post-update (OdyUI.lua line 779).
-- SetUIData itself is native on OdyWidget so RegisterCustomEvent doesn't
-- catch it (per ue4ss-registerhook-vs-registercustomevent.md); OnUIDataSet
-- is the pure-BP override entry point sub-tabs use, which we CAN catch.
local function onSetUIDataFire(...)
    local n = select("#", ...)
    if n < 2 then return end

    local Context = select(1, ...)
    local self_ = nil
    pcall(function() self_ = Context:get() end)
    if not self_ then return end

    local cls = nil
    pcall(function() cls = self_:GetClass():GetFName():ToString() end)
    if cls ~= PARENT_PANEL_CLASS then return end

    local UIDataParam = select(2, ...)
    local newCharacter = nil
    pcall(function() newCharacter = UIDataParam:get() end)
    if not isValidObj(newCharacter) then return end

    -- Find the cached OSPlus widget for this parent panel (if any). If we
    -- haven't built one yet, no-op — the next SetActivePanel redirect will
    -- construct it with the correct context.
    local parentKey = nil
    pcall(function() parentKey = self_:GetFullName() end)
    if not parentKey then return end

    local ref = osplusInstancesByParent[parentKey]
    if not ref or ref.owner ~= self_:GetAddress() then return end
    local widget = liveWidget(ref)
    if not widget then return end

    local reactions = catalog.getReactionsForCharacter(newCharacter)
    pushStrikerContext(widget, newCharacter, reactions)
end

-- ============================================================================
-- Hook callback: OSPlus_OnEmoteEquipRequested
-- ============================================================================

-- Pure-BP event the cooked widget fires when the user assigns an emote to a
-- slot. The widget passes the emote's Id (FName from FOSPlusEmoteDisplay.Id);
-- Lua resolves it to the UPMEmoticonUIData via the cached byId map and calls
-- catalog.equipEmoticonToSlot. Refresh-after-equip re-pushes striker context
-- so the equipped row reflects the new state (option (a) from the spec).
local function onEmoteEquipRequestedFire(...)
    local n = select("#", ...)
    if n < 3 then return end

    local Context = select(1, ...)
    local widget = nil
    pcall(function() widget = Context:get() end)
    if not isValidObj(widget) then return end

    -- Filter: only our cooked widget. RegisterCustomEvent matches short names
    -- globally; any other widget defining a function with the same short name
    -- would otherwise fire this callback.
    local cls = nil
    pcall(function() cls = widget:GetClass():GetFName():ToString() end)
    if cls ~= OSPLUS_WIDGET_CLASS_SHORT then return end

    local EmoteIdParam = select(2, ...)
    local SlotParam = select(3, ...)
    local emoteIdRaw, slotIndex
    pcall(function() emoteIdRaw = EmoteIdParam:get() end)
    pcall(function() slotIndex = SlotParam:get() end)

    local emoteIdStr = nil
    if type(emoteIdRaw) == "string" then
        emoteIdStr = emoteIdRaw
    elseif type(emoteIdRaw) == "userdata" then
        pcall(function() emoteIdStr = emoteIdRaw:ToString() end)
    end
    if type(emoteIdStr) ~= "string" or emoteIdStr == "" then
        log.log(PREFIX .. " equip request: missing/invalid emote id (" .. tostring(emoteIdRaw) .. ")")
        return
    end

    if type(slotIndex) ~= "number" then
        log.log(PREFIX .. " equip request: non-numeric slotIndex (" .. type(slotIndex) .. ")")
        return
    end

    local key = widgetKey(widget)
    local character = key and widgetCharacterByKey[key] or nil
    if not isValidObj(character) then
        log.log(PREFIX .. " equip request: no cached character for widget; ignoring")
        return
    end

    local byId = key and widgetEmoteByIdByKey[key] or nil
    local emote = byId and byId[emoteIdStr] or nil
    if not isValidObj(emote) then
        log.log(string.format("%s equip request: id %q not found in owned map",
            PREFIX, emoteIdStr))
        return
    end

    local success = catalog.equipEmoticonToSlot(emote, character, slotIndex)
    if not success then
        log.log(string.format("%s equip FAILED (id=%s, slot=%d)", PREFIX, emoteIdStr, slotIndex))
        return
    end

    -- One cue per accepted assignment. Older widget packages already play
    -- their own equip sound. Never couple the slot refresh to audio.
    if key == activeWidgetKey then
        pcall(function()
            if isValidObj(StaticFindObject(OSPLUS_WIDGET_CLASS_PATH .. ":OSPlus_UIFeedback")) then
                require("assets").playUI("select", widget)
            end
        end)
    end

    -- Refresh equipped row by re-pushing context. The catalog's
    -- ReactionsByCharacterId entry now reflects the new assignment, so a
    -- fresh lookup gives the widget current data without per-slot mutation.
    local reactions = catalog.getReactionsForCharacter(character)
    pushStrikerContext(widget, character, reactions)
end

local selectedDetailsFunctionMissingLogged = false

local function selectedEmoteIdFromParam(param)
    local emoteIdRaw = nil
    pcall(function() emoteIdRaw = param:get() end)

    local emoteIdStr = nil
    if type(emoteIdRaw) == "string" then
        emoteIdStr = emoteIdRaw
    elseif type(emoteIdRaw) == "userdata" then
        pcall(function() emoteIdStr = emoteIdRaw:ToString() end)
    end

    if type(emoteIdStr) ~= "string" or emoteIdStr == "" or emoteIdStr == "None" then
        return nil
    end
    return emoteIdStr
end

local function widgetFromCustomEventContext(Context)
    local widget = nil
    pcall(function() widget = Context:get() end)
    if not isValidObj(widget) then return nil end

    local cls = nil
    pcall(function() cls = widget:GetClass():GetFName():ToString() end)
    if cls ~= OSPLUS_WIDGET_CLASS_SHORT then return nil end

    return widget
end

pushSelectedEmoteDetails = function(widget, emoteIdStr)
    local key = widgetKey(widget)
    local byId = key and widgetEmoteByIdByKey[key] or nil
    local emote = byId and byId[emoteIdStr] or nil
    if not isValidObj(emote) then return end

    local display = catalog.getEmoteDisplay(emote)
    if not display then return end

    local ok, err = pcall(function()
        widget:OSPlus_SetSelectedEmoteDetails(
            display.name or "",
            display.description or "",
            display.tags_display or "",
            display.visual_asset_path or display.icon or ""
        )
    end)
    if not ok and not selectedDetailsFunctionMissingLogged then
        selectedDetailsFunctionMissingLogged = true
        log.log(string.format("%s selected-emote footer update skipped: %s", PREFIX, tostring(err)))
    end
end

local function onEmoteSelectedFire(...)
    local n = select("#", ...)
    if n < 2 then return end

    local widget = widgetFromCustomEventContext(select(1, ...))
    if not widget then return end

    local emoteIdStr = selectedEmoteIdFromParam(select(2, ...))
    if not emoteIdStr then return end

    local key = widgetKey(widget)
    if key then widgetSelectedEmoteIdByKey[key] = emoteIdStr end
    pushSelectedEmoteDetails(widget, emoteIdStr)
end

-- ============================================================================
-- Init
-- ============================================================================

function M.init()
    i18n.onLocaleChanged(refreshLocalizedWidgets)
    i18n.init()

    -- Register once at startup. UE4SS shares its hook stack and iterates
    -- the action list during callbacks. Never enqueue from inside a slice.
    if LoopInGameThreadAfterFrames and PauseDelayedAction and UnpauseDelayedAction then
        local ok, timer = pcall(LoopInGameThreadAfterFrames, 1, onGridFrame)
        if ok and PauseDelayedAction(timer) then
            gridTimer = timer
        elseif ok then
            pcall(CancelDelayedAction, timer)
        end
    end
    if not gridTimer then log.log(PREFIX .. " frame scheduler unavailable, using synchronous grid") end

    -- Chat owns the global OnNavigatedAway event. Observe the native router
    -- instead so closing Customize also stops an unfinished grid.
    pcall(RegisterHook, "/Script/OdyUI.OdyUIRouter:OnMenuDisplayStateChanged", function() end,
        function(_, menu, _, state)
            if not activeWidgetKey then return end
            local ok, closed = pcall(function()
                return state:get() == 0 and widgetKey(menu:get()):match("^WBP_Menu_Striker_C ")
            end)
            if ok and closed then leaveEmotes() end
        end)
    RegisterLoadMapPostHook(function()
        leaveEmotes()
        osplusInstancesByParent, widgetCharacterByKey, widgetEmoteByIdByKey = {}, {}, {}
        widgetOwnedPushedByKey, widgetSelectedEmoteIdByKey = {}, {}
        cachedOSPlusClass = nil
    end)

    local ok1, err1 = pcall(RegisterCustomEvent, "SetActivePanel", onSetActivePanelFire)
    if ok1 then
        log.log(PREFIX .. " RegisterCustomEvent installed: SetActivePanel (filter: " .. PARENT_PANEL_CLASS .. ", redirect target: " .. NATIVE_EMOTICONS_CLASS .. ")")
    else
        log.log(string.format("%s SetActivePanel install FAILED: %s", PREFIX, tostring(err1)))
    end

    local ok2, err2 = pcall(RegisterCustomEvent, "OSPlus_OnEmoteEquipRequested", onEmoteEquipRequestedFire)
    if ok2 then
        log.log(PREFIX .. " RegisterCustomEvent installed: OSPlus_OnEmoteEquipRequested (filter: " .. OSPLUS_WIDGET_CLASS_SHORT .. ")")
    else
        log.log(string.format("%s OSPlus_OnEmoteEquipRequested install FAILED: %s", PREFIX, tostring(err2)))
    end

    local ok3, err3 = pcall(RegisterCustomEvent, "OnUIDataSet", onSetUIDataFire)
    if ok3 then
        log.log(PREFIX .. " RegisterCustomEvent installed: OnUIDataSet (filter: " .. PARENT_PANEL_CLASS .. ")")
    else
        log.log(string.format("%s OnUIDataSet install FAILED: %s", PREFIX, tostring(err3)))
    end

    local ok5, err5 = pcall(RegisterCustomEvent, "OSPlus_OnEmoteSelected", onEmoteSelectedFire)
    if ok5 then
        log.log(PREFIX .. " RegisterCustomEvent installed: OSPlus_OnEmoteSelected (footer metadata on first click)")
    else
        log.log(string.format("%s OSPlus_OnEmoteSelected install FAILED: %s", PREFIX, tostring(err5)))
    end

end

return M
