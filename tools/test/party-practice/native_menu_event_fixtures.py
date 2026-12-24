"""Run the real Practice Settings lifecycle/row code with reflected ownership doubles."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'mod/OSPlus/scripts/practice_ui.lua'
SOURCE = SOURCE_PATH.read_text(encoding='utf-8')
SETUP = r'''
OBJECTS={};HOOKS={};LOGS={};COUNTS={scan=0,mutations=0,register=0};local serial=0
function object(name,kind)
 serial=serial+1
 local o={name=name,address=serial,alive=true,kind=kind,world=WORLD,owner=PC,visibility=4,enabled=true}
 function o:IsValid()assert(not IN_HOOK);return self.alive end
 function o:GetAddress()assert(not IN_HOOK);return self.address end
 function o:GetClass()assert(not IN_HOOK);return self.kind end
 function o:GetFName()return {ToString=function()return self.name:match('([^./]+)$')end}end
 function o:GetFullName()return 'Object '..self.name end
 function o:IsA(wanted)return self.kind==wanted end
 function o:GetWorld()return self.world end
 function o:GetOwningPlayer()return self.owner end
 function o:GetOuter()return self.outer end
 function o:GetParent()return self.parent end
 function o:GetVisibility()return self.visibility end
 function o:GetIsEnabled()return self.enabled end
 function o:SetVisibility(value)assert(not IN_HOOK);COUNTS.mutations=COUNTS.mutations+1;self.visibility=value end
 function o:SetIsEnabled(value)assert(not IN_HOOK);COUNTS.mutations=COUNTS.mutations+1;self.enabled=value end
 OBJECTS[name]=o;return o
end
BOX=object('/Script/UMG.HorizontalBox');COMBO=object('/Script/UMG.ComboBoxString')
BUTTON=object('/Script/UMG.Button')
PANE_CLASS=object('/Game/Native/WBP_Settings_Practice.WBP_Settings_Practice_C')
WORLD=object('World');PC=object('Controller');VIEWPORT=object('Viewport')
ACTION=object('/Script/EnhancedInput.InputAction')
OPEN=object('/Game/Prometheus/Input/Actions/IA_OpenSettings.IA_OpenSettings',ACTION)
BACK=object('/Game/Prometheus/UI/Input/Actions/IA_CloseMenu.IA_CloseMenu',ACTION)
OTHER=object('/Game/Prometheus/Input/Actions/IA_MoveBackwards.IA_MoveBackwards',ACTION)
OPEN.bTriggerWhenPaused=false;BACK.bTriggerWhenPaused=false;OTHER.bTriggerWhenPaused=false
COUNTS.actionLookups=0
SETTINGS=object('Settings');SETTINGS.DisplayState=0
HUB_TREE=object('Settings.WidgetTree');HUB_TREE.outer=SETTINGS;SETTINGS.WidgetTree=HUB_TREE
HUB_ROOT=object('HubRoot');HUB_ROOT.outer=HUB_TREE;HUB_TREE.RootWidget=HUB_ROOT
PANE=object('Settings.WidgetTree.WBP_Settings_Practice',PANE_CLASS);PANE.outer=HUB_TREE;PANE.parent=HUB_ROOT
TREE=object('PracticeTree');TREE.outer=PANE;PANE.WidgetTree=TREE
ROW=object('PracticeTree.CharacterSelectBox',BOX);ROW.outer=TREE
DROP=object('PracticeTree.CharacterSelectDropdown',COMBO);DROP.outer=TREE;DROP.parent=ROW
BOTROW=object('PracticeTree.EnemyCharacterBox',BOX);BOTROW.outer=TREE;BOTROW.visibility=1;BOTROW.enabled=false
SPAWN=object('PracticeTree.SpawnEnemyButton',BUTTON);SPAWN.outer=TREE;SPAWN.parent=BOTROW
SETTINGS_LIST={SETTINGS};CONTEXT=nil
function StaticFindObject(name)
 assert(not IN_HOOK,'native hook performed engine discovery')
 if name==OPEN.name or name==BACK.name then COUNTS.actionLookups=COUNTS.actionLookups+1 end
 if name=='/Script/Engine.KismetSystemLibrary:IsValid'then return function(_,o)return o and o.alive end end
 return OBJECTS[name]
end
function FindAllOf(kind)
 assert(not IN_HOOK,'native hook performed a global scan')
 if kind=='WBP_SettingsHub_C'then COUNTS.scan=COUNTS.scan+1;return SETTINGS_LIST end
 if kind=='WBP_ModChat_C'then return {}end
 error('Unexpected global scan '..tostring(kind))
end
function RegisterHook(name,pre,post)
 COUNTS.register=COUNTS.register+1
 if FAIL_MENU_HOOK and name:find('OnMenuDisplayStateChanged',1,true)then error('fixture hook unavailable')end
 assert(not HOOKS[name],'Hook registered twice');HOOKS[name]={pre=pre,post=post}
 return COUNTS.register,COUNTS.register+100
end
package.loaded.UEHelpers={GetKismetSystemLibrary=function()return {}end,
 GetGameViewportClient=function()return VIEWPORT end,
 GetGameplayStatics=function()return {GetPlayerController=function()return PC end}end}
package.loaded.practice_catalog={}
M=assert(load(SOURCE,'practice_ui.lua','t'))()
PROVIDER={context=function()return CONTEXT end,chooseCharacter=function()end,chooseAwakening=function()end,
 chooseMap=function()end,log=function(message)LOGS[#LOGS+1]=message end}
function upvalue(fn,wanted)
 for i=1,100 do local name,value=debug.getupvalue(fn,i);if not name then break end
  if name==wanted then return value end
 end
 error('Actual closure upvalue absent: '..wanted)
end
TICK=upvalue(M.tick,'tick');REFRESH=upvalue(TICK,'refreshNativeCharacterMenu')
function init()M.init(PROVIDER)end
function refresh(admitted,revision,held)REFRESH(WORLD,PC,admitted~=false,revision or 1,held)end
function notify()
 local observer=assert(HOOKS['/Script/OdyUI.OdyUIRouter:OnMenuDisplayStateChanged'])
 local scans,writes=COUNTS.scan,COUNTS.mutations
 local forbidden=setmetatable({},{__index=function()error('Hook inspected a retained argument')end})
 IN_HOOK=true;observer.pre(forbidden,forbidden,forbidden,forbidden)
 observer.post(forbidden,forbidden,forbidden,forbidden);IN_HOOK=false
 assert(COUNTS.scan==scans and COUNTS.mutations==writes)
end
function hidden()assert(ROW.visibility==1 and ROW.enabled==false)end
function restored()assert(ROW.visibility==4 and ROW.enabled==true)end
function moveOwnership(world,pc)SETTINGS.world=world;SETTINGS.owner=pc;PANE.world=world;PANE.owner=pc end
'''

CASES = {
    'paused field allows the native Settings and Back actions without enabling movement': '''
      init();refresh();assert(not OPEN.bTriggerWhenPaused and not BACK.bTriggerWhenPaused)
      refresh(true,1,true)
      -- EnhancedPlayerInput.cpp suppresses an otherwise triggered action
      -- when bGamePaused && !Action->bTriggerWhenPaused.
      assert(OPEN.bTriggerWhenPaused,'Settings input suppressed by the setup pause')
      assert(BACK.bTriggerWhenPaused and not OTHER.bTriggerWhenPaused)
      assert(not PANE.enabled and SETTINGS.enabled and HUB_ROOT.enabled)
      local n=COUNTS.actionLookups
      for i=1,120 do refresh(true,1,true)end
      assert(COUNTS.actionLookups==n)
      SETTINGS.DisplayState=2;notify();refresh(true,1,true)
      SETTINGS.DisplayState=0;notify();refresh(true,1,true)
      assert(OPEN.bTriggerWhenPaused and BACK.bTriggerWhenPaused and not PANE.enabled)
      refresh(true,1,false)
      assert(not OPEN.bTriggerWhenPaused and not BACK.bTriggerWhenPaused and PANE.enabled)
    ''',
    'pre-enabled Back is left alone and foreign replacement at the same path is untouched': '''
      BACK.bTriggerWhenPaused=true;init();refresh(true,1,true)
      assert(OPEN.bTriggerWhenPaused and BACK.bTriggerWhenPaused)
      local old=OPEN;old.alive=false;OPEN=object(old.name,ACTION);OPEN.bTriggerWhenPaused=true
      refresh(false);assert(OPEN.bTriggerWhenPaused and BACK.bTriggerWhenPaused)
    ''',
    'only the exact input asset class and the boolean property are eligible': '''
      OPEN.kind=BUTTON;BACK.bTriggerWhenPaused=1
      init();refresh(true,1,true)
      assert(not OPEN.bTriggerWhenPaused and BACK.bTriggerWhenPaused==1 and not PANE.enabled)
      OPEN.kind=ACTION;BACK.bTriggerWhenPaused=false
      notify();refresh(true,1,true);assert(OPEN.bTriggerWhenPaused and BACK.bTriggerWhenPaused)
      refresh(false);assert(not OPEN.bTriggerWhenPaused and not BACK.bTriggerWhenPaused)
    ''',
    'an unconstructed hub does not block native input or leak the temporary action across viewport teardown': '''
      SETTINGS_LIST={};init();refresh(true,1,true)
      assert(OPEN.bTriggerWhenPaused and BACK.bTriggerWhenPaused)
      VIEWPORT.alive=false;M.tick()
      assert(not OPEN.bTriggerWhenPaused and not BACK.bTriggerWhenPaused)
    ''',
    'Retry and Start wake the existing input pump without waiting for the maintenance interval': '''
      init();refresh();assert(not M.takeIntent())
      M.setupPauseChanged(true);assert(M.takeIntent() and not M.takeIntent())
      assert(OPEN.bTriggerWhenPaused and BACK.bTriggerWhenPaused)
      refresh(true,1,true);assert(OPEN.bTriggerWhenPaused and BACK.bTriggerWhenPaused)
      M.setupPauseChanged(false);assert(M.takeIntent())
      assert(not OPEN.bTriggerWhenPaused and not BACK.bTriggerWhenPaused)
    ''',
    'late Back action joins on the Settings notification and does not re-enable unrelated controls': '''
      OBJECTS[BACK.name]=nil
      init();refresh(true,1,true)
      assert(OPEN.bTriggerWhenPaused and not BACK.bTriggerWhenPaused)
      SETTINGS.DisplayState=2;OBJECTS[BACK.name]=BACK;notify();refresh(true,1,true)
      assert(BACK.bTriggerWhenPaused and not OTHER.bTriggerWhenPaused)
      refresh(false);assert(not OPEN.bTriggerWhenPaused and not BACK.bTriggerWhenPaused)
    ''',
    'held setup disables only exact Practice pane and restores on Start without idle scans': '''
      init();refresh(true,1,true);assert(PANE.enabled==false and SETTINGS.enabled and HUB_ROOT.enabled)
      local scans,writes=COUNTS.scan,COUNTS.mutations
      for i=1,120 do refresh(true,1,true)end;assert(COUNTS.scan==scans and COUNTS.mutations==writes)
      refresh(true,1,false);assert(PANE.enabled and ROW.enabled==false and BOTROW.enabled==false)
      assert(COUNTS.scan==scans+1 and COUNTS.mutations==writes+1)
    ''',
    'held setup preserves an already disabled pane and normal Practice restores owned state': '''
      PANE.enabled=false;init();refresh(true,1,true);refresh(true,1,false);assert(not PANE.enabled)
      PANE.enabled=true;refresh(true,1,true);assert(not PANE.enabled);refresh(false);assert(PANE.enabled)
    ''',
    'held pane receipt never changes an unowned or replacement pane': '''
      init();refresh(true,1,true);local old=PANE
      WORLD=object('NewWorld');PC=object('NewController');refresh(false);assert(not old.enabled)
      moveOwnership(WORLD,PC);notify();refresh(false);assert(old.enabled)
    ''',
    'native bot row is hidden once and restores original settings after exit': '''
      BOTROW.visibility=4;BOTROW.enabled=true;init();refresh();hidden()
      assert(BOTROW.visibility==1 and BOTROW.enabled==false and COUNTS.mutations==4)
      for i=1,120 do refresh()end;assert(COUNTS.scan==1 and COUNTS.mutations==4)
      refresh(false);restored();assert(BOTROW.visibility==4 and BOTROW.enabled and COUNTS.mutations==8)
    ''',
    'unowned native spawn control is never hidden': '''
      BOTROW.visibility=4;BOTROW.enabled=true;SPAWN.parent=HUB_ROOT;init();refresh()
      hidden();assert(BOTROW.visibility==4 and BOTROW.enabled and COUNTS.mutations==2)
    ''',
    'init registers one native router observer and rejects duplicate initialization': '''
      init();assert(COUNTS.register==2)
      assert(type(HOOKS['/Script/OdyUI.OdyUIRouter:OnMenuDisplayStateChanged'].post)=='function')
      local ok=pcall(M.init,PROVIDER);assert(not ok and COUNTS.register==2)
    ''',
    'initial preparation stops discovery throughout settled 500 ms pump passes': '''
      init();refresh();hidden();assert(COUNTS.scan==1 and COUNTS.mutations==2)
      for i=1,120 do refresh()end
      hidden();assert(COUNTS.scan==1 and COUNTS.mutations==2)
    ''',
    'menu transitions mark scalar work and repeated notifications coalesce': '''
      init();refresh();ROW.visibility=4;ROW.enabled=true
      notify();notify();notify();restored();assert(COUNTS.scan==1)
      refresh();hidden();assert(COUNTS.scan==2 and COUNTS.mutations==4)
      refresh();assert(COUNTS.scan==2)
    ''',
    'missing initial pane has ten attempts then awaits a real lifecycle transition': '''
      init();OBJECTS[PANE.name]=nil
      for i=1,120 do refresh()end
      assert(COUNTS.scan==10 and COUNTS.mutations==0 and #LOGS==2)
      OBJECTS[PANE.name]=PANE;refresh();restored();assert(COUNTS.scan==10)
      notify();refresh();hidden();assert(COUNTS.scan==11)
    ''',
    'pane becoming ready inside the bounded handoff ends retries immediately': '''
      init();OBJECTS[PANE.name]=nil;refresh();refresh();refresh()
      OBJECTS[PANE.name]=PANE;refresh();hidden()
      for i=1,120 do refresh()end
      assert(COUNTS.scan==4 and COUNTS.mutations==2)
    ''',
    'native row errors are bounded as well as expected construction gaps': '''
      init();function PANE:GetParent()error('fixture native accessor unavailable')end
      for i=1,120 do refresh()end
      assert(COUNTS.scan==10 and COUNTS.mutations==0)
      function PANE:GetParent()return self.parent end
      notify();refresh();hidden();assert(COUNTS.scan==11)
    ''',
    'revision and admission changes invalidate without native menu notifications': '''
      init();refresh();assert(COUNTS.scan==1)
      refresh(true,2);assert(COUNTS.scan==2)
      refresh(false,2);restored();assert(COUNTS.scan==2)
      for i=1,30 do refresh(false,2)end
      assert(COUNTS.scan==2 and COUNTS.mutations==4)
      refresh(true,2);hidden();assert(COUNTS.scan==3)
    ''',
    'world and controller handoffs require new current ownership before touching the row': '''
      init();refresh();hidden();local oldWorld,oldPC=WORLD,PC
      WORLD=object('NewWorld');refresh();assert(COUNTS.scan==2 and COUNTS.mutations==2)
      moveOwnership(WORLD,PC);refresh();assert(COUNTS.scan==3)
      PC=object('NewController');refresh();assert(COUNTS.scan==4 and COUNTS.mutations==2)
      moveOwnership(WORLD,PC);refresh();assert(COUNTS.scan==5)
      refresh(false);restored();assert(COUNTS.mutations==4)
    ''',
    'actual public tick invalidates after an unavailable viewport without touching stale widgets': '''
      init();refresh();hidden();VIEWPORT.alive=false
      M.tick();assert(COUNTS.scan==1 and COUNTS.mutations==2)
      VIEWPORT.alive=true;refresh();assert(COUNTS.scan==2)
      CONTEXT=nil;M.tick();restored();assert(COUNTS.mutations==4)
    ''',
    'pooled cleanup retries late current ownership without another router notification': '''
      init();refresh();hidden();WORLD=object('NewWorld');PC=object('NewController')
      refresh(false);refresh(false);hidden();assert(COUNTS.mutations==2)
      moveOwnership(WORLD,PC);refresh(false);restored();assert(COUNTS.mutations==4)
      for i=1,30 do refresh(false)end
      assert(COUNTS.scan==1 and COUNTS.mutations==4)
    ''',
    'unresolved cleanup ownership also stops after its bounded retry window': '''
      init();refresh();WORLD=object('NewWorld');PC=object('NewController')
      for i=1,30 do refresh(false)end
      hidden();assert(COUNTS.mutations==2)
      moveOwnership(WORLD,PC);refresh(false);hidden()
      notify();refresh(false);restored();assert(COUNTS.mutations==4)
    ''',
    'cleanup preserves native changes and never restores a foreign current owner': '''
      init();refresh();ROW.visibility=2;ROW.enabled=true
      refresh(false);assert(ROW.visibility==2 and ROW.enabled==true and COUNTS.mutations==2)
      refresh();hidden();local writes=COUNTS.mutations
      PC=object('ForeignController');refresh(false);assert(COUNTS.mutations==writes)
      moveOwnership(WORLD,PC);notify();refresh(false)
      assert(ROW.visibility==2 and ROW.enabled==true)
    ''',
    'late replacement hierarchy is resolved after notification using its fresh scalar identity': '''
      init();refresh();local oldRow=ROW
      oldRow.alive=false;ROW=object('PracticeTree.CharacterSelectBox',BOX);ROW.outer=TREE;DROP.parent=ROW
      notify();refresh();hidden();assert(COUNTS.scan==2)
      refresh(false);restored()
    ''',
    'hook failure retains established polling behavior and logs its fallback once': '''
      FAIL_MENU_HOOK=true;init();refresh();refresh();refresh();hidden()
      assert(COUNTS.scan==3 and COUNTS.mutations==2)
      assert(LOGS[1]:find('keeps its existing fallback',1,true))
    ''',
}

results = []
for name, body in CASES.items():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.globals().SOURCE = SOURCE
    runtime.execute(SETUP)
    runtime.execute(body)
    results.append({'name': name, 'passed': True})
print(json.dumps({'source': str(SOURCE_PATH.resolve()),
                  'sha256': hashlib.sha256(SOURCE.encode()).hexdigest(),
                  'passed': len(results), 'cases': results}, indent=2))
