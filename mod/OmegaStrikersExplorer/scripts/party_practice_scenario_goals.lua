-- Saved, stable goal state. This adapter does not replay match/round events.
-- Evidence: shipping Terrain_Breakout_Base and Terrain_MovingGoalWall bytecode
-- in practice-maps-20260912/goal-native-audit, UE 5.1 Kismet timer implementation.
local M={}
local ROOT="/Game/Prometheus/Blueprints/Gameplay/"
local KISMET="/Script/Engine.Default__KismetSystemLibrary"
local PUSH="/Script/Engine.Default__NetPushModelHelpers"
local GAMEPLAY="/Script/Engine.Default__GameplayStatics"
local FUNCTIONS={"/Script/Engine.GameplayStatics:GetStreamingLevel","/Script/Engine.NetPushModelHelpers:MarkPropertyDirtyFromRepIndex",
    "/Script/Engine.Actor:FlushNetDormancy","/Script/Engine.Actor:ForceNetUpdate","/Script/Engine.Actor:K2_SetActorLocation","/Script/Engine.Actor:K2_SetActorRotation",
    ROOT.."Terrain_Breakout_Base.Terrain_Breakout_Base_C:SetTerrainBreakoutState",
    ROOT.."Terrain_Breakout_Base.Terrain_Breakout_Base_C:TryDisableAfterDelay",
    ROOT.."Terrain_MovingGoalWall.Terrain_MovingGoalWall_C:OnRep_IsCurrentlyOpening",
    ROOT.."Terrain_MovingGoalWall.Terrain_MovingGoalWall_C:OnRep_GameHidden",
    ROOT.."Terrain_MovingGoalWall.Terrain_MovingGoalWall_C:OnRep_CollisionEnabled",
    ROOT.."Terrain_MovingGoalWall.Terrain_MovingGoalWall_C:TryStartOpeningGates",
    ROOT.."Terrain_MovingGoalWall.Terrain_MovingGoalWall_C:CloseGate"}
