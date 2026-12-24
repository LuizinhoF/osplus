-- Inky's native authority branches retain gameplay but skip local presentation.
-- Source: terrain-r32/arena-audit. No BeginPlay/gameplay replay, Tick hook or timer.
local M={}
local ROOT="/Game/Prometheus/Maps/GameMap/LevelActors/"
local PAD=ROOT.."GTV_ActivationPad.GTV_ActivationPad_C"
local BLAST=ROOT.."GTV_SummerSplashBlast.GTV_SummerSplashBlast_C"
local CORE="/Game/Prometheus/Blueprints/Core/Rock_Base.Rock_Base_C"
local ART="/Game/Prometheus/Maps/EnvironmentArt/Arenas/SummerSplash/"
local MATERIAL=ART.."Materials/M_Indicator_SummerSplash_WaterJet.M_Indicator_SummerSplash_WaterJet"
local PIPE=ART.."Materials/MI_Arena_SummerSplash_WaterJet_Pipe.MI_Arena_SummerSplash_WaterJet_Pipe"
local GAMEPLAY="/Script/Engine.Default__GameplayStatics"
local STREAM="/Script/Engine.GameplayStatics:GetStreamingLevel"
local AUDIO="/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C"
local CUE="/Game/WwiseAudio/Events/sfx/sfx_map_a/sfx_map_summersplash/"
local AK="/Script/AkAudio.Default__AkGameplayStatics"
local STOP="/Script/AkAudio.AkGameplayStatics:ExecuteActionOnPlayingIDFromAkStatics"
local EVENTS={
    {key="pad",class=PAD,name="OnRep_Enabled"},
    {key="cooldown",class=PAD,name="OnRep_OnCooldown"},
    {key="recharge",class=PAD,name="OnRep_ServerRechargeTimeRemaining"},
    {key="blast",class=BLAST,name="OnRep_Enabled"},
    {key="warning",class=BLAST,name="ShowIndicator_Implementation"},
    {key="overlap",class=BLAST,name="ReceiveActorBeginOverlap"},
    {key="overlap",class=BLAST,name="ReceiveActorEndOverlap"},
}
local function unwrap(x)
    if type(x)~="userdata"then return x end
    local ok,v=pcall(function()return x:get()end);return ok and v or x
end
local function finite(x)return type(x)=="number"and x==x and math.abs(x)<math.huge end
local function id(x)return {address=x:GetAddress(),name=x:GetFullName(),path=x:GetFullName():match("^[^ ]+ (.+)$")}end
local function number(x)assert(finite(x),"Splash scalar is not finite");return x end
local function vector(x)return {X=number(x.X),Y=number(x.Y),Z=number(x.Z)}end
local function rotation(x)return {Pitch=number(x.Pitch),Yaw=number(x.Yaw),Roll=number(x.Roll)}end

