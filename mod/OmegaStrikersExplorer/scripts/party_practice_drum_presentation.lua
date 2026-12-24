-- Taiko's authored host-skipped presentation only. No collision/gameplay replay.
-- Source: Terrain_Map_Drum VFXMultiCast and Side.TogglePlayerCollision.
-- These actors are placed in GameMapDrums.PersistentLevel, not MapDrums.
local M={}
local ROOT="/Game/Prometheus/Maps/GameMap/LevelActors/"
local DRUM=ROOT.."Terrain_Map_Drum.Terrain_Map_Drum_C"
local SIDE=ROOT.."Terrain_Map_Drum_Side.Terrain_Map_Drum_Side_C"
local MAP="/Game/Prometheus/Maps/GameMap/GameMapDrums.GameMapDrums"
local TERRAIN="/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/GTD_Drums.GTD_Drums"
local GAMEPLAY="/Script/Engine.Default__GameplayStatics"
local STREAMING="/Script/Engine.GameplayStatics:GetStreamingLevel"
local NIAGARA="/Script/Niagara.Default__NiagaraFunctionLibrary"
local SPAWN="/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAtLocation"
local AUDIO="/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C"
local BOUNCE="/Game/WwiseAudio/Events/sfx/sfx_map_a/sfx_map_drums/sfx_map_drums_bounce.sfx_map_drums_bounce"
local CENTER="/Game/Prometheus/Maps/EnvironmentArt/Arenas/Drums/VFX/NS_Arena_DrumCircle_DrumHitCenter.NS_Arena_DrumCircle_DrumHitCenter"
local function id(o)return {address=o:GetAddress(),name=o:GetFullName(),path=o:GetFullName():match("^[^ ]+ (.+)$")}end
local function unwrap(v)
    if type(v)~="userdata"then return v end
    local ok,r=pcall(function()return v:get()end);return ok and r or v
end
local function finite(n)return type(n)=="number"and n==n and math.abs(n)<math.huge end
local function vector(v)
    v=unwrap(v);local r={X=v.X,Y=v.Y,Z=v.Z}
    assert(finite(r.X)and finite(r.Y)and finite(r.Z),"Drum vector unavailable");return r
end
local function rotation(v)
    local r={Pitch=v.Pitch,Yaw=v.Yaw,Roll=v.Roll}
    assert(finite(r.Pitch)and finite(r.Yaw)and finite(r.Roll),"Drum rotation unavailable");return r
