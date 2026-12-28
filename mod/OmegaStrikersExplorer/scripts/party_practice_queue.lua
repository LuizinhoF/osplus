-- Official queue controls for an admitted private Practice session. Native
-- matchmaking owns availability, acceptance, errors and eventual match travel.
-- Each member owns their preferred role. Only the leader can change searches.
-- Replace via Stop -> observed Idle -> one freshly validated Start.
-- BP reads Ody bindings into scalar snapshots; Lua never copies their hidden
-- live storage. Pending operations retain only scalar session/mode identities.
local M, provider = {}, nil
local pending, latest, lastError, failedRequest
local search, visibleBanner
-- ECharacterRole on PMMatchmakingUIData, shared with the native mode picker.
local roleIndex = {forward=0, goalie=1, flex=2}
local roleName = {[0]="forward", [1]="goalie", [2]="flex"}
local generation, retiredRevision = 0, nil
local TIMEOUT = 20
local SERVICES = "/Script/Prometheus.Default__PMServicesSubsystem"
local UI = "/Script/Prometheus.Default__PMUISubsystemBase"
local function unwrap(value)
    if type(value) ~= "userdata" then return value end
    local ok, result = pcall(function() return value:get() end)
    if ok then return result end
    return value
end
local function field(value, key)
    value = unwrap(value)
    if value == nil then return nil end
    local ok, result = pcall(function() return unwrap(value[key]) end)
    if ok then return result end
end
local function out(a, b, key)
    local value = field(a, key)
    if value ~= nil then return value end
    return field(b, key)
end
local function valid(value) return value ~= nil and provider.valid(value) end
local function same(a, b) return valid(a) and valid(b) and a:GetAddress() == b:GetAddress() end
local function text(value)
    if type(value) == "string" then return value end
    return value and value:ToString() or nil
end
local function id(value)
    local result = text(value)
    assert(type(result) == "string" and #result > 0 and #result <= 128
        and result ~= "None" and result:match("^[A-Za-z0-9_:%-]+$"), "Queue identity unavailable")
    return result
end
local function count(values)
    return type(values) == "table" and #values or values:GetArrayNum()
end
local function now() return provider.clock and provider.clock() or os.time() end
local function log(message) if provider.log then provider.log("QUEUE " .. message) end end
local function uiData(world)
    local uiLibrary = StaticFindObject(UI)
    assert(valid(uiLibrary), "Queue UI accessor unavailable")
    local subsystem, ui = uiLibrary:GetUISubsystem(world), uiLibrary:GetUIDataModel(world)
    assert(valid(subsystem) and valid(ui) and same(subsystem.UIDataModel, ui)
        and valid(ui.MatchmakingData), "Queue UI owner mismatch")
    return ui.MatchmakingData
end
local function current()
    local ctx = provider.context()
    assert(ctx and valid(ctx.world) and valid(ctx.pc) and type(ctx.revision) == "number",
        "Practice queue context unavailable")
    assert(ctx.pc:IsLocalController(), "Practice queue requires the local controller")
    local library = StaticFindObject(SERVICES)
    assert(valid(library), "Queue service accessor unavailable")
    local model = library:GetMatchmakingModel(ctx.world)
    assert(valid(model) and valid(model.ServicesSubsystem)
        and same(model.ServicesSubsystem.MatchmakingModel, model), "Queue service owner mismatch")
    return ctx, library, model, uiData(ctx.world)
end

-- Map travel can replace a real Queued response with a synthetic Idle
-- (empty Timestamp) and stop the native status poll. Keep only scalar
-- evidence across worlds. A read can repair native bindings, never synthesize
-- a search, issue a second Start, or decide whether a match is accepted.
local function recovering(state, stamp)
    return search ~= nil and search.practice and state == 1 and stamp == ""
end
local function rememberSearch(player, key, t)
    if not search or search.player ~= player or search.mode ~= key then
        search = {player=player, mode=key, since=t, last=t}
    end
end
function M.sync(world, pc, player, state, mode, timestamp, model, location)
    if search and search.player ~= player then search = nil end
    if state ~= 1 and state ~= 2 then search = nil return end
    local stamp, t = text(timestamp), now()
    if state == 2 then
        local key = id(mode)
        if key == "queue:practice" then search = nil return end
        rememberSearch(player,key,t)
        if stamp ~= search.stamp then
            search.stamp, search.last, search.delay, search.nextRead = stamp, t, nil, nil
        end
        if location ~= "home" then search.practice = true end
    elseif not recovering(state, stamp) then
        search = nil
        return
    end
    if not search.practice then return end
    search.recovering = state == 1
    if location == "travel" or not valid(pc) or not pc:IsLocalController() then return end
    local address = world:GetAddress()
    if search.world ~= address or search.pc ~= pc:GetAddress() or search.location ~= location then
        -- The status cache can survive while the UI and poller reset.
        -- Only check for that disagreement on arrival in a stable world.
        search.world, search.pc, search.location = address, pc:GetAddress(), location
        search.restoreBanner = location == "home"
        if state==2 and uiData(world):GetMatchmakingState()~=2 then search.last=t-15 end
    end
    -- A stale Queued branch can also survive travel. Leave a healthy
    -- native poll alone. Back off on missing responses and service errors.
    local stopping = pending and (pending.stage == "stopping" or pending.stage == "cancelling")
    if (state == 2 and t-search.last < (stopping and 2 or 15)) or t < (search.nextRead or 0) then return end
    search.delay = math.min(30, (search.delay or 2)*2)
    search.nextRead = t + search.delay
    local a, b = {}, {}
    local ok = pcall(function() model:GetMatchmakingStatusV2(a,b) end)
    if search and search.delay == 4 then
        log("status refresh after travel sent=" .. tostring(ok and out(a,b,"WasSent") == true))
    end
