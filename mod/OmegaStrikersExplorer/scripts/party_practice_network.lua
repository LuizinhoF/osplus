-- Practice configuration transport. Native actor ownership authenticates RPCs.
-- BP owns a single pending request and replicated replies/travel announcements.
-- Lua owns validation, sequencing, per-player execution and the travel barrier.
-- Only scalar identities survive callbacks; no gameplay data uses file IPC.
local H = require("UEHelpers")
local M, provider = {}, nil
local CLASS = "/Game/Mods/OSPlusDebugPartyPracticeBridge/BP_PracticeControls.BP_PracticeControls_C"
local NAME = "BP_PracticeControls_C"
local session, localRequest, localSequence, travel = nil, nil, 0, nil
local actorGeneration, actorObserver = 0, false
local retainedClass
local function valid(v) return provider.valid(v) end
local function same(a,b) return valid(a) and valid(b) and a:GetAddress()==b:GetAddress() end
local function stringValue(v) return type(v)=="string" and v or v:ToString() end
local function identity(v) return valid(v) and v:GetFullName() or "none" end
local function objectPath(v) return identity(v):match("^[^ ]+ (.+)$") end
local function unwrap(v)
    if type(v)~="userdata" then return v end
    local ok,result=pcall(function() return v:get() end)
    return ok and result or v
end
local function reset()
    session,localRequest,travel=nil,nil,nil
    localSequence=0
end
local function failSession(reason)
    if session then session.failed=reason session.localReady=false end
    localRequest,travel=nil,nil
    error(reason)
end
local function live(actor,world)
    return valid(actor) and same(actor:GetWorld(),world) and not actor:IsActorBeingDestroyed()
end
local function current() return provider.context() end
local function retentionContext(ctx)
    local now=current()
    local viewport=H.GetGameViewportClient()
    local instance=valid(viewport) and viewport.GameInstance or nil
    assert(now and same(now.world,ctx.world) and same(now.pc,ctx.pc) and same(now.driver,ctx.driver)
        and now.revision==ctx.revision and now.role==ctx.role and same(ctx.world.NetDriver,ctx.driver)
        and valid(viewport) and same(viewport:GetWorld(),ctx.world) and same(ctx.pc:GetWorld(),ctx.world)
        and ctx.pc:IsLocalController() and valid(instance) and same(instance:GetWorld(),ctx.world),
        "Practice control retention context changed")
    if retainedClass then
        assert(instance:GetAddress()==retainedClass.instance and identity(instance)==retainedClass.instanceName,
            "Practice control game instance changed")
    end
    return instance
end
local function loadControlClass(ctx)
    local instance=retentionContext(ctx)
    local cls=provider.loadAsset(CLASS)
    assert(valid(cls) and cls:IsAnyClass() and objectPath(cls)==CLASS,"Practice control class unavailable")
    assert(same(retentionContext(ctx),instance),"Practice control game instance changed while loading")
    if retainedClass then
        assert(cls:GetAddress()==retainedClass.class,"Retained Practice control class changed")
        return cls
    end
    -- Native RegisterReferencedObject is AddUnique on this reflected GI ledger.
    -- Retain the exact UClass before discovery/property access so its FProperties
    -- outlive UE4SS lookups across world teardown. Stop only clears session state.
    local references=instance.ReferencedObjects
    local count=references:GetArrayNum()
    assert(type(count)=="number" and count%1==0 and count>=0 and count<4096,
        "Practice control reference ledger is unavailable")
    local found=false
    for i=1,count do if same(unwrap(references[i]),cls) then found=true;break end end
    assert(same(retentionContext(ctx),instance),"Practice control game instance changed before retention")
    if not found then
        references[count+1]=cls
        assert(references:GetArrayNum()==count+1 and same(unwrap(references[count+1]),cls),
            "Practice control class retention did not apply")
    end
    assert(same(retentionContext(ctx),instance),"Practice control game instance changed during retention")
    retainedClass={instance=instance:GetAddress(),instanceName=identity(instance),class=cls:GetAddress()}
    provider.log("CONTROL class retained for game instance")
    return cls
end
local function matchesContext(ctx)
    return session and ctx and valid(ctx.world) and valid(ctx.pc) and valid(ctx.driver)
        and same(ctx.world.NetDriver,ctx.driver) and ctx.world:GetAddress()==session.world
        and identity(ctx.world)==session.worldName and ctx.pc:GetAddress()==session.pc
        and identity(ctx.pc)==session.pcName and ctx.driver:GetAddress()==session.driver
        and identity(ctx.driver)==session.driverName and ctx.revision==session.revision and ctx.role==session.role
end
local function established()
    local ctx=current()
    if not matchesContext(ctx) then reset() error("Practice control context changed") end
    assert(not session.failed,session.failed)
    return ctx
