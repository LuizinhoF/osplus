-- Reuse the accepted solo presentation adapters under explicit one-player
-- listen-host admission. Session/transport ownership remains in party_practice.
local H = require("UEHelpers")
local admission = require("practice_adapter_context")
local effects = require("local_practice_effects")
local presentation = require("local_practice_presentation")
local coreBridge = require("local_practice_core_bridge")
local corePresentation = require("local_practice_core_presentation")
local energy = require("local_practice_energy")
local readyAudioAvailable,readyAudio = pcall(require,"local_practice_ready_audio")
if not readyAudioAvailable then readyAudio=nil end
local orbs = require("local_practice_orbs")
local hostEffectsAvailable, hostEffects = pcall(require, "party_practice_host_effects")
if not hostEffectsAvailable then hostEffects=nil end
local M, session = {}, nil
local function valid(object)
    return object ~= nil and object:IsValid()
        and StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")(H.GetKismetSystemLibrary(), object) == true
end
local function path(object) return valid(object) and object:GetFullName():match("^[^ ]+ (.+)$") or "none" end
local function same(a,b) return valid(a) and valid(b) and a:GetAddress() == b:GetAddress() end
local function unwrap(value)
    if type(value) ~= "userdata" then return value end
    local ok,result=pcall(function() return value:get() end)
    return ok and result or value
end
local function text(value) return type(value) == "string" and value or value:ToString() end
local function ready(pc)
    local ps, pawn = pc.PlayerState, pc.Pawn
    return valid(ps) and valid(pawn) and pawn:IsFullyInitialized() and not pawn:IsDead()
        and ps:IsLocalPlayer() and ps:HasAuthority() and pawn:IsLocallyControlled()
        and same(pawn.PlayerState, ps) and same(ps:GetPawn(), pawn)
end

local terrainAvailable,terrainFactory=pcall(require,"party_practice_terrain_presentation")
local function terrainDependencies()
    return {
        current=function()
            assert(session and session.provider,"Terrain presentation session is unavailable")
            return session.provider()
        end,
        cleanupWorld=function()
            local view=H.GetGameViewportClient()
            return valid(view) and view:GetWorld() or nil
        end,
        admitted=function(world,pc)
            if not session then return false end
            if session.kind=="partyHost" then return admission.validateHost(world,pc) end
            return session.kind~="guestReactions" and admission.validate(world,pc)
        end,
        valid=valid,findObject=StaticFindObject,name=H.FindOrAddFName,
        markerHelper=effects.sharedMarkerHelper,
        loadClass=function(classPath)
            local cls=StaticFindObject(classPath)
            if not valid(cls) then
                cls=StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({
                    PackageName=H.FindOrAddFName(classPath:match("^(.+)%.[^.]+$")),
                    AssetName=H.FindOrAddFName(classPath:match("%.([^.]+)$"))})
            end
            assert(valid(cls) and path(cls)==classPath and cls:GetClass():GetFName():ToString()=="BlueprintGeneratedClass",
                "Authored terrain presentation class is unavailable")
            return cls
        end,
        invoke=function(functionPath,receiver,...)
            local fn=StaticFindObject(functionPath)
            assert(valid(fn) and fn:GetClass():GetFName():ToString()=="Function","Terrain presentation function is unavailable")
            return fn(receiver,...)
        end,
    }
end
local terrain=terrainAvailable and terrainFactory.new(terrainDependencies()) or nil
local splashAvailable,splashFactory=pcall(require,"party_practice_splash_presentation")
local splash=splashAvailable and splashFactory.new(terrainDependencies()) or nil
local drumsAvailable,drumsFactory=pcall(require,"party_practice_drum_presentation")
local drums=drumsAvailable and drumsFactory.new(terrainDependencies()) or nil
function M.scenarioDrumPhase(mode,actor,remaining,wasPaused)
    assert(session and session.provider and drums,"Drum phase restoration is unavailable")
    local world,pc=session.provider()
    assert(valid(world)and valid(pc)and pc:HasAuthority()and valid(world.NetDriver),"Only the Practice host restores drum phases")
    -- Native clients own their multicast cooldown effects. Until a phase
    -- notification can replace those exact components, do not claim parity.
    local connected=world.NetDriver.ClientConnections:GetArrayNum()
    assert(connected==0 or(remaining==0 and actor.OnCooldown==false),
        "Drum cooldown snapshots are not available with guests yet")
    assert(mode=="validate"or mode=="restore","Unsupported drum setup action")
    return mode=="validate"and drums.validateCooldown(actor,remaining,wasPaused)
        or drums.restoreCooldown(actor,remaining,wasPaused)