end

-- Both lobby buttons enter the same private session. Only the service
-- owns the search. A selected mode is not a matchmaking request.
function M.homeReady(world, matchmaking, mode)
    if search and search.recovering then return false end
    if matchmaking ~= 1 and matchmaking ~= 2 then return false end
    if matchmaking == 2 and (not mode or id(mode) == "queue:practice") then return false end
    return uiData(world):GetMatchmakingState() == matchmaking
end

local HINT = "/Game/Mods/OSPlusPracticeUI/WBP_PracticeHomeHint.WBP_PracticeHomeHint_C"
local home, retained
local function path(object) return object:GetFullName():match("^[^ ]+ (.+)$") end
local function liveOwner(world, pc)
    local w, p = provider.current()
    return same(w, world) and same(p, pc) and pc:IsLocalController() and same(pc:GetWorld(), world)
        and world:GetFName():ToString() == "MainMenuMap" and not valid(world.NetDriver)
end
local function hintClass(world, pc)
    local instance = provider.instance(world)
    assert(same(instance:GetWorld(), world), "Home owner changed")
    if retained then
        local cls = StaticFindObject(HINT)
        assert(instance:GetAddress() == retained.instance and path(instance) == retained.path
            and valid(cls) and cls:GetAddress() == retained.class, "Home shortcut lifetime changed")
        return cls, instance
    end
    -- As with Practice hotkeys, UE4SS caches reflected fields longer than
    -- one level. Pin the class before first use, never a widget or owner.
    local cls = provider.loadClass(HINT)
    assert(valid(cls) and cls:IsAnyClass() and path(cls) == HINT and liveOwner(world, pc)
        and same(instance, provider.instance(world)), "Home shortcut class unavailable")
    local refs = instance.ReferencedObjects
    local n, found = refs:GetArrayNum(), false
    assert(n >= 0 and n < 4096, "Home shortcut reference ledger unavailable")
    for i=1,n do if same(unwrap(refs[i]), cls) then found = true break end end
    if not found then
        refs[n+1] = cls
        assert(refs:GetArrayNum() == n+1 and same(unwrap(refs[n+1]), cls), "Home shortcut class retention failed")
    end
    retained = {instance=instance:GetAddress(), path=path(instance), class=cls:GetAddress()}
    return cls, instance
end
local HUB, PICKER = "WBP_HomeHub_PC_C", "WBP_GameModeSelectModal_C"
local BANNER = "WBP_MatchmakingStatusModal_C"
-- The live Ranked timer stays AnimatingIn (1) even while its clock runs.
-- This exception applies only to the passive timer, never to an input menu.
local function timerPresent(state)
    return state == 1 or state == 2
end
local wake, listening, refresh, relabel, discard
local visibleHub, visiblePicker
local function kind(widget) return widget:GetFullName():match("^(%S+) ") end
local function owner(menu, world, pc)
    return valid(menu) and same(menu:GetWorld(), world) and same(menu:GetOwningPlayer(), pc)
end
local function ownedTimer(menu, world, pc)
    return owner(menu, world, pc) and kind(menu) == BANNER and timerPresent(menu.DisplayState)
end
-- Never navigate or hold a router/menu from a display callback. Even a hide
-- and reopen between consecutive ticks invalidates the earlier click.
local function displayChanged(_, raw, _, value)
    local menu = unwrap(raw)
    local ok, full = pcall(function() return menu:GetFullName() end)
    if not ok or type(full) ~= "string" then return end
    local name, menuPath = full:match("^(%S+) (.+)$")
    if name == BANNER then
        -- A passive timer transition does not navigate away from Home.
        -- Drain a new queue state promptly so the idle button is replaced.
        if timerPresent(tonumber(unwrap(value))) then visibleBanner = menuPath
        elseif visibleBanner == menuPath then visibleBanner = nil end
        wake = true
        return
    end
    -- A tutorial or social modal can come and go between two pumps.
    -- Invalidate any older intent without causing scans on unrelated events.
    if home then discard = true end
    if name ~= HUB and name ~= PICKER then return end
    wake, refresh = true, true
    local state = tonumber(unwrap(value))
    if state == 0 or state == 3 then
        if visibleHub == menuPath then visibleHub = nil end
        if visiblePicker == menuPath then visiblePicker = nil end
        local receipt = home and home[name == HUB and "lobby" or "picker"]
        if receipt and receipt.menu == menuPath then receipt.retired = true end
    elseif name == HUB then
        -- FindFirstOf can still return the retiring hub on a return trip.
        visibleHub = menuPath
    else
        visiblePicker = menuPath
    end
end
local function listenForMenus()
    if not provider.homeStart or not RegisterHook then return end
    local ok, why = pcall(RegisterHook, "/Script/OdyUI.OdyUIRouter:OnMenuDisplayStateChanged",
        function() end, displayChanged)
    if not ok then log("Select Mode display hook unavailable: " .. tostring(why)) end
    pcall(RegisterHook, "/Script/Prometheus.PMGameInstance:SetTextLanguage", function()
        wake, relabel = true, true
    end)
