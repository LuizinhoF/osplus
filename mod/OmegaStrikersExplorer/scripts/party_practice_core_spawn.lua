-- Restore the native serve-point prerequisite skipped by Practice's 0 -> 5
-- admission. Only detached FVector scalars cross the native array rebuild;
-- the authored Blueprint still chooses with its native GameModeRandomStream.
local H = require("UEHelpers")
local catalog = require("game_content_catalog")
local M = {}
M.spawnPath = "/Script/Prometheus.PMPlayerControllerGame:PracticeModeSpawnRock_Server"
local MARKER = "BlueprintGeneratedClass /Game/Prometheus/Maps/GameMap/LevelActors/RockSpawn_Blueprint.RockSpawn_Blueprint_C"
local MAX_POINTS = 8
-- Shipping terrain marker counts, including coincident actors (native weights).
-- Positions remain authored runtime transforms, never coordinates from this table.
local EXPECTED = {
    GTD_AhtenCity=3,GTD_Lab=2,GTD_ClarionCorpProjectObscura=3,
    GTD_ClarionCorpProjectExpanse=2,GTD_ClarionCorpProjectXeno=3,
    GTD_ClarionCorpProjectThunderstruck=5,GTD_ClarionCorpProjectMaelstrom=2,
    GTD_DigitalWorld=2,GTD_Drums=2,GTD_MusicStage=2,GTD_NightMarket=2,
    GTD_Obscura=3,GTD_OniVillage=3,GTD_BackToBackXL=2,GTD_AboutFaceXL=3,
    GTD_CornerGoalXL=2,GTD_FlippedXL=2,GTD_SummerSplash=3,
}
local function unwrap(v)
    if type(v)=="userdata" or type(v)=="table" then
        local ok, value = pcall(function() return v:get() end)
        if ok then return value end
    end
    return v
end
local function text(v) return type(v)=="string" and v or v:ToString() end
local function vector(v)
    v=unwrap(v)
    local r={X=tonumber(v.X),Y=tonumber(v.Y),Z=tonumber(v.Z)}
    for _, k in ipairs({"X","Y","Z"}) do
        assert(r[k] and r[k]==r[k] and math.abs(r[k])<1000000,"Invalid authored Core serve coordinate")
    end
    return r
