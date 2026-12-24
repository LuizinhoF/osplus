-- TeleportVolume's three authored events perform visibility before their
-- authority exit. Restore only the skipped local audio/Niagara suffixes.
-- UnstableAnomaly's OnRep similarly splits authoritative collision from its
-- three-component visibility/countdown display suffix. Never replay either graph.
-- Source/function hashes and exact arguments: presentation-audit-20260919.
-- No gameplay replay, polling, role mutation, or native renderer hooks.
local M = {}
local CLASS = "/Game/Prometheus/Blueprints/Gameplay/TeleportVolume.TeleportVolume_C"
local ANOMALY = "/Game/Prometheus/Maps/GameMap/LevelActors/GTV_UnstableAnomaly.GTV_UnstableAnomaly_C"
local SPEED_GATE = "/Game/Prometheus/Maps/GameMap/LevelActors/GTV_TemporarySplitGateSpeedZone.GTV_TemporarySplitGateSpeedZone_C"
local GAMEPLAY_CDO = "/Script/Engine.Default__GameplayStatics"
local STREAMING = "/Script/Engine.GameplayStatics:GetStreamingLevel"
local AUDIO = "/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:AkEventActor"
local AUDIO_CDO = "/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C"
local AK_CDO = "/Script/AkAudio.Default__AkGameplayStatics"
local STOP = "/Script/AkAudio.AkGameplayStatics:ExecuteActionOnPlayingIDFromAkStatics"
local NIAGARA = "/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached"
local NIAGARA_CDO = "/Script/Niagara.Default__NiagaraFunctionLibrary"
local TEMPLATE = "/Game/Prometheus/Maps/EnvironmentArt/Arenas/Obscura/VFX/NS_VFX_Obscura_Teleport_Start.NS_VFX_Obscura_Teleport_Start"
local CUE_ROOT = "/Game/WwiseAudio/Events/sfx/sfx_map_a/sfx_map_obscura/"
local EVENTS = {
    {key="enabled", name="On Teleporter Enabled", cue="sfx_map_obscura_teleport_loop_01"},
    {key="disabled", name="On Teleporter Disabled", cue="sfx_map_obscura_teleport_loop_stop"},
    {key="countdown", name="On Teleporter Enable Countdown Started"},
    {key="anomaly", name="OnRep_Enabled", class=ANOMALY, inherited=true},
    {key="recharge", name="OnRep_ServerRechargeTimeRemaining", class=ANOMALY, inherited=true},
    {key="gate", name="OnRep_Enabled", class=SPEED_GATE},
    {key="gateRecharge", name="OnRep_ServerRechargeTimeRemaining", class=SPEED_GATE},
}
local function identity(o)
    return {address=o:GetAddress(),name=o:GetFullName(),path=o:GetFullName():match("^[^ ]+ (.+)$")}
end
local function unwrap(value)
    if type(value)~="userdata" then return value end
    local ok,result=pcall(function()return value:get()end)
    return ok and result or value
end
local function finite(n)return type(n)=="number" and n==n and math.abs(n)<math.huge end

