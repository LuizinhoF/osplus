-- Practice presentation adapter. BP owns open/search/focus/hover/equipped UI
-- state. This module mounts the widget and consumes revision-scoped intents.
-- A session provider owns admission and mutations; no transport is imported.
-- Every UObject reference below is reacquired for the current callback.
local H = require("UEHelpers")
local catalog = require("practice_catalog")
local M = {}
local ROOT = "/Game/Mods/OSPlusPracticeUI/"
local WIDGET = ROOT .. "WBP_PracticePicker.WBP_PracticePicker_C"
local ACTOR = ROOT .. "ModActor.ModActor_C"
local FONT_BODY = "/Game/Prometheus/UI/Fonts/Exo_Bold_Font.Exo_Bold_Font"
local FONT_HEADING = "/Game/Prometheus/UI/Fonts/Exo_BoldItalic_Font.Exo_BoldItalic_Font"
local provider, state, pending, lastProblem, initialized, fault, candidateEpoch
local setupUI, botUI
local retainedClasses, retainingClasses
local intentHookAttempted, intentPending = false, false
-- Hook a single retained BP class. No UObject or callback arguments cross
-- into the pump. The regular session pass also consumes requests if a build
-- has no notification seam or the hook cannot be registered.
local function listenForIntents()
    if intentHookAttempted then return end
    intentHookAttempted = true
    local ok, why = pcall(RegisterHook, WIDGET .. ":OSPlus_NotifyIntent", function()
        intentPending = true
    end)
    if not ok then provider.log("UI intent notifications unavailable: " .. tostring(why)) end
end
function M.takeIntent()
    local wake = intentPending
    intentPending = false
    return wake
end
local lastContextProblem, presentationAttempt
local languageObservation, languageRevision = nil, 0
local nativeCharacterRows, nativeMenuProblem = {}, nil
local nativeHeldPanes = {}
local nativePracticeHints = {}
local nativeMenuContext, nativeMenuHooked
local nativeMenuDirty, nativeMenuAttempts = true, 0
local menuRevision = 0
local menuPerf = {samples=0,maxMs=0}
local NATIVE_MENU_ATTEMPTS = 10 -- existing 500 ms pump; bounded construction handoff
local nativeInputCache, nativeInputDirty = nil, true
local chatInputHooks, chatInputHookProblems = {}, {}
local CHAT_WIDGET = "/Game/Mods/OSPlus/Chat/WBP_ModChat.WBP_ModChat_C"

local function invalidateNativeInput()
    nativeInputDirty = true
end

local function invalidateNativeCharacterMenu()
    -- Lifecycle hooks only mark scalar work for the existing game-thread pump.
    nativeMenuDirty = true
    menuRevision = menuRevision+1
    invalidateNativeInput()
end

local function valid(object)
    if object == nil or not object:IsValid() then return false end
    return StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")(H.GetKismetSystemLibrary(), object) == true
end
local function same(a, b) return valid(a) and valid(b) and a:GetAddress() == b:GetAddress() end
local function path(object) return valid(object) and object:GetFullName():match("^[^ ]+ (.+)$") or nil end
local function stringValue(value)
    if type(value) == "string" then return value end
    return value:ToString()
end
local function unwrap(value)
    if type(value) ~= "userdata" then return value end
    local ok, result = pcall(function() return value:get() end)
    return ok and result or value
end
local function optionsLanguage(value)
    local raw = stringValue(value):lower():gsub("_", "-")
    if raw == "" or raw == "none" then return nil end
    return (raw == "pt" or raw == "pt-br") and "pt-BR" or "en"
end
local function refreshOptionsLanguage(ctx, widget)
    -- The private bundle has its own Lua environment. Use the same native
    -- source as OSPlus localization, without an OS-culture fallback or a
    -- second localization service. No UObject survives this callback.
    state.languageChecked, state.languageRevision = true, languageRevision
    local ok, result = pcall(function()
        local gi = StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics"):GetPMGameInstance(ctx.world)
        assert(valid(gi), "Native game language unavailable")
        if languageObservation and languageObservation.gi == gi:GetAddress() then
            return languageObservation.language
        end
        return optionsLanguage(gi:GetTextLanguage())
    end)
    if not ok then
        provider.log("UI language keeps its current label: " .. tostring(result))
        return
    end
    if result and result ~= state.language then
        widget:OSPlus_SetOptionsLanguage(result == "pt-BR")
        state.language = result
        if setupUI and state.populated then state.populated=false end
    end
end
local function owned(widget, world, pc)
    return valid(widget) and same(widget:GetWorld(), world) and same(widget:GetOwningPlayer(), pc)
end
-- Both shipped keyboard layouts map Escape to IA_OpenSettings. Enhanced
-- Input checks the action asset's bTriggerWhenPaused on every trigger. Let
-- the game keep its own bindings, UI focus, menu routing and Back behavior.
-- The two assets are shared between worlds, so keep only scalar receipts
-- for flags we actually changed and release them even if the HUD is gone.
local pauseActions = {
    {path="/Game/Prometheus/Input/Actions/IA_OpenSettings.IA_OpenSettings"},
    {path="/Game/Prometheus/UI/Input/Actions/IA_CloseMenu.IA_CloseMenu"},
}
local function syncPauseAction(record, held)
    if not held and not record.address then return end
    local action = StaticFindObject(record.path)
    if not valid(action) or path(action) ~= record.path
        or path(action:GetClass()) ~= "/Script/EnhancedInput.InputAction" then
        record.address = nil
        return
    end
    local address = action:GetAddress()
    if record.address ~= address then record.address = nil end
    local enabled = action.bTriggerWhenPaused
    if held then
        if not record.address and enabled == false then
            record.address = address
            action.bTriggerWhenPaused = true
            assert(action.bTriggerWhenPaused == true, "native paused input was rejected")
        end
    elseif record.address then
        if enabled == true then
            action.bTriggerWhenPaused = false
            assert(action.bTriggerWhenPaused == false, "native paused input did not restore")
        end
        record.address = nil
    end
end
local function syncPauseActions(held)
    for _, record in ipairs(pauseActions) do
        local ok, why = pcall(syncPauseAction, record, held)
        if not ok and record.problem ~= tostring(why) then
            record.problem = tostring(why)
            provider.log("UI paused input unavailable " .. record.path .. " " .. record.problem)
        elseif ok then record.problem = nil end
    end
end
function M.setupPauseChanged(held)
    -- A host action can change pause after this pass sampled its context.
    -- Apply immediately, then reconcile the Practice pane on the next pump.
    syncPauseActions(held == true)
    invalidateNativeCharacterMenu()
    intentPending = true
end
local function hideNativePracticeHint(world, pc, menu)
    -- Shipping InGameMenu_PC owns this RichTextBlock (the native name is
    -- "Into", not "Intro"). Its Hide function only collapses that one hint.
    assert(owned(menu, world, pc), "Native Practice hint HUD owner changed")
    local tree, hint = menu.WidgetTree, menu.PracticeModeIntoText
    assert(valid(tree) and same(tree:GetOuter(), menu) and valid(hint)
        and same(hint:GetOuter(), tree)
        and hint:IsA(StaticFindObject("/Script/UMG.RichTextBlock")), "Native Practice hint tree changed")
    local key = path(hint)
    local previous = nativePracticeHints[key]
    if previous and previous.address == hint:GetAddress() and previous.menuAddress == menu:GetAddress() then return end
    local visibility = hint:GetVisibility()
    if visibility == 1 then return end -- Native already hid it; take no ownership.
    nativePracticeHints[key] = {address=hint:GetAddress(), menu=path(menu), menuAddress=menu:GetAddress(),
        tree=path(tree), treeAddress=tree:GetAddress(), visibility=visibility}
    menu:HidePracticeModeIntroText()
    assert(hint:GetVisibility() == 1, "Native Practice hint did not hide")
end
local function restoreNativePracticeHints(world, pc)
    -- Native menus are pooled. Defer a surviving old owner until the existing
    -- bounded menu handoff observes its current controller/world; never call a
    -- retired wrapper or overwrite a visibility subsequently chosen by native.
    for key, record in pairs(nativePracticeHints) do
        local menu, hint = StaticFindObject(record.menu), StaticFindObject(key)
        if not valid(menu) or not valid(hint) or menu:GetAddress() ~= record.menuAddress
            or hint:GetAddress() ~= record.address then nativePracticeHints[key] = nil
        elseif owned(menu, world, pc) then
            local tree = menu.WidgetTree
            if valid(tree) and path(tree) == record.tree and tree:GetAddress() == record.treeAddress
                and same(tree:GetOuter(), menu) and same(hint:GetOuter(), tree)
                and same(menu.PracticeModeIntoText, hint) and hint:GetVisibility() == 1 then
                hint:SetVisibility(record.visibility)
            end
            nativePracticeHints[key] = nil
        end
    end
    return next(nativePracticeHints) ~= nil
end
local function currentWorld()
    local viewport = H.GetGameViewportClient()
    if not valid(viewport) then return end
    local world = viewport:GetWorld()
    if not valid(world) then return end
    return world, H.GetGameplayStatics():GetPlayerController(world, 0)
end
local function retainedContext(world, pc)
    local current, controller = currentWorld()
    local viewport = H.GetGameViewportClient()
    local instance = valid(viewport) and viewport.GameInstance or nil
    assert(same(current, world) and same(controller, pc) and same(pc:GetWorld(), world)
        and pc:IsLocalController() and valid(instance) and same(instance:GetWorld(), world),
        "Practice UI game instance unavailable")
    if retainedClasses then
        assert(instance:GetAddress() == retainedClasses.address and path(instance) == retainedClasses.path,
            "Practice UI game instance changed")
    end
    return instance
end
local function retainPresentationClasses(world, pc)
    local instance = retainedContext(world, pc)
    if retainedClasses then return end
    assert(not retainingClasses, "Practice UI class retention is already active")
    retainingClasses = true
    local ok, err = pcall(function()
        local receipt = {address=instance:GetAddress(), path=path(instance), classes={}}
        -- Keep exactly our two Lua-accessed classes for this GameInstance's
        -- lifetime. Per-world actors/widgets and Lua wrappers do not pin their
        -- field metadata. Picker owns its authored Tile class dependency.
        for _, classPath in ipairs({ACTOR, WIDGET}) do
            local cls = StaticFindObject(classPath)
            if not valid(cls) then
                cls = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({
                    PackageName=H.FindOrAddFName(classPath:match("^(.+)%.[^.]+$")),
                    AssetName=H.FindOrAddFName(classPath:match("%.([^.]+)$"))})
            end
            assert(valid(cls) and path(cls) == classPath and cls:IsAnyClass(),
                "Practice UI class unavailable")
            assert(same(retainedContext(world, pc), instance), "Practice UI game instance changed while loading")
            local references = instance.ReferencedObjects
            local count = references:GetArrayNum()
            assert(type(count) == "number" and count % 1 == 0 and count >= 0 and count < 4096,
                "Practice UI reference ledger is unavailable")
            local found = false
            for i=1,count do if same(unwrap(references[i]), cls) then found=true;break end end
            if not found then
                references[count+1] = cls
                assert(references:GetArrayNum() == count+1 and same(unwrap(references[count+1]), cls),
                    "Practice UI class retention did not apply")
            end
            assert(same(retainedContext(world, pc), instance), "Practice UI game instance changed during retention")
            receipt.classes[classPath] = cls:GetAddress()
        end
        retainedClasses = receipt -- scalars only; native ReferencedObjects owns the references.
    end)
    retainingClasses = false
    if not ok then error(err) end
end
local function retainedClass(cls, classPath, world, pc)
    assert(retainedClasses, "Practice UI classes are not retained")
    retainedContext(world, pc)
    assert(valid(cls) and path(cls) == classPath and cls:GetAddress() == retainedClasses.classes[classPath],
        "Retained Practice UI class changed")
