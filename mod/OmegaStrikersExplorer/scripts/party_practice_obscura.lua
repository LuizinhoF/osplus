-- Gates of Obscura selects its first native portal pair at phase 4. Practice
-- enters phase 5 directly. Restore that one prerequisite, not the match phase.
local H=require("UEHelpers")
local M={}
local ROOT="/Game/Prometheus/Blueprints/Gameplay/"
local CONTROLLER=ROOT.."TeleportVolumeController.TeleportVolumeController_C"
local VOLUME=ROOT.."TeleportVolume.TeleportVolume_C"
local CHILD=ROOT.."TeleportVolume_Child.TeleportVolume_Child_C"
local TERRAIN="/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/GTD_Obscura.GTD_Obscura"
local function unwrap(value)
    if type(value)~="userdata"then return value end
    local ok,v=pcall(function()return value:get()end);return ok and v or value
end
local function text(v)return type(v)=="string"and v or v:ToString()end
function M.new(provider,revision)
    assert(type(provider)=="function"and type(revision)=="number","Obscura provider unavailable")
    local self={prepared=false,selections=0};local scope,done,busy,failed,stopped
    local function valid(v)
        return v~=nil and v:IsValid()and StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")(H.GetKismetSystemLibrary(),v)==true
    end
    local function id(v)
        assert(valid(v),"Obscura object unavailable")
        return tostring(v:GetAddress()).."|"..v:GetFullName()
    end
    local function path(v)return valid(v)and v:GetFullName():match("^[^ ]+ (.+)$")or "none"end
    local function same(a,b)return valid(a)and valid(b)and a:GetAddress()==b:GetAddress()end
    local function current()
        local world,pc,gm,gs,now=provider()
        assert(not stopped and now==revision and valid(world)and valid(pc)and valid(gm)and valid(gs),"Obscura session changed")
        local driver=world.NetDriver
        assert(same(pc:GetWorld(),world)and same(gm:GetWorld(),world)and same(gs:GetWorld(),world)
            and pc:IsLocalController()and pc:HasAuthority()and pc:IsInPracticeGameMode()
            and gm:HasAuthority()and gs:HasAuthority()
            and gm:GetClass():GetFName():ToString()=="GameMode_Practice_C"
            and gs:GetClass():GetFName():ToString()=="GameState_Tutorial_C"
            and valid(driver)and not valid(driver.ServerConnection)and driver.ClientConnections:GetArrayNum()<=2,
            "Obscura requires the admitted Practice host")
        if world:GetFName():ToString()~="GameMapObscura"then
            assert(not scope,"Obscura world changed");return
        end
        local terrain=gs.CurrentTerrainData
        assert(path(terrain)==TERRAIN and text(terrain.StreamingId)=="MapObscura"
            and gs.CurrentMatchPhase==5 and gm.CurrentMatchPhase==5,"Obscura terrain or phase differs")
        local stream=H.GetGameplayStatics():GetStreamingLevel(world,terrain.StreamingId)
        assert(valid(stream)and stream:IsLevelLoaded()and stream:IsLevelVisible()and not stream:IsStreamingStatePending(),"Obscura terrain is not ready")
        local level=stream:GetLoadedLevel()
        assert(valid(level)and same(level.OwningWorld,world),"Obscura loaded world differs")
        local receipt={world=id(world),pc=id(pc),gm=id(gm),gs=id(gs),driver=id(driver),terrain=id(terrain),stream=id(stream),level=id(level)}
        if scope then for k,v in pairs(scope)do assert(receipt[k]==v,"Obscura "..k.." changed")end end
        return world,level,receipt
    end
    local function actor(a,world,level,classPath)
        assert(valid(a)and not a:IsActorBeingDestroyed()and a:HasAuthority()and same(a:GetLevel(),level)
            and same(level.OwningWorld,world)and path(a:GetClass())==classPath,"Obscura authored actor differs")
    end
    local function array(a,field,count,world,level,classPath)
        local source=a[field]
        assert(source:GetArrayNum()==count,"Obscura "..field.." count differs")
        local out,seen={},{}
        for i=1,count do
            local v=unwrap(source[i]);actor(v,world,level,classPath)
            local key=id(v);assert(not seen[key],"Duplicate Obscura "..field);seen[key]=true;out[i]=v
        end
        return out,seen
    end
    local function inspect(controller,world,level)
        actor(controller,world,level,CONTROLLER)
        local pool,poolIds=array(controller,"TeleportVolumes",4,world,level,VOLUME)
        local corners=array(controller,"CornerTeleportVolumes",4,world,level,CHILD)
        local identities={controller=id(controller),pool={},corners={},partners={}}
        for _,group in ipairs({pool,corners})do
            for _,v in ipairs(group)do
                local partner=v.PartnerVolume
                actor(partner,world,level,path(v:GetClass()))
                assert(not same(partner,v)and same(partner.PartnerVolume,v),"Obscura portal pair differs")
                assert(type(v.bIsEnabled)=="boolean"and type(partner.bIsEnabled)=="boolean","Obscura portal state unavailable")
                identities.partners[id(v)]=id(partner)
            end
        end
        for i,v in ipairs(pool)do identities.pool[i]=id(v)end
        for i,v in ipairs(corners)do identities.corners[i]=id(v)end
        assert(type(controller.OvertimeSelection)=="boolean","Obscura selection mode unavailable")
        return identities,pool,poolIds
    end
    local function sameInventory(before,after)
        assert(before.controller==after.controller,"Obscura controller changed")
        for _,field in ipairs({"pool","corners","partners"})do
            for k,v in pairs(before[field])do assert(after[field][k]==v,"Obscura "..field.." changed")end
        end
    end
    local function selected(controller,world,level,poolIds)
        local values=array(controller,"EnabledTeleporterVolumes",2,world,level,VOLUME)
        local chosen=controller.LastSelectedTeleportVolume
        assert(valid(chosen)and poolIds[id(chosen)]and same(values[1],chosen)
            and same(values[2],chosen.PartnerVolume)and same(values[2].PartnerVolume,chosen),
            "Native Obscura selected pair differs")
        return id(values[1]),id(values[2])
    end
    function self:prepare()
        assert(not stopped and not busy and not failed,"Obscura preparation already failed or reentered")
        if done then current();return true end
        busy=true
        local ok,err=pcall(function()
            local world,level,now=current()
            if not world then self.inactive=true;done=true;return end
            scope=now
            local found
            for _,raw in ipairs(FindAllOf("TeleportVolumeController_C")or{})do
                local a=unwrap(raw)
                if valid(a)and same(a:GetLevel(),level)then
                    actor(a,world,level,CONTROLLER);assert(not found,"Duplicate Obscura controller");found=a
                end
            end
            assert(found,"Authored Obscura controller unavailable")
            local before,pool,poolIds=inspect(found,world,level)
            current()
            local count=found.EnabledTeleporterVolumes:GetArrayNum()
            assert(count==0 or count==2,"Obscura enabled pair count differs")
            if count==0 then
                assert(found.OvertimeSelection==false,"Obscura initial selection is not regulation")
                for _,v in ipairs(pool)do assert(v.bIsEnabled==false and v.PartnerVolume.bIsEnabled==false,"Unrecorded enabled Obscura portal")end
                current();sameInventory(before,inspect(found,world,level))
                assert(found.EnabledTeleporterVolumes:GetArrayNum()==0 and found.OvertimeSelection==false,"Obscura selection began during preparation")
                self.attempted=true -- Native selection is never repeated after an uncertain call.
                found:EnableRandomTeleporter()
                self.selections=self.selections+1
            else self.nativeExisting=true end
            current();sameInventory(before,inspect(found,world,level))
            self.first,self.second=selected(found,world,level,poolIds)
            current();self.prepared=true;done=true
        end)
        busy=false
        if not ok then failed=tostring(err);error(err,0)end
        return true
    end
    function self:stop()stopped=true end
    function self:status()
        return {prepared=self.prepared,selections=self.selections,attempted=self.attempted==true,
            nativeExisting=self.nativeExisting==true,inactive=self.inactive==true,failed=failed,
            first=self.first,second=self.second}
    end
    return self
end
return M