end
local maelstromAvailable,maelstromFactory=pcall(require,"party_practice_maelstrom_presentation")
local maelstrom=maelstromAvailable and maelstromFactory.new(terrainDependencies()) or nil
local clarionAvailable,clarionFactory=pcall(require,"party_practice_clarion_presentation")
local clarion=clarionAvailable and clarionFactory.new(terrainDependencies()) or nil

-- The native character request consumes ChosenSkinData before falling back to
-- its default. Resolve only this local account's actual owned equipped skin.
function M.resolveSkin(getContext, requested)
    local world, pc, _, gs = getContext()
    local ps = pc.PlayerState
    assert(valid(ps) and ps:HasAuthority() and ps:IsLocalPlayer() and same(ps:GetOwner(), pc)
        and (gs.CurrentMatchPhase == 0 or gs.CurrentMatchPhase == 5), "Equipped-skin player is unavailable")
    assert(valid(requested) and requested:IsA(StaticFindObject("/Script/Prometheus.PMCharacterData")),
        "Equipped-skin character is unavailable")
    local id = text(requested:GetCharacterId())
    local library = StaticFindObject("/Script/Prometheus.Default__PMUISubsystemBase")
    local subsystem, model = library:GetUISubsystem(world), library:GetUIDataModel(world)
    assert(valid(subsystem) and valid(model) and same(subsystem.UIDataModel, model) and valid(model.Catalog),
        "Equipped-skin catalog is unavailable")
    local catalog, equipment, found = model.Catalog, nil, false
    catalog.EquippedEntitlementsByCharacterId:ForEach(function(key,value)
        if text(unwrap(key)) == id then
            assert(not found, "Duplicate equipped-skin character entry")
            found, equipment = true, unwrap(value)
        end
    end)
    assert(not found or valid(equipment), "Equipped-skin entry is invalid")
    local instance = StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics"):GetPMGameInstance(world)
    assert(valid(instance), "Equipped-skin game instance is unavailable")
    local defaultSkin = instance:GetDefaultSkinDataForCharacter(requested)
    local skin=defaultSkin
    if found and valid(equipment.Skin) then
        skin=equipment.Skin.DataAsset
        assert(valid(skin), "Equipped-skin asset is not loaded")
    end
    assert(valid(skin) and skin:IsA(StaticFindObject("/Script/Prometheus.PMSkinData"))
        and text(unwrap(skin.CharacterId)) == id, "Equipped skin belongs to another character")
    local count, owned = catalog.OwnedSkins:GetArrayNum(), false
    assert(count >= 0 and count <= 4096, "Unexpected owned-skin inventory size")
    for i=1,count do
        local item = unwrap(catalog.OwnedSkins[i])
        if valid(item) and same(item.DataAsset, skin) then owned = true end
    end
    assert(owned or same(defaultSkin, skin), "Equipped skin is neither owned nor the native default")
    local currentWorld, currentPC = getContext()
    assert(same(currentWorld,world) and same(currentPC,pc) and same(pc.PlayerState,ps),
        "Player changed during equipped-skin resolution")
    return skin, {character=id, skin=path(skin), owned=owned, default=same(defaultSkin,skin)}
end
function M.seedSkin(getContext, requested)
    local skin, receipt = M.resolveSkin(getContext, requested)
    local _, pc = getContext()
    local ps = pc.PlayerState
    ps.ChosenSkinData = skin
    assert(same(ps.ChosenSkinData,skin), "Equipped-skin seed readback failed")
    return receipt
end

