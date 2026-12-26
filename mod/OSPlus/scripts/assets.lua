local UEHelpers = require("UEHelpers")
local cfg = require("config")
local log = require("log")

local M = {}

M.spriteMaterials = {}
M.pingSounds = {}
M.cachedBPClass = nil
M.cachedWidgetClass = nil
M.cachedGPS = nil
M.loaded = false

local cachedAssetRegistryHelpers = nil

local function getAssetRegistryHelpers()
    if cachedAssetRegistryHelpers and cachedAssetRegistryHelpers:IsValid() then
        return cachedAssetRegistryHelpers
    end
    cachedAssetRegistryHelpers = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers")
    return cachedAssetRegistryHelpers
end

-- OSPlus_UIFeedback(Cue) is shared by the two cooked UIs. UE4SS registers
-- short event names globally, so the base mod owns the only listener.
local uiEvents = {
    "ui_button_generic_hover", "ui_button_genericsmall", "ui_button_genericselect",
    "ui_button_genericdeselect", "ui_button_genericclose", "ui_button_characterselect",
    "ui_button_gamemodeopen", "ui_button_textbutton_hover", "ui_practice_reset",
    "ui_practice_core_spawn", "ui_practice_enemy_spawn", "ui_practice_enemy_despawn",
    "ui_button_generic",
}
local uiPaths = {}
for id, name in ipairs(uiEvents) do uiPaths[id] = "/Game/WwiseAudio/Events/ui/" .. name .. "." .. name end
local uiClasses = {
    WBP_PracticePicker_C=true, WBP_PracticeTile_C=true, WBP_PracticeSequenceRow_C=true,
    WBP_PracticeHomeHint_C=true, WBP_PracticeHotkeySettings_C=true,
    WBP_OSPlusEmoteTile_C=true, WBP_OSPlusEmoteLoadout_C=true,
    WBP_OSPlusFilterChip_C=true, WBP_OSPlusSlotPickerCard_C=true, WBP_OSPlusEquippedSlot_C=true,
}
local emoteButtons = {
    WBP_OSPlusEmoteTile_C="TileButton", WBP_OSPlusEquippedSlot_C="TileButton",
    WBP_OSPlusSlotPickerCard_C="HitButton", WBP_OSPlusFilterChip_C="Button_41",
}
local function valid(object) return object and object:IsValid() end
local function same(a,b) return valid(a) and valid(b) and a:GetAddress()==b:GetAddress() end
local function alive(object)
    return valid(object) and StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")(
        UEHelpers.GetKismetSystemLibrary(),object)==true
end
local function isEvent(object,id)
    return alive(object) and object:GetFullName()=="AkAudioEvent " .. uiPaths[id]
end
local function refValue(ref)
    -- A reflected array can yield a RemoteUnrealParam or a direct UObject.
    local ok,value = pcall(function() return ref:get() end)
    return ok and value or ref
end

-- Resolve one event per Home tick. Keep the small, fixed set alive across
-- travel via the game's GC ledger. Never keep UObject wrappers in Lua.
local function prepareEvent(id)
    local instance = UEHelpers.GetGameViewportClient().GameInstance
    if not alive(instance) then return end
    local event = StaticFindObject(uiPaths[id])
    if not valid(event) then
        event = getAssetRegistryHelpers():GetAsset({
            PackageName=UEHelpers.FindOrAddFName("/Game/WwiseAudio/Events/ui/" .. uiEvents[id]),
            AssetName=UEHelpers.FindOrAddFName(uiEvents[id]),
        })
    end
    if not isEvent(event,id) or not same(instance,UEHelpers.GetGameViewportClient().GameInstance) then return end
    local refs = instance.ReferencedObjects
    local count = refs:GetArrayNum()
    if count < 0 or count >= 4096 then return end
    for i=1,count do
        if same(refValue(refs[i]),event) then return true end
    end
    refs[count+1] = event
    return refs:GetArrayNum()==count+1 and same(refValue(refs[count+1]),event)