function M.new(d)
    for _,k in ipairs({"current","cleanupWorld","admitted","valid","findObject","loadClass","invoke","name","markerHelper"})do
        assert(type(d[k])=="function","Splash dependency missing: "..k)
    end
    local s={active=false,epoch=0,busy=false,installed={},attempted={},records={},loops={}}
    local cancelled={}
    local function same(x,i)return i and d.valid(x)and x:GetAddress()==i.address and x:GetFullName()==i.name end
    local function unchangedRecharge(a,epoch)
        if not d.valid(a)then return false end
        local key=a:GetFullName().."|"..tostring(a:GetAddress())
        local r=s.rechargeRendered[key]
        return r and r.epoch==epoch and same(a,r.actor)
            and a.Enabled==r.enabled and a.OnCooldown==true and a.IsActivating==r.activating
            and a.Cooldown==r.cooldown and a.ActivationDelay==r.delay and a.CurrentLifeTime==r.remaining
            and same(a.SM_RechargeTimer,r.timer) and same(a.SM_ActivationPad,r.mesh)
            and s.active and s.epoch==epoch and s.rechargeRevision==r.revision,key
    end
    local function current(epoch,actor,class,actorId)
        if not s.active or s.epoch~=epoch then error(cancelled)end
        local world,pc=d.current()
        if not same(world,s.world)or not same(pc,s.pc)or not same(world.NetDriver,s.driver)
            or d.valid(world.NetDriver.ServerConnection)or not d.admitted(world,pc)
            or not pc:HasAuthority()or not pc:IsLocalController()or not pc:IsInPracticeGameMode()
            or world:GetFName():ToString()~="GameMapSummerSplash"then error(cancelled)end
        if actor then
            if not d.valid(actor)or actor:IsActorBeingDestroyed()or not actor:HasAuthority()
                or (actorId and not same(actor,actorId))or not d.valid(actor:GetClass())
                or actor:GetClass():GetFullName()~="BlueprintGeneratedClass "..class then error(cancelled)end
            -- Placed actors' UE4SS GetWorld can name a vestigial asset world.
            local level=actor:GetLevel()
            if not d.valid(level)or not same(level.OwningWorld,s.world)then error(cancelled)end
            local gs=world.GameState;local terrain=d.valid(gs)and gs.CurrentTerrainData or nil
            if not d.valid(terrain)or terrain.StreamingId:ToString()~="MapSummerSplash"then error(cancelled)end
            local levelId,gsId,terrainId=id(level),id(gs),id(terrain)
            local lib=d.findObject(GAMEPLAY);assert(d.valid(lib),"Splash streaming library unavailable")
            local stream=d.invoke(STREAM,lib,world,terrain.StreamingId)
            if not d.valid(stream)or not stream:IsLevelLoaded()or not stream:IsLevelVisible()
                or stream:IsStreamingStatePending()or not same(stream:GetLoadedLevel(),levelId)
                or not same(actor:GetLevel(),levelId)or not same(level.OwningWorld,s.world)
                or not same(world.GameState,gsId)or not same(gs.CurrentTerrainData,terrainId)then error(cancelled)end
        end
        local w,p=d.current()
        if not s.active or s.epoch~=epoch or not same(w,s.world)or not same(p,s.pc)
            or not same(w.NetDriver,s.driver)or d.valid(w.NetDriver.ServerConnection)
            or not d.admitted(w,p)or not p:HasAuthority()or not p:IsLocalController()or not p:IsInPracticeGameMode()
            or(actor and(not d.valid(actor)or actor:IsActorBeingDestroyed()or not actor:HasAuthority()
                or(actorId and not same(actor,actorId))or not d.valid(actor:GetClass())
                or actor:GetClass():GetFullName()~="BlueprintGeneratedClass "..class))then error(cancelled)end
        return w,p
    end
    local function component(a,field)
        local c=a[field]
        assert(d.valid(c)and same(c:GetOwner(),id(a))and same(c:GetWorld(),s.world),"Splash component ownership: "..field)
        return c,id(c)
    end
    local function record(a)
        local i=id(a);local key=i.name.."|"..tostring(i.address)
        if not s.records[key]then
            assert(s.recordCount<16,"Splash actor receipt bound exceeded")
            s.records[key]={key=key,actor=i,class=a:GetClass():GetFullName(),disabled={}};s.recordCount=s.recordCount+1
        end
        return s.records[key]
    end
    local function stopLoop(r)
        local playing=r.playing
        if not playing or not s.loops[playing]then return end
        local lib=d.findObject(AK);assert(d.valid(lib),"Splash Wwise stop unavailable")
        r.playing=nil;s.loops[playing]=nil -- Never repeat an uncertain dispatched Wwise operation.
        d.invoke(STOP,lib,0,playing,500,6)
        s.cleaned=s.cleaned+1
    end
    local function audio(a,field,cue,check,r,loop)
        local c,ci=component(a,field);local p=vector(c:K2_GetComponentLocation());check()
        assert(same(a[field],ci),"Splash audio component changed")
        local event=d.findObject(CUE..cue.."."..cue);local lib=d.findObject(AUDIO)
        assert(d.valid(event)and d.valid(lib),"Splash audio asset unavailable");check()
        local playing=d.invoke("/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:AkEventLocation",lib,event,p,nil,a)
        assert(finite(playing)and playing==math.floor(playing),"Splash audio returned no ID")
        s.lastPlayingId=playing;if playing==0 then s.zeroReturns=s.zeroReturns+1 end
        if loop and playing~=0 then r.playing=playing;s.loops[playing]=true;s.records[r.key]=r end
        if not s.active then if loop then stopLoop(r)end;error(cancelled)end
        check()
    end
    local function color(a,pc)
        local ps=pc.PlayerState
        assert(d.valid(ps)and ps:IsLocalPlayer()and ps:HasAuthority()and same(ps:GetOwner(),s.pc),"Splash local PlayerState unavailable")
        local team,ally=ps.AssignedTeam,a.AllyTeam
        assert((team==1 or team==2)and(ally==1 or ally==2),"Splash team is not assigned")
        return team==ally and {R=0,G=3.839984893798828,B=4,A=1}or{R=5,G=0,B=0,A=1},ps
    end
    local function coreOverlay(check)
        local world=current(s.epoch);local gs=world.GameState;local core=d.valid(gs)and gs.CurrentRock or nil
        if not d.valid(core)or core:IsActorBeingDestroyed()then return end
        if not d.valid(core:GetClass())or core:GetClass():GetFullName()~="BlueprintGeneratedClass "..CORE
            or not core:HasAuthority()or not same(core:GetWorld(),s.world)then return end
        local coreId=id(core);local overlay,overlayId=component(core,"OverlayMesh")
        local gsId=id(gs)
        -- Reacquire only event-observed blast identities, then ask the native
        -- overlap predicate. No global inventory or owning TArray marshaling.
        local hidden=true
        for _,r in pairs(s.records)do
            if r.class=="BlueprintGeneratedClass "..BLAST then
                local a=d.findObject(r.actor.path)
                if same(a,r.actor)then
                    current(s.epoch,a,BLAST,r.actor)
                    if a.Enabled==true and a:IsOverlappingActor(core)then hidden=false;break end
                end
            end
        end
        check();assert(same(world.GameState,gsId)and same(gs.CurrentRock,coreId)
            and same(core.OverlayMesh,overlayId),"Splash Core changed during overlap query")
        if overlay.bHiddenInGame~=hidden then overlay:SetHiddenInGame(hidden,false);check();s.overlayReturns=s.overlayReturns+1 end
    end
    local function pad(a,r,check,key)
        assert(type(a.Enabled)=="boolean"and type(a.OnCooldown)=="boolean", "Splash pad state unavailable")
        local enabled,cooldown=a.Enabled,a.OnCooldown
        if key=="recharge"and not cooldown then return end
        local mesh,mi=component(a,"SM_ActivationPad");local timer,ti=component(a,"SM_RechargeTimer")
        check()
        if key~="recharge"then
            local world,pc=current(s.epoch,a,PAD,r.actor);local ps=pc.PlayerState
            assert(d.valid(ps)and (ps.AssignedTeam==1 or ps.AssignedTeam==2),"Splash pad local team unavailable")
            local affected=a.AffectedTeams;local count=type(affected)=="table"and#affected or affected:GetArrayNum()
            assert(finite(count)and count>=0 and count<=2,"Splash affected-team count invalid")
            local ally=false;for i=1,count do if unwrap(affected[i])==ps.AssignedTeam then ally=true end end
            local suffix=ally and "Blue"or"Red";local n="SM_Arena_SummerSplash_Button_"..suffix
            local asset=d.findObject(ART.."Meshes/"..n.."."..n);assert(d.valid(asset),"Splash pad mesh unavailable")
            check();assert(same(a.SM_ActivationPad,mi)and same(a.SM_RechargeTimer,ti),"Splash pad components changed")
            mesh:SetStaticMesh(asset);check();mesh:SetVisibility(enabled,false);check()
            timer:SetVisibility(cooldown and not enabled,false);check()
        end
        if key=="cooldown"and cooldown then
            number(a.Cooldown);a.CurrentLifeTime=a.Cooldown;check()
        end
        if cooldown then
            local epoch,revision=s.epoch,s.rechargeRevision
            local activating,delay,total,remaining=a.IsActivating,a.ActivationDelay,a.Cooldown,a.CurrentLifeTime
            local duration=activating and delay or total
            assert(finite(duration)and duration>0 and finite(remaining),"Splash recharge duration invalid")
            local function intact()
                if a.Enabled~=enabled or a.OnCooldown~=cooldown or a.IsActivating~=activating
                    or a.ActivationDelay~=delay or a.Cooldown~=total or a.CurrentLifeTime~=remaining
                    or not same(a.SM_RechargeTimer,ti)or not same(a.SM_ActivationPad,mi)
                    or not same(timer:GetOwner(),r.actor)or not same(timer:GetWorld(),s.world)
                    or not s.active or s.epoch~=epoch or s.rechargeRevision~=revision then error(cancelled)end
            end
            local value=remaining/duration;check();intact()
            timer:SetScalarParameterValueOnMaterials(d.name("Dissolve"),value);check();intact()
            if key=="recharge"then
                -- Two native pads can count down together. Store only scalar
                -- identities and successful inputs, bounded by existing records.
                s.rechargeRendered[r.key]={epoch=epoch,revision=revision,actor=r.actor,timer=ti,mesh=mi,
                    enabled=enabled,activating=activating,delay=delay,cooldown=total,remaining=remaining}
            end
        end
        s.padReturns=s.padReturns+1
    end
    local function warning(a,r,check,duration)
        duration=number(unwrap(duration));assert(duration>0 and duration<=60,"Splash warning duration invalid")
        if r.warning then s.duplicates=s.duplicates+1;return end
        local _,pc=current(s.epoch,a,BLAST,r.actor);local c,ps=color(a,pc)
        local box,bi=component(a,"BoxCollision");local vfx,vi=component(a,"VFX_Channeling")
        local cannon,ci=component(a,"SK_SummerSplash_Cannon")
        local mesh=a.IndicatorMeshOverride;assert(d.valid(mesh),"Splash indicator mesh unavailable")
        local meshId=id(mesh);local bounds=mesh:GetBounds();local extent=vector(bounds.BoxExtent);check()
        local point=vector(box:K2_GetComponentLocation());point.Z=point.Z-4;check()
        local angle=rotation(a:K2_GetActorRotation());check()
        local warningTime=number(a.WarningTme);assert(warningTime>=0 and warningTime<=60,"Splash warning time invalid")
        local mat=d.findObject(MATERIAL);assert(d.valid(mat),"Splash indicator material unavailable")
        local helper=d.markerHelper();assert(d.valid(helper),"Splash typed marker helper unavailable")
        local hi=id(helper);local serial
        local function intact()
            check();assert(same(d.markerHelper(),hi)and same(a.BoxCollision,bi)and same(a.VFX_Channeling,vi)
                and same(a.SK_SummerSplash_Cannon,ci)and same(a.IndicatorMeshOverride,meshId),"Splash warning dependency changed")
        end
        intact();r.warning=true -- Claim before native render; never repeat an uncertain marker.
        local ok,err=pcall(function()
            helper:OSPlus_SharedMarkerBegin(ps);serial=helper.SharedMarkerSerial
            assert(finite(serial)and serial>0 and serial==math.floor(serial)and helper.SharedMarkerSucceeded==true,"Splash marker begin rejected")
            intact();helper:OSPlus_SharedMarkerAddColor(serial,d.name("Color"),c)
            assert(helper.SharedMarkerSucceeded==true,"Splash marker color rejected");intact()
            local before=helper.SharedMarkerReturns;assert(finite(before),"Splash marker counter unavailable")
            helper:OSPlus_SharedMarkerCommit(serial,point,angle,0,extent,duration+warningTime,0,mat,ps,mesh,false,false)
            assert(helper.SharedMarkerSucceeded==true and helper.SharedMarkerReturns==before+1,"Splash marker dispatch rejected")
            intact();s.markerReturns=s.markerReturns+1
        end)
        if serial and d.valid(helper)and same(helper,hi)then
            local clean,problem=pcall(function()helper:OSPlus_SharedMarkerAbort(serial)end)
            if not clean and ok then ok=false;err=problem end
        end
        if not ok then error(err,0)end
        intact();vfx:Activate(true);intact()
        local anim=cannon:GetAnimInstance();intact()
        if d.valid(anim)then
            assert(anim:GetClass():GetFullName()=="AnimBlueprintGeneratedClass "..ART.."Meshes/ABP_SummerSplash_Cannon.ABP_SummerSplash_Cannon_C","Splash cannon animation differs")
            anim.WarningTime=warningTime;intact();anim.Shoot=true;intact()
            audio(a,"VFX_Channeling","sfx_map_summersplash_cannon_charge",check,r,false)
        end
        s.warningReturns=s.warningReturns+1
    end
    local function blast(a,r,check)
        assert(type(a.Enabled)=="boolean","Splash blast state unavailable")
        local enabled=a.Enabled;local visuals,vi=component(a,"WaterJetVisuals")
        local cannon,ci=component(a,"SK_SummerSplash_Cannon")
        local outline,oi=component(a,"SM_VFX_Arena_SummerSplash_WaterJet_Jet_Outline")
        if r.enabled==enabled and same(visuals,r.visual)and same(cannon,r.cannon)and same(outline,r.outline)then s.duplicates=s.duplicates+1;return end
        local _,pc=current(s.epoch,a,BLAST,r.actor);local tint=color(a,pc)
        local material=d.findObject(PIPE);assert(d.valid(material),"Splash pipe material unavailable");check()
        r.enabled=enabled;r.visual=vi;r.cannon=ci;r.outline=oi;r.warning=nil
        local function intact()
            check();assert(a.Enabled==enabled and same(a.WaterJetVisuals,vi)and same(a.SK_SummerSplash_Cannon,ci)
                and same(a.SM_VFX_Arena_SummerSplash_WaterJet_Jet_Outline,oi),"Splash blast changed during render")
        end
        intact();visuals:SetVisibility(enabled,true);intact()
        if enabled then
            a:StartBlastAnimation();intact() -- Authored cosmetic timeline only.
            audio(a,"VFX_Channeling","sfx_map_summersplash_cannon_fire",intact,r,false)
            stopLoop(r);intact()
            audio(a,"SM_VFX_Arena_SummerSplash_WaterJet_Foam","sfx_map_summersplash_cannon_loop",intact,r,true)
        else
            local anim=cannon:GetAnimInstance();intact()
            if d.valid(anim)then
                assert(anim:GetClass():GetFullName()=="AnimBlueprintGeneratedClass "..ART.."Meshes/ABP_SummerSplash_Cannon.ABP_SummerSplash_Cannon_C","Splash cannon animation differs")
                anim.Shoot=false;intact()
            end
            stopLoop(r);intact()
        end
        local dynamic=cannon:CreateDynamicMaterialInstance(2,material,d.name("None"));intact()
        assert(d.valid(dynamic),"Splash pipe material creation failed")
        dynamic:SetScalarParameterValue(d.name("Water"),enabled and 1 or 0);intact()
        outline:SetVectorParameterValueOnMaterials(d.name("Color"),{X=tint.R,Y=tint.G,Z=tint.B});intact()
        coreOverlay(intact);s.blastReturns=s.blastReturns+1
    end
    local function dispatch(route,value,arg)
        if not s.active then return end
        if route.key=="pad"or route.key=="cooldown"then
            s.rechargeRendered={};s.rechargeRevision=s.rechargeRevision+1
        end
        if s.busy then return end
        local a=unwrap(value);local epoch=s.epoch;local r
        s.busy=true
        local ok,err=pcall(function()
            if route.key=="recharge"then
                local unchanged,key=unchangedRecharge(a,epoch)
                if unchanged then return end
                if key then s.rechargeRendered[key]=nil end
            end
            current(epoch,a,route.class)
            -- Native authority Tick emits this only for its active timers.
            -- First or changed input still requires full fresh admission.
            if route.key=="recharge"and a.OnCooldown~=true then return end
            r=record(a)
            if r.disabled[route.key]then return end
            local function check()return current(epoch,a,route.class,r.actor)end
            s.observed[route.key]=(s.observed[route.key]or 0)+1
            if route.key=="warning"then warning(a,r,check,arg)
            elseif route.key=="blast"then blast(a,r,check)
            elseif route.key=="overlap"then coreOverlay(check)
            else pad(a,r,check,route.key)end
        end)
        s.busy=false
        if not ok then
            if err==cancelled then s.cancelled=s.cancelled+1
            else
                s.errors=s.errors+1;s.lastError=tostring(err)
                if r then r.disabled[route.key]=true;pcall(stopLoop,r)end
            end
        end
    end
    function s.start()
        if s.active then return true end
        if s.busy then return false,"Splash callback still active"end
        local ok,err=pcall(function()
            local world,pc=d.current()
            assert(d.valid(world)and d.valid(pc)and d.admitted(world,pc),"Splash requires admitted Practice")
            -- Loading or inspecting unrelated arena actors is unnecessary.
            if world:GetFName():ToString()~="GameMapSummerSplash"then return end
            assert(next(s.loops)==nil,"Splash audio cleanup must finish before restart")
            s.world,s.pc,s.driver=id(world),id(pc),id(world.NetDriver);s.epoch=s.epoch+1
            s.records={};s.loops={};s.recordCount=0;s.observed={};s.errors=0;s.cancelled=0;s.duplicates=0;s.cleaned=0
            s.rechargeRendered={};s.rechargeRevision=0
            s.padReturns=0;s.blastReturns=0;s.warningReturns=0;s.markerReturns=0;s.overlayReturns=0;s.zeroReturns=0;s.lastError=nil
            s.active=true;current(s.epoch)
            d.loadClass(PAD);current(s.epoch);d.loadClass(BLAST);current(s.epoch)
            for _,route in ipairs(EVENTS)do
                local path=route.class..":"..route.name
                if not s.installed[path]then
                    assert(not s.attempted[path],"Uncertain splash hook registration; restart required")
                    assert(d.valid(d.findObject(path)),"Splash authored event unavailable")
                    s.attempted[path]=true;RegisterHook(path,function(a,v)dispatch(route,a,v)end);s.installed[path]=true
                    current(s.epoch)
                end
            end
            -- Map-ready catch-up only. Native BeginPlay may precede admission.
            -- Validate both complete authored sets before the first display write.
            local initial={}
            for _,route in ipairs({EVENTS[1],EVENTS[4]})do
                local found={}
                local short=route.class:match("%.(.+)$")
                for _,raw in ipairs((d.findActors or FindAllOf)(short)or{})do
                    local a=unwrap(raw)
                    if d.valid(a)then
                        local accepted=pcall(current,s.epoch,a,route.class)
                        if accepted then found[#found+1]=a end
                    end
                end
                current(s.epoch)
                assert(#found==2,"Splash initial actor count differs: "..short)
                for _,a in ipairs(found)do initial[#initial+1]={actor=a,route=route}end
            end
            for _,row in ipairs(initial)do
                current(s.epoch,row.actor,row.route.class)
                dispatch(row.route,row.actor)
                assert(s.active and s.errors==0,"Splash initial display sync failed: "..tostring(s.lastError))
            end
        end)
        if not ok then s.stop();return false,tostring(err)end
        return true
    end
    function s.stop()
        s.active=false;s.epoch=s.epoch+1;s.rechargeRendered={}
        local failures={}
        for key,r in pairs(s.records)do
            local ok,err=pcall(stopLoop,r)
            if ok then s.records[key]=nil else failures[#failures+1]=tostring(err)end
        end
        if next(s.records)==nil then s.recordCount=0 end
        return #failures==0,#failures>0 and table.concat(failures,"; ")or nil
    end
    function s.status()
        local loops=0;for _ in pairs(s.loops)do loops=loops+1 end
        return {active=s.active,epoch=s.epoch,errors=s.errors or 0,lastError=s.lastError,loops=loops,
            padReturns=s.padReturns or 0,blastReturns=s.blastReturns or 0,warningReturns=s.warningReturns or 0,
            markerReturns=s.markerReturns or 0,overlayReturns=s.overlayReturns or 0,cleaned=s.cleaned or 0,
            duplicates=s.duplicates or 0,cancelled=s.cancelled or 0,zeroReturns=s.zeroReturns or 0,lastPlayingId=s.lastPlayingId}
    end
    return s
end
return M
