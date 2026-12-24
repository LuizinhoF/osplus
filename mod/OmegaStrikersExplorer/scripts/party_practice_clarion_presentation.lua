-- Clarion's exact host-skipped Bass Drop and Expanse actor presentation.
-- Native collisions, radius evolution, lifetime and map selection stay native.
local M={}
local BP="/Game/Prometheus/Blueprints/Gameplay/"
local LEVEL="/Game/Prometheus/Maps/GameMap/LevelActors/"
local HALO=LEVEL.."HV_ProjectExpanseHalo.HV_ProjectExpanseHalo_C"
local CENTER=BP.."HV_ProjectExpanse_Center.HV_ProjectExpanse_Center_C"
local ANIM="/Game/Prometheus/Maps/EnvironmentArt/Arenas/ClarionCorp/Meshes/Expense/ABP_Arena_ClarionCorp_Expanse.ABP_Arena_ClarionCorp_Expanse_C"
local MATERIAL="/Game/Prometheus/Maps/EnvironmentArt/Arenas/ClarionCorp/Materials/MI_Arena_ClarionCorp_VertexStampMap_Expense.MI_Arena_ClarionCorp_VertexStampMap_Expense"
local CORNERS={BP.."Terrain_ProjectThunderstruckCorner1.Terrain_ProjectThunderstruckCorner1_C",
    BP.."Terrain_ProjectThunderstruckCorner2.Terrain_ProjectThunderstruckCorner2_C"}