local function initializeKeeper(world, pc, gs)
    assert(ready(pc) and gs.CurrentMatchPhase == 5, "Niagara manager requires a ready player")
    if valid(gs.NiagaraKeeper) then
        assert(gs.NiagaraKeeper:GetClass():GetFName():ToString() == "PMNiagaraKeeper"
            and same(gs.NiagaraKeeper:GetWorld(),world) and same(gs.NiagaraKeeper:GetOwner(),gs),
            "Existing Niagara manager ownership mismatch")
        return
    end
    for _, keeper in ipairs(FindAllOf("PMNiagaraKeeper") or {}) do
        assert(not valid(keeper) or not same(keeper:GetWorld(),world), "Unassigned Niagara manager already exists")
    end
    local transform = {Translation={X=0,Y=0,Z=0},Rotation={X=0,Y=0,Z=0,W=1},Scale3D={X=1,Y=1,Z=1}}
    local gameplay, keeperClass = H.GetGameplayStatics(), StaticFindObject("/Script/Prometheus.PMNiagaraKeeper")
    assert(valid(keeperClass), "Niagara manager class unavailable")
    local keeper = gameplay:BeginDeferredActorSpawnFromClass(world,keeperClass,transform,1,gs)
    assert(valid(keeper), "Niagara manager spawn failed")
    gameplay:FinishSpawningActor(keeper,transform)
    assert(valid(keeper) and same(keeper:GetWorld(),world) and same(keeper:GetOwner(),gs)
        and keeper.bReplicates == false and same(keeper.RootComponent,keeper.AttacherComponent),
        "Niagara manager ownership or root mismatch")
    gs.NiagaraKeeper = keeper
    assert(same(gs.NiagaraKeeper,keeper), "Niagara manager assignment failed")
end

local modules = {{"CORE presentation",corePresentation},{"CORE bridge",coreBridge},
    {"ENERGY",energy},{"ORBS",orbs},{"EFFECTS",effects}}