end
local function updateNativeCharacterMenu(world, pc, admitted, held)
    -- Settings is pooled by the GameInstance. Remember scalar receipts, not
    -- wrappers, so a retained row can be restored when it belongs to the new
    -- current world/controller after travel. Never call into a retired world.
    if not admitted then restoreNativePracticeHints(world, pc) end
    for key, record in pairs(nativeHeldPanes) do
        local pane=StaticFindObject(key)
        if not valid(pane) or pane:GetAddress()~=record.address then nativeHeldPanes[key]=nil
        elseif (not admitted or not held) and owned(pane,world,pc) and same(pane:GetOuter(),StaticFindObject(record.outer)) then
            if pane:GetIsEnabled()==false and record.enabled~=false then pane:SetIsEnabled(record.enabled) end
            nativeHeldPanes[key]=nil
        end
    end
    for key, record in pairs(nativeCharacterRows) do
        local menu, row = StaticFindObject(record.menu), StaticFindObject(record.row)
        if not valid(menu) or not valid(row) or row:GetAddress() ~= record.address then
            nativeCharacterRows[key] = nil
        elseif not admitted and owned(menu, world, pc) and same(row:GetOuter(), menu.WidgetTree) then
            -- Restore only the values we still own; other native changes win.
            if row:GetVisibility() == 1 and record.visibility ~= 1 then row:SetVisibility(record.visibility) end
            if row:GetIsEnabled() == false and record.enabled ~= false then row:SetIsEnabled(record.enabled) end
            nativeCharacterRows[key] = nil
        end
    end
    if not admitted then
        -- A pooled pane can adopt the new local owner after this first cleanup
        -- pass. Keep the bounded handoff alive until its scalar receipts clear.
        if next(nativeCharacterRows) or next(nativeHeldPanes) or next(nativePracticeHints) then
            return "Native Practice character row restoration awaits current ownership"
        end
        return
    end
    local candidates, visible, loaded = {}, {}, 0
    local hubs=FindAllOf("WBP_SettingsHub_C") or {}
    for _, candidate in ipairs(hubs) do
        loaded = loaded + 1
        if owned(candidate, world, pc) then
            candidates[#candidates+1] = candidate
            if candidate.DisplayState ~= 0 then visible[#visible+1] = candidate end
        end
    end
    -- Prepare the unique pooled menu before Escape opens it. If native travel
    -- retained several menus, only one visibly active owner can disambiguate.
    local settings = #visible == 1 and visible[1]
        or #visible == 0 and #candidates == 1 and candidates[1] or nil
    if not settings then
        return string.format("Native Settings hub not ready (loaded=%d owned=%d visible=%d)",
            loaded, #candidates, #visible)
    end
    -- Shipping SettingsHub authors this exact Practice child in its own tree.
    -- Looking through every Settings tab also visits thousands of unrelated
    -- controls. Resolve only the pane and verify its parent chain instead.
    local hubTree = settings.WidgetTree
    if not valid(hubTree) or not same(hubTree:GetOuter(), settings) then
        return "Native Settings hub tree is not ready"
    end
    local pane = StaticFindObject(path(hubTree) .. ".WBP_Settings_Practice")
    if not owned(pane, world, pc) or not same(pane:GetOuter(), hubTree)
        or stringValue(pane:GetClass():GetFName()) ~= "WBP_Settings_Practice_C" then
        return "Native Settings Practice pane is not ready in the current hub"
    end
    local function descendsFrom(widget, ancestor, limit)
        local seen = {}
        for _=1,limit do
            widget = widget:GetParent()
            if not valid(widget) then return false end
            if same(widget, ancestor) then return true end
            local address = widget:GetAddress()
            assert(not seen[address], "Native Practice parent chain repeats a node")
            seen[address] = true
        end
        return false
    end
    local hubRoot = hubTree.RootWidget
    if not valid(hubRoot) or not same(hubRoot:GetOuter(), hubTree)
        or not descendsFrom(pane, hubRoot, 32) then
        return "Native Settings Practice pane is not attached to the current hub"
    end
    local tree = pane.WidgetTree
    if not valid(tree) or not same(tree:GetOuter(), pane) then
        return "Native Practice pane tree is not ready"
    end
    -- This exact Practice pane contains Core/reset/energy controls. Quit Match
    -- belongs to SettingsHub outside it, so leaving Practice remains available.
    if held then
        local key=path(pane)
        if not nativeHeldPanes[key] then nativeHeldPanes[key]={address=pane:GetAddress(),outer=path(hubTree),enabled=pane:GetIsEnabled()} end
        if pane:GetIsEnabled()~=false then pane:SetIsEnabled(false) end
    end
    -- Hide each native row as a unit; Options owns character/bot management.
    local row = StaticFindObject(path(tree) .. ".CharacterSelectBox")
    local dropdown = StaticFindObject(path(tree) .. ".CharacterSelectDropdown")
    if not valid(row) or not valid(dropdown) or not same(row:GetOuter(), tree)
        or not same(dropdown:GetOuter(), tree)
        or not row:IsA(StaticFindObject("/Script/UMG.HorizontalBox"))
        or not dropdown:IsA(StaticFindObject("/Script/UMG.ComboBoxString")) then
        return "Native Practice character row or dropdown is not ready"
    end
    if not descendsFrom(dropdown, row, 16) then
        return "Native Practice character dropdown is not attached to its row"
    end
    local function hideRow(current, label)
        local key = path(current)
        if not nativeCharacterRows[key] then
            nativeCharacterRows[key] = {menu=path(pane), row=key, address=current:GetAddress(),
                visibility=current:GetVisibility(), enabled=current:GetIsEnabled()}
            provider.log("UI native Practice " .. label .. " row hidden; Options owns selection")
        end
        if current:GetIsEnabled() ~= false then current:SetIsEnabled(false) end
        if current:GetVisibility() ~= 1 then current:SetVisibility(1) end
    end
    hideRow(row, "character")
    -- Exact shipping widget names, verified from WBP_Settings_Practice exports.
    -- Keep the native row in normal Practice and restore pooled rows on exit.
    local bots = StaticFindObject(path(tree) .. ".EnemyCharacterBox")
    local spawn = StaticFindObject(path(tree) .. ".SpawnEnemyButton")
    if not valid(bots) or not valid(spawn) or not same(bots:GetOuter(), tree)
        or not same(spawn:GetOuter(), tree)
        or not bots:IsA(StaticFindObject("/Script/UMG.HorizontalBox"))
        or not spawn:IsA(StaticFindObject("/Script/UMG.Button"))
        or not descendsFrom(spawn, bots, 16) then
        return "Native Practice bot row or spawn button is not ready"
    end
    hideRow(bots, "bot")
    return nil,hubs
end
local function refreshNativeCharacterMenu(world, pc, admitted, revision, held)
    admitted = admitted == true
    held = admitted and held==true
    local worldId, pcId = world:GetAddress(), pc:GetAddress()
    if not nativeMenuContext or nativeMenuContext.world ~= worldId or nativeMenuContext.pc ~= pcId
        or nativeMenuContext.admitted ~= admitted or nativeMenuContext.revision ~= revision or nativeMenuContext.held~=held then
        nativeMenuContext = {world=worldId, pc=pcId, admitted=admitted, revision=revision,held=held}
        invalidateNativeCharacterMenu()
    end
    if nativeMenuDirty then
        nativeMenuDirty, nativeMenuAttempts = false, NATIVE_MENU_ATTEMPTS
        -- Guests learn about pause through the replicated world state.
        -- A menu change may also have loaded the Back action for the first time.
        syncPauseActions(held)
    end
    -- A settled pooled Settings row needs no repeated global discovery. Keep
    -- the former behavior only if the existing native lifecycle hook failed.
    if nativeMenuHooked and nativeMenuAttempts == 0 then return end
    nativeMenuAttempts = math.max(0, nativeMenuAttempts - 1)
    local epoch=menuRevision
    local started=admitted and os.clock()
    local ok, result, hubs = pcall(updateNativeCharacterMenu, world, pc, admitted, held)
    if started then
        local ms=math.max(0,(os.clock()-started)*1000)
        menuPerf.samples=menuPerf.samples+1
        menuPerf.firstMs=menuPerf.firstMs or ms
        menuPerf.maxMs=math.max(ms,menuPerf.maxMs)
    end
    if not ok or result then
        local problem = tostring(result)
        if problem ~= nativeMenuProblem then provider.log("UI native character row unavailable: " .. problem) end
        nativeMenuProblem = problem
    else
        nativeMenuProblem, nativeMenuAttempts = nil, 0
        -- Borrow only this pump's successful discovery. Ownership, blocking
        -- state and class are checked again below. Keep nothing live in Lua.
        if hubs and epoch==menuRevision then return {hubs=hubs,epoch=epoch} end
    end
end
local function observeChatInput(group)
    if group.hooksAttempted then return end
    group.hooksAttempted = true
    for _, name in ipairs({"OpenInput", "CloseInput"}) do
        if not chatInputHooks[name] then
            -- These exact functions exist in the shipped chat. In the pinned
            -- UE4SS, authored BP hooks run after the body using callback one.
            -- Registration waits until discovery has found the loaded class.
            local ok, problem = pcall(RegisterHook, CHAT_WIDGET .. ":" .. name, invalidateNativeInput)
            chatInputHooks[name] = ok
            if not ok and chatInputHookProblems[name] ~= tostring(problem) then
                chatInputHookProblems[name] = tostring(problem)
                provider.log("UI chat input notification unavailable; discovery keeps its existing fallback: "
                    .. tostring(problem))
            end
        end
    end
end
local SOCIAL_MENUS = {WBP_SocialModal_C=true, WBP_FriendChatModal_C=true, WBP_FriendChat_StartChatModal_C=true}
local function socialInputBlocked(world, pc)
    -- Friends is a native modal on the HUD router. Check only on an actual
    -- command, including shortcuts, without retaining the top widget or
    -- scanning all social widgets. GetClass on a retired menu can crash UE4SS.
    local hud = pc:GetHUD()
    if not valid(hud) or not hud:IsA(StaticFindObject("/Script/OdyUI.OdyHUD")) then return false end
    local router = hud:GetUIRouter()
    if not valid(router) or not same(router:GetOwningPlayer(), pc) then return false end
    local top = router:GetTopOfStack(true)
    local name = top and top:GetFullName()
    return name ~= nil and SOCIAL_MENUS[name:match("^(%S+) ")] == true
        and owned(top, world, pc) and top.DisplayState ~= 0
end
local function nativeInputBlocked(world, pc, immediate, discovered)
    if not valid(world) or not valid(pc) then return true end
    if immediate ~= false and provider and provider.openFriends and socialInputBlocked(world, pc) then return true end
    local worldId, pcId = world:GetAddress(), pc:GetAddress()
    if not nativeInputCache or nativeInputCache.world ~= worldId or nativeInputCache.pc ~= pcId then
        nativeInputCache = {world=worldId, pc=pcId,
            settings={kind="WBP_SettingsHub_C", rows={}}, chat={kind="WBP_ModChat_C", rows={}}}
        invalidateNativeInput()
    end
    if nativeInputDirty then
        for _, key in ipairs({"settings", "chat"}) do
            local group = nativeInputCache[key]
            group.dirty, group.attempts, group.hooksAttempted = true, NATIVE_MENU_ATTEMPTS, false
        end
        nativeInputDirty = false
    end
    local blocked = false
    for _, key in ipairs({"settings", "chat"}) do
        local group = nativeInputCache[key]
        local notified = key == "settings" and nativeMenuHooked
            or key == "chat" and chatInputHooks.OpenInput and chatInputHooks.CloseInput
        local discover = immediate ~= false or group.dirty or group.attempts > 0 or not notified
        if not discover then
            -- Only scalar path/address/class receipts survive callbacks. Read
            -- the current owner and live blocking flag, never a cached boolean.
            for _, record in ipairs(group.rows) do
                local widget = StaticFindObject(record.path)
                if not owned(widget, world, pc) or widget:GetAddress() ~= record.address
                    or path(widget:GetClass()) ~= record.class then
                    discover, group.attempts = true, NATIVE_MENU_ATTEMPTS
                    break
                end
                if key == "settings" and widget.DisplayState ~= 0
                    or key == "chat" and widget.IsTyping == true then blocked = true end
            end
        end
        if discover then
            group.dirty, group.attempts = false, math.max(0, group.attempts - 1)
            local rows = {}
            -- A player action (including opening the picker) always uses
            -- fresh discovery. A menu event during this tick also invalidates
            -- the borrowed list before it can be consumed.
            local current=key=="settings" and immediate==false and discovered
                and discovered.epoch==menuRevision and discovered.hubs
            for _, widget in ipairs(current or FindAllOf(group.kind) or {}) do
                if owned(widget, world, pc) then
                    rows[#rows+1] = {path=path(widget), address=widget:GetAddress(), class=path(widget:GetClass())}
                    if key == "settings" and widget.DisplayState ~= 0
                        or key == "chat" and widget.IsTyping == true then blocked = true end
                end
            end
            group.rows = rows
            if #rows > 0 then
                group.attempts = 0
                if key == "chat" then observeChatInput(group) end
            end
        end
    end
    return blocked
end
local function livePicker(world, pc)
    if not state or state.world ~= world:GetAddress() or state.pc ~= pc:GetAddress() then return end
    local widget = StaticFindObject(state.widgetPath)
    if owned(widget, world, pc) and path(widget:GetClass()) == WIDGET then
        retainedClass(widget:GetClass(), WIDGET, world, pc)
        return widget
    end
end
-- Practice is a separate Lua mod. Dispatch through the same cooked endpoint
-- as pointer input, only on the live picker in the initiating session.
local feedbackCues = {place=3, reset=9, core=10, spawn=11, remove=12}
local function notifyResult(name,revision)
    if not state or state.revision~=revision or not feedbackCues[name] then return end
    local world,pc = currentWorld()
    local widget = valid(world) and valid(pc) and livePicker(world,pc)
    if widget and valid(StaticFindObject(WIDGET .. ":OSPlus_UIFeedback")) then
        widget:OSPlus_UIFeedback(feedbackCues[name])
    end
end
function M.feedback(name,revision)
    -- Missing audio or an older pak must never reject a completed action.
    pcall(notifyResult,name,revision)
end
local MENU_SHORTCUTS = {
    open_strikers=1, open_awakenings=2, open_players=3,
    open_maps=4, open_bot_studio=6, open_train=7, open_controls=0,
}
local function menuBusy(widget)
    -- Match OverlayIdle and include requests that the pump has not read yet.
    return pending ~= nil or widget.PendingBusy == true or widget.PendingReady == true
        or widget.OverlayBusy == true or widget.OverlayPresetBusy == true
        or widget.StudioWaiting == true or widget.StudioRemoving == true or widget.BotPlacing == true
        or (widget.QueuePendingAction or 0) ~= 0 or (widget.OverlayPendingAction or 0) ~= 0
        or (widget.SetupPendingAction or 0) ~= 0 or (widget.BotPendingAction or 0) ~= 0
        or (widget.SequencePendingAction or 0) ~= 0 or (widget.ScenarioPendingAction or 0) ~= 0
end
function M.inputBlocked(world, pc, menuAction)
    local ok, blocked = pcall(function()
        if nativeInputBlocked(world, pc) then return true end
        local widget = livePicker(world, pc)
        if not valid(widget) then return menuAction ~= nil end
        -- Practice shortcuts stay off while a panel is open, even when
        -- normal movement and abilities are available behind it.
        if widget.IsOpen == true or widget.BotPlacing == true or widget.OpenRequestReady == true
            or widget.OverlayPresetBusy == true then return true end
        -- A Start/Retry shortcut must not overtake a pending UI change.
        return menuBusy(widget) or menuAction ~= nil and not MENU_SHORTCUTS[menuAction]
    end)
    return not ok or blocked == true
end
function M.openShortcut(action, current)
    local kind = MENU_SHORTCUTS[action]
    if not kind or not current or not state or not state.populated or fault
        or current.revision ~= state.revision or not valid(current.world) or not valid(current.pc)
        or (kind == 4 or kind == 6 or kind == 7) and current.canEditArena ~= true then return false end
    local widget = livePicker(current.world, current.pc)
    if not valid(widget) or not same(widget:GetParent(), StaticFindObject(state.canvasPath))
        or widget.SessionRevision ~= current.revision or widget.CanOpen ~= true
        or widget.IsOpen == true or widget.OpenRequestReady == true or menuBusy(widget)
        or kind == 6 and widget.OverlayCanEdit ~= true then return false end
    if action=="open_controls" then
        if widget.OverlayPaused or widget.StudioRetryConfirm or not widget.OSPlus_SetPlayHUD
            or not provider.playAccess or state.playRequest then return false end
        -- Resolve the toggle on the next intent pump, rechecking native
        -- focus and permission before making any surface accept clicks.
        state.playRequest, intentPending = true, true
        return true
    end
    -- Use the same deferred focus path as a HUD click. The pump rechecks
    -- permissions and native focus even if they change after the key press.
    widget:OSPlus_RequestOpen(kind)
    if widget.OpenRequestReady ~= true or widget.OpenRequestKind ~= kind then return false end
    intentPending = true
    return true
end
local function diagnosticValue(read)
    local ok, value = pcall(read)
    return (ok and tostring(value) or "error:" .. tostring(value)):gsub("[\r\n]", " "):sub(1, 400)
end
local function hudCanvas(world, pc, ps, inspect)
    -- Widgets can outlive their actor HUD and follow the persistent local
    -- player's new world/controller. Only the current native router stack
    -- identifies the active surface; pooled/global widgets are not candidates.
    local native = pc:GetHUD()
    if not valid(native) then return nil, "native_hud=absent", "native_hud_absent" end
    if not native:IsA(StaticFindObject("/Script/OdyUI.OdyHUD"))
        or not same(native:GetWorld(), world) or not same(native:GetOwningPlayerController(), pc) then
        return nil, "native_hud=owner_mismatch", "native_hud_owner_differs"
    end
    local router = native:GetUIRouter()
    if not valid(router) then return nil, "native_router=absent", "native_router_absent" end
    if not router:IsA(StaticFindObject("/Script/OdyUI.OdyUIRouter")) then
        return nil, "native_router=class_mismatch", "native_router_class_differs"
    end
    local stack = router.MenuStack.Stack
    local stackCount = stack:GetArrayNum()
    assert(stackCount >= 0 and stackCount <= 64, "Native HUD menu stack is unbounded")
    local found
    local selected
    local counts = {owned=0, controllerPS=0, netOwner=0, tree=0, root=0, outer=0, canvas=0}
    for i=1,stackCount do
        local hud = unwrap(unwrap(stack[i]).Menu)
        if owned(hud, world, pc) and stringValue(hud:GetClass():GetFName()) == "WBP_InGameMenu_PC_C" then
            counts.owned = counts.owned + 1
            if inspect then
                local diagnosticTree = hud.WidgetTree
                local diagnosticRoot = valid(diagnosticTree) and diagnosticTree.RootWidget or nil
                provider.log("UI HUD index=" .. counts.owned .. " path=" .. tostring(path(hud))
                    .. " controller_ps_matches=" .. tostring(same(pc.PlayerState, ps))
                    .. " net_owner_matches=" .. diagnosticValue(function() return same(hud:GetNetOwnerPMPlayerState(), ps) end)
                    .. " visibility=" .. diagnosticValue(function() return hud:GetVisibility() end)
                    .. " in_viewport=" .. diagnosticValue(function() return hud:IsInViewport() end)
                    .. " tree_valid=" .. tostring(valid(diagnosticTree))
                    .. " root_valid=" .. tostring(valid(diagnosticRoot))
                    .. " tree_outer_matches=" .. diagnosticValue(function() return valid(diagnosticTree) and same(diagnosticTree:GetOuter(), hud) end)
                    .. " root_outer_matches=" .. diagnosticValue(function() return valid(diagnosticRoot) and same(diagnosticRoot:GetOuter(), diagnosticTree) end)
                    .. " root_class=" .. diagnosticValue(function() return valid(diagnosticRoot) and path(diagnosticRoot:GetClass()) or "none" end)
                    .. " buttons_hidden=" .. diagnosticValue(function() return hud.bAbilityButtonsHidden end)
                    .. " switcher_valid=" .. diagnosticValue(function() return valid(hud.AbilitiesVisualSwitcher) end)
                    .. " switcher_visibility=" .. diagnosticValue(function() return valid(hud.AbilitiesVisualSwitcher) and hud.AbilitiesVisualSwitcher:GetVisibility() or "none" end))
            end
            if same(hud:GetNetOwnerPMPlayerState(), ps) then counts.netOwner = counts.netOwner + 1 end
            -- owned() already matched this HUD's owning controller to pc. The
            -- native HUD can leave its independent cached NetOwner unset even
            -- when that controller and the HUD tree belong to this session.
            -- See docs/learnings/practice-ui-runtime-attachment-and-callback-abort.md.
            if same(pc.PlayerState, ps) then
                counts.controllerPS = counts.controllerPS + 1
                local tree = hud.WidgetTree
                if valid(tree) then counts.tree = counts.tree + 1 end
                local root = valid(tree) and tree.RootWidget or nil
                if valid(root) then
                    counts.root = counts.root + 1
                    if same(tree:GetOuter(), hud) and same(root:GetOuter(), tree) then
                        counts.outer = counts.outer + 1
                        if root:IsA(StaticFindObject("/Script/UMG.CanvasPanel")) then
                            counts.canvas = counts.canvas + 1
                            found, selected = root, hud
                        end
                    end
                end
            end
        end
    end
    local summary = "stack_entries=" .. stackCount .. " owned_huds=" .. counts.owned .. " controller_ps_matches=" .. counts.controllerPS
        .. " net_owner_matches=" .. counts.netOwner
        .. " valid_trees=" .. counts.tree .. " valid_roots=" .. counts.root
        .. " outer_matches=" .. counts.outer .. " canvases=" .. counts.canvas
    -- Actual duplicate menus on the active stack still defer safely. Retired
    -- native widgets outside it never participate in this readiness check.
    if counts.canvas > 1 then return nil, summary, "hud_ambiguous" end
    local reason = counts.owned == 0 and "owned_hud_absent" or counts.controllerPS == 0 and "hud_controller_ps_differs"
        or counts.tree == 0 and "hud_tree_absent" or counts.root == 0 and "hud_root_absent"
        or counts.outer == 0 and "hud_outer_differs" or counts.canvas == 0 and "hud_root_not_canvas" or "ready"
    return found, summary, reason, selected
end
-- Read only the current HUD's descendants, including nested UserWidgets.
-- Old ability widgets have the same misleading GI/local-player ownership as
-- old menus; they must not affect the native character-ready notification.
function M.nativeHud(world, pc, ps)
    local root, _, reason, menu = hudCanvas(world, pc, ps)
    if not valid(root) then return nil, {}, reason, {} end
    local buttons, legacyButtons, seen, count = {}, {}, {}, 0
    local userClass, panelClass = StaticFindObject("/Script/UMG.UserWidget"), StaticFindObject("/Script/UMG.PanelWidget")
    -- Keep depth-first order without nested Lua/reflected-call stack growth.
    -- A panel continuation reads only its next child, retaining the same
    -- per-panel/global limits and duplicate detection as the recursive walk.
    local work = {{widget=root}}
    while #work > 0 do
        local frame = work[#work]
        if frame.nextIndex ~= nil then
            if frame.nextIndex >= frame.children then work[#work] = nil
            else
                local index = frame.nextIndex
                frame.nextIndex = index+1
                work[#work+1] = {widget=frame.widget:GetChildAt(index)}
            end
        else
            local widget = frame.widget
            assert(valid(widget), "Current HUD contains an unavailable widget")
            local address = widget:GetAddress()
            assert(not seen[address], "Current HUD widget hierarchy contains a repeated node")
            seen[address], count = true, count+1
            assert(count <= 4096, "Current HUD widget hierarchy is unbounded")
            local widgetType = widget:GetClass()
            local widgetClass = stringValue(widgetType:GetFName())
            if widgetClass == "WBP_PracticePicker_C" and path(widgetType) == WIDGET then
                -- Our attached display never contains native ability widgets.
                -- Do not inspect its dynamic catalogs, including while closed.
                -- The exact package prevents excluding an unrelated namesake.
                work[#work] = nil
            else
                if widgetClass == "WBP_AbilityButton_PC_New_C" then
                    assert(owned(widget, world, pc), "Current HUD ability widget has a different owner")
                    buttons[#buttons+1] = widget
                elseif widgetClass == "WBP_AbilityButton_PC_C" then
                    assert(owned(widget, world, pc), "Current HUD legacy ability widget has a different owner")
                    legacyButtons[#legacyButtons+1] = widget
                end
                if widget:IsA(userClass) then
                    work[#work] = nil
                    local tree = widget.WidgetTree
                    if valid(tree) and valid(tree.RootWidget) then
                        assert(same(tree:GetOuter(), widget) and same(tree.RootWidget:GetOuter(), tree),
                            "Nested native HUD widget tree has a different owner")
                        work[#work+1] = {widget=tree.RootWidget}
                    end
                elseif widget:IsA(panelClass) then
                    local children = widget:GetChildrenCount()
                    assert(children >= 0 and children <= 512, "Current HUD panel is unbounded")
                    frame.nextIndex, frame.children = 0, children
                else work[#work] = nil end
            end
        end
    end
    return menu, buttons, #buttons > 0 and "ready" or "native_abilities_pending", legacyButtons
end
-- Read-only presentation receipt for the session owner's loading cover. This
-- never mounts, changes focus, or accepts an old world's surviving HUD.
function M.isPresentationReady(world, pc, ps, revision)
    local ok, ready, reason = pcall(function()
        if not initialized or not valid(world) or not valid(pc) or not valid(ps) then
            return false, "presentation_context_unavailable"
        end
        local current, controller = currentWorld()
        if not same(current, world) or not same(controller, pc) or not same(pc.PlayerState, ps) then
            return false, "presentation_context_changed"
        end
        if not state or state.world ~= world:GetAddress() or state.pc ~= pc:GetAddress()
            or state.ps ~= ps:GetAddress() or state.revision ~= revision then
            return false, "presentation_epoch_unmounted"
        end
        local epoch = world:GetAddress() .. ":" .. pc:GetAddress() .. ":" .. revision
        if fault == epoch then return false, "presentation_fault" end
        if state.populated ~= true then return false, "presentation_catalog_pending" end
        local widget = livePicker(world, pc)
        if not valid(widget) then return false, "presentation_picker_unavailable" end
        local canvas, _, hudReason = hudCanvas(world, pc, ps)
        if not valid(canvas) then return false, hudReason end
        if path(canvas) ~= state.canvasPath or not same(widget:GetParent(), canvas) then
            return false, "presentation_parent_changed"
        end
        return true, "ready"
    end)
    if not ok then return false, "presentation_read_failed: " .. tostring(ready) end
    return ready == true, reason
end
local function presentationActor(world)
    local found, exact, inWorld, live = nil, 0, 0, 0
    for _, actor in ipairs(FindAllOf("ModActor_C") or {}) do
        if valid(actor) and path(actor:GetClass()) == ACTOR then
            exact = exact + 1
            if same(actor:GetWorld(), world) then
                inWorld = inWorld + 1
                if not actor:IsActorBeingDestroyed() then
                    live = live + 1
                    assert(not found, "More than one current Practice UI actor")
                    found = actor
                end
            end
        end
    end
    return found, "exact_actors=" .. exact .. " current_world_actors=" .. inWorld .. " live_actors=" .. live
end
local function ensurePresentationActor(ctx)
    retainPresentationClasses(ctx.world, ctx.pc)
    local actor, summary = presentationActor(ctx.world)
    if ctx.ready ~= true then return actor, summary end
    local function verifyContext()
        local world, pc = currentWorld()
        assert(same(world, ctx.world) and same(pc, ctx.pc) and same(pc.PlayerState, ctx.ps),
            "Practice presentation context changed")
    end
    local function adopt(value)
        assert(valid(value) and path(value:GetClass()) == ACTOR and same(value:GetWorld(), ctx.world)
            and not value:IsActorBeingDestroyed(), "Practice presentation actor differs from the current world")
        retainedClass(value:GetClass(), ACTOR, ctx.world, ctx.pc)
        local owner = value:GetOwner()
        assert(not valid(owner) or same(owner, ctx.pc), "Practice presentation actor has another owner")
        if not valid(owner) then value:SetOwner(ctx.pc) end
        assert(same(value:GetOwner(), ctx.pc), "Practice presentation actor owner readback failed")
        return value
    end
    verifyContext()
    if valid(actor) then return adopt(actor), summary end
    -- Seamless travel does not run UEngine::LoadMap, the installed BP loader's
    -- automatic spawn hook. Retain only a scalar attempt for this admitted world.
    local worldKey = ctx.world:GetAddress() .. ":" .. tostring(path(ctx.world))
    assert(presentationAttempt ~= worldKey, "Practice presentation actor creation already attempted in this world")
    presentationAttempt = worldKey
    local actorClass = StaticFindObject(ACTOR)
    if not valid(actorClass) then
        actorClass = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({
            PackageName=H.FindOrAddFName(ROOT .. "ModActor"), AssetName=H.FindOrAddFName("ModActor_C")})
    end
    assert(valid(actorClass) and path(actorClass) == ACTOR
        and actorClass:IsA(StaticFindObject("/Script/Engine.BlueprintGeneratedClass")),
        "Cooked Practice presentation class unavailable")
    retainedClass(actorClass, ACTOR, ctx.world, ctx.pc)
    -- Asset loading can run callbacks. Recheck ownership and the loader's actor
    -- before spawning; both paths execute synchronously on the game thread.
    verifyContext()
    actor, summary = presentationActor(ctx.world)
    if valid(actor) then return adopt(actor), summary end
    actor = ctx.world:SpawnActor(actorClass, {X=0,Y=0,Z=0}, {Pitch=0,Yaw=0,Roll=0})
    adopt(actor)
    local observed
    observed, summary = presentationActor(ctx.world)
    assert(same(observed, actor), "Practice presentation spawn readback differs")
    provider.log("UI created presentation actor in admitted Practice world")
    return actor, summary
end
function M.snapshot()
    if menuPerf.samples>0 then
        provider.log(string.format("PERF trigger=F6 action=practice_pane session_samples=%d first_ms=%.2f max_ms=%.2f",
            menuPerf.samples,menuPerf.firstMs,menuPerf.maxMs))
    end
    local world, pc = currentWorld()
    local widget = valid(world) and valid(pc) and livePicker(world, pc) or nil
    provider.log("UI snapshot attached=" .. tostring(valid(widget)) .. " open="
        .. tostring(valid(widget) and widget.IsOpen == true) .. " characters="
        .. tostring(state and state.characters and #state.characters or 0) .. " awakenings="
        .. tostring(state and state.awakenings and #state.awakenings or 0)
        .. " pending=" .. tostring(pending and pending.id or "none") .. " fault=" .. tostring(fault ~= nil))
    if not valid(world) or not valid(pc) then provider.log("UI inspection current_world_or_controller_unavailable") return end
    local ok, ctx, reason = pcall(provider.context)
    for _, record in ipairs(pauseActions) do
        provider.log("UI paused input " .. record.path:match("%.([^.]+)$")
            .. " held=" .. tostring(ok and ctx and ctx.setupHeld == true)
            .. " enabled=" .. diagnosticValue(function()
                local action = StaticFindObject(record.path)
                if valid(action) then return action.bTriggerWhenPaused end
                return "unloaded"
            end)
            .. " owned=" .. tostring(record.address ~= nil))
    end
    provider.log("UI provider result=" .. (not ok and "error" or ctx and "present" or "denied")
        .. " ready=" .. tostring(ok and ctx and ctx.ready == true or false)
        .. " detail=" .. diagnosticValue(function() return not ok and ctx or reason or "none" end))
    local ps = pc.PlayerState
    local hudOK, hudOrError, hudSummary, hudReason = pcall(hudCanvas, world, pc, ps, true)
    provider.log("UI HUD selection " .. (hudOK and (hudSummary .. " reason=" .. hudReason)
        or diagnosticValue(function() return hudOrError end)))
    local actorOK, actorOrError, actorSummary = pcall(presentationActor, world)
    provider.log("UI actor selection " .. (actorOK and actorSummary or diagnosticValue(function() return actorOrError end)))
    for _, kind in ipairs({"WBP_AbilityButton_PC_C", "WBP_AbilityButton_PC_New_C"}) do
        provider.log("UI ability_widgets class=" .. kind .. " " .. diagnosticValue(function()
            local ownedCount, visibleCount, psMatches = 0, 0, 0
            for _, button in ipairs(FindAllOf(kind) or {}) do
                if owned(button, world, pc) then
                    ownedCount = ownedCount + 1
                    local visibility = button:GetVisibility()
                    if visibility == 0 or visibility == 3 or visibility == 4 then visibleCount = visibleCount + 1 end
                    if kind == "WBP_AbilityButton_PC_New_C" and same(button.PlayerState, ps) then psMatches = psMatches + 1 end
                end
            end
            return "owned=" .. ownedCount .. " visible=" .. visibleCount .. " new_style_ps_matches=" .. psMatches
        end))
    end
    provider.log("UI input_blocked=" .. diagnosticValue(function() return nativeInputBlocked(world, pc) end))
    if valid(widget) then
        provider.log("UI focus " .. diagnosticValue(function()
            return "picker=" .. tostring(widget:HasUserFocus(pc))
                .. " descendant=" .. tostring(widget:HasUserFocusedDescendants(pc))
                .. " kind=" .. tostring(widget.ActiveKind)
        end))
    end
end
local lastMountWait
local function mountWait(ctx, reason, detail)
    local key = ctx.world:GetAddress() .. ":" .. ctx.pc:GetAddress() .. ":" .. ctx.revision .. ":" .. reason
    if lastMountWait ~= key then
        lastMountWait = key
        provider.log("UI mount waiting=" .. reason .. " " .. detail)
    end
end
local function nativeFont(assetPath)
    local font = StaticFindObject(assetPath)
    if not valid(font) then
        local packageName, assetName = assetPath:match("^(.+)%.([^%.]+)$")
        font = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({
            PackageName=H.FindOrAddFName(packageName), AssetName=H.FindOrAddFName(assetName)})
    end
    assert(valid(font) and font:IsA(StaticFindObject("/Script/Engine.Font")), "Native Practice font unavailable")
    return font
end
local function mount(ctx)
    local canvas, hudSummary, hudReason, menu = hudCanvas(ctx.world, ctx.pc, ctx.ps)
    if not valid(canvas) then mountWait(ctx, hudReason, hudSummary) return nil end
    local actor, actorSummary = ensurePresentationActor(ctx)
    if not valid(actor) then mountWait(ctx, "presentation_actor_absent", actorSummary) return nil end
    lastMountWait = nil
    local widget = actor:OSPlus_GetOrCreatePicker(ctx.pc)
    assert(owned(widget, ctx.world, ctx.pc) and path(widget:GetClass()) == WIDGET,
        "Practice picker ownership differs from the current HUD")
    retainedClass(widget:GetClass(), WIDGET, ctx.world, ctx.pc)
    listenForIntents()
    widget:OSPlus_Close(false)
    -- Fonts exist in the game but are not copied into the authoring project.
    -- BP preserves its authored sizes/styles and owns the resulting references.
    widget:OSPlus_SetFonts(nativeFont(FONT_BODY), nativeFont(FONT_HEADING))
    local oldParent = widget:GetParent()
    assert(not valid(oldParent) or same(oldParent, canvas), "Practice picker already has another owner")
    if not valid(oldParent) then
        local slot = canvas:AddChildToCanvas(widget)
        assert(valid(slot), "Practice HUD attachment did not return a canvas slot")
        slot:SetAnchors({Minimum={X=0,Y=0}, Maximum={X=1,Y=1}})
        -- The picker owns its panel margins and an open-only outside-click
        -- surface. Cover the HUD so a click that dismisses a panel cannot
        -- also activate an underlying control.
        slot:SetOffsets({Left=0,Top=0,Right=0,Bottom=0})
        slot:SetAlignment({X=0,Y=0})
        slot:SetAutoSize(false)
        slot:SetZOrder(20)
    end
    assert(same(widget:GetParent(), canvas), "Practice HUD attachment readback failed")
    -- A fresh picker never briefly claims a Strike on the way into play.
    -- Keep compatibility with the previous cooked picker until upgraded.
    local guarded=provider.playAccess and widget.OSPlus_SetPlayHUD
    widget:SetVisibility(guarded and 3 or 4) -- HitTestInvisible / SelfHitTestInvisible
    widget:OSPlus_SetSession(ctx.pc, ctx.revision, true, ctx.canCharacter == true, ctx.canAwakening == true)
    widget:OSPlus_SetMapAvailability(ctx.canMap == true)
    state = {world=ctx.world:GetAddress(), pc=ctx.pc:GetAddress(), ps=ctx.ps:GetAddress(),
        revision=ctx.revision, widgetPath=path(widget), canvasPath=path(canvas), populated=false}
    local hintOK, hintError = pcall(hideNativePracticeHint, ctx.world, ctx.pc, menu)
    if not hintOK then provider.log("UI native Practice hint unchanged: " .. tostring(hintError)) end
    provider.log("UI mounted in current native Practice HUD revision=" .. ctx.revision)
    return widget
end
local function readSelection(ctx, widget)
    local selected, equipped = nil, {}
    local character = ctx.ps.ChosenCharacterData
    if valid(character) then
        selected = stringValue(character:GetCharacterId())
        -- The HUD button always represents the local player. Publish before
        -- the shared picker substitutes the bot or clears a spawn selection.
        -- Keep only the ID for this mount, never a retained character wrapper.
        if selected ~= state.strikerId and selected ~= "" and selected ~= "None"
            and widget.OSPlus_SetPracticeStriker then
            widget:OSPlus_SetPracticeStriker(character)
            state.strikerId = selected
        end
    end
    local target=setupUI and setupUI.powerTarget and setupUI:powerTarget()
    if target and widget.ActiveKind==2 and widget.IsOpen then return selected,target.equipped end
    local trainings = ctx.ps.EquippedTrainings
    local count = trainings:GetArrayNum()
    assert(count >= 0 and count <= 128, "Unexpected equipped awakening count")
    for i = 1, count do
        local asset = unwrap(trainings[i])
        assert(valid(asset), "Equipped awakening data unavailable")
        equipped[stringValue(asset:GetTrainingId())] = true
    end
    if setupUI and setupUI:spawnSelection() then selected=nil
    else selected=setupUI and setupUI:selectedCharacter() or selected end
    return selected, equipped
end
-- Library searches cover the whole collection. Only rows being displayed
-- need live assets. The catalog already has localized, detached names.
local function presetSearchLabel(id)
    if not state or not state.populated or type(id)~="string" then return end
    local byId
    if id:sub(1,4)=="GTD_" then byId=state.terrainIndex
    elseif id:sub(1,3)=="CD_" then byId=state.strikerIndex end
    local row=byId and byId[id]
    return row and row.name
end
-- Resolve only catalog entries we actually published in this world. A shared
-- setup never supplies object paths, actor references or display labels.
local function presetLabel(id)
    if not state or not state.populated or type(id)~="string" then return nil end
    if id:sub(1,3)=="TD_" then
        for _,row in ipairs(state.awakenings or {})do
            if row.id==id then
                -- The local catalog already resolved the name and legacy
                -- suffix. A six-bot preview needs no repeat asset lookups.
                return row.name
            end
        end
        return
    end
    local terrain=id:sub(1,4)=="GTD_"
    for _,row in ipairs((terrain and state.maps or state.characters) or {}) do
        if row.id==id then
            -- Only pass a current, typed catalog object to the preview in
            -- this callback. Never load an asset path supplied by a file.
            local ok,label,data=pcall(function()
                local asset=StaticFindObject(row.asset_path)
                if not valid(asset) then return end
                if terrain and asset:IsA(StaticFindObject("/Script/Prometheus.PMGameTerrainData"))
                    and stringValue(asset:GetFName())==row.id then return stringValue(asset.Name),asset end
                if not terrain and asset:IsA(StaticFindObject("/Script/Prometheus.PMCharacterData"))
                    and stringValue(asset:GetCharacterId())==row.id then return stringValue(asset.InGameName),asset end
            end)
            if ok and label and label~="" then return label,data end
            return id:match("^[^_]+_(.+)") or id
        end
    end
end

local function populate(ctx, widget)
    local rotation = provider.readRotation and provider.readRotation(ctx.world) or nil
    local characters, strikerIndex, charError = catalog.readCharacters(ctx.catalog)
    local awakenings, _, awakeningError = catalog.readAwakenings(ctx.trainingSetup, rotation, state.language)
    local maps, terrainIndex, mapError = catalog.readMaps(ctx.normalFormat, rotation)
    assert(characters, charError)
    assert(awakenings and #awakenings > 0, awakeningError or "Supported awakenings unavailable")
    -- An optional catalog must not retire the already working character and
    -- awakening picker. Keep only Maps disabled if native map data is absent.
    local mapsAvailable = maps ~= nil and #maps > 0
    if not mapsAvailable then
        provider.log("UI maps unavailable: " .. tostring(mapError or "Supported maps unavailable"))
        maps = {}
    end
    local selected, equipped = readSelection(ctx, widget)
    widget:OSPlus_BeginCatalog(1)
    for _, row in ipairs(characters) do
        -- This same game-thread callback has just validated all membership.
        -- Reacquire the proven asset without rescanning the entire catalog N times.
        local asset = StaticFindObject(row.asset_path)
        assert(valid(asset) and asset:IsA(StaticFindObject("/Script/Prometheus.PMCharacterData"))
            and stringValue(asset:GetCharacterId()) == row.id, "Character data changed during catalog publication")
        widget:OSPlus_AddCharacter(H.FindOrAddFName(row.id), asset, selected == row.id)
    end
    widget:OSPlus_EndCatalog()
    widget:OSPlus_BeginCatalog(2)
    local group
    for _, row in ipairs(awakenings) do
        if setupUI and row.rotation ~= group then
            group=row.rotation
            local pt=state.language=="pt-BR"
            widget:OSPlus_AddCatalogHeading(2, group=="current" and (pt and "EM ROTAÇÃO" or "IN ROTATION")
                or group=="other" and (pt and "OUTROS DESPERTARES" or "OTHER AWAKENINGS")
                or (pt and "ROTAÇÃO NÃO CONFIRMADA" or "ROTATION UNCONFIRMED"))
        end
        local asset = StaticFindObject(row.asset_path)
        assert(valid(asset) and asset:IsA(StaticFindObject("/Script/Prometheus.PMTrainingData"))
            and stringValue(asset:GetTrainingId())==row.id,"Awakening data changed during catalog publication")
        widget:OSPlus_AddAwakening(H.FindOrAddFName(row.id), asset, equipped[row.id] == true)
        if setupUI and row.legacy_counterpart and row.rotation ~= "current" then
            widget:OSPlus_SetAwakeningDisplay(H.FindOrAddFName(row.id), row.name, row.description or "")
        end
    end
    widget:OSPlus_EndCatalog()
    widget:OSPlus_BeginCatalog(4)
    group=nil
    for _, row in ipairs(maps) do
        if setupUI and row.rotation ~= group then
            group=row.rotation
            local pt=state.language=="pt-BR"
            widget:OSPlus_AddCatalogHeading(4, group=="current" and (pt and "EM ROTAÇÃO" or "IN ROTATION")
                or group=="other" and (pt and "OUTRAS ARENAS" or "OTHER ARENAS")
                or (pt and "ROTAÇÃO NÃO CONFIRMADA" or "ROTATION UNCONFIRMED"))
        end
        local asset = StaticFindObject(row.asset_path)
        assert(valid(asset) and asset:IsA(StaticFindObject("/Script/Prometheus.PMGameTerrainData"))
            and stringValue(asset:GetFName()) == row.id, "Map data changed during catalog publication")
        widget:OSPlus_AddMap(H.FindOrAddFName(row.id), asset, ctx.mapReady == true and ctx.mapId == row.id)
    end
    widget:OSPlus_EndCatalog()
    state.characters, state.awakenings, state.populated = characters, awakenings, true
    state.maps, state.mapId = maps, ctx.mapReady and ctx.mapId or nil
    state.strikerIndex, state.terrainIndex = strikerIndex, mapsAvailable and terrainIndex or nil
    -- Current terrain can be valid even if it is absent from the selectable
    -- catalog. Pass the native data to the widget without retaining the object.
    if widget.OSPlus_SetSetupMap then widget:OSPlus_SetSetupMap(ctx.mapData) end
    state.mapsAvailable = mapsAvailable
    state.selected, state.equipped = selected, equipped -- last pushed display, not authoritative selection
    provider.log("UI catalog characters=" .. #characters .. " supported_awakenings=" .. #awakenings .. " supported_maps=" .. #maps)
end
local function refreshSelection(ctx, widget)
    local selected, equipped = readSelection(ctx, widget)
    if ctx.ready and selected ~= state.selected then
        for _, row in ipairs(state.characters) do
            if row.id == selected or row.id == state.selected then
                widget:OSPlus_ConfirmItem(H.FindOrAddFName(row.id), row.id == selected)
            end
        end
        state.selected = selected
    end
    for _, row in ipairs(state.awakenings) do
        if (equipped[row.id] == true) ~= (state.equipped[row.id] == true) then
            widget:OSPlus_ConfirmItem(H.FindOrAddFName(row.id), equipped[row.id] == true)
        end
    end
    state.equipped = equipped
    if ctx.mapReady and ctx.mapId ~= state.mapId then
        for _, row in ipairs(state.maps) do
            if row.id == ctx.mapId or row.id == state.mapId then
                widget:OSPlus_ConfirmItem(H.FindOrAddFName(row.id), row.id == ctx.mapId)
            end
        end
        state.mapId = ctx.mapId
        if widget.OSPlus_SetSetupMap then widget:OSPlus_SetSetupMap(ctx.mapData) end
    end
    return selected, equipped
end
local function cancel(widget, message)
    pending = nil
    widget:OSPlus_CancelPending()
    widget:OSPlus_SetStatus(message or "")
end
local function consume(ctx, widget)
    local pt = state.language == "pt-BR"
    if widget.IsOpen ~= true and pending then
        pending = nil
        widget:OSPlus_SetStatus("")
    end
    if ctx.requestRejected and pending then
        cancel(widget, pt and "O líder não pôde aplicar a seleção. Aguarde seu personagem ficar pronto."
            or "The host could not apply this selection. Try again when your character is ready.")
        return
    end
    if widget.OpenRequestReady == true then
        local kind = widget.OpenRequestKind
        widget.OpenRequestReady = false
        if kind == 0 and ctx.setupHeld == true then kind = ctx.host == false and 3 or 6 end
        local allowed = kind == 0 or kind == 5
            or kind == 1 and ctx.canCharacter or kind == 2 and ctx.canAwakening
            or kind == 3 and ctx.ready or kind == 4 and ctx.canMap and state.mapsAvailable
            or (kind == 6 or kind == 7) and ctx.canManageShared
        if allowed and not menuBusy(widget) and not nativeInputBlocked(ctx.world, ctx.pc) then
            -- The sequence shortcut is still useful in an empty session.
            -- Open the team setup where the first bot can be added.
            if kind == 6 and provider.setupSnapshot then
                local ok, roster = pcall(provider.setupSnapshot)
                if not ok or not roster or roster.pending then return end
                kind = 3
                for _,row in ipairs(roster.roster) do if row.isBot then kind = 6; break end end
            end
            -- The persistent Character entry always refers to the player.
            -- Bot character/spawn flows navigate directly to this catalog and
            -- retain their target until an explicit personal entry replaces it.
            if (kind == 1 or kind == 2) and setupUI and setupUI:clearCharacterTarget(widget) then
                widget:OSPlus_SetStatus("")
                -- Reset the title source before Open reconstructs the page.
                if widget.OSPlus_SetPersonal then widget:OSPlus_SetPersonal(0,0,false,false,false,"") end
            end
            widget:OSPlus_Open(kind)
            if setupUI and setupUI.syncNavigation then setupUI:syncNavigation(widget,true) end
            -- Retire the bot caption in the same frame as a portrait click.
            if widget.IsOpen == true and (kind == 1 or kind == 2) and setupUI then
                local ok,why = pcall(setupUI.personalTick,setupUI,ctx,widget,false,pt)
                if not ok then provider.log("UI player controls unavailable: "..tostring(why)) end
            end
            if widget.IsOpen == true and (kind == 1 or kind == 2 or kind == 3 or kind == 6) then intentPending = true end
        end
    end
    if widget.PendingReady == true then
        local revision, kind = widget.PendingRevision, widget.PendingKind
        local id, desired = stringValue(widget.PendingItemId), widget.PendingEquipped
        widget.PendingReady = false -- consume once, even when validation refuses
        local allowed = kind == 1 and ctx.canCharacter or kind == 2 and ctx.canAwakening
            or kind == 4 and ctx.canMap and state.mapsAvailable
        -- Leaving the shared character page retires the bot target. Never
        -- reinterpret a delayed click on that page as a personal selection.
        if pending or not allowed or revision ~= ctx.revision or widget.IsOpen ~= true or kind ~= widget.ActiveKind
            or nativeInputBlocked(ctx.world, ctx.pc) or type(desired) ~= "boolean" then
            cancel(widget, pt and "Seleção indisponível. Aguarde seu personagem ficar pronto."
                or "Selection unavailable. Try again when your character is ready.")
            return
        end
        -- A bot selection is a synchronous host operation. Do not use the
        -- player's asynchronous confirmation path, even after a rejected write.
        local target=kind==2 and setupUI and setupUI.powerTarget and setupUI:powerTarget()
        if target then
            local ok,why=pcall(function()
                assert(ctx.host and ctx.canManageShared and ctx.setupHeld and not target.unavailable
                    and target.revision==revision and target.generation==provider.setupGeneration(),
                    "Selected bot changed")
                assert(provider.chooseBotAwakening(target.token,id,desired,revision))
                target.equipped=assert(provider.botAwakenings(target.token,revision))
                target.generation=provider.setupGeneration()
                assert((target.equipped[id]==true)==desired,"Bot awakening readback changed")
            end)
            if not ok then
                provider.log("UI bot awakening rejected: "..tostring(why))
                target.generation=nil
                cancel(widget,pt and "Não foi possível alterar o despertar do bot." or "Could not change this bot’s awakening.")
                return
            end
            widget:OSPlus_ConfirmItem(H.FindOrAddFName(id),desired)
            widget:OSPlus_SetStatus("")
            state.equipped[id]=desired or nil
            refreshSelection(ctx,widget)
            return
        end
        if kind==1 and desired and setupUI and setupUI:spawnSelection() then
            local team=setupUI:spawnSelection()
            local template=setupUI.spawnTemplate and setupUI:spawnTemplate()
            local ok,why=pcall(function()
                assert(botUI,"Bot creation is unavailable")
                local name,characterData=id,nil
                for _,row in ipairs(state.characters)do
                    if row.id==id then
                        local asset=StaticFindObject(row.asset_path)
                        assert(valid(asset),"Selected bot character is unavailable")
                        characterData=asset
                        name=stringValue(asset.InGameName)
                        break
                    end
                end
                widget:OSPlus_CancelPending()
                botUI:beginSpawn(ctx,widget,id,name,team,state.language=="pt-BR",characterData)
                if template then botUI.spawn.template=template end
                if setupUI.syncNavigation then setupUI:syncNavigation(widget) end
            end)
            if not ok then
                provider.log("UI bot preparation rejected: "..tostring(why))
                cancel(widget,state.language=="pt-BR" and "Não foi possível preparar o bot. Tente novamente." or "Could not prepare the bot. Try again.")
            end
            return
        end
        local ok, result = pcall(function()
            if kind == 1 and desired then
                if setupUI and setupUI:characterTarget() then
                    return provider.chooseBotCharacter(setupUI:characterTarget(),id,revision)
                end
                return provider.chooseCharacter(id, revision)
            elseif kind == 2 then
                provider.chooseAwakening(id, desired, revision)
            elseif kind == 4 and desired then
                return provider.chooseMap(id, revision)
            else error("Unsupported Practice selection") end
        end)
        if not ok then
            provider.log("UI selection rejected: " .. tostring(result))
            local held=tostring(result):find("Start the restored setup before changing it",1,true)
            cancel(widget, held and (pt and "Inicie o cenário restaurado antes de alterá-lo." or "Start the restored setup before changing it.")
                or (pt and "Não foi possível aplicar a seleção. Se o problema persistir, entre de novo no treino."
                    or "Could not apply this selection. Leave Practice and reenter if it persists."))
            return
        end
        pending = {revision=revision, kind=kind, id=id, equipped=desired, deadline=os.time()+(kind == 4 and 90 or 15)}
        if kind==1 and setupUI and setupUI:characterTarget() then pending.kind=6;pending.botToken=setupUI:characterTarget() end
        if kind == 1 and type(result) == "table" then
            pending.previousPawnPath = result.previousPawnPath
            if type(result.timeoutSeconds) == "number" then
                pending.deadline = os.time()+math.min(60,math.max(15,result.timeoutSeconds))
            end
        end
        widget:OSPlus_SetStatus(kind == 1 and (pt and "Trocando de personagem…" or "Changing character…")
            or kind == 4 and (pt and "Trocando de arena…" or "Changing map…")
            or (pt and "Aplicando despertar…" or "Applying awakening…"))
        return -- confirm only from a fresh provider context on a later callback
    end
    if pending then
        local botConfirmed = pending.kind == 6 and setupUI and setupUI:botReady(pending.id, pending.botToken)
        -- ConfirmItem releases BP's busy/focus state and also marks a tile.
        -- The shared catalog reverts to the player's selection on return to
        -- Studio. Never leave the bot's tile highlighted in the personal picker.
        if botConfirmed then setupUI:clearCharacterTarget(widget) end
        local selected, equipped = readSelection(ctx, widget)
        local confirmed = botConfirmed
            or ctx.ready and (pending.kind == 1 and ctx.characterHudReady == true and selected == pending.id
            and (not pending.previousPawnPath or ctx.pawnPath ~= pending.previousPawnPath)
            or pending.kind == 2 and (equipped[pending.id] == true) == pending.equipped)
            or pending.kind == 4 and ctx.mapReady and ctx.mapId == pending.id
        if confirmed then
            local marked = pending.equipped
            if botConfirmed then marked = selected == pending.id end
            widget:OSPlus_ConfirmItem(H.FindOrAddFName(pending.id), marked)
            widget:OSPlus_SetStatus("")
            provider.log("UI selection confirmed=" .. pending.id .. " equipped=" .. tostring(pending.equipped))
            if pending.kind==6 then
                if botUI then botUI:select(pending.botToken) end
                if widget.IsOpen==true then
                    widget:OSPlus_Navigate(6)
                    if setupUI.syncNavigation then setupUI:syncNavigation(widget) end
                end
            end
            pending = nil
        elseif os.time() >= pending.deadline then
            provider.log("UI selection readback timed out=" .. pending.id)
            cancel(widget, pt and "A seleção não foi concluída. Entre de novo no treino para tentar outra vez."
                or "Selection did not finish. Leave Practice and reenter to retry.")
        end
    end
    if not pending then refreshSelection(ctx, widget) end
end
local function retireCurrent(world, pc, restoreIfOwned)
    if valid(world) and valid(pc) then
        restoreNativePracticeHints(world, pc)
        local widget = livePicker(world, pc)
        if valid(widget) then
            local restore = restoreIfOwned == true and not nativeInputBlocked(world, pc)
                and (widget:HasUserFocus(pc) or widget:HasUserFocusedDescendants(pc))
            widget:OSPlus_Close(restore == true)
            widget:OSPlus_SetMapAvailability(false)
            widget:OSPlus_SetAvailability(false, false, false)
            widget:SetVisibility(1) -- Collapsed
        end
    end
    state, pending = nil, nil
    if setupUI then setupUI:stop() end
    if botUI then botUI:stop() end
end
function M.readQueueMode(ctx, mode)
    local widget = livePicker(ctx.world, ctx.pc)
    assert(valid(widget), "Current queue display is not mounted")
    widget:OSPlus_ReadQueueMode(mode)
    return {id=stringValue(widget.QueueModeId), name=stringValue(widget.QueueModeTitle),
        subtitle=stringValue(widget.QueueModeSubtitle), sort_position=widget.QueueModeOrder,
        locked=widget.QueueModeLocked, lock_reason=stringValue(widget.QueueModeLockReason),
        policy=widget.QueueModePolicy, spectating=widget.QueueModeSpectating}
end
local function displayChanged(previous, current)
    if not previous or #previous ~= #current then return true end
    for i, value in ipairs(current) do if previous[i] ~= value then return true end end
    return false
end
local function pushQueueState(ctx, widget, canControl, busy, queued, pt, message, force)
    -- Cache only scalar display inputs in this mounted widget's receipt. BP
    -- can change its busy flag while accepting an action, so read that back
    -- before suppressing a publication after a rejected or completed action.
    local display = {canControl, busy, queued, pt, message, widget.ActiveKind,
        widget.IsOpen == true, widget.PendingBusy == true, widget.CanOpen == true, ctx.revision}
    if force or displayChanged(state.queueDisplay, display)
        or widget.CanManageQueue ~= canControl or widget.QueueBusy ~= busy
        or widget.QueueCanCancel ~= queued or widget.QueuePortuguese ~= pt then
        widget:OSPlus_SetQueueState(canControl, busy, queued, pt, message)
        state.queueDisplay = display
    end
end
local function refreshAvailability(ctx, widget, blocked)
    local canOpen = not blocked
    local canCharacter, canAwakening = ctx.canCharacter == true and canOpen, ctx.canAwakening == true and canOpen
    local canMap = ctx.canMap == true and state.mapsAvailable == true and canOpen
    -- Availability also derives the current catalog state from ActiveKind
    -- and PendingBusy. A page change or BP-side request must refresh it even
    -- when all provider permissions have stayed the same.
    local display = {canOpen, canCharacter, canAwakening, canMap, widget.ActiveKind,
        widget.PendingBusy == true, widget.IsOpen == true, ctx.revision}
    if displayChanged(state.availabilityDisplay, display)
        or widget.CanOpen ~= canOpen or widget.CanChooseCharacter ~= canCharacter
        or widget.CanChooseAwakening ~= canAwakening or widget.CanChooseMap ~= canMap then
        widget:OSPlus_SetMapAvailability(canMap)
        widget:OSPlus_SetAvailability(canOpen, canCharacter, canAwakening)
        state.availabilityDisplay = display
    end
end
-- The picker owns six pre-bound buttons. Its last three can present the
-- native role choices without registering new input handlers. '#' cannot
-- occur in a native mode ID. Only the queue coordinator applies a preference.
local roleKeys = {"goalie", "flex", "forward"}
local roleNames = {goalie={"Goalie", "Goleiro"}, flex={"Flex", "Flex"}, forward={"Forward", "Atacante"}}
local function groupRoleButtons(widget)
    -- Mount a single, equal-width row above the modes. Reparent only owned
    -- buttons, preserving their BP delegates, focus, selected and hover styles.
    -- The picker can outlive a Lua receipt, so check for an existing row first.
    local tree = widget.WidgetTree
    if not valid(widget.QueueRow0) then return end
    local scroll = widget.QueueRow0:GetParent()
    if not valid(scroll) or not valid(tree) or not same(tree:GetOuter(), widget)
        or not same(scroll:GetOuter(), tree) or not scroll:IsA(StaticFindObject("/Script/UMG.ScrollBox")) then return end
    local boxClass = StaticFindObject("/Script/UMG.HorizontalBox")
    if not valid(boxClass) then return end
    local first = widget.QueueRow3:GetParent()
    if valid(first) and first:IsA(boxClass) and same(first:GetParent(), scroll) then return end
    local buttons = {}
    for i=0,5 do
        local button = widget["QueueRow"..i]
        if not valid(button) or not same(button:GetOuter(), tree) or not same(button:GetParent(), scroll) then return end
        buttons[i] = button
    end
    local strip = StaticConstructObject(boxClass, tree)
    if not valid(strip) then return end
    local slot = scroll:AddChild(strip)
    if not valid(slot) then return end
    slot:SetPadding({Left=0, Top=0, Right=0, Bottom=12})
    for i=3,5 do
        local child = strip:AddChildToHorizontalBox(buttons[i])
        assert(valid(child), "Role slot unavailable")
        child:SetSize({Value=1, SizeRule=1}) -- ESlateSizeRule::Fill
        child:SetPadding({Left=i==3 and 0 or 3, Top=0, Right=i==5 and 0 or 3, Bottom=0})
        widget["QueueTitle"..i]:SetJustification(1) -- Center
        widget["QueueDetail"..i]:SetVisibility(1) -- Collapsed
    end
    -- AddChild appends on the live ScrollBox. Reapply its authored spacing.
    for i=0,2 do
        scroll:AddChild(buttons[i]):SetPadding({Left=0, Top=0, Right=0, Bottom=6})
    end
end
local function readQueueCatalog()
    local ok, rows, status = pcall(provider.queue.catalog)
    if ok and type(rows)=="table" and type(status)=="table" then
        state.queueCatalogProblem = nil
        return rows, status
    end
    -- Mode bindings can disappear while the service still owns a search.
    -- Clear stale mode buttons, keeping Stop search and its fresh authority.
    local issue=ok and "Missing mode data" or tostring(rows)
    if issue~=state.queueCatalogProblem then provider.log("UI queue modes unavailable: "..issue) end
    state.queueCatalogProblem=issue
    return {}, provider.queue.snapshot()
end
local function roleEditable(status)
    return provider.queue.setRole ~= nil and status.state==1 and status.can_role==true
        and roleNames[status.role]~=nil and not status.handoff and not status.recovering
end
local function refreshQueue(ctx, widget, blocked)
    if not provider.queue then return end
    local pt = state.language == "pt-BR"
    local function tr(en, br) return pt and br or en end
    local action = widget.QueuePendingAction
    local openQueue=widget.IsOpen and widget.ActiveKind==5
    if not openQueue or blocked then state.queueReturn=nil end
    if action ~= 0 then
        local id, revision = stringValue(widget.QueuePendingId), widget.QueuePendingRevision
        widget.QueuePendingAction, widget.QueuePendingId = 0, ""
        local localRow = action==1 and id:sub(1,1)=="#"
        local ok, result = pcall(function()
            assert(not blocked and ctx.ready and revision == ctx.revision, "Queue action expired")
            local current = provider.queue.snapshot()
            -- A second click may have been queued before the busy redraw.
            -- It cannot replace the first click's receipt or report failure.
            if current.busy or current.handoff or current.recovering then return false end
            if localRow then
                assert(openQueue, "Queue page closed")
                if id=="#more" and state.queuePages then
                    state.queueIndex=(state.queueIndex or 0)%state.queuePages+1
                    return
                end
                local role=id:match("^#role/(%a+)$")
                assert(roleNames[role] and roleEditable(current), "Role selection unavailable")
                if role~=current.role then provider.queue.setRole(role) end
                return
            end
            assert(ctx.canQueue == true and current.can_control == true,
                "Only the party leader can control matchmaking")
            if action == 1 then provider.queue.request(id)
            elseif action == 2 then provider.queue.cancel()
            else error("Unknown queue action") end
        end)
        if not ok or result~=false then
            state.queueActionError = not ok
            state.queueReturn = ok and openQueue and not localRow and {revision=revision,action=action,id=id} or nil
            if not ok then provider.log("UI queue action unavailable: " .. tostring(result)) end
        end
    end
    -- Reading native rows can also advance matchmaking state or change party
    -- leadership. Project the rows, status and buttons from the same read.
    local page = {widget.ActiveKind, widget.IsOpen == true, pt, ctx.revision}
    local pageChanged = displayChanged(state.queuePage, page)
    local rows, status = nil, provider.queue.snapshot()
    local canControl = ctx.canQueue == true and status.can_control == true
    -- Read mode names once on entering a queue (including entry from Home).
    -- Outside the queue panel the HUD needs no ongoing catalog refresh.
    local modeKey=status.state==2 and table.concat({ctx.revision,tostring(pt),status.queue or ""},"|") or nil
    if not modeKey then state.hudModeKey=nil end
    local readable=not blocked and not status.handoff and not status.recovering and (status.state==1 or status.state==2)
    if readable and not openQueue and modeKey and not status.busy and ctx.ready and state.hudModeKey~=modeKey then
        state.hudModeKey=modeKey
        local catalog
        catalog,status=readQueueCatalog()
        canControl=ctx.canQueue==true and status.can_control==true
        state.queueNames={}
        for _,mode in ipairs(catalog)do state.queueNames[mode.id]=mode.name end
    end
    if readable and openQueue
        and (pageChanged or not state.queueRowsAt or os.time() > state.queueRowsAt or action ~= 0
            or status.state ~= state.queueRowState or status.queue ~= state.queueRowId
            or canControl ~= state.queueRowControl or state.queueRole ~= status.role
            or state.queueCanRole ~= status.can_role or state.queueRowBusy ~= status.busy) then
        rows, status = readQueueCatalog()
        canControl = ctx.canQueue == true and status.can_control == true
    end
    local assigned = status.handoff == true or (status.state or 0) >= 3
    local unavailable = status.recovering or (status.state ~= 1 and status.state ~= 2)
    if openQueue and not blocked and (assigned or unavailable) then rows={} end
    if rows then
        state.queueNames={}
        for _,mode in ipairs(rows)do state.queueNames[mode.id]=mode.name end
    end
    local currentName = state.queueNames and state.queueNames[status.queue]
    local message = status.state == 2 and (currentName and tr("Searching: ", "Buscando: ") .. currentName
        or tr("Searching for a match", "Buscando uma partida"))
        or tr("Ready to find a match", "Pronto para buscar uma partida")
    local roles = provider.queue.setRole~=nil
    local canRole = roleEditable(status)
    local role = roleNames[status.role]
    if assigned then
        message = tr("Match found", "Partida encontrada")
    elseif status.recovering then
        message = tr("Checking queue…", "Verificando fila…")
    elseif unavailable then
        message = tr("Checking matchmaking…", "Verificando a busca…")
    elseif status.busy and status.pending=="role" then
        local target=roleNames[status.target]
        message = target and tr("Selecting ", "Selecionando ")..target[pt and 2 or 1].."…"
            or tr("Updating role…", "Alterando função…")
    elseif status.busy then
        message = status.pending == "starting" and tr("Starting search…", "Iniciando busca…")
            or tr("Stopping current search…", "Cancelando a busca atual…")
    elseif status.state==1 and status.replacement_stopped then
        message = tr("Previous search stopped. Choose a mode to search again.",
            "Busca anterior cancelada. Escolha um modo para buscar de novo.")
    elseif status.error or state.queueActionError then
        if status.state==2 then
            message = message .. tr(" · Request did not complete.", " · Solicitação não concluída.")
        else
            message = tr("The request did not complete. Check your queue and try again.",
                "A solicitação não foi concluída. Confira sua fila e tente novamente.")
        end
    elseif status.state==1 and state.queueCatalogProblem then
        message=tr("Game modes temporarily unavailable.", "Modos indisponíveis no momento.")
    elseif status.state==1 and roles and role then
        message=tr("Preferred role", "Função preferida")
    elseif status.state==2 and role then
        message=message.." · "..role[pt and 2 or 1]
    end
    -- A native search banner already covers the normal case. Preserve status
    -- during travel without turning the passive label into a queue button.
    state.playQueue = not status.nativeBanner and (assigned or status.state==2 or status.recovering)
        and message or nil
    if state.playQueue and status.state==2 and not assigned and not status.recovering and not status.busy
        and type(status.elapsed)=="number" and status.elapsed>=0 and status.elapsed<math.huge then
        local seconds=math.floor(status.elapsed)
        state.playQueue=string.format("%02d:%02d · %s",seconds//60,seconds%60,state.playQueue)
    end
    -- Only rebuild the visible queue page; native bindings are read by the
    -- typed BP getter, and native localized labels remain authoritative.
    local rowsChanged = false
    if rows then
        if roles and not state.roleLayout and not unavailable and not assigned then
            state.roleLayout=true
            local ok, why = pcall(groupRoleButtons,widget)
            if not ok then provider.log("UI queue role layout fallback: "..tostring(why)) end
        end
        -- The live catalog has three modes. Keep every additional mode
        -- reachable if a playlist rotation adds more than the pane can fit.
        local capacity=roles and 3 or 6
        local paged=#rows>capacity
        local perPage=paged and capacity-1 or capacity
        state.queuePages=paged and math.ceil(#rows/perPage) or nil
        state.queueIndex=math.min(state.queueIndex or 1,state.queuePages or 1)
        local offset=(state.queueIndex-1)*perPage
        state.queueRows = state.queueRows or {}
        for i=1,6 do
            local row = i<=perPage and rows[offset+i] or nil
            local detail = row and (row.locked and row.lock_reason or row.subtitle) or ""
            if row and status.state == 2 and status.queue == row.id then
                detail = tr("Currently searching", "Busca em andamento")
            elseif row and status.state == 2 and canControl and not row.locked then
                detail = tr("Switch to this queue", "Trocar para esta fila")
            end
            local display = {row and row.id or "", row and row.name or "", detail or "",
                row ~= nil and canControl and not row.locked and not row.equipped, row ~= nil and row.equipped == true}
            if roles and i>3 and not unavailable and not assigned and role then
                local key=roleKeys[i-3]
                display={"#role/"..key,roleNames[key][pt and 2 or 1],"",
                    canRole and key~=status.role, key==status.role}
            elseif paged and i==capacity then
                display={"#more",tr("More modes  ›", "Mais modos  ›"),state.queueIndex.." / "..state.queuePages,true,false}
            end
            if pageChanged or action ~= 0 or displayChanged(state.queueRows[i], display) then
                widget:OSPlus_SetQueueRow(i-1, table.unpack(display))
                state.queueRows[i], rowsChanged = display, true
            end
        end
        state.queueRowsAt = not unavailable and not assigned and os.time() or nil
        state.queueRowState, state.queueRowId, state.queueRowControl = status.state, status.queue, canControl
        state.queueRole,state.queueCanRole,state.queueRowBusy=status.role,status.can_role,status.busy
    end
    if setupUI then
        setupUI.queueModeId=status.queue
        setupUI.queueModeName=state.queueNames and state.queueNames[status.queue]
        if rows then state.hudModeKey=modeKey end
    end
    state.queuePage = page
    if not canControl and not assigned and not unavailable then
        message=message..tr(" · The party leader controls matchmaking.", " · O líder do grupo controla a fila.")
    end
    -- BP has one shared click gate. Guests with personal role access may
    -- choose a role while idle. Mode buttons and Stop remain leader-only.
    pushQueueState(ctx, widget, canControl or canRole, assigned or unavailable or status.busy == true or blocked or not ctx.ready,
        not assigned and not unavailable and status.state == 2, pt, message, action ~= 0 or rowsChanged)
    -- Only dismiss the originating queue visit on a matching native receipt.
    -- Switching via idle is not confirmation. Abandon if the player leaves,
    -- opens something else, loses leadership or receives a real match.
    local back=state.queueReturn
    if back then
        if assigned or unavailable or not canControl or status.error or not ctx.ready
            or back.revision~=ctx.revision or not widget.IsOpen or widget.ActiveKind~=5 then
            state.queueReturn=nil
        elseif not status.busy then
            state.queueReturn=nil
            if (back.action==1 and status.state==2 and status.queue==back.id)
                or (back.action==2 and status.state==1) then
                widget:OSPlus_Close(true)
                state.queuePage=nil
            end
        end
    end
end
local function playHUD(ctx,widget,blocked,action)
    if not provider.playAccess or not widget.OSPlus_SetPlayHUD then return end
    local paused=widget.OverlayPaused
    if paused==nil then paused=ctx.setupHeld end
    local editing=paused==true or widget.IsOpen==true or widget.BotPlacing==true
        or widget.StudioRetryConfirm==true
    local version,label,commands
    if not blocked then
        version,label,commands=provider.playAccess(state.playVersion,ctx.revision,ctx.world,ctx.pc)
    end
    if label and label~=state.playLabel then
        state.playLabel=label
        state.playHintUntil=os.time()+6
    end
    if blocked or editing or action~=0 or not version or commands~=state.playCommands then
        state.playControls=false
    elseif state.playRequest and widget.CanOpen==true and not menuBusy(widget) then
        state.playControls=not state.playControls
        state.playHintUntil=nil
    end
    state.playRequest=nil
    state.playCommands=commands
    state.playVersion=version
    local passive=blocked or not (editing or state.playControls)
    local hint=""
    if passive and not blocked then
        local pt=state.language=="pt-BR"
        if version and state.playLabel=="" then
            hint=pt and "Esc → Controles · Defina um atalho para Controles de treino"
                or "Esc → Controls · Bind Practice controls"
        elseif version and state.playHintUntil and os.time()<state.playHintUntil then
            hint=state.playLabel..(pt and " · Controles de treino" or " · Practice controls")
        end
        if state.playQueue then
            hint=hint=="" and state.playQueue or hint.."    ·    "..state.playQueue
        end
    end
    if state.playPassive~=passive or state.playHint~=hint then
        widget:OSPlus_SetPlayHUD(passive,hint)
        state.playPassive,state.playHint=passive,hint
    end
end
local function tick()
    local world, pc = currentWorld()
    if not valid(world) or not valid(pc) then
        syncPauseActions(false)
        if setupUI then setupUI:stop() end
        if botUI then botUI:stop() end
        state, pending, nativeMenuContext, nativeInputCache = nil, nil, nil, nil
        invalidateNativeCharacterMenu()
        return
    end
    -- No calls into previous-world wrappers during travel/teardown.
    if state and (state.world ~= world:GetAddress() or state.pc ~= pc:GetAddress()) then
        if setupUI then setupUI:stop() end
        if botUI then botUI:stop() end
        state, pending = nil, nil
    end
    local ok, ctx = pcall(provider.context)
    local admitted = ok and ctx and same(ctx.world, world) and same(ctx.pc, pc)
    local discovered=refreshNativeCharacterMenu(world, pc, admitted, admitted and ctx.revision or nil, admitted and ctx.setupHeld==true)
    if not ok or not ctx then
        if not ok then
            local problem = tostring(ctx)
            if problem ~= lastContextProblem then provider.log("UI session unavailable: " .. problem) end
            lastContextProblem = problem
        else lastContextProblem = nil end
        -- Release this picker's input mode if it still owns focus. A new world,
        -- controller or native focus owner never receives restoration calls.
        if state then retireCurrent(world, pc, true) end
        return
    end
    lastContextProblem = nil
    assert(same(ctx.world, world) and same(ctx.pc, pc), "Practice UI session context changed")
    local epoch = world:GetAddress() .. ":" .. pc:GetAddress() .. ":" .. ctx.revision
    candidateEpoch = epoch
    if fault == epoch then return end
    fault = nil
    if state and (state.revision ~= ctx.revision or state.ps ~= ctx.ps:GetAddress()) then retireCurrent(world, pc, true) end
    local widget = livePicker(world, pc)
    if not valid(widget) then
        if nativeInputBlocked(world, pc, false, discovered) then
            mountWait(ctx, "native_input_blocked", "current Settings or chat owns input")
            return
        end
        widget = mount(ctx)
    end
    if not valid(widget) then return end -- native HUD or cooked actor is still loading
    assert(same(widget:GetParent(), StaticFindObject(state.canvasPath)), "Practice HUD parent changed")
    if not state.languageChecked or state.languageRevision~=languageRevision then refreshOptionsLanguage(ctx,widget) end
    if not state.populated then populate(ctx, widget) end
    local action=widget.OverlayPendingAction or 0
    local immediateInput = state.playRequest==true or widget.OpenRequestReady == true or widget.PendingReady == true
        or widget.QueuePendingAction ~= 0 or setupUI and (widget.SetupPendingAction ~= 0
            or (widget.OverlayPendingAction or 0) ~= 0 or provider.scenarioSnapshot and widget.ScenarioPendingAction ~= 0)
        or botUI and (widget.BotPendingAction ~= 0 or (widget.SequencePendingAction or 0) ~= 0)
    local blocked = nativeInputBlocked(world, pc, immediateInput == true, discovered)
    if not state.languageChecked or state.languageRevision ~= languageRevision or state.nativeInputWasBlocked ~= blocked then
        refreshOptionsLanguage(ctx, widget)
    end
    state.nativeInputWasBlocked = blocked
    local queueOK, queueError = pcall(refreshQueue, ctx, widget, blocked)
    if not queueOK then
        state.playQueue=nil
        if state.queueProblem ~= tostring(queueError) then provider.log("UI queue unavailable: " .. tostring(queueError)) end
        state.queueProblem = tostring(queueError)
        pushQueueState(ctx, widget, ctx.canQueue == true, true, false, state.language == "pt-BR",
            state.language == "pt-BR" and "Fila indisponível no momento." or "Queue temporarily unavailable.")
    else state.queueProblem = nil end
    refreshAvailability(ctx, widget, blocked)
    if setupUI then
        ctx.presetLabel,ctx.presetSearchLabel=presetLabel,presetSearchLabel
        local setupOK,setupError=pcall(setupUI.tick,setupUI,ctx,widget,blocked,state.language=="pt-BR")
        -- Map selection sealed the old arena. Do not dispatch any more
        -- widget intents or read its roster in the remainder of this tick.
        if setupOK and setupError=="mapTravel" then return end
        if not setupOK then
            if state.setupProblem~=tostring(setupError) then provider.log("UI setup unavailable: "..tostring(setupError)) end
            state.setupProblem=tostring(setupError)
            widget:OSPlus_SetSetupState(false,false,false)
            if provider.scenarioSnapshot then widget:OSPlus_SetScenarioState(false,false,false,false,"",state.language=="pt-BR") end
        else state.setupProblem=nil end
    end
    if botUI then
        local botOK,botError=pcall(function()botUI:tick(ctx,widget,blocked,state.language=="pt-BR")end)
        if not botOK then
            if state.botProblem~=tostring(botError) then provider.log("UI bot rules unavailable: "..tostring(botError)) end
            state.botProblem=tostring(botError)
            widget:OSPlus_SetBotState("","Bot",false,false,0,0,0,0,0,
                state.language=="pt-BR" and "Bot indisponível no momento." or "Bot temporarily unavailable.",state.language=="pt-BR")
        else state.botProblem=nil end
    end
    if blocked then
        if widget.IsOpen == true or widget.OpenRequestReady == true or widget.PendingReady == true then
            widget:OSPlus_Close(false)
            pending = nil
        end
        playHUD(ctx,widget,true,action)
        return
    end
    -- Map travel can retire the world inside consume. Never use the old
    -- picker after dispatching an item selection into that transition.
    if widget.PendingReady then
        playHUD(ctx,widget,false,action)
        consume(ctx,widget)
        return
    end
    consume(ctx, widget)
    playHUD(ctx,widget,false,action)
end
-- Called synchronously by the session owner's existing game-thread pump.
-- U1 r1 aborted in UE4SS's deferred-action registry lookup, before a Lua
-- callback could run. Removing U1's separate queue is containment, not proof
-- of which registration lost its reference. Preserve the crash evidence.
-- See docs/learnings/practice-ui-runtime-attachment-and-callback-abort.md.
function M.tick()
    if not initialized then return end
    candidateEpoch = nil
    local ok, err = xpcall(tick, debug.traceback)
    if not ok then
        -- Cleanup must be protected too: the engine may already be tearing
        -- down when an accessor fails. Do not let a second failure escape.
        pcall(function()
            if tostring(err) ~= lastProblem then provider.log("UI unavailable: " .. tostring(err)) end
            lastProblem = tostring(err)
            local world, pc = currentWorld()
            fault = candidateEpoch
            retireCurrent(world, pc, true)
        end)
    else lastProblem = nil end
end
function M.init(sessionProvider)
    assert(not initialized and type(sessionProvider) == "table", "Practice UI already initialized or provider missing")
    assert(type(sessionProvider.context) == "function" and type(sessionProvider.chooseCharacter) == "function"
        and type(sessionProvider.chooseAwakening) == "function" and type(sessionProvider.chooseMap) == "function"
        and type(sessionProvider.log) == "function",
        "Practice UI session provider is incomplete")
    provider, initialized = sessionProvider, true
    if provider.botRuleSnapshot then botUI=require("practice_bot_ui").new(provider) end
    if provider.setupSnapshot then
        setupUI=require("practice_setup_ui").new(provider,botUI)
        provider.openBotAwakenings=function(...)return setupUI:openBotAwakenings(...)end
    end
    -- Chat already owns shared short-name navigation events in this UE4SS
    -- version. The production router observer supports independent subscribers.
    -- Any menu transition invalidates discovery; current ownership is resolved
    -- in the pump, never from retained hook arguments or inside this callback.
    local menuHookOK, menuHookError = pcall(RegisterHook,
        "/Script/OdyUI.OdyUIRouter:OnMenuDisplayStateChanged", function() end,
        invalidateNativeCharacterMenu)
    nativeMenuHooked = menuHookOK
    if not menuHookOK then
        provider.log("UI native menu notifications unavailable; row discovery keeps its existing fallback: "
            .. tostring(menuHookError))
    end
    -- GetTextLanguage can still hold the old value inside a language-change
    -- callback. Preserve the setter argument as the game's authoritative
    -- choice, then push display values through the existing game-thread pump.
    local hooked, hookError = pcall(RegisterHook, "/Script/Prometheus.PMGameInstance:SetTextLanguage", function(context, language)
        local ok, err = pcall(function()
            local gi, selected = unwrap(context), optionsLanguage(unwrap(language))
            if valid(gi) and selected then
                languageObservation = {gi=gi:GetAddress(), language=selected}
                languageRevision = languageRevision + 1
            end
        end)
        if not ok then provider.log("UI language notification unavailable: " .. tostring(err)) end
    end)
    if not hooked then provider.log("UI language hook unavailable; refreshes on mount and native-menu handoff: " .. tostring(hookError)) end
    provider.log("UI adapter initialized; uses existing session game-thread pump")
end
return M