end
local function discoverActors(ctx)
    local generation=actorGeneration
    local channels={}
    for _,actor in ipairs(FindAllOf(NAME) or {}) do
        if live(actor,ctx.world) and objectPath(actor:GetClass())==CLASS then
            local owner=actor:GetOwner()
            if valid(owner) then
                local key=owner:GetAddress()
                if channels[key] then channels[key].duplicate=true
                else channels[key]={path=objectPath(actor),name=identity(actor),address=actor:GetAddress(),
                    ownerName=identity(owner)} end
            end
        end
    end
    session.channels,session.actorGeneration,session.waitingChannel=channels,generation,false
end
local function actorFor(ctx,pc,fresh)
    if fresh or not session.channels or session.actorGeneration~=actorGeneration then discoverActors(ctx) end
    local key=pc:GetAddress()
    local function resolve()
        local receipt=session.channels[key]
        if not receipt then return end
        assert(not receipt.duplicate,"Duplicate owned Practice control channel")
        local actor=StaticFindObject(receipt.path)
        if live(actor,ctx.world) and actor:GetAddress()==receipt.address and identity(actor)==receipt.name
            and objectPath(actor:GetClass())==CLASS and same(actor:GetOwner(),pc)
            and identity(pc)==receipt.ownerName then return actor end
    end
    local actor=resolve()
    if not actor and session.channels[key] then
        -- A deleted/replaced/reowned channel invalidates discovery immediately.
        -- Its old protocol receipt below still rejects replacement or epoch drift.
        discoverActors(ctx)
        actor=resolve()
    end
    if not actor then session.waitingChannel=true end
    return actor
end
local function localActor(ctx)
    local actor=actorFor(ctx,ctx.pc)
    local prior=session.localActor
    if prior then
        if not actor or actor:GetAddress()~=prior.address or identity(actor)~=prior.name
            or stringValue(actor.Epoch)~=prior.epoch or actor:HasAuthority()~=(ctx.role=="host") then
            failSession("Owned Practice control channel changed")
        end
    elseif actor and stringValue(actor.Epoch)~="" then
        assert(actor:HasAuthority()==(ctx.role=="host"),"Practice control channel authority mismatch")
        session.localActor={address=actor:GetAddress(),name=identity(actor),epoch=stringValue(actor.Epoch)}
    end
    return actor