end
function M.takeHomeIntent()
    local pendingWake = wake
    wake = false
    return pendingWake
end
local function hintWidget(record)
    if not record then return end
    local widget = StaticFindObject(record.widget)
    if valid(widget) and widget:GetAddress() == record.address
        and kind(widget) == "WBP_PracticeHomeHint_C" then return widget end
end
-- The lobby stacks group notices above Mode. Preserve that ownership:
-- the game can clear and rebuild the messages without moving our button.
-- Reserve only the gap below them, never store a UObject between pumps.
local function noticeSlot(menu)
    local panel = menu.PlayPanel
    if not valid(panel) then return end
    local notices = panel.GroupNotificationContainer
    if not valid(notices) or not same(notices:GetParent(), panel.MainVertical) then return end
    local slot = notices.Slot
    if valid(slot) and kind(slot) == "VerticalBoxSlot" then return slot end
end
local function reserveNotices(record, menu)
    local slot = noticeSlot(menu)
    if not slot then return end
    local padding = slot.Padding
    local bottom = padding.Bottom
    -- Mode occupies 154 units. The new tile needs 95, plus the hover
    -- overshoot and a narrow gap on either side.
    if bottom >= 120 then return end
    record.notices = {address=slot:GetAddress(), bottom=bottom}
    slot:SetPadding({Left=padding.Left, Top=padding.Top, Right=padding.Right, Bottom=120})
end
local function restoreNotices(record)
    if not record.notices then return end
    local menu = StaticFindObject(record.menu)
    if not valid(menu) or menu:GetAddress() ~= record.owner then return end
    local slot = noticeSlot(menu)
    if not slot or slot:GetAddress() ~= record.notices.address then return end
    local padding = slot.Padding
    if padding.Bottom == 120 then
        slot:SetPadding({Left=padding.Left, Top=padding.Top, Right=padding.Right, Bottom=record.notices.bottom})
    end
end
local function removeButton(record)
    if not record then return end
    local ok, why = pcall(function()
        local widget = hintWidget(record)
        if not widget then return end
        widget:SetVisibility(1)
        widget:RemoveFromParent()
    end)
    if not ok then log("Entry cleanup unavailable: " .. tostring(why)) end
    local restored, issue = pcall(restoreNotices, record)
    if not restored then log("Lobby spacing cleanup unavailable: " .. tostring(issue)) end
end
local function detachHome()
    local previous = home
    home, discard = nil, false
    if previous then
        removeButton(previous.lobby)
        removeButton(previous.picker)
    end
end
local function topModal(world, pc)
    local router = StaticFindObject("/Script/OdyUI.OdyUIRouter:GetUIRouter")(
        StaticFindObject("/Script/OdyUI.Default__OdyUIRouter"), world)
    assert(valid(router) and same(router:GetOwningPlayer(), pc), "Lobby router changed")
    -- bModal selects a stack. An empty modal stack says nothing about
    -- which page owns the controls underneath it.
    local modal = router:GetTopOfStack(true)
    return valid(modal) and modal or nil, router
end
local function surface(menu, world, pc, picker)
    if not owner(menu, world, pc) or (menu.DisplayState ~= 1 and menu.DisplayState ~= 2) then return end
    if picker then
        if kind(menu) ~= PICKER or not valid(menu.QueueSelectionMain) or not valid(menu.TutorialBtn_Queue) then return end
        -- The title row participates in the native entrance animation. Do
        -- not add fake queue data or edit the virtualized mode tiles.
        local column = menu.QueueSelectionMain:GetChildAt(0)
        local row = menu.TutorialBtn_Queue:GetParent()
        if valid(column) and same(row, column:GetChildAt(2)) then return row end
    elseif kind(menu) == HUB and valid(menu.PlayPanel) and same(menu.UIContainer, menu.PlayPanel:GetParent()) then
        return menu.UIContainer
    end
end
local function resetButton(widget, instance)
    widget.HomePracticeRequested = false
    local language = text(instance:GetTextLanguage()):lower():gsub("_", "-")
    widget:OSPlus_SetHomeTraining(language == "pt" or language == "pt-br")
end
-- Read only the widget references. Blueprint copies the style by value,
-- leaving the stock role, group action, input delegates and focus untouched.
local function applyEntryStyle(widget, menu, picker)
    if not picker then
        -- The actual mode art and label are siblings of a transparent
        -- input surface. Never inherit its disabled state during a search.
        local mode = menu.PlayPanel.ModeSelectButton
        if not valid(mode) or kind(mode) ~= "WBP_ModeSelectButton_C" then return end
        local image, caption = mode.Background, mode.ModeText
        if not valid(image) or kind(image) ~= "Image"
            or not valid(caption) or kind(caption) ~= "TextBlock" then return end
        widget:OSPlus_SetLobbyStyle(image, caption)
        return true
    end
    local source = menu.BtnRoleGoalie
    if not valid(source) or kind(source) ~= "CheckBox" then return end
    local wrapper = source:GetContent()
    if not valid(wrapper) or kind(wrapper) ~= "SizeBox" then return end
    local caption = wrapper:GetContent()
    if not valid(caption) or kind(caption) ~= "TextBlock" then return end
    widget:OSPlus_SetModeStyle(source, caption)
    return true
