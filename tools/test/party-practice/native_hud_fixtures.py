"""Actual Practice UI native-HUD resolver; models reflected widget ownership only."""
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
OBJECTS={};ALL_HUDS={};ALL_BUTTONS={};COUNTS={scan=0,child=0};local serial=0
function object(name,kind)
 serial=serial+1
 local o={name=name,address=serial,alive=true,kind=kind,world=WORLD,owner=PC}
 function o:IsValid()return self.alive end
 function o:GetAddress()return self.address end
 function o:GetClass()return self.kind end
 function o:GetFName()return {ToString=function()return self.name:match('([^./]+)$')end}end
 function o:GetFullName()return 'Object '..self.name end
 function o:IsA(wanted)
  local c=self.kind
  while c do if c==wanted then return true end;c=c.parent end
  return false
 end
 function o:GetWorld()return self.world end
 function o:GetOwningPlayer()return self.owner end
 function o:GetOwningPlayerController()return self.owner end
 function o:GetOuter()return self.outer end
 function o:GetNetOwnerPMPlayerState()return self.netOwner end
 function o:GetVisibility()return 4 end
 function o:IsInViewport()return false end
 OBJECTS[name]=o;return o
end
function klass(name,parent)local c=object(name);c.parent=parent;return c end
USER=klass('/Script/UMG.UserWidget')
PANEL=klass('/Script/UMG.PanelWidget')
CANVAS=klass('/Script/UMG.CanvasPanel',PANEL)
OVERLAY=klass('/Script/UMG.Overlay',PANEL)
TEXT=klass('/Script/UMG.TextBlock')
MENU_CLASS=klass('/Game/Prometheus/UI/InGame/WBP_InGameMenu_PC.WBP_InGameMenu_PC_C',USER)
BUTTON_CLASS=klass('/Game/Prometheus/UI/InGame/WBP_AbilityButton_PC_New.WBP_AbilityButton_PC_New_C',USER)
LEGACY_CLASS=klass('/Game/Prometheus/UI/InGame/WBP_AbilityButton_PC.WBP_AbilityButton_PC_C',USER)
PICKER_CLASS=klass('/Game/Mods/OSPlusPracticeUI/WBP_PracticePicker.WBP_PracticePicker_C',USER)
NESTED_CLASS=klass('/Game/Native/WBP_NestedHud.WBP_NestedHud_C',USER)
HUD_CLASS=klass('/Script/OdyUI.OdyHUD')
ROUTER_CLASS=klass('/Script/OdyUI.OdyUIRouter',USER)
WORLD=object('CurrentWorld');PC=object('CurrentController');PS=object('CurrentPlayerState');PC.PlayerState=PS
function array(values)
 values=values or{}
 function values:GetArrayNum()return #self end
 return values
end
function panel(name,children,kind)
 local w=object(name,kind or OVERLAY);w.children=children or{}
 function w:GetChildrenCount()return self.reportedCount or #self.children end
 function w:GetChildAt(index)COUNTS.child=COUNTS.child+1;return self.children[index+1]end
 return w
end
function user(name,kind,root)
 local w=object(name,kind or NESTED_CLASS)
 local tree=object(name..'.WidgetTree');tree.outer=w;w.WidgetTree=tree
 if root then tree.RootWidget=root;root.outer=tree end
 return w