for _,name in ipairs({"K2_TimerExists","K2_TimerExistsHandle","K2_IsTimerPaused","K2_IsTimerActive","K2_GetTimerRemainingTime",
    "K2_GetTimerRemainingTimeHandle","K2_ClearTimer","K2_SetTimer","K2_PauseTimer","K2_UnPauseTimer"})do FUNCTIONS[#FUNCTIONS+1]="/Script/Engine.KismetSystemLibrary:"..name end
local families={"Base","AhtenCity","ClarionCorp","Concert","Concert_Connector","CornerGoal","Drums",
    "NightMarket","ObscuraTriangle","OniVillage","Sphere","Sphere_AtlasLab","Sphere_DigitalWorld",
    "Sphere_Music","Sphere_MusicB","SummerSplash"}
local barriers={};for _,name in ipairs(families)do local n="Terrain_Breakout_"..name;barriers[ROOT..n.."."..n.."_C"]=true end
local linked={Sphere_Music="Music Stage",Sphere_MusicB="Music Stage",SummerSplash="Inky's Splash Zone"}
local coupled={};for suffix,label in pairs(linked)do local n="Terrain_Breakout_"..suffix;coupled[ROOT..n.."."..n.."_C"]=label end
local gateClasses={[ROOT.."Terrain_MovingGoalWall.Terrain_MovingGoalWall_C"]=true,
    [ROOT.."Terrain_MovingGoalWall_RotatedMovement.Terrain_MovingGoalWall_RotatedMovement_C"]=true}
-- Authored exceptions in terrain-r32/arena-audit/map-actor-inventory.json:
-- these barriers belong to the persistent wrapper, not its selected terrain.
-- Keep the class, wrapper and terrain checks together; another persistent
-- actor is not evidence that a departing terrain is safe to restore.
local terrainRoot="/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/"
local persistentBarriers={}
local function persistentFamily(stem,map,terrains)
    local allowed={};for _,n in ipairs(terrains)do allowed[terrainRoot..n.."."..n]=true end
    persistentBarriers[ROOT..stem.."."..stem.."_C"]={map=map,terrains=allowed}
end
persistentFamily("Terrain_Breakout_Drums","GameMapDrums",{"GTD_Drums"})
persistentFamily("Terrain_Breakout_ClarionCorp","GameMapClarionCorp",{"GTD_ClarionCorpProjectObscura",
    "GTD_ClarionCorpProjectExpanse","GTD_ClarionCorpProjectXeno","GTD_ClarionCorpProjectThunderstruck","GTD_ClarionCorpProjectMaelstrom"})
local function finite(n,lo,hi,label)assert(type(n)=="number"and n==n and n>=lo and n<=hi,"Goal setup "..label.." is unavailable");return n end
local function bool(v,label)assert(type(v)=="boolean","Goal setup "..label.." is unavailable");return v end
local function vec(v)return {X=finite(v.X,-100000,100000,"X"),Y=finite(v.Y,-100000,100000,"Y"),Z=finite(v.Z,-100000,100000,"Z")}end
local function rot(v)return {Pitch=finite(v.Pitch,-360,360,"pitch"),Yaw=finite(v.Yaw,-360,360,"yaw"),Roll=finite(v.Roll,-360,360,"roll")}end
local function near(a,b,t)for k,v in pairs(a)do if type(b[k])~="number"or math.abs(v-b[k])>t then return false end end;return true end
function M.new(d)
    for _,name in ipairs({"context","valid","findAll","findObject","invoke","name"})do assert(type(d[name])=="function","Goal setup dependency missing: "..name)end
    local held,scope
    local function valid(v)return d.valid(v)==true end
    local function id(v)assert(valid(v),"A goal setup object disappeared");return tostring(v:GetAddress()).."|"..v:GetFullName()end
    local function path(v)return v:GetFullName():match("^[^ ]+ (.+)$")end
    -- Within one synchronous read GetLevel and GetLoadedLevel return native
    -- wrappers. Reuse the verified level only until the next mutation.
    local function live(a,w,worldId)
        if not valid(a)or a:IsActorBeingDestroyed()then return nil end
        local level=a:GetLevel()
        if valid(level)and id(level.OwningWorld)==(worldId or id(w))then return level end
    end
    local function current()
        local w,pc,gm,gs=d.context()
        local worldId=valid(w)and id(w)
        assert(worldId and live(pc,w,worldId)and live(gm,w,worldId)and live(gs,w,worldId)and pc:IsLocalController()
            and pc:IsInPracticeGameMode()and pc:HasAuthority()and gm:HasAuthority()and gs:HasAuthority()
            and gs.CurrentMatchPhase==5 and valid(w.NetDriver)and not valid(w.NetDriver.ServerConnection),
            "Only the active Practice host manages goal setups")
        local terrain=gs.CurrentTerrainData;assert(valid(terrain),"Arena terrain is not ready")
        local gameplay=d.findObject(GAMEPLAY);assert(valid(gameplay),"Goal setup streaming library unavailable")
        local stream=d.invoke("/Script/Engine.GameplayStatics:GetStreamingLevel",gameplay,w,terrain.StreamingId)
        local loaded=valid(stream)and stream:IsLevelLoaded()and stream:IsLevelVisible()and not stream:IsStreamingStatePending()
            and stream:GetLoadedLevel()
        assert(loaded and valid(loaded)and id(loaded.OwningWorld)==worldId,"Wait for the arena to finish loading before saving goals")
        local now={world=worldId,pc=id(pc),gm=id(gm),gs=id(gs),driver=id(w.NetDriver),terrain=id(terrain),
            player=id(pc.Player),
            map=w:GetFName():ToString(),terrainPath=path(terrain),persistentLevel=id(w.PersistentLevel),
            terrainLevel=id(loaded),gateLevel=id(gm:GetLevel())}
        if scope then for k,v in pairs(scope)do assert(now[k]==v,"Goal setup session changed")end
        else scope={};for k,v in pairs(now)do scope[k]=v end end
        return w,gm,gs,now
    end
    local function lib(p)local o=d.findObject(p);assert(valid(o),"Goal setup library unavailable");return o end
    local function timer(a,method,...)
        return d.invoke("/Script/Engine.KismetSystemLibrary:"..method,lib(KISMET),a,...)
    end
    local function timerState(a,callback,field)
        local exists=bool(timer(a,"K2_TimerExists",callback),"timer presence")
        local byHandle=bool(timer(a,"K2_TimerExistsHandle",a[field]),"timer handle")
        assert(exists==byHandle,"A goal timer has an unexpected owner")
        if not exists then return {exists=false}end
        local paused=bool(timer(a,"K2_IsTimerPaused",callback),"timer pause")
        local active=bool(timer(a,"K2_IsTimerActive",callback),"timer active")
        assert(paused~=active,"A goal timer is between phases; try again")
        local remaining=finite(timer(a,"K2_GetTimerRemainingTime",callback),0.000001,86400,"timer remaining time")
        local handleRemaining=finite(timer(a,"K2_GetTimerRemainingTimeHandle",a[field]),0.000001,86400,"timer handle remaining time")
        assert(math.abs(remaining-handleRemaining)<0.005,"A goal timer has an unexpected callback")
        return {exists=true,paused=paused,remaining=remaining}
    end
    local function receipt(a,level,isGate)
        assert(level and a:HasAuthority(),"A goal actor changed authority")
        local class=path(a:GetClass());local owner=a:GetOwner()
        assert((isGate and gateClasses[class])or(not isGate and barriers[class]),"This goal type does not support saved setups yet")
        local expected=isGate and scope.gateLevel or scope.terrainLevel
        local family=not isGate and persistentBarriers[class]
        if family and scope.map==family.map and family.terrains[scope.terrainPath]then expected=scope.persistentLevel end
        local levelId=id(level)
        assert(levelId==expected,"Goal actors are between arena layers; wait for loading to finish")
        local ownerId=valid(owner)and id(owner)or false
        if isGate then assert(ownerId==scope.gm,"A goal gate changed owner")end
        if coupled[class]then assert(d.supportsLinkedFamily and d.supportsLinkedFamily(class)==true,
            "Saved goal state for "..coupled[class].." needs its linked arena hazards")end
        return {id=id(a),class=class,owner=ownerId,level=levelId}
    end
    local function inventory()
        local w,gm,gs,now=current();local result={barriers={},gates={},scope=now};local objects={}
        for _,entry in ipairs({{"Terrain_Breakout_Base_C","barriers",false},{"Terrain_MovingGoalWall_C","gates",true}})do
            local classPath=ROOT..entry[1]:sub(1,-3).."."..entry[1]
            local list=d.findAll(entry[1],w,classPath)or {};assert(#list<=128,"Too many goal actors to save safely")
            local seen={}
            for _,a in ipairs(list)do
                local level=live(a,w,now.world)
                if level then
                    local row=receipt(a,level,entry[3]);assert(not seen[row.id],"Duplicate goal actor in setup")
                    seen[row.id]=true;result[entry[2]][#result[entry[2]]+1]=row;objects[row.id]=a
                end
            end
            table.sort(result[entry[2]],function(a,b)return a.id<b.id end)
        end
        assert(#result.barriers>0,"Arena goal barriers are not ready")
        -- Resolve every needed native mutation/callback before changing any actor.
        -- Corner Pocket has no moving gates and need not load that Blueprint.
        for _,fn in ipairs(FUNCTIONS)do
            if #result.gates>0 or not fn:find("Terrain_MovingGoalWall",1,true)then
                assert(valid(d.findObject(fn)),"Goal setup function is unavailable: "..fn:match("([^:]+)$"))
            end
        end
        return result,objects,w,gm,gs
    end
    local function barrierState(a)
        local state=finite(a.TerrainBreakoutState,0,2,"barrier state");assert(state%1==0,"Invalid goal barrier state")
        return state,timerState(a,"TryDisableAfterDelay","TimerHandle_DisableAfterDelay")
    end
    local function gateState(a)
        return {team=finite(a.GateTeam,0,2,"gate team"),position=vec(a:K2_GetActorLocation()),rotation=rot(a:K2_GetActorRotation()),
            initial=vec(a.InitialLocation),starting=vec(a.StartingLocation),final=vec(a.FinalLocation),next=vec(a.NextLocation),
            moving=bool(a.IsCurrentlyOpening,"gate movement"),hidden=bool(a.GameHidden,"gate hidden state"),
            collision=bool(a.CollisionEnabled,"gate collision"),tutorial=bool(a.KeepGateVisibleForTutorial,"gate tutorial state"),
            overtime=bool(a.OvertimeActive,"gate overtime state"),yAxis=bool(a.ShouldOpenAlongYAxis,"gate axis"),
            direction=finite(a.MoveDirection,-100,100,"gate direction"),defaultDirection=finite(a.DefaultMoveDirection,-100,100,"gate default direction"),
            distance=finite(a.TotalMoveDistance,0,100000,"gate distance"),speed=finite(a.OpeningMoveSpeed,0,100000,"gate speed"),
            duration=finite(a.TimeToFullyOpen,0.000001,1000,"gate duration"),
            interval=finite(a.TryOpenGatesCheckLoopTime,0.000001,86400,"gate timer interval"),
            initialDelay=finite(a.TryOpenGatesInitialDelayTime,0,86400,"gate initial timer delay"),
            openTimer=timerState(a,"TryStartOpeningGates","TryOpenGatesTimer"),closeTimer=timerState(a,"CloseGate","CloseGatesDelayTimer")}
    end
    -- Reconstruct the closed pose from this wall's own native anchor. The
    -- shipping OpenGate graph uses the default direction and axis again on
    -- the next break. CloseGate itself would start an animation while paused.
    local function closedGate(s)
        s.position=vec(s.initial);s.starting=vec(s.initial);s.next=vec(s.initial)
        s.direction=s.defaultDirection
        s.final=vec(s.initial)
        local axis=s.yAxis and "Y" or "X"
        s.final[axis]=finite(s.final[axis]+s.direction*s.distance,-100000,100000,"gate destination")
        s.moving=false;s.hidden=false;s.collision=true
        s.closeTimer={exists=false}
        -- The final break removes TryStartOpeningGates. Match the first
        -- firing of SetTimerToTryOpenGates, preserving a still-running phase.
        if not s.openTimer.exists then
            s.openTimer={exists=true,paused=false,remaining=finite(s.interval+s.initialDelay,0.000001,86400,"gate timer delay")}
        end
    end
    local function validate(saved,mode)
        assert(type(saved)=="table"and saved.version==1,"Saved goal setup is unavailable")
        local now,objects=inventory()
        local phases=mode=="start"and {}or nil
        for k,v in pairs(now.scope)do assert(saved.scope[k]==v,"Saved goal setup belongs to another session")end
        for _,name in ipairs({"barriers","gates"})do
            assert(#now[name]==#saved[name],"Goal actors changed; save a new setup")
            for i,row in ipairs(now[name])do
                local old=saved[name][i]
                for _,k in ipairs({"id","class","owner","level"})do assert(old[k]==row[k],"Goal actor ownership changed; save a new setup")end
                local a=objects[row.id]
                if name=="barriers"then
                    assert(a.AssignedTeam==old.team,"Goal barrier team changed; save a new setup")
                    local state,t=barrierState(a)
                    if mode=="start"then assert(state==old.state and not t.exists,"A restored goal barrier changed; retry the setup")end
                else
                    local state=gateState(a)
                    for _,k in ipairs({"team","tutorial","yAxis","defaultDirection","distance","duration","interval","initialDelay"})do
                        assert(state[k]==old.state[k],"Goal gate configuration changed; save a new setup")
                    end
                    assert(near(state.initial,old.state.initial,0.001),"Goal gate anchor changed; save a new setup")
                    if mode=="start"then
                        phases[row.id]=state.openTimer
                        assert(not state.moving and not state.closeTimer.exists and near(state.position,old.state.position,0.01)
                            and near(state.rotation,old.state.rotation,0.01)and state.hidden==old.state.hidden and state.collision==old.state.collision,
                            "A restored goal gate changed; retry the setup")
                    end
                end
            end
        end
        return objects,phases
    end
    local function guard(row,a)
        local w=current();local fresh=receipt(a,live(a,w,scope.world),gateClasses[row.class]==true)
        for _,k in ipairs({"id","class","owner","level"})do assert(row[k]==fresh[k],"Goal actor changed during restore")end
    end
    local function clear(a,callback,field,check)
        check()
        timer(a,"K2_ClearTimer",callback)
        check()
        assert(timer(a,"K2_TimerExists",callback)==false and timer(a,"K2_TimerExistsHandle",a[field])==false,"Goal timer did not stop")
    end
    local function dirty(a,name,index)
        d.invoke("/Script/Engine.NetPushModelHelpers:MarkPropertyDirtyFromRepIndex",lib(PUSH),a,index,d.name(name))
    end
    local function setRep(a,name,value,index,notify,check)
        -- Called in a contiguous block bracketed by check(). The previous
        -- write's postcondition is also the next write's precondition.
        a[name]=value;dirty(a,name,index);check();if notify then a[notify](a);check()end
    end
    local self={}
    function self:capture(implicit)
        assert(not held,"Start or cancel the restored setup before saving again")
        local result,objects=inventory();result.version=1;result.requiresStart=false
        -- A new drill starts with intact goals, even when the previous shot
        -- is still breaking a barrier. Explicit saves preserve the exact field.
        -- Never reset a linked barrier independently of its arena hazard.
        local fresh=implicit==true
        for _,row in ipairs(result.barriers)do if coupled[row.class]then fresh=false end end
        local enabled={}
        for _,row in ipairs(result.barriers)do
            local a=objects[row.id];row.team=finite(a.AssignedTeam,0,2,"barrier team")
            local state,t=barrierState(a)
            if fresh and (state~=0 or t.exists)then
                result.resetForRun=true;state=0
            else
                assert(state~=1 and not t.exists,"Wait for the goal barrier to finish breaking before saving")
            end
            row.state=state;if state~=2 then enabled[row.team]=true end
        end
        for _,row in ipairs(result.gates)do
            row.state=gateState(objects[row.id]);local s=row.state
            if fresh then
                if s.moving or s.closeTimer.exists or s.hidden or not s.collision
                    or not s.openTimer.exists or not near(s.position,s.initial,0.01)then
                    closedGate(s);result.resetForRun=true
                end
            else
                assert(not s.moving and not s.closeTimer.exists,"Wait for the goal gates to stop moving before saving")
                assert(not s.openTimer.exists or enabled[s.team],"Wait for the goal gates to finish opening before saving")
            end
            if s.openTimer.exists and not s.openTimer.paused then result.requiresStart=true end
        end
        return result
    end
    function self:validate(saved,mode)validate(saved,mode);return true end
    -- A typical rapid retry has not changed either gate. Replaying all the
    -- replication handlers and teleporting a stationary wall is costly. Read
    -- the actual fields after the barrier callbacks, including hidden gates.
    local function unchangedGate(a,s)
        return not a.IsCurrentlyOpening and a.GameHidden==s.hidden and a.CollisionEnabled==s.collision
            and a.MoveDirection==s.direction and a.OpeningMoveSpeed==s.speed and a.OvertimeActive==s.overtime
            and near(s.starting,a.StartingLocation,0.001)and near(s.final,a.FinalLocation,0.001)
            and near(s.next,a.NextLocation,0.001)and near(s.position,a:K2_GetActorLocation(),0.001)
            and near(s.rotation,a:K2_GetActorRotation(),0.001)
    end
    function self:restore(saved,hold,skipUnchanged)
        local objects=validate(saved) -- Complete inventory/config validation before any mutation.
        local pending={};held={saved=saved,timers=pending}
        -- First retire every old callback; none may consume restored barrier state mid-restore.
        for _,row in ipairs(saved.gates)do
            local a=objects[row.id];local function check()guard(row,a)end
            clear(a,"TryStartOpeningGates","TryOpenGatesTimer",check);clear(a,"CloseGate","CloseGatesDelayTimer",check)
        end
        for _,row in ipairs(saved.barriers)do
            local a=objects[row.id];clear(a,"TryDisableAfterDelay","TimerHandle_DisableAfterDelay",function()guard(row,a)end)
        end
        for _,row in ipairs(saved.barriers)do
            local a=objects[row.id];guard(row,a)
            if a.TerrainBreakoutState~=row.state then a:SetTerrainBreakoutState(row.state);guard(row,a)end
            assert(a.TerrainBreakoutState==row.state,"Goal barrier did not restore")
        end
        for _,row in ipairs(saved.gates)do
            local a,s=objects[row.id],row.state;local function check()guard(row,a)end
            check()
            if not skipUnchanged or not unchangedGate(a,s)then
                a:FlushNetDormancy();check()
                a.MoveDirection=s.direction;a.FinalLocation=vec(s.final);a.NextLocation=vec(s.next)
                a.OpeningMoveSpeed=s.speed;a.OvertimeActive=s.overtime
                check()
                setRep(a,"StartingLocation",vec(s.starting),14,nil,check)
                setRep(a,"IsCurrentlyOpening",false,11,"OnRep_IsCurrentlyOpening",check)
                setRep(a,"GameHidden",s.hidden,12,"OnRep_GameHidden",check)
                setRep(a,"CollisionEnabled",s.collision,13,"OnRep_CollisionEnabled",check)
                a:K2_SetActorLocation(vec(s.position),false,{},true);check();a:K2_SetActorRotation(s.rotation,true);check()
                assert(near(vec(a:K2_GetActorLocation()),s.position,0.01)and near(rot(a:K2_GetActorRotation()),s.rotation,0.01),"Goal gate position did not restore")
                a:ForceNetUpdate();check()
            end
            -- Even an untouched gate needs the exact saved timer phase.
            if s.openTimer.exists then
                -- Claim the eventual pause before native dispatch, retaining
                -- cleanup even if a timer call throws after taking effect.
                if hold and not s.openTimer.paused then pending[#pending+1]={id=row.id,remaining=s.openTimer.remaining}end
                -- UE 5.1 adds Time to InitialStartDelay; subtract the interval.
                a.TryOpenGatesTimer=timer(a,"K2_SetTimer","TryStartOpeningGates",s.interval,true,s.openTimer.remaining-s.interval,0)
                check()
                if hold or s.openTimer.paused then timer(a,"K2_PauseTimer","TryStartOpeningGates");check()end
                local t=timerState(a,"TryStartOpeningGates","TryOpenGatesTimer")
                assert(t.exists and t.paused==(hold or s.openTimer.paused)and math.abs(t.remaining-s.openTimer.remaining)<0.005,"Goal timer phase did not restore")
            end
        end
        held=#pending>0 and {saved=saved,timers=pending}or nil
        return true
    end
    function self:start(saved)
        if not held then return true end
        -- Validation read every timer in this paused world. No callback or
        -- write intervenes before checking the held phase.
        local objects,phases=validate(saved,"start")
        for _,row in ipairs(held.timers)do
            local t=phases[row.id]
            assert(t and t.exists and t.paused and math.abs(t.remaining-row.remaining)<0.005,"Restored goal timer changed; retry the setup")
        end
        local savedRows={};for _,row in ipairs(saved.gates)do savedRows[row.id]=row end
        for _,row in ipairs(held.timers)do
            local a=objects[row.id];local receipt=assert(savedRows[row.id],"Goal timer receipt changed")
            guard(receipt,a);timer(a,"K2_UnPauseTimer","TryStartOpeningGates");guard(receipt,a)
        end
        held=nil;return true
    end
    function self:stop()
        if not held then return true end
        local worldPath=held.saved.scope.world:match("^[^|]+|[^ ]+ (.+)$")
        local found,world=pcall(d.findObject,worldPath)
        if not found then return false,tostring(world)end
        if not valid(world)or id(world)~=held.saved.scope.world then held=nil;return true end
        -- Cleanup is not a new scenario action: native exit may already have
        -- left phase 5, and unrelated barriers may have changed. Resolve only
        -- exact saved ownership, then release each pause we actually acquired.
        -- Never use the active-only context or a replacement world/controller.
        local pending=held;local errors,remaining={},{}
        local function resolve(identity)
            local objectPath=identity:match("^[^|]+|[^ ]+ (.+)$")
            local object=objectPath and d.findObject(objectPath)
            assert(valid(object)and id(object)==identity,"Goal cleanup object changed")
            return object
        end
        local function cleanupActor(p)
            local s=pending.saved.scope
            local w,pc,gm,gs,driver=resolve(s.world),resolve(s.pc),resolve(s.gm),resolve(s.gs),resolve(s.driver)
            local player=resolve(s.player)
            assert(live(pc,w)and live(gm,w)and live(gs,w)and pc:HasAuthority()and gm:HasAuthority()and gs:HasAuthority()
                and pc:IsLocalController()and valid(w.NetDriver)and id(w.NetDriver)==id(driver)
                and not valid(driver.ServerConnection)and valid(pc.Player)and id(pc.Player)==s.player
                and valid(player.PlayerController)and id(player.PlayerController)==s.pc,"Goal cleanup scope changed")
            local saved
            for _,row in ipairs(pending.saved.gates)do if row.id==p.id then saved=row;break end end
            assert(saved,"Goal cleanup receipt is unavailable")
            local a=resolve(p.id)
            assert(live(a,w)and a:HasAuthority()and path(a:GetClass())==saved.class
                and valid(a:GetOwner())and id(a:GetOwner())==saved.owner and saved.owner==s.gm
                and id(a:GetLevel())==saved.level and saved.level==s.gateLevel,"Goal cleanup ownership changed")
            return a
        end
        for _,row in ipairs(pending.timers)do
            local ok,err=pcall(function()
                local a=cleanupActor(row);local t=timerState(a,"TryStartOpeningGates","TryOpenGatesTimer")
                if t.exists and t.paused and math.abs(t.remaining-row.remaining)<0.005 then
                    timer(a,"K2_UnPauseTimer","TryStartOpeningGates")
                    a=cleanupActor(row);t=timerState(a,"TryStartOpeningGates","TryOpenGatesTimer")
                    assert(not t.exists or not t.paused,"Goal timer cleanup is pending")
                end
            end)
            if not ok then errors[#errors+1]=tostring(err);remaining[#remaining+1]=row end
        end
        held=#remaining>0 and {saved=pending.saved,timers=remaining}or nil
        return #errors==0,#errors>0 and table.concat(errors,"; ")or nil
    end
    return self
end
return M