end
local function mount(record, world, pc, menu, picker)
    local parent = surface(menu, world, pc, picker)
    if not parent then return end
    local cls, instance = hintClass(world, pc)
    if not listening then
        listening = true
        local ok, why = pcall(RegisterHook, HINT .. ":OSPlus_NotifyHomeIntent", function()
            -- A fresh click following navigation is valid. Its widget and
            -- destination are checked again outside the input callback.
            wake, discard = true, false
        end)
        if not ok then log("Using the lobby maintenance pass for entry: " .. tostring(why)) end
    end
    local widget = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary"):Create(world, cls, pc)
    assert(owner(widget, world, pc), "Entry widget owner unavailable")
    widget:SetVisibility(1)
    local ok, applied = pcall(applyEntryStyle, widget, menu, picker)
    if not ok or not applied then
        local font = StaticFindObject("/Game/Prometheus/UI/Fonts/Exo_BoldItalic_Font.Exo_BoldItalic_Font")
        if valid(font) then widget:OSPlus_SetHomeFont(font) end
        log((picker and "Select Mode" or "Home") .. " style fallback " .. tostring(applied or "template unavailable"))
    end
    resetButton(widget, instance)
    assert(record == home and liveOwner(world, pc) and same(parent, surface(menu, world, pc, picker))
        and M.homeReady(world, record.state, record.mode), "Lobby changed during entry creation")
    local receipt = {widget=assert(path(widget)), address=widget:GetAddress(),
        menu=assert(path(menu)), owner=menu:GetAddress()}
    if picker then
        record.picker = receipt
        local slot = parent:AddChildToHorizontalBox(widget)
        assert(valid(slot), "Select Mode title slot unavailable")
        slot:SetPadding({Left=26, Top=0, Right=0, Bottom=0})
        slot:SetVerticalAlignment(2)
    else
        record.lobby = receipt
        -- Keep the mode selector's right edge (-50 - 12) and 305:119
        -- silhouette. The next tile up is 80% scale to continue Play's
        -- diagonal. Leave the Flex/role label room to grow on hover.
        local slot = parent:AddChildToCanvas(widget)
        assert(valid(slot), "Home entry slot unavailable")
        slot:SetAnchors({Minimum={X=1,Y=1}, Maximum={X=1,Y=1}})
        slot:SetOffsets({Left=-62, Top=-474, Right=244, Bottom=95})
        slot:SetAlignment({X=1,Y=1})
        slot:SetAutoSize(false)
        slot:SetZOrder(2)
        local spaced, issue = pcall(reserveNotices, receipt, menu)
        if not spaced then log("Lobby spacing unavailable: " .. tostring(issue)) end
    end
    widget:SetVisibility(4)
    log(picker and "Free Practice ready in Select Mode" or "Free Practice ready at Home")
end
local function syncButton(record, key, world, pc, menu, translate)
    local receipt = record[key]
    if receipt then
        local widget = hintWidget(receipt)
        if not receipt.retired and widget and valid(menu) and menu:GetAddress() == receipt.owner
            and same(widget:GetParent(), surface(menu, world, pc, key == "picker")) then
            if translate then resetButton(widget, provider.instance(world)) end
            return
        end
        record[key] = nil
        removeButton(receipt)
    end
    if valid(menu) then mount(record, world, pc, menu, key == "picker") end
end
local function consume(record, key, world, pc)
    local receipt = record[key]
    if not receipt or receipt.retired then return end
    local widget = hintWidget(receipt)
    if not widget then
        removeButton(receipt)
        record[key], refresh = nil, true
        return
    end
    if widget.HomePracticeRequested ~= true then return end
    local picker = key == "picker"
    local menu = StaticFindObject(receipt.menu)
    if not owner(widget, world, pc) or not valid(menu) or menu:GetAddress() ~= receipt.owner
        or not same(widget:GetParent(), surface(menu, world, pc, picker)) then
        receipt.retired, refresh = true, true
        return
    end
    resetButton(widget, provider.instance(world))
    if discard or menu.DisplayState ~= 2 or not liveOwner(world, pc)
        or not M.homeReady(world, record.state, record.mode) then return end
    local modal, router = topModal(world, pc)
    if picker then
        if not same(menu, modal) then return end
    else
        if not same(menu, router:GetTopOfStack(false)) then return end
        if modal and not (record.state == 2 and ownedTimer(modal, world, pc)) then return end
    end
    -- A helper or context write failure rolls back state.requested in
    -- M.start. Keep both native parents and their buttons ready for retry.
    local ok, started = pcall(provider.homeStart, world, pc, record.revision, record.mode, record.state)
    if not ok then log("Free Practice launch failed: " .. tostring(started)) end
    if not ok or not started then return end
    detachHome()
    if picker and same(menu, topModal(world, pc)) and menu.DisplayState == 2 then menu:CloseSelf() end
    return true
end
local function bannerVisible(world, pc)
    if not visibleBanner then return false end
    return ownedTimer(StaticFindObject(visibleBanner), world, pc)