end
function M.new(d)
    for _,key in ipairs({"current","cleanupWorld","admitted","valid","findObject","loadClass","invoke","name"})do
        assert(type(d[key])=="function","Drum presentation dependency missing: "..key)
    end
    local self={armed=false,epoch=0,busy=false,installed={},attempted={},owned={},states={}}
    local cancelled={}
    local function same(o,i)return i and d.valid(o)and o:GetAddress()==i.address and o:GetFullName()==i.name end
    local function current(epoch,actor,sideOnly)
        if not self.armed or self.epoch~=epoch then error(cancelled)end
        local world,pc=d.current()
        if not same(world,self.world)or not same(pc,self.pc)or not same(world.NetDriver,self.driver)
            or d.valid(world.NetDriver.ServerConnection)or not d.admitted(world,pc)
            or not pc:HasAuthority()or not pc:IsLocalController()or not pc:IsInPracticeGameMode()then error(cancelled)end
        if actor then
            if not d.valid(actor)or actor:IsActorBeingDestroyed()or not actor:HasAuthority()
                or not d.valid(actor:GetClass())then error(cancelled)end
            local class=actor:GetClass():GetFullName()
            if class~="BlueprintGeneratedClass "..SIDE and(sideOnly or class~="BlueprintGeneratedClass "..DRUM)then error(cancelled)end
            local level=actor:GetLevel();local gs=world.GameState
            local terrain=d.valid(gs)and gs.CurrentTerrainData or nil
            if self.world.path~=MAP or not d.valid(level)or not same(level.OwningWorld,self.world)
                or not same(world.PersistentLevel,id(level))or not d.valid(terrain)or id(terrain).path~=TERRAIN then error(cancelled)end
            local levelId,gsId,terrainId=id(level),id(gs),id(terrain)
            local library=d.findObject(GAMEPLAY);if not d.valid(library)then error(cancelled)end
            local stream=d.invoke(STREAMING,library,world,terrain.StreamingId)
            if not d.valid(stream)or not stream:IsLevelLoaded()or not stream:IsLevelVisible()
                or stream:IsStreamingStatePending()or not d.valid(stream:GetLoadedLevel())
                or not same(stream:GetLoadedLevel().OwningWorld,self.world)then error(cancelled)end
            if not same(actor:GetLevel(),levelId)or not same(world.PersistentLevel,levelId)
                or not same(level.OwningWorld,self.world)or not same(world.GameState,gsId)
                or not same(gs.CurrentTerrainData,terrainId)then error(cancelled)end
        end
        local w,p=d.current()
        if not same(w,self.world)or not same(p,self.pc)or not same(w.NetDriver,self.driver)
            or d.valid(w.NetDriver.ServerConnection)or not d.admitted(w,p)or not p:HasAuthority()
            or not p:IsLocalController()or not p:IsInPracticeGameMode()or not self.armed or self.epoch~=epoch
            or(actor and(not d.valid(actor)or actor:IsActorBeingDestroyed()or not actor:HasAuthority()))then error(cancelled)end
        return world
    end
    local function component(epoch,actor,field,expected)
        current(epoch,actor)
        local c=actor[field]
        assert(d.valid(c)and same(c:GetOwner(),id(actor))and same(c:GetWorld(),self.world),"Drum component ownership mismatch: "..field)
        if expected and not same(c,expected)then error(cancelled)end
        return c
    end
    local function destroy(key,r)
        local ok,world=pcall(d.cleanupWorld)
        if not ok then error(world)end
        assert(d.valid(world),"Drum cleanup world unavailable")
        if not same(world,r.world)then self.owned[key]=nil;return end -- old world owns teardown
        local c=d.findObject(r.component.path)
        if not same(c,r.component)then self.owned[key]=nil;return end
        assert(same(c:GetWorld(),r.world)and same(c:GetOwner(),r.owner),"Owned drum component changed context")
        c:K2_DestroyComponent(c)
        assert(not d.valid(c),"Owned drum component did not retire")
        self.owned[key]=nil;self.cleaned=(self.cleaned or 0)+1
    end
    local function prune()
        local count=0
        for key,r in pairs(self.owned)do
            local c=d.findObject(r.component.path)
            if not same(c,r.component)then self.owned[key]=nil else count=count+1 end
        end
        assert(count<256,"Drum effect receipt limit reached")
    end
    local function spawn(epoch,actor,template,location,rot,deferred)
        current(epoch,actor);assert(d.valid(template),"Authored drum template unavailable")
        local templateId=id(template)
        local library=d.findObject(NIAGARA);assert(d.valid(library),"Niagara library unavailable")
        current(epoch,actor);assert(same(template,templateId),"Drum template changed")
        prune();current(epoch,actor)
        local c=d.invoke(SPAWN,library,actor,template,location,rot,{X=1,Y=1,Z=1},true,not deferred,0,not deferred)
        if not d.valid(c)then self.preculled=self.preculled+1;current(epoch,actor);return nil end
        local owner=c:GetOwner()
        assert(same(c:GetWorld(),self.world)and d.valid(owner),"Spawned drum effect context mismatch")
        local cid=id(c);local key=tostring(cid.address).."|"..cid.name
        local r={component=cid,owner=id(owner),world=self.world,drum=id(actor)};self.owned[key]=r
        if not self.armed or self.epoch~=epoch then destroy(key,r);error(cancelled)end
        current(epoch,actor)
        self.spawned=self.spawned+1
        return c,cid
    end
    local function visual(epoch,actor,point)
        local location=vector(point)
        local cast=actor.VFXTemplateDrumCast
        local ak=component(epoch,actor,"Ak");local akId=id(ak)
        local useCooldown=actor.UseCooldownVFX
        assert(type(useCooldown)=="boolean","Drum cooldown presentation state unavailable")
        local cooldown=actor.Cooldown
        assert(finite(cooldown)and cooldown>0,"Drum cooldown unavailable")
        spawn(epoch,actor,cast,location,{Pitch=0,Yaw=0,Roll=0})
        local cue,library=d.findObject(BOUNCE),d.findObject(AUDIO)
        assert(d.valid(cue)and d.valid(library),"Drum bounce audio unavailable")
        ak=component(epoch,actor,"Ak",akId)
        d.invoke("/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:AkEventComponent",library,cue,ak,actor)
        current(epoch,actor)
        if actor.UseCooldownVFX~=useCooldown or actor.Cooldown~=cooldown then error(cancelled)end
        if useCooldown then
            local offset=component(epoch,actor,"VFX_Offset");local offsetId=id(offset)
            local p=vector(offset:K2_GetComponentLocation());p.Z=0
            component(epoch,actor,"VFX_Offset",offsetId)
            local rot=rotation(actor:K2_GetActorRotation());current(epoch,actor)
            local c,cid=spawn(epoch,actor,actor.VFXTemplateCooldown,p,rot)
            if c then
                current(epoch,actor);assert(same(c,cid)and same(c:GetWorld(),self.world),"Drum cooldown effect changed")
                c:SetFloatParameter(d.name("LifeSpan"),cooldown)
                current(epoch,actor);assert(same(c,cid)and same(c:GetWorld(),self.world),"Drum cooldown effect changed")
                c:SetFloatParameter(d.name("BackDropLifeSpan"),0)
            end
            -- Native next binds OnSystemFinished to SFX_Drum_Active. Lua's
            -- delegate:Add is a pinned no-op; that audio tail needs a typed binder.
        else
            local t=d.findObject(CENTER);current(epoch,actor)
            spawn(epoch,actor,t,{X=0,Y=0,Z=0},{Pitch=0,Yaw=0,Roll=0})
        end
        current(epoch,actor);self.hitReturns=self.hitReturns+1
    end
    local function side(epoch,actor)
        local state=actor.OnCooldown
        assert(type(state)=="boolean","Drum cooldown state unavailable")
        local mesh=component(epoch,actor,"SM_Arena_Drums_SideDrums_LOD0");local meshId=id(mesh);local actorId=id(actor)
        local key=tostring(actorId.address).."|"..actorId.name
        local old=self.states[key]
        if old and old.state==state and old.address==meshId.address and old.name==meshId.name then self.duplicates=self.duplicates+1;return end
        if not old then assert(self.stateCount<9,"Drum state receipt limit reached");self.stateCount=self.stateCount+1 end
        self.states[key]={state=state,address=meshId.address,name=meshId.name}
        mesh=component(epoch,actor,"SM_Arena_Drums_SideDrums_LOD0",meshId)
        if actor.OnCooldown~=state then error(cancelled)end
        mesh:SetVisibility(not state,false)
        current(epoch,actor,true);self.sideReturns=self.sideReturns+1
    end
    -- Saved setups replace this adapter's own effects only. The native guest
    -- multicast has no persistent cooldown-component reference, so the caller
    -- must reject multiplayer cooldown rewinds until guests have a phase route.
    function self.validateCooldown(actor,remaining,wasPaused)
        assert(not self.busy,"Wait for the drum hit to finish")
        current(self.epoch,actor)
        assert(not self.disabled.hit and not self.disabled.side,"Drum presentation needs a fresh Practice session")
        assert(finite(remaining)and remaining>=0 and finite(actor.Cooldown)
            and actor.Cooldown>0 and actor.Cooldown<=60 and remaining<=actor.Cooldown
            and type(wasPaused)=="boolean","Saved drum cooldown is unavailable")
        assert(type(actor.UseCooldownVFX)=="boolean","Drum cooldown presentation state unavailable")
        if actor.UseCooldownVFX and remaining>0 then
            component(self.epoch,actor,"VFX_Offset")
            assert(d.valid(actor.VFXTemplateCooldown),"Authored drum cooldown template unavailable")
            for _,p in ipairs({SPAWN,"/Script/Engine.ActorComponent:Activate","/Script/Engine.ActorComponent:IsActive",
                "/Script/Niagara.NiagaraComponent:AdvanceSimulation","/Script/Niagara.NiagaraComponent:SetPaused",
                "/Script/Niagara.NiagaraComponent:IsPaused","/Script/Engine.FXSystemComponent:SetFloatParameter"})do
                assert(d.valid(d.findObject(p)),"Drum phase API unavailable: "..p)
            end
        end
        for _,r in pairs(self.owned)do
            if same(actor,r.drum)then
                local c=d.findObject(r.component.path)
                if same(c,r.component)then
                    assert(same(c:GetWorld(),r.world)and same(c:GetOwner(),r.owner),"Owned drum component changed context")
                end
            end
        end
        current(self.epoch,actor);return true
    end
    function self.restoreCooldown(actor,remaining,wasPaused)
        self.validateCooldown(actor,remaining,wasPaused)
        local epoch=self.epoch
        local library=d.findObject(GAMEPLAY)
        assert(d.valid(library)and d.invoke("/Script/Engine.GameplayStatics:IsGamePaused",library,current(epoch,actor))==true,
            "Pause the setup before restoring drum effects")
        for key,r in pairs(self.owned)do
            if same(actor,r.drum)then current(epoch,actor);destroy(key,r);current(epoch,actor)end
        end
        assert(actor.OnCooldown==(remaining>0),"Drum gameplay phase did not restore")
        if id(actor:GetClass()).path==SIDE then side(epoch,actor)end
        if remaining>0 and actor.UseCooldownVFX then
            local cooldown=actor.Cooldown
            local point=vector(component(epoch,actor,"VFX_Offset"):K2_GetComponentLocation());point.Z=0
            local rot=rotation(actor:K2_GetActorRotation());current(epoch,actor)
            -- Configure before activation. AdvanceSimulation steps the native
            -- Niagara system to elapsed cooldown age, preserving the full
            -- LifeSpan curve instead of restarting a fresh remaining-time ring.
            local c,cid=spawn(epoch,actor,actor.VFXTemplateCooldown,point,rot,true)
            assert(c,"Saved drum cooldown effect did not spawn")
            local function check()
                current(epoch,actor)
                assert(same(c,cid)and same(c:GetWorld(),self.world)and actor.Cooldown==cooldown
                    and actor.OnCooldown,"Drum phase changed during presentation restore")
            end
            check();c:SetFloatParameter(d.name("LifeSpan"),cooldown)
            check();c:SetFloatParameter(d.name("BackDropLifeSpan"),0)
            check();c:Activate(true);check();assert(c:IsActive(),"Drum cooldown simulation did not activate")
            local elapsed=cooldown-remaining
            if elapsed>0 then
                local steps=math.ceil(elapsed*60)
                c:AdvanceSimulation(steps,elapsed/steps);check()
            end
            c:SetPaused(wasPaused);check()
            assert(c:IsActive()and c:IsPaused()==wasPaused,"Drum cooldown simulation did not restore")
        end
        current(epoch,actor);self.phaseRestores=(self.phaseRestores or 0)+1;return true
    end
    local function dispatch(kind,value,point)
        if not self.armed or self.busy or self.disabled[kind]then return end
        self.busy=true;local epoch=self.epoch
        local ok,err=pcall(function()
            local actor=unwrap(value);current(epoch,actor,kind=="side")
            if kind=="hit"then self.hitObserved=self.hitObserved+1;visual(epoch,actor,point)
            else self.sideObserved=self.sideObserved+1;side(epoch,actor)end
        end)
        self.busy=false
        if not ok then
            if err==cancelled then self.skipped=self.skipped+1
            else self.errors=self.errors+1;self.lastError=tostring(err);self.disabled[kind]=true end
        end
    end
    function self.start()
        if self.armed then return true end
        if self.busy then return false,"Drum callback still active"end
        if next(self.owned)then local ok,err=self.stop();if not ok then return false,err end end
        local ok,err=pcall(function()
            local w,p=d.current()
            assert(d.valid(w)and d.valid(p)and d.valid(w.NetDriver)and d.admitted(w,p),"Drum presentation requires admitted listen Practice")
            if id(w).path~=MAP then return end
            self.world,self.pc,self.driver=id(w),id(p),id(w.NetDriver);self.epoch=self.epoch+1;self.armed=true
            self.states={};self.stateCount=0;self.disabled={};self.hitObserved=0;self.hitReturns=0;self.sideObserved=0;self.sideReturns=0
            self.spawned=0;self.preculled=0;self.skipped=0;self.errors=0;self.duplicates=0;self.cleaned=0;self.lastError=nil
            current(self.epoch);d.loadClass(DRUM);current(self.epoch);d.loadClass(SIDE);current(self.epoch)
            local routes={{key="hit",path=DRUM..":VFXMultiCast"},{key="side",path=SIDE..":TogglePlayerCollision"}}
            for _,route in ipairs(routes)do
                if not self.installed[route.key]then
                    assert(not self.attempted[route.key],"Uncertain drum registration; restart required")
                    -- FName display spelling is shared across loaded packages:
                    -- shipping publishes VFXMulticast here, while this asset's
                    -- export spells VFXMultiCast. UE4SS full-path lookup is case
                    -- sensitive. Resolve the same declared function, once.
                    local ownerPath=route.path:match("^(.-):")
                    local owner=d.findObject(ownerPath)
                    assert(d.valid(owner),"Authored drum class unavailable")
                    local resolved,count=nil,0
                    owner:ForEachFunction(function(fn)
                        count=count+1;assert(count<=64,"Unbounded drum callback inventory")
                        if d.valid(fn)then
                            local path=fn:GetFullName():match("^Function (.+)$")
                            if path and path:lower()==route.path:lower()then
                                assert(not resolved,"Ambiguous authored drum callback")
                                resolved=path
                            end
                        end
                    end)
                    assert(resolved and d.valid(d.findObject(resolved)),"Authored drum callback unavailable: "..route.path)
                    current(self.epoch)
                    self.attempted[route.key]=true
                    RegisterHook(resolved,function(context,point)dispatch(route.key,context,point)end)
                    self.installed[route.key]=true
                    current(self.epoch)
                end
            end
        end)
        if not ok then self.stop();return false,tostring(err)end
        return true
    end
    function self.stop()
        self.armed=false;self.epoch=self.epoch+1;local errors={}
        for key,r in pairs(self.owned)do
            local ok,err=pcall(destroy,key,r)
            if not ok then errors[#errors+1]=tostring(err)end
        end
        self.states={};self.stateCount=0
        return #errors==0,#errors>0 and table.concat(errors,"; ")or nil
    end
    function self.status()
        local pending=0;for _ in pairs(self.owned)do pending=pending+1 end
        return {active=self.armed,epoch=self.epoch,hitObserved=self.hitObserved or 0,hitReturns=self.hitReturns or 0,
            sideObserved=self.sideObserved or 0,sideReturns=self.sideReturns or 0,spawned=self.spawned or 0,
            preculled=self.preculled or 0,skipped=self.skipped or 0,errors=self.errors or 0,duplicates=self.duplicates or 0,
            cleaned=self.cleaned or 0,owned=pending,lastError=self.lastError,finishedAudioBound=false}
    end
    return self
end
return M
