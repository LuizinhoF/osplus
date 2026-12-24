-- Local rendering supplement for an explicitly admitted Practice listen host.
-- The original gameplay call, arguments and multicast remain untouched. Only
-- enum1 requests owned by this host's local PlayerState get one local-only call.
-- Native multicast already renders remote owners locally; those are not replayed.
--
-- Shipping WithId dispatch 0x141F68733-7FA sends authority enum1/2 to multicast.
-- Its implementation 0x141F68BB7-BD4 skips enum1 + IsLocalPlayer. Template route
-- 0x141F68F07-F24 has the same suppression. LocalOnly selects the native local
-- renderer and emits no RPC. Signatures: PMGameplayStatics.h:122/125.
-- Hit indicators follow the same owner suppression. Their material parameter
-- maps are staged in a typed BP transaction; owning TMaps never cross a Lua call.
--
-- No Niagara components, UObjects, hook parameters or replication modes persist.
-- Managed following projectiles remain in local_practice_effects, explicitly
-- started with preserveReplicationHost=true and both enum rewrites disabled.
local H = require("UEHelpers")
local adapterContext = require("practice_adapter_context")
local M = {}
local LIBRARY = "/Script/Prometheus.Default__PMGameplayStatics"
local ROUTES = {
    withId="/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystemWithId",
    template="/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystem",
    marker="/Script/Prometheus.PMGameplayStatics:SpawnHitIndicator",
}
local session, epoch, busy = nil, 0, false
local attempted, installed = false, false
local markerAttempted,markerInstalled=false,false

local function valid(o) return o ~= nil and o:IsValid() end
local function kind(o) return valid(o) and o:GetClass():GetFName():ToString() or "none" end
local function identity(o) return valid(o) and o:GetFullName() or "none" end
local function unwrap(v)
    if type(v) ~= "userdata" then return v end
    local ok, result = pcall(function() return v:get() end)
    return ok and result or v
end
local function log(message) print("[PartyPracticeHostEffects] " .. message .. "\n") end
local function nativeValidity()
    local library = H.GetKismetSystemLibrary()
    local fn = StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")
    assert(valid(library) and valid(fn) and kind(fn)=="Function", "Native effects validity unavailable")
    return function(o) return valid(o) and fn(library,o)==true end
end
local function current(s)
    local w,pc,gm,gs = s.getContext()
    local engineValid = nativeValidity()
    assert(engineValid(w) and engineValid(pc) and engineValid(gm) and engineValid(gs)
        and adapterContext.validateHost(w,pc)==true, "Host effects admission changed")
    assert(w:GetAddress()==s.world and identity(w)==s.worldName
        and pc:GetAddress()==s.pc and identity(pc)==s.pcName
        and engineValid(w.NetDriver) and w.NetDriver:GetAddress()==s.driver
        and identity(w.NetDriver)==s.driverName and not engineValid(w.NetDriver.ServerConnection),
        "Host effects world/controller/driver changed")
    assert(pc:HasAuthority() and pc:IsLocalController() and pc:IsInPracticeGameMode()
        and kind(pc)=="PlayerController_Practice_C" and gm:HasAuthority() and gs:HasAuthority()
        and kind(gm)=="GameMode_Practice_C" and kind(gs)=="GameState_Tutorial_C"
        and gs.CurrentMatchPhase==5, "Host effects require local authoritative InGame Practice")
    local gameplay = H.GetGameplayStatics()
    local actualPC,actualGM,actualGS = gameplay:GetPlayerController(w,0),gameplay:GetGameMode(w),gameplay:GetGameState(w)
    assert(engineValid(actualPC) and actualPC:GetAddress()==s.pc
        and engineValid(actualGM) and actualGM:GetAddress()==gm:GetAddress()
        and engineValid(actualGS) and actualGS:GetAddress()==gs:GetAddress(), "Host effects provider returned foreign actors")
    local keeper = gs.NiagaraKeeper
    assert(engineValid(keeper) and kind(keeper)=="PMNiagaraKeeper"
        and engineValid(keeper:GetOwner()) and keeper:GetOwner():GetAddress()==gs:GetAddress()
        and engineValid(keeper:GetWorld()) and keeper:GetWorld():GetAddress()==w:GetAddress(),
        "Host-local Niagara keeper is not ready")
    return w,pc,engineValid
