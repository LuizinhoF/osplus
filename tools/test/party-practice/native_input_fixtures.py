"""Exercise actual Practice input discovery/cache and tick action boundaries."""
from pathlib import Path
import ast
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'mod/OSPlus/scripts/practice_ui.lua'
SOURCE = SOURCE_PATH.read_text(encoding='utf-8')
# Reuse the reflected ownership doubles without running that fixture suite.
fixture_ast = ast.parse(Path(__file__).with_name('native_menu_event_fixtures.py').read_text(encoding='utf-8'))
BASE = next(ast.literal_eval(node.value) for node in fixture_ast.body
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'SETUP' for t in node.targets))
SETUP = BASE + r'''
SETTINGS_CLASS=object('/Game/Native/WBP_SettingsHub.WBP_SettingsHub_C');SETTINGS.kind=SETTINGS_CLASS
CHAT_PATH='/Game/Mods/OSPlus/Chat/WBP_ModChat.WBP_ModChat_C'
CHAT_CLASS=object(CHAT_PATH)
CHAT=object('Chat',CHAT_CLASS);CHAT.IsTyping=false;CHAT_LIST={CHAT}
COUNTS.settings=0;COUNTS.chat=0
function FindAllOf(kind)
 assert(not IN_HOOK,'hook performed global discovery')
 if kind=='WBP_SettingsHub_C'then COUNTS.settings=COUNTS.settings+1;return SETTINGS_LIST end
 if kind=='WBP_ModChat_C'then COUNTS.chat=COUNTS.chat+1;return CHAT_LIST end
 error('Unexpected global scan '..kind)
end
NATIVE_INPUT=upvalue(TICK,'nativeInputBlocked')
function read(immediate)return NATIVE_INPUT(WORLD,PC,immediate==true)end
function cache()return upvalue(NATIVE_INPUT,'nativeInputCache')end
function scans(settings,chat)assert(COUNTS.settings==settings and COUNTS.chat==chat,
 COUNTS.settings..'/'..COUNTS.chat..' expected '..settings..'/'..chat)end
function chatNotify(name)
 local hook=assert(HOOKS[CHAT_PATH..':'..(name or 'OpenInput')])
 assert(type(hook.pre)=='function' and hook.post==nil,'BP uses callback one after its body')
 local settings,chat,writes=COUNTS.settings,COUNTS.chat,COUNTS.mutations
 local forbidden=setmetatable({},{__index=function()error('hook inspected a retained argument')end})
 IN_HOOK=true;hook.pre(forbidden);IN_HOOK=false
 scans(settings,chat);assert(COUNTS.mutations==writes)
end
function replaceChat(name,typing)
 local w=object(name or 'ReplacementChat',CHAT_CLASS);w.IsTyping=typing==true;CHAT_LIST={w};return w
end
function scalarReceipt(value)
 assert(type(value)~='function' and type(value)~='userdata','retained UObject wrapper')
 if type(value)=='table'then
  assert(value.IsValid==nil,'retained UObject double')
  for key,entry in pairs(value)do scalarReceipt(key);scalarReceipt(entry)end
 end
end
function setUp(fn,wanted,value)
 for i=1,100 do local name=debug.getupvalue(fn,i);if not name then break end
  if name==wanted then debug.setupvalue(fn,i,value);return end
 end
 error('Actual upvalue missing: '..wanted)
end
function prepareTick()
 init();PS=object('PlayerState')
 ACTUAL_CONSUME=upvalue(TICK,'consume')
 CONTEXT={world=WORLD,pc=PC,ps=PS,revision=1}
 local kind=object('/Game/Mods/OSPlusPracticeUI/WBP_PracticePicker.WBP_PracticePicker_C')
 PICKER=object('Picker',kind);CANVAS=object('Canvas');PICKER.parent=CANVAS
 PICKER.IsOpen=false;PICKER.OpenRequestReady=false;PICKER.PendingReady=false;PICKER.QueuePendingAction=0
 function PICKER:OSPlus_Close()self.IsOpen=false;self.OpenRequestReady=false;self.PendingReady=false end
 setUp(TICK,'state',{world=WORLD:GetAddress(),pc=PC:GetAddress(),ps=PS:GetAddress(),revision=1,
  widgetPath='Picker',canvasPath='Canvas',populated=true,languageChecked=true,languageRevision=0,
  nativeInputWasBlocked=false})
 -- Execute the real tick decision and real input resolver; isolate unrelated
 -- row/catalog/publication work, whose actual closures have separate fixtures.
 setUp(TICK,'refreshNativeCharacterMenu',function()end)
 setUp(TICK,'livePicker',function()return PICKER end)
 setUp(TICK,'refreshOptionsLanguage',function()end)
 setUp(TICK,'refreshQueue',function(_,_,blocked)QUEUE_BLOCKED=blocked end)
 setUp(TICK,'refreshAvailability',function(_,_,blocked)DISPLAY_BLOCKED=blocked end)
 setUp(TICK,'consume',function()CONSUMED=(CONSUMED or 0)+1 end)
end
function prepareFriends()
 prepareTick();PROVIDER.openFriends=function()end
 local router=object('Router')
 local social=object('Social')
 function social:GetFullName()return 'WBP_SocialModal_C /Game/Mock.Social' end
 function social:GetClass()error('GetClass forbidden on transient menu')end
 social.DisplayState=2;TOP=social;TOP_READS=0
 function router:GetTopOfStack(includingModals)
  assert(includingModals==true and not IN_HOOK)
  TOP_READS=TOP_READS+1;return TOP
 end
 function PC:GetHUD()return HUD end
 HUD=object('HUD',object('/Script/OdyUI.OdyHUD'))
 function HUD:GetUIRouter()return router end
 return social
end
function prepareShortcuts()
 prepareTick()
 setUp(ACTUAL_CONSUME,'readSelection',function()return nil,{}end)
 setUp(ACTUAL_CONSUME,'refreshSelection',function()end)
 setUp(TICK,'consume',ACTUAL_CONSUME)
 upvalue(TICK,'state').mapsAvailable=true
 CONTEXT.host=true;CONTEXT.ready=true;CONTEXT.canManageShared=true
 CONTEXT.canCharacter=true;CONTEXT.canAwakening=true;CONTEXT.canMap=true
 SHORTCUT={world=WORLD,pc=PC,revision=1,canEditArena=true}
 PICKER.SessionRevision=1;PICKER.CanOpen=true;PICKER.OverlayCanEdit=true
 function PICKER:OSPlus_RequestOpen(kind)
  assert(not self.IsOpen and not self.OpenRequestReady)
  if not REJECT_BP then self.OpenRequestKind=kind;self.OpenRequestReady=true end
 end
 function PICKER:OSPlus_Open(kind)self.IsOpen=true;self.ActiveKind=kind;OPENED=kind end
 function press(action)
  return not M.inputBlocked(WORLD,PC,action) and M.openShortcut(action,SHORTCUT)
 end
end
function preparePlay()
 prepareShortcuts()
 NOW=100;os.time=function()return NOW end
 VERSION=1;LABEL='F8';COMMAND=nil
 function PROVIDER.playAccess(previous,revision,world,pc)
  assert(revision==1 and world==WORLD and pc==PC)
  if not VERSION then return end
  if previous==VERSION then return VERSION,nil,COMMAND end
  return VERSION,LABEL,COMMAND
 end
 function PICKER:OSPlus_SetPlayHUD(passive,hint)
  self.passive=passive;self.hint=hint;self.playWrites=(self.playWrites or 0)+1
 end
 function controls()
  assert(press('open_controls') and M.takeIntent())
  M.tick()
 end
end
'''

