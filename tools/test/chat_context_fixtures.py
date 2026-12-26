"""Actual production chat module: room ownership and in-match keyboard routing."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SETUP = r'''
scans={};joins={};leaves=0;ended=0;gsReads=0;pcReads=0;writes=0
hooks={};events={};keys={};friendly='Local';fallback='Player-0001'
function obj(fields)
    local x=fields or {};x.valid=true;x.address=x.address or tostring(x)
    function x:IsValid()return self.valid end
    function x:GetAddress()return self.address end
    function x:GetWorld()return self.world end
    function x:GetClass()
        local name=self.class
        return {GetFName=function()return {ToString=function()return name end}end}
    end
    function x:IsA(path)
        local name=path:match('%.([^%.]+)$')
        return self.class==name or self.parent==name
    end
    return x
end
function makeWorld(name,seed,phase)
    local w=obj();local data={CurrentMatchSeed=seed,CurrentMatchPhase=phase}
    local gs=obj({world=w,class=name,data=data})
    setmetatable(gs,{__index=function(_,k)
        if k=='CurrentMatchSeed'then gsReads=gsReads+1 end
        if k=='CurrentMatchPhase' and data.phaseError then error('phase unavailable')end
        return data[k]
    end})
    w.GameState=gs
    local ps=obj({world=w,AssignedTeam=1,bOnlySpectator=false,bIsSpectator=false})
    function ps:IsOnlyASpectator()return self.bOnlySpectator end
    function ps:IsSpectator()return self.bIsSpectator end
    function ps:GetSpectatedPlayer()return nil end
    local pc=obj({world=w,PlayerState=ps,localController=true})
    function pc:IsLocalController()return self.localController end
    function pc:GetSpectatorPawn()return nil end
    function pc:GetHUD()return self.hud end
    w.pc=pc;return w
end
world=makeWorld('GameState_Game_C',1234,0)
viewport=obj({world=world})
function changeWorld(w)world=w;viewport.world=w end
local statics={}
function statics:GetPlayerController(w,index)
    assert(index==0);pcReads=pcReads+1
    if onGetPC then onGetPC(w)end
    return w.pc
end
local H={
    GetGameViewportClient=function()return viewport end,
    GetGameplayStatics=function()return statics end,
}
local ui=obj({IsTyping=false,PendingMessage=''})
function ui:SetVisibility(v)writes=writes+1;self.visibility=v end
function ui:SetHistory(v)writes=writes+1;self.history=v end
function ui:SetPresence(v)writes=writes+1;self.presence=v end
function ui:CloseInput()self.IsTyping=false;self.closes=(self.closes or 0)+1 end
function ui:OpenInput()self.IsTyping=true;opens=opens+1 end
local child={SetVisibility=function()writes=writes+1 end,
    SetHeightOverride=function()writes=writes+1 end,
    SetMinDesiredHeight=function()writes=writes+1 end}
ui.ChatBackground=child;ui.SizeBox_89=child;ui.HistoryContentSize=child
widget=ui
function FindFirstOf(name)
    scans[#scans+1]='first:'..name
    if name=='WBP_ModChat_C'then return widget end
    if world.GameState and (name==world.GameState.class or name==world.GameState.parent) then return world.GameState end
end
function FindAllOf(name)
    scans[#scans+1]='all:'..name
    if name=='WBP_PracticePicker_C' then return pickers or {} end
    return {}
end
package.preload.UEHelpers=function()return H end
package.preload.utils=function()return {
    getPlayerController=function()scans[#scans+1]='utils:controller';return world.pc end,
    getWorld=function()scans[#scans+1]='utils:world';return world end,
}end
sounds=0
package.preload.assets=function()return {findAsset=function()return obj()end}end
package.preload.localization=function()return {}end
package.preload.identity=function()return {
    resolveDisplayName=function()return friendly end,
    getBestLocalName=function()return fallback end,
}end
package.preload.log=function()return {
    log=function()end,try=function(_,fn)return pcall(fn)end,
    safeFullName=function()return 'fixture' end,
}end
function RegisterHook(path,pre,post)hooks[path]={pre=pre,post=post};return 1,2 end
function RegisterCustomEvent(name,fn)events[name]=fn end
function RegisterKeyBind(key,fn,shift)
    if shift then keys['shift'..key]=shift else keys[key]=fn end
end
function ExecuteInGameThread(fn)fn()end
ModifierKey={SHIFT=1};function FText(v)return v end
function tick(n)for i=1,n do M.tickMatchProbe()end end
function prepare()
    M.widget=widget;M.onRoomChange=function(room,name,team,spectator,reveal,revision)
        joins[#joins+1]={room=room,name=name,team=team,spectator=spectator,reveal=reveal,revision=revision}
    end
    M.onRoomLeave=function()leaves=leaves+1 end
    M.onMatchEnded=function()ended=ended+1 end
    M.init();M.onMapLoaded();tick(31)
end
function prepareInput()
    prepare()
    frame,opens,topReads,classReads=100,0,0,0
    local lib={GetFrameCount=function() return frame end}
    H.GetKismetSystemLibrary=function() return lib end
    function StaticFindObject(path)
        if path=='/Script/Engine.Default__GameplayStatics' then
            return {PlaySound2D=function()sounds=sounds+1 end}
        end
        if path=='/Script/Engine.KismetSystemLibrary:IsValid' then
            return function(_,x) return x.valid and not x.retired end
        end
        return path
    end
    function menu(class,state)
        local item=obj({class=class,world=world,owner=world.pc,DisplayState=state or 2})
        function item:GetOwningPlayer()return self.owner end
        function item:GetFullName()
            if self.valid then return self.class..' /Engine/Transient.Test' end
        end
        function item:GetClass()classReads=classReads+1;error('transient widgets must not use GetClass')end
        return item
    end
    dm=menu('WBP_FriendChatModal_C')
    router=menu('OdyUIRouter')
    hud=menu('OdyHUD')
    world.pc.hud=hud
    function hud:GetUIRouter()return router end
    function router:GetTopOfStack(includeModals)
        assert(includeModals==true)
        topReads=topReads+1
        return top
    end
    function wrap(item)return {get=function()return item end}end
    function enter()keys[CONFIG.CHAT_KEY]()end
    function queueEnter()
        local old=ExecuteInGameThread
        function ExecuteInGameThread(fn)flushEnter=fn end
        enter();ExecuteInGameThread=old
    end
end
'''

CASES = {
    'Settings navigation still reaches the row when chat is off': '''
        prepareInput()
        local settings=menu('WBP_SettingsHub_C')
        local visits={}
        M.onSettingsNavigation=function(hub,open)
            assert(hub==settings)
            visits[#visits+1]=open
        end
        M.setEnabled(false)
        events.OnNavigatedTo(wrap(settings))
        events.OnNavigatedTo(wrap(dm))
        hooks['/Script/OdyUI.OdyMenu:CloseSelf'].post(wrap(settings))
        assert(#visits==2 and visits[1]==true and visits[2]==false)
        assert(not M.isEnabled() and not M.overlayFlags.settings and not M.visible)
    ''',
    'opting out during startup survives travel without suppressing match completion': '''
        assert(M.isEnabled() and M.setEnabled(false))
        assert(not M.isEnabled() and not M.widget and #scans==0)
        prepareInput();tick(180);enter()
        assert(M.inMatch and not M.visible and opens==0 and #joins==0 and pcReads==0)
        assert(widget.visibility==CONFIG.VIS_COLLAPSED)
        M.reset();changeWorld(makeWorld('GameState_Game_C',9876,5));M.onMapLoaded();tick(120)
        assert(ended==1 and M.inMatch and not M.isEnabled() and #joins==0 and leaves==0)
        world.GameState.data.CurrentMatchSeed=0;tick(60)
        assert(ended==2 and not M.inMatch and #joins==0 and leaves==0)
        assert(not M.setEnabled('true') and not M.isEnabled())
    ''',
    'disabling leaves once and restores local history without replaying text or sound': '''
        prepareInput();local room,revision=M.currentRoom,M.presenceRevision
        assert(M.setPresence({'Friend'},room,revision,false))
        M.addMessage('Friend','old','team',0,true);assert(M.feedVisible and #M.messages==1 and sounds==1)
        local history=widget.history
        enter();assert(M.isTyping());widget.PendingMessage='do not send'
        local sent=0;M.onChatSent=function()sent=sent+1 end
        M.setEnabled(false);M.setEnabled(false)
        assert(M.inMatch and ended==0 and leaves==1 and not M.currentRoom and not M.isTyping())
        assert(widget.closes==1 and widget.PendingMessage=='' and widget.visibility==CONFIG.VIS_COLLAPSED)
        assert(not M.visible and not M.feedVisible and M.feedTicks==0 and not M.selectedChannel)
        assert(widget.history=='' and widget.presence=='' and #M.presence==0 and #M.messages==1)
        widget.PendingMessage='late commit';local before=writes
        M.pollPending();M.open();M.showWidget();M.addMessage('Friend','late','team',0,true)
        assert(not M.setPresence({'Late'},room,revision,false))
        tick(180);assert(sent==0 and writes==before and #M.messages==1 and #joins==1)
        M.setEnabled(true);M.pollPending();M.addMessage('Friend','late','team',0,true)
        assert(sent==0 and #M.messages==1 and widget.PendingMessage=='' and widget.history==history)
        assert(not M.feedVisible and M.feedTicks==0 and sounds==1)
        tick(30);assert(#joins==2 and M.presenceRevision>revision)
        assert(not M.setPresence({'Late'},room,revision,false))
        assert(M.setPresence({'New'},room,M.presenceRevision,false))
        assert(not M.feedVisible and M.feedTicks==0 and sounds==1)
        enter();assert(M.feedVisible and widget.history==history)
        widget.PendingMessage='hello';M.pollPending()
        assert(sent==1 and #M.messages==2 and M.messages[1].text=='old' and M.messages[2].text=='hello')
    ''',
    'repeated off and on inside Settings preserves history before the next room join': '''
        prepareInput();local settings=menu('WBP_SettingsHub_C')
        M.addMessage('Me','first','all');M.addMessage('Friend','second','team',0,true)
        local history=widget.history
        events.OnNavigatedTo(wrap(settings))
        for i=1,3 do
            M.setEnabled(false);tick(1);M.setEnabled(true);tick(1)
            assert(not M.visible and not M.feedVisible and #M.messages==2)
        end
        events.OnNavBack(wrap(settings))
        assert(not M.feedVisible and sounds==1 and #joins==1 and leaves==1)
        enter();assert(widget.history==history and M.isTyping())
        tick(30);assert(#joins==2 and sounds==1 and widget.history==history)
    ''',
    'a changed seed before the next probe cannot restore history when chat is re-enabled': '''
        prepareInput();M.addMessage('Friend','old','team',0,true);M.setEnabled(false)
        world.GameState.data.CurrentMatchSeed=9876;M.setEnabled(true);enter()
        assert(M.isTyping() and #M.messages==0 and widget.history=='' and sounds==1)
        tick(30);assert(M.currentSeed==9876 and #M.messages==0)
        M.addMessage('Friend','fresh','team',0,true)
        assert(#M.messages==1 and M.messages[1].text=='fresh' and sounds==2)
    ''',
    'observing a different match while off discards history even if the old seed returns': '''
        prepareInput();M.addMessage('Friend','old','team',0);M.setEnabled(false)
        world.GameState.data.CurrentMatchSeed=9876;tick(60)
        assert(#M.messages==0 and #joins==1)
        world.GameState.data.CurrentMatchSeed=1234;M.setEnabled(true);tick(30)
        assert(M.currentSeed==1234 and widget.history=='' and #M.messages==0)
    ''',
    'ending a match while off forgets history before a same-seed rematch': '''
        prepareInput();M.addMessage('Me','old','all');M.setEnabled(false)
        world.GameState.data.CurrentMatchSeed=0
        hooks['/Script/Engine.GameState:OnRep_MatchState'].pre()
        assert(ended==1 and #M.messages==0)
        world.GameState.data.CurrentMatchSeed=1234;tick(30);M.setEnabled(true);tick(30)
        assert(M.currentSeed==1234 and #M.messages==0 and widget.history=='')
    ''',
    'same-seed map travel while off cannot carry over chat': '''
        prepareInput();M.addMessage('Me','old','all');M.setEnabled(false)
        M.reset();changeWorld(makeWorld('GameState_Game_C',1234,5));M.onMapLoaded();tick(31)
        M.setEnabled(true);tick(30);enter()
        assert(M.currentSeed==1234 and #M.messages==0 and widget.history=='')
    ''',
    'a seed change during rejoin clears old history before the next composer opens': '''
        prepareInput();M.addMessage('Me','old','all');M.setEnabled(false);M.setEnabled(true)
        world.GameState.data.CurrentMatchSeed=9876;enter()
        assert(M.isTyping() and #M.messages==0 and widget.history=='')
        tick(30);assert(M.currentSeed==9876 and #M.messages==0)
    ''',
    'a new room cannot display the previous match in the passive feed': '''
        prepareInput();M.addMessage('Me','old','all');M.setEnabled(false);M.setEnabled(true)
        world.GameState.data.CurrentMatchSeed=9876;tick(30)
        assert(M.currentSeed==9876 and #M.messages==0 and widget.history=='' and not M.feedVisible)
        M.addMessage('Friend','new','team',0,true)
        assert(M.feedVisible and #M.messages==1 and M.messages[1].text=='new' and sounds==1)
        world.GameState.data.CurrentMatchSeed=8765;tick(60)
        assert(M.currentSeed==8765 and #M.messages==0 and widget.history=='' and not M.feedVisible)
    ''',
    'both directions of the Settings toggle preserve native focus and current player routing': '''
        prepareInput();local settings=menu('WBP_SettingsHub_C')
        enter();events.OnNavigatedTo(wrap(settings));assert(widget.closes==1)
        M.setEnabled(false);events.OnNavBack(wrap(settings));enter()
        assert(opens==1 and not M.visible and not M.isTyping() and widget.closes==1)
        world.pc.PlayerState.AssignedTeam=2
        events.OnNavigatedTo(wrap(settings));M.setEnabled(true);M.setEnabled(true)
        tick(120);enter()
        assert(#joins==2 and M.currentTeam==1 and not M.visible and opens==1 and widget.closes==1)
        events.OnNavigatedAway(wrap(settings));enter()
        assert(opens==2 and M.isTyping() and M.selectedChannel=='team')
    ''',
    'no key dispatch while disabled and stale keys cannot act on a re-enabled composer': '''
        prepareInput()
        local queue={};local dispatch=ExecuteInGameThread
        function ExecuteInGameThread(fn)queue[#queue+1]=fn end
        for _,press in pairs(keys)do press()end
        assert(#queue==4);M.setEnabled(false)
        for _,press in pairs(keys)do press()end
        assert(#queue==4);M.setEnabled(true);tick(30);ExecuteInGameThread=dispatch
        enter();assert(opens==1 and M.isTyping())
        for _,action in ipairs(queue)do action()end
        assert(opens==1 and M.isTyping() and not M.channelTouched)
        keys[CONFIG.CHAT_CHANNEL_KEY]();assert(M.selectedChannel=='all')
        keys['shift'..CONFIG.CHAT_CHANNEL_KEY]();assert(M.selectedChannel=='team')
    ''',
    'disabling during delayed room admission cancels retries across match changes': '''
        friendly=nil;prepare();assert(#joins==0 and M.roomDelayTicks>0)
        M.setEnabled(false);friendly='Recovered';tick(660)
        assert(M.roomDelayTicks==0 and #joins==0 and leaves==0)
        world.GameState.data.CurrentMatchSeed=0
        hooks['/Script/Engine.GameState:OnRep_MatchState'].pre()
        assert(ended==1 and not M.inMatch)
        M.setEnabled(true);tick(120);assert(#joins==0)
        world.GameState.data.CurrentMatchSeed=4321;tick(60)
        assert(M.currentSeed==4321 and #joins==1 and M.currentUsername=='Recovered')
    ''',
    'native DM Enter leaves OSPlus input and pending text untouched': '''
        prepareInput();top=dm;widget.PendingMessage='keep'
        local prior=writes;enter()
        assert(not M.isTyping() and opens==0 and widget.PendingMessage=='keep')
        assert(writes==prior and #scans==0 and classReads==0)
    ''',
    'a DM submit cannot mount or reset a missing OSPlus widget': '''
        prepareInput();top=dm;M.widget=nil
        local prior=writes;enter()
        assert(writes==prior and #scans==0 and not M.widget)
    ''',
    'active Friends, compose and DM take precedence through both animations': '''
        prepareInput()
        for _,class in ipairs({'WBP_SocialModal_C','WBP_FriendChat_StartChatModal_C','WBP_FriendChatModal_C'}) do
            for state=1,3 do top=menu(class,state);enter();assert(not M.isTyping()) end
        end
        assert(opens==0 and topReads==9 and classReads==0 and #scans==0)
    ''',
    'native send queued before navigation cannot open OSPlus after the DM leaves': '''
        prepareInput();top=dm;queueEnter()
        assert(topReads==0)
        top=nil;events.OnNavigatedAway(wrap(dm));frame=frame+10;flushEnter()
        assert(opens==0 and classReads==0)
        enter();assert(opens==1 and M.isTyping())
    ''',
    'DM closes before the raw Enter callback in the same frame': '''
        prepareInput()
        hooks['/Script/OdyUI.OdyMenu:CloseSelf'].post(wrap(dm))
        enter();assert(opens==0 and classReads==0)
        frame=frame+1;enter();assert(opens==0)
        frame=frame+1;enter();assert(opens==1)
    ''',
    'late modal opening takes precedence before game-thread dispatch': '''
        prepareInput();queueEnter();assert(topReads==0)
        top=dm;flushEnter();assert(topReads==1 and opens==0)
        top=nil;enter();assert(opens==1)
    ''',
    'an interrupted router read cannot steal the key or disable the next one': '''
        prepareInput();local read=router.GetTopOfStack
        function router:GetTopOfStack()error('menu being destroyed')end
        enter();assert(opens==0)
        router.GetTopOfStack=read;enter();assert(opens==1)
    ''',
    'controller and world transitions cannot borrow a different players keyboard': '''
        prepareInput();world.pc.localController=false;enter();assert(opens==0)
        world.pc.localController=true;world.pc.world=obj();enter();assert(opens==0)
        world.pc.world=world;enter();assert(opens==1)
    ''',
    'non-Ody HUD never receives router calls': '''
        prepareInput();hud.class='OtherHUD';top=dm;enter()
        assert(opens==1 and topReads==0)
    ''',
    'closing a nested DM leaves the parent Friends menu in charge': '''
        prepareInput();events.OnNavBack(wrap(dm));top=menu('WBP_SocialModal_C')
        frame=frame+10;enter();assert(opens==0)
        top=menu('WBP_InGameMenu_PC_C');enter();assert(opens==1)
    ''',
    'hidden, stale, foreign and unrelated menu objects do not block the local composer': '''
        prepareInput()
        local function check()enter();assert(M.isTyping());M.close()end
        top=dm;dm.DisplayState=0;check()
        dm.DisplayState=2;dm.owner=obj();check()
        dm.owner=world.pc;dm.world=obj();check()
        dm.world=world;dm.valid=false;check()
        dm.valid=true;dm.retired=true;check()
        top=menu('WBP_FriendChatModal_C_Other');check()
        top=dm;dm.retired=false;router.owner=obj();check()
        assert(classReads==0 and opens==7)
    ''',
    'normal match Enter and Escape still work and idle checks do not inspect the stack': '''
        prepareInput();top=menu('WBP_InGameMenu_PC_C')
        tick(600);for i=1,600 do M.pollPending()end
        assert(topReads==0)
        enter();enter();assert(opens==1 and M.isTyping() and topReads==1)
        keys[CONFIG.CHAT_CANCEL_KEY]();assert(not M.isTyping())
        enter();assert(opens==2)
    ''',
    'Settings still suppresses the composer and navigation never probes stale classes': '''
        prepareInput();local settings=menu('WBP_SettingsHub_C')
        events.OnNavigatedTo(wrap(settings));enter();assert(opens==0)
        events.OnNavBack(wrap(settings))
        dm.valid=false;events.OnNavigatedAway(wrap(dm));enter()
        assert(opens==1 and classReads==0)
    ''',
    'owned practice picker still keeps native Enter when open': '''
        prepareInput();local picker=menu('WBP_PracticePicker_C')
        function picker:GetClass()return {GetFullName=function()
            return 'WidgetBlueprintGeneratedClass /Game/Mods/OSPlusPracticeUI/WBP_PracticePicker.WBP_PracticePicker_C'
        end}end
        pickers={picker};picker.IsOpen=true;enter();assert(opens==0)
        picker.IsOpen=false;enter();assert(opens==1)
    ''',
    'queued key does not leak to a new match or suppress its next key': '''
        prepareInput();top=dm;queueEnter();M.reset()
        changeWorld(makeWorld('GameState_Game_C',9876,5))
        M.onMapLoaded();tick(31);top=nil
        flushEnter();assert(opens==0)
        enter();assert(opens==1)
    ''',
    'normal match steady checks never scan and read one seed per check': '''
        prepare();assert(#joins==1 and M.currentTeam==0)
        local reads=gsReads;tick(600)
        assert(#scans==0 and gsReads-reads==10 and #joins==1)
    ''',
    'native tutorial and custom Practice share the admitted game state': '''
        changeWorld(makeWorld('GameState_Tutorial_C',222,5));prepare()
        assert(#joins==1 and M.inMatch and M.currentRevealOpponents)
        tick(180);assert(#scans==0 and #joins==1)
    ''',
    'ClarionCorp and derived tutorial modes preserve native inheritance': '''
        world.GameState.class='GameState_ClarionCorp_C';world.GameState.parent='GameState_Game_C'
        prepare();assert(#joins==1 and M.inMatch)
        local nextWorld=makeWorld('GameState_DerivedTutorial_C',456,5)
        nextWorld.GameState.parent='GameState_Tutorial_C';changeWorld(nextWorld);tick(60)
        assert(#joins==2 and M.currentSeed==456 and M.currentRevealOpponents and #scans==0)
    ''',
    'nonmatch class cannot join even with a nonzero seed': '''
        changeWorld(makeWorld('GameState_Home_C',222,5));prepare();tick(300)
        assert(not M.inMatch and #joins==0 and #scans==0)
    ''',
    'game state from another world cannot authorize a room': '''
        world.GameState.world=makeWorld('GameState_Game_C',321,5);prepare()
        assert(not M.inMatch and #joins==0 and #scans==0)
    ''',
    'missing or invalid game state waits without a global fallback': '''
        world.GameState.valid=false;prepare();tick(90)
        assert(not M.inMatch and #joins==0 and #scans==0)
        world.GameState=nil;tick(60);assert(#scans==0)
    ''',
    'unavailable viewport waits and later recovers': '''
        viewport.valid=false;prepare();tick(90);assert(#joins==0)
        viewport.valid=true;tick(61);assert(#joins==1 and #scans==0)
    ''',
    'controller unavailable during settle recovers on existing room check': '''
        local pc=world.pc;world.pc=nil;prepare();assert(#joins==0)
        world.pc=pc;tick(60);assert(#joins==1 and #scans==0)
    ''',
    'controller from an old world cannot publish a room': '''
        world.pc.world=makeWorld('GameState_Game_C',321,5);prepare();tick(120)
        assert(#joins==0 and #scans==0)
    ''',
    'same-world remote controller fallback cannot borrow its team': '''
        world.pc.localController=false;prepare();tick(120)
        assert(#joins==0 and #scans==0)
        world.pc.localController=true;tick(60);assert(#joins==1)
    ''',
    'player state from an old world cannot publish a room': '''
        world.pc.PlayerState.world=makeWorld('GameState_Game_C',321,5);prepare()
        assert(#joins==0 and #scans==0)
    ''',
    'phase unlock retains opponent visibility through later draft phases': '''
        prepare();assert(not M.currentRevealOpponents)
        world.GameState.data.CurrentMatchPhase=5;tick(60)
        assert(#joins==2 and joins[2].reveal)
        world.GameState.data.CurrentMatchPhase=20;tick(60)
        assert(#joins==2 and M.currentRevealOpponents and #scans==0)
    ''',
    'phase values are not treated as ordered gameplay evidence': '''
        world.GameState.data.CurrentMatchPhase=19;prepare();tick(60)
        assert(not M.currentRevealOpponents and #joins==1)
    ''',
    'unreadable phase preserves the seed gate': '''
        world.GameState.data.phaseError=true;prepare()
        assert(#joins==1 and not M.currentRevealOpponents and #scans==0)
    ''',
    'world replacement reads the new seed and owner while old wrappers stay valid': '''
        prepare();local old=world;local nextWorld=makeWorld('GameState_Game_C',9876,0)
        nextWorld.pc.PlayerState.AssignedTeam=2;changeWorld(nextWorld);tick(60)
        assert(old:IsValid() and #joins==2 and M.currentSeed==9876 and M.currentTeam==1)
        assert(not M.currentRevealOpponents and #scans==0)
    ''',
    'same world controller replacement updates routing': '''
        prepare();local replacement=makeWorld('GameState_Game_C',1,0).pc
        replacement.world=world;replacement.PlayerState.world=world
        replacement.PlayerState.AssignedTeam=2;world.pc=replacement;tick(60)
        assert(#joins==2 and M.currentTeam==1 and #scans==0)
    ''',
    'spectator and player transitions retain separate role semantics': '''
        prepare();world.pc.PlayerState.bOnlySpectator=true;tick(60)
        assert(M.currentSpectator and M.currentTeam==nil and #joins==2)
        world.pc.PlayerState.bOnlySpectator=false;world.pc.PlayerState.AssignedTeam=2;tick(60)
        assert(not M.currentSpectator and M.currentTeam==1 and #joins==3)
    ''',
    'viewport travel during controller getter rejects the mixed snapshot': '''
        local nextWorld=makeWorld('GameState_Game_C',9876,0)
        onGetPC=function()changeWorld(nextWorld);onGetPC=nil end
        prepare();assert(#joins==0);tick(60)
        assert(#joins==1 and M.currentSeed==9876 and #scans==0)
    ''',
    'seed loss exits and existing retry admits the next match': '''
        prepare();world.GameState.data.CurrentMatchSeed=0;tick(60)
        assert(not M.inMatch and leaves==1 and ended==1)
        world.GameState.data.CurrentMatchSeed=4321;tick(60)
        assert(M.inMatch and M.currentSeed==4321 and #joins==2 and #scans==0)
    ''',
    'existing replication hook still handles match end': '''
        prepare();world.GameState.data.CurrentMatchSeed=0
        hooks['/Script/Engine.GameState:OnRep_MatchState'].pre()
        assert(not M.inMatch and leaves==1 and ended==1 and #scans==0)
    ''',
    'missing friendly name retries then upgrades the fallback join': '''
        friendly=nil;prepare();tick(630)
        assert(#joins==1 and M.currentUsername==fallback)
        friendly='Resolved';tick(60)
        assert(#joins==2 and M.currentUsername=='Resolved' and #scans==0)
    ''',
    'old presence revision is rejected after a team change': '''
        prepare();local room,revision=M.currentRoom,M.presenceRevision
        assert(M.setPresence({'Friend'},room,revision,false))
        world.pc.PlayerState.AssignedTeam=2;tick(60)
        assert(not M.setPresence({'Old'},room,revision,false))
        assert(M.setPresence({'New'},room,M.presenceRevision,false))
    ''',
    'new seed with missing player state retires old presence before recovery': '''
        prepare();local room,revision=M.currentRoom,M.presenceRevision
        assert(M.setPresence({'Old'},room,revision,false))
        local ps=world.pc.PlayerState;world.pc.PlayerState=nil
        world.GameState.data.CurrentMatchSeed=9876;tick(60)
        assert(M.currentRoom==nil and #M.presence==0 and leaves==1)
        assert(not M.setPresence({'Late'},room,revision,false))
        world.pc.PlayerState=ps;tick(60)
        assert(M.currentSeed==9876 and #joins==2 and M.presenceRevision>revision)
        assert(not M.setPresence({'Late'},room,revision,false))
    ''',
    'lost local owner retires a same-seed room until that owner is available': '''
        prepare();local room,revision=M.currentRoom,M.presenceRevision
        world.pc.valid=false;tick(60)
        assert(M.currentRoom==nil and leaves==1)
        assert(not M.setPresence({'Late'},room,revision,false))
        world.pc.valid=true;tick(60)
        assert(#joins==2 and M.currentRoom==room and M.presenceRevision>revision)
    ''',
    'travel after spectator reads cannot publish a stale team message': '''
        prepare();world.pc.PlayerState.bOnlySpectator=true;tick(60)
        M.selectedChannel='team2';local nextWorld=makeWorld('GameState_Game_C',9876,0)
        function world.pc.PlayerState:GetSpectatedPlayer()changeWorld(nextWorld);return nil end
        local sent=0;M.onChatSent=function()sent=sent+1 end
        widget.PendingMessage='/team2 hello';M.pollPending()
        assert(sent==0 and #M.messages==0)
    ''',
    'unavailable player state cannot send even an all-audience message': '''
        prepare();world.pc.PlayerState=nil;local sent=0
        M.onChatSent=function()sent=sent+1 end
        widget.PendingMessage='/all hello';M.pollPending()
        assert(sent==0 and #M.messages==0)
    ''',
    'closed input polling does no world resolution or UI writes': '''
        prepare();local oldPC,oldSeed,oldWrites=pcReads,gsReads,writes
        for i=1,600 do M.pollPending()end
        assert(pcReads==oldPC and gsReads==oldSeed and writes==oldWrites and #scans==0)
    ''',
    'map lifecycle releases room and allows one widget rediscovery': '''
        prepare();M.reset();M.onMapLoaded();tick(31)
        assert(#joins==2 and leaves==1 and #scans==1 and scans[1]=='first:WBP_ModChat_C')
        tick(180);assert(#scans==1)
    ''',
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=ROOT / 'mod/OSPlus/scripts/chat.lua')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    raw = args.source.read_bytes()
    source = raw.decode('utf-8-sig')
    config = (ROOT / 'mod/OSPlus/scripts/config.lua').read_text(encoding='utf-8-sig')
    results = []
    for name, case in CASES.items():
        try:
            lua = LuaRuntime(unpack_returned_tuples=True)
            lua.execute(SETUP)
            lua.globals().package.preload['config'] = lua.eval('function() return CONFIG end')
            lua.globals().CONFIG = lua.execute(config)
            lua.globals().M = lua.execute(source)
            lua.execute(case)
            results.append({'name': name, 'passed': True})
        except Exception as exc:
            results.append({'name': name, 'passed': False, 'error': str(exc)})
    receipt = {'source': str(args.source.resolve()), 'sha256': hashlib.sha256(raw).hexdigest(),
               'passed': sum(r['passed'] for r in results), 'total': len(results), 'cases': results}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(receipt, indent=2))
    return int(receipt['passed'] != receipt['total'])


if __name__ == '__main__':
    raise SystemExit(main())
