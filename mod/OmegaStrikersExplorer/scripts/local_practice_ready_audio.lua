-- Native SetInfo clears its ready-sound latch for a nonzero cooldown and
-- plays ui_info_ult_ready when the next update reaches zero. Practice's
-- continuous cooldown clearing repeats that transition after every cast.
-- Keep the existing local ultimate-widget latch armed while No Cooldowns is
-- enabled. The original native HUD update still owns all visuals/latch state;
-- no cooldown, activation, sound asset or replication value is changed.
local H = require("UEHelpers")
local M, session, last = {}, nil, {}
local installed = false
local ROUTE = "/Script/Prometheus.PMPlayerState:OnRep_AbilityLocalUIInfos"
local function valid(o) return o~=nil and o:IsValid() end
local function path(o) return valid(o) and o:GetFullName():match("^[^ ]+ (.+)$") or nil end
local function same(a,b) return valid(a) and valid(b) and a:GetAddress()==b:GetAddress() end
local function unwrap(v)
    if type(v)~="userdata" then return v end
    local ok,value=pcall(function() return v:get() end); return ok and value or v
end
local function current(s)
    local world,pc,_,gs=s.provider()
    assert(valid(world) and world:GetAddress()==s.world and valid(pc) and pc:GetAddress()==s.pc
        and valid(gs) and gs.CurrentMatchPhase==5 and pc:IsLocalController() and pc:IsInPracticeGameMode()
        and same(H.GetGameViewportClient():GetWorld(),world),"Ready audio Practice context changed")
    return world,pc,gs
end
local function beforeInfo(self)
    local s=session
    if not s then return end
    local notification=unwrap(self)
    if not valid(notification) or notification:GetAddress()~=s.ps then return end
    local ok,err=pcall(function()
        -- Ordinary HUD notifications need no repair. Read the live replicated
        -- setting in this notification's current world before the full session
        -- provider (which also checks matchmaking). Never cache this setting:
        -- enabling/disabling No Cooldowns must affect the very next callback.
        local notifiedWorld=notification:GetWorld()
        local viewport=H.GetGameViewportClient()
        if not valid(notifiedWorld) or notifiedWorld:GetAddress()~=s.world
            or not valid(viewport) or not same(viewport:GetWorld(),notifiedWorld) then return end
        local notifiedState=H.GetGameplayStatics():GetGameState(notifiedWorld)
        if not valid(notifiedState) or notifiedState.bCoolDownsDisabled~=true then return end
        local world,pc,gs=current(s)
        -- This native setting is replicated, so the same gate works before
        -- the host's notifier and a guest's normal replication notification.
        if gs.bCoolDownsDisabled~=true then return end
        local ps=pc.PlayerState
        if not same(ps,notification) or not ps:IsLocalPlayer() then return end
        for _,record in ipairs(s.buttons) do
            local button=StaticFindObject(record.path)
            if valid(button) and button:GetAddress()==record.address and same(button:GetWorld(),world)
                and same(button:GetOwningPlayer(),pc) and (record.legacy or same(button.PlayerState,ps))
                and button:GetClass():GetFName():ToString()==record.kind
                and button.AbilitySlot==4 and type(button["Prevent Spam"])=="boolean" then
                button["Prevent Spam"]=true
                s.guards=s.guards+1
            end
        end
    end)
    if not ok then s.errors=s.errors+1 s.error=tostring(err) end
end
function M.refresh()
    local s=session; if not s then return true end
    local ok,err=pcall(function()
        local world,pc=current(s); local ps=pc.PlayerState
        assert(valid(ps) and ps:IsLocalPlayer(),"Ready audio local PlayerState unavailable")
        local hud,buttons,_,legacy=s.nativeHud(world,pc,ps)
        assert(valid(hud) and type(buttons)=="table", "Ready audio current HUD unavailable")
        local records,counts={},{}
        local function include(button,isLegacy)
            if valid(button) and button.AbilitySlot==4 then
                local kind=isLegacy and "WBP_AbilityButton_PC_C" or "WBP_AbilityButton_PC_New_C"
                assert(same(button:GetWorld(),world) and same(button:GetOwningPlayer(),pc)
                    and button:GetClass():GetFName():ToString()==kind
                    and (isLegacy or same(button.PlayerState,ps)) and type(button["Prevent Spam"])=="boolean",
                    "Ready audio ultimate widget owner/latch changed")
                if isLegacy then
                    -- Legacy widgets do not store PlayerState. Prove their
                    -- current native callback binding instead of inventing it.
                    local found=0
                    for _,binding in pairs(ps.OnAbilityLocalUIInfoChanged:GetBindings() or {}) do
                        local name=binding.FunctionName
                        name=type(name)=="string" and name or name:ToString()
                        if same(binding.Object,button) and name=="UIInfoChanged" then found=found+1 end
                    end
                    assert(found==1,"Ready audio legacy widget delegate ownership changed")
                end
                counts[kind]=(counts[kind] or 0)+1
                assert(counts[kind]==1,"Ready audio duplicate current ultimate widget")
                records[#records+1]={path=path(button),address=button:GetAddress(),kind=kind,legacy=isLegacy}
            end
        end
        for _,button in ipairs(buttons) do include(button,false) end
        for _,button in ipairs(legacy or {}) do include(button,true) end
        assert(#records>=1 and #records<=2,"Ready audio expected current ultimate widgets")
        s.ps=ps:GetAddress(); s.buttons=records; s.refreshes=s.refreshes+1
    end)
    if not ok then s.buttons={} s.error=tostring(err) end
    return ok,not ok and tostring(err) or nil
end
function M.start(provider,nativeHud)
    M.stop()
    local ok,err=pcall(function()
        local world,pc=provider()
        session={provider=provider,nativeHud=nativeHud,world=world:GetAddress(),pc=pc:GetAddress(),
            buttons={},guards=0,errors=0,refreshes=0}
        if not installed then
            assert(valid(StaticFindObject(ROUTE)),"Native ready-audio notification unavailable")
            RegisterHook(ROUTE,beforeInfo); installed=true
        end
        local refreshed,problem=M.refresh(); assert(refreshed,problem)
    end)
    if not ok then M.stop() end
    return ok,not ok and tostring(err) or nil
end
function M.stop()
    if session then last={active=false,guards=session.guards,errors=session.errors,
        refreshes=session.refreshes,error=session.error} end
    session=nil
    return true
end
function M.status()
    local s=session
    return s and {active=true,guards=s.guards,errors=s.errors,refreshes=s.refreshes,error=s.error} or last
end
return M
