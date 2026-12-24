-- Execute the real audio guard against the source-decoded native SetInfo
-- latch behavior. These controls prove local dispatch policy, not audibility.
local count=0
local function check(ok,label) assert(ok,label); count=count+1 end
local objects,callback={},nil
local function object(id,name)
    local o={id=id,name=name,alive=true}
    function o:IsValid()return self.alive end
    function o:GetAddress()return self.id end
    function o:GetFullName()return self.name end
    objects[name:match('^[^ ]+ (.+)$')]=o
    return o
end
local world=object(1,'World Test.World')
local ps=object(2,'PMPlayerState Test.World.LocalPS')
function ps:IsLocalPlayer()return true end
local notifiedWorld=world
function ps:GetWorld()return notifiedWorld end
local other=object(3,'PMPlayerState Test.World.OtherPS')
local pc=object(4,'Controller Test.World.LocalPC');pc.PlayerState=ps
function pc:IsLocalController()return true end
function pc:IsInPracticeGameMode()return true end
local gs=object(5,'GameState Test.World.GS');gs.CurrentMatchPhase=5;gs.bCoolDownsDisabled=false
local button=object(6,'Widget Test.World.Ultimate');button.PlayerState=ps;button.AbilitySlot=4;button['Prevent Spam']=false
local buttonClass={GetFName=function()return{ToString=function()return'WBP_AbilityButton_PC_New_C'end}end}
function button:GetWorld()return world end
function button:GetOwningPlayer()return pc end
function button:GetClass()return buttonClass end
local hud=object(7,'Widget Test.World.HUD')
local viewport=object(11,'Viewport Test.Viewport');viewport.world=world
function viewport:GetWorld()return self.world end
local observedState=gs
local stateReads=0
package.loaded.UEHelpers={GetGameViewportClient=function()return viewport end,
    GetGameplayStatics=function()return {GetGameState=function(_,queryWorld)
        assert(queryWorld==notifiedWorld,'GameState read belongs to notification world')
        stateReads=stateReads+1;return observedState
    end} end}
function StaticFindObject(path)
    if path=='/Script/Prometheus.PMPlayerState:OnRep_AbilityLocalUIInfos' then return object(8,'Function Test.Notify') end
    return objects[path]
end
local registrations=0
function RegisterHook(path,fn) registrations=registrations+1;callback=fn end
local M=assert(loadfile('mod/OmegaStrikersExplorer/scripts/local_practice_ready_audio.lua'))()
local providerCalls=0
local providerError=nil
local function provider()
    providerCalls=providerCalls+1
    if providerError then error(providerError) end
    return world,pc,nil,gs
end
local legacy,bindings=nil,{}
ps.OnAbilityLocalUIInfoChanged={GetBindings=function()return bindings end}
local function nativeHud()return hud,{button},nil,legacy and {legacy} or {} end
check(M.start(provider,nativeHud),'local guard starts')
providerCalls=0;stateReads=0
for i=1,100 do callback(ps) end
check(providerCalls==0 and stateReads==100,'disabled notifications read live setting without full provider')
check(M.status().guards==0 and M.status().errors==0,'disabled fast path writes no latch and adds no errors')
providerError='session provider should not run while disabled';callback(ps);providerError=nil
check(providerCalls==0 and M.status().errors==0,'disabled notifications do not enter the matchmaking provider')
gs.bCoolDownsDisabled=true;button['Prevent Spam']=false;callback(ps)
check(providerCalls==1 and button['Prevent Spam']==true,'enabling setting immediately requires provider and guards widget')
gs.bCoolDownsDisabled=false;button['Prevent Spam']=false;callback(ps)
check(providerCalls==1 and button['Prevent Spam']==false,'disabling setting immediately skips provider and writes')
gs.bCoolDownsDisabled=true;providerCalls=0;stateReads=0
callback(other)
check(providerCalls==0 and stateReads==0,'foreign PlayerState avoids all provider and GameState work')
local staleWorld=object(12,'World Test.StaleWorld')
notifiedWorld=staleWorld;callback(ps);notifiedWorld=world
check(providerCalls==0 and stateReads==0 and button['Prevent Spam']==false,'stale notification world is rejected before GameState read')
viewport.world=staleWorld;callback(ps);viewport.world=world
check(providerCalls==0 and stateReads==0 and button['Prevent Spam']==false,'replaced viewport world is rejected before GameState read')
viewport.alive=false;callback(ps);viewport.alive=true
check(providerCalls==0 and stateReads==0,'destroyed viewport is rejected without provider work')
observedState=nil;callback(ps);observedState=gs
check(providerCalls==0 and button['Prevent Spam']==false,'missing current GameState cannot authorize a write')
providerError='changed admission';callback(ps);providerError=nil
check(providerCalls==1 and button['Prevent Spam']==false and M.status().errors==1,'enabled setting still requires successful full admission')
-- Restart to isolate the existing audible-latch sequence from error controls.
gs.bCoolDownsDisabled=false;check(M.start(provider,nativeHud),'restart after admission controls')
local cues=0
local function notify(remaining,who)
    callback(who or ps)
    -- Native SetInfo arm/rearm branch, taken from decoded shipped widget.
    if remaining~=0 then button['Prevent Spam']=false
    elseif not button['Prevent Spam'] then button['Prevent Spam']=true;cues=cues+1 end