end
local function equal(a,b) return a.X==b.X and a.Y==b.Y and a.Z==b.Z end
function M.new(provider, revision)
    assert(type(provider)=="function" and type(revision)=="number","Core serve provider unavailable")
    local nativeValid=assert(StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid"))
    local function valid(v)
        return v~=nil and v:IsValid() and nativeValid(H.GetKismetSystemLibrary(),v)==true
    end
    local function identity(v)
        assert(valid(v),"Core serve object unavailable")
        return tostring(v:GetAddress()).."|"..v:GetFullName()
    end
    local function same(a,b) return valid(a) and valid(b) and a:GetAddress()==b:GetAddress() end
    local function worldActor(actor,world)
        if not valid(actor) or actor:IsActorBeingDestroyed() then return false end
        local level=actor:GetLevel()
        return valid(level) and same(level.OwningWorld,world)
    end
    local self={prepared=false,selections=0}
    local receipt, points, busy, failed, stopped
    local function context()
        local world,pc,gm,gs,currentRevision=provider()
        assert(not stopped and currentRevision==revision and valid(world) and valid(pc) and valid(gm) and valid(gs),
            "Core serve session changed")
        assert(worldActor(pc,world) and worldActor(gm,world) and worldActor(gs,world)
            and pc:IsLocalController() and pc:IsInPracticeGameMode() and pc:HasAuthority()
            and gm:HasAuthority() and gs:HasAuthority()
            and gm:GetClass():GetFName():ToString()=="GameMode_Practice_C"
            and gs:GetClass():GetFName():ToString()=="GameState_Tutorial_C",
            "Core serve requires the admitted local Practice host")
        local driver=world.NetDriver
        assert(valid(driver) and not valid(driver.ServerConnection)
            and driver.ClientConnections:GetArrayNum()<=2,"Core serve listen driver changed")
        local terrain=gs.CurrentTerrainData
        assert(valid(terrain),"Core serve terrain unavailable")
        local terrainID=terrain:GetFName():ToString()
        local spec=catalog.resolveMap(terrainID)
        local worldName=world:GetFName():ToString()
        -- The native initial Practice wrapper streams the same Ahten terrain.
        local initialPractice=worldName=="GameMapPractice" and terrainID=="GTD_AhtenCity"
            and spec and spec.persistent_level=="GameMapAhtenCity" and spec.streaming_id=="MapAhtenCity"
        assert(spec and (spec.persistent_level==worldName or initialPractice)
            and spec.streaming_id==text(terrain.StreamingId),"Core serve authored terrain identity changed")
        local stream=H.GetGameplayStatics():GetStreamingLevel(world,terrain.StreamingId)
        assert(valid(stream) and stream:IsLevelLoaded() and stream:IsLevelVisible()
            and not stream:IsStreamingStatePending(),"Core serve terrain is not ready")
        local level=stream:GetLoadedLevel()
        assert(valid(level) and same(level.OwningWorld,world),"Core serve loaded level changed")
        assert(text(gm.RockSpawnPointTag)=="RockSpawn","Unexpected native Core serve tag")
        local now={world=identity(world),pc=identity(pc),gm=identity(gm),gs=identity(gs),
            driver=identity(driver),terrain=identity(terrain),stream=identity(stream),level=identity(level)}
        if receipt then
            for k,v in pairs(receipt) do assert(now[k]==v,"Core serve "..k.." changed") end
        end
        return world,pc,gm,gs,level,now
    end
    local function readArray(gm)
        local array=gm.RockSpawnLocations
        local count=array:GetArrayNum()
        assert(count>=0 and count<=MAX_POINTS,"Unbounded native Core serve array")
        local result={}
        for i=1,count do result[i]=vector(array[i]) end
        return result
    end
    local function verifyArray(gm)
        local actual=readArray(gm)
        assert(#actual==#points,"Native Core serve count changed")
        for i,p in ipairs(points) do assert(equal(actual[i],p),"Native Core serve position changed") end
    end
    local function selectNative(gm)
        verifyArray(gm)
        gm:SelectNextRockSpawnPoint()
        context() -- reflected callbacks may change admission; never keep their result blindly.
        verifyArray(gm)
        local selected=vector(gm.NextRockSpawnPoint)
        local found=false
        for _,p in ipairs(points) do if equal(p,selected) then found=true end end
        assert(found,"Native Core selector returned outside authored serve points")
        self.selections=self.selections+1
        self.last={X=selected.X,Y=selected.Y,Z=selected.Z}
    end
    function self:prepare()
        assert(not busy and not failed,"Core serve preparation already failed or reentered")
        local world,_,gm,gs,level,now=context()
        if self.prepared then verifyArray(gm); return true end
        assert(gs.CurrentMatchPhase==0 or gs.CurrentMatchPhase==5,"Unexpected Core serve admission phase")
        local captured={}
        for _,raw in ipairs(FindAllOf("RockSpawn_Blueprint_C") or {}) do
            local actor=unwrap(raw)
            if valid(actor) and same(actor:GetLevel(),level) then
                assert(worldActor(actor,world) and actor:GetClass():GetFullName()==MARKER
                    and actor:ActorHasTag(gm.RockSpawnPointTag),"Unexpected authored Core serve actor")
                captured[#captured+1]={object=actor,id=identity(actor),position=vector(actor:K2_GetActorLocation())}
                assert(#captured<=MAX_POINTS,"Unbounded authored Core serve actors")
            end
        end
        assert(#captured==EXPECTED[gs.CurrentTerrainData:GetFName():ToString()],
            "Authored Core serve actor count differs from selected terrain")
        -- Validate the full candidate set before the first write. FVector is
        -- trivial; Empty and sequential append are verified on UE4SS 265115c0.
        -- Never copy a TArray, retain its elements, or read an out-of-range slot.
        receipt=now
        context()
        points={}
        for i,c in ipairs(captured) do
            assert(identity(c.object)==c.id and same(c.object:GetLevel(),level)
                and equal(vector(c.object:K2_GetActorLocation()),c.position),"Core serve actor changed before commit")
            points[i]=c.position
        end
        readArray(gm) -- reject malformed native state before clearing it.
        context()
        busy,failed=true,true -- a partial/uncertain write must never be retried.
        local ok,problem=pcall(function()
            local array=gm.RockSpawnLocations
            array:Empty()
            assert(array:GetArrayNum()==0,"Native Core serve array did not empty")
            for i,p in ipairs(points) do
                array[i]={X=p.X,Y=p.Y,Z=p.Z}
                assert(array:GetArrayNum()==i and equal(vector(array[i]),p),"Native Core serve append failed")
            end
            selectNative(gm)
        end)
        busy=false
        if not ok then error(problem) end
        failed=false
        self.prepared=true
        self.count=#points
        self.terrain=gs.CurrentTerrainData:GetFName():ToString()
        return true
    end
    function self:beforeSpawn(requestingPC)
        assert(self.prepared and not failed and not busy,"Core serve is not prepared")
        local _,pc,gm,gs=context()
        assert(same(unwrap(requestingPC),pc) and gs.CurrentMatchPhase==5,"Core serve request is not the admitted local host")
        busy=true
        local ok,problem=pcall(selectNative,gm)
        busy=false
        if not ok then failed=true; error(problem) end
        return true
    end
    function self:stop()
        -- Revocation is scalar-only: the old world may already be tearing down.
        -- Native GameMode owns the prepared array and all Core/XP lifetimes.
        stopped=true
        self.prepared=false
        return true
    end
    function self:status()
        return {prepared=self.prepared,stopped=stopped==true,failed=failed==true,
            count=self.count or 0,selections=self.selections,terrain=self.terrain or "none",
            x=self.last and self.last.X,y=self.last and self.last.Y,z=self.last and self.last.Z}
    end
    context()
    return self
end
return M