end
local registered = false
local nextEvent, prepared = 1, 0
function M.prepareUI()
    if nextEvent > #uiEvents or not registered then return true end
    local ok,retained = pcall(prepareEvent,nextEvent)
    if ok and retained then prepared = prepared+1 end
    nextEvent = nextEvent + 1
    if nextEvent > #uiEvents then
        log.log(("[UI] Native feedback prepared %d/%d"):format(prepared,#uiEvents))
    end
    return nextEvent > #uiEvents
end

local lastSound, lastEquip, equipOwner = -1, -1, nil
local function postUI(id,widget)
    if id=="select" then id=3 end
    if not uiPaths[id] or id==13 or not alive(widget) then return false end
    local class = widget:GetClass():GetFName():ToString()
    if not uiClasses[class] or (id>=9 and class~="WBP_PracticePicker_C") then return false end
    local now = os.clock()
    local hover = id==1 or id==8
    if hover and now-lastSound < 0.065 then return false end
    if id<=8 and not widget:GetIsEnabled() then return false end
    if hover and emoteButtons[class] then
        local button = widget[emoteButtons[class]]
        if not alive(button) or not button:GetIsEnabled() or not button:IsHovered() then return false end
    end
    local pc = widget:GetOwningPlayer()
    local world = UEHelpers.GetGameViewportClient():GetWorld()
    if not alive(pc) or not pc:IsLocalController() or not same(world,widget:GetWorld())
        or not same(world,pc:GetWorld()) then return false end

    if hover and StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary"):IsDragDropping() then return false end
    -- Swapping slots writes two assignments synchronously for one gesture.
    local equip = id==3 and class=="WBP_OSPlusEmoteLoadout_C"
    if equip and equipOwner==widget:GetAddress() and now-lastEquip < 0.020 then return false end

    -- Input callbacks only look up resident objects. Fall back before posting,
    -- never retry a post based on its playing ID (a cue may already be audible).
    local event = StaticFindObject(uiPaths[id])
    if not isEvent(event,id) then
        id = hover and (id==1 and 8 or 1) or 13
        event = StaticFindObject(uiPaths[id])
        if not isEvent(event,id) then return false end
    end
    local ak = StaticFindObject("/Script/AkAudio.Default__AkGameplayStatics")
    if not valid(ak) then return false end
    ak:PostGlobalEventFromAkStatics(event)
    lastSound = now
    if equip then lastEquip, equipOwner = now, widget:GetAddress() end
    return true
end

function M.playUI(cue,widget)
    local ok,played = pcall(postUI,cue,widget)
    return ok and played==true
end

local function onFeedback(context,cue)
    postUI(type(cue)=="number" and cue or cue:get(),context:get())
end
function M.initUIAudio()
    if registered then return end
    registered = pcall(RegisterCustomEvent,"OSPlus_UIFeedback",function(context,cue)
        pcall(onFeedback,context,cue)
    end)
    if not registered then log.log("[UI] Native audio feedback unavailable") end
end

function M.findAsset(assetPath)
    local assetName = assetPath:match("[^/]+$")

    local tryPaths = {
        assetPath .. "." .. assetName,
        "MaterialInstanceConstant " .. assetPath .. "." .. assetName,
        "Texture2D " .. assetPath .. "." .. assetName,
    }
    for _, path in ipairs(tryPaths) do
        local ok, obj = pcall(StaticFindObject, path)
        if ok and obj and type(obj) == "userdata" then
            local validOk, isValid = pcall(function() return obj:IsValid() end)
            if validOk and isValid then return obj end
        end
    end

    local arh = getAssetRegistryHelpers()
    if not arh or not arh:IsValid() then return nil end

    local ok, result = pcall(function()
        local assetData = {
            ["PackageName"] = UEHelpers.FindOrAddFName(assetPath),
            ["AssetName"] = UEHelpers.FindOrAddFName(assetName),
        }
        return arh:GetAsset(assetData)
    end)
    if ok and result then
        local validOk, isValid = pcall(function() return result:IsValid() end)
        if validOk and isValid then return result end
    end
    return nil
end

function M.loadBPClass(packagePath, className)
    local arh = getAssetRegistryHelpers()
    if not arh or not arh:IsValid() then return nil end

    local ok, cls = pcall(function()
        local assetData = {
            ["PackageName"] = UEHelpers.FindOrAddFName(packagePath),
            ["AssetName"] = UEHelpers.FindOrAddFName(className .. "_C"),
        }
        return arh:GetAsset(assetData)
    end)
    if ok and cls then
        local v, isV = pcall(function() return cls:IsValid() end)
        if v and isV then return cls end
    end

    local ok2, bp = pcall(function()
        local assetData = {
            ["PackageName"] = UEHelpers.FindOrAddFName(packagePath),
            ["AssetName"] = UEHelpers.FindOrAddFName(className),
        }
        return arh:GetAsset(assetData)
    end)
    if ok2 and bp then
        local v2, isV2 = pcall(function() return bp:IsValid() end)
        if v2 and isV2 then
            local ok3, gen = pcall(function() return bp.GeneratedClass end)
            if ok3 and gen then
                local v3, isV3 = pcall(function() return gen:IsValid() end)
                if v3 and isV3 then return gen end
            end
        end
    end

    local fallbacks = {
        "BlueprintGeneratedClass " .. packagePath .. "." .. className .. "_C",
        "WidgetBlueprintGeneratedClass " .. packagePath .. "." .. className .. "_C",
        packagePath .. "." .. className .. "_C",
    }
    for _, p in ipairs(fallbacks) do
        local ok4, cls4 = pcall(StaticFindObject, p)
        if ok4 and cls4 then
            local v4, isV4 = pcall(function() return cls4:IsValid() end)
            if v4 and isV4 then return cls4 end
        end
    end

    return nil
end

function M.loadAll()
    log.log("--- Loading ping assets ---")
    local loaded = 0
    for key, path in pairs(cfg.PING_SPRITE_MATS) do
        local mat = M.findAsset(path)
        if mat then
            M.spriteMaterials[key] = mat
            loaded = loaded + 1
            log.log("  MI: " .. key .. " -> " .. log.safeFullName(mat))
        else
            log.log("  MI NOT found: " .. key)
        end
    end
    log.log("Materials: " .. loaded .. "/6")

    log.log("--- BP_PingMarker ---")
    M.cachedBPClass = M.loadBPClass("/Game/CustomPings/VFX/BP_PingMarker", "BP_PingMarker")
    if M.cachedBPClass then
        log.log("  Loaded: " .. log.safeFullName(M.cachedBPClass))
    else
        log.log("  BP_PingMarker NOT found!")
    end

    log.log("--- SFX ---")
    for key, path in pairs(cfg.PING_SFX) do
        local sfx = M.findAsset(path)
        if sfx then
            M.pingSounds[key] = sfx
            log.log("  SFX: " .. key .. " -> " .. log.safeFullName(sfx))
        else
            log.log("  SFX NOT found: " .. key)
        end
    end

    log.log("--- UGameplayStatics ---")
    M.cachedGPS = StaticFindObject("/Script/Engine.Default__GameplayStatics")
    if M.cachedGPS then
        log.log("  Loaded: " .. log.safeFullName(M.cachedGPS))
    else
        log.log("  UGameplayStatics NOT found!")
    end

    log.log("--- WBP_PingWheel ---")
    M.cachedWidgetClass = M.loadBPClass("/Game/CustomPings/UI/WBP_PingWheel", "WBP_PingWheel")
    if M.cachedWidgetClass then
        log.log("  Loaded: " .. log.safeFullName(M.cachedWidgetClass))
    else
        log.log("  WBP_PingWheel NOT found!")
    end

    M.loaded = true
    return loaded
end

function M.ensureLoaded()
    if M.loaded then return end
    log.try("loadAssets", M.loadAll)
end

function M.ensureMaterialValid(key)
    local mat = M.spriteMaterials[key]
    if mat then
        local ok, valid = pcall(function() return mat:IsValid() end)
        if ok and valid then return mat end
    end
    local path = cfg.PING_SPRITE_MATS[key]
    if not path then return nil end
    local newMat = M.findAsset(path)
    if newMat then
        M.spriteMaterials[key] = newMat
        log.log("  Material refreshed: " .. key)
    end
    return newMat
end

function M.reset()
    M.spriteMaterials = {}
    M.pingSounds = {}
    M.cachedBPClass = nil
    M.cachedWidgetClass = nil
    M.cachedGPS = nil
    M.loaded = false
end

return M