end
local function number(v)
    v=unwrap(v)
    assert(type(v)=="number" and v==v and math.abs(v)<math.huge, "Non-finite host effect argument")
    return v
end
local function vector(v)
    v=unwrap(v)
    return {X=number(v.X),Y=number(v.Y),Z=number(v.Z)}
end
local function rotation(v)
    v=unwrap(v)
    return {Pitch=number(v.Pitch),Yaw=number(v.Yaw),Roll=number(v.Roll)}
end
local function boolean(v)
    v=unwrap(v)
    assert(type(v)=="boolean", "Non-boolean host effect argument")
    return v
end
local function replay(route,ownerValue,replication,render)
    local s=session
    if not s or not s.active or s.disabled[route] then return end
    if busy then s.busySkips=s.busySkips+1 return end
    busy=true
    local ok,err=pcall(function()
        if unwrap(replication)~=1 then s.modeSkips=s.modeSkips+1 return end
        local w,pc,engineValid=current(s)
        local ps,owner=pc.PlayerState,unwrap(ownerValue)
        if not engineValid(ps) or not engineValid(owner) or ps:GetAddress()~=owner:GetAddress() then
            s.ownerSkips=s.ownerSkips+1 return
        end
        assert(ps:HasAuthority() and ps:IsLocalPlayer() and not ps:IsABot()
            and engineValid(ps:GetOwner()) and ps:GetOwner():GetAddress()==pc:GetAddress()
            and engineValid(ps:GetWorld()) and ps:GetWorld():GetAddress()==w:GetAddress(),
            "Host effect PlayerState ownership changed")
        local library,fn=StaticFindObject(LIBRARY),StaticFindObject(ROUTES[route])
        assert(engineValid(library) and valid(fn) and kind(fn)=="Function", "Native local effect entrypoint unavailable")
        render(fn,library,ps,engineValid)
        assert(unwrap(replication)==1, "Original effect replication argument changed")
        s.calls[route]=s.calls[route]+1
    end)
    busy=false
    if not ok then
        -- Stop only this supplemental route. The original native call continues,
        -- including replication to guests, even if the local repair failed.
        s.disabled[route],s.lastError=true,tostring(err)
        s.errors=s.errors+1
        log("disabled="..route.." reason="..s.lastError)
    end
