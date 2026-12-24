-- Source-reviewed creation cosmetics. Gameplay, collision and native multicast
-- remain native. The coordinator validates the current cast owner per event.
-- only scalar identities survive a callback, with no timers or world scans.
local M={}
local ROOT="/Game/Prometheus/Characters/"
local CYCLONE=ROOT.."GravityMage/Abilities/Cyclone/HV_Cyclone.HV_Cyclone_C"
local GALE=ROOT.."GravityMage/Abilities/Galeforce/HV_Galeforce.HV_Galeforce_C"
local SEED=ROOT.."Healer/Abilities/Secondary/HV_Seed.HV_Seed_C"
local BOMB=ROOT.."Healer/Abilities/Secondary/HV_SeedBomb.HV_SeedBomb_C"
local WALL=ROOT.."DrumOni/Abilities/Special/HV_DrumTrapWall_Base.HV_DrumTrapWall_Base_C"
local walls={[WALL]=true,
    [ROOT.."DrumOni/Abilities/Special/HV_DrumTrapWall_InnerTriangle.HV_DrumTrapWall_InnerTriangle_C"]=true,
    [ROOT.."DrumOni/Abilities/Special/HV_DrumTrapWall_OuterTriangle.HV_DrumTrapWall_OuterTriangle_C"]=true}
local LIB="/Script/Prometheus.Default__PMGameplayStatics"
local SPAWN="/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystemWithId"
local CREATE="/Script/Prometheus.PMGameplayStatics:CreateSystemAttached"
local AUDIO="/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:AkEventLocation"
local AUDIO_CDO="/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C"
local DESTROY="/Script/Engine.ActorComponent:K2_DestroyComponent"
local events={
    {key="finii_cyclone_begin",class=CYCLONE,event="ReceiveBeginPlay",pair="finii_cyclone_end"},
    {key="finii_cyclone_end",class=CYCLONE,event="ReceiveDestroyed",ending=true,born="finii_cyclone_begin"},
    {key="finii_galeforce",class=GALE,event="ReceiveBeginPlay"},
    {key="nao_seed_activate",class=BOMB,event="ReceiveBeginPlay"},
    {key="nao_seed_disarm",class=SEED,event="OnRep_bEnemySteppedOnSeed",disabled=true},
    {key="mako_wall_begin",class=WALL,event="ReceiveBeginPlay",classes=walls,pair="mako_wall_end"},
    {key="mako_wall_end",class=WALL,event="ReceiveDestroyed",classes=walls,ending=true,born="mako_wall_begin"},
}
local function finite(n)return type(n)=="number" and n==n and math.abs(n)<math.huge end
local function vec(v,k)
    assert(v and finite(v.X) and finite(v.Y) and finite(v.Z),"Creation vector unavailable")
    k=k or 1;return {X=v.X*k,Y=v.Y*k,Z=v.Z*k}
end
local function rot(v)
    assert(v and finite(v.Pitch) and finite(v.Yaw) and finite(v.Roll),"Creation rotation unavailable")
    return {Pitch=v.Pitch,Yaw=v.Yaw,Roll=v.Roll}
end
local function id(o)return tostring(o:GetAddress()).."|"..o:GetFullName()end
local function unbox(o)
    if type(o)=="userdata"then local ok,v=pcall(function()return o:get()end);if ok then return v end end
    return o
end