end
local function controllers(ctx)
    local result,seen,states,owners,keys={},{},{},{},{}
    local function add(pc,connection)
        if live(pc,ctx.world) and stringValue(pc:GetClass():GetFName())=="PlayerController_Practice_C"
            and valid(pc.PlayerState) and not pc.PlayerState:IsABot() then
            -- ClientConnections is the native current roster. A connection may
            -- exist before its owning controller has finished the handoff.
            if connection and (pc:IsLocalController() or not same(pc.NetConnection,connection)
                or not same(pc.Player,connection)) then return end
            assert(pc:HasAuthority() and same(pc.PlayerState:GetOwner(),pc) and valid(pc.Player),
                "Practice control owner is not an authoritative player")
            local key=pc.Player:GetAddress()
            local controllerKey,stateKey=pc:GetAddress(),pc.PlayerState:GetAddress()
            assert(not seen[key] and not owners[controllerKey] and not states[stateKey],
                "Duplicate Practice connection owner")
            seen[key],owners[controllerKey],states[stateKey]=true,true,true
            result[#result+1]=pc
            keys[#keys+1]=identity(pc)..":"..controllerKey..":"..identity(pc.Player)..":"..key
                ..":"..identity(pc.PlayerState)..":"..stateKey
        end
    end
    assert(ctx.pc:IsLocalController(),"Practice host controller is not local")
    add(ctx.pc)
    local connections=ctx.driver.ClientConnections
    local count=connections:GetArrayNum()
    assert(count<=ctx.members-1,"Unexpected native Practice client connection count")
    for i=1,count do
        local connection=unwrap(connections[i])
        if valid(connection) then
            assert(same(connection.Driver,ctx.driver),"Practice connection driver changed")
            add(connection.OwningActor,connection)
        end
    end
    assert(#result<=ctx.members,"Unexpected players in Practice control roster")
    local rosterKey=tostring(ctx.members).."|"..table.concat(keys,"|")
    if session.rosterKey~=rosterKey then
        session.rosterKey,session.actorGeneration=rosterKey,nil
    end
    return result
end
local function ensureSession(ctx)
    if matchesContext(ctx) then return end
    assert(valid(ctx.world) and valid(ctx.pc) and valid(ctx.driver) and same(ctx.world.NetDriver,ctx.driver),
        "Practice control context has no current driver")
    reset()
    -- Both roles retain the RPC class before actor discovery/NetGUID resolution.
    -- Only scalar identity survives in Lua; the GI owns its native GC reference.
    loadControlClass(ctx)
    session={world=ctx.world:GetAddress(),worldName=identity(ctx.world),pc=ctx.pc:GetAddress(),pcName=identity(ctx.pc),
        driver=ctx.driver:GetAddress(),driverName=identity(ctx.driver),revision=ctx.revision,role=ctx.role,
        players={},localReady=false}
    -- Travel intent belongs to the old world; the coordinator retains its
    -- destination receipt. New actors get new epochs after seamless travel.
    travel=nil
end
local function send(ctx,actor,kind,id,enabled)
    assert(not localRequest,"A Practice request is already in flight")
    assert(same(actorFor(ctx,ctx.pc,true),actor),"Owned Practice control channel changed before request")
    assert(actor:HasAuthority()==(ctx.role=="host"),"Practice control channel authority mismatch")
    local epoch=stringValue(actor.Epoch)
    assert(#epoch>0 and #epoch<=128,"Practice control epoch unavailable")
    localSequence=localSequence+1
    localRequest={sequence=localSequence,epoch=epoch,kind=kind,deadline=os.time()+20}
    actor:OSPlus_ServerRequest(epoch,localSequence,kind,id or "",enabled==true)
    provider.log("CONTROL request kind="..kind.." sequence="..localSequence)
end
local function reply(actor,sequence,code)
    actor.ReplyCode=code
    actor.ReplySequence=sequence
    actor:ForceNetUpdate()
end
local function process(ctx,pc,actor,record)
    if actor.RequestPending~=true then return end
    -- Discovery receipts save idle scans, never authorization. Every pending
    -- request rechecks the full owned-channel set, including late duplicates.
    assert(same(actorFor(ctx,pc,true),actor),"Owned Practice control channel changed before dispatch")
    local epoch=stringValue(actor.PendingEpoch)
    local seq,kind=actor.PendingSequence,actor.PendingKind
    local id,enabled=stringValue(actor.PendingId),actor.PendingEnabled
    actor.RequestPending=false -- consume before native callbacks can reenter
    if epoch~=record.epoch or type(seq)~="number" or seq%1~=0 or seq<=record.sequence
        or seq>2147483646 or #id>96 or type(enabled)~="boolean" then
        provider.log("CONTROL rejected stale or malformed request") return
    end
    record.sequence=seq
    local ok,err=pcall(function()
        if kind==100 then
            assert(id=="protocol-2","Practice control protocol differs; both players need the same update")
            record.ready=true
        elseif kind==90 then
            assert(record.ready and travel and tonumber(id)==travel.serial and travel.world==session.world,
                "Unexpected Practice travel acknowledgment")
            record.covered=travel.serial
        else
            assert(record.ready and not travel and ctx.stage=="active",
                "Practice configuration is unavailable during travel")
            assert(kind==2 or kind==3 or kind==5 or kind==6 or kind==7 or kind==8,"Unsupported Practice request")
            provider.dispatch(pc,kind,id,enabled)
        end
    end)
    reply(actor,seq,ok and 1 or -1)
    provider.log("CONTROL reply kind="..tostring(kind).." sequence="..seq.." ok="..tostring(ok)
        .. (ok and "" or " reason="..tostring(err)))
end
function M.init(callbacks)
    assert(not provider,"Practice controls already initialized")
    provider=callbacks
    local ok,err=pcall(NotifyOnNewObject,CLASS,function()
        -- Construction can precede owner/epoch setup. Only mark scalar work;
        -- discovery and all engine access stay on the existing session pump.
        actorGeneration=actorGeneration+1
    end)
    actorObserver=ok
    if not ok then provider.log("CONTROL actor notifications unavailable; discovery keeps its existing fallback: "..tostring(err)) end
end
function M.stop()
    reset() -- World-owned actors retire with native map/controller teardown.
end
function M.tick()
    local ctx=current()
    if not ctx then reset() return end
    ensureSession(ctx)
    assert(not session.failed,session.failed)
    -- Missing replicated actors retain the coordinator's bounded entry wait.
    -- Readiness calls in the same pump reuse that pass instead of rescanning.
    if not actorObserver or session.waitingChannel then session.actorGeneration=nil end
    if ctx.role=="host" then
        local roster=controllers(ctx)
        for _,pc in ipairs(roster) do
            local key=pc.Player:GetAddress()
            local actor=actorFor(ctx,pc)
            local record=session.players[key]
            if not actor then
                if record then failSession("Owned Practice control channel disappeared") end
                actor=ctx.world:SpawnActor(loadControlClass(ctx),{X=0,Y=0,Z=0},{Pitch=0,Yaw=0,Roll=0})
                assert(live(actor,ctx.world),"Practice control actor did not spawn")
                actor:SetOwner(pc)
                local epoch=tostring(ctx.revision)..":"..tostring(session.world)..":"..tostring(key)
                actor.Epoch=epoch
                actor:ForceNetUpdate()
                session.actorGeneration=nil -- also covers an unavailable construction observer
                record={epoch=epoch,sequence=0,actor=actor:GetAddress(),ready=false}
                session.players[key]=record
                provider.log("CONTROL channel created local="..tostring(same(pc,ctx.pc)))
            end
            assert(record and record.actor==actor:GetAddress() and actor:HasAuthority()
                and stringValue(actor.Epoch)==record.epoch,"Practice control actor identity changed")
            process(ctx,pc,actor,record)
        end
    end
    local actor=localActor(ctx)
    if not actor or stringValue(actor.Epoch)=="" then return end
    if localRequest then
        assert(stringValue(actor.Epoch)==localRequest.epoch,"Practice control epoch changed mid-request")
        if actor.ReplySequence==localRequest.sequence then
            local request=localRequest localRequest=nil
            if actor.ReplyCode==1 then
                if request.kind==100 then session.localReady=true end
            else
                provider.log("CONTROL local request rejected kind="..request.kind)
                if request.kind==100 then failSession("Practice control protocol handshake was rejected") end
                if provider.rejected then provider.rejected(request.kind) end
            end
        elseif os.time()>=localRequest.deadline then
            failSession("Practice host did not acknowledge the request")
        end
    end
    -- The host also exercises its native Server RPC graph once. A loaded actor
    -- alone does not establish that its cooked mailbox graph is operational.
    if not session.localReady and not localRequest then
        send(ctx,actor,100,"protocol-2",false)
        return
    end
    local serial,stage=actor.TravelSerial,actor.TravelStage
    if ctx.role=="guest" and stage==1 and serial>0 then
        local map=stringValue(actor.TravelMap)
        if not travel then
            travel={world=session.world,serial=serial,map=map,acknowledged=false}
            provider.prepareTravel(map,serial)
        end
        assert(travel.serial==serial and travel.map==map,"Practice travel changed before completion")
        if not travel.acknowledged and not localRequest and provider.coverReady() then
            travel.acknowledged=true
            send(ctx,actor,90,tostring(serial),false)
        end
    end
end
function M.ready()
    if not provider then return false end
    local ctx=current()
    if not matchesContext(ctx) then reset() return false end
    if session.failed then return false end
    local ok,actor=pcall(localActor,ctx)
    return ok and actor~=nil and session.localReady and not localRequest and not travel
end
function M.request(kind,id,enabled)
    local ctx=established()
    assert(ctx.role=="guest" and M.ready(),"Practice host is not ready for a request")
    send(ctx,assert(localActor(ctx),"Owned Practice channel unavailable"),kind,id,enabled)
end
function M.beginTravel(map)
    local ctx=established()
    assert(ctx.role=="host" and M.ready(),"Only a ready host starts party travel")
    local roster=controllers(ctx)
    assert(#roster==ctx.members,"Wait for the whole party before changing maps")
    discoverActors(ctx) -- explicit travel requires a fresh duplicate/ownership audit
    for _,pc in ipairs(roster) do
        local record=session.players[pc.Player:GetAddress()]
        local actor=actorFor(ctx,pc)
        assert(record and record.ready and actor and record.actor==actor:GetAddress()
            and actor:HasAuthority() and stringValue(actor.Epoch)==record.epoch and not actor.RequestPending,
            "A party member is not ready for map changes")
    end
    travel={world=session.world,serial=(session.travelSerial or 0)+1,map=map}
    session.travelSerial=travel.serial
    for _,pc in ipairs(roster) do
        local record=session.players[pc.Player:GetAddress()]
        local actor=actorFor(ctx,pc)
        record.covered=same(pc,ctx.pc) and travel.serial or nil
        actor.TravelMap=map actor.TravelSerial=travel.serial actor.TravelStage=1
        actor:ForceNetUpdate()
    end
    return travel.serial
end
function M.travelCovered(serial)
    local ctx=established()
    assert(ctx.role=="host" and travel and travel.serial==serial,"Practice travel receipt changed")
    local roster=controllers(ctx)
    if #roster~=ctx.members then return false end
    for _,pc in ipairs(roster) do
        local record=session.players[pc.Player:GetAddress()]
        local actor=actorFor(ctx,pc)
        if not record or not actor or record.actor~=actor:GetAddress()
            or not actor:HasAuthority() or stringValue(actor.Epoch)~=record.epoch or record.covered~=serial then return false end
    end
    return true
end
function M.snapshot()
    return {ready=M.ready(),pending=localRequest and localRequest.kind or 0,
        travel=travel and travel.serial or 0,world=session and session.world or 0}
end
return M
