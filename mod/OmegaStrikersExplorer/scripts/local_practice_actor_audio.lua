-- Local-only repairs for source-reviewed actor lifecycle audio branches.
-- No role changes, multicast calls, timers, scans, or retained UObject wrappers.
-- The effects coordinator supplies its fresh native world and cast owner checks.
local recipes = require("local_practice_actor_audio_recipes")
local M = {}
local AUDIO = "/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:"
local AUDIO_CDO = "/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C"
local AK_CDO = "/Script/AkAudio.Default__AkGameplayStatics"
local STOP = "/Script/AkAudio.AkGameplayStatics:ExecuteActionOnPlayingIDFromAkStatics"
local LIMIT = 256
local function finite(n) return type(n)=="number" and n==n and math.abs(n)<math.huge end
local function vector(v)
    assert(v and finite(v.X) and finite(v.Y) and finite(v.Z), "Audio location is not finite")
    return {X=v.X,Y=v.Y,Z=v.Z}
end
local function identity(o) return tostring(o:GetAddress()).."|"..o:GetFullName() end
local function unbox(o)
    if type(o)=="userdata" then local ok,v=pcall(function()return o:get()end);if ok then return v end end
    return o
end

function M.new(d)
    assert(type(d.resolve)=="function" and type(d.valid)=="function" and type(d.objectPath)=="function"
        and type(d.loadClass)=="function" and type(d.invoke)=="function" and type(d.findObject)=="function"
        and type(d.active)=="function", "Actor audio requires the effects admission provider")
    local self = {armed=false,epoch=0,busy=false,installed={},installAttempted={},installErrors={},receipts={},order={},playing={},coverage={}}
    local function tally(key)
        local row=self.coverage[key]
        if not row then row={attempted=0,returned=0,rejected=0,duplicates=0,failures=0,zeroReturns=0,lastPlayingId="none",lastError="none"};self.coverage[key]=row end
        return row
    end
    local function live(epoch) return self.armed and self.epoch==epoch and d.active() end
    local cancelled={}
    local function check(actor,pawn,ending,epoch)
        if not live(epoch) or not d.valid(actor) or not d.valid(pawn) then error(cancelled) end
        local current=d.resolve(actor,ending)
        if not d.valid(current) or identity(current)~=identity(pawn) or not live(epoch) then error(cancelled) end
    end
    local function stopIds(ids,transition,curve)
        local failed
        for _,id in ipairs(ids or {})do
            if self.playing[id] then
                self.playing[id]=nil
                local ok,err=pcall(function()
                    local cdo=d.findObject(AK_CDO)
                    assert(d.valid(cdo),"Wwise stop receiver unavailable")
                    d.invoke(STOP,cdo,0,id,transition or 0,curve or 4)
                end)
                if not ok then failed=tostring(err)end
            end
        end
        return failed
    end
    local function point(actor,mode,pawn,ending,epoch)
        if mode=="rocket_impact"then
            local p=vector(actor:K2_GetActorLocation())
            local library=d.findObject("/Script/Prometheus.Default__PMGameplayStatics")
            assert(d.valid(library),"Impact floor library unavailable")
            local output={X=0,Y=0,Z=0}
            check(actor,pawn,ending,epoch)
            local found=d.invoke("/Script/Prometheus.PMGameplayStatics:FindFloorLocation",library,actor,
                {X=p.X,Y=p.Y,Z=p.Z+500},{X=p.X,Y=p.Y,Z=p.Z-1000},output)
            check(actor,pawn,ending,epoch)
            assert(type(found)=="boolean","Impact floor query returned no result")
            local location=vector(found and output or actor.PredictedImpactPoint)
            if found then location.Z=location.Z+2 end
            return location
        end
        if mode=="floor_plus_three"then
            local p=vector(actor.FloorLocation);p.Z=p.Z+3;return p
        end
        if mode=="predicted_plus_two"then
            local p=vector(actor.PredictedImpactPoint);p.Z=p.Z+2;return p
        end
        local p=vector(actor:K2_GetActorLocation())
        if mode=="barrage_destination"then
            local dir=vector(actor:GetActorForwardVector())
            local lifetime=actor.TotalLifeTime
            assert(finite(lifetime) and lifetime>=0,"Invalid authored projectile lifetime")
            p.X=p.X+dir.X*lifetime*1000;p.Y=p.Y+dir.Y*lifetime*1000;p.Z=p.Z+dir.Z*lifetime*1000
        end
        return vector(p)
    end
    local function playSpawned(step,actor,pawn,ending,epoch,receipt,row)
        -- Oni child BeginPlay creates a local AkComponent, attaches it to the
        -- authored HitCollision, then posts its projectile loop. Keep its
        -- original automatic destruction and own only the returned playing ID.
        local emitter,world,id
        local ok,result=pcall(function()
            check(actor,pawn,ending,epoch)
            local root=actor[step.component]
            assert(d.valid(root) and d.valid(root:GetOwner()) and root:GetOwner():GetAddress()==actor:GetAddress(),
                "Authored dynamic audio attachment is unavailable")
            local function attachmentCurrent()
                check(actor,pawn,ending,epoch)
                assert(d.valid(root) and d.valid(actor[step.component])
                    and actor[step.component]:GetAddress()==root:GetAddress()
                    and d.valid(root:GetOwner()) and root:GetOwner():GetAddress()==actor:GetAddress(),
                    "Authored dynamic audio attachment changed")
            end
            world=actor:GetWorld()
            assert(d.valid(world) and type(d.name)=="function" and type(d.world)=="function",
                "Dynamic audio world/name provider unavailable")
            local cue=step.cueField and actor[step.cueField] or d.findObject(step.cue)
            local cdo,ak=d.findObject(AUDIO_CDO),d.findObject(AK_CDO)
            assert(d.valid(cue) and d.valid(cdo) and d.valid(ak),"Authored dynamic audio cue or library unavailable")
            local location=vector(step.spawnLocation=="actor" and actor:K2_GetActorLocation() or root:K2_GetComponentLocation())
            attachmentCurrent()
            emitter=d.invoke("/Script/AkAudio.AkGameplayStatics:SpawnAkComponentAtLocation",ak,
                actor,nil,location,{Pitch=0,Yaw=0,Roll=0},false,"",true)
            attachmentCurrent()
            assert(d.valid(emitter) and d.objectPath(emitter:GetClass())=="/Script/AkAudio.AkComponent"
                and d.valid(emitter:GetWorld()) and emitter:GetWorld():GetAddress()==world:GetAddress(),
                "Authored dynamic audio spawn failed")
            d.invoke("/Script/Engine.SceneComponent:K2_AttachToComponent",emitter,root,d.name("None"),0,0,0,true)
            check(actor,pawn,ending,epoch)
            assert(d.valid(emitter) and d.valid(emitter:GetAttachParent())
                and emitter:GetAttachParent():GetAddress()==root:GetAddress(),"Dynamic audio attachment failed")
            id=d.invoke(AUDIO.."AkEventComponentWithInstigator",cdo,cue,emitter,pawn,actor)
            assert(finite(id) and id==math.floor(id),"Audio library returned no playing ID")
            row.lastPlayingId=id
            if id==0 then row.zeroReturns=row.zeroReturns+1;return false end
            self.playing[id]=true;receipt.ids[#receipt.ids+1]=id
            check(actor,pawn,ending,epoch)
            return true
        end)
        if not ok or result~=true then
            if id and self.playing[id]then stopIds({id},0,4)end
            -- No posted event can finish an unplayed auto-destroy component.
            -- A failed/cancelled start retires only its fresh local component.
            local currentWorld=type(d.world)=="function" and d.world() or nil
            if d.valid(currentWorld) and d.valid(world) and currentWorld:GetAddress()==world:GetAddress()
                and d.valid(emitter) and d.valid(emitter:GetWorld())
                and emitter:GetWorld():GetAddress()==world:GetAddress()
                and d.objectPath(emitter:GetClass())=="/Script/AkAudio.AkComponent" then
                pcall(d.invoke,"/Script/Engine.ActorComponent:K2_DestroyComponent",emitter,emitter)
            end
        end
        if not ok then error(result,0)end
        return result
    end
    local function play(step,actor,pawn,ending,epoch,receipt,row)
        check(actor,pawn,ending,epoch)
        if step.templateField then
            local output={}
            if pawn:GetNiagaraTemplate(actor[step.templateField],output)~=true or not d.valid(output.OutTemplate)then return false end
            check(actor,pawn,ending,epoch)
        end
        if step.kind=="spawned_component"then return playSpawned(step,actor,pawn,ending,epoch,receipt,row)end
        local emitter=actor
        if step.kind=="component"then
            emitter=actor[step.component]
            assert(d.valid(emitter) and d.valid(emitter:GetOwner())
                and emitter:GetOwner():GetAddress()==actor:GetAddress(),"Authored audio component is unavailable")
        elseif step.kind=="location"then emitter=point(actor,step.location,pawn,ending,epoch)
        elseif step.kind=="instigator"then emitter=pawn end
        local cue=d.findObject(step.cue)
        local cdo=d.findObject(AUDIO_CDO)
        assert(d.valid(cue) and d.valid(cdo),"Authored audio cue or library is unavailable")
        check(actor,pawn,ending,epoch)
        local name=step.kind=="component" and "AkEventComponentWithInstigator"
            or step.kind=="location" and "AkEventLocation" or "AkEventActorWithInstigator"
        local id=d.invoke(AUDIO..name,cdo,cue,emitter,pawn,actor)
        assert(finite(id) and id==math.floor(id),"Audio library returned no playing ID")
        row.lastPlayingId=id
        if id==0 then row.zeroReturns=row.zeroReturns+1;return false end
        if step.loop then
            -- The sound can outlive reentrant Stop during native dispatch. Retire
            -- that returned ID immediately instead of retaining it in a dead epoch.
            self.playing[id]=true
            receipt.ids[#receipt.ids+1]=id
            local current,reason=pcall(check,actor,pawn,ending,epoch)
            if not current then stopIds({id},0,4);error(reason,0)end
        end
        check(actor,pawn,ending,epoch)
        return true
    end
    local function dispatch(recipe,value)
        if self.busy or not self.armed or not d.active()then return end
        local row=tally(recipe.key)
        -- A loop must not begin if its paired native destruction hook failed.
        if recipe.endKey and not self.installed[recipe.endKey]then row.rejected=row.rejected+1;return end
        local actor=unbox(value)
        if not d.valid(actor) then row.rejected=row.rejected+1;return end
        local actorClass=d.objectPath(actor:GetClass())
        if actorClass~=recipe.class and not (recipe.derived and recipe.derived[actorClass]) then row.rejected=row.rejected+1;return end
        self.busy=true
        local epoch=self.epoch
        local ownedBorn
        local ok,err=pcall(function()
            local actorKey=identity(actor)
            local key=actorKey.."|"..recipe.event
            if self.receipts[key]then row.duplicates=row.duplicates+1;return end
            local ending=recipe.event=="ReceiveDestroyed" or recipe.ending==true
            local born=self.receipts[actorKey.."|"..(recipe.startEvent or "ReceiveBeginPlay")]
            if ending and (not born or born.class~=actorClass)then row.rejected=row.rejected+1;return end
            if ending and born.ended then row.duplicates=row.duplicates+1;return end
            if ending then ownedBorn=born end
            local pawn,bot=d.resolve(actor,ending)
            if not d.valid(pawn) or not live(epoch)then
                if ownedBorn then stopIds(ownedBorn.ids,0,4)end
                row.rejected=row.rejected+1;return
            end
            if recipe.prepare then
                if type(d.prepare)~="function" or d.prepare(recipe.prepare,actor,pawn)~=true then row.rejected=row.rejected+1;return end
                check(actor,pawn,ending,epoch)
            end
            -- Do not evict a still-playing loop to make room. Bounded, silent
            -- rejection is preferable to an unowned ambient loop or replay.
            if not ending and #self.order>=LIMIT then
                local evict
                for index,key in ipairs(self.order)do
                    local playing=false
                    for _,id in ipairs(self.receipts[key].ids)do if self.playing[id]then playing=true;break end end
                    if not playing then evict=index;break end
                end
                if not evict then row.rejected=row.rejected+1;return end
                local old=table.remove(self.order,evict);self.receipts[old]=nil
            end
            local receipt={class=actorClass,ids={}}
            -- End does not consume another receipt slot: even saturation must
            -- permit the event that retires an already owned ambient loop.
            if ending then born.ended=true
            else self.receipts[key]=receipt;self.order[#self.order+1]=key end
            row.attempted=row.attempted+1
            check(actor,pawn,ending,epoch)
            if recipe.stop then
                local failure=stopIds(born.ids,recipe.stop.transition,recipe.stop.curve)
                assert(not failure,failure)
            end
            local endSucceeded=true
            for _,step in ipairs(recipe.steps)do
                if play(step,actor,pawn,ending,epoch,receipt,row)then
                    row.returned=row.returned+1
                    if bot and self.epoch==epoch then self.botReturns=self.botReturns+1 end
                else row.rejected=row.rejected+1;endSucceeded=false end
            end
            if ending and not recipe.stop then
                -- These recipes emit the original Wwise stop event. The event
                -- owns its authored transition, so do not issue a second stop.
                if endSucceeded then for _,id in ipairs(born.ids)do self.playing[id]=nil end
                else stopIds(born.ids,0,4)end
            end
        end)
        self.busy=false
        if not ok then
            if ownedBorn then stopIds(ownedBorn.ids,0,4)end
            if err==cancelled then row.rejected=row.rejected+1
            else row.failures=row.failures+1;row.lastError=tostring(err)end
        end
    end
    function self.install()
        local complete=true
        for _,recipe in ipairs(recipes)do
            if not self.installed[recipe.key]then
                if self.installAttempted[recipe.key]then complete=false
                else
                local ok,err=pcall(function()
                    d.loadClass(recipe.class)
                    assert(d.valid(d.findObject(recipe.class..":"..recipe.event)),"Authored audio event unavailable")
                    self.installAttempted[recipe.key]=true
                    RegisterHook(recipe.class..":"..recipe.event,function(context)dispatch(recipe,context)end)
                end)
                self.installed[recipe.key]=ok
                if not ok then self.installErrors[recipe.key]=tostring(err);local row=tally(recipe.key);row.failures=row.failures+1;row.lastError=tostring(err);complete=false end
                end
            end
        end
        return complete
    end
    function self.start()
        if self.armed then return true end
        self.epoch=self.epoch+1;self.receipts={};self.order={};self.playing={};self.coverage={}
        self.botReturns=0
        self.armed=true
        return self.install()
    end
    function self.stop()
        self.armed=false;self.epoch=self.epoch+1
        local ids={};for id in pairs(self.playing)do ids[#ids+1]=id end
        local failure=stopIds(ids,0,4)
        self.receipts={};self.order={}
        return failure==nil,failure
    end
    function self.status()
        local rows={}
        for _,recipe in ipairs(recipes)do
            local c=tally(recipe.key)
            rows[#rows+1]={key=recipe.key,installed=self.installed[recipe.key]==true,attempted=c.attempted,
                returned=c.returned,rejected=c.rejected,duplicates=c.duplicates,failures=c.failures,
                zeroReturns=c.zeroReturns,lastPlayingId=c.lastPlayingId,
                lastError=c.lastError~="none" and c.lastError or self.installErrors[recipe.key] or "none"}
        end
        local loops=0;for _ in pairs(self.playing)do loops=loops+1 end
        return {active=self.armed,epoch=self.epoch,loops=loops,recipes=rows,botReturns=self.botReturns}
    end
    return self
end
return M
