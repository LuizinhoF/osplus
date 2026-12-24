-- Exercise actual refresh/rebinding control flow with delegate boundaries
-- mocked. The editor test separately verifies typed native bind/restore.
local count=0
local function check(ok,label)assert(ok,label);count=count+1 end
local function upvalue(fn,name,value)
    for i=1,100 do local n=debug.getupvalue(fn,i);if not n then break end
        if n==name then debug.setupvalue(fn,i,value);return end end
    error('Missing seam '..name)
end
package.loaded.UEHelpers={}
package.loaded.practice_adapter_context={admitEnergyHelper=function()end}
local function obj(id,name)
    return{IsValid=function()return true end,GetAddress=function()return id end,GetFullName=function()return name end}
end
local world,pc,ps,widget=obj(1,'World Test'),obj(2,'Controller Test'),obj(3,'PlayerState Test'),obj(4,'Widget Test')
local helper=obj(5,'Helper Test')
local m=assert(loadfile('mod/OmegaStrikersExplorer/scripts/local_practice_energy.lua'))()
local inventory,stops,configured,state,stoppedError={},0,0,nil,nil
local function key(o,n)return tostring(o:GetAddress())..'|'..o:GetFullName()..'|'..n end
local defs={
 {key='energy',method='UpdateEnergy',callback='OSPlusDebug_EnergyChanged'},
 {key='maxEnergy',method='UpdateMaxEnergy',callback='OSPlusDebug_MaxEnergyChanged'}
}
local function clean(original)
    inventory={energy={other=1},maxEnergy={other=1}}
    stops,configured,stoppedError=0,0,nil
    state={epoch=1,active=true,widget=4,widgetName='Widget Test',playerState=3,playerStateName='PlayerState Test',bindings={}}
    for _,d in ipairs(defs)do
        local wk,hk=key(widget,d.method),key(helper,d.callback)
        state.bindings[d.key]={owned=original,widgetKey=wk,helperKey=hk,before={other=1,[wk]=original and 1 or nil}}
        inventory[d.key][hk]=original and 1 or nil
    end
    upvalue(m.refreshCurrentWidget,'session',state)
end
local function nativeStop(s)
    stops=stops+1
    for _,d in ipairs(defs)do
        local b=s.bindings[d.key]
        inventory[d.key][b.helperKey]=nil
        if b.owned then
            if s.retireWidget then inventory[d.key][b.widgetKey]=nil else inventory[d.key][b.widgetKey]=1 end
        end
    end
end
function helper:OSPlusDebug_ConfigureEnergy(_,_,_,energy,maxEnergy)
    configured=configured+1
    for i,d in ipairs(defs)do
        local own=i==1 and energy or (i==2 and maxEnergy)
        if own then inventory[d.key][key(widget,d.method)]=nil;inventory[d.key][key(helper,d.callback)]=1 end
    end
end
upvalue(m.refreshCurrentWidget,'current',function()return world,pc,ps,widget end)
upvalue(m.refreshCurrentWidget,'nativeValidity',function()return function(o)return o~=nil end end)
upvalue(m.refreshCurrentWidget,'resolveHelper',function()return helper end)
upvalue(m.refreshCurrentWidget,'ensureHooks',function()end)
upvalue(m.refreshCurrentWidget,'readBP',function(s)
    s.bpActive=s.bindings.energy.owned or s.bindings.maxEnergy.owned;s.bpOwnsBindings=s.bpActive
end)
upvalue(m.refreshCurrentWidget,'inventory',function(_,d)
    local t={};for k,v in pairs(inventory[d.key])do t[k]=v end;return t
end)
upvalue(m.refreshCurrentWidget,'stopNative',nativeStop)
upvalue(m.refreshCurrentWidget,'log',function()end)
m.stop=function(reason)stoppedError=reason;return true end
clean(true)
check(m.refreshCurrentWidget() and stops==0 and configured==0,'unchanged widget does not rebind')
inventory.energy[key(widget,'UpdateEnergy')]=1
check(m.refreshCurrentWidget(),'same widget native listener restored')
check(stops==1 and configured==1 and state.rebindings==1,'one targeted restore/reinventory')
check(inventory.energy[key(widget,'UpdateEnergy')]==nil and inventory.energy[key(helper,'OSPlusDebug_EnergyChanged')]==1,'duplicate original removed and filter owns channel')
check(inventory.energy.other==1 and inventory.maxEnergy.other==1,'independent listeners preserved')
check(m.refreshCurrentWidget() and stops==1 and configured==1,'later refresh remains stable')
clean(true)
inventory.maxEnergy[key(helper,'OSPlusDebug_MaxEnergyChanged')]=nil
inventory.maxEnergy[key(widget,'UpdateMaxEnergy')]=1
check(m.refreshCurrentWidget() and configured==1,'native replacement of helper by original recovers')
clean(false)
inventory.energy[key(widget,'UpdateEnergy')]=1
check(m.refreshCurrentWidget() and state.bindings.energy.owned and not state.bindings.maxEnergy.owned,'late native listener adopted only after observation')
check(inventory.maxEnergy[key(helper,'OSPlusDebug_MaxEnergyChanged')]==nil,'absent max-energy listener stays absent')
clean(true)
inventory.energy[key(widget,'UpdateEnergy')]=2
check(not m.refreshCurrentWidget() and configured==0 and stoppedError:find('Duplicate current energy bindings',1,true),'ambiguous duplicated originals rejected')
clean(true)
inventory.energy[key(helper,'OSPlusDebug_EnergyChanged')]=nil
check(not m.refreshCurrentWidget() and configured==0 and stoppedError:find('bindings disappeared',1,true),'missing owned listeners are not fabricated')
clean(true)
local oldWidget=widget
widget=obj(6,'Widget Replacement')
for _,d in ipairs(defs)do inventory[d.key][key(widget,d.method)]=1;inventory[d.key][key(oldWidget,d.method)]=1 end
check(m.refreshCurrentWidget(),'replacement nameplate configured')
check(state.retirements==1 and state.retireWidget==false,'retirement selected once and cleared for new widget')
check(inventory.energy[key(oldWidget,'UpdateEnergy')]==nil and inventory.maxEnergy[key(oldWidget,'UpdateMaxEnergy')]==nil,'old re-added listeners retired')
check(state.widget==6 and state.bindings.energy.owned and state.bindings.maxEnergy.owned,'current widget takes over both observed listeners')
check(inventory.energy.other==1 and inventory.maxEnergy.other==1,'swap preserves unrelated listeners')
inventory.energy[key(widget,'UpdateEnergy')]=1
check(m.refreshCurrentWidget() and state.retirements==1 and state.rebindings==1,'new widget native rebind uses normal restoration')
print('PASS '..count..' energy rebind controls; native binding/audibility remain separate')