function M.new(d)
    for _,key in ipairs({"current","cleanupWorld","admitted","valid","findObject","loadClass","invoke","name"})do
        assert(type(d[key])=="function","Terrain presentation dependency missing: "..key)
    end
    local self={armed=false,epoch=0,busy=false,attempted={},installed={},records={},playing={}}
    local cancelled={}
    local function matches(object,id)
        return id and d.valid(object) and object:GetAddress()==id.address and object:GetFullName()==id.name
    end
    local function unchangedRecharge(actor,epoch,gate)
        -- A skip-only receipt: native receiver/component identities and scalar
        -- inputs from the last fully admitted write. Never retain UObject wrappers.
        local r=self[gate and "gateRechargeRendered"or "rechargeRendered"]
        return r and r.epoch==epoch and matches(actor,r.actor)
            and actor.Enabled==false and actor[gate and "GateRechargeTime" or "RechargeTime"]==r.duration and actor.CurrentLifeTime==r.remaining
            and matches(actor.Plane,r.component) and self.armed and self.epoch==epoch
            and (gate and self.gateRechargeRevision or self.rechargeRevision)==r.revision
    end
    local function actorLevel(world,actor)
        -- UE4SS 265115c0's Actor.GetWorld walks to the streamed asset's
        -- vestigial world. Native gameplay membership is Level.OwningWorld.
        local level=actor:GetLevel()
        if not d.valid(level) or not matches(level.OwningWorld,self.world) then error(cancelled)end
        local gs=world.GameState
        local terrain=d.valid(gs) and gs.CurrentTerrainData or nil
        if not d.valid(terrain) then error(cancelled)end
        local gsId,terrainId,levelId=identity(gs),identity(terrain),identity(level)
        local library=d.findObject(GAMEPLAY_CDO)
        if not d.valid(library) then error(cancelled)end
        local stream=d.invoke(STREAMING,library,world,terrain.StreamingId)
        if not d.valid(stream) or not stream:IsLevelLoaded() or not stream:IsLevelVisible()
            or stream:IsStreamingStatePending() or not matches(stream:GetLoadedLevel(),levelId) then error(cancelled)end
        -- Every admitted target belongs to the selected, currently visible
        -- gameplay terrain. A same-world departing/scenery level is insufficient.
        if not matches(world.GameState,gsId) or not matches(gs.CurrentTerrainData,terrainId)
            or not matches(actor:GetLevel(),levelId) or not matches(level.OwningWorld,self.world) then error(cancelled)end
    end
    local function current(epoch,actor,route)
        if not self.armed or self.epoch~=epoch then error(cancelled)end
        local world,pc=d.current()
        if not matches(world,self.world) or not matches(pc,self.pc)
            or not matches(world.NetDriver,self.driver) or d.valid(world.NetDriver.ServerConnection)
            or not d.admitted(world,pc) or not pc:HasAuthority() or not pc:IsLocalController()
            or not pc:IsInPracticeGameMode() then error(cancelled)end
        if actor and (not d.valid(actor) or actor:IsActorBeingDestroyed() or not actor:HasAuthority()
            or not d.valid(actor:GetClass()))then error(cancelled)end
        if actor then
            local classPath=route and route.class or CLASS
            if route and route.inherited then
                local base=d.findObject(classPath)
                if not d.valid(base) or not actor:IsA(base)then error(cancelled)end
            elseif actor:GetClass():GetFullName()~="BlueprintGeneratedClass "..classPath then error(cancelled)end
            actorLevel(world,actor)
        end
        local freshWorld,freshPC=d.current()
        if not matches(freshWorld,self.world) or not matches(freshPC,self.pc)
            or not matches(freshWorld.NetDriver,self.driver) or d.valid(freshWorld.NetDriver.ServerConnection)
            or not d.admitted(freshWorld,freshPC) or not freshPC:HasAuthority()
            or not freshPC:IsLocalController() or not freshPC:IsInPracticeGameMode() then error(cancelled)end
        if actor and (not d.valid(actor) or actor:IsActorBeingDestroyed() or not actor:HasAuthority())then error(cancelled)end
        if not self.armed or self.epoch~=epoch then error(cancelled)end
        return world
    end
    local function stopId(id)
        if not id or not self.playing[id]then return true end
        self.playing[id]=nil -- uncertain stop is not retried
        local ok,err=pcall(function()
            local library=d.findObject(AK_CDO)
            assert(d.valid(library),"Wwise stop receiver unavailable")
            d.invoke(STOP,library,0,id,0,4)
        end)
        if not ok then self.errors=self.errors+1;self.lastError=tostring(err)end
        return ok,ok and nil or tostring(err)
    end
    local function destroy(record)
        local id=record.component
        record.component=nil
        if not id then return end
        -- Only reacquire a recorded component in the still-current world.
        -- World teardown already owns components from a departed arena.
        local ok,world=pcall(d.cleanupWorld)
        if not ok or not matches(world,self.world)then self.cleanupWorldChanged=true;return end
        local component=d.findObject(id.path)
        if matches(component,id) and matches(component:GetWorld(),self.world)
            and matches(component:GetOwner(),record.actor)then
            component:K2_DestroyComponent(component)
            self.cleaned=self.cleaned+1
        end
    end
    local function dispatch(route,value)
        if not self.armed then return end
        if route.key=="anomaly"then
            self.rechargeRendered=nil;self.rechargeRevision=self.rechargeRevision+1
        elseif route.key=="gate"then
            self.gateRechargeRendered=nil;self.gateRechargeRevision=self.gateRechargeRevision+1
        end
        if self.busy or self.disabled[route.key]then return end
        local actor=unwrap(value)
        local epoch=self.epoch
        local record
        self.busy=true
        local ok,err=pcall(function()
            local gate=route.key=="gate"or route.key=="gateRecharge"
            local recharge=route.key=="recharge"or route.key=="gateRecharge"
            local durationField=gate and "GateRechargeTime"or "RechargeTime"
            local cacheField=gate and "gateRechargeRendered"or "rechargeRendered"
            local revisionField=gate and "gateRechargeRevision"or "rechargeRevision"
            if recharge then
                if unchangedRecharge(actor,epoch,gate)then return end
                self[cacheField]=nil
            end
            current(epoch,actor,route)
            if recharge then
                -- Native authority already emits this event for its active
                -- recharge timer and reconciles CurrentLifeTime. Observe that
                -- value; do not add a Tick, decrement it, or touch its timer.
                if actor.Enabled~=false then return end
                local revision=self[revisionField]
                local duration,remaining=actor[durationField],actor.CurrentLifeTime
                if not finite(duration) or duration<=0 or not finite(remaining)
                    or remaining<0 or remaining>duration then error(cancelled)end
                local owner=identity(actor)
                local plane=actor.Plane
                assert(d.valid(plane) and matches(plane:GetOwner(),owner)
                    and matches(plane:GetWorld(),self.world),"Anomaly recharge display ownership mismatch")
                local planeId=identity(plane)
                local parameter=d.name("Dissolve")
                current(epoch,actor,route)
                if actor.Enabled~=false or actor[durationField]~=duration or actor.CurrentLifeTime~=remaining
                    or not matches(actor.Plane,planeId) or not matches(plane:GetOwner(),owner)
                    or not matches(plane:GetWorld(),self.world) then error(cancelled)end
                self.observed[route.key]=self.observed[route.key]+1
                plane:SetScalarParameterValueOnMaterials(parameter,remaining/duration)
                current(epoch,actor,route)
                if actor.Enabled~=false or actor[durationField]~=duration or actor.CurrentLifeTime~=remaining
                    or self[revisionField]~=revision or not matches(actor.Plane,planeId)
                    or not matches(plane:GetOwner(),owner) or not matches(plane:GetWorld(),self.world)
                    or not self.armed or self.epoch~=epoch then error(cancelled)end
                self[cacheField]={epoch=epoch,revision=revision,actor=owner,component=planeId,
                    duration=duration,remaining=remaining}
                self.returned[route.key]=self.returned[route.key]+1
                return
            end
            local id=identity(actor)
            local key=tostring(id.address).."|"..id.name
            local stateKey=route.key
            local anomaly
            if route.key=="anomaly"or gate then
                assert(type(actor.Enabled)=="boolean","Anomaly enabled state unavailable")
                anomaly={enabled=actor.Enabled,components={}}
                -- Preserve the shipping spelling Outter. Validate all targets
                -- before making any cosmetic write; never touch collision.
                stateKey=stateKey..":"..tostring(anomaly.enabled)
                for _,field in ipairs(gate and {"StaticMesh7","Plane"}or {"Outter","Inner","Plane"})do
                    local component=actor[field]
                    assert(d.valid(component) and matches(component:GetOwner(),id)
                        and matches(component:GetWorld(),self.world),"Anomaly visual ownership mismatch: "..field)
                    local componentId=identity(component)
                    anomaly.components[field]=componentId
                    stateKey=stateKey.."|"..tostring(componentId.address)..":"..componentId.name
                end
                if not anomaly.enabled then
                    anomaly.recharge=actor[durationField]
                    assert(finite(anomaly.recharge) and finite(actor.CurrentLifeTime),"Anomaly recharge display unavailable")
                end
            end
            record=self.records[key]
            if record and record.last==stateKey then self.duplicates=self.duplicates+1;return end
            if not record then
                if self.recordCount>=64 then self.skipped=self.skipped+1;return end
                record={actor=id};self.records[key]=record;self.recordCount=self.recordCount+1
            end
            -- Claim before dispatch so reentrant or uncertain calls never replay.
            record.last=stateKey
            self.observed[route.key]=self.observed[route.key]+1
            if anomaly then
                local function target(field)
                    current(epoch,actor,route)
                    local component=actor[field]
                    if actor.Enabled~=anomaly.enabled or not matches(component,anomaly.components[field])
                        or not matches(component:GetOwner(),id) or not matches(component:GetWorld(),self.world)then error(cancelled)end
                    return component
                end
                if anomaly.enabled then
                    target(gate and "StaticMesh7"or "Outter"):SetVisibility(true,false)
                    if not gate then target("Inner"):SetVisibility(true,false)end
                    target("Plane"):SetVisibility(false,false)
                else
                    -- CurrentLifeTime feeds the authored Plane Dissolve display;
                    -- server recharge timers and ServerRechargeTimeRemaining are untouched.
                    target("Plane")
                    actor.CurrentLifeTime=anomaly.recharge
                    target("Plane"):SetVisibility(true,false)
                    target(gate and "StaticMesh7"or "Outter"):SetVisibility(false,false)
                    if not gate then target("Inner"):SetVisibility(false,false)end
                end
                current(epoch,actor,route)
                self.returned[route.key]=self.returned[route.key]+1
            elseif route.key=="countdown"then
                destroy(record)
                current(epoch,actor)
                local attach=actor.VFX_01
                assert(d.valid(attach) and matches(attach:GetOwner(),id),"Authored teleport attachment unavailable")
                local template,library=d.findObject(TEMPLATE),d.findObject(NIAGARA_CDO)
                assert(d.valid(template) and d.valid(library),"Authored teleport visual unavailable")
                current(epoch,actor)
                local component=d.invoke(NIAGARA,library,template,attach,d.name("None"),
                    {X=0,Y=0,Z=0},{Pitch=0,Yaw=0,Roll=0},0,false,true,0,true)
                if d.valid(component)then
                    assert(matches(component:GetOwner(),id) and matches(component:GetWorld(),self.world),
                        "Teleport visual ownership mismatch")
                    record.component=identity(component)
                    -- Stop may have run inside SpawnSystemAttached. Retire this
                    -- late return before releasing the last owned receipt.
                    if not self.armed or self.epoch~=epoch then destroy(record);error(cancelled)end
                    self.returned[route.key]=self.returned[route.key]+1
                else self.skipped=self.skipped+1 end -- authored pre-cull; no retry
            else
                if route.key=="disabled" and not record.playing then return end
                if route.key=="enabled" and record.playing then stopId(record.playing);record.playing=nil end
                local cue=d.findObject(CUE_ROOT..route.cue.."."..route.cue)
                local library=d.findObject(AUDIO_CDO)
                assert(d.valid(cue) and d.valid(library),"Authored teleport audio unavailable")
                current(epoch,actor)
                local playing=d.invoke(AUDIO,library,cue,actor,actor)
                assert(finite(playing) and playing==math.floor(playing),"Teleport audio returned no playing ID")
                if route.key=="enabled" and playing~=0 then
                    record.playing=playing;self.playing[playing]=true
                    if not self.armed or self.epoch~=epoch then stopId(playing);record.playing=nil;error(cancelled)end
                elseif route.key=="disabled"then
                    if playing==0 then stopId(record.playing)
                    else self.playing[record.playing]=nil end -- authored stop owns its transition
                    record.playing=nil
                end
                if playing~=0 then self.returned[route.key]=self.returned[route.key]+1
                else self.skipped=self.skipped+1 end
            end
            current(epoch,actor,route)
        end)
        self.busy=false
        if not ok then
            if err==cancelled then self.skipped=self.skipped+1
            else
                self.errors=self.errors+1;self.lastError=tostring(err);self.disabled[route.key]=true
                if record then stopId(record.playing);record.playing=nil end
            end
        end
    end
    function self.start()
        if self.armed then return true end
        if self.busy then return false,"Terrain callback is still active" end
        local ok,err=pcall(function()
            local world,pc=d.current()
            assert(d.valid(world) and d.valid(pc) and d.valid(world.NetDriver) and d.admitted(world,pc),
                "Terrain presentation requires admitted listen Practice")
            self.world,self.pc,self.driver=identity(world),identity(pc),identity(world.NetDriver)
            self.epoch=self.epoch+1;self.records={};self.playing={};self.recordCount=0
            self.rechargeRendered=nil;self.rechargeRevision=0
            self.gateRechargeRendered=nil;self.gateRechargeRevision=0
            self.observed={enabled=0,disabled=0,countdown=0,anomaly=0,recharge=0,gate=0,gateRecharge=0};self.returned={enabled=0,disabled=0,countdown=0,anomaly=0,recharge=0,gate=0,gateRecharge=0}
            self.errors=0;self.skipped=0;self.duplicates=0;self.cleaned=0;self.lastError=nil
            self.cleanupWorldChanged=false;self.disabled={};self.armed=true
            current(self.epoch)
            d.loadClass(CLASS)
            d.loadClass(ANOMALY)
            d.loadClass(SPEED_GATE)
            for _,route in ipairs(EVENTS)do
                if not self.installed[route.key]then
                    assert(not self.attempted[route.key],"Uncertain terrain hook registration; restart required")
                    local path=(route.class or CLASS)..":"..route.name
                    assert(d.valid(d.findObject(path)),"Authored terrain event unavailable")
                    self.attempted[route.key]=true
                    -- UE4SS non-native Blueprint hooks invoke this callback after
                    -- the authored graph. No script instruction is replaced.
                    RegisterHook(path,function(context)dispatch(route,context)end)
                    self.installed[route.key]=true
                end
            end
        end)
        if not ok then self.stop();return false,tostring(err)end
        return true
    end
    function self.stop()
        self.armed=false;self.epoch=self.epoch+1;self.rechargeRendered=nil;self.gateRechargeRendered=nil
        local failures={}
        for _,record in pairs(self.records)do
            local stopped,problem=stopId(record.playing);record.playing=nil
            if not stopped then failures[#failures+1]=problem end
            local ok,err=pcall(destroy,record)
            if not ok then
                self.errors=(self.errors or 0)+1;self.lastError=tostring(err)
                failures[#failures+1]=tostring(err)
            end
        end
        -- A native call can return after this stop; dispatch handles that late
        -- result using its local scalar receipt and does not repopulate records.
        self.records={};self.recordCount=0
        return #failures==0,#failures>0 and table.concat(failures,"; ") or nil
    end
    function self.status()
        local loops=0;for _ in pairs(self.playing)do loops=loops+1 end
        local observed=self.observed or {};local returned=self.returned or {}
        return {active=self.armed,epoch=self.epoch,
            enabledObserved=observed.enabled or 0,disabledObserved=observed.disabled or 0,countdownObserved=observed.countdown or 0,
            enabledReturns=returned.enabled or 0,disabledReturns=returned.disabled or 0,countdownReturns=returned.countdown or 0,
            anomalyObserved=observed.anomaly or 0,anomalyReturns=returned.anomaly or 0,
            rechargeObserved=observed.recharge or 0,rechargeReturns=returned.recharge or 0,
            gateObserved=observed.gate or 0,gateReturns=returned.gate or 0,
            gateRechargeObserved=observed.gateRecharge or 0,gateRechargeReturns=returned.gateRecharge or 0,
            errors=self.errors or 0,skipped=self.skipped or 0,duplicates=self.duplicates or 0,
            cleaned=self.cleaned or 0,loops=loops,lastError=self.lastError,
            cleanupWorldChanged=self.cleanupWorldChanged==true}
    end
    return self
end
return M
