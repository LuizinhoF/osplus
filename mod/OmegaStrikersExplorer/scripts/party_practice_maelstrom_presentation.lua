-- Exact HA_Maelstrom cosmetic suffixes. Native phase, damage, buffs, size,
-- collision and respawn remain in the authored actor. The owned ambient loop
-- uses the authored native distance callback, never a Lua Tick or actor scan.
local M={}
local CLASS="/Game/Prometheus/Blueprints/Gameplay/HA_Maelstrom.HA_Maelstrom_C"
local ART="/Game/Prometheus/Maps/EnvironmentArt/Arenas/ClarionCorp/VFX/Maelstorm/"
local AUDIO="/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C"
local CUE="/Game/WwiseAudio/Events/sfx/sfx_map_a/sfx_map_clarioncorp/sfx_map_clarioncorp_projectmaelstrom/"
local NIAGARA="/Script/Niagara.Default__NiagaraFunctionLibrary"
local EVENTS={"OnRep_bIsAlive","OnDamageChanged","OnMaxDamageChanged","MatchPhaseChanged","SpawnHitEffects","DestroyHealthBarWidget"}
local TIMER="SFX_Update_DistanceToPlayer_RTPC"
local KISMET="/Script/Engine.Default__KismetSystemLibrary"
local AK="/Script/AkAudio.Default__AkGameplayStatics"
local function unwrap(v)if type(v)~="userdata"then return v end;local ok,x=pcall(function()return v:get()end);return ok and x or v end
local function id(o)return {address=o:GetAddress(),name=o:GetFullName(),path=o:GetFullName():match("^[^ ]+ (.+)$")}end
local function finite(n)return type(n)=="number"and n==n and math.abs(n)<math.huge end
function M.new(d)
    for _,k in ipairs({"current","cleanupWorld","admitted","valid","findObject","loadClass","invoke"})do assert(type(d[k])=="function","Maelstrom dependency missing: "..k)end
    local s={active=false,epoch=0,busy=false,attempted={},installed={},records={}}
    local cancelled={}
    local function same(o,i)return i and d.valid(o)and o:GetAddress()==i.address and o:GetFullName()==i.name end
    local function current(epoch,a,actorId)
        if not s.active or s.epoch~=epoch then error(cancelled)end
        local w,pc=d.current()
        if not same(w,s.world)or not same(pc,s.pc)or not same(w.NetDriver,s.driver)
            or d.valid(w.NetDriver.ServerConnection)or not d.admitted(w,pc)or not pc:HasAuthority()
            or not pc:IsLocalController()or not pc:IsInPracticeGameMode()
            or w:GetFName():ToString()~="GameMapClarionCorp"then error(cancelled)end
        local gs=w.GameState;local terrain=d.valid(gs)and gs.CurrentTerrainData or nil
        if not d.valid(terrain)or terrain.StreamingId:ToString()~="MapClarionCorpProjectMaelstrom"then error(cancelled)end
        if a then
            if not d.valid(a)or a:IsActorBeingDestroyed()or not a:HasAuthority()or(actorId and not same(a,actorId))
                or not d.valid(a:GetClass())or a:GetClass():GetFullName()~="BlueprintGeneratedClass "..CLASS then error(cancelled)end
            local level=a:GetLevel();if not d.valid(level)or not same(level.OwningWorld,s.world)then error(cancelled)end
            local li,gi,ti=id(level),id(gs),id(terrain)
            local lib=d.findObject("/Script/Engine.Default__GameplayStatics");assert(d.valid(lib),"Maelstrom streaming library unavailable")
            local stream=d.invoke("/Script/Engine.GameplayStatics:GetStreamingLevel",lib,w,terrain.StreamingId)
            if not d.valid(stream)or not stream:IsLevelLoaded()or not stream:IsLevelVisible()or stream:IsStreamingStatePending()
                or not same(stream:GetLoadedLevel(),li)or not same(a:GetLevel(),li)or not same(level.OwningWorld,s.world)
                or not same(w.GameState,gi)or not same(gs.CurrentTerrainData,ti)then error(cancelled)end
        end
        local fresh,controller=d.current()
        if not s.active or s.epoch~=epoch or not same(fresh,s.world)or not same(controller,s.pc)
            or not same(fresh.NetDriver,s.driver)or d.valid(fresh.NetDriver.ServerConnection)
            or not d.admitted(fresh,controller)or not controller:HasAuthority()or not controller:IsLocalController()
            or not controller:IsInPracticeGameMode()or(a and(not d.valid(a)or a:IsActorBeingDestroyed()
                or not a:HasAuthority()or(actorId and not same(a,actorId))or not d.valid(a:GetClass())
                or a:GetClass():GetFullName()~="BlueprintGeneratedClass "..CLASS))then error(cancelled)end
        return w,pc
    end
    local function component(a,field)
        local c=a[field]
        assert(d.valid(c)and same(c:GetOwner(),id(a))and same(c:GetWorld(),s.world),"Maelstrom component owner differs: "..field)
        return c,id(c)
    end
    local function timer(a,method,...)
        local lib=d.findObject(KISMET);assert(d.valid(lib),"Maelstrom timer library unavailable")
        return d.invoke("/Script/Engine.KismetSystemLibrary:"..method,lib,a,TIMER,...)
    end
    local function cleanupAmbient(a,r)
        if r.cleaningAmbient then return end
        r.cleaningAmbient=true
        local ok,err=pcall(function()
            if r.timer then
                assert(same(a,r.actor),"Maelstrom timer owner changed")
                timer(a,"K2_ClearTimer")
                assert(timer(a,"K2_TimerExists")==false,"Maelstrom distance timer did not stop")
                r.timer=nil;s.timerStops=s.timerStops+1
            end
            if r.playing then
                local lib=d.findObject(AK);assert(d.valid(lib),"Maelstrom Wwise stop unavailable")
                local playing=r.playing;r.playing=nil -- Do not repeat an uncertain dispatched Wwise stop.
                d.invoke("/Script/AkAudio.AkGameplayStatics:ExecuteActionOnPlayingIDFromAkStatics",lib,0,playing,400,2)
                s.loopStops=s.loopStops+1
            end
        end)
        r.cleaningAmbient=nil;assert(ok,err)
    end
    local function audio(a,suffix,instigator,check,r)
        local n="sfx_map_clarioncorp_projectmaelstrom_"..suffix
        local event=d.findObject(CUE..n.."."..n);local lib=d.findObject(AUDIO)
        assert(d.valid(event)and d.valid(lib),"Maelstrom audio asset unavailable");check()
        local playing
        if suffix=="damaged"then
            playing=d.invoke("/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:AkEventActorWithInstigator",lib,event,a,instigator,a)
        else playing=d.invoke("/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:AkEventActor",lib,event,a,a)end
        assert(finite(playing)and playing==math.floor(playing),"Maelstrom audio returned no ID")
        s.lastPlayingId=playing;if playing==0 then s.zeroReturns=s.zeroReturns+1 end
        if suffix=="loop"then
            if playing~=0 then r.playing=playing;s.loopStarts=s.loopStarts+1 end
            s.records[r.key]=r -- Preserve a late return after reentrant Stop.
            if not s.active then cleanupAmbient(a,r);error(cancelled)end
        end
        check()
    end
    local function ambient(a,r,check)
        assert(timer(a,"K2_TimerExists")==false,"Maelstrom native distance timer already owned");check()
        audio(a,"loop",nil,check,r)
        check();r.timer=true -- Claim before dispatch, retaining uncertain timer cleanup.
        timer(a,"K2_SetTimer",0.10000000149011612,true,0,0)
        r.timer=true;s.records[r.key]=r -- The native create can finish after Stop.
        if not s.active then cleanupAmbient(a,r);error(cancelled)end
        check();assert(timer(a,"K2_TimerExists")==true,"Maelstrom distance timer unavailable");check()
        s.timerStarts=s.timerStarts+1
    end
    local function particle(a,suffix,check)
        local n="NS_Arena_ClarionCorp_Maelstrom_"..suffix
        local template=d.findObject(ART..n.."."..n);local lib=d.findObject(NIAGARA)
        assert(d.valid(template)and d.valid(lib),"Maelstrom Niagara asset unavailable");check()
        -- Exact authored world-space arguments, not an assumed actor transform.
        local c=d.invoke("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAtLocation",lib,a,template,
            {X=0,Y=0,Z=0},{Pitch=0,Yaw=0,Roll=0},{X=1,Y=1,Z=1},true,true,0,true)
        -- The authored pre-cull flag permits no component; its graph still
        -- continues into the independent orb/health display sinks.
        check();if d.valid(c)then s.particleReturns=s.particleReturns+1 else s.particleCulled=s.particleCulled+1 end
    end
    local function ownedHealth(a,r)
        return r.widget and same(a.HealthBarWidget,r.widget)and same(a.HealthBarComponent,r.component)
            and same(a.HealthBarComponent:GetOwner(),r.actor)and same(a.HealthBarComponent:GetWorld(),s.world)
    end
    local function cleanupHealth(a,r)
        cleanupAmbient(a,r)
        if not r.widget then return true end
        if not d.valid(a.HealthBarWidget)and not d.valid(a.HealthBarComponent)then r.widget=nil;r.component=nil;return true end
        assert(ownedHealth(a,r),"Maelstrom health display ownership changed")
        a:DestroyHealthBarWidget()
        assert(not d.valid(a.HealthBarWidget)and not d.valid(a.HealthBarComponent),"Maelstrom health display did not retire")
        r.widget=nil;r.component=nil;s.cleaned=s.cleaned+1;return true
    end
    local function healthPresent(a,check)
        if not d.valid(a.HealthBarWidget)and not d.valid(a.HealthBarComponent)then return false end
        local _,pc=check()
        assert(d.valid(a.HealthBarWidget)and d.valid(a.HealthBarComponent)
            and same(a.HealthBarComponent:GetOwner(),id(a))and same(a.HealthBarComponent:GetWorld(),s.world)
            and same(a.HealthBarWidget:GetOwningPlayer(),id(pc)),"Maelstrom health display context differs")
        check();return true
    end
    local function state(a,r,check)
        assert(type(a.bIsAlive)=="boolean","Maelstrom alive state unavailable")
        local alive=a.bIsAlive
        if r.alive==alive then
            if alive and healthPresent(a,check)then a:UpdateHealthBar();check();s.healthUpdates=s.healthUpdates+1 end
            return
        end
        r.alive=alive -- Claim before native sinks; uncertain calls are not replayed.
        if alive then
            local orb,oi=component(a,"NS_Arena_ClarionCorp_Maelstrom_Orb");check()
            particle(a,"Cast",check);assert(same(a.NS_Arena_ClarionCorp_Maelstrom_Orb,oi),"Maelstrom orb replaced")
            orb:ResetSystem();check()
            if not d.valid(a.HealthBarWidget)and not d.valid(a.HealthBarComponent)then
                a:CreateHealthBarWidget()
                -- Retain scalar cleanup identity before a possible reentrant Stop.
                if d.valid(a.HealthBarWidget)and d.valid(a.HealthBarComponent)then
                    r.widget=id(a.HealthBarWidget);r.component=id(a.HealthBarComponent)
                    s.records[r.key]=r -- Stop may have run before the native create returned.
                end
                if not s.active then cleanupHealth(a,r);error(cancelled)end
                check();assert(ownedHealth(a,r),"Maelstrom authored health display failed")
                local _,pc=current(s.epoch,a,r.actor)
                assert(same(a.HealthBarWidget:GetOwningPlayer(),id(pc)),"Maelstrom widget local owner changed")
                s.healthCreates=s.healthCreates+1
            end
            assert(healthPresent(a,check),"Maelstrom health display unavailable")
            a:UpdateHealthBar();check();s.healthUpdates=s.healthUpdates+1
            audio(a,"spawn",nil,check)
            ambient(a,r,check)
        else
            particle(a,"End",check)
            cleanupHealth(a,r);check()
        end
        s.stateReturns=s.stateReturns+1
    end
    local function dispatch(event,value,instigator)
        if not s.active or s.busy then return end
        local a=unwrap(value);local epoch=s.epoch;local r;s.busy=true
        local ok,err=pcall(function()
            current(epoch,a);local ai=id(a);local key=ai.name.."|"..tostring(ai.address)
            r=s.records[key]
            if not r then assert(s.recordCount<2,"Maelstrom actor bound exceeded");r={key=key,actor=ai,disabled={}};s.records[key]=r;s.recordCount=s.recordCount+1 end
            if r.disabled[event]then return end
            local function check()return current(epoch,a,r.actor)end
            if event=="DestroyHealthBarWidget"then
                cleanupAmbient(a,r)
            elseif event=="SpawnHitEffects"then
                local effect,ei=component(a,"NS_Hit");check();effect:Activate(true);check()
                assert(same(a.NS_Hit,ei),"Maelstrom hit component replaced")
                local source=unwrap(instigator);if not d.valid(source)then source=nil end
                audio(a,"damaged",source,check);s.hitReturns=s.hitReturns+1
            else state(a,r,check)end
        end)
        s.busy=false
        if not ok then
            if err==cancelled then s.cancelled=s.cancelled+1
            else s.errors=s.errors+1;s.lastError=tostring(err);if r then r.disabled[event]=true end end
        end
    end
    function s.start()
        if s.active then return true end
        if s.busy then return false,"Maelstrom callback still active"end
        local ok,err=pcall(function()
            local w,pc=d.current();assert(d.valid(w)and d.valid(pc)and d.admitted(w,pc),"Maelstrom requires admitted Practice")
            local gs=w.GameState;local terrain=d.valid(gs)and gs.CurrentTerrainData or nil
            if w:GetFName():ToString()~="GameMapClarionCorp"or not d.valid(terrain)
                or terrain.StreamingId:ToString()~="MapClarionCorpProjectMaelstrom"then return end
            assert(next(s.records)==nil,"Maelstrom cleanup must finish before restart")
            s.world,s.pc,s.driver=id(w),id(pc),id(w.NetDriver);s.epoch=s.epoch+1;s.active=true;s.recordCount=0
            s.errors=0;s.cancelled=0;s.cleaned=0;s.zeroReturns=0;s.lastError=nil;s.stateReturns=0;s.hitReturns=0
            s.healthCreates=0;s.healthUpdates=0;s.particleReturns=0;s.particleCulled=0
            s.loopStarts=0;s.loopStops=0;s.timerStarts=0;s.timerStops=0
            current(s.epoch);d.loadClass(CLASS);current(s.epoch)
            for _,event in ipairs(EVENTS)do
                if not s.installed[event]then
                    local p=CLASS..":"..event;assert(not s.attempted[event],"Uncertain Maelstrom hook registration")
                    assert(d.valid(d.findObject(p)),"Maelstrom native callback unavailable")
                    s.attempted[event]=true;RegisterHook(p,function(a,v)dispatch(event,a,v)end);s.installed[event]=true;current(s.epoch)
                end
            end
            local found={}
            for _,raw in ipairs((d.findActors or FindAllOf)("HA_Maelstrom_C")or{})do
                local a=unwrap(raw);if d.valid(a)and pcall(current,s.epoch,a)then found[#found+1]=a end
            end
            current(s.epoch);assert(#found==1,"Maelstrom exact initial actor count differs")
            dispatch("OnRep_bIsAlive",found[1]);assert(s.active and s.errors==0,"Maelstrom initial sync failed: "..tostring(s.lastError))
        end)
        if not ok then s.stop();return false,tostring(err)end
        return true
    end
    function s.stop()
        s.active=false;s.epoch=s.epoch+1;local failures={}
        local ok,w=pcall(d.cleanupWorld)
        for k,r in pairs(s.records)do
            if not r.widget and not r.playing and not r.timer then s.records[k]=nil
            elseif ok and d.valid(w)and not same(w,s.world)then
                -- World teardown owns its timers/widgets; the returned Wwise ID
                -- is still ours and must be stopped independently of travel.
                r.timer=nil;r.widget=nil;r.component=nil
                local cleaned,problem=pcall(cleanupAmbient,nil,r)
                if cleaned then s.records[k]=nil else failures[#failures+1]=tostring(problem)end
            elseif ok and same(w,s.world)then
                local a=d.findObject(r.actor.path)
                if not same(a,r.actor)then
                    r.timer=nil;r.widget=nil;r.component=nil
                    local cleaned,problem=pcall(cleanupAmbient,nil,r)
                    if cleaned then s.records[k]=nil else failures[#failures+1]=tostring(problem)end
                else
                    local cleaned,problem=pcall(cleanupHealth,a,r)
                    if cleaned then s.records[k]=nil else failures[#failures+1]=tostring(problem)end
                end
            else failures[#failures+1]="Maelstrom cleanup world unavailable"end
        end
        return #failures==0,#failures>0 and table.concat(failures,"; ")or nil
    end
    function s.status()
        return {active=s.active,epoch=s.epoch,errors=s.errors or 0,lastError=s.lastError,cancelled=s.cancelled or 0,
            stateReturns=s.stateReturns or 0,hitReturns=s.hitReturns or 0,healthCreates=s.healthCreates or 0,
            healthUpdates=s.healthUpdates or 0,particleReturns=s.particleReturns or 0,cleaned=s.cleaned or 0,
            particleCulled=s.particleCulled or 0,
            loopStarts=s.loopStarts or 0,loopStops=s.loopStops or 0,
            timerStarts=s.timerStarts or 0,timerStops=s.timerStops or 0,
            zeroReturns=s.zeroReturns or 0,lastPlayingId=s.lastPlayingId}
    end
    return s
end
return M
