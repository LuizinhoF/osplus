-- Practice's native SetNewAbilityForSlot gives a new spec and overwrites the
-- pawn's handle map without retiring the old input binding. Observe the proven
-- Nao recast and X/Zentaro/Mako Strike transitions below;
-- retire only their captured outgoing spec, after the callback and cast end.
-- No target, cooldown, input, active-cast or shared auxiliary state is changed.
--
-- Owner: Lua owns scalar transition receipts. The existing session pump calls
-- pulse; without an observed transition it performs no discovery/native reads.
-- start(validateCharacter, log): validator must enforce admitted host Practice
-- and connected human ownership, returning world, controller, PlayerState, ASC.
-- stop revokes receipts before travel/exit. Hooks remain inert outside start.
-- The session's character request PRE/POST also forwards observeDeparture and
-- finishDeparture so an immediate selection cannot strand an observed handle.
local M = {}
local ROUTE = "/Script/Prometheus.PMCharacter:SetNewAbilityForSlot"
local session, installed, attempted, busy = nil, false, false, false
local last = {active=false}
local MAX_SPECS, MAX_PENDING, MAX_NESTING, MAX_SECONDS = 1024, 64, 8, 10
local families, requests = {}, {}
-- Pairs come from the shipping SetNewAbilityForSlot callers and AbilityData's
-- actual AbilityClass, not a name substitution. In particular AD_LightDash is
-- Zentaro's empowered slot 1. Auxiliary/event grants are deliberately absent.
local contracts = {
    C_Healer_C={
        [3]={
            {"AD_GrowingBomb", "Characters/Healer/Abilities/Primary/GA_GrowingBomb"},
            {"AD_GrowingBombRecast", "Characters/Healer/Abilities/Primary/GA_GrowingBombRecast"}},
        [4]={
            {"AD_HealDash", "Characters/Healer/Abilities/Special/GA_HealDash"},
            {"AD_BlindingAegisHealerRecast", "Characters/Healer/Abilities/Special/GA_BlindingAegisHealerRecast"}}},
    C_HulkingBeast_C={[1]={
        {"AD_Strike_Med_HulkingBeast", "Blueprints/Abilities/Strike/GA_Strike_Med_HulkingBeast"},
        {"AD_XStrike", "Characters/HulkingBeast/Abilities/XStrike/GA_XStrike"}}},
    C_FlashySwordsman_C={[1]={
        {"AD_Strike_FlashySwordsman", "Blueprints/Abilities/Strike/GA_FlashySwordsman_Strike"},
        {"AD_LightDash", "Characters/FlashySwordsman/Abilities/LightDash/GA_LightDash"}}},
    C_DrumOni_C={[1]={
        {"AD_DrumOniStrike", "Characters/DrumOni/Abilities/StrikePassive/GA_DrumOniStrike"},
        {"AD_DrumOniStrikeEnhanced", "Characters/DrumOni/Abilities/StrikePassive/GA_DrumOniStrikeEnhanced"}}},
}
for character, slots in pairs(contracts) do
    families[character], requests[character] = {}, {}
    for slot, entries in pairs(slots) do
        families[character][slot] = {}
        for _, entry in ipairs(entries) do
            local data, relative = entry[1], entry[2]
            local leaf = relative:match("([^/]+)$")
            local ability = "/Game/Prometheus/" .. relative .. "." .. leaf .. "_C"
            families[character][slot][ability] = true
            requests[character]["/Game/Prometheus/DataAssets/AbilityData/" .. data .. "." .. data] =
                {slot=slot, ability=ability}
        end
    end
end
local function valid(o) return o ~= nil and o:IsValid() end
local function path(o) return valid(o) and o:GetFullName():match("^[^ ]+ (.+)$") or nil end
local function same(a,b) return valid(a) and valid(b) and a:GetAddress()==b:GetAddress() end
local function kind(o) return valid(o) and o:GetClass():GetFName():ToString() or "none" end
local function unwrap(v)
    if type(v) ~= "userdata" then return v end
    local ok,value=pcall(function() return v:get() end)
    if ok then return value end -- false is a value, not an absent wrapper
    return v