end
local function withIdPre(_,systemId,owner,location,angle,scale,lifetime,attach,teamColors,autoDestroy,autoActivate,preCull,replication)
    replay("withId",owner,replication,function(fn,library,ps)
        local id=unwrap(systemId)
        id=type(id)=="string" and id or id:ToString()
        assert(#id>0 and #id<=1023, "Native Niagara ID unavailable")
        fn(library,H.FindOrAddFName(id),ps,vector(location),rotation(angle),vector(scale),number(lifetime),
            boolean(attach),boolean(teamColors),boolean(autoDestroy),boolean(autoActivate),boolean(preCull),0)
    end)
end
local function templatePre(_,template,owner,location,angle,scale,attach,teamColors,autoDestroy,autoActivate,preCull,replication)
    replay("template",owner,replication,function(fn,library,ps,engineValid)
        local asset=unwrap(template)
        assert(engineValid(asset) and kind(asset)=="NiagaraSystem", "Native Niagara template unavailable")
        fn(library,asset,ps,vector(location),rotation(angle),vector(scale),
            boolean(attach),boolean(teamColors),boolean(autoDestroy),boolean(autoActivate),boolean(preCull),0)
    end)
end
local function color(value)
    value=unwrap(value)
    return {R=number(value.R),G=number(value.G),B=number(value.B),A=number(value.A)}
end
local function nullable(value,engineValid)
    value=unwrap(value)
    -- UE4SS represents native nullptr as an invalid UObject wrapper.
    return engineValid(value) and value or nil
end
local function materialRows(info,engineValid)
    local rows={}
    for _,spec in ipairs({{"ColorParameters","Color",color},{"ScalarParameters","Scalar",number},
        {"VectorParameters","Vector",vector},{"TextureParameters","Texture",function(v)return nullable(v,engineValid)end}}) do
        local source=info[spec[1]]
        local count=#source
        assert(count>=0 and count<=64,"Unexpected hit-indicator material map size")
        local entries,keys={},{}
        source:ForEach(function(k,v)
            k=unwrap(k)
            local name=type(k)=="string" and k or k:ToString()
            assert(type(name)=="string" and #name<=1023 and not keys[name],"Invalid material parameter key")
            keys[name]=true
            entries[#entries+1]={name=name,value=spec[3](v)}
            assert(#entries<=count,"Hit-indicator material changed during capture")
        end)
        assert(#entries==count,"Incomplete hit-indicator material capture")
        rows[#rows+1]={kind=spec[2],entries=entries}
    end
    return rows
end
local function abortMarker(s)
    local transaction=s.markerTransaction
    s.markerTransaction=nil
    if not transaction then return end
    local engineValid=nativeValidity()
    local helper=StaticFindObject(transaction.path)
    local viewport=H.GetGameViewportClient()
    if not engineValid(helper) or helper:GetAddress()~=transaction.address
        or identity(helper)~=transaction.name or not engineValid(viewport)
        or not engineValid(viewport:GetWorld()) or viewport:GetWorld():GetAddress()~=s.world
        or not engineValid(helper:GetWorld()) or helper:GetWorld():GetAddress()~=s.world then return end
    helper:OSPlus_SharedMarkerAbort(transaction.serial)
end
local function markerPre(_,location,angle,shape,size,lifetime,indicatorType,material,owner,replication,mesh,attach,keep)
    replay("marker",owner,replication,function(_,_,ps,engineValid)
        local s=session
        if not s.markerProvider then return end
        -- Copy only small PODs and object references. Never pass or retain the
        -- owning FMaterialOverrideInfo/TMaps through UE4SS's argument buffer.
        local info=unwrap(material)
        local rows=materialRows(info,engineValid)
        local sourceMaterial,sourceMesh=nullable(info.Material,engineValid),nullable(mesh,engineValid)
        local point,rotationValue,sizeValue=vector(location),rotation(angle),vector(size)
        local shapeValue,typeValue,lifetimeValue=number(shape),number(indicatorType),number(lifetime)
        local attachValue,keepValue=boolean(attach),boolean(keep)
        local helper=s.markerProvider()
        assert(engineValid(helper),"Typed hit-indicator helper unavailable")
        local function stillCurrent()
            assert(session==s and s.active,"Hit-indicator transaction cancelled")
            current(s)
            local currentHelper=s.markerProvider()
            assert(engineValid(currentHelper) and currentHelper:GetAddress()==helper:GetAddress()
                and identity(currentHelper)==identity(helper),"Hit-indicator helper changed")
        end
        stillCurrent()
        local ok,err=pcall(function()
            helper:OSPlus_SharedMarkerBegin(ps)
            local serial=number(helper.SharedMarkerSerial)
            assert(serial>0 and serial==math.floor(serial) and helper.SharedMarkerSucceeded==true,
                "Hit-indicator transaction did not begin")
            s.markerTransaction={serial=serial,address=helper:GetAddress(),name=identity(helper),
                path=identity(helper):match("^[^ ]+ (.+)$")}
            for _,row in ipairs(rows) do
                for _,entry in ipairs(row.entries) do
                    stillCurrent()
                    helper["OSPlus_SharedMarkerAdd"..row.kind](helper,serial,H.FindOrAddFName(entry.name),entry.value)
                    assert(helper.SharedMarkerSucceeded==true,"Hit-indicator material parameter rejected")
                end
            end
            stillCurrent()
            local before=number(helper.SharedMarkerReturns)
            helper:OSPlus_SharedMarkerCommit(serial,point,rotationValue,shapeValue,sizeValue,lifetimeValue,typeValue,
                sourceMaterial,ps,sourceMesh,attachValue,keepValue)
            assert(helper.SharedMarkerSucceeded==true and number(helper.SharedMarkerReturns)==before+1,
                "Hit-indicator local dispatch failed")
        end)
        -- Commit clears its own maps before rendering; Abort also covers every
        -- failed/partially-filled transaction and reentrant session stop.
        local cleaned,cleanupError=pcall(abortMarker,s)
        if not ok then error(err) end
        assert(cleaned,cleanupError)
    end)
end
local function ensureHooks()
    if not attempted then
        attempted=true -- Partial hook registration is never replayed.
        assert(kind(StaticFindObject(ROUTES.withId))=="Function" and kind(StaticFindObject(ROUTES.template))=="Function",
            "Native Niagara routes unavailable")
        RegisterHook(ROUTES.withId,withIdPre)
        RegisterHook(ROUTES.template,templatePre)
        installed=true
    end
    assert(installed,"Host effect hooks did not install; restart before retry")
end
function M.start(getContext,markerProvider)
    if busy then return false,"Cannot start host effects during a callback" end
    if session and session.active then return false,"Host effects already active" end
    local ok,err=pcall(function()
        assert(type(getContext)=="function" and type(adapterContext.validateHost)=="function", "Explicit host admission required")
        local w,pc=getContext()
        assert(valid(w) and valid(pc) and valid(w.NetDriver), "No host effect world/controller/driver")
        epoch=epoch+1
        session={epoch=epoch,active=false,getContext=getContext,world=w:GetAddress(),worldName=identity(w),
            pc=pc:GetAddress(),pcName=identity(pc),driver=w.NetDriver:GetAddress(),driverName=identity(w.NetDriver),
            disabled={},calls={withId=0,template=0},modeSkips=0,ownerSkips=0,busySkips=0,errors=0}
        current(session)
        ensureHooks()
        session.calls.marker=0
        if type(markerProvider)=="function" and valid(markerProvider()) then
            session.markerProvider=markerProvider
            if not markerAttempted then
                markerAttempted=true
                assert(kind(StaticFindObject(ROUTES.marker))=="Function","Native marker route unavailable")
                RegisterHook(ROUTES.marker,markerPre)
                markerInstalled=true
            end
            assert(markerInstalled,"Host marker hook did not install; restart before retry")
        end
        session.disabled.marker=session.markerProvider==nil
        session.active=true
    end)
    if not ok then M.stop("startup failed") return false,tostring(err) end
    log("active epoch="..epoch.." original_replication_preserved=true")
    return true
end
function M.stop(reason)
    if session then
        session.active,session.getContext=false,nil
        local ok,err=pcall(abortMarker,session)
        if not ok then session.lastError=tostring(err) session.errors=session.errors+1 end
        log("stopped reason="..tostring(reason or "requested"))
    end
    -- Native renderer/keeper owns every emitted effect and its original lifetime.
    return true
end
function M.status()
    local s=session
    return {active=s~=nil and s.active==true,epoch=s and s.epoch or 0,
        withIdCalls=s and s.calls.withId or 0,templateCalls=s and s.calls.template or 0,
        markerCalls=s and s.calls.marker or 0,markerHookReady=markerInstalled,
        markerDisabled=s~=nil and s.disabled.marker==true,
        modeSkips=s and s.modeSkips or 0,ownerSkips=s and s.ownerSkips or 0,
        busySkips=s and s.busySkips or 0,errors=s and s.errors or 0,
        withIdDisabled=s~=nil and s.disabled.withId==true,templateDisabled=s~=nil and s.disabled.template==true,
        lastError=s and s.lastError or nil}
end
return M