CASES = {
    'play opens with no interactive controls and a short localized cue that expires without redraws during idle': '''
      preparePlay();M.tick()
      assert(PICKER.passive and PICKER.hint=='F8 · Practice controls' and PICKER.playWrites==1)
      for i=1,30 do M.tick()end;assert(PICKER.playWrites==1)
      NOW=106;M.tick();assert(PICKER.hint=='' and PICKER.passive and PICKER.playWrites==2)
      controls();assert(not PICKER.passive and not PICKER.IsOpen and not OPENED)
      controls();assert(PICKER.passive and PICKER.hint=='')
      upvalue(TICK,'state').language='pt-BR';VERSION=2;LABEL='Ctrl+K';M.tick()
      assert(PICKER.hint=='Ctrl+K · Controles de treino')
    ''',
    'explicitly unbound controls leave the field safe with a Settings route until assigned': '''
      preparePlay();LABEL='';M.tick()
      assert(PICKER.passive and PICKER.hint:find('Esc → Controls',1,true))
      SETTINGS.DisplayState=2;notify();M.tick();assert(PICKER.passive and PICKER.hint=='')
      LABEL='F9';VERSION=2;SETTINGS.DisplayState=0;notify();M.tick()
      assert(PICKER.hint:find('F9') and PICKER.passive)
      controls();assert(not PICKER.passive)
    ''',
    'play controls return to passive after friends, each utility, start, retry or shortcut': '''
      preparePlay();M.tick()
      for _,action in ipairs({2,3,5,6,7,8})do
        controls();assert(not PICKER.passive)
        PICKER.OverlayPendingAction=action;M.tick();assert(PICKER.passive)
        PICKER.OverlayPendingAction=0
      end
      controls();COMMAND=1;M.tick();assert(PICKER.passive)
    ''',
    'hidden play controls never block menu shortcuts, suspended editing or placement': '''
      preparePlay();M.tick();assert(PICKER.passive)
      assert(press('open_strikers'));M.tick();assert(PICKER.IsOpen and not PICKER.passive and OPENED==1)
      PICKER:OSPlus_Close();M.tick();assert(PICKER.passive)
      for _,field in ipairs({'OverlayPaused','StudioRetryConfirm','BotPlacing'})do
        PICKER[field]=true;M.tick();assert(not PICKER.passive and not press('open_controls'))
        PICKER[field]=false;M.tick();assert(PICKER.passive)
      end
      SHORTCUT.canEditArena=false;controls();assert(not PICKER.passive and not PICKER.IsOpen)
      VERSION=nil;M.tick();assert(PICKER.passive)
    ''',
    'opening controls rechecks native focus and never reopens on return from settings or chat': '''
      preparePlay();M.tick();assert(press('open_controls'))
      assert(not press('open_controls'));CHAT.IsTyping=true;M.tick()
      assert(PICKER.passive and not press('open_controls'))
      CHAT.IsTyping=false;chatNotify('CloseInput');M.tick();assert(PICKER.passive)
      controls();assert(not PICKER.passive)
      SETTINGS.DisplayState=2;notify();M.tick();assert(PICKER.passive)
      SETTINGS.DisplayState=0;notify();M.tick();assert(PICKER.passive)
    ''',
    'a passive queue label survives the entry cue without making any control clickable': '''
      preparePlay();M.tick()
      upvalue(TICK,'state').playQueue='Searching · Flex'
      M.tick();assert(PICKER.hint:find('F8') and PICKER.hint:find('Flex') and PICKER.passive)
      NOW=200;M.tick();assert(PICKER.hint=='Searching · Flex' and PICKER.passive)
      controls();assert(PICKER.hint=='' and not PICKER.passive)
      controls();assert(PICKER.hint=='Searching · Flex' and PICKER.passive)
    ''',
    'single Settings discovery per Esc transition, fresh input check on concurrent action': '''
      prepareTick();setUp(TICK,'refreshNativeCharacterMenu',REFRESH)
      M.tick();scans(1,1)
      SETTINGS.DisplayState=2;notify();M.tick();assert(DISPLAY_BLOCKED);scans(2,2)
      SETTINGS.DisplayState=0;notify();M.tick();assert(not DISPLAY_BLOCKED);scans(3,3)
      SETTINGS.DisplayState=2;PICKER.OpenRequestReady=true;notify();M.tick()
      assert(DISPLAY_BLOCKED and not PICKER.OpenRequestReady);scans(5,4)
      scalarReceipt(cache())
    ''',
    'a menu notification between pane refresh and blocking cannot hide a new input owner': '''
      prepareTick();setUp(TICK,'refreshNativeCharacterMenu',REFRESH)
      local other=object('OtherMenu',SETTINGS_CLASS);other.DisplayState=2
      setUp(TICK,'livePicker',function() SETTINGS_LIST={SETTINGS,other};notify();return PICKER end)
      M.tick();assert(DISPLAY_BLOCKED);scans(2,1)
      scalarReceipt(cache())
    ''',
    'native Settings retains input while the field stays paused, then gives shortcuts back without Start': '''
      prepareShortcuts();setUp(TICK,'refreshNativeCharacterMenu',REFRESH)
      CONTEXT.setupHeld=true
      M.tick();assert(OPEN.bTriggerWhenPaused and BACK.bTriggerWhenPaused and not PANE.enabled)
      SETTINGS.DisplayState=2;notify();M.tick()
      assert(DISPLAY_BLOCKED and QUEUE_BLOCKED and not press('open_bot_studio'))
      assert(CONTEXT.setupHeld and not PICKER.IsOpen and BACK.bTriggerWhenPaused)
      SETTINGS.DisplayState=0;notify();M.tick()
      assert(not DISPLAY_BLOCKED and CONTEXT.setupHeld and not PICKER.IsOpen)
      assert(press('open_bot_studio'));M.tick();assert(OPENED==6)
      PICKER:OSPlus_Close();CONTEXT.setupHeld=false;M.tick()
      assert(not OPEN.bTriggerWhenPaused and not BACK.bTriggerWhenPaused and PANE.enabled)
    ''',
    'guest follows the native replicated pause without editing another player or starting the field': '''
      prepareShortcuts();setUp(TICK,'refreshNativeCharacterMenu',REFRESH)
      SHORTCUT.canEditArena=false;CONTEXT.canManageShared=false;CONTEXT.host=false
      CONTEXT.setupHeld=true;M.tick()
      assert(OPEN.bTriggerWhenPaused and BACK.bTriggerWhenPaused and not PANE.enabled)
      SETTINGS.DisplayState=2;notify();M.tick();assert(not press('open_players'))
      SETTINGS.DisplayState=0;notify();M.tick()
      assert(CONTEXT.setupHeld and not press('open_bot_studio') and press('open_players'))
      M.tick();assert(OPENED==3)
      CONTEXT.setupHeld=false;M.tick();assert(not OPEN.bTriggerWhenPaused and not BACK.bTriggerWhenPaused)
    ''',
    'all six shortcuts defer opening until the same current UI pass as a HUD click': '''
      prepareShortcuts()
      for action,kind in pairs({open_strikers=1,open_awakenings=2,open_players=3,open_maps=4,open_bot_studio=6,open_train=7})do
       assert(press(action) and not PICKER.IsOpen and PICKER.OpenRequestReady and PICKER.OpenRequestKind==kind)
       assert(not press('open_players') and M.takeIntent() and not M.takeIntent())
       M.tick();assert(OPENED==kind and PICKER.IsOpen and not PICKER.OpenRequestReady)
       assert(M.takeIntent()==(kind==1 or kind==2 or kind==3 or kind==6))
       assert(not press('open_strikers'));PICKER:OSPlus_Close()
      end
      assert(not press('open_unknown') and not M.takeIntent())
    ''',
    'sequence entry opens Set up when only human participants are present': '''
      prepareShortcuts();local scans=0;local roster={{isLocal=true},{isLocal=false,isBot=false}}
      PROVIDER.setupSnapshot=function()scans=scans+1;return {roster=roster}end
      assert(press('open_bot_studio'));M.tick();assert(OPENED==3 and scans==1)
      for i=1,100 do M.tick()end;assert(scans==1)
      PICKER:OSPlus_Close();roster[3]={isBot=true}
      assert(press('open_bot_studio'));M.tick();assert(OPENED==6 and scans==2)
    ''',
    'owned paused setup remains accessible and keeping setup closed preserves the guest role': '''
      prepareShortcuts();CONTEXT.setupHeld=true
      assert(press('open_bot_studio'));M.tick();assert(OPENED==6)
      PICKER:OSPlus_Close();SHORTCUT.canEditArena=false;CONTEXT.canManageShared=false;CONTEXT.host=false
      for _,action in ipairs({'open_maps','open_train','open_bot_studio'})do assert(not press(action)) end
      assert(press('open_players'));M.tick();assert(OPENED==3)
      PICKER:OSPlus_Close();PICKER:OSPlus_RequestOpen(0);M.tick();assert(PICKER.IsOpen and OPENED==3)
      PICKER:OSPlus_Close();PICKER:OSPlus_RequestOpen(7);M.tick();assert(not PICKER.IsOpen)
    ''',
    'between key down and focus, stale readiness, permissions, chat and map availability are rechecked': '''
      prepareShortcuts()
      for action,guard in pairs({open_strikers='canCharacter',open_awakenings='canAwakening',
          open_players='ready',open_maps='canMap',open_bot_studio='canManageShared',open_train='canManageShared'})do
       assert(press(action));CONTEXT[guard]=false;M.tick()
       assert(not PICKER.IsOpen and not PICKER.OpenRequestReady);CONTEXT[guard]=true
      end
      assert(press('open_maps'));upvalue(TICK,'state').mapsAvailable=false;M.tick()
      assert(not PICKER.IsOpen and not PICKER.OpenRequestReady)
      assert(press('open_players'));CHAT.IsTyping=true;M.tick()
      assert(not PICKER.IsOpen and not PICKER.OpenRequestReady and not press('open_train'))
      CHAT.IsTyping=false;SETTINGS.DisplayState=2;assert(not press('open_train'))
    ''',
    'library searches use only the current catalog and keep text input exclusive': '''
      prepareShortcuts()
      local lookup=upvalue(TICK,'presetSearchLabel')
      local state=upvalue(TICK,'state')
      state.strikerIndex={CD_FlexibleBrawler={name='Juliette'}}
      state.terrainIndex={GTD_AhtenCity={name='Cidade de Ahten'}}
      PICKER.IsOpen=true;PICKER.ActiveKind=8
      for _,field in ipairs({'OverlayLibrarySearch','OverlayPresetName'})do
        PICKER[field]={HasKeyboardFocus=function()return true end}
        assert(M.inputBlocked(WORLD,PC) and not press('open_players') and not press('open_train'))
        PICKER[field]=nil
      end
      StaticFindObject=function()error('No native asset lookups while searching')end
      for i=1,200 do
        assert(lookup('CD_FlexibleBrawler')=='Juliette' and lookup('GTD_AhtenCity')=='Cidade de Ahten')
        assert(not lookup('CD_Unknown') and not lookup('/Game/Mods/Example') and not lookup({}))
      end
      state.populated=false;assert(not lookup('CD_FlexibleBrawler'))
      state.terrainIndex=nil;state.populated=true;assert(not lookup('GTD_AhtenCity'))
    ''',
    'binding cannot clobber a HUD action, placement, pending edit or text field': '''
      prepareShortcuts()
      for _,field in ipairs({'PendingBusy','PendingReady','OverlayBusy','OverlayPresetBusy','StudioWaiting','StudioRemoving','BotPlacing','IsOpen'})do
       PICKER[field]=true
       assert(M.inputBlocked(WORLD,PC) and not press('open_controls') and not press('open_players') and not PICKER.OpenRequestReady)
       PICKER[field]=false
      end
      for _,field in ipairs({'QueuePendingAction','OverlayPendingAction','SetupPendingAction','BotPendingAction','SequencePendingAction','ScenarioPendingAction'})do
       PICKER[field]=1;assert(not press('open_maps') and not PICKER.OpenRequestReady)
       assert(M.inputBlocked(WORLD,PC));PICKER[field]=0 -- Start/Retry have no target menu
      end
      PICKER.OverlayCanEdit=false;assert(not press('open_bot_studio'))
      PICKER.BotPlacing=true;assert(M.inputBlocked(WORLD,PC))
    ''',
    'stale session, detached picker and BP refusal cannot queue focus or wake work': '''
      prepareShortcuts()
      SHORTCUT.revision=2;assert(not press('open_players'));SHORTCUT.revision=1
      PICKER.SessionRevision=2;assert(not press('open_players'));PICKER.SessionRevision=1
      PICKER.parent=object('other');assert(not press('open_players'));PICKER.parent=CANVAS
      REJECT_BP=true;assert(not press('open_players') and not M.takeIntent())
    ''',
    'Friends suppresses Practice shortcuts and pending commands without idle router reads': '''
      local social=prepareFriends()
      for i=1,120 do M.tick()end;assert(TOP_READS==0)
      assert(M.inputBlocked(WORLD,PC))
      PICKER.OpenRequestReady=true;M.tick()
      assert(QUEUE_BLOCKED and DISPLAY_BLOCKED and CONSUMED==120)
      social.DisplayState=0;assert(not M.inputBlocked(WORLD,PC))
    ''',
    'a hidden, retired or foreign social window cannot block active Practice': '''
      local social=prepareFriends();social.owner=object('Foreign')
      assert(not M.inputBlocked(WORLD,PC))
      social.owner=PC;social.alive=false;assert(not M.inputBlocked(WORLD,PC))
      TOP=nil;assert(not M.inputBlocked(WORLD,PC))
      TOP=object('GameHud');TOP.DisplayState=2;assert(not M.inputBlocked(WORLD,PC))
    ''',
    'native friend chats also own the keyboard without class dereferences': '''
      local social=prepareFriends()
      for _,name in ipairs({'WBP_FriendChatModal_C','WBP_FriendChat_StartChatModal_C'})do
       function social:GetFullName()return name..' /Game/Mock.DM' end
       assert(M.inputBlocked(WORLD,PC))
      end
      function social:GetFullName()return nil end
      assert(not M.inputBlocked(WORLD,PC))
    ''',
    'a non Ody HUD cannot receive Practice router calls or suppress the Home shortcut': '''
      prepareFriends();HUD=object('OtherHUD',object('OtherClass'))
      assert(not M.inputBlocked(WORLD,PC) and TOP_READS==0)
    ''',
    'feedback needs the current picker and revision and tolerates an old cook or failed callback': '''
      prepareTick()
      local calls={}
      function PICKER:OSPlus_UIFeedback(cue)calls[#calls+1]=cue end
      M.feedback('core',1)
      local fn=object('/Game/Mods/OSPlusPracticeUI/WBP_PracticePicker.WBP_PracticePicker_C:OSPlus_UIFeedback')
      M.feedback('core',2);M.feedback('unknown',1)
      assert(#calls==0)
      for _,name in ipairs({'place','reset','core','spawn','remove'})do M.feedback(name,1) end
      assert(table.concat(calls,',')=='3,9,10,11,12')
      function PICKER:OSPlus_UIFeedback()error('audio unavailable') end
      M.feedback('core',1)
      setUp(TICK,'livePicker',function()return nil end)
      M.feedback('spawn',1)
      assert(#calls==5 and not M.takeIntent())
    ''',
    'intent hook coalesces notifications, registers once and never reads the UObject': '''
      prepareTick()
      local listen=upvalue(upvalue(TICK,'mount'),'listenForIntents')
      local before,writes=COUNTS.register,COUNTS.mutations
      assert(not M.takeIntent());listen();listen();assert(COUNTS.register==before+1)
      local hook=assert(HOOKS['/Game/Mods/OSPlusPracticeUI/WBP_PracticePicker.WBP_PracticePicker_C:OSPlus_NotifyIntent'])
      local forbidden=setmetatable({},{__index=function()error('hook inspected a retained argument')end})
      IN_HOOK=true;hook.pre(forbidden);hook.pre(forbidden);IN_HOOK=false
      assert(COUNTS.mutations==writes and not CONSUMED);scans(0,0)
      assert(M.takeIntent() and not M.takeIntent())
      hook.pre(forbidden);assert(M.takeIntent() and not M.takeIntent())
    ''',
    'missing BP intent hook keeps ordinary tick consumption and does not retry registration': '''
      prepareTick()
      local listen=upvalue(upvalue(TICK,'mount'),'listenForIntents')
      local register=RegisterHook
      function RegisterHook()FAILURES=(FAILURES or 0)+1;error('fixture hook unavailable')end
      listen();listen();RegisterHook=register
      assert(FAILURES==1 and not M.takeIntent())
      assert(LOGS[#LOGS]:find('UI intent notifications unavailable',1,true))
      PICKER.OpenRequestReady=true;PICKER.OpenRequestKind=0;M.tick()
      assert(CONSUMED==1 and not DISPLAY_BLOCKED)
    ''',
    'held Options request reopens the Studio and leaves its Start control reachable': '''
      prepareTick();CONTEXT.setupHeld=true;CONTEXT.host=true;CONTEXT.canManageShared=true
      setUp(ACTUAL_CONSUME,'readSelection',function()return nil,{}end)
      setUp(ACTUAL_CONSUME,'refreshSelection',function()end)
      setUp(TICK,'consume',ACTUAL_CONSUME)
      function PICKER:OSPlus_Open(kind)self.IsOpen=true;self.ActiveKind=kind;OPENED=kind end
      PICKER.OpenRequestReady=true;PICKER.OpenRequestKind=0;M.tick()
      assert(OPENED==6 and PICKER.IsOpen and not PICKER.OpenRequestReady)
      PICKER:OSPlus_Close();PICKER.OpenRequestReady=true;M.tick()
      assert(OPENED==6 and PICKER.IsOpen,'closing a held picker must not lose Start recovery')
    ''',
    'ordinary Options entry keeps the default page and blocked held entry cannot open': '''
      prepareTick()
      setUp(ACTUAL_CONSUME,'readSelection',function()return nil,{}end)
      setUp(ACTUAL_CONSUME,'refreshSelection',function()end)
      setUp(TICK,'consume',ACTUAL_CONSUME)
      function PICKER:OSPlus_Open(kind)self.IsOpen=true;self.ActiveKind=kind;OPENED=kind end
      PICKER.OpenRequestReady=true;PICKER.OpenRequestKind=0;M.tick();assert(OPENED==0)
      PICKER:OSPlus_Close();OPENED=nil;CONTEXT.setupHeld=true;CHAT.IsTyping=true
      PICKER.OpenRequestReady=true;M.tick();assert(OPENED==nil and not PICKER.IsOpen)
    ''',
    'settled ticks use live scalar owner receipts with zero additional global scans': '''
      init();assert(not read());scans(1,1);assert(COUNTS.register==4)
      for i=1,120 do assert(not read())end
      scans(1,1);assert(COUNTS.register==4);scalarReceipt(cache())
    ''',
    'live Settings and typing changes are checked even without a notification': '''
      init();assert(not read());SETTINGS.DisplayState=2;assert(read());SETTINGS.DisplayState=0
      CHAT.IsTyping=true;assert(read());CHAT.IsTyping=false;assert(not read());scans(1,1)
    ''',
    'native menu observer invalidates discovery without reading or mutating engine objects': '''
      init();assert(not read());local other=object('ReplacementSettings',SETTINGS_CLASS)
      other.DisplayState=2;SETTINGS_LIST={SETTINGS,other};notify();assert(read());scans(2,2)
      for i=1,10 do assert(read())end;scans(2,2)
    ''',
    'chat observer discovers replacement widgets and coalesces repeated events': '''
      init();assert(not read());local other=replaceChat(nil,true)
      chatNotify();chatNotify();assert(read());scans(2,2);assert(COUNTS.register==4)
      other.IsTyping=false;chatNotify('CloseInput');assert(not read());scans(3,3)
    ''',
    'immediate guards force fresh discovery when a new owner had no prior event': '''
      init();assert(not read());local extra=object('SecondChat',CHAT_CLASS);extra.IsTyping=true
      CHAT_LIST={CHAT,extra};assert(not read());scans(1,1)
      assert(read(true));scans(2,2);assert(M.inputBlocked(WORLD,PC));scans(3,3)
    ''',
    'world and controller changes cannot reuse an old input owner': '''
      init();CHAT.IsTyping=true;assert(read());WORLD=object('NewWorld');PC=object('NewController')
      assert(not read());scans(2,2)
      moveOwnership(WORLD,PC);CHAT.world=WORLD;CHAT.owner=PC
      assert(read());scans(3,3);scalarReceipt(cache())
    ''',
    'path reuse with a different address triggers discovery before reading the new flag': '''
      init();assert(not read());local old=CHAT;CHAT=replaceChat('Chat',true)
      assert(old:GetAddress()~=CHAT:GetAddress());assert(read());scans(1,2)
    ''',
    'cached class changes invalidate the receipt even at the same path and address': '''
      init();assert(not read());CHAT.kind=object('/Game/Other/Namesake.WBP_ModChat_C')
      CHAT.IsTyping=true;assert(read());scans(1,2)
    ''',
    'destroyed cache entries never receive owner or input reads': '''
      init();assert(not read());CHAT.alive=false
      function CHAT:GetWorld()error('retired world accessor')end
      replaceChat(nil,true);assert(read());scans(1,2)
    ''',
    'foreign global candidates never block local input': '''
      init();local foreign=object('ForeignChat',CHAT_CLASS);foreign.owner=object('ForeignController')
      foreign.IsTyping=true;CHAT_LIST={foreign,CHAT};assert(not read());scans(1,1)
      local other=object('ForeignSettings',SETTINGS_CLASS);other.world=object('ForeignWorld');other.DisplayState=2
      SETTINGS_LIST={other,SETTINGS};assert(not read(true));scans(2,2)
    ''',
    'missing Settings discovery is bounded then resumed by its native lifecycle event': '''
      init();SETTINGS_LIST={};for i=1,120 do assert(not read())end
      scans(10,1);SETTINGS_LIST={SETTINGS};SETTINGS.DisplayState=2
      assert(not read());notify();assert(read());scans(11,2)
    ''',
    'missing chat after lifecycle registration has bounded discovery and a working wake event': '''
      init();assert(not read());CHAT.alive=false;CHAT_LIST={}
      for i=1,120 do assert(not read())end
      scans(1,11);replaceChat(nil,true);chatNotify();assert(read());scans(2,12)
    ''',
    'late chat class keeps safe discovery until its observers can be registered': '''
      init();CHAT_LIST={};for i=1,12 do assert(not read())end
      scans(1,12);CHAT_LIST={CHAT};CHAT.IsTyping=true;assert(read());scans(1,13)
      for i=1,30 do assert(read())end;scans(1,13);assert(COUNTS.register==4)
    ''',
    'failed chat observer registration retains fallback without re-registering every tick': '''
      init();local original=RegisterHook
      function RegisterHook(name,...)
       if name:find('WBP_ModChat_C:',1,true)then error('fixture unavailable')end
       return original(name,...)
      end
      assert(not read());for i=1,30 do assert(not read())end
      scans(1,31);assert(#LOGS==3)
      RegisterHook=original;notify();assert(not read());scans(2,32)
      for i=1,30 do assert(not read())end;scans(2,32);assert(COUNTS.register==4)
    ''',
    'actual tick invalidates input receipts when the current viewport disappears': '''
      init();assert(not read());VIEWPORT.alive=false;M.tick();assert(cache()==nil)
      VIEWPORT.alive=true;assert(not read());scans(2,2)
    ''',
    'invalid owners and failed native reads make the public action guard fail closed': '''
      init();PC.alive=false;assert(M.inputBlocked(WORLD,PC));scans(0,0);PC.alive=true
      function FindAllOf()error('native discovery unavailable')end
      assert(M.inputBlocked(WORLD,PC))
    ''',
    'real idle tick selects receipt reads rather than forced discovery': '''
      prepareTick();M.tick();assert(DISPLAY_BLOCKED==false and QUEUE_BLOCKED==false and CONSUMED==1)
      for i=1,120 do M.tick()end
      scans(1,1);assert(CONSUMED==121)
    ''',
    'real tick forces fresh discovery for an open request': '''
      prepareTick();M.tick();replaceChat(nil,true);PICKER.OpenRequestReady=true
      M.tick();assert(DISPLAY_BLOCKED and QUEUE_BLOCKED and CONSUMED==1);scans(2,2)
    ''',
    'real tick forces fresh discovery for a selection request': '''
      prepareTick();M.tick();replaceChat(nil,true);PICKER.IsOpen=true;PICKER.PendingReady=true
      M.tick();assert(DISPLAY_BLOCKED and QUEUE_BLOCKED and CONSUMED==1);scans(2,2)
    ''',
    'a library map change retires this tick before bot or second picker input': '''
      prepareTick()
      setUp(TICK,'setupUI',{tick=function()SWITCHED=true;return 'mapTravel' end})
      setUp(TICK,'botUI',{tick=function()OLD_BOT_TICK=true end})
      M.tick();assert(SWITCHED and not OLD_BOT_TICK and not CONSUMED)
    ''',
    'real tick forces fresh discovery before handing a queue action to the coordinator': '''
      prepareTick();M.tick();replaceChat(nil,true);PICKER.QueuePendingAction=1
      M.tick();assert(DISPLAY_BLOCKED and QUEUE_BLOCKED and CONSUMED==1);scans(2,2)
    ''',
}

results = []
for name, body in CASES.items():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.globals().SOURCE = SOURCE
    runtime.execute(SETUP)
    try:
        runtime.execute(body)
    except Exception as exc:
        raise RuntimeError(name) from exc
    results.append({'name': name, 'passed': True})
print(json.dumps({'source': str(SOURCE_PATH.resolve()),
                  'sha256': hashlib.sha256(SOURCE.encode()).hexdigest(),
                  'passed': len(results), 'cases': results}, indent=2))