end
local function integer(value,minimum,maximum)
    assert(type(value)=="number" and value%1==0 and value>=minimum and value<=maximum,
        "Unexpected ability slot scalar")
    return value
end
local function report(s,message)
    if s.log then pcall(s.log,"ABILITY_SLOT " .. message) end
end
local function failed(s,problem)
    s.errors=s.errors+1; s.error=tostring(problem)
    report(s,"retirement unavailable: " .. s.error)
end
local function granted(pawn)
    local values,protected,bySlot,count=pawn.GrantedAbilities,{},{},0
    assert(#values<=16,"Unexpected granted ability count")
    values:ForEach(function(slot,value)
        count=count+1; assert(count<=16,"Granted ability iteration limit exceeded")
        slot,value=slot:get(),value:get()
        integer(slot,0,5)
        local handle=integer(value.Handle,1,2147483647)
        assert(bySlot[slot]==nil,"Duplicate granted ability slot")
        protected[handle],bySlot[slot]=true,handle
    end)
    return protected,bySlot
end
local function classFor(pawn,slot)
    local values,result,count=pawn.CharacterAbilities,nil,0
    assert(#values<=16,"Unexpected character ability count")
    values:ForEach(function(key,value)
        count=count+1; assert(count<=16,"Character ability iteration limit exceeded")
        if key:get()==slot then
            assert(result==nil,"Duplicate character ability slot")
            result=path(value:get())
            assert(result,"Character ability class unavailable")
        end
    end)
    return result
end
local function specFor(asc,handle)
    local values,result=asc.ActivatableAbilities.Items,nil
    local count=integer(values:GetArrayNum(),0,MAX_SPECS)
    for index=1,count do
        local spec=unwrap(values[index])
        if spec.Handle.Handle==handle then
            assert(result==nil,"Duplicate native ability handle")
            assert(valid(spec.Ability),"Native ability definition unavailable")
            local instanceActive=false
            -- ClearAbility also ends active instances. Check the reflected
            -- instance latch as well as ActiveCount before allowing removal.
            for _,instances in ipairs({spec.NonReplicatedInstances,spec.ReplicatedInstances}) do
                local instanceCount=integer(instances:GetArrayNum(),0,64)
                for instanceIndex=1,instanceCount do
                    local instance=unwrap(instances[instanceIndex])
                    assert(valid(instance) and path(instance:GetClass())==path(spec.Ability:GetClass()),
                        "Native ability instance definition changed")
                    local active=unwrap(instance.bIsActive)
                    local ending=unwrap(instance.bIsAbilityEnding)
                    assert(type(active)=="boolean" and type(ending)=="boolean",
                        "Native ability instance state unavailable")
                    instanceActive=instanceActive or active or ending
                end
            end
            result={handle=handle,ability=path(spec.Ability:GetClass()),
                active=integer(spec.ActiveCount,0,255),input=spec.InputID,
                instanceActive=instanceActive,pending=spec.PendingRemove==true,
                removeAfter=spec.RemoveAfterActivation==true}
        end
    end
    return result -- never return a borrowed TArray element across ClearAbility
end
local function context(s,pawn,receipt,departure)
    assert(session==s,"Ability slot session changed")
    local world,pc,ps,asc=s.validate(pawn)
    assert(session==s and valid(world) and valid(pc) and valid(ps) and valid(asc)
        and valid(pawn) and (departure or families[kind(pawn)]) and pawn:HasAuthority()
        and pc:HasAuthority() and ps:HasAuthority() and not ps:IsABot()
        and same(pawn:GetWorld(),world) and same(pc:GetWorld(),world) and same(ps:GetWorld(),world)
        and same(pc.Pawn,pawn) and same(pawn:GetController(),pc) and same(pc.PlayerState,ps)
        and same(pawn.PlayerState,ps) and same(ps:GetPawn(),pawn) and same(ps:GetOwner(),pc)
        and same(ps.AbilitySystemComponent,asc) and same(asc.OwnerActor,ps) and same(asc.AvatarActor,pawn)
        and pawn:IsFullyInitialized() and not pawn:IsDead() and not pawn:IsActorBeingDestroyed(),
        "Ability slot owner changed")
    if receipt then
        assert(world:GetAddress()==receipt.world and path(world)==receipt.worldPath
            and pc:GetAddress()==receipt.pc and path(pc)==receipt.pcPath
            and ps:GetAddress()==receipt.ps and path(ps)==receipt.psPath
            and pawn:GetAddress()==receipt.pawn and path(pawn)==receipt.pawnPath
            and asc:GetAddress()==receipt.asc and path(asc)==receipt.ascPath,
            "Ability slot transition owner was replaced")
    end
    return world,pc,ps,asc
end
local function candidate(pawnValue,dataValue,slotValue)
    local pawn,data,slot=unwrap(pawnValue),unwrap(dataValue),unwrap(slotValue)
    if not valid(pawn) then return end
    local character=kind(pawn)
    if not families[character] or not families[character][slot] then return end
    local requested=requests[character][path(data)]
    if not requested or requested.slot~=slot then return end
    return pawn,slot,requested.ability
end
local function departing(s,pawn)
    local receipt=s.departures[pawn:GetAddress()]
    if receipt and receipt.pawnPath==path(pawn) and os.time()<receipt.deadline then return receipt end
end
local function copyOwner(receipt)
    local result={}
    for _,key in ipairs({"world","worldPath","pc","pcPath","ps","psPath","pawn","pawnPath","asc","ascPath",
        "requestedCharacter","deadline","requestReturned"}) do result[key]=receipt[key] end
    return result
end
local function departureOwner(s,receipt,pawn)
    assert(session==s and pawn:GetAddress()==receipt.pawn and path(pawn)==receipt.pawnPath
        and kind(pawn)==receipt.character and pawn:HasAuthority()
        and pawn:GetWorld():GetAddress()==receipt.world and path(pawn:GetWorld())==receipt.worldPath,
        "Ability slot teardown source changed")
    local pc=StaticFindObject(receipt.pcPath)
    assert(valid(pc) and pc:GetAddress()==receipt.pc and valid(pc.Pawn),"Ability slot teardown controller unavailable")
    -- Admission is checked through the controller's current pawn. The source
    -- pawn may already be unpossessed/destroying; it is only an observation key.
    local world,owner,ps,asc=s.validate(pc.Pawn)
    assert(session==s and same(owner,pc) and world:GetAddress()==receipt.world and path(world)==receipt.worldPath
        and ps:GetAddress()==receipt.ps and path(ps)==receipt.psPath and pc:HasAuthority() and ps:HasAuthority()
        and same(pc:GetWorld(),world) and same(ps:GetWorld(),world)
        and not ps:IsABot() and same(pc.PlayerState,ps) and same(ps:GetOwner(),pc)
        and asc:GetAddress()==receipt.asc and path(asc)==receipt.ascPath and same(asc.OwnerActor,ps)
        and same(ps.AbilitySystemComponent,asc),"Ability slot teardown owner changed")
    return pc,ps,asc
end
local function addPending(s,receipt)
    local count=0
    for _,prior in pairs(s.pending) do
        count=count+1
        assert(prior.asc~=receipt.asc or prior.outgoing~=receipt.outgoing,"Duplicate ability slot receipt")
    end
    assert(count<MAX_PENDING,"Ability slot pending limit exceeded")
    s.serial=s.serial+1; s.pending[s.serial]=receipt; s.observed=s.observed+1
    return s.serial
end
local function before(pawnValue,dataValue,slotValue)
    local s=session; if not s then return end
    local ok,problem=pcall(function()
        local pawn,slot,replacement=candidate(pawnValue,dataValue,slotValue)
        if not pawn then return end
        local key=tostring(pawn:GetAddress()) .. ":" .. slot
        local frames=s.frames[key] or {}; s.frames[key]=frames
        if #frames>=MAX_NESTING then
            M.stop() -- unmatched overflow POST must never pop an outer receipt
            error("Ability slot hook nesting limit exceeded")
        end
        -- Keep a frame even if validation fails, so POST cannot consume a
        -- containing callback's receipt. Nested same-slot calls fail closed.
        local frame={}; frames[#frames+1]=frame
        if #frames>1 then
            for _,outer in ipairs(frames) do outer.nested=true end
            return
        end
        local departure=departing(s,pawn)
        if departure then
            -- RemoveAbilities can clear Strike before ending X's ultimate.
            -- Its OnEnd then gives a fresh base Strike into that visited slot.
            -- Observe the NEW handle without requiring the removed old spec.
            local initial=departure.slots[slot]
            if not initial then return end
            local asc=StaticFindObject(departure.ascPath)
            assert(valid(asc) and asc:GetAddress()==departure.asc,"Ability slot teardown ASC changed")
            local _,slots=granted(pawn)
            local handle=slots[slot]
            local outgoing=handle and specFor(asc,handle)
            local removed=outgoing and (outgoing.pending or outgoing.removeAfter)
                or (not outgoing and initial.materialized and (not handle or handle==initial.handle))
            local pc=StaticFindObject(departure.pcPath)
            local changed=valid(pc) and valid(pc.Pawn) and pc.Pawn:GetAddress()~=departure.pawn
            -- After a rejected/no-op request, an ordinary ultimate end still
            -- follows the normal replacement path. Absence of a queued add is
            -- not proof of removal: only the initially materialized handle or
            -- an explicit native removal flag can establish that here.
            if not departure.requestReturned or removed or changed then
                frame.departure=departure
                frame.beforeHandle,frame.outgoing=handle,outgoing
                frame.nativeRemoved=removed
                return
            end
        end
        local world,pc,ps,asc=context(s,pawn)
        local _,slots=granted(pawn)
        local handle=slots[slot]; if not handle then return end
        local outgoing=specFor(asc,handle)
        local deferred=false
        if not outgoing then
            -- GiveAbility returns a handle while the native scope lock queues
            -- its spec in AbilityPendingAdds. A second observed swap can use
            -- that handle before it appears in Items. Only an exact preceding
            -- receipt can supply its class; pulse verifies the actual spec.
            for _, prior in pairs(s.pending) do
                if prior.pawn==pawn:GetAddress() and prior.pawnPath==path(pawn)
                    and prior.asc==asc:GetAddress() and prior.ascPath==path(asc)
                    and prior.slot==slot and prior.replacement==handle then
                    outgoing={ability=prior.replacementClass}
                    deferred=true
                    break
                end
            end
        end
        if not outgoing or not families[kind(pawn)][slot][outgoing.ability]
            or outgoing.pending or outgoing.removeAfter then return end
        assert(classFor(pawn,slot)==outgoing.ability,"Ability slot outgoing map definition changed")
        frame.receipt={world=world:GetAddress(),worldPath=path(world),pc=pc:GetAddress(),pcPath=path(pc),
            ps=ps:GetAddress(),psPath=path(ps),pawn=pawn:GetAddress(),pawnPath=path(pawn),
            asc=asc:GetAddress(),ascPath=path(asc),slot=slot,outgoing=handle,ability=outgoing.ability,
            requested=replacement,outgoingDeferred=deferred,deadline=os.time()+MAX_SECONDS}
    end)
    if not ok then failed(s,problem) end
end
local function after(pawnValue,dataValue,slotValue)
    local s=session; if not s then return end
    local ok,problem=pcall(function()
        local pawn,slot,replacement=candidate(pawnValue,dataValue,slotValue)
        if not pawn then return end
        local key=tostring(pawn:GetAddress()) .. ":" .. slot
        local frames=s.frames[key]; if not frames or #frames==0 then return end
        local frame=table.remove(frames)
        if #frames==0 then s.frames[key]=nil end
        if frame.departure and not frame.nested then
            local departure=frame.departure
            assert(departing(s,pawn)==departure,"Ability slot teardown observation expired")
            local asc=StaticFindObject(departure.ascPath)
            assert(valid(asc) and asc:GetAddress()==departure.asc,"Ability slot teardown ASC changed")
            local _,slots=granted(pawn)
            local handle=slots[slot]
            if not handle or handle==frame.beforeHandle then return end
            assert(classFor(pawn,slot)==replacement,"Ability slot teardown replacement map changed")
            local current=specFor(asc,handle)
            assert(not current or current.ability==replacement,"Ability slot teardown replacement definition changed")
            local receipt=copyOwner(departure)
            receipt.slot,receipt.outgoing,receipt.ability=slot,handle,replacement
            receipt.replacement,receipt.replacementClass=handle,replacement
            receipt.departure,receipt.teardown,receipt.outgoingDeferred=true,true,current==nil
            local serial=addPending(s,receipt)
            s.teardownObserved=s.teardownObserved+1
            report(s,"observed handle=" .. handle .. " slot=" .. slot .. " class=" .. replacement .. " teardown=true")
            local ownerOK,pc,ps,ownedASC=pcall(departureOwner,s,departure,pawn)
            local outgoing=frame.outgoing
            if outgoing and not outgoing.pending and not outgoing.removeAfter
                and families[kind(pawn)][slot][outgoing.ability] then
                -- If native iteration reaches the ultimate before Strike, the
                -- new slot will be removed by native cleanup; the former slot
                -- still needs its ordinary captured-handle retirement.
                local old=copyOwner(departure)
                old.slot,old.outgoing,old.ability=slot,frame.beforeHandle,outgoing.ability
                old.replacement,old.replacementClass,old.departure=handle,replacement,true
                local oldSerial=addPending(s,old)
                if ownerOK then
                    local protected=granted(pc.Pawn)
                    local latest=specFor(ownedASC,old.outgoing)
                    if not protected[old.outgoing] and latest and latest.ability==old.ability
                        and latest.active==0 and not latest.instanceActive and not latest.pending and not latest.removeAfter then
                        s.pending[oldSerial]=nil
                        ownedASC:ClearAbility({Handle=old.outgoing})
                        departureOwner(s,departure,pawn)
                        local remaining=specFor(ownedASC,old.outgoing)
                        assert(not remaining or remaining.pending,"Ability slot native retirement did not complete")
                        s.retired=s.retired+1
                        report(s,"retired handle=" .. old.outgoing .. " slot=" .. slot .. " class=" .. old.ability
                            .. " replacement=" .. handle .. " teardown=false")
                    end
                end
            end
            -- A preceding ClearAbility may invoke native delegates. Re-read the
            -- exact source map and spec before considering the new grant.
            if ownerOK then
                pc,ps,ownedASC=departureOwner(s,departure,pawn)
                local _,latestSlots=granted(pawn)
                assert(latestSlots[slot]==handle and classFor(pawn,slot)==replacement,
                    "Ability slot teardown map changed during retirement")
                current=specFor(ownedASC,handle)
                assert(not current or current.ability==replacement,"Ability slot teardown definition changed during retirement")
            end
            local accepted=ownerOK and (not departure.requestReturned
                or (valid(ps.ChosenCharacterData) and path(ps.ChosenCharacterData)==departure.requestedCharacter))
            if accepted and (frame.nativeRemoved or pc.Pawn:GetAddress()~=departure.pawn)
                and (not current or (current.active==0 and not current.instanceActive)) then
                -- ClearAbility first removes this exact handle from pending
                -- adds; a materialized spec is removed/marked PendingRemove.
                -- GiveAbility has not activated a queued spec. This closes the
                -- input window before a replacement pawn can use the new grant.
                local protected=granted(pc.Pawn)
                if pc.Pawn:GetAddress()==departure.pawn or not protected[handle] then
                    s.pending[serial]=nil
                    ownedASC:ClearAbility({Handle=handle})
                    departureOwner(s,departure,pawn)
                    local remaining=specFor(ownedASC,handle)
                    assert(not remaining or remaining.pending,"Ability slot teardown retirement did not complete")
                    s.retired=s.retired+1
                    s.teardownRetired=s.teardownRetired+1
                    report(s,"retired handle=" .. handle .. " slot=" .. slot .. " class=" .. replacement .. " teardown=true")
                end
            end
            return
        end
        local receipt=frame.receipt
        if frame.nested or not receipt then return end
        assert(receipt.requested==replacement,"Ability slot hook arguments changed")
        local _,_,_,asc=context(s,pawn,receipt)
        local _,slots=granted(pawn)
        local handle=slots[slot]
        if not handle or handle==receipt.outgoing then return end -- no native replacement occurred
        local current=specFor(asc,handle)
        assert(classFor(pawn,slot)==replacement,"Ability slot replacement map definition changed")
        -- A locked GiveAbility returns before adding the replacement to Items.
        -- Absence is deferred, never accepted as proof of a class or removal.
        assert(not current or (current.ability==replacement and not current.pending and not current.removeAfter),
            "Ability slot replacement definition changed")
        receipt.replacement,receipt.replacementClass=handle,replacement
        receipt.replacementDeferred=current==nil
        -- Fast recasts can replace a slot twice before the pump. Carry a prior
        -- receipt only through this observed exact handle chain, never through
        -- an unrelated slot/map/ownership change.
        for _,prior in pairs(s.pending) do
            if prior.pawn==receipt.pawn and prior.asc==receipt.asc and prior.slot==slot
                and prior.replacement==receipt.outgoing and prior.replacementClass==receipt.ability then
                prior.replacement,prior.replacementClass=handle,replacement
                prior.replacementDeferred=receipt.replacementDeferred
            end
        end
        local serial=addPending(s,receipt)
        -- Strike passives can swap during the input/ability native scope lock.
        -- ClearAbility respects that lock (PendingRemove); TryActivateAbility
        -- rejects PendingRemove. Retire an already-inactive outgoing Strike at
        -- this boundary, before a second input can reuse it. Active/ending casts
        -- stay pending for the existing pump; their lifetime is never shortened.
        if slot==1 then M.pulse(serial) end
    end)
    if not ok then failed(s,problem) end
end
function M.observeDeparture(controllerValue,requestedValue)
    local s=session; if not s then return end
    local ok,problem=pcall(function()
        local pc,requested=unwrap(controllerValue),unwrap(requestedValue)
        if not valid(pc) or not valid(requested) or not valid(pc.Pawn) or not families[kind(pc.Pawn)] then return end
        local pawn=pc.Pawn
        local world,owner,ps,asc=context(s,pawn)
        assert(same(owner,pc) and valid(ps.ChosenCharacterData),"Ability slot departure selection unavailable")
        if path(ps.ChosenCharacterData)==path(requested) then return end
        local _,slots=granted(pawn)
        local sourceSlots={}
        for slot,handle in pairs(slots) do
            local family=families[kind(pawn)][slot]
            local ability=family and classFor(pawn,slot)
            if ability and family[ability] then
                local spec=specFor(asc,handle)
                assert(not spec or spec.ability==ability,"Ability slot departure definition changed")
                sourceSlots[slot]={handle=handle,ability=ability,materialized=spec~=nil}
            end
        end
        local count=0; for _ in pairs(s.departures) do count=count+1 end
        assert(count<MAX_PENDING,"Ability slot departure limit exceeded")
        s.departures[pawn:GetAddress()]={world=world:GetAddress(),worldPath=path(world),pc=pc:GetAddress(),pcPath=path(pc),
            ps=ps:GetAddress(),psPath=path(ps),pawn=pawn:GetAddress(),pawnPath=path(pawn),
            asc=asc:GetAddress(),ascPath=path(asc),slots=sourceSlots,requestedCharacter=path(requested),
            character=kind(pawn),requestReturned=false,deadline=os.time()+MAX_SECONDS}
        for _,receipt in pairs(s.pending) do
            if not receipt.departure and not receipt.departed and receipt.pawn==pawn:GetAddress()
                and receipt.pc==pc:GetAddress() then
                context(s,pawn,receipt)
                -- Transfer only an already-observed scalar handle; do not scan
                -- for preexisting orphan grants or capture unrelated abilities.
                receipt.departure=true; receipt.requestReturned=false
                receipt.requestedCharacter=path(requested); receipt.deadline=os.time()+MAX_SECONDS
            end
        end
    end)
    if not ok then failed(s,problem) end
end
function M.finishDeparture(controllerValue)
    local s=session; if not s then return end
    local ok,problem=pcall(function()
        local pc=unwrap(controllerValue); if not valid(pc) then return end
        for _,departure in pairs(s.departures) do
            if departure.pc==pc:GetAddress() and departure.pcPath==path(pc) then departure.requestReturned=true end
        end
        local teardown={}
        for _,receipt in pairs(s.pending) do
            if receipt.departure and receipt.pc==pc:GetAddress() and receipt.pcPath==path(pc) then
                receipt.requestReturned=true
            end
        end
        for key,receipt in pairs(s.pending) do
            if receipt.teardown and receipt.pc==pc:GetAddress() then teardown[#teardown+1]=key end
        end
        for _,key in ipairs(teardown) do M.pulse(key) end
    end)
    if not ok then failed(s,problem) end
end
local function finishReplacement(s,receipt)
    if not receipt.requestReturned then return false end
    local pc=StaticFindObject(receipt.pcPath)
    assert(valid(pc) and pc:GetAddress()==receipt.pc and same(pc:GetWorld(),StaticFindObject(receipt.worldPath))
        and valid(pc.PlayerState) and pc.PlayerState:GetAddress()==receipt.ps,
        "Ability slot departure controller changed")
    local pawn=pc.Pawn
    if not valid(pawn) or pawn:GetAddress()==receipt.pawn or not pawn:IsFullyInitialized() then return false end
    local world,owner,ps,asc=context(s,pawn,nil,true)
    assert(world:GetAddress()==receipt.world and path(world)==receipt.worldPath
        and owner:GetAddress()==receipt.pc and path(owner)==receipt.pcPath
        and ps:GetAddress()==receipt.ps and path(ps)==receipt.psPath
        and asc:GetAddress()==receipt.asc and path(asc)==receipt.ascPath
        and valid(ps.ChosenCharacterData) and path(ps.ChosenCharacterData)==receipt.requestedCharacter,
        "Ability slot departure destination changed")
    receipt.pawn,receipt.pawnPath=pawn:GetAddress(),path(pawn)
    receipt.departure,receipt.departed=false,true
    return true
end
function M.pulse(only)
    local s=session
    if not s or busy or next(s.frames)~=nil then return true end
    for key,receipt in pairs(s.departures) do
        if os.time()>=receipt.deadline then s.departures[key]=nil end
    end
    if next(s.pending)==nil then return true end
    busy=true
    local work={}
    for key in pairs(s.pending) do if not only or key==only then work[#work+1]=key end end
    for _,key in ipairs(work) do
        if session~=s then break end
        local receipt=s.pending[key]
        if receipt then
            local ok,problem=pcall(function()
                if os.time()>=receipt.deadline then
                    s.pending[key]=nil; s.expired=s.expired+1
                    report(s,"expired handle=" .. receipt.outgoing .. " slot=" .. receipt.slot)
                    return
                end
                if receipt.departure and not finishReplacement(s,receipt) then return end
                local pawn=StaticFindObject(receipt.pawnPath)
                local function current()
                    local _,_,ps,asc=context(s,pawn,receipt,receipt.departed)
                    local protected,slots=granted(pawn)
                    if receipt.departed then
                        assert(valid(ps.ChosenCharacterData) and path(ps.ChosenCharacterData)==receipt.requestedCharacter,
                            "Ability slot departed character changed")
                    else
                        assert(slots[receipt.slot]==receipt.replacement,"Ability slot changed outside observed transition")
                        assert(classFor(pawn,receipt.slot)==receipt.replacementClass,
                            "Ability slot replacement map definition changed")
                        local replacement=specFor(asc,receipt.replacement)
                        -- Native CharacterAbilities plus GrantedAbilities prove
                        -- the replacement even while GiveAbility's add is queued.
                        assert((not replacement and receipt.replacementDeferred) or (replacement
                            and replacement.ability==receipt.replacementClass
                            and not replacement.pending and not replacement.removeAfter),"Ability slot replacement retired")
                        if replacement then receipt.replacementDeferred=false end
                    end
                    return asc,protected
                end
                local asc,protected=current()
                if not asc then return end
                if protected[receipt.outgoing] then s.pending[key]=nil return end
                local outgoing=specFor(asc,receipt.outgoing)
                if not outgoing then
                    if receipt.outgoingDeferred then return end -- wait for native pending add before inspecting/removing
                    s.pending[key]=nil return
                end
                if outgoing.pending or outgoing.removeAfter then s.pending[key]=nil return end
                assert(outgoing.ability==receipt.ability,"Ability slot outgoing definition changed")
                if outgoing.active~=0 or outgoing.instanceActive then return end -- do not reenter an active OnEnd
                -- Retire before mutation. ClearAbility may run delegates, change
                -- ownership or defer RemoveAtSwap; an uncertain result is not retried.
                s.pending[key]=nil
                asc:ClearAbility({Handle=receipt.outgoing})
                current()
                local remaining=specFor(asc,receipt.outgoing)
                assert(not remaining or remaining.pending,"Ability slot native retirement did not complete")
                s.retired=s.retired+1
                if receipt.teardown then s.teardownRetired=s.teardownRetired+1 end
                report(s,"retired handle=" .. receipt.outgoing .. " slot=" .. receipt.slot
                    .. " class=" .. receipt.ability .. " replacement=" .. receipt.replacement
                    .. " departed=" .. tostring(receipt.departed==true) .. " teardown=" .. tostring(receipt.teardown==true))
            end)
            if not ok then s.pending[key]=nil; failed(s,problem) end
        end
    end
    busy=false
    return true
end
function M.stop()
    if session then
        last={active=false,observed=session.observed,retired=session.retired,expired=session.expired,
            errors=session.errors,error=session.error,pending=0,
            teardownObserved=session.teardownObserved,teardownRetired=session.teardownRetired}
    end
    session=nil
    return true
end
function M.start(validateCharacter,log)
    M.stop()
    local ok,problem=pcall(function()
        assert(type(validateCharacter)=="function","Ability slot admission validator required")
        if not installed then
            assert(not attempted,"Ability slot hook registration previously failed; restart required")
            local route=StaticFindObject(ROUTE)
            assert(valid(route) and kind(route)=="Function","Native ability slot event unavailable")
            attempted=true -- registration may partially succeed before an error
            RegisterHook(ROUTE,before,after); installed=true
        end
        session={validate=validateCharacter,log=log,frames={},pending={},departures={},serial=0,
            observed=0,retired=0,expired=0,errors=0,teardownObserved=0,teardownRetired=0}
    end)
    if not ok then M.stop() end
    return ok,not ok and tostring(problem) or nil
end
function M.status()
    local s=session; if not s then return last end
    local count=0; for _ in pairs(s.pending) do count=count+1 end
    return {active=true,pending=count,observed=s.observed,retired=s.retired,expired=s.expired,
        errors=s.errors,error=s.error,teardownObserved=s.teardownObserved,teardownRetired=s.teardownRetired}
end
return M