local AUDIO="/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C"
local AUDIO_FN="/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:"
local AK="/Script/AkAudio.Default__AkGameplayStatics"
local NIAGARA="/Script/Niagara.Default__NiagaraFunctionLibrary"
local CUES="/Game/WwiseAudio/Events/sfx/sfx_map_a/sfx_map_clarioncorp/"
local TEMPLATE="/Game/Prometheus/Maps/EnvironmentArt/Arenas/ClarionCorp/VFX/ExpanseHalo/NS_Arena_ClarionCorp_ExpanseHalo.NS_Arena_ClarionCorp_ExpanseHalo"
local function finite(n)return type(n)=="number"and n==n and math.abs(n)<math.huge end
local function unbox(x)if type(x)~="userdata"then return x end;local ok,v=pcall(function()return x:get()end);return ok and v or x end
local function id(o)return {address=o:GetAddress(),name=o:GetFullName(),path=o:GetFullName():match("^[^ ]+ (.+)$")}end
local function vec(v)v=unbox(v);assert(v and finite(v.X)and finite(v.Y)and finite(v.Z),"Clarion vector unavailable");return {X=v.X,Y=v.Y,Z=v.Z}end
function M.new(d)
    for _,k in ipairs({"current","cleanupWorld","admitted","valid","findObject","loadClass","invoke","name"})do
        assert(type(d[k])=="function","Clarion dependency missing: "..k)
    end
    local s={active=false,epoch=0,installed={},attempted={},records={},pulses={},busy=false}
    local cancelled={}
    local function same(o,i)return i and d.valid(o)and o:GetAddress()==i.address and o:GetFullName()==i.name end
    local function actorClass(a)return d.valid(a)and d.valid(a:GetClass())and a:GetClass():GetFullName():match("^[^ ]+ (.+)$")or nil end
    local function check(epoch,a,ending)
        if not s.active or s.epoch~=epoch then error(cancelled)end
        local w,p=d.current()
        if not same(w,s.world)or not same(p,s.pc)or not same(w.NetDriver,s.driver)
            or d.valid(w.NetDriver.ServerConnection)or not d.admitted(w,p)or not p:HasAuthority()
            or not p:IsLocalController()or not p:IsInPracticeGameMode()then error(cancelled)end
        local gs=w.GameState;local t=d.valid(gs)and gs.CurrentTerrainData or nil
        if not d.valid(t)or t.StreamingId:ToString()~=s.terrain then error(cancelled)end
        if a then
            local cls=actorClass(a)
            if not cls or not a:HasAuthority()or(not ending and a:IsActorBeingDestroyed())
                or(cls~=HALO and cls~=CENTER and cls~=CORNERS[1]and cls~=CORNERS[2])then error(cancelled)end
            if(cls==HALO or cls==CENTER)~=(s.terrain=="MapClarionCorpProjectExpanse")then error(cancelled)end
            local l=a:GetLevel()
            if not d.valid(l)or not same(l.OwningWorld,s.world)then error(cancelled)end
            if cls==HALO then
                if not same(l,id(w.PersistentLevel))then error(cancelled)end
            else
                local lib=d.findObject("/Script/Engine.Default__GameplayStatics")
                assert(d.valid(lib),"Clarion streaming library unavailable")
                local stream=d.invoke("/Script/Engine.GameplayStatics:GetStreamingLevel",lib,w,t.StreamingId)
                if not d.valid(stream)or not stream:IsLevelLoaded()or not stream:IsLevelVisible()
                    or stream:IsStreamingStatePending()or not same(stream:GetLoadedLevel(),id(l))then error(cancelled)end
            end
        end
        local fresh,pc=d.current()
        if not s.active or s.epoch~=epoch or not same(fresh,s.world)or not same(pc,s.pc)
            or not d.admitted(fresh,pc)then error(cancelled)end
        return w,p
    end
    local function component(a,field)
        local c=a[field]
        assert(d.valid(c)and same(c:GetOwner(),id(a))and same(c:GetWorld(),s.world),"Clarion component ownership differs: "..field)
        return c
    end
    local function library(path)local o=d.findObject(path);assert(d.valid(o),"Clarion resource unavailable: "..path);return o end
    local function pulseMesh(a)
        local list=a:K2_GetComponentsByClass(library("/Script/Engine.SkeletalMeshComponent"))
        assert(type(list)=="table"and #list<=16,"Expanse skeletal component result differs")
        local found
        for _,raw in ipairs(list)do
            local c=unbox(raw)
            if d.valid(c)and c:GetFName():ToString()=="SK_Arena_ClarionCorp_Expanse"then
                assert(not found and same(c:GetOwner(),id(a))and same(c:GetWorld(),s.world),"Expanse pulse mesh ownership differs")
                found=c
            end
        end
        assert(found,"Expanse pulse mesh unavailable");return found
    end
    local function retained(cls,expected,append,guard)
        assert(d.valid(cls)and cls:GetFullName():match("^[^ ]+ (.+)$")==expected,"Expanse pulse class differs")
        guard();local w=check(s.epoch)
        local lib=library("/Script/Engine.Default__GameplayStatics")
        local gi=d.invoke("/Script/Engine.GameplayStatics:GetGameInstance",lib,w)
        assert(d.valid(gi),"Expanse pulse GameInstance unavailable");local giId=id(gi);local ci=id(cls)
        local refs=gi.ReferencedObjects;local n=refs:GetArrayNum()
        assert(finite(n)and n%1==0 and n>=0 and n<4096,"Expanse class ledger unbounded")
        local present=false;for i=1,n do if same(unbox(refs[i]),ci)then present=true;break end end
        if not present then
            assert(append,"Expanse driver class is not retained by Practice")
            guard();assert(same(d.invoke("/Script/Engine.GameplayStatics:GetGameInstance",lib,w),giId),"Expanse GameInstance changed")
            refs[n+1]=cls;assert(refs:GetArrayNum()==n+1 and same(unbox(refs[n+1]),ci),"Expanse animation class retention failed")
        end
        guard();assert(same(d.invoke("/Script/Engine.GameplayStatics:GetGameInstance",lib,w),giId),"Expanse class owner changed")
        return ci
    end
    local function finishPulse(r)
        if not r.finishNeeded or r.finishing then return end
        local a=d.findObject(r.actor.path)
        if not same(a,r.actor)or a:IsActorBeingDestroyed()then r.finishNeeded=false;return end
        assert(actorClass(a)==CENTER and same(a:GetLevel().OwningWorld,r.world),"Expanse finish owner differs")
        local mesh=d.findObject(r.mesh.path);local anim=d.findObject(r.anim.path)
        if not same(mesh,r.mesh)or not same(mesh:GetOwner(),r.actor)or not same(mesh:GetWorld(),r.world)
            or not same(mesh:GetAnimInstance(),r.anim)or not same(anim,r.anim)
            or(r.material and not same(mesh:GetMaterial(0),r.material))then r.finishNeeded=false;return end
        -- This named authored tail owns Bump=false and a fresh slot-zero MID
        -- with Emissive_Opacity=0. It never advances the gameplay cooldown.
        r.finishing=true
        local ok,err=pcall(d.invoke,CENTER..":Timeline__FinishedFunc",a)
        r.finishing=nil;assert(ok,err);r.finishNeeded=false;s.pulseFinishes=s.pulseFinishes+1
    end
    local function cleanupPulse(r)
        local w=d.cleanupWorld();assert(d.valid(w),"Expanse pulse cleanup world unavailable")
        if not same(w,r.world)then return end
        local driver=r.driver and d.findObject(r.driver.path)or nil
        if same(driver,r.driver)then
            assert(same(driver:GetClass(),r.driverClass)and same(driver:GetOwner(),r.actor)
                and same(driver:GetLevel().OwningWorld,r.world),"Expanse pulse driver cleanup ownership differs")
            if not driver:IsActorBeingDestroyed()then driver:K2_DestroyActor()end
            assert(not d.valid(driver)or driver:IsActorBeingDestroyed(),"Expanse pulse driver did not retire")
        end
        r.driver=nil;finishPulse(r)
    end
    local function beginPulse(a,r,guard)
        assert(type(d.markerHelper)=="function","Expanse effects helper unavailable")
        local helper=d.markerHelper();guard();assert(d.valid(helper),"Expanse effects helper unavailable")
        local hp=actorClass(helper)
        assert(hp=="/Game/Mods/OSPlusPartyPracticeEffects/ModActor.ModActor_C"
            or hp=="/Game/Mods/OSPlusDebugPracticeEffects/ModActor.ModActor_C","Expanse effects helper class differs")
        local driverPath=hp:gsub("ModActor%.ModActor_C$","VisualScaleDriver.VisualScaleDriver_C")
        -- Helper/driver classes are retained at covered Practice admission.
        retained(helper:GetClass(),hp,false,guard)
        local cls=helper.VisualDriverClass;r.driverClass=retained(cls,driverPath,false,guard)
        local mesh=pulseMesh(a);local anim=mesh:GetAnimInstance()
        assert(d.valid(anim)and actorClass(anim)==ANIM,"Expanse authored animation instance differs")
        retained(anim:GetClass(),ANIM,true,guard)
        r.mesh,r.anim=id(mesh),id(anim);guard();r.finishNeeded=true;anim.Bump=true;guard()
        local material=d.invoke("/Script/Engine.PrimitiveComponent:CreateDynamicMaterialInstance",mesh,0,library(MATERIAL),d.name("None"))
        assert(d.valid(material),"Expanse pulse material creation failed")
        r.material=id(material);r.finishNeeded=true;guard()
        assert(same(mesh:GetMaterial(0),r.material),"Expanse pulse slot-zero material differs")
        local transform={Translation={X=0,Y=0,Z=0},Rotation={X=0,Y=0,Z=0,W=1},Scale3D={X=1,Y=1,Z=1}}
        local lib=library("/Script/Engine.Default__GameplayStatics");local w=check(s.epoch,a);guard()
        local driver=d.invoke("/Script/Engine.GameplayStatics:BeginDeferredActorSpawnFromClass",lib,w,cls,transform,1,a)
        assert(d.valid(driver),"Expanse pulse driver spawn failed");r.driver=id(driver);guard()
        assert(same(driver:GetClass(),r.driverClass)and same(driver:GetOwner(),r.actor)
            and same(driver:GetLevel().OwningWorld,r.world),"Expanse pulse driver owner differs")
        d.invoke("/Script/Engine.GameplayStatics:FinishSpawningActor",lib,driver,transform);guard()
        assert(same(driver,r.driver)and same(driver:GetClass(),r.driverClass)and same(driver:GetOwner(),r.actor),"Expanse pulse driver changed")
        local ok=d.invoke(driverPath..":ConfigureExpansePulse",driver,mesh,material);guard()
        assert(ok==true and same(driver,r.driver)and same(driver:GetClass(),r.driverClass)
            and same(driver:GetOwner(),r.actor)and same(mesh:GetMaterial(0),r.material)
            and driver.Active==true and driver.Mode==7
            and driver.PulseCompleted==false,"Expanse pulse driver rejected configuration")
        s.pulseStarts=s.pulseStarts+1
    end
    local function cue(project,suffix)
        local n="sfx_map_clarioncorp_project"..project.."_"..suffix
        return library(CUES.."sfx_map_clarioncorp_project"..project.."/"..n.."."..n)
    end
    local function stopLoop(r)
        if not r.playing or r.stopAttempted then return end
        local lib=library(AK)
        r.stopAttempted=true -- An uncertain dispatched stop must not be replayed.
        d.invoke("/Script/AkAudio.AkGameplayStatics:ExecuteActionOnPlayingIDFromAkStatics",lib,0,r.playing,300,0)
        r.playing=nil;s.loopStops=s.loopStops+1
    end
    local function cleanup(r)
        stopLoop(r)
        local w=d.cleanupWorld()
        assert(d.valid(w),"Clarion cleanup world unavailable")
        if not same(w,r.world)then return end
        local c=r.particle and d.findObject(r.particle.path)or nil
        if same(c,r.particle)then
            assert(same(c:GetWorld(),r.world)and same(c:GetOwner(),r.actor),"Clarion effect cleanup owner changed")
            c:K2_DestroyComponent(c)
            assert(not d.valid(c),"Clarion owned effect did not retire")
        end
    end
    local function audio(a,suffix,r,guard)
        local lib,event=library(AUDIO),cue("expanse",suffix)
        local point=vec(a:K2_GetActorLocation());local instigator=a:GetInstigator()
        if not d.valid(instigator)then instigator=nil end
        guard()
        local playing=d.invoke(AUDIO_FN.."AkEventLocation",lib,event,point,instigator,a)
        assert(finite(playing)and playing==math.floor(playing),"Clarion audio returned invalid ID")
        if suffix=="loop"and playing~=0 then r.playing=playing;s.loopStarts=s.loopStarts+1 end
        if playing==0 then s.audioZero=s.audioZero+1 end
        guard()
    end
    local function resize(a,r,guard)
        local radius=a.CurrentCollisionRadius
        assert(finite(radius)and radius>=0,"Expanse radius unavailable")
        local root=component(a,"NiagaraRoot")
        if r.radius==radius and same(root,r.root)then return end
        assert(same(root,r.root),"Expanse root changed")
        guard();root:SetWorldScale3D({X=radius/100,Y=radius/100,Z=1});guard()
        r.radius=radius;s.radiusUpdates=s.radiusUpdates+1
    end
    local function beginHalo(a,r,guard)
        if r.begun then s.duplicates=s.duplicates+1;return end
        r.begun=true
        -- A native/local listener that already owns this field is never replaced.
        if d.valid(a.ParticleRef)then r.native=true;return end
        local root=component(a,"NiagaraRoot");r.root=id(root)
        local radius=a.CurrentCollisionRadius;local minimum=a.MinimumRadius
        assert(finite(radius)and radius>=0 and finite(minimum)and minimum>0,"Expanse authored size unavailable")
        guard();root:SetWorldScale3D({X=radius/100,Y=radius/100,Z=1});guard()
        local c=d.invoke("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached",library(NIAGARA),library(TEMPLATE),root,d.name("None"),
            vec(a:K2_GetActorLocation()),{Pitch=0,Yaw=0,Roll=0},1,true,true,0,true)
        if not d.valid(c)then s.preculled=s.preculled+1;return end
        assert(same(c:GetOwner(),r.actor)and same(c:GetWorld(),s.world),"Expanse spawned effect owner differs")
        r.particle=id(c);guard()
        c:SetWorldScale3D({X=minimum*0.02,Y=minimum*0.02,Z=minimum*0.02});guard()
        c:SetColorParameter(d.name("TeamColor"),a.HaloOutlineColor);guard()
        a.ParticleRef=c;guard();assert(same(a.ParticleRef,r.particle),"Expanse effect publication failed")
        r.radius=radius;s.haloStarts=s.haloStarts+1
        audio(a,"activate",r,guard);audio(a,"loop",r,guard)
    end
    local function corner(a,other,guard)
        other=unbox(other)
        assert(d.valid(other)and same(other:GetLevel().OwningWorld,s.world),"Bass Drop hit target changed world")
        local c=component(a,"NS_HitVFX");guard();c:Activate(true);guard()
        local playing=d.invoke(AUDIO_FN.."AkEventActorWithInstigator",library(AUDIO),cue("thunderstruck","knockback"),other,other,a)
        assert(finite(playing),"Bass Drop audio returned no ID");guard();s.cornerHits=s.cornerHits+1
    end
    local function finishHalo(a,r,guard)
        stopLoop(r);audio(a,"ready",r,guard);cleanup(r);s.records[r.key]=nil;s.haloEnds=s.haloEnds+1
    end
    local function pulseComplete(raw)
        if not s.active or s.busy then return end
        local driver=unbox(raw);if not d.valid(driver)then return end
        local receipt
        for _,r in pairs(s.pulses)do if same(driver,r.driver)then receipt=r;break end end
        if not receipt then return end
        local r,epoch=receipt,s.epoch;s.busy=true
        local ok,err=pcall(function()
            local a=d.findObject(r.actor.path);check(epoch,a)
            assert(same(a,r.actor)and same(driver:GetClass(),r.driverClass)
                and same(driver:GetOwner(),r.actor)and same(driver:GetLevel().OwningWorld,r.world),"Expanse pulse completion owner differs")
            -- Only a class kept in native GI storage is read for private state.
            assert(driver.PulseCompleted==true and driver.Active==false and driver.Mode==7
                and driver.PulseCompletionCount==1,"Expanse pulse completion is not the native finished notification")
            assert(not r.completionConsumed,"Expanse pulse completion already consumed");r.completionConsumed=true
            r.driver=nil -- the completing native helper now owns its immediate self-destruction
            finishPulse(r);check(epoch,a);s.pulses[r.key]=nil;s.pulseCompletions=s.pulseCompletions+1
        end)
        s.busy=false
        if not ok then
            if err==cancelled then s.cancelled=s.cancelled+1 else s.errors=s.errors+1;s.lastError=tostring(err)end
            local cleaned,problem=pcall(cleanupPulse,r)
            if cleaned then s.pulses[r.key]=nil else s.lastError=tostring(problem)end
        end
    end
    local function dispatch(kind,raw,arg)
        if kind=="pulse_complete"then pulseComplete(raw);return end
        if not s.active or s.busy then return end
        local a=unbox(raw);local cls=actorClass(a)
        if cls~=HALO and cls~=CENTER and cls~=CORNERS[1]and cls~=CORNERS[2]then return end
        local epoch=s.epoch;local r,pulse;s.busy=true
        local ok,err=pcall(function()
            check(epoch,a,kind=="end")
            local ai=id(a);local key=ai.name.."|"..ai.address
            local function guard()check(epoch,a,kind=="end");if not same(a,ai)then error(cancelled)end end
            if kind=="corner"then corner(a,arg,guard);return end
            if kind=="halo_destroyed"then
                -- Native center binds this authored delegate to its exact halo.
                -- Actor::Destroyed broadcasts before MarkAsGarbage, so this
                -- retiring actor is still natively valid (but is destroying).
                if cls~=CENTER then return end
                local halo=unbox(arg)
                if actorClass(halo)~=HALO then return end
                local hi=id(halo);local haloKey=hi.name.."|"..hi.address
                local receipt=s.records[haloKey]
                if not receipt or receipt.native or receipt.failed or not same(halo,receipt.actor)then return end
                -- This is the first product read of this native BP field. Keep
                -- its exact loaded class alive before creating a descriptor.
                retained(a:GetClass(),CENTER,true,guard)
                local function endingGuard()
                    guard();check(epoch,halo,true)
                    assert(same(halo,receipt.actor)and same(a.CurrentExpandingHalo,receipt.actor),
                        "Expanse destroyed halo differs from center receipt")
                end
                endingGuard();r=receipt;finishHalo(halo,r,endingGuard);return
            end
            if cls==CENTER then
                pulse=s.pulses[key]
                if kind=="pulse_begin"then
                    if pulse then s.duplicates=s.duplicates+1;return end
                    local count=0;for _ in pairs(s.pulses)do count=count+1 end
                    assert(count<2,"Expanse center pulse bound exceeded")
                    pulse={actor=ai,world=s.world,key=key};s.pulses[key]=pulse
                    beginPulse(a,pulse,guard)
                elseif(kind=="pulse_end"or kind=="end")and pulse then cleanupPulse(pulse);s.pulses[key]=nil end
                return
            end
            r=s.records[key]
            if kind=="begin"then
                if not r then
                    for k,v in pairs(s.records)do if not same(d.findObject(v.actor.path),v.actor)then cleanup(v);s.records[k]=nil end end
                    local count=0;for _ in pairs(s.records)do count=count+1 end;assert(count<16,"Expanse active actor bound exceeded")
                    r={actor=ai,world=s.world,key=key};s.records[key]=r
                end
                beginHalo(a,r,guard);return
            end
            if not r or r.native or r.failed then return end
            if kind=="end"then
                finishHalo(a,r,guard)
            elseif kind=="radius"and r.particle then resize(a,r,guard)
            elseif kind=="rtpc"and r.playing then
                local value=a.CurrentRTCP;assert(finite(value),"Expanse audio radius unavailable")
                if r.rtpc~=value then
                    guard();d.invoke("/Script/AkAudio.AkGameplayStatics:SetRTPCValue",library(AK),
                        library("/Game/WwiseAudio/Game_Parameters/Default_Work_Unit/cha/cha_atlas_expanse_radius.cha_atlas_expanse_radius"),value,0,a,d.name("None"))
                    guard();r.rtpc=value;s.rtpcUpdates=s.rtpcUpdates+1
                end
            elseif kind=="hit"then
                local template=a.HitVFX;assert(d.valid(template),"Expanse hit template unavailable");guard()
                d.invoke("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAtLocation",library(NIAGARA),a,template,vec(arg),
                    {Pitch=0,Yaw=0,Roll=0},{X=1,Y=1,Z=1},true,true,0,true);guard();s.haloHits=s.haloHits+1
            end
        end)
        s.busy=false
        if not ok then
            if pulse then
                s.pulses[pulse.key]=pulse -- recover a resource returned after reentrant Stop
                local cleaned,problem=pcall(cleanupPulse,pulse)
                if cleaned then s.pulses[pulse.key]=nil else s.lastError=tostring(problem)end
            end
            if err==cancelled then
                s.cancelled=s.cancelled+1
                -- Stop can run inside a native spawn/audio call before its
                -- returned resource exists. Recover its late scalar receipt.
                if r and (not s.active or s.epoch~=epoch)then
                    s.records[r.key]=r
                    local cleaned,problem=pcall(cleanup,r)
                    if cleaned then s.records[r.key]=nil else s.lastError=tostring(problem)end
                end
            else s.errors=s.errors+1;s.lastError=tostring(err);if r then r.failed=true;pcall(cleanup,r)end end
        end
    end
    function s.start()
        if s.active then return true end
        if s.busy then return false,"Clarion callback still active"end
        if next(s.records)or next(s.pulses)then local ok,err=s.stop();if not ok then return false,err end end
        local ok,err=pcall(function()
            local w,p=d.current();assert(d.valid(w)and d.valid(p)and d.admitted(w,p),"Clarion presentation requires admitted Practice")
            local t=d.valid(w.GameState)and w.GameState.CurrentTerrainData or nil
            if w:GetFName():ToString()~="GameMapClarionCorp"or not d.valid(t)then return end
            local terrain=t.StreamingId:ToString()
            if terrain~="MapClarionCorpProjectExpanse"and terrain~="MapClarionCorpProjectThunderstruck"then return end
            s.world,s.pc,s.driver=id(w),id(p),id(w.NetDriver);s.terrain=terrain;s.active=true;s.epoch=s.epoch+1
            local startingEpoch=s.epoch
            for _,k in ipairs({"errors","cancelled","haloStarts","haloEnds","haloHits","cornerHits","radiusUpdates","rtpcUpdates","loopStarts","loopStops","audioZero","preculled","duplicates"})do s[k]=0 end
            s.pulseStarts,s.pulseFinishes,s.pulseCompletions=0,0,0
            s.lastError=nil;check(s.epoch)
            local routes={}
            if terrain=="MapClarionCorpProjectExpanse"then
                d.loadClass(HALO);check(startingEpoch);d.loadClass(CENTER);check(startingEpoch)
                routes={{HALO..":ReceiveBeginPlay","begin"},{HALO..":OnRep_CurrentCollisionRadius","radius"},
                    {HALO..":OnRep_CurrentRTCP","rtpc"},{HALO..":Play Hit Effects","hit"},{"/Script/Engine.Actor:ReceiveDestroyed","end"},
                    {CENTER..":TurnOnVFX","pulse_begin"},{CENTER..":TurnOffVFX","pulse_end"},
                    {CENTER..":HaloDestroyed","halo_destroyed"}}
                assert(type(d.markerHelper)=="function","Expanse effects helper unavailable")
                local helper=d.markerHelper();check(startingEpoch);assert(d.valid(helper),"Expanse effects helper unavailable")
                local hp=actorClass(helper)
                assert(hp=="/Game/Mods/OSPlusPartyPracticeEffects/ModActor.ModActor_C"
                    or hp=="/Game/Mods/OSPlusDebugPracticeEffects/ModActor.ModActor_C","Expanse effects helper class differs")
                retained(helper:GetClass(),hp,false,function()check(startingEpoch)end)
                local driverPath=hp:gsub("ModActor%.ModActor_C$","VisualScaleDriver.VisualScaleDriver_C")
                retained(helper.VisualDriverClass,driverPath,false,function()check(startingEpoch)end)
                routes[#routes+1]={driverPath..":OSPlus_ExpansePulseFinished","pulse_complete"}
            else for _,cls in ipairs(CORNERS)do d.loadClass(cls);routes[#routes+1]={cls..":Play Hit VFX","corner"}end end
            for _,route in ipairs(routes)do
                if not s.installed[route[1]]then
                    assert(not s.attempted[route[1]],"Uncertain Clarion hook registration")
                    assert(d.valid(d.findObject(route[1])),"Clarion callback unavailable: "..route[1]);check(s.epoch)
                    s.attempted[route[1]]=true;RegisterHook(route[1],function(a,b)dispatch(route[2],a,b)end);s.installed[route[1]]=true
                    check(startingEpoch)
                end
            end
        end)
        if not ok then s.stop();return false,tostring(err)end
        return true
    end
    function s.stop()
        s.active=false;s.epoch=s.epoch+1;local errors={}
        for key,r in pairs(s.pulses)do local ok,e=pcall(cleanupPulse,r);if ok then s.pulses[key]=nil else errors[#errors+1]=tostring(e)end end
        for key,r in pairs(s.records)do local ok,e=pcall(cleanup,r);if ok then s.records[key]=nil else errors[#errors+1]=tostring(e)end end
        return #errors==0,table.concat(errors,"; ")
    end
    function s.status()
        local out={active=s.active,terrain=s.terrain,error=s.lastError}
        for _,k in ipairs({"errors","cancelled","haloStarts","haloEnds","haloHits","cornerHits","radiusUpdates","rtpcUpdates","loopStarts","loopStops","audioZero","preculled","duplicates"})do out[k]=s[k]end
        out.pulseStarts,out.pulseFinishes,out.pulseCompletions=s.pulseStarts or 0,s.pulseFinishes or 0,s.pulseCompletions or 0
        return out
    end
    return s
end
return M