function M.new(d)
    for _,key in ipairs({"resolve","valid","objectPath","loadClass","invoke","findObject","active","world","name"})do
        assert(type(d[key])=="function","Creation effects missing provider: "..key)
    end
    local self={armed=false,epoch=0,busy=false,installed={},installAttempted={},receipts={},order={},owned={},coverage={}}
    local cancelled={}
    local function tally(key)
        if not self.coverage[key]then self.coverage[key]={observed=0,attempted=0,returned=0,rejected=0,duplicates=0,failed=0,last="not_observed"}end
        return self.coverage[key]
    end
    local function current(actor,pawn,recipe,epoch)
        if not self.armed or self.epoch~=epoch or not d.active() or not d.valid(actor) or not d.valid(pawn)then error(cancelled)end
        local now,bot=d.resolve(actor,recipe.ending==true or recipe.disabled==true)
        if not d.valid(now) or id(now)~=id(pawn) or self.epoch~=epoch or not self.armed then error(cancelled)end
        -- A prediction owner can lag a swap. Never emit on another striker
        -- or mix their team color with the current AI's skin and sound.
        if bot then
            local owner=actor:GetOwnerPlayerState()
            if not d.valid(owner) or not d.valid(pawn.PlayerState) or id(owner)~=id(pawn.PlayerState) then error(cancelled)end
        end
    end
    local function destroy(receipt)
        if not receipt then return end
        local world=d.world()
        if not d.valid(world) or id(world)~=receipt.world then self.owned[receipt.identity]=nil;return end
        local component=d.findObject(receipt.path)
        if d.valid(component) and id(component)==receipt.identity and d.valid(component:GetWorld())
            and id(component:GetWorld())==receipt.world and d.objectPath(component:GetClass())=="/Script/Niagara.NiagaraComponent"then
            d.invoke(DESTROY,component,component)
        end
        -- An uncertain native failure retains the scalar receipt for Stop retry.
        -- Never lose cleanup ownership merely because dispatch was attempted.
        self.owned[receipt.identity]=nil
    end
    local function capture(component)
        if not d.valid(component)then return nil end
        assert(d.objectPath(component:GetClass())=="/Script/Niagara.NiagaraComponent","Creation renderer returned wrong component")
        local world=d.world()
        assert(d.valid(world) and d.valid(component:GetWorld()) and id(world)==id(component:GetWorld()),"Creation component world differs")
        local receipt={identity=id(component),path=d.objectPath(component),world=id(world)}
        self.owned[receipt.identity]=receipt
        return receipt
    end
    local function library(path)
        local value=d.findObject(path);assert(d.valid(value),"Creation library unavailable: "..path);return value
    end
    local function skin(pawn,name)
        local bucket={}
        if pawn:GetNiagaraTemplate(name,bucket)~=true or not d.valid(bucket.OutTemplate)then return nil end
        return bucket.OutTemplate
    end
    local function audio(actor,location,mix,cue)
        local event=library(cue)
        local result=d.invoke(AUDIO,library(AUDIO_CDO),event,location,mix,actor)
        assert(finite(result),"Creation sound returned invalid playing ID")
        return result
    end
    local function perform(recipe,actor,pawn,epoch,receipt,bot)
        local ps=actor:GetOwnerPlayerState()
        if bot and (not d.valid(ps) or not d.valid(pawn.PlayerState) or id(ps)~=id(pawn.PlayerState)) then error(cancelled)end
        assert(d.valid(ps),"Creation owner unavailable")
        local function check()current(actor,pawn,recipe,epoch)end
        local key=recipe.key
        if key=="finii_cyclone_begin" or key=="finii_cyclone_end"then
            -- HV_Cyclone 5195..5637 / 7602..8044. Native BeginPlay skips the
            -- persistent field; native authority destruction also skips cleanup.
            if key=="finii_cyclone_begin" and d.valid(actor.SpawnVFX)then return "native_component"end
            local template=skin(pawn,key=="finii_cyclone_begin" and actor.CycloneCastVFXId or actor.CycloneEndVFXId)
            check()
            if template then
                local anchor=actor.VFX
                assert(d.valid(anchor) and d.valid(anchor:GetOwner()) and id(anchor:GetOwner())==id(actor),"Cyclone visual anchor differs")
                local location,rotation=vec(anchor:K2_GetComponentLocation()),rot(anchor:K2_GetComponentRotation())
                local scale=vec(actor.VolumeSize,0.01);check()
                local component=d.invoke(CREATE,library(LIB),ps,template,location,rotation,scale,true,true,true,false)
                if key=="finii_cyclone_begin"then
                    receipt.component=capture(component);check()
                    if receipt.component then actor.SpawnVFX=component end
                end
                check()
            end
            return template and "rendered" or "missing_template"
        elseif key=="finii_galeforce"then
            -- HV_Galeforce 1549..1869: each authored short pulse gets its own
            -- activation burst. GA_Galeforce's earlier cursor preview is separate.
            local location=vec(actor:K2_GetActorLocation());local scale=vec(actor.VolumeSize,0.009999999776482582)
            check();d.invoke(SPAWN,library(LIB),actor.NiagaraId,ps,location,{Pitch=0,Yaw=0,Roll=0},scale,-1,false,true,true,true,true,0)
            check();audio(actor,location,actor:GetInstigator(),"/Game/WwiseAudio/Events/sfx/sfx_cha/sfx_cha_fini/sfx_cha_fini_doubletake_explode.sfx_cha_fini_doubletake_explode")
        elseif key=="nao_seed_activate"then
            -- PMPlayerState.AttributeSet and PMAttributeSet.CreationSize are
            -- reflected native fields. Borrow CurrentValue synchronously; no
            -- GameplayAttribute/FFieldPath is fabricated across the Lua boundary.
            local attributes=ps.AttributeSet
            assert(d.valid(attributes) and d.objectPath(attributes:GetClass())=="/Script/Prometheus.PMAttributeSet","Seed attributes unavailable")
            local increase=attributes.CreationSize.CurrentValue
            local base=actor.DefaultVFXScale
            assert(finite(increase) and finite(base),"Seed authored visual scale unavailable")
            local scale=vec(d.invoke("/Script/Prometheus.PMGameplayStatics:GetModifiedCircleSizeByAreaIncrease",library(LIB),1+increase,{X=base,Y=base,Z=base},false))
            scale.Z=1;local location=vec(actor:K2_GetActorLocation());check()
            d.invoke(SPAWN,library(LIB),actor.AOEVFX,ps,location,{Pitch=0,Yaw=0,Roll=0},scale,-1,false,true,true,true,true,0)
            check()
            local capsule=actor.Capsule
            assert(d.valid(capsule) and d.valid(capsule:GetOwner()) and id(capsule:GetOwner())==id(actor),"Seed capsule differs")
            local overlapping={}
            d.invoke("/Script/Engine.PrimitiveComponent:GetOverlappingActors",capsule,overlapping,library("/Game/Prometheus/Blueprints/Core/Character_Base.Character_Base_C"))
            check()
            -- First filtered overlap is the authored mix owner, including nil
            -- for an empty array. It is deliberately not replaced with caster.
            local mix=unbox(overlapping[1]);if not d.valid(mix)then mix=nil end
            audio(actor,location,mix,"/Game/WwiseAudio/Events/sfx/sfx_cha/sfx_cha_healer/sfx_cha_healer_proximitydrone_activate.sfx_cha_healer_proximitydrone_activate")
        elseif key=="nao_seed_disarm"then
            assert(actor.bEnemySteppedOnSeed==true,"Seed disarm flag changed")
            check();d.invoke(SEED..":SpawnSteppedOnEffects",actor)
        elseif key=="mako_wall_begin" or key=="mako_wall_end"then
            -- Both data-only triangle children inherit this exact event. Native
            -- destruction already destroys the component field on all roles.
            if key=="mako_wall_begin" and d.valid(actor["DrumTrapWall VFX Component"])then return "native_component"end
            local location,rotation,scale=vec(actor:K2_GetActorLocation()),rot(actor:K2_GetActorRotation()),vec(actor:GetActorScale3D())
            local name=key=="mako_wall_begin" and actor.DrumTrapVFXId or actor.DrumTrapDestructionVFX
            check()
            local component=d.invoke("/Script/Prometheus.PMPlayerState:SpawnNiagaraSystemWithId_Implementation",ps,name,location,rotation,scale,0,false,true,false,true,false)
            if key=="mako_wall_begin"then
                receipt.component=capture(component);check()
                if receipt.component then actor["DrumTrapWall VFX Component"]=component end
            end
        end
        check();return "rendered"
    end
    local function dispatch(recipe,value)
        if not self.armed or self.busy or not d.active()then return end
        local row=tally(recipe.key);row.observed=row.observed+1
        local actor=unbox(value)
        if not d.valid(actor)then row.rejected=row.rejected+1;return end
        local class=d.objectPath(actor:GetClass())
        if class~=recipe.class and not(recipe.classes and recipe.classes[class])then row.rejected=row.rejected+1;return end
        if recipe.key=="nao_seed_disarm" and actor.bEnemySteppedOnSeed~=true then row.rejected=row.rejected+1;return end
        self.busy=true
        local receipt,born
        local ok,result=pcall(function()
            -- Departure/death can invalidate current owner admission before the
            -- real destruction callback. Retire an exact owned visual anyway;
            -- that does not admit a new cosmetic burst for the departed owner.
            if recipe.born then born=self.receipts[id(actor).."|"..recipe.born]end
            local pawn,bot=d.resolve(actor,recipe.ending==true or recipe.disabled==true)
            if not d.valid(pawn)then
                if born then destroy(born.component);born.component=nil end
                row.rejected=row.rejected+1;row.last="admission_rejected";return
            end
            local key=id(actor).."|"..recipe.key
            if self.receipts[key]then row.duplicates=row.duplicates+1;row.last="duplicate";return end
            if recipe.pair and not self.installed[recipe.pair]then row.rejected=row.rejected+1;row.last="cleanup_hook_unavailable";return end
            if recipe.born and not born then row.rejected=row.rejected+1;return end
            if #self.order>=512 then
                local old=table.remove(self.order,1);local previous=self.receipts[old]
                if previous and previous.component and self.owned[previous.component.identity]then
                    table.insert(self.order,1,old);row.rejected=row.rejected+1;row.last="receipt_capacity";return
                end
                self.receipts[old]=nil
            end
            receipt={};self.receipts[key]=receipt;self.order[#self.order+1]=key
            local epoch=self.epoch;row.attempted=row.attempted+1
            local outcome=perform(recipe,actor,pawn,epoch,receipt,bot)
            if born then destroy(born.component);born.component=nil end
            row.returned=row.returned+1;row.last=outcome
        end)
        if not ok then
            if receipt and receipt.component then pcall(destroy,receipt.component)end
            if born and born.component then pcall(destroy,born.component);born.component=nil end
            if result==cancelled then row.rejected=row.rejected+1;row.last="cancelled"
            else row.failed=row.failed+1;row.last=tostring(result)end
        end
        self.busy=false
    end
    function self.install()
        local ready=true
        for _,recipe in ipairs(events)do
            if not self.installed[recipe.key]then
            local ok,result=pcall(function()
                assert(not self.installAttempted[recipe.key],"Prior creation hook registration uncertain")
                d.loadClass(recipe.class)
                local fn=d.findObject(recipe.class..":"..recipe.event)
                assert(d.valid(fn),"Creation event unavailable")
                -- Pinned UE4SS Blueprint registrations match the full FName
                -- chain across package reloads. Re-registering appends a second
                -- callback, so retain this success for the module lifetime.
                if not self.installed[recipe.key] then
                    self.installAttempted[recipe.key]=true
                    RegisterHook(recipe.class..":"..recipe.event,function(value)dispatch(recipe,value)end)
                    self.installed[recipe.key]=true
                end
            end)
            if not ok then self.installed[recipe.key]=nil;tally(recipe.key).last="hook: "..tostring(result);ready=false end
            end
        end
        return ready
    end
    function self.start()
        if self.armed then return self.install()end
        if next(self.owned)~=nil then
            local clean=self.stop();if not clean then return false end
        end
        self.epoch=self.epoch+1;self.receipts={};self.order={};self.coverage={};self.armed=true
        return self.install()
    end
    function self.stop()
        self.armed=false;self.epoch=self.epoch+1
        local pending={};for _,receipt in pairs(self.owned)do pending[#pending+1]=receipt end
        local failure
        for _,receipt in ipairs(pending)do local ok,err=pcall(destroy,receipt);if not ok then failure=tostring(err)end end
        self.receipts={};self.order={};return failure==nil,failure
    end
    function self.status()
        local rows={};for _,recipe in ipairs(events)do local c=tally(recipe.key);rows[#rows+1]={key=recipe.key,
            observed=c.observed,attempted=c.attempted,returned=c.returned,rejected=c.rejected,duplicates=c.duplicates,failed=c.failed,last=c.last,installed=self.installed[recipe.key]~=nil}end
        local owned=0;for _ in pairs(self.owned)do owned=owned+1 end
        return {active=self.armed,owned=owned,recipes=rows}
    end
    return self
end
return M