end
function button(name)
 local w=user(name,BUTTON_CLASS,panel(name..'.Content',{object(name..'.Icon',TEXT)}))
 ALL_BUTTONS[#ALL_BUTTONS+1]=w;return w
end
function hud(name,buttons)
 local root=panel(name..'.Root',buttons or{},CANVAS)
 local w=user(name,MENU_CLASS,root);ALL_HUDS[#ALL_HUDS+1]=w;return w,root
end
OLD_BUTTONS={};for i=1,5 do OLD_BUTTONS[i]=button('OldButton'..i)end
OLD_MENU,OLD_ROOT=hud('RetiredMenu',OLD_BUTTONS)
CURRENT_BUTTONS={};for i=1,5 do CURRENT_BUTTONS[i]=button('CurrentButton'..i)end
MENU,ROOT_PANEL=hud('CurrentMenu',CURRENT_BUTTONS)
NATIVE_HUD=object('CurrentActorHUD',HUD_CLASS)
ROUTER=object('CurrentRouter',ROUTER_CLASS);ROUTER.MenuStack={Stack=array({{Menu=MENU}})}
ROUTER.MenuPool={old=OLD_MENU};NATIVE_HUD.router=ROUTER;PC.hud=NATIVE_HUD
function PC:GetHUD()return self.hud end
function NATIVE_HUD:GetUIRouter()return self.router end
function StaticFindObject(name)
 if name=='/Script/Engine.KismetSystemLibrary:IsValid'then return function(_,o)return o and o.alive end end
 return OBJECTS[name]
end
function FindAllOf(kind)
 COUNTS.scan=COUNTS.scan+1
 if kind=='WBP_InGameMenu_PC_C'then return ALL_HUDS end
 if kind=='WBP_AbilityButton_PC_New_C'then return ALL_BUTTONS end
 error('Unexpected global fixture scan '..tostring(kind))
end
package.loaded.UEHelpers={GetKismetSystemLibrary=function()return {}end}
package.loaded.practice_catalog={}
M=assert(load(SOURCE,'practice_ui.lua','t'))()
assert(type(M.nativeHud)=='function','Actual production nativeHud is absent')
function resolve()return M.nativeHud(WORLD,PC,PS)end
function selected(expected)
 local menu,buttons,reason=resolve()
 assert(menu==MENU and reason=='ready',tostring(reason))
 assert(#buttons==#expected,#buttons)
 local want={};for _,b in ipairs(expected)do want[b]=true end
 for _,b in ipairs(buttons)do assert(want[b],'Unexpected stale ability widget');want[b]=nil end
 assert(next(want)==nil);return menu,buttons
end
function pending(reason)
 local menu,buttons,actual=resolve()
 assert(menu==nil and #buttons==0 and actual==reason,tostring(actual))
end
function reject(fragment)
 local ok,err=pcall(resolve)
 assert(not ok and tostring(err):find(fragment,1,true),tostring(err))
end
'''

CASES = {
    'exact custom picker is skipped before accessing its widget tree': '''
      local picker=user('OurPicker',PICKER_CLASS)
      picker.WidgetTree=nil
      setmetatable(picker,{__index=function(_,key)assert(key~='WidgetTree','custom tree was read')end})
      ROOT_PANEL.children={CURRENT_BUTTONS[1],picker,CURRENT_BUTTONS[2],CURRENT_BUTTONS[3],CURRENT_BUTTONS[4],CURRENT_BUTTONS[5]}
      selected(CURRENT_BUTTONS);assert(COUNTS.scan==0)
    ''',
    'unrelated widget sharing the picker basename is still traversed and validated': '''
      local foreign=klass('/Game/Native/WBP_PracticePicker.WBP_PracticePicker_C',USER)
      local nested=user('Namesake',foreign,panel('NamesakeRoot',{CURRENT_BUTTONS[1]}))
      ROOT_PANEL.children={nested};selected({CURRENT_BUTTONS[1]})
      nested.WidgetTree.outer=MENU;reject('Nested native HUD widget tree has a different owner')
    ''',
    'native and legacy ability lists preserve their depth first order': '''
      local a=user('LegacyA',LEGACY_CLASS,panel('LegacyAContent'))
      local b=user('LegacyB',LEGACY_CLASS,panel('LegacyBContent'))
      ROOT_PANEL.children={CURRENT_BUTTONS[1],panel('Middle',{a,CURRENT_BUTTONS[2],b}),CURRENT_BUTTONS[3]}
      local menu,buttons,reason,legacy=resolve()
      assert(menu==MENU and reason=='ready'and #buttons==3 and #legacy==2)
      assert(buttons[1]==CURRENT_BUTTONS[1] and buttons[2]==CURRENT_BUTTONS[2] and buttons[3]==CURRENT_BUTTONS[3])
      assert(legacy[1]==a and legacy[2]==b)
      b.owner=object('ForeignLegacyOwner');reject('legacy ability widget has a different owner')
    ''',
    'deep native hierarchy does not grow reflected-call Lua stack with tree depth': '''
      local deepest=object('DeepLeaf',TEXT)
      local maxDepth=0
      function deepest:GetClass()
       local level=1;while debug.getinfo(level,'f')do level=level+1 end
       maxDepth=level;return self.kind
      end
      local nested=deepest
      for i=1,1500 do nested=panel('Depth'..i,{nested})end
      ROOT_PANEL.children={CURRENT_BUTTONS[1],nested};selected({CURRENT_BUTTONS[1]})
      assert(maxDepth<40,'reflected call stack grew with widget depth: '..maxDepth)
    ''',
    'current router selects five descendants while ten globally owned buttons and retired menu remain valid': '''
      assert(#ALL_BUTTONS==10 and #ALL_HUDS==2)
      selected(CURRENT_BUTTONS);assert(COUNTS.scan==0)
      ALL_HUDS={MENU,OLD_MENU};ALL_BUTTONS={}
      selected(CURRENT_BUTTONS);assert(COUNTS.scan==0 and OLD_MENU.alive)
    ''',
    'root and descendants may be embedded with viewport false and unset independent net owner': '''
      assert(MENU:IsInViewport()==false and MENU:GetVisibility()==4 and MENU:GetNetOwnerPMPlayerState()==nil)
      selected(CURRENT_BUTTONS)
    ''',
    'static panel descendants and dynamic nested UserWidget roots are both traversed': '''
      local dynamic=button('DynamicButton')
      local nested=user('NestedNativeHUD',NESTED_CLASS,panel('NestedRoot',{CURRENT_BUTTONS[3],dynamic}))
      ROOT_PANEL.children={panel('StaticRow',{CURRENT_BUTTONS[1],CURRENT_BUTTONS[2]}),nested,
       panel('LastRow',{CURRENT_BUTTONS[4],CURRENT_BUTTONS[5]})}
      selected({CURRENT_BUTTONS[1],CURRENT_BUTTONS[2],CURRENT_BUTTONS[3],CURRENT_BUTTONS[4],CURRENT_BUTTONS[5],dynamic})
      assert(COUNTS.scan==0)
    ''',
    'same current-world old router is ignored when current actor HUD points to replacement router': '''
      local stale=object('RetiredRouter',ROUTER_CLASS);stale.MenuStack={Stack=array({{Menu=OLD_MENU}})}
      local oldHud=object('RetiredActorHUD',HUD_CLASS);oldHud.router=stale
      function oldHud:GetUIRouter()return self.router end
      selected(CURRENT_BUTTONS)
      PC.hud=oldHud
      local menu,buttons,reason=resolve();assert(menu==OLD_MENU and #buttons==5 and reason=='ready')
      PC.hud=NATIVE_HUD;selected(CURRENT_BUTTONS)
    ''',
    'duplicate eligible menus in current router defer instead of guessing by order or address': '''
      ROUTER.MenuStack.Stack=array({{Menu=MENU},{Menu=OLD_MENU}});pending('hud_ambiguous')
      ROUTER.MenuStack.Stack=array({{Menu=OLD_MENU},{Menu=MENU}});pending('hud_ambiguous')
      ROUTER.MenuStack.Stack=array({{Menu=MENU},{Menu=MENU}});pending('hud_ambiguous')
      ROUTER.MenuStack.Stack=array({{Menu=MENU}});selected(CURRENT_BUTTONS)
    ''',
    'absent native HUD router and current stack are bounded pending states': '''
      PC.hud=nil;pending('native_hud_absent');PC.hud=NATIVE_HUD
      NATIVE_HUD.router=nil;pending('native_router_absent');NATIVE_HUD.router=ROUTER
      ROUTER.MenuStack.Stack=array();pending('owned_hud_absent')
      ROUTER.MenuStack.Stack=array({{Menu=MENU}});selected(CURRENT_BUTTONS)
    ''',
    'actor HUD requires current world local-controller ownership and native class': '''
      NATIVE_HUD.world=object('OldWorld');pending('native_hud_owner_differs');NATIVE_HUD.world=WORLD
      NATIVE_HUD.owner=object('OtherController');pending('native_hud_owner_differs');NATIVE_HUD.owner=PC
      NATIVE_HUD.kind=TEXT;pending('native_hud_owner_differs');NATIVE_HUD.kind=HUD_CLASS
      ROUTER.kind=TEXT;pending('native_router_class_differs')
    ''',
    'foreign menu on the active stack is excluded and player-state drift blocks current menu': '''
      OLD_MENU.owner=object('OtherController')
      ROUTER.MenuStack.Stack=array({{Menu=OLD_MENU},{Menu=MENU}});selected(CURRENT_BUTTONS)
      PC.PlayerState=object('OtherPlayerState');pending('hud_controller_ps_differs')
    ''',
    'foreign-owned ability descendants fail even if current menu itself is valid': '''
      CURRENT_BUTTONS[2].owner=object('OtherController');reject('ability widget has a different owner')
      CURRENT_BUTTONS[2].owner=PC;CURRENT_BUTTONS[2].world=object('OtherWorld')
      reject('ability widget has a different owner')
    ''',
    'invalid top widget tree root outer or root type defers without traversing stale children': '''
      local tree=MENU.WidgetTree;MENU.WidgetTree=nil;pending('hud_tree_absent');MENU.WidgetTree=tree
      tree.RootWidget=nil;pending('hud_root_absent');tree.RootWidget=ROOT_PANEL
      tree.outer=OLD_MENU;pending('hud_outer_differs');tree.outer=MENU
      ROOT_PANEL.outer=OLD_MENU.WidgetTree;pending('hud_outer_differs');ROOT_PANEL.outer=tree
      ROOT_PANEL.kind=OVERLAY;pending('hud_root_not_canvas');assert(COUNTS.child==0)
    ''',
    'nested UserWidget tree ownership is verified before following its children': '''
      local nested=user('NestedNativeHUD',NESTED_CLASS,panel('NestedRoot',{CURRENT_BUTTONS[1]}))
      ROOT_PANEL.children={nested};nested.WidgetTree.outer=MENU
      reject('Nested native HUD widget tree has a different owner')
      nested.WidgetTree.outer=nested;nested.WidgetTree.RootWidget.outer=MENU.WidgetTree
      reject('Nested native HUD widget tree has a different owner')
    ''',
    'empty current hierarchy waits even when every old global button still exists': '''
      ROOT_PANEL.children={};local menu,buttons,reason=resolve()
      assert(menu==MENU and #buttons==0 and reason=='native_abilities_pending'and #ALL_BUTTONS==10)
      ROOT_PANEL.children={object('Decoration',TEXT),user('UnconstructedNested',NESTED_CLASS)}
      menu,buttons,reason=resolve();assert(menu==MENU and #buttons==0 and reason=='native_abilities_pending')
    ''',
    'duplicate child or cycle is rejected deterministically before unbounded recursion': '''
      ROOT_PANEL.children={CURRENT_BUTTONS[1],CURRENT_BUTTONS[1]};reject('repeated node')
      ROOT_PANEL.children={ROOT_PANEL};reject('repeated node')
      assert(COUNTS.child<20)
    ''',
    'invalid child between observed count and retrieval is rejected without stale wrapper calls': '''
      ROOT_PANEL.reportedCount=1;ROOT_PANEL.children={};reject('contains an unavailable widget')
      ROOT_PANEL.children={CURRENT_BUTTONS[1]};CURRENT_BUTTONS[1].alive=false
      reject('contains an unavailable widget')
    ''',
    'panel and menu counts have explicit bounds before child traversal': '''
      ROOT_PANEL.reportedCount=513;reject('panel is unbounded');assert(COUNTS.child==0)
      ROOT_PANEL.reportedCount=-1;reject('panel is unbounded');assert(COUNTS.child==0)
      ROOT_PANEL.reportedCount=nil;ROUTER.MenuStack.Stack={GetArrayNum=function()return 65 end}
      reject('menu stack is unbounded');assert(COUNTS.child==0)
    ''',
    'large but locally bounded hierarchy hits global node bound and stops': '''
      ROOT_PANEL.children={}
      for row=1,9 do
       local children={};for i=1,500 do children[i]=object('Node'..row..'_'..i,TEXT)end
       ROOT_PANEL.children[row]=panel('Row'..row,children)
      end
      reject('hierarchy is unbounded');assert(COUNTS.child==4096)
    ''',
    'resolver is read-only and observes newly appended dynamic button on next call': '''
      selected(CURRENT_BUTTONS)
      local newcomer=button('LateButton');ROOT_PANEL.children[#ROOT_PANEL.children+1]=newcomer
      selected(CURRENT_BUTTONS)
      assert(MENU.alive and OLD_MENU.alive and NATIVE_HUD.router==ROUTER and COUNTS.scan==0)
    ''',
}

results=[]
for name, body in CASES.items():
    lua=LuaRuntime(unpack_returned_tuples=True)
    lua.globals().SOURCE=SOURCE
    try:
        lua.execute(SETUP)
        lua.execute(body)
    except Exception as exc:
        results.append({'case':name,'passed':False,'error':str(exc)})
    else:
        results.append({'case':name,'passed':True})
result={'source_sha256':hashlib.sha256(SOURCE.encode()).hexdigest(),
        'scope':'Actual production resolver; reflected UObject/panel behavior modeled, not native rendering or ABI',
        'passed':sum(r['passed'] for r in results),'total':len(results),'cases':results}
output = ROOT / '.codex-work/practice-iteration-20260913/native_hud_fixtures.results.json'
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed']==result['total'] else 1)
