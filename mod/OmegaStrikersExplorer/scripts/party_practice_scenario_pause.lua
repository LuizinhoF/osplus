-- Owned native pause transaction for saved Practice setups. No clock polling.
-- UE 5.1 GameplayStatics::SetGamePaused selects the first local controller;
-- GameModeBase::SetPause records its PlayerState in WorldSettings. ClearPause
-- may leave another native pause active, so verify state before releasing flags.
local M={}
local GAMEPLAY="/Script/Engine.Default__GameplayStatics"
local GP="/Script/Engine.GameplayStatics:"
local WORLD_SETTINGS="/Script/Engine.World:K2_GetWorldSettings"
local FUNCTIONS={WORLD_SETTINGS,GP.."SetGamePaused",GP.."IsGamePaused",GP.."GetPlayerController",GP.."GetGameMode"}
function M.new(d)
    for _,k in ipairs({"context","valid","findObject","invoke"})do assert(type(d[k])=="function","Setup pause dependency missing: "..k)end
    local receipt,busy,cancelled=nil,false,false
    local self={}
    local function valid(o)return d.valid(o)==true end
    local function identify(o)
        assert(valid(o),"A Practice pause object disappeared")
        local name=o:GetFullName();local path=name:match("^[^ ]+ (.+)$")
        assert(path,"A Practice pause object has no path")
        return {address=o:GetAddress(),name=name,path=path}
    end
    local function same(o,r)return r and valid(o)and o:GetAddress()==r.address and o:GetFullName()==r.name end
    local function resolve(r)
        local o=d.findObject(r.path);assert(same(o,r),"Practice pause scope changed")
        return o
    end
    local function actor(o,world)
        local level=valid(o)and not o:IsActorBeingDestroyed()and o:GetLevel()
        assert(level and valid(level)and same(level.OwningWorld,world),"Practice pause actor left its world")
    end
    local function library()
        local lib=d.findObject(GAMEPLAY);assert(valid(lib),"Practice pause library unavailable");return lib
    end
    local function gp(name,...)
        return d.invoke(GP..name,library(),...)
    end
    local function preflight()
        library()
        for _,path in ipairs(FUNCTIONS)do assert(valid(d.findObject(path)),"Practice pause function unavailable: "..path:match("([^:]+)$"))end
    end
    local function paused(w)
        local value=gp("IsGamePaused",w);assert(type(value)=="boolean","Practice pause state is unreadable");return value
    end
    local function settings(w,world)
        local ws=d.invoke(WORLD_SETTINGS,w);actor(ws,world);return ws
    end
    -- These scalar identities were just captured or verified by resolve().
    -- Compare every live relationship against them without rebuilding the
    -- same full paths repeatedly. Native references remain call-local.
    local function checkObjects(w,pc,gm,gs,driver,ws,player,ps,s)
        for _,a in ipairs({pc,gm,gs,ws,ps})do actor(a,s.world)end
        assert(pc:HasAuthority()and gm:HasAuthority()and gs:HasAuthority()and pc:IsLocalController()
            and valid(driver)and same(w.NetDriver,s.driver)and not valid(driver.ServerConnection)
            and same(w.GameState,s.gs)and same(gp("GetGameMode",w),s.gm),"Practice pause authority changed")
        assert(valid(player)and same(pc.Player,s.player)and same(player.PlayerController,s.pc)
            and same(pc.PlayerState,s.ps)and same(ps:GetOwner(),s.pc)
            and same(gp("GetPlayerController",w,0),s.pc),"Practice pause local controller changed")
        assert(same(settings(w,s.world),s.ws),"Practice pause world settings changed")
        -- Reading the reflected property must work before enabling native pause.
        local owner=ws.PauserPlayerState
        assert(type(gm.bPauseable)=="boolean","Practice pause setting is unreadable")
        return owner
    end
    local function ownedObjects()
        assert(receipt,"No saved setup pause is owned")
        local w,pc,gm,gs=resolve(receipt.world),resolve(receipt.pc),resolve(receipt.gm),resolve(receipt.gs)
        local driver,ws,player,ps=resolve(receipt.driver),resolve(receipt.ws),resolve(receipt.player),resolve(receipt.ps)
        local owner=checkObjects(w,pc,gm,gs,driver,ws,player,ps,receipt)
        return w,pc,gm,gs,ws,ps,owner
    end
    local function requireOwned()
        local w,pc,gm,gs,ws,ps,owner=ownedObjects()
        assert(paused(w)and same(owner,receipt.ps),"The saved setup no longer owns the pause")
        assert(gm.bPauseable==true,"The Practice pause setting changed")
        return w,pc,gm,gs,ws,ps
    end
    function self:requireOwned()
        assert(not busy,"A Practice pause operation is already running")
        requireOwned();return true
    end
    local function release()
        if not receipt then return true end
        local w,_,gm,_,ws,_,owner=ownedObjects()
        local isPaused=paused(w)
        if isPaused or valid(owner)then
            assert(receipt.dispatched and same(owner,receipt.ps),"Another pause owns this world; it was left unchanged")
            -- The exact original local-player chain is checked immediately above.
            -- Do not use an old world to dispatch into a replacement controller.
            gp("SetGamePaused",w,false)
            w,_,gm,_,ws,_,owner=ownedObjects()
            assert(not paused(w)and not valid(owner),"Practice is still paused; pause cleanup is pending")
        end
        -- If another owner changed the setting, retain its value. We only undo
        -- the true value written by this transaction, never an unrelated edit.
        if gm.bPauseable==true then gm.bPauseable=receipt.originalPauseable end
        assert(gm.bPauseable==receipt.originalPauseable or gm.bPauseable==false,"Practice pause setting did not restore")
        receipt=nil;return true
    end
    function self:release()
        assert(not busy,"A Practice pause operation is already running")
        if not receipt then return true end
        busy=true
        local ok,result=pcall(release)
        busy=false
        assert(ok,result)
        return result
    end
    function self:acquire()
        assert(not busy,"A Practice pause operation is already running")
        if receipt then return self:requireOwned()end
        busy=true;cancelled=false
        local ok,err=pcall(function()
            preflight()
            local w,pc,gm,gs=d.context()
            assert(valid(w)and valid(pc)and valid(gm)and valid(gs)and pc:IsInPracticeGameMode()
                and gs.CurrentMatchPhase==5,"Only active Practice can hold a saved setup")
            local world=identify(w)
            local driver,ws,player,ps=w.NetDriver,settings(w,world),pc.Player,pc.PlayerState
            local original={world=world,pc=identify(pc),gm=identify(gm),gs=identify(gs),driver=identify(driver),
                ws=identify(ws),player=identify(player),ps=identify(ps),originalPauseable=gm.bPauseable,dispatched=false}
            local owner=checkObjects(w,pc,gm,gs,driver,ws,player,ps,original)
            assert(not paused(w)and not valid(owner),"Practice is already paused; resume it before saving or retrying")
            receipt=original
            gm.bPauseable=true
            assert(gm.bPauseable==true,"Practice could not enable the setup pause")
            ownedObjects();assert(not cancelled,"Practice pause was cancelled")
            -- Claim before dispatch, including an exception after the native
            -- pause actually succeeded. Cleanup remains possible in that case.
            receipt.dispatched=true
            local accepted=gp("SetGamePaused",w,true)
            assert(accepted==true,"Practice did not accept the setup pause")
            local _,_,_,freshGS=requireOwned()
            assert(not cancelled and freshGS.CurrentMatchPhase==5,"Practice changed while acquiring the setup pause")
        end)
        busy=false
        if not ok then
            local clean,why=pcall(function()return self:release()end)
            if not clean then error(tostring(err).."; pause cleanup pending: "..tostring(why))end
            error(err)
        end
        return true
    end
    function self:stop()
        if busy then cancelled=true;return false,"Practice pause operation is finishing"end
        -- An unloaded/replaced world no longer owns a pause we can release.
        -- Retire only its detached receipt; never touch the replacement world.
        if receipt then
            local ok,world=pcall(d.findObject,receipt.world.path)
            if ok and not same(world,receipt.world)then receipt=nil;return true end
            if not ok then return false,tostring(world)end
        end
        local ok,why=pcall(function()return self:release()end)
        if not ok then return false,tostring(why)end
        return true
    end
    return self
end
return M