end
notify(0);notify(0);notify(0)
check(cues==1,'normal initial ready cue once')
notify(8);notify(4);notify(0);notify(0)
check(cues==2,'normal completed cooldown rearms once')
gs.bCoolDownsDisabled=true
for i=1,8 do notify(0.1);notify(0);notify(0) end
check(cues==2,'continuous clearing does not replay ultimate ready cue')
gs.bCoolDownsDisabled=false
notify(9);notify(0)
check(cues==3,'turning cooldowns back on restores ordinary completion cue')
gs.bCoolDownsDisabled=true;button['Prevent Spam']=false;callback(other)
check(button['Prevent Spam']==false,'remote PlayerState is untouched')
button.PlayerState=other;callback(ps)
check(button['Prevent Spam']==false,'replacement widget owner is untouched')
button.PlayerState=ps;button.AbilitySlot=3;callback(ps)
check(button['Prevent Spam']==false,'other ability slots untouched')
button.AbilitySlot=4;button.alive=false;callback(ps)
check(button['Prevent Spam']==false,'destroyed widget untouched')
button.alive=true;gs.CurrentMatchPhase=0;callback(ps)
check(button['Prevent Spam']==false,'transition phase untouched')
gs.CurrentMatchPhase=5;check(M.refresh(),'refresh after native HUD changes')
callback(ps);check(button['Prevent Spam']==true,'current local widget remains guarded')
local replacement=object(9,'Widget Test.World.Replacement');for k,v in pairs(button)do if k~='id' and k~='name' then replacement[k]=v end end
button.alive=false;button=replacement
check(M.refresh(),'new HUD widget rebound')
button['Prevent Spam']=false;callback(ps)
check(button['Prevent Spam']==true,'replacement receives guard')
M.stop();button['Prevent Spam']=false;callback(ps)
check(button['Prevent Spam']==false,'stopped session disarms callback')
check(M.start(provider,nativeHud) and registrations==1,'reentry reuses one native hook')
check(M.status().errors==0,'fresh session has no callback errors')
legacy=object(10,'Widget Test.World.LegacyUltimate');legacy.AbilitySlot=4;legacy['Prevent Spam']=false
legacy.GetWorld=button.GetWorld;legacy.GetOwningPlayer=button.GetOwningPlayer
function legacy:GetClass()return{GetFName=function()return{ToString=function()return'WBP_AbilityButton_PC_C'end}end}end
bindings={{Object=legacy,FunctionName='UIInfoChanged'}}
check(M.refresh(),'legacy HUD proved through its current PlayerState delegate')
callback(ps)
check(legacy['Prevent Spam']==true,'legacy ultimate uses same scoped latch guard')
legacy['Prevent Spam']=false;bindings={{Object=legacy,FunctionName='OtherCallback'}}
check(not M.refresh(),'legacy widget without exact native binding is rejected')
callback(ps)
check(legacy['Prevent Spam']==false,'failed legacy receipt clears cached mutation targets')
print('PASS '..count..' ready-audio policy controls; live SFX acceptance pending')