if readyAudio then modules[#modules+1]={"READY AUDIO",readyAudio} end
if hostEffects then modules[#modules+1]={"HOST NIAGARA",hostEffects} end
if presentation.characterEvents then modules[#modules+1]={"CHARACTER TELEPORT",presentation.characterEvents} end
if terrain then modules[#modules+1]={"TERRAIN",terrain} end
if splash then modules[#modules+1]={"SPLASH",splash} end
if drums then modules[#modules+1]={"DRUMS",drums} end
if maelstrom then modules[#modules+1]={"MAELSTROM",maelstrom} end
if clarion then modules[#modules+1]={"CLARION",clarion} end
function M.stop(reason)
    local previous = session
    session = nil
    local failures = {}
    for _, item in ipairs(modules) do
        local called, stopped, problem = pcall(item[2].stop,reason)
        if not called or stopped ~= true then failures[#failures+1] = item[1] .. ": " .. tostring(called and problem or stopped) end
    end
    local cleared, problem = admission.clear()
    if not cleared then failures[#failures+1] = tostring(problem) end
    if previous and #failures > 0 then previous.log("PRESENTATION cleanup: " .. table.concat(failures,"; ")) end
    return #failures == 0, table.concat(failures,"; ")
end
function M.requestRefresh()
    if session then session.refreshRequested=true session.refreshPasses=0 end
end
local function reportCall(s,label,fn,...)
    local called, ok, result = pcall(fn,...)
    if not called or not ok then
        local problem = tostring(called and result or ok)
        if s.errors[label] ~= problem then s.errors[label]=problem s.log("PRESENTATION " .. label .. " unavailable: " .. problem) end
        return false
    end
    s.errors[label]=nil
    return true,result
end
local function inspectLocalMesh(s,world,pc,trigger)
    local ok,result=reportCall(s,"main mesh",presentation.inspectMesh,world,pc,s.kind=="partyHost")
    if ok then
        local fields={}
        for key,value in pairs(result) do
            if type(value)=="string" or type(value)=="number" or type(value)=="boolean" then
                fields[#fields+1]=key.."="..tostring(value)
            end
        end
        table.sort(fields)
        s.log("PRESENTATION MESH trigger="..trigger.." "..table.concat(fields," "))
    end
end
local function inspectChangedMesh(s,world,pc)
    local pawn,skin=pc.Pawn,pc.PlayerState.ChosenSkinData
    local key=path(pawn).."|"..tostring(valid(pawn) and pawn:GetAddress() or 0)
        .."|"..path(skin).."|"..tostring(valid(skin) and skin:GetAddress() or 0)
    if s.meshDiagnosticKey==key then return end
    s.meshDiagnosticKey=key -- one observation attempt; F6 can retry explicitly
    inspectLocalMesh(s,world,pc,"changed")
end
local function activate(getContext,log,nativeHud)
    admission.configure(getContext,nativeHud)
    local world,pc,_,gs = getContext()
    local s = {world=world:GetAddress(), log=log, provider=getContext,nativeHud=nativeHud, errors={}, refreshRequested=true, refreshPasses=0}
    session=s
    local ok,problem = pcall(initializeKeeper,world,pc,gs)
    s.keeper=ok
    if not ok then s.log("PRESENTATION Niagara manager unavailable: " .. tostring(problem)) end
end
local function startAdapters(s)
    s.started=true -- each module owns one attempted start; never replay uncertain calls
    local getContext=s.provider
    if terrain then reportCall(s,"terrain",terrain.start) end
    if drums then reportCall(s,"drums",drums.start) end
    if presentation.characterEvents then reportCall(s,"character teleport",presentation.characterEvents.start,getContext,false) end
    if s.keeper then
        s.effects=reportCall(s,"effects",effects.start,getContext,{markers=true,localNiagara=true,
            onFailure=function(err) if session==s then s.log("PRESENTATION effects stopped: " .. tostring(err)) end end})
    end
    s.energy=reportCall(s,"energy",energy.start,getContext)
    if splash and s.effects then reportCall(s,"splash",splash.start) end
    if maelstrom then reportCall(s,"maelstrom",maelstrom.start) end
    if clarion then reportCall(s,"clarion",clarion.start) end
    if readyAudio then s.readyAudio=reportCall(s,"ready audio",readyAudio.start,getContext,s.nativeHud) end
    s.orbs=reportCall(s,"orbs",orbs.start,getContext)
    if s.effects then
        s.coreBridge=reportCall(s,"core bridge",coreBridge.start,getContext,function(address,name)
            return corePresentation.onCoreEnded(address,name)
        end)
        if s.coreBridge then s.corePresentation=reportCall(s,"core presentation",corePresentation.start,getContext) end
    end
    s.log("PRESENTATION solo adapters started effects=" .. tostring(s.effects) .. " energy=" .. tostring(s.energy)
        .. " orbs=" .. tostring(s.orbs) .. " core=" .. tostring(s.coreBridge))
end
local function observeCore(s,observer,current)
    if observer and observer.reactive and s.observedCore~=current then
        s.observedCore=current
        observer:coreChanged()
    end
end
function M.tick(getContext,log,nativeHud,observer)
    local starting=session==nil
    local world,pc,gm,gs=(starting and getContext or admission.current)()
    if not ready(pc) or gs.CurrentMatchPhase ~= 5 then return end
    if not session then activate(getContext,log,nativeHud) end
    local s=session
    assert(s.world==world:GetAddress() and (not starting or admission.validate(world,pc)), "Presentation epoch changed")
    local pawnKey=path(pc.Pawn) .. "|" .. path(pc.PlayerState.ChosenSkinData)
    if s.pawn ~= pawnKey then s.pawn=pawnKey s.refreshRequested=true s.refreshPasses=0 end
    if s.refreshRequested and s.refreshPasses < 10 then
        s.refreshPasses=s.refreshPasses+1
        if presentation.characterEvents then reportCall(s,"character teleport cleanup",presentation.characterEvents.refresh) end
        local ok,result=reportCall(s,"player",presentation.refresh,world,pc)
        if ok then
            inspectChangedMesh(s,world,pc)
            local starting=not s.started
            if not s.started then startAdapters(s) end
            -- Native owned visuals may spawn inside skin initialization, before
            -- this readiness edge or the first effects startup.
            s.log("PRESENTATION player=" .. tostring(result.pawnClass) .. " skin=" .. tostring(result.skin)
                .. " reactions=" .. tostring(result.reactions_populated) .. " buttons=" .. tostring(result.reactions_buttons)
                .. " skin_parts=" .. tostring(result.skinManagerPartsResolved) .. "/" .. tostring(result.skinManagerPartsDeclared)
                .. " skin_parts_visible=" .. tostring(result.skinManagerPartsVisible)
                .. " mesh_scale=" .. tostring(result.skinManagerMeshScale)
                .. " mesh_scale_error=" .. tostring(result.skinManagerMeshScaleError or "none"))
            reportCall(s,"pads",presentation.refreshCoreSpawns,world,pc)
            local bots,botsResult=reportCall(s,"bots",presentation.refreshBots,world,pc)
            if s.effects then reportCall(s,"owned visuals",effects.refreshOwnedVisuals) end
            if not starting then
                if s.energy then s.energy=reportCall(s,"energy widget",energy.refreshCurrentWidget)
                else s.energy=reportCall(s,"energy",energy.start,getContext) end
            end
            if readyAudio and not starting then
                if s.readyAudio then s.readyAudio=reportCall(s,"ready audio widget",readyAudio.refresh)
                else s.readyAudio=reportCall(s,"ready audio",readyAudio.start,getContext,nativeHud) end
            end
            s.refreshRequested=not bots or (botsResult.pendingCount or 0)>0 or not s.energy
                or (readyAudio~=nil and not s.readyAudio)
        end
    end
    local current=path(gs.CurrentRock)
    observeCore(s,observer,current)
    local coreKey=current .. "|" .. path(gm.CurrentRock)
    if s.core ~= coreKey then s.core=coreKey s.corePasses=0 end
    if (s.corePasses or 0) < 10 then
        s.corePasses=(s.corePasses or 0)+1
        if s.coreBridge then reportCall(s,"core refresh",coreBridge.refreshCurrentCore) end
        if s.corePresentation then reportCall(s,"core display",corePresentation.refreshCurrentCore) end
        local a,b=coreBridge.status(),corePresentation.status()
        if not a.waitingForTrail and not b.waitingForComponents then s.corePasses=10 end
    end
end
function M.tickHost(getContext,log,nativeHud,observer)
    local starting=session==nil
    local world,pc,_,gs=(starting and getContext or admission.currentHost)()
    if not ready(pc) or gs.CurrentMatchPhase~=5 then return end
    assert(hostEffects,"Multiplayer host presentation module is unavailable")
    if not session then
        admission.configureHost(getContext,nativeHud)
        local s={kind="partyHost",world=world:GetAddress(),log=log,provider=getContext,
            errors={},refreshRequested=true,refreshPasses=0}
        session=s
        if terrain then reportCall(s,"terrain",terrain.start) end
        if drums then reportCall(s,"drums",drums.start) end
        if presentation.characterEvents then reportCall(s,"character teleport",presentation.characterEvents.start,getContext,true) end
        local ok,problem=pcall(initializeKeeper,world,pc,gs)
        s.keeper=ok
        if not ok then log("PRESENTATION host Niagara manager unavailable: " .. tostring(problem)) end
        -- Energy filters only this local player's observed UI listeners.
        -- Never start the solo orb, Core bridge, marker or multicast replacement.
        if ok then
            s.effects=reportCall(s,"host following effects",effects.start,getContext,
                {markers=false,localNiagara=false,preserveReplicationHost=true,
                    onFailure=function(err) if session==s then log("PRESENTATION host effects stopped: " .. tostring(err)) end end})
            s.nativeFx=reportCall(s,"host local effects",hostEffects.start,getContext,effects.sharedMarkerHelper)
            if splash and s.effects then reportCall(s,"splash",splash.start) end
            if maelstrom then reportCall(s,"maelstrom",maelstrom.start) end
            if clarion then reportCall(s,"clarion",clarion.start) end
        end
        log("PRESENTATION host adapters started following=" .. tostring(s.effects)
            .. " niagara=" .. tostring(s.nativeFx) .. " original_replication=true")
    end
    local s=session
    assert(s.kind=="partyHost" and s.world==world:GetAddress() and (not starting or admission.validateHost(world,pc)),
        "Host cosmetic presentation epoch changed")
    if observer and observer.reactive then observeCore(s,observer,path(gs.CurrentRock))end
    local roster={}
    for i=1,gs.PlayerArray:GetArrayNum() do
        local ps=unwrap(gs.PlayerArray[i])
        if valid(ps) and not ps:IsABot() then
            roster[#roster+1]=path(ps).."|"..path(ps:GetPawn()).."|"..path(ps.ChosenSkinData).."|"..tostring(ps.AssignedTeam)
        end
    end
    table.sort(roster)
    local key=table.concat(roster,";")
    if s.roster~=key then s.roster=key s.refreshRequested=true s.refreshPasses=0 end
    if s.refreshRequested and s.refreshPasses<10 then
        s.refreshPasses=s.refreshPasses+1
        if presentation.characterEvents then reportCall(s,"character teleport cleanup",presentation.characterEvents.refresh) end
        local ok,result=reportCall(s,"host players",presentation.refreshPartyHost,world,pc)
        if ok then
            local bots,botsResult=reportCall(s,"host bots",presentation.refreshBots,world,pc,true)
            if s.effects then reportCall(s,"host owned visuals",effects.refreshOwnedVisuals) end
            inspectChangedMesh(s,world,pc)
            if not s.energy then s.energy=reportCall(s,"host energy",energy.start,getContext)
            else s.energy=reportCall(s,"host energy widget",energy.refreshCurrentWidget) end
            if readyAudio then
                if not s.readyAudio then s.readyAudio=reportCall(s,"host ready audio",readyAudio.start,getContext,nativeHud)
                else s.readyAudio=reportCall(s,"host ready audio widget",readyAudio.refresh) end
            end
            s.refreshRequested=(result.pendingCount or 0)>0 or not bots or (botsResult.pendingCount or 0)>0 or not s.energy
                or (readyAudio~=nil and not s.readyAudio)
            log("PRESENTATION host players refreshed humans=" .. tostring(result.humanCount)
                .. " remote_nameplates=" .. tostring(result.remoteNameplates)
                .. " reactions=" .. tostring(result.reactions_populated) .. " buttons=" .. tostring(result.reactions_buttons)
                .. " remote=" .. tostring(result.remoteDetails))
        end
    end
end
function M.tickGuest(getContext,log,nativeHud)
    local starting=session==nil
    local world,pc,_,gs=(starting and getContext or admission.currentGuest)()
    local ps,pawn=pc.PlayerState,pc.Pawn
    if not valid(ps) or not valid(pawn) or not ps:IsLocalPlayer() or ps:HasAuthority()
        or not pawn:IsFullyInitialized() or pawn:IsDead() or not pawn:IsLocallyControlled()
        or not same(pawn.PlayerState,ps) or not same(ps:GetPawn(),pawn) or gs.CurrentMatchPhase~=5 then return end
    if not session then
        admission.configureGuest(getContext,nativeHud)
        session={kind="guestReactions",world=world:GetAddress(),log=log,provider=getContext,
            errors={},refreshRequested=true,refreshPasses=0}
    end
    local s=session
    assert(s.kind=="guestReactions" and s.world==world:GetAddress() and (not starting or admission.validateGuest(world,pc)),
        "Guest reaction presentation epoch changed")
    local key=path(ps).."|"..path(pawn).."|"..path(ps.ChosenCharacterData).."|"..tostring(ps.EquippedReactions:GetArrayNum())
    if s.pawn~=key then s.pawn=key s.refreshRequested=true s.refreshPasses=0 end
    if s.refreshRequested and s.refreshPasses<10 then
        s.refreshPasses=s.refreshPasses+1
        local ok,result=reportCall(s,"guest reactions",presentation.refreshPartyGuestReactions,world,pc)
        if ok then
            if not s.energy then s.energy=reportCall(s,"guest energy",energy.start,getContext)
            else s.energy=reportCall(s,"guest energy widget",energy.refreshCurrentWidget) end
            if readyAudio then
                if not s.readyAudio then s.readyAudio=reportCall(s,"guest ready audio",readyAudio.start,getContext,nativeHud)
                else s.readyAudio=reportCall(s,"guest ready audio widget",readyAudio.refresh) end
            end
            s.refreshRequested=not s.energy or (readyAudio~=nil and not s.readyAudio)
            log("PRESENTATION guest reactions refreshed populated=" .. tostring(result.populated or result.reactions_populated)
                .. " buttons=" .. tostring(result.buttons or result.reactions_buttons))
        end
    end
end
function M.snapshot(log)
    log("PRESENTATION active=" .. tostring(session~=nil) .. " mode=" .. tostring(session and session.kind or "solo"))
    local s=session
    if s and s.kind~="guestReactions" then
        local ok,problem=pcall(function()
            local world,pc=s.provider()
            assert(session==s and valid(world) and s.world==world:GetAddress(), "Mesh snapshot epoch changed")
            inspectLocalMesh(s,world,pc,"F6")
        end)
        if not ok then log("PRESENTATION main mesh unavailable: "..tostring(problem)) end
    end
    for _,item in ipairs(modules) do
        local ok,result=pcall(item[2].status)
        if ok and type(result)=="table" then
            local fields={}
            for key,value in pairs(result) do
                if type(value)=="string" or type(value)=="number" or type(value)=="boolean" then fields[#fields+1]=key .. "=" .. tostring(value) end
            end
            table.sort(fields)
            log("PRESENTATION " .. item[1] .. " " .. table.concat(fields," "))
        end
    end
end
return M