end
local function restoreBanner(world, pc)
    if not liveOwner(world,pc) or uiData(world):GetMatchmakingState() ~= 2 then return end
    -- The Home world can become available a pump before its UI router
    -- changes owners. Keep the request until the local hub is ready.
    local ready, modal, router = pcall(topModal,world,pc)
    if not ready then return end
    if ownedTimer(modal,world,pc) or bannerVisible(world,pc) then search.restoreBanner=false return end
    -- Wait for the player's hub. Never cover another modal or duplicate
    -- a native banner which is still entering the stack.
    if modal then return end
    local hub = router:GetTopOfStack(false)
    if not owner(hub,world,pc) or hub.DisplayState ~= 2 or not valid(surface(hub,world,pc,false)) then return end
    local active = hub.ActiveMatchmakingStatusModal
    if owner(active,world,pc) and active.DisplayState == 3 then return end
    search.restoreBanner=false
    if not owner(active,world,pc) or active.DisplayState == 0 then
        hub:ShowMatchmakingStatusModal()
    end
end
local function updateHome(world, pc, revision, group, matchmaking, mode, allowed)
    if search and search.recovering then return detachHome() end
    if allowed and matchmaking == 2 and search and search.restoreBanner and valid(pc) then
        local ok = pcall(restoreBanner,world,pc)
        if not ok and search then search.restoreBanner=false log("native queue banner unavailable") end
    end
    if not allowed or (matchmaking ~= 1 and matchmaking ~= 2) or group.player ~= group.leader
        or not valid(pc) or world:GetFName():ToString() ~= "MainMenuMap" or valid(world.NetDriver)
        or matchmaking == 2 and (not mode or text(mode) == "queue:practice") then return detachHome() end
    local queueId = matchmaking == 2 and id(mode) or nil
    if home and (home.revision ~= revision or home.world ~= world:GetAddress() or home.pc ~= pc:GetAddress()
        or home.party ~= group.key or home.state ~= matchmaking or home.mode ~= queueId) then detachHome() end
    if not home then
        home = {revision=revision, world=world:GetAddress(), pc=pc:GetAddress(), party=group.key,
            state=matchmaking, mode=queueId, attempts=6}
        refresh = true
    end
    -- The notification wakes the next pump. The existing maintenance
    -- pass also drains the two known mailboxes if a notification is missed.
    if consume(home, "picker", world, pc) or consume(home, "lobby", world, pc) then return end
    discard = false
    if not refresh and not relabel and (home.lobby or home.attempts == 0) then return end
    local inspect, translate = refresh or relabel, relabel
    refresh, relabel = false, false
    if inspect then home.attempts = 6 end
    if not liveOwner(world, pc) or not M.homeReady(world, matchmaking, mode) then return detachHome() end
    if not home.lobby or inspect then
        home.attempts = math.max(0, home.attempts - 1)
        local hub = visibleHub and StaticFindObject(visibleHub)
        if not owner(hub, world, pc) then
            visibleHub = nil
            hub = FindFirstOf(HUB)
        end
        syncButton(home, "lobby", world, pc, hub, translate)
    end
    if inspect then
        local ok, why = pcall(function()
            -- The first-visit tutorial can already cover the selector when
            -- the pump runs. Mount in its own row, requiring top on click.
            local menu = visiblePicker and StaticFindObject(visiblePicker)
            if not owner(menu, world, pc) then
                visiblePicker = nil
                local top = topModal(world, pc)
                menu = top and kind(top) == PICKER and top or nil
            end
            syncButton(home, "picker", world, pc, menu, translate)
        end)
        if not ok then
            removeButton(home.picker)
            home.picker = nil
            log("Select Mode entry unavailable: " .. tostring(why))
        end
    end
end
function M.homeTick(...)
    if not provider or not provider.homeStart then return end
    local ok, why = pcall(updateHome, ...)
    if not ok then
        local failed = home
        detachHome()
        if failed then
            failed.lobby, failed.picker = nil, nil
            home = failed
        end
        log("Free Practice entry unavailable: " .. tostring(why))
    end
end
local function status(model, ui)
    local a, b = {}, {}
    model:GetCachedMatchmakingStatusV2(a, b)
    assert(out(a, b, "WasCached") == true, "Successful matchmaking cache unavailable")
    local value = out(a, b, "MatchmakingStatus")
    if field(value, "State") == nil then value = field(a, "State") ~= nil and a or b end
    local state = field(value, "State")
    assert(type(state) == "number" and state >= 0 and state <= 5 and state % 1 == 0,
        "Matchmaking state unavailable")
    local queue = state == 2 and id(field(field(value, "Queued"), "Queue")) or ""
    local stamp = state == 1 and text(field(field(value,"Idle"),"Timestamp"))
    return {state=state, queue=queue, ui_state=ui:GetMatchmakingState(),
        role=roleName[field(ui,"IntendedRole")], recovering=recovering(state,stamp)}
