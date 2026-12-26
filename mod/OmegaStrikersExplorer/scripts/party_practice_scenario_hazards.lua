-- Explicit arena-phase snapshots. The coordinator owns native world pause:
-- restoring and releasing clocks while gameplay is advancing is forbidden.
-- Gameplay phase is preserved; this does not serialize individual particles.
-- Evidence: terrain-r32/arena-audit/*-brief.txt and UE 5.1 KismetSystemLibrary.cpp.
local M={}
local ROOT="/Game/Prometheus/Maps/GameMap/LevelActors/"
local KISMET="/Script/Engine.Default__KismetSystemLibrary"
local GAMEPLAY="/Script/Engine.Default__GameplayStatics"
local PUSH="/Script/Engine.Default__NetPushModelHelpers"
local function class(n)return ROOT..n.."."..n.."_C"end
local recipes={
    atlas={scan="GTV_UnstableAnomaly_C",base=class("GTV_UnstableAnomaly"),
        -- RGM inherits the same gameplay graph without overrides; its only
        -- authored changes are VFXTemplate and RemoteRole.
        classes={[class("GTV_UnstableAnomaly_AtlasLab")]=true,[class("GTV_UnstableAnomaly_RGM")]=true},
        fields={Enabled="boolean",CurrentLifeTime="number",ServerRechargeTimeRemaining="number"},
        config={"RechargeTime","TimeBeforeExplode"},
        timers={{"ExplodeEventHandler","RechargeTimerHandle"},{"DoExplodeAuthority","ExplodeAfterDelayTimerHandle"}},
        notify={"OnRep_Enabled","OnRep_ServerRechargeTimeRemaining"}},
    night={scan="GTV_TemporarySplitGateSpeedZone_C",base=class("GTV_TemporarySplitGateSpeedZone"),
        classes={[class("GTV_TemporarySplitGateSpeedZone")]=true},
        fields={Enabled="boolean",CurrentLifeTime="number",ServerRechargeTimeRemaining="number"},config={"GateRechargeTime"},
        timers={{"ResetSpeedGate","RechargeTimeHandler"},{"Set RTPC"},{"WaitToCollectOverlappers"}},
        notify={"OnRep_Enabled","OnRep_ServerRechargeTimeRemaining"}},
    drum={scan="Terrain_Map_Drum_C",base=class("Terrain_Map_Drum"),persistent=true,
        classes={[class("Terrain_Map_Drum")]=true,[class("Terrain_Map_Drum_Side")]=true},
        fields={OnCooldown="boolean"},config={"Cooldown"},flags={"UseCooldownVFX"},
        timers={{"DrumCooldownFinished"}},notify={"OnRep_OnCooldown"}},
    pad={scan="GTV_ActivationPad_C",base=class("GTV_ActivationPad"),classes={[class("GTV_ActivationPad")]=true},
        fields={Enabled="boolean",OnCooldown="boolean",IsActivating="boolean",CurrentLifeTime="number",ServerRechargeTimeRemaining="number"},
        config={"Cooldown","ActivationDelay","WaterBlasterDuration"},
        timers={{"CooldownEnded","RechargeTimeHandler"},{"ActivationDelayEnded","DelayedActivationTimer"},{"TryToSetTeamColor","TeamColorTimer"}},
        notify={"OnRep_Enabled","OnRep_OnCooldown","OnRep_IsActivating","OnRep_ServerRechargeTimeRemaining"}},
    cannon={scan="GTV_SummerSplashBlast_C",base=class("GTV_SummerSplashBlast"),classes={[class("GTV_SummerSplashBlast")]=true},
        fields={Enabled="boolean",CurrentActivationDuration="number"},config={"WarningTme","KnockBackTime"},
        timers={{"FireAfterWarning","WaterJetWarningHandle"},{"DisableAfterDuration","WaterJetDurationHandle"},
            {"OnKnockBackTimer",false,"KnockBackTime"}},notify={"OnRep_Enabled"}},
}
local terrainRoot="/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/"
local maps={}
for n,kinds in pairs({GTD_AhtenCity={},GTD_DigitalWorld={},GTD_Lab={"atlas"},GTD_NightMarket={"night"},
    GTD_Drums={"drum"},GTD_SummerSplash={"pad","cannon"}})do maps[terrainRoot..n.."."..n]=kinds end
local rgmRoot="/Game/Prometheus/DataAssets/GameTerrainData/RGMTerrains/"
maps[rgmRoot.."GTD_BackToBackXL.GTD_BackToBackXL"]={"atlas"}
maps[rgmRoot.."GTD_CornerGoalXL.GTD_CornerGoalXL"]={"night"}
-- Only these reviewed arenas may keep their native hazards live. Never
-- downgrade a failed supported capture, an unknown map or linked goal state.
local keepLive={}
for _,name in ipairs({"GTD_Obscura","GTD_OniVillage","GTD_ClarionCorpProjectObscura",
    "GTD_ClarionCorpProjectExpanse","GTD_ClarionCorpProjectXeno","GTD_ClarionCorpProjectThunderstruck",
    "GTD_ClarionCorpProjectMaelstrom"})do keepLive[terrainRoot..name.."."..name]=true end
for _,name in ipairs({"GTD_AboutFaceXL","GTD_FlippedXL"})do keepLive[rgmRoot..name.."."..name]=true end
function M.keepsLive(terrain)return keepLive[terrain]==true end
-- Coverage is based on terrain-r32/arena-audit/map-actor-inventory.json,
-- both streamed and persistent levels. DigitalWorld has a static pit/reflect
-- wall: its only wall timer updates distance-based audio, not gameplay phase.
-- Intentionally excluded: Demon Dais' default-off sonic buffers are linked to
-- barrier activation and do not obey Atlas's enabled-vs-recharging invariant;
-- Obscura has a portal controller; Oni/Flipped have conveyor phase; Clarion has
-- variant-specific state. About Face's per-recipient speed effect is unaudited.
-- Active gravity recipients, imminent explosions and Inky warning/jet states
-- are rejected below, including during Retry. Taiko cooldowns require the
-- presentation owner's phase capability (currently solo cooldown rewind only).
local function finite(v,label)
    assert(type(v)=="number"and v==v and math.abs(v)<1000000,"Arena setup "..label.." is unavailable");return v
end
local function boolean(v,label)assert(type(v)=="boolean","Arena setup "..label.." is unavailable");return v end
local function close(a,b)return math.abs(a-b)<0.005 end
function M.new(d)
    for _,name in ipairs({"context","valid","findAll","findObject","invoke","name"})do
        assert(type(d[name])=="function","Arena setup dependency missing: "..name)
    end
    local scope,held,recovery,recoveryPreviousHeld,recoveryWork,invalidHandle
    local function valid(v)return d.valid(v)==true end
    local function id(v)assert(valid(v),"An arena setup object disappeared");return tostring(v:GetAddress()).."|"..v:GetFullName()end
    local function path(v)return valid(v)and v:GetFullName():match("^[^ ]+ (.+)$")or nil end
    local function live(a,w,worldId)
        if not valid(a)or a:IsActorBeingDestroyed()then return nil end
        local level=a:GetLevel()
        if valid(level)and id(level.OwningWorld)==(worldId or id(w))then return level end
    end
    local function lib(p)local o=d.findObject(p);assert(valid(o),"Arena setup library unavailable: "..p);return o end
    local function call(p,cdo,...)
        local fn=d.findObject(p)
        assert(valid(fn),"Arena setup native function unavailable: "..p)
        return d.invoke(fn,lib(cdo),...)
    end
    local function timer(a,method,...)return call("/Script/Engine.KismetSystemLibrary:"..method,KISMET,a,...)end
    local function current()
        local w,pc,gm,gs=d.context()
        local worldId=valid(w)and id(w)
        assert(worldId and live(pc,w,worldId)and live(gm,w,worldId)and live(gs,w,worldId)and pc:IsLocalController()
            and pc:IsInPracticeGameMode()and pc:HasAuthority()and gm:HasAuthority()and gs:HasAuthority()
            and gs.CurrentMatchPhase==5 and valid(w.NetDriver)and not valid(w.NetDriver.ServerConnection),
            "Only the active Practice host manages arena setups")
        local terrain=gs.CurrentTerrainData;assert(valid(terrain),"Practice arena is unavailable")
        local terrainPath=path(terrain)
        local kinds=maps[terrainPath]
        assert(kinds or M.keepsLive(terrainPath),"Saved hazard phases are not supported in this arena yet")
        local player,pcId=pc.Player,id(pc)
        assert(valid(player)and valid(player.PlayerController)and id(player.PlayerController)==pcId,
            "Arena setup local player changed")
        local now={world=worldId,pc=pcId,gm=id(gm),gs=id(gs),driver=id(w.NetDriver),terrain=id(terrain),player=id(player)}
        if scope then for k,v in pairs(scope)do assert(now[k]==v,"Arena setup session changed")end
        else scope={};for k,v in pairs(now)do scope[k]=v end end
        local stream=call("/Script/Engine.GameplayStatics:GetStreamingLevel",GAMEPLAY,w,terrain.StreamingId)
        local loaded=valid(stream)and stream:IsLevelLoaded()and stream:IsLevelVisible()and not stream:IsStreamingStatePending()
            and stream:GetLoadedLevel()
        assert(loaded and valid(loaded)and id(loaded.OwningWorld)==worldId,"Wait for the arena to finish loading")
        now.level=id(loaded);now.persistent=id(w.PersistentLevel)
        return w,gs,now,kinds
    end
    local function paused()
        local w=current()
        assert(call("/Script/Engine.GameplayStatics:IsGamePaused",GAMEPLAY,w)==true,
            "Pause the restored setup before changing its arena phase")
    end
    local function receipt(a,level,now,kind)
        local r=recipes[kind]
        local classPath=level and a:HasAuthority()and path(a:GetClass())
        assert(classPath and r.classes[classPath],"Arena hazard ownership changed")
        local expected=r.persistent and now.persistent or now.level
        local levelId=id(level)
        assert(levelId==expected,"Arena hazard is not in the selected terrain")
        local owner=a:GetOwner()
        return {id=id(a),class=classPath,level=levelId,owner=valid(owner)and id(owner)or false,kind=kind}
    end
    local function functions(r)
        for _,t in ipairs(r.timers)do assert(valid(d.findObject(r.base..":"..t[1])),"Arena timer callback unavailable: "..t[1])end
        for _,n in ipairs(r.notify)do assert(valid(d.findObject(r.base..":"..n)),"Arena state callback unavailable: "..n)end
    end
    local function timerState(a,t)
        local exists=boolean(timer(a,"K2_TimerExists",t[1]),"timer presence")
        if t[2]then assert(exists==boolean(timer(a,"K2_TimerExistsHandle",a[t[2]]),"timer handle"),"Arena timer owner changed")end
        if not exists then return {exists=false}end
        local remaining=finite(timer(a,"K2_GetTimerRemainingTime",t[1]),"remaining time")
        local stopped=boolean(timer(a,"K2_IsTimerPaused",t[1]),"timer pause")
        assert(remaining>0 and stopped~=boolean(timer(a,"K2_IsTimerActive",t[1]),"timer active"),"Wait for the arena transition to finish")
        if t[2]then assert(close(remaining,finite(timer(a,"K2_GetTimerRemainingTimeHandle",a[t[2]]),"timer handle time")),"Arena timer callback changed")end
        return {exists=true,remaining=remaining,paused=stopped}
    end
    local function count(v,label)
        local n=v:GetArrayNum();assert(type(n)=="number"and n%1==0 and n>=0 and n<=256,"Arena setup "..label.." is unavailable");return n
    end
    local function state(a,kind,saving)
        local r=recipes[kind];local result={fields={},config={},timers={}}
        for n,t in pairs(r.fields)do
            if t=="boolean"then result.fields[n]=boolean(a[n],n)else result.fields[n]=finite(a[n],n)end
        end
        for _,n in ipairs(r.config)do result.config[n]=finite(a[n],n)end
        for _,n in ipairs(r.flags or {})do result.config[n]=boolean(a[n],n)end
        for i,t in ipairs(r.timers)do result.timers[i]=timerState(a,t)end
        if kind=="atlas"then
            assert(count(a.ModifiedActors,"gravity recipients")==0,"Move outside the black hole's pull before saving or retrying")
            assert(not result.timers[2].exists,"Wait for the black hole explosion to finish")
            assert(a.Enabled~=result.timers[1].exists,"Black hole recharge phase is inconsistent")
        elseif kind=="night"then
            assert(not result.timers[3].exists,"Wait for the speed boost activation to finish")
            assert(a.Enabled~=result.timers[1].exists,"Speed boost recharge phase is inconsistent")
        elseif kind=="drum"then
            local t=result.timers[1]
            assert(a.OnCooldown==t.exists and a.Cooldown>0 and a.Cooldown<=60
                and (not t.exists or t.remaining<=a.Cooldown),"Drum cooldown phase is inconsistent")
            assert(type(d.drumPhase)=="function","Drum phase restoration is unavailable")
            assert(d.drumPhase("validate",a,t.exists and t.remaining or 0,t.exists and t.paused or false)==true,
                "Drum phase restoration is unavailable")
        elseif kind=="pad"then
            assert(not a.IsActivating and not result.timers[2].exists,"Wait for Inky's pad activation to finish")
            assert(a.OnCooldown==result.timers[1].exists and (not a.OnCooldown or not a.Enabled),
                "Inky's pad cooldown phase is inconsistent")
            assert(not result.timers[3].exists,"Wait for Inky's team colours to initialize")
        elseif kind=="cannon"then
            assert(not a.Enabled and not result.timers[1].exists and not result.timers[2].exists
                and count(a.IgnoredCores,"water-jet Core bindings")==0,
                "Wait for Inky's water cannons to stop before saving or retrying")
        end
        return result
    end
    local function inventory(saving)
        local w,_,now,kinds=current();local result={version=1,scope=now,actors={},requiresStart=false};local objects={}
        result.keepsLive=kinds==nil
        if result.keepsLive or #kinds==0 then return result,objects end
        -- Resolve the entire mutation boundary before the first timer/state
        -- write, including APIs not needed by this particular saved phase.
        for _,n in ipairs({"K2_ClearTimer","K2_SetTimer","K2_InvalidateTimerHandle","K2_IsValidTimerHandle", "K2_PauseTimer","K2_UnPauseTimer"})do
            assert(valid(d.findObject("/Script/Engine.KismetSystemLibrary:"..n)),"Arena timer API unavailable: "..n)
        end
        assert(valid(d.findObject("/Script/Engine.NetPushModelHelpers:MarkPropertyDirtyFromRepIndex")),"Arena replication API unavailable")
        for _,kind in ipairs(kinds)do
            local r=recipes[kind];functions(r)
            local list=d.findAll(r.scan,w,r.base)or {};assert(#list<=64,"Too many arena hazards to save safely")
            local found=0
            for _,a in ipairs(list)do
                local level=live(a,w,now.world)
                if level then
                    local row=receipt(a,level,now,kind);assert(not objects[row.id],"Duplicate arena hazard")
                    row.state=state(a,kind,saving);objects[row.id]=a;result.actors[#result.actors+1]=row;found=found+1
                    for _,t in ipairs(row.state.timers)do if t.exists and not t.paused then result.requiresStart=true end end
                end
            end
            assert(found>0,"Arena hazards are not ready")
        end
        table.sort(result.actors,function(a,b)return a.id<b.id end)
        return result,objects
    end
    local function validate(saved)
        assert(type(saved)=="table"and saved.version==1,"Saved arena setup is unavailable")
        local now,objects=inventory(false)
        for k,v in pairs(now.scope)do assert(saved.scope[k]==v,"Saved arena setup belongs to another session")end
        assert(saved.keepsLive==now.keepsLive,"Saved arena hazard mode changed")
        assert(#now.actors==#saved.actors,"Arena hazards changed; save a new setup")
        for i,row in ipairs(now.actors)do
            local old=saved.actors[i]
            for _,k in ipairs({"id","class","level","owner","kind"})do assert(old[k]==row[k],"Arena hazard ownership changed")end
            for k,v in pairs(row.state.config)do assert(old.state.config[k]==v,"Arena hazard configuration changed")end
            if row.kind=="drum"then
                local t=old.state.timers[1]
                assert(d.drumPhase("validate",objects[row.id],t.exists and t.remaining or 0,t.exists and t.paused or false)==true,
                    "Saved drum phase restoration is unavailable")
            end
        end
        return objects,now
    end
    local function guard(row,a)
        local w,_,now=current();local fresh=receipt(a,live(a,w,now.world),now,row.kind)
        for _,k in ipairs({"id","class","level","owner","kind"})do assert(row[k]==fresh[k],"Arena hazard changed during restore")end
    end
    local function resolveCleanup(identity)
        local objectPath=identity:match("^[^|]+|[^ ]+ (.+)$")
        local o=objectPath and d.findObject(objectPath)
        assert(valid(o)and id(o)==identity,"Arena cleanup object changed");return o
    end
    local function cleanupActor(saved,row)
        local s=saved.scope
        local w,pc,gm,gs,driver=resolveCleanup(s.world),resolveCleanup(s.pc),resolveCleanup(s.gm),resolveCleanup(s.gs),resolveCleanup(s.driver)
        local player=resolveCleanup(s.player)
        assert(live(pc,w)and live(gm,w)and live(gs,w)and pc:HasAuthority()and gm:HasAuthority()and gs:HasAuthority()
            and pc:IsLocalController()and valid(w.NetDriver)and id(w.NetDriver)==id(driver)
            and not valid(driver.ServerConnection)and valid(pc.Player)and id(pc.Player)==s.player
            and valid(player.PlayerController)and id(player.PlayerController)==s.pc,"Arena cleanup scope changed")
        local a=resolveCleanup(row.id);local owner=a:GetOwner()
        assert(live(a,w)and a:HasAuthority()and path(a:GetClass())==row.class
            and id(a:GetLevel())==row.level and (valid(owner)and id(owner)or false)==row.owner,
            "Arena cleanup ownership changed")
        return a
    end
    local function clear(row,a,t,cleanupCheck)
        local check=cleanupCheck or function()guard(row,a)end
        check();timer(a,"K2_ClearTimer",t[1]);check()
        if t[2]then
            -- This native API takes an Out/ref struct. Pinned UE4SS requires
            -- a table bucket; passing actor struct userdata throws after the
            -- timer was already cleared. Its verified zero result is prepared
            -- on a temporary value before any actor/timer mutation.
            a[t[2]]=invalidHandle
            check()
            assert(call("/Script/Engine.KismetSystemLibrary:K2_IsValidTimerHandle",KISMET,a[t[2]])==false,"Arena timer handle did not clear")
        end
        assert(timer(a,"K2_TimerExists",t[1])==false,"Arena timer did not stop")
    end
    local function setRep(row,a,name,value,index,notify)
        guard(row,a);a:FlushNetDormancy();guard(row,a);a[name]=value
        call("/Script/Engine.NetPushModelHelpers:MarkPropertyDirtyFromRepIndex",PUSH,a,index,d.name(name))
        guard(row,a);if notify then a[notify](a);guard(row,a)end
    end
    local function recover()
        if not recovery then return true end
        local saved=recovery
        local worldPath=saved.scope.world:match("^[^|]+|[^ ]+ (.+)$")
        local w=worldPath and d.findObject(worldPath)
        if not valid(w)or id(w)~=saved.scope.world then recovery=nil;recoveryPreviousHeld=nil;recoveryWork=nil;held=nil;return true end
        local errors={}
        -- Restore clocks even if a cosmetic notification fails again. A
        -- disabled anomaly must never be left without its recharge timer by
        -- an unrelated presentation/replication failure later in the batch.
        for _,row in ipairs(saved.actors)do
            local work=recoveryWork[row.id]
            if not work then work={clocks={},fields={},dirty={},notified={}};recoveryWork[row.id]=work end
            if not work.complete then
            local errorsBefore=#errors
            local a=d.findObject(row.id:match("^[^|]+|[^ ]+ (.+)$"))
            local r,s=recipes[row.kind],row.state
            local function check()
                local fresh=cleanupActor(saved,row)
                assert(valid(a)and id(a)==id(fresh),"Arena recovery actor changed")
            end
            -- A failed network flush must not postpone the gameplay fields
            -- until after a successfully repaired countdown has expired.
            local flushOK,flushError=pcall(function()
                if not work.flushed then check();a:FlushNetDormancy();check();work.flushed=true end
            end)
            if not flushOK then errors[#errors+1]=tostring(flushError)end
            local rawOK,rawError=pcall(function()
                for n,v in pairs(s.fields)do
                    if not work.fields[n]then check();a[n]=v;check();work.fields[n]=true end
                end
            end)
            if not rawOK then errors[#errors+1]=tostring(rawError)end
            local clockOK,clockError=pcall(function()
                assert(rawOK,"Arena gameplay field recovery is pending")
                check()
                for i,t in ipairs(r.timers)do
                    if not work.clocks[i]then
                    clear(row,a,t,check)
                    local old=s.timers[i]
                    if old.exists then
                        local rate=t[3]and s.config[t[3]]or old.remaining
                        local handle=timer(a,"K2_SetTimer",t[1],rate,t[3]~=nil,old.remaining-rate,0)
                        check();if t[2]then a[t[2]]=handle end
                        if old.paused then timer(a,"K2_PauseTimer",t[1]);check()end
                        local actual=timerState(a,t)
                        assert(actual.exists and actual.paused==old.paused and close(actual.remaining,old.remaining),
                            "Arena recovery timer did not restore")
                    end
                    check();work.clocks[i]=true
                    end
                end
            end)
            if not clockOK then errors[#errors+1]=tostring(clockError)end
            local fieldOK,fieldError=pcall(function()
                assert(rawOK,"Arena gameplay field recovery is pending");check()
                -- Once the original gameplay fields and clocks are restored,
                -- they may advance normally while a failed cosmetic callback
                -- awaits cleanup. Never replay those writes on the next Stop.
                local indices=row.kind=="drum"and {OnCooldown=10}or row.kind=="pad"
                    and {Enabled=10,ServerRechargeTimeRemaining=11,OnCooldown=12,IsActivating=13}
                    or {Enabled=10,ServerRechargeTimeRemaining=11}
                for n,index in pairs(indices)do
                    if s.fields[n]~=nil and not work.dirty[n]then
                        call("/Script/Engine.NetPushModelHelpers:MarkPropertyDirtyFromRepIndex",PUSH,a,index,d.name(n));check()
                        work.dirty[n]=true
                    end
                end
                for _,n in ipairs(r.notify)do
                    if not work.notified[n]then
                        local notified,why=pcall(function()check();a[n](a);check()end)
                        if notified then work.notified[n]=true else errors[#errors+1]=tostring(why)end
                    end
                end
                -- Enabled/OnCooldown callbacks may initialize a full local
                -- countdown. Read the repaired clock, which may have advanced
                -- or expired since a previous cleanup attempt, not the old
                -- snapshot's remaining time.
                if s.fields.CurrentLifeTime~=nil then
                    local t=work.clocks[1]and timerState(a,r.timers[1])or s.timers[1]
                    local remaining=t.exists and t.remaining or 0
                    check();a.CurrentLifeTime=remaining
                    check();a.ServerRechargeTimeRemaining=remaining
                    if r.fields.ServerRechargeTimeRemaining then
                        call("/Script/Engine.NetPushModelHelpers:MarkPropertyDirtyFromRepIndex",PUSH,a,11,d.name("ServerRechargeTimeRemaining"));check()
                        a:OnRep_ServerRechargeTimeRemaining();check()
                    end
                end
                if row.kind=="drum"then
                    local t=work.clocks[1]and timerState(a,r.timers[1])or s.timers[1]
                    assert(d.drumPhase("restore",a,t.exists and t.remaining or 0,t.exists and t.paused or false)==true,
                        "Drum presentation recovery is pending")
                    check()
                end
                check();a:ForceNetUpdate();check()
            end)
            if not fieldOK then errors[#errors+1]=tostring(fieldError)end
            if #errors==errorsBefore then work.complete=true end
            end
        end
        held=recoveryPreviousHeld
        if #errors==0 then recovery=nil;recoveryPreviousHeld=nil;recoveryWork=nil end
        return #errors==0,#errors>0 and table.concat(errors,"; ")or nil
    end
    local self={}
    function self:capture()assert(not held and not recovery,"Start or cancel the restored setup before saving again");return (inventory(true))end
    function self:validate(saved)validate(saved);return true end
    function self:restore(saved,hold)
        paused();assert(not recovery,"Arena recovery must finish before Retry")
        local objects,before=validate(saved)
        -- Ahten City and Digital World have no mutable hazard phase. Both
        -- inventories have been verified empty. No timer work is needed.
        if #before.actors==0 then return true end
        invalidHandle=call("/Script/Engine.KismetSystemLibrary:K2_InvalidateTimerHandle",KISMET,{})
        assert(call("/Script/Engine.KismetSystemLibrary:K2_IsValidTimerHandle",KISMET,invalidHandle)==false,
            "Arena timer handle preparation failed")
        recoveryPreviousHeld=held
        local pending={};held={saved=saved,timers=pending};recovery=before;recoveryWork={}
        local ok,why=pcall(function()
        for _,row in ipairs(saved.actors)do
            for _,t in ipairs(recipes[row.kind].timers)do clear(row,objects[row.id],t)end
        end
        for _,row in ipairs(saved.actors)do
            local a,r,s=objects[row.id],recipes[row.kind],row.state;guard(row,a)
            if row.kind=="atlas"or row.kind=="night"then
                setRep(row,a,"Enabled",s.fields.Enabled,10,"OnRep_Enabled")
                -- The Enabled cosmetic callback initializes a full countdown;
                -- immediately replace it with the saved timer phase, then push.
                local remaining=s.timers[1].exists and s.timers[1].remaining or 0
                a.CurrentLifeTime=remaining
                setRep(row,a,"ServerRechargeTimeRemaining",remaining,11,"OnRep_ServerRechargeTimeRemaining")
            elseif row.kind=="drum"then
                setRep(row,a,"OnCooldown",s.fields.OnCooldown,10,"OnRep_OnCooldown")
                local t=s.timers[1]
                assert(d.drumPhase("restore",a,t.exists and t.remaining or 0,t.exists and t.paused or false)==true,
                    "Drum cooldown effect did not restore")
                guard(row,a)
            elseif row.kind=="pad"then
                setRep(row,a,"OnCooldown",s.fields.OnCooldown,12,"OnRep_OnCooldown")
                setRep(row,a,"IsActivating",false,13,"OnRep_IsActivating")
                setRep(row,a,"Enabled",s.fields.Enabled,10,"OnRep_Enabled")
                local remaining=s.timers[1].exists and s.timers[1].remaining or 0
                a.CurrentLifeTime=remaining;setRep(row,a,"ServerRechargeTimeRemaining",remaining,11,"OnRep_ServerRechargeTimeRemaining")
            else
                a.CurrentActivationDuration=s.fields.CurrentActivationDuration
                setRep(row,a,"Enabled",false,10,"OnRep_Enabled")
            end
            for i,t in ipairs(r.timers)do
                local old=s.timers[i]
                if old.exists then
                    local rate=t[3]and s.config[t[3]]or old.remaining
                    if hold and not old.paused then pending[#pending+1]={row=row,index=i,remaining=old.remaining}end
                    local handle=timer(a,"K2_SetTimer",t[1],rate,t[3]~=nil,old.remaining-rate,0)
                    guard(row,a);if t[2]then a[t[2]]=handle end
                    if hold or old.paused then timer(a,"K2_PauseTimer",t[1]);guard(row,a)end
                    local actual=timerState(a,t)
                    assert(actual.exists and actual.paused==(hold or old.paused)and close(actual.remaining,old.remaining),"Arena timer phase did not restore")
                end
            end
            guard(row,a);a:ForceNetUpdate();guard(row,a)
        end
        end)
        if not ok then
            local restored,problem=recover()
            error(tostring(why)..(restored and ""or "; arena recovery pending: "..tostring(problem)),0)
        end
        recovery=nil;recoveryPreviousHeld=nil;recoveryWork=nil
        held=#pending>0 and {saved=saved,timers=pending}or nil
        return true
    end
    function self:start(saved)
        assert(not recovery,"Arena recovery must finish before Start")
        paused();if not held then return true end
        local objects=validate(saved)
        for _,row in ipairs(saved.actors)do
            local a=objects[row.id]
            for name,value in pairs(row.state.fields)do
                if type(value)=="boolean"then assert(a[name]==value,"Restored arena state changed; retry the setup")end
            end
        end
        for _,p in ipairs(held.timers)do
            local t=timerState(objects[p.row.id],recipes[p.row.kind].timers[p.index])
            assert(t.exists and t.paused and close(t.remaining,p.remaining),"Restored arena phase changed; retry the setup")
        end
        for _,p in ipairs(held.timers)do
            local a=objects[p.row.id];guard(p.row,a);timer(a,"K2_UnPauseTimer",recipes[p.row.kind].timers[p.index][1]);guard(p.row,a)
        end
        held=nil;return true
    end
    function self:stop()
        if recovery then local ok,why=recover();if not ok then return false,why end end
        if not held then return true end
        local old=held;local errors,remaining={},{}
        local worldPath=old.saved.scope.world:match("^[^|]+|[^ ]+ (.+)$")
        local oldWorld=worldPath and d.findObject(worldPath)
        if not valid(oldWorld)or id(oldWorld)~=old.saved.scope.world then
            -- Destroyed/replaced worlds own their timer teardown. No native
            -- action is safe or necessary, and this receipt must not block a
            -- later arena's setup indefinitely.
            held=nil;return true
        end
        -- Full phase validation may fail midway through an interrupted restore.
        -- Resolve only captured ownership, not the phase-5 action context:
        -- native exit can have advanced phase already. LocalPlayer's controller
        -- chain prevents this cleanup from touching an old world after travel.
        for _,p in ipairs(old.timers)do
            local ok,err=pcall(function()
                local a=cleanupActor(old.saved,p.row)
                local t=recipes[p.row.kind].timers[p.index];local currentTimer=timerState(a,t)
                if currentTimer.exists and currentTimer.paused and close(currentTimer.remaining,p.remaining)then
                    timer(a,"K2_UnPauseTimer",t[1]);a=cleanupActor(old.saved,p.row);currentTimer=timerState(a,t)
                    assert(not currentTimer.exists or not currentTimer.paused,"Arena timer cleanup is pending")
                end
            end)
            if not ok then errors[#errors+1]=tostring(err);remaining[#remaining+1]=p end
        end
        held=#remaining>0 and {saved=old.saved,timers=remaining}or nil
        return #errors==0,#errors>0 and table.concat(errors,"; ")or nil
    end
    return self
end
return M
