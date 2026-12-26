-- Selected-character and catalog preparation. The cooked actor owns asynchronous
-- loads and strong references; Lua keeps scalar receipts, never UObject refs.
-- No per-frame/idle loop, native bundle mutation, effect spawn or sound playback.
local H = require("UEHelpers")
local catalog = require("local_practice_asset_catalog")
local M = {}
local CLASS = "/Game/Mods/OSPlusDebugPracticeAssets/ModActor.ModActor_C"
local serial = 0
local function valid(object)
    return object ~= nil and object:IsValid()
        and StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")(H.GetKismetSystemLibrary(), object) == true
end
local function path(object)
    assert(valid(object), "Asset preparation object is unavailable")
    return assert(object:GetFullName():match("^[^ ]+ (.+)$"))
end
local function same(a,b)
    return valid(a) and valid(b) and a:GetAddress() == b:GetAddress()
end
local function text(value) return type(value) == "string" and value or value:ToString() end
local function current(world,pc,content)
    local viewport = H.GetGameViewportClient()
    return valid(viewport) and same(viewport:GetWorld(),world)
        and same(H.GetGameplayStatics():GetPlayerController(world,0),pc)
        and same(pc:GetWorld(),world) and pc:IsLocalController()
        and (content or pc:HasAuthority()) and pc:IsInPracticeGameMode()
end
local function driver(world) return valid(world.NetDriver) and world.NetDriver:GetAddress() or 0 end
local function actorFor(record, world, pc)
    assert(record and not record.retired and valid(world) and valid(pc)
        and world:GetAddress() == record.world and pc:GetAddress() == record.controller and current(world,pc,record.kind=="content")
        and (record.kind~="content" or driver(world)==record.netDriver),
        "Asset preparation belongs to another Practice world")
    local actor = StaticFindObject(record.actor)
    assert(valid(actor) and actor:GetAddress() == record.address
        and not actor:IsActorBeingDestroyed() and same(actor:GetWorld(),world)
        and same(actor:GetOwner(),pc) and path(actor:GetClass()) == CLASS
        and actor.Epoch == record.epoch and actor.bReplicates == false,
        "Asset preparation actor ownership changed")
    return actor
end
local function beginPaths(world,pc,paths,token,details)
    local content=details.kind=="content"
    assert(type(paths) == "table" and #paths > 0 and #paths <= 4096,
        "Practice asset list is unavailable")
    local cls = StaticFindObject(CLASS)
    if not valid(cls) then
        cls = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({
            PackageName=H.FindOrAddFName(CLASS:match("^(.+)%.[^.]+$")),
            AssetName=H.FindOrAddFName(CLASS:match("%.([^.]+)$"))})
    end
    assert(valid(cls) and path(cls) == CLASS, "Practice asset preparation helper is unavailable")
    local function checkCurrent()
        assert(current(world,pc,content) and (not content or driver(world)==details.netDriver),
            "Practice changed while loading the asset preparation helper")
    end
    checkCurrent()
    serial = serial+1
    assert(serial < 2147483647, "Asset preparation epoch exhausted")
    local transform = {Translation={X=0,Y=0,Z=0}, Rotation={X=0,Y=0,Z=0,W=1}, Scale3D={X=1,Y=1,Z=1}}
    local gameplay = H.GetGameplayStatics()
    local actor = gameplay:BeginDeferredActorSpawnFromClass(world,cls,transform,1,pc)
    assert(valid(actor), "Practice asset preparation helper did not spawn")
    local ok, result = pcall(function()
        checkCurrent()
        gameplay:FinishSpawningActor(actor,transform)
        checkCurrent()
        assert(actor:OSPlus_Configure(paths,serial) == true, "Asset preparation configuration was rejected")
        local record = {world=world:GetAddress(),controller=pc:GetAddress(),actor=path(actor),
            address=actor:GetAddress(),epoch=serial,token=token,character=details.character,skin=details.skin,
            count=#paths,started=os.clock(),deadline=os.time()+30,metadata=details.metadata,
            kind=details.kind,netDriver=details.netDriver}
        actorFor(record,world,pc):OSPlus_Start()
        return record
    end)
    if not ok then
        if valid(actor) and same(actor:GetWorld(),world) then actor:K2_DestroyActor() end
        error(result)
    end
    return result
end
function M.begin(world, pc, character, skin, token)
    assert(valid(world) and valid(pc) and same(pc:GetWorld(),world)
        and pc:IsLocalController() and pc:HasAuthority() and pc:IsInPracticeGameMode(),
        "Asset preparation requires the local Practice host")
    local characterPath, skinPath = path(character), path(skin)
    assert(character:IsA(StaticFindObject("/Script/Prometheus.PMCharacterData"))
        and skin:IsA(StaticFindObject("/Script/Prometheus.PMSkinData"))
        and text(skin.CharacterId) == text(character:GetCharacterId()),
        "Asset preparation skin belongs to another character")
    local paths, metadata = catalog.resolve(characterPath,skinPath)
    return beginPaths(world,pc,paths,token,{character=characterPath,skin=skinPath,metadata=metadata})
end
function M.beginContent(world,pc,token)
    assert(valid(world) and valid(pc) and current(world,pc,true),
        "Catalog preparation requires the current local Practice player")
    local content=require("game_content_catalog")
    return beginPaths(world,pc,content.preparationPaths(),token,
        {kind="content",netDriver=driver(world),metadata=content.metadata()})
end
function M.poll(record, world, pc)
    local actor = actorFor(record,world,pc)
    if actor.Failed == true then
        local failed = actor.FailedPath
        local failedPath = failed and text(failed) or ""
        error("Asset preparation failed: " .. (failedPath ~= "" and failedPath or "unknown path")
            .. (record.skin and " skin=" .. record.skin or ""))
    end
    assert(actor.RequestedCount == record.count and actor.LoadedCount >= 0
        and actor.LoadedCount <= record.count, "Asset preparation counters changed")
    if actor.Ready == true then
        assert(actor.LoadedCount == record.count, "Asset preparation completed with missing assets")
        if not record.ready then record.ready=true record.seconds=os.clock()-record.started end
        return true
    end
    assert(os.time() < record.deadline, "Practice assets took too long to prepare")
    return false
end
function M.retire(record, world, pc)
    if not record or record.retired then return true end
    -- A departed world's actors and latent actions are retired by the engine.
    -- Never resolve an old path and touch a replacement actor in the new world.
    if valid(world) and valid(pc) and world:GetAddress() == record.world
        and pc:GetAddress() == record.controller then
        local actor = StaticFindObject(record.actor)
        if valid(actor) and not (actor:GetAddress() == record.address and actor:IsActorBeingDestroyed()) then
            actor = actorFor(record,world,pc)
            actor:OSPlus_Stop()
            assert(not valid(actor) or actor:IsActorBeingDestroyed(), "Asset preparation helper did not stop")
        end
    end
    record.retired = true
    return true
end
return M
