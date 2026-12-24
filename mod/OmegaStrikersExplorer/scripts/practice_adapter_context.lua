-- Explicit admission for reusing solo presentation in the one-player listen test.
-- Only scalar identities and the session owner's reacquiring provider persist.
-- No registration means the original standalone adapters retain their policy.
local H = require("UEHelpers")
local M, session = {}, nil
local maps = {GameMapPractice=true, GameMapAhtenCity=true, GameMapAtlasLab=true,
    GameMapClarionCorp=true, GameMapDigitalWorld=true, GameMapDrums=true,
    GameMapMusicStage=true, GameMapNightMarket=true, GameMapObscura=true,
    GameMapOniVillage=true, GameMapRGM=true, GameMapSummerSplash=true}
local roots = {
    OSPlusDebugPracticeEffects="OSPlusPartyPracticeEffects",
    OSPlusDebugPracticePresentation="OSPlusPartyPracticePresentation",
    OSPlusDebugPracticeEnergy="OSPlusPartyPracticeEnergy",
}
local function valid(object)
    return object ~= nil and object:IsValid()
        and StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")(H.GetKismetSystemLibrary(), object) == true
end
local function identity(object) return valid(object) and object:GetFullName() or "none" end
local function checked(provider, hostCosmetics, guestReactions)
    local world, pc, gm, gs = provider()
    assert(valid(world) and valid(pc) and valid(gs)
        and ((guestReactions and not valid(gm)) or (not guestReactions and valid(gm))), "Presentation admission unavailable")
    assert(maps[world:GetFName():ToString()] and valid(world.NetDriver)
        and ((guestReactions and valid(world.NetDriver.ServerConnection))
            or (not guestReactions and not valid(world.NetDriver.ServerConnection)))
        and ((not hostCosmetics and world.NetDriver.ClientConnections:GetArrayNum() == 0)
            or (hostCosmetics and world.NetDriver.ClientConnections:GetArrayNum() >= 1
                and world.NetDriver.ClientConnections:GetArrayNum() <= 2)),
        "Presentation adapter listen-world scope changed")
    assert(pc:IsLocalController() and pc:IsInPracticeGameMode()
        and ((guestReactions and not pc:HasAuthority() and not gs:HasAuthority())
            or (not guestReactions and pc:HasAuthority() and gs:HasAuthority() and gm:HasAuthority()
                and gm:GetClass():GetFName():ToString() == "GameMode_Practice_C"))
        and gs:GetClass():GetFName():ToString() == "GameState_Tutorial_C",
        "Presentation authority or Practice mode changed")
    local actors={pc,gs}
    if valid(gm) then actors[#actors+1]=gm end
    for _, actor in ipairs(actors) do
        assert(valid(actor:GetWorld()) and actor:GetWorld():GetAddress() == world:GetAddress(),
            "Presentation provider returned an actor from another world")
    end
    return world, pc, gm, gs
end
local function configure(provider, nativeHud, hostCosmetics, guestReactions)
    assert(not session and type(provider) == "function", "Presentation admission already registered")
    local world, pc = checked(provider, hostCosmetics, guestReactions)
    session = {provider=provider, world=world:GetAddress(), worldName=identity(world),
        pc=pc:GetAddress(), pcName=identity(pc), driver=world.NetDriver:GetAddress(),
        driverName=identity(world.NetDriver), helpers={}, nativeHud=nativeHud,
        hostCosmetics=hostCosmetics==true,guestReactions=guestReactions==true}
end
function M.configure(provider, nativeHud)
    configure(provider, nativeHud, false)
end
function M.configureHost(provider, nativeHud)
    configure(provider, nativeHud, true)
end
function M.configureGuest(provider, nativeHud)
    configure(provider, nativeHud, false, true)
end
function M.nativeHud(world,pc)
    assert(session and (M.validate(world,pc) or M.validateHost(world,pc) or M.validateGuest(world,pc))
        and type(session.nativeHud)=="function",
        "Current native HUD resolver unavailable")
    return session.nativeHud(world,pc,pc.PlayerState)
end
local function registered(s, world, pc, currentWorld, currentPC)
    return session == s and valid(world) and valid(pc) and world:GetAddress() == s.world
        and pc:GetAddress() == s.pc and identity(world) == s.worldName
        and identity(pc) == s.pcName and currentWorld:GetAddress() == s.world
        and currentPC:GetAddress() == s.pc and world.NetDriver:GetAddress() == s.driver
        and identity(world.NetDriver) == s.driverName and session == s
end
local function modeMatches(s, hostCosmetics, guestReactions)
    return s and s.hostCosmetics == hostCosmetics and s.guestReactions == (guestReactions == true)
end
local function current(hostCosmetics, guestReactions)
    local s = session
    assert(modeMatches(s, hostCosmetics, guestReactions), "Presentation admission mode changed")
    local world, pc, gm, gs = checked(s.provider, hostCosmetics, guestReactions)
    assert(registered(s, world, pc, world, pc), "Presentation admission epoch changed")
    return world, pc, gm, gs
end
-- Acquire and validate together for a coordinator pass. Results are returned
-- only to that caller; independent callbacks still reacquire through validate.
function M.current() return current(false) end
function M.currentHost() return current(true) end
function M.currentGuest() return current(false, true) end
local function validate(world, pc, hostCosmetics, guestReactions)
    local s = session
    if not modeMatches(s, hostCosmetics, guestReactions) then return false end
    local ok, result = pcall(function()
        local currentWorld, currentPC = checked(s.provider, hostCosmetics, guestReactions)
        return registered(s, world, pc, currentWorld, currentPC)
    end)
    return ok and result == true
end
function M.validate(world, pc) return validate(world, pc, false) end
function M.validateHost(world, pc) return validate(world, pc, true) end
function M.validateGuest(world, pc) return validate(world, pc, false, true) end
function M.helperPath(original)
    if not session then return original end
    local root = original:match("^/Game/Mods/([^/]+)/")
    if not roots[root] then return original end
    if session.guestReactions and root~="OSPlusDebugPracticePresentation" and root~="OSPlusDebugPracticeEnergy" then return original end
    return original:gsub("/" .. root .. "/", "/" .. roots[root] .. "/", 1)
end
function M.admitHelper(helper, world, pc)
    if not session then return end
    assert(M.validate(world, pc) and valid(helper) and helper:HasAuthority()
        and helper:GetWorld():GetAddress() == world:GetAddress(), "Presentation helper admission changed")
    local helperPath = helper:GetFullName():match("^[^ ]+ (.+)$")
    local key = tostring(helper:GetAddress()) .. "|" .. helperPath
    if session.helpers[key] then return end
    local owner = helper:GetOwner()
    assert(not valid(owner) or owner:GetAddress() == pc:GetAddress(), "Presentation helper belongs to another player")
    if not valid(owner) then helper:SetOwner(pc) end
    assert(helper:OSPlusParty_AdmitPresentationContext(pc, world.NetDriver) == true,
        "Cooked presentation helper rejected admission")
    session.helpers[key] = {address=helper:GetAddress(), path=helperPath}
end
function M.admitEnergyHelper(helper, world, pc)
    if not session then return end
    if M.validate(world,pc) then return M.admitHelper(helper,world,pc) end
    assert((M.validateHost(world,pc) or M.validateGuest(world,pc)) and valid(helper)
        and helper:HasAuthority() and helper.bReplicates==false
        and helper:GetWorld():GetAddress()==world:GetAddress(), "Local energy helper admission changed")
    assert(valid(helper:GetClass()) and helper:GetClass():GetFullName()==
        "BlueprintGeneratedClass /Game/Mods/OSPlusPartyPracticeEnergy/ModActor.ModActor_C",
        "Unexpected local energy helper class")
    local helperPath=helper:GetFullName():match("^[^ ]+ (.+)$")
    local key=tostring(helper:GetAddress()).."|"..helperPath
    if session.helpers[key] then return end
    local owner=helper:GetOwner()
    assert(not valid(owner) or owner:GetAddress()==pc:GetAddress(), "Energy helper belongs to another controller")
    if not valid(owner) then helper:SetOwner(pc) end
    local admitted
    if session.guestReactions then
        admitted=helper:OSPlusParty_AdmitGuestEnergyContext(pc,world.NetDriver)
    else
        admitted=helper:OSPlusParty_AdmitPresentationContext(pc,world.NetDriver)
    end
    assert(admitted==true,"Cooked local energy helper rejected admission")
    session.helpers[key]={address=helper:GetAddress(),path=helperPath}
end
function M.admitHostHelper(helper, world, pc)
    assert(M.validateHost(world, pc) and valid(helper) and helper:HasAuthority() and helper.bReplicates==false
        and helper:GetWorld():GetAddress() == world:GetAddress(), "Host cosmetic helper admission changed")
    local helperPath = helper:GetFullName():match("^[^ ]+ (.+)$")
    local helperClass = valid(helper:GetClass()) and helper:GetClass():GetFullName() or ""
    assert(helperPath and (helperClass == "BlueprintGeneratedClass /Game/Mods/OSPlusPartyPracticeEffects/ModActor.ModActor_C"
        or helperClass == "BlueprintGeneratedClass /Game/Mods/OSPlusPartyPracticePresentation/ModActor.ModActor_C"),
        "Unexpected host cosmetic helper class")
    local key = tostring(helper:GetAddress()) .. "|" .. helperPath
    if session.helpers[key] then
        assert(helper.OSPlusPartyHostPresentation == true, "Host cosmetic receipt was revoked")
        return
    end
    local owner=helper:GetOwner()
    assert(not valid(owner) or owner:GetAddress()==pc:GetAddress(), "Host helper belongs to another controller")
    if not valid(owner) then helper:SetOwner(pc) end
    assert(helper:OSPlusParty_AdmitHostPresentationContext(pc,world.NetDriver)==true
        and helper.OSPlusPartyHostPresentation==true, "Cooked host cosmetic helper rejected admission")
    session.helpers[key]={address=helper:GetAddress(),path=helperPath}
end
function M.admitGuestHelper(helper, world, pc)
    assert(M.validateGuest(world,pc) and valid(helper) and helper:HasAuthority() and helper.bReplicates==false
        and helper:GetWorld():GetAddress()==world:GetAddress(), "Guest reaction helper admission changed")
    local helperPath=helper:GetFullName():match("^[^ ]+ (.+)$")
    assert(valid(helper:GetClass()) and helper:GetClass():GetFullName()==
        "BlueprintGeneratedClass /Game/Mods/OSPlusPartyPracticePresentation/ModActor.ModActor_C",
        "Unexpected guest reaction helper class")
    local key=tostring(helper:GetAddress()).."|"..helperPath
    if session.helpers[key] then
        assert(helper.OSPlusPartyGuestReactions==true,"Guest reaction receipt was revoked")
        return
    end
    local owner=helper:GetOwner()
    assert(not valid(owner) or owner:GetAddress()==pc:GetAddress(),"Guest helper belongs to another controller")
    if not valid(owner) then helper:SetOwner(pc) end
    assert(helper:OSPlusParty_AdmitGuestReactionsContext(pc,world.NetDriver)==true
        and helper.OSPlusPartyGuestReactions==true,"Cooked guest reaction helper rejected admission")
    session.helpers[key]={address=helper:GetAddress(),path=helperPath}
end
function M.clear()
    local prior = session
    session = nil -- revoke all callbacks before native cleanup
    if not prior then return true end
    local failures = {}
    for _, record in pairs(prior.helpers) do
        local ok, problem = pcall(function()
            local helper = StaticFindObject(record.path)
            if valid(helper) and helper:GetAddress() == record.address
                and valid(helper:GetWorld()) and helper:GetWorld():GetAddress() == prior.world then
                helper:OSPlusParty_ClearPresentationContext()
            end
        end)
        if not ok then failures[#failures+1] = tostring(problem) end
    end
    return #failures == 0, table.concat(failures, "; ")
end
return M