end
local function party(ctx, services)
    local model = services:GetGroupModel(ctx.world)
    assert(valid(model) and valid(model.ServicesSubsystem)
        and same(model.ServicesSubsystem.GroupModel, model), "Queue party owner mismatch")
    local a, b = {}, {}
    model:GetCachedGroupStatusV2(a, b)
    local value = out(a, b, "GroupStatus") or (field(a, "IsInGroup") ~= nil and a or b)
    assert(out(a, b, "WasCached") == true and field(value, "IsInGroup") == true,
        "Queue party cache unavailable")
    local group = field(field(value, "InGroup"), "Group")
    local players = field(group, "Players")
    assert(players ~= nil and count(players) >= 1 and count(players) <= 3, "Queue party roster unavailable")
    local identity = StaticFindObject("/Script/Engine.Default__SubsystemBlueprintLibrary")
        :GetGameInstanceSubsystem(ctx.world, StaticFindObject("/Script/Prometheus.PMIdentitySubsystem"))
    assert(valid(identity), "Queue local identity unavailable")
    local c, d = {}, {}
    identity:GetAuthenticatedPlayerId(c, d)
    assert(out(c, d, "Valid") == true, "Queue local identity is unauthenticated")
    local player, leader, groupId = id(out(c, d, "OutPlayerId")), id(field(group, "GroupLeaderPlayerId")), id(field(group, "GroupId"))
    local members, seen = {}, {}
    for i=1,count(players) do
        local member = id(field(players[i], "PlayerId"))
        assert(not seen[member], "Queue party contains duplicate identities")
        seen[member], members[#members+1] = true, member
    end
    assert(seen[player] and seen[leader], "Queue party identity mismatch")
    table.sort(members)
    return {key=table.concat({groupId, leader, player, table.concat(members, ",")}, "|"), player=player,
        guest=ctx.role == "guest" and not ctx.pc:HasAuthority() and player ~= leader,
        can_control=ctx.role == "host" and ctx.pc:HasAuthority() and player == leader}
end
local function authorize(ctx, nativeParty, state, personal)
    assert(ctx.stage == "active" and not ctx.handoff, "Queue controls are unavailable during Practice transitions")
    assert(ctx.revision ~= retiredRevision, "This Practice session has handed off to an official match")
    assert(nativeParty.can_control or personal and nativeParty.guest, "Only the native party leader can control matchmaking")
    assert(not state.recovering, "Queue status is still updating")
    assert(state.state == 1 or state.state == 2, "An official match is already starting")
    assert(state.ui_state == state.state, "Queue status is still updating")
end
local function contains(ui, object)
    for i=1,count(ui.GameModes) do if same(unwrap(ui.GameModes[i]), object) then return true end end
    return false
end
local function catalog(ctx, ui)
    local modes = ui.GameModes
    assert(modes ~= nil and count(modes) > 0 and count(modes) <= 64, "Native queue catalog unavailable")
    local rows, byId, objects, seen = {}, {}, {}, {}
    for i=1,count(modes) do
        local mode = unwrap(modes[i])
        assert(valid(mode), "Native queue mode unavailable")
        local row = provider.readMode(ctx, mode)
        assert(type(row) == "table", "Typed queue mode snapshot unavailable")
        local modeId = id(row.id)
        assert(not seen[modeId], "Native queue catalog contains duplicate identities")
        seen[modeId] = true
        assert(type(row.policy) == "number" and type(row.spectating) == "boolean"
            and type(row.locked) == "boolean", "Native queue eligibility unavailable")
        -- Practice is our current private world. MatchId/Lobby policies require
        -- their own native code entry/admission UI and are not public searches.
        if row.policy == 0 and not row.spectating and modeId ~= "queue:practice" then
            local name, subtitle, reason = text(row.name), text(row.subtitle), text(row.lock_reason)
            assert(type(name) == "string" and #name > 0 and type(subtitle) == "string"
                and type(reason) == "string" and type(row.sort_position) == "number",
                "Native queue display data unavailable")
            local scalar = {id=modeId, name=name, subtitle=subtitle, sort_position=row.sort_position,
                locked=row.locked, lock_reason=reason, kind=5}
            rows[#rows+1], byId[modeId], objects[modeId] = scalar, scalar, mode
        end
    end
    table.sort(rows, function(a, b)
        if a.sort_position ~= b.sort_position then return a.sort_position < b.sort_position end
        return a.id < b.id
    end)
    return rows, byId, objects
end
local function receipt(ctx, nativeParty, operation, target, previous)
    return {revision=ctx.revision, world=ctx.world:GetAddress(), world_name=ctx.world:GetFullName(),
        pc=ctx.pc:GetAddress(), pc_name=ctx.pc:GetFullName(), party=nativeParty.key,
        stage=operation, target=target or "", previous=previous or "", deadline=now()+TIMEOUT}
end
local function matches(record, ctx, nativeParty)
    return record.revision == ctx.revision and record.world == ctx.world:GetAddress()
        and record.world_name == ctx.world:GetFullName() and record.pc == ctx.pc:GetAddress()
        and record.pc_name == ctx.pc:GetFullName() and record.party == nativeParty.key
        and ctx.stage == "active" and not ctx.handoff
        and (nativeParty.can_control or record.stage == "role" and nativeParty.guest)
end
local function confirmed(record, state)
    if state.recovering or state.state ~= state.ui_state then return false end
    -- Idle is only an intermediate result during a switch. An expired
    -- "stopping" request must never be allowed to start its replacement.
    return record.stage == "starting" and state.state == 2 and state.queue == record.target
        or record.stage == "cancelling" and state.state == 1
        or record.stage == "role" and state.state == 1 and state.role == record.target
end
local function finish(reason)
    -- Keep only a scalar receipt for late feedback. It is never made pending
    -- again and grants no authority to send another native request.
    failedRequest = (reason == "request_timeout" or reason == "replacement_unavailable"
        or reason == "status_unavailable") and pending or nil
    pending, lastError = nil, reason
    if reason then log("operation ended reason=" .. reason) end
end
local function publish(state, nativeParty, ctx)
    local searchable = state.state == 1 or state.state == 2
    -- A disagreement with the UI means we are waiting for native state,
    -- including for a leader who normally has permission to control the queue.
    local syncing = state.recovering == true or searchable and state.state ~= state.ui_state
    local ready = searchable and not syncing
    if failedRequest and ctx and nativeParty then
        if not matches(failedRequest, ctx, nativeParty) or confirmed(failedRequest, state) then
            failedRequest, lastError = nil, nil
        end
    end
    local stopped = ready and state.state == 1 and nativeParty ~= nil and failedRequest ~= nil
        and failedRequest.previous ~= "" and failedRequest.target ~= ""
    local elapsed, banner = 0, false
    if state.state == 2 and nativeParty and state.queue ~= "queue:practice" then
        -- A player can leave immediately after the search is confirmed,
        -- before maintenance observes this particular Queued response.
        local t = now()
        rememberSearch(nativeParty.player,state.queue,t)
        search.practice, search.recovering = true, false
        elapsed = math.max(0,t-search.since)
        if visibleBanner then
            local ctx = provider.context()
            banner = ctx and bannerVisible(ctx.world,ctx.pc) or false
        end
    end
    latest = {state=state.state, queue=state.queue, can_control=ready and nativeParty and nativeParty.can_control or false,
        role=state.role, can_role=ready and state.state==1 and state.role~=nil and nativeParty
            and (nativeParty.can_control or nativeParty.guest) or false,
        recovering=syncing, elapsed=elapsed, nativeBanner=banner, replacement_stopped=stopped,
        busy=pending ~= nil or syncing, pending=pending and pending.stage or "", target=pending and pending.target or "",
        error=lastError, handoff=state.state >= 3 or state.handoff == true}
    return M.snapshot()
end
local function retired(ctx, state)
    -- Native assignment may invalidate group ownership before the old
    -- connection goes away. Never re-enable the same Practice revision.
    if state.state < 3 and not ctx.handoff and retiredRevision ~= ctx.revision then return false end
    retiredRevision = ctx.revision
    search = nil
    finish(nil)
    state.handoff = true
    return true
end
function M.init(callbacks)
    assert(not provider, "Practice queue module already initialized")
    assert(type(callbacks) == "table" and type(callbacks.context) == "function"
        and type(callbacks.valid) == "function" and type(callbacks.readMode) == "function",
        "Practice queue callbacks unavailable")
    provider = callbacks
    listenForMenus()
end
function M.catalog()
    local startGeneration = generation
    local ctx, _, model, ui = current()
    local state = status(model, ui)
    if retired(ctx, state) then return {}, publish(state) end
    if ctx.stage ~= "active" then return {}, publish(state) end
    local rows = catalog(ctx, ui)
    -- BP getters can advance the queue or remove our screen. Never paint
    -- old leadership or a delayed search over an official assignment.
    if generation ~= startGeneration then return {}, M.snapshot() end
    local fresh, services, freshModel, freshUi = current()
    state = status(freshModel, freshUi)
    if retired(fresh, state) then return {}, publish(state) end
    if fresh.stage ~= "active" or fresh.revision ~= ctx.revision or not same(ctx.pc, fresh.pc)
        or not same(ctx.world, fresh.world) or not same(ui, freshUi) then return {}, publish(state) end
    local nativeParty = party(fresh, services)
    for _, row in ipairs(rows) do row.equipped = state.state == 2 and state.queue == row.id end
    return rows, publish(state, nativeParty, fresh)
end
function M.setRole(role)
    assert(not pending and roleIndex[role] ~= nil, "Unavailable role selection")
    local ctx, services, model, ui = current()
    local state, nativeParty = status(model,ui), party(ctx,services)
    authorize(ctx,nativeParty,state,true)
    assert(state.state == 1 and state.role, "Choose a role before searching")
    lastError, failedRequest = nil, nil
    if state.role == role then return publish(state,nativeParty) end
    local request = receipt(ctx,nativeParty,"role",role)
    pending = request
    local ok, problem = pcall(function() ui:SetPreferredRole(roleIndex[role]) end)
    if pending ~= request then return M.snapshot() end
    if not ok then finish("native_request_failed") error(problem) end
    -- If the picker applied immediately, confirm through the current owner
    -- so the player can click a mode without waiting for another pump.
    -- A delayed preference still waits for observation on the next pump.
    if field(ui,"IntendedRole")==roleIndex[role] then return M.tick() end
    return publish(state,nativeParty)
end
function M.request(modeId)
    assert(not pending, "A queue operation is already pending")
    local operationGeneration = generation
    modeId = id(modeId)
    local ctx, services, model, ui = current()
    local state, nativeParty = status(model, ui), party(ctx, services)
    authorize(ctx, nativeParty, state)
    local _, rows, objects = catalog(ctx, ui)
    assert(operationGeneration == generation and not pending, "Practice changed during selection")
    assert(rows[modeId] and not rows[modeId].locked, "This mode is unavailable for the current party")
    -- A snapshot getter may deliver native callbacks. Revalidate after the BP
    -- boundary, including cancellation that occurred while it was executing.
    local freshCtx, freshServices, freshModel, freshUi = current()
    local freshState = status(freshModel, freshUi)
    if retired(freshCtx, freshState) then publish(freshState) error("An official match is already starting") end
    local freshParty = party(freshCtx, freshServices)
    authorize(freshCtx, freshParty, freshState)
    assert(operationGeneration == generation and same(ui, freshUi)
        and ctx.revision == freshCtx.revision and same(ctx.world, freshCtx.world) and same(ctx.pc, freshCtx.pc)
        and nativeParty.key == freshParty.key and state.state == freshState.state and state.queue == freshState.queue
        and state.role == freshState.role
        and contains(freshUi, objects[modeId]), "Queue context changed during selection")
    lastError, failedRequest = nil, nil
    if state.state == 2 and state.queue == modeId then return publish(state, nativeParty) end
    pending = receipt(ctx, nativeParty, state.state == 2 and "stopping" or "starting", modeId, state.queue)
    pending.role, pending.player = state.role, nativeParty.player
    if state.state == 2 then
        log("replace requested target=" .. modeId)
        local ok, problem = pcall(function() ui:Unqueue() end)
        if not ok then finish("native_request_failed") error(problem) end
    else
        log("start requested mode=" .. modeId)
        local ok, problem = pcall(function() ui:QueueForGameMode(objects[modeId]) end)
        if not ok then finish("native_request_failed") error(problem) end
    end
    if operationGeneration ~= generation then return M.snapshot() end
    return publish(state, nativeParty)
end
function M.cancel()
    assert(not pending, "A queue operation is already pending")
    local operationGeneration = generation
    local ctx, services, model, ui = current()
    local state, nativeParty = status(model, ui), party(ctx, services)
    authorize(ctx, nativeParty, state)
    assert(operationGeneration == generation and not pending, "Practice changed during cancellation")
    lastError, failedRequest = nil, nil
    if state.state == 1 then return publish(state, nativeParty) end
    pending = receipt(ctx, nativeParty, "cancelling", "", state.queue)
    log("stop requested")
    local ok, problem = pcall(function() ui:Unqueue() end)
    if not ok then finish("native_request_failed") error(problem) end
    if operationGeneration ~= generation then return M.snapshot() end
    return publish(state, nativeParty)
end
function M.handingOff(revision)
    return revision ~= nil and retiredRevision == revision
end
local function observe()
    local startGeneration = generation
    local ctx, services, model, ui = current()
    local state = status(model, ui)
    if retired(ctx, state) then return publish(state) end
    local nativeParty = party(ctx, services)
    if pending then
        if not matches(pending, ctx, nativeParty) then finish("context_changed")
        elseif confirmed(pending, state) then finish(nil)
        elseif now() >= pending.deadline then finish("request_timeout")
        elseif state.state ~= 1 and state.state ~= 2 then finish("status_unavailable")
        elseif state.recovering or state.ui_state ~= state.state then -- Wait for authoritative status.
        elseif pending.stage == "role" then
            if state.state ~= 1 then finish("queue_changed") end
        elseif pending.stage == "starting" then
            if state.state == 2 then finish("queue_changed") end
        elseif state.state == 2 then
            if state.queue ~= pending.previous then finish("queue_changed") end
        elseif pending.stage == "stopping" then
            local request, modeId = pending, pending.target
            local ok, problem = pcall(function()
                local _, rows, objects = catalog(ctx, ui)
                if generation ~= startGeneration or pending ~= request then return end
                -- Snapshot collection calls BP. Recheck the native state and
                -- current owner before sending; a match-found callback wins.
                local freshCtx, freshServices, freshModel, freshUi = current()
                local freshState = status(freshModel, freshUi)
                state, nativeParty, ctx = freshState, nil, freshCtx
                if retired(freshCtx, freshState) then return end
                local freshParty = party(freshCtx, freshServices)
                nativeParty = freshParty
                assert(rows[modeId] and not rows[modeId].locked, "mode_unavailable")
                assert(pending == request and matches(pending, freshCtx, freshParty) and same(ui, freshUi)
                    and freshCtx.revision ~= retiredRevision and contains(freshUi, objects[modeId])
                    and freshState.role == request.role
                    and not freshState.recovering and freshState.state == 1 and freshState.ui_state == 1, "context_changed")
                local t = now()
                if t >= request.deadline then finish("request_timeout") return end
                pending.stage, pending.deadline = "starting", t+TIMEOUT
                log("replacement start requested mode=" .. modeId)
                freshUi:QueueForGameMode(objects[modeId])
            end)
            if generation ~= startGeneration then return M.snapshot() end
            if not ok and pending == request then finish("replacement_unavailable") log("replacement blocked: " .. tostring(problem)) end
        end
    end
    return publish(state, ctx.stage == "active" and nativeParty or nil, ctx)
end
function M.tick()
    local ok, result = pcall(observe)
    if ok then return result end
    -- Losing the cache between Stop and Idle invalidates that switch. A
    -- future read must not silently resume it or show stale busy controls.
    if pending then finish("status_unavailable") end
    publish({state=0, queue=""})
    error(result, 0)
end
function M.stop(reason, forgetSearch)
    detachHome()
    if forgetSearch then search = nil
    elseif pending and pending.stage == "starting" then
        -- Exiting immediately can retire the operation before the first
        -- Queued event. Preserve only enough to request a read at Home.
        search = {player=pending.player, mode=pending.target, practice=true, last=now(), since=now()}
    end
    generation = generation+1
    pending, latest, lastError, failedRequest = nil, nil, nil, nil
    if reason then log("local operation discarded reason=" .. tostring(reason)) end
    -- Deliberately no Unqueue, acceptance, group request or world travel.
end
function M.snapshot()
    local result = {}
    for key, value in pairs(latest or {}) do result[key] = value end
    return result
end
return M
