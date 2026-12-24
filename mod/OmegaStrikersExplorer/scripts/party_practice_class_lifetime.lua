-- Repeated travel exposed stale Blueprint property metadata during Lua reads.
-- Retain exactly the mod classes read by the private Practice adapters in the
-- native GameInstance ledger, before any of those Blueprint fields are read.
-- Retain no actors, worlds, controllers or UI instances across travel.
local M={}
local classes={
    "/Game/Mods/OSPlusDebugPracticeAssets/ModActor.ModActor_C",
    "/Game/Mods/OSPlusDebugPartyPracticeBridge/ModActor.ModActor_C",
    "/Game/Mods/OSPlusPartyPracticeEffects/ModActor.ModActor_C",
    "/Game/Mods/OSPlusPartyPracticeEffects/VisualScaleDriver.VisualScaleDriver_C",
    "/Game/Mods/OSPlusPartyPracticePresentation/ModActor.ModActor_C",
    "/Game/Mods/OSPlusPartyPracticeEnergy/ModActor.ModActor_C",
}
local function unwrap(x)if type(x)~="userdata"then return x end;local ok,v=pcall(function()return x:get()end);return ok and v or x end
function M.new(d)
    for _,key in ipairs({"current","valid","loadClass","instance"})do assert(type(d[key])=="function","Class lifetime dependency missing: "..key)end
    local receipt,busy
    local function path(o)return o:GetFullName():match("^[^ ]+ (.+)$")end
    local function same(a,b)return d.valid(a)and d.valid(b)and a:GetAddress()==b:GetAddress()and path(a)==path(b)end
    local function owners(world,pc)
        local w,p=d.current();local instance=d.instance(world)
        assert(same(w,world)and same(p,pc)and pc:IsLocalController()and pc:IsInPracticeGameMode()
            and same(pc:GetWorld(),world)and d.valid(instance)and same(instance:GetWorld(),world),
            "Practice class retention context changed")
        if receipt then assert(instance:GetAddress()==receipt.address and path(instance)==receipt.path,
            "Practice class retention GameInstance changed")end
        return instance
    end
    local function retain(world,pc,instance,classPath)
        local cls=d.loadClass(classPath)
        assert(d.valid(cls)and cls:IsAnyClass()and path(cls)==classPath,"Practice helper class unavailable: "..classPath)
        assert(same(owners(world,pc),instance),"Practice class owner changed during load")
        local refs=instance.ReferencedObjects;local count=refs:GetArrayNum()
        assert(type(count)=="number"and count%1==0 and count>=0 and count<4096,"Practice reference ledger is unbounded")
        local found=false
        for i=1,count do if same(unwrap(refs[i]),cls)then found=true;break end end
        if not found then
            refs[count+1]=cls
            assert(refs:GetArrayNum()==count+1 and same(unwrap(refs[count+1]),cls),"Practice class retention failed")
        end
        assert(same(owners(world,pc),instance),"Practice class owner changed during append")
        return cls:GetAddress()
    end
    local self={}
    function self.prepare(world,pc)
        local instance=owners(world,pc)
        if receipt then return false end
        assert(not busy,"Practice class retention reentered")
        busy=true
        local ok,err=pcall(function()
            local pending={address=instance:GetAddress(),path=path(instance),classes={}}
            for _,classPath in ipairs(classes)do
                pending.classes[classPath]=retain(world,pc,instance,classPath)
            end
            receipt=pending -- scalar receipt; native GC owns all six references.
        end)
        busy=false
        assert(ok,err)
        return true
    end
    -- A guest may later be the host in the same GameInstance. Keep optional
    -- bot-class preparation separate from the shared presentation receipt.
    function self.prepareBotRules(world,pc)
        if not d.botClass or not receipt or receipt.classes[d.botClass] then return false end
        local instance=owners(world,pc)
        assert(pc:HasAuthority(),"Only the Practice host prepares bot rules")
        assert(not busy,"Practice class retention reentered")
        busy=true
        local ok,address=pcall(retain,world,pc,instance,d.botClass)
        busy=false
        assert(ok,address)
        receipt.classes[d.botClass]=address
        return true
    end
    function self.status()
        local count=0
        if receipt then for _ in pairs(receipt.classes)do count=count+1 end end
        return {retained=receipt~=nil,count=count,instance=receipt and receipt.path or nil}
    end
    return self
end
return M
