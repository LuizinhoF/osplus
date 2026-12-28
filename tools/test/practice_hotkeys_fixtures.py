"""Actual Practice hotkey module: scope, persistence and input routing fixtures."""
from pathlib import Path
import hashlib
import json
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
SOURCE = ROOT / 'mod/OSPlus/scripts/practice_hotkeys.lua'

SETUP = r'''
objects={};hooks={};events={};requests={};logs={};scans=0;spawns=0;writes=0;widgetCreates=0;blocked=false;held={};nativeKeys={};readRaw=nil
engineCalls=0
function engineCall()assert(not engineForbidden,'engine work on Lua loader thread');engineCalls=engineCalls+1 end
INPUT='/Game/Mods/OSPlusPracticeUI/Input/BP_PracticeHotkeyInput.BP_PracticeHotkeyInput_C'
SETTINGS='/Game/Mods/OSPlusPracticeUI/Input/WBP_PracticeHotkeySettings.WBP_PracticeHotkeySettings_C'
NATIVE='/Game/Prometheus/UI/OutOfGame/HomeHub/Settings/WBP_Settings_PCKeyboard.WBP_Settings_PCKeyboard_C'
NATIVE_ROW='/Game/Prometheus/UI/OutOfGame/HomeHub/Settings/WBP_KeyBindingRow.WBP_KeyBindingRow_C'
NATIVE_ENTRY='/Game/Prometheus/UI/OutOfGame/HomeHub/Settings/WBP_KeyBindingEntry.WBP_KeyBindingEntry_C'
function obj(p)
 p=p or {};p.valid=true;p.address=p.address or tostring(p);p.path=p.path or p.address;objects[p.path]=p
 function p:IsValid()return self.valid end
 function p:GetAddress()return self.address end
 function p:GetFullName()return 'Object '..self.path end
 function p:GetClass()return objects[self.class]end
 function p:IsAnyClass()return self.path==INPUT or self.path==SETTINGS or self.path==NATIVE end
 function p:GetWorld()return self.world end
 function p:GetOwner()return self.owner end
 function p:GetOuter()return self.outer end
 function p:GetOwningPlayer()return self.owner end
 function p:GetParent()return self.parent end
 function p:RemoveFromParent()
  if self.parent and self.parent.children then
   for i,child in ipairs(self.parent.children)do if child==self then table.remove(self.parent.children,i);break end end
  end
  if self.parent then self.removals=(self.removals or 0)+1 end
  if self.parent and self.class==SETTINGS and not retainSectionSlate then
   for i=1,14 do if self['Key'..i]then self['Key'..i].selecting=false end end
  end
  self.parent=nil
 end
 function p:IsActorBeingDestroyed()return self.destroying==true end
 return p
end
obj{path=INPUT};obj{path=SETTINGS};obj{path=NATIVE}
for _,class in ipairs({NATIVE_ROW,NATIVE_ENTRY,'/Script/UMG.VerticalBox','/Script/UMG.TextBlock','/Script/UMG.Button','/Script/UMG.InputKeySelector'})do obj{path=class}end
world=obj();mapping=obj();pc=obj{world=world,CurrentGameMappingContext=mapping}
function pc:IsLocalController()return not self.remote end
function pc:IsInputKeyDown(k)return held[k.KeyName]==true end
function array(values)
 local a=values or {};function a:GetArrayNum()return #self end
 return setmetatable(a,{__newindex=function(t,k,v)if not dropReferenceWrite then rawset(t,k,v)end end})
end
gi=obj{world=world,ReferencedObjects=array(),GetTextLanguage=function()return language or 'en'end}
viewport=obj{world=world,GameInstance=gi}
function panelBox()
 local b=obj{class='/Script/UMG.VerticalBox',children={},adds=0}
 function b:AddChild(w)
  self.adds=self.adds+1
  if failAppend then return nil end
  w:RemoveFromParent();w.parent=self;self.children[#self.children+1]=w
  return obj{parent=self,content=w}
 end
 function b:GetChildrenCount()return #self.children end
 function b:GetChildAt(index)return self.children[index+1]end
 return b
end
box=panelBox()
panel=obj{class=NATIVE,world=world,owner=pc,KeybindingVerticalBox=box,CurrentMappingContext=mapping}
panel.WidgetTree=obj{outer=panel};box.outer=panel.WidgetTree
function nativeRows(target)
 target=target or panel
 if not target.WidgetTree then target.WidgetTree=obj{outer=target}end
 target.KeybindingVerticalBox.outer=target.WidgetTree
 for _,row in ipairs(target.KeyBindingEntries or {})do row:RemoveFromParent()end
 target.KeyBindingEntries=array()
 for _,name in ipairs({'Move','Strike','Primary','Secondary','Special'})do
  local row=obj{name=name,native=true,class=NATIVE_ROW,world=target.world,owner=target.owner};row.WidgetTree=obj{outer=row}
  row.ActionText=obj{class='/Script/UMG.TextBlock',outer=row.WidgetTree,Font='native label font',ColorAndOpacity='native label color'}
  local entry=obj{class=NATIVE_ENTRY,outer=row.WidgetTree,world=target.world,owner=target.owner};row.ActionBinding0=entry;entry.WidgetTree=obj{outer=entry}
  entry.BindingText=obj{class='/Script/UMG.TextBlock',outer=entry.WidgetTree,Font='native key font',ColorAndOpacity='native key color'}
  entry.BindButton=obj{class='/Script/UMG.Button',outer=entry.WidgetTree,WidgetStyle='native binding button'}
  entry.ClearButton=obj{class='/Script/UMG.Button',outer=entry.WidgetTree,WidgetStyle='native clear button'}
  target.KeybindingVerticalBox:AddChild(row);target.KeyBindingEntries[#target.KeyBindingEntries+1]=row
 end
end
function rebuild(target)
 target=target or panel;nativeRows(target)
 if hooks[NATIVE..':InitializeKeyBindings']then hooks[NATIVE..':InitializeKeyBindings'](target)end
end
nativeRows()
local gameplay={}
function gameplay:GetPlayerController(w,index)return w==world and pc or nil end
function gameplay:IsGamePaused(w)assert(w==world);return paused==true end
function gameplay:BeginDeferredActorSpawnFromClass(w,cls,transform,collision,owner)
 spawns=spawns+1;actor=obj{path='Actor'..spawns,class=INPUT,world=w,owner=owner,bReplicates=false,Epoch=0,Active=false}
 function actor:OSPlus_SetKeys(...)self.keys={...};self.keyWrites=(self.keyWrites or 0)+1 end
 function actor:OSPlus_Configure(controller,epoch)
  if failConfigure then return end
  if not self.Active and self.Epoch==0 and controller==self.owner and controller:IsLocalController()then self.Epoch=epoch;self.Active=true end
  if onConfigure then onConfigure()end
 end
 function actor:OSPlus_Stop()if failStop then error('failed stop')end;self.Active=false;self.destroying=true;self.valid=false end
 return actor
end
function gameplay:FinishSpawningActor(a,t)if onFinish then onFinish()end;return a end
local widgetLib=obj{path='/Script/UMG.Default__WidgetBlueprintLibrary'}
function widgetLib:Create(w,cls,owner)
 widgetCreates=widgetCreates+1
 widget=obj{class=SETTINGS,world=w,owner=owner}
 widget.WidgetTree=obj{outer=widget}
 for i=1,14 do
  local selector=obj{class='/Script/UMG.InputKeySelector',outer=widget.WidgetTree,selecting=false}
  function selector:GetIsSelectingKey()captureReads=(captureReads or 0)+1;return self.selecting end
  widget['Key'..i]=selector
 end
 function widget:OSPlus_SetBindings(...)self.bindings={...};self.paints=(self.paints or 0)+1 end
 function widget:OSPlus_SetStatus(message,index)self.message=message;self.row=index end
 function widget:OSPlus_SetLanguage(pt)self.pt=pt end
 function widget:OSPlus_SetFont(font)self.font=font end
 function widget:OSPlus_ApplyNativeStyle(label,key,bind,clear)
  assert(not self.parent,'native style must be applied before first Slate attachment')
  self.styleCalls=(self.styleCalls or 0)+1
  if failStyle then return false end
  self.templates={label,key,bind,clear};self.NativeStyleApplied=true;return true
 end
 return widget
end
local inputLib=obj{path='/Script/Engine.Default__KismetInputLibrary'}
function inputLib:Key_IsValid(k)return k.KeyName~='InvalidKey'end
function inputLib:Key_IsKeyboardKey(k)return k.KeyName~='LeftMouseButton'end
function inputLib:Key_IsModifierKey(k)return k.KeyName=='LeftControl'or k.KeyName=='LeftShift'end
function inputLib:GetModifierKeysState()return slateHeld or held end
function inputLib:ModifierKeysState_IsShiftDown(s)return s.LeftShift or s.RightShift end
function inputLib:ModifierKeysState_IsControlDown(s)return s.LeftControl or s.RightControl end
function inputLib:ModifierKeysState_IsAltDown(s)return s.LeftAlt or s.RightAlt end
function inputLib:ModifierKeysState_IsCommandDown(s)return s.LeftCommand or s.RightCommand end
local pm=obj{path='/Script/Prometheus.Default__PMGameplayStatics'}
function pm:IsKeyBoundToAnyActionBP(context,k)if nativeKeys[k.KeyName]then return mapping end end
local kismet=obj{path='/Script/Engine.Default__KismetSystemLibrary'}
objects['/Script/Engine.KismetSystemLibrary:IsValid']=function(lib,candidate)engineCall();assert(lib==kismet);return candidate~=nil and candidate.valid and candidate.nativeValid~=false end
local H={GetKismetSystemLibrary=function()engineCall();return kismet end,GetGameViewportClient=function()engineCall();return viewport end,GetGameplayStatics=function()engineCall();return gameplay end,FindOrAddFName=function(s)engineCall();return s end}
package.preload.UEHelpers=function()return H end
function StaticFindObject(p)engineCall();if p==INPUT and onInputClass then onInputClass()end;if p==SETTINGS and onSettingsClass then onSettingsClass()end;return objects[p]end
function FindAllOf(c)engineCall();scans=scans+1;return {panel}end
function RegisterHook(p,fn,post)engineCall();assert(post==nil,'script hooks only dispatch their first callback on pinned UE4SS');hooks[p]=fn;return 1,1 end
function RegisterCustomEvent(p,fn)
 if p=='OSPlus_BindingCapture'then
  events[p]=function(self,index,selecting)
   if self and self['Key'..tostring(index)]then self['Key'..tostring(index)].selecting=selecting end
   fn(self,index,selecting)
  end
 else events[p]=fn end
end
ctx={world=world,pc=pc,token='practice1',revision=1,canEditArena=true}
provider={diagnostics=true,context=function()return ctx end,inputBlocked=function(w,p,menu)assert(w==world and p==pc);lastMenu=menu;if onBlocked then onBlocked()end;return blocked end,
 request=function(kind,c)requests[#requests+1]=kind;if reenter then events.OSPlus_HotkeyPressed(actor,{KeyName='F10'},actor.Epoch)end end,
 log=function(msg)logs[#logs+1]=msg end,readConfig=function()return readRaw end,
 writeConfig=function(raw)writes=writes+1;if failSave then return false,'disk full'end;savedRaw=raw;return true end}
function init()M.init(provider);M.prepare()end
function start()M.start(ctx)end
function press(name,which,epoch)events.OSPlus_HotkeyPressed(which or actor,{KeyName=name},epoch or actor.Epoch)end
function set(index,name,mod)
 events.OSPlus_BindingRequested(widget,index,{Key={KeyName=name==''and'None'or name},bShift=(mod&1)~=0,bCtrl=(mod&2)~=0,bAlt=(mod&4)~=0,bCmd=(mod&8)~=0})
end
'''

CASES = {
    'default controls toggle is available to both players during play and cannot start a trial': '''
      init();start()
      local version,label=M.playAccess(nil,1,world,pc)
      assert(version and label=='F8' and widget.bindings[14].Key.KeyName=='F8' and actor.keys[14].KeyName=='F8')
      assert(select(2,M.playAccess(version,1,world,pc))==nil)
      press('F8');ctx.canEditArena=false;press('F8')
      assert(table.concat(requests,',')=='open_controls,open_controls' and lastMenu=='open_controls' and writes==0)
      assert(M.playAccess(nil,2,world,pc)==nil and M.playAccess(nil,1,obj(),pc)==nil)
      M.stop();assert(M.playAccess(nil,1,world,pc)==nil)
    ''',
    'legacy F8 owner keeps their action and F9 opens controls without rewriting the profile': r'''
      readRaw='OSPlusPracticeHotkeys=2\nreset_cooldowns=0:F8\nfill_energy=0:\nrespawn_core=0:\nswitch_team=2:F10\n'
      init();start();assert(actor.keys[14].KeyName=='F9' and writes==0)
      press('F8');press('F9');assert(table.concat(requests,',')=='reset_cooldowns,open_controls')
      assert(select(2,M.playAccess(nil,1,world,pc))=='F9')
      set(14,'K',3);assert(savedRaw:find('open_controls=3:K',1,true))
      assert(select(2,M.playAccess(nil,1,world,pc))=='Ctrl+Shift+K')
      press('F9');held={LeftControl=true,LeftShift=true};press('K');assert(#requests==3 and requests[3]=='open_controls')
    ''',
    'native F8 conflict chooses F9 and a new conflict cannot activate either key': '''
      nativeKeys.F8=true;init();start();press('F8');press('F9')
      assert(#requests==1 and requests[1]=='open_controls' and widget.bindings[14].Key.KeyName=='F9')
      nativeKeys.F9=true;press('F9');assert(#requests==1 and select(2,M.playAccess(nil,1,world,pc))=='')
    ''',
    'both defaults in use leaves controls assignable while unpaused without a hidden shortcut': '''
      nativeKeys.F8=true;nativeKeys.F9=true;init();start();press('F8');press('F9')
      assert(#requests==0 and select(2,M.playAccess(nil,1,world,pc))=='' and writes==0)
      set(14,'K',0);press('K');assert(requests[1]=='open_controls')
      set(14,'',0);press('K');assert(#requests==1 and savedRaw:find('open_controls=0:',1,true))
    ''',
    'an explicitly cleared HUD shortcut remains cleared on restart': r'''
      readRaw='OSPlusPracticeHotkeys=2\nreset_cooldowns=0:\nfill_energy=0:\nrespawn_core=0:\nswitch_team=2:F10\nopen_controls=0:\n'
      init();start();press('F8');press('F9')
      assert(#requests==0 and actor.keys[14].KeyName=='None' and writes==0)
    ''',
    'commands notify an armed HUD to close while captured and conflicting keys never change it': '''
      init();start();set(1,'K',0)
      local version,_,before=M.playAccess(nil,1,world,pc)
      press('F8');assert(select(3,M.playAccess(version,1,world,pc))==before)
      blocked=true;press('K');blocked=false;events.OSPlus_BindingCapture(widget,14,true);press('F8')
      events.OSPlus_BindingCapture(widget,14,false);assert(#requests==1)
      press('K');assert(select(3,M.playAccess(version,1,world,pc))==1 and requests[2]=='reset_cooldowns')
    ''',
    'trial panel restores the existing Start and Retry chords and invalidates on rebind': r'''
      init();start();set(5,'F5',2);set(7,'Period',0)
      local v,a,b=M.trialKeys(nil)
      assert(v and a.bCtrl and not a.bShift and a.Key.KeyName=='F5' and b.Key.KeyName=='Period')
      assert(M.trialKeys(v)==nil)
      set(7,'K',15)
      local changed,x,y=M.trialKeys(v)
      assert(changed and changed~=v and x.bCtrl and y.Key.KeyName=='K' and y.bCtrl and y.bShift and y.bCmd and y.bAlt)
      set(5,'',0);local cleared,c=M.trialKeys(changed);assert(cleared and c.Key.KeyName=='None')
    ''',
    'trial panel excludes newly native keys and unowned or stale contexts': r'''
      init();assert(M.trialKeys(nil)==nil);start();set(5,'F5',2);set(7,'K',2)
      nativeKeys.F5=true;local v,a,b=M.trialKeys(nil)
      assert(v and a.Key.KeyName=='None' and b.Key.KeyName=='K')
      ctx.canEditArena=false;assert(M.trialKeys(nil)==nil)
      ctx.canEditArena=true;ctx.revision=2;assert(M.trialKeys(nil)==nil)
    ''',
    **{f'{name} opens directly while playing or paused':f'''
      init();start();local slot={n};set(slot,'K',3)
      assert(M.status().bindings.{name}.key=='K' and widget.row==slot and widget.bindings[slot].bCtrl and actor.keys[slot].KeyName=='K')
      held.LeftControl=true;press('K');assert(#requests==0)
      held.LeftShift=true;press('K');paused=true;press('K')
      assert(#requests==2 and requests[1]=='{name}' and requests[2]=='{name}' and lastMenu=='{name}')
      assert(savedRaw:find('{name}=3:K',1,true))
      set(slot,'',0);press('K');assert(#requests==2 and widget.row==slot and widget.message:find('cleared'))
      ''' for n,name in enumerate(('open_strikers','open_awakenings','open_maps','open_bot_studio','open_players','open_train'),8)},
    'native controls and typing block every new menu shortcut': '''
      init();start();blocked=true;for i=8,13 do set(i,'K',0);press('K');set(i,'',0)end
      assert(#requests==0 and M.status().rejected==6)
    ''',
    'menu bindings are unbound on an existing seven-action profile without rewriting it': r'''
      readRaw='OSPlusPracticeHotkeys=2\nreset_cooldowns=3:K\nfill_energy=0:\nrespawn_core=0:\nswitch_team=2:F10\nrun_bot_rule=1:F11\nstop_bot_rules=1:F12\nretry_setup=6:F9\n'
      init();start();assert(writes==0 and #widget.bindings==14 and #actor.keys==14)
      for i=8,13 do assert(actor.keys[i].KeyName=='None' and widget.bindings[i].Key.KeyName=='None')end
      set(13,'F8',1);assert(savedRaw:find('retry_setup=6:F9',1,true) and savedRaw:find('open_train=1:F8',1,true))
    ''',
    'full profile restores all six menu chord masks without changing gameplay': r'''
      readRaw='OSPlusPracticeHotkeys=2\nreset_cooldowns=0:\nfill_energy=0:\nrespawn_core=0:\nswitch_team=2:F10\nrun_bot_rule=0:\nstop_bot_rules=0:\nretry_setup=0:\nopen_strikers=0:P\nopen_awakenings=1:P\nopen_maps=2:P\nopen_bot_studio=3:P\nopen_players=4:P\nopen_train=5:P\n'
      init();start();assert(writes==0)
      for mask=0,5 do held={LeftShift=(mask&1)~=0,LeftControl=(mask&2)~=0,LeftAlt=(mask&4)~=0};press('P')end
      assert(table.concat(requests,',')=='open_strikers,open_awakenings,open_maps,open_bot_studio,open_players,open_train')
      held={LeftControl=true};press('F10');assert(requests[7]=='switch_team' and lastMenu==nil)
    ''',
    'guest can navigate their own menus but never send host training or studio commands': '''
      init();start();ctx.canEditArena=false
      for i=8,13 do set(i,'P',0);press('P');set(i,'',0)end
      assert(table.concat(requests,',')=='open_strikers,open_awakenings,open_players')
      assert(M.status().rejected==3)
    ''',
    'changing owner inside input guard revokes a Studio request': '''
      init();start();set(11,'P',0);onBlocked=function()ctx.canEditArena=false end;press('P')
      assert(#requests==0 and M.status().rejected==1)
    ''',
    'menu shortcuts cannot take the fixed restore chord or duplicate a gameplay command': '''
      init();start();set(13,'F11',3);assert(writes==0 and widget.row==13 and widget.message:find('reserved'))
      set(11,'F10',2);assert(writes==0 and widget.row==11 and widget.message:find('already used'))
      set(11,'F11',1);assert(writes==1 and widget.row==11)
    ''',
    'legacy restore conflict cannot dispatch a second command and leaves other chords intact': r'''
      readRaw='OSPlusPracticeHotkeys=2\nreset_cooldowns=3:F11\nfill_energy=0:K\nrespawn_core=0:\nswitch_team=2:F10\n'
      init();start();held.LeftShift=true;held.LeftControl=true;press('F11');held={};press('K')
      assert(#requests==1 and requests[1]=='fill_energy' and writes==0)
    ''',
    'feedback tracks the changed row and clears on the next capture': '''
      init();start();set(9,'K',0);set(13,'K',0)
      assert(widget.row==13 and widget.message:find('already used'))
      events.OSPlus_BindingCapture(widget,8,true);assert(widget.row==0 and widget.message=='')
      events.OSPlus_BindingCapture(widget,8,false);nativeKeys.K=true;press('K');assert(#requests==0)
    ''',
    'last selector suppression survives a pooled row and local capture': '''
      init();start();set(13,'P',0);events.OSPlus_BindingCapture(widget,13,true);retainSectionSlate=true;rebuild()
      assert(M.status().capturing and widget.Key13:GetIsSelectingKey());press('P');assert(#requests==0)
      events.OSPlus_BindingCapture(widget,13,false);press('P');assert(requests[1]=='open_train')
    ''',
    'rejected menu navigation does not count as a dispatch': '''
      init();start();set(11,'K',0);provider.request=function()return false end;press('K')
      assert(M.status().dispatched==0 and M.status().rejected==1 and #logs==0)
    ''',
    'paused setup accepts only the exact Retry chord and resumes ordinary shortcuts afterward': "init();start();set(1,'K',2);set(7,'K',3);paused=true;held.LeftControl=true;press('K');held.LeftShift=true;press('K');assert(#requests==1 and requests[1]=='retry_setup' and M.status().rejected==1);held.LeftShift=nil;paused=false;press('K');assert(#requests==2 and requests[2]=='reset_cooldowns')",
    'paused Retry still rejects guests blocked input capture and stale sessions': "init();start();set(7,'F9',0);paused=true;ctx.canEditArena=false;press('F9');ctx.canEditArena=true;blocked=true;press('F9');blocked=false;events.OSPlus_BindingCapture(widget,7,true);press('F9');events.OSPlus_BindingCapture(widget,7,false);ctx.revision=2;press('F9');assert(#requests==0)",
    'only setup Start and Retry run on a paused field': "init();start();for i=1,7 do set(i,'F'..tostring(i+11),0)end;paused=true;for i=1,6 do press('F'..tostring(i+11))end;assert(#requests==1 and requests[1]=='run_bot_rule' and M.status().rejected==5);press('F18');assert(#requests==2 and requests[2]=='retry_setup')",
    'seventh selector capture blocks runtime and survives retained Slate rebuild': "init();start();set(7,'K',3);events.OSPlus_BindingCapture(widget,7,true);retainSectionSlate=true;rebuild();held.LeftShift=true;held.LeftControl=true;press('K');assert(widget.Key7:GetIsSelectingKey() and M.status().capturing and #requests==0);events.OSPlus_BindingCapture(widget,7,false);press('K');assert(#requests==1 and requests[1]=='retry_setup')",
    'seventh selector capture retires when native Slate is rebuilt': "init();events.OSPlus_BindingCapture(widget,7,true);local before=M.status().captureGeneration;rebuild();assert(not widget.Key7:GetIsSelectingKey() and not M.status().capturing and M.status().captureGeneration==before+1)",
    'retry preserves full chord and conflicts with existing exact shortcut': "init();set(1,'K',3);set(7,'K',3);assert(writes==1 and M.status().bindings.retry_setup.key=='');set(7,'K',15);assert(writes==2 and M.status().bindings.retry_setup.mod==15 and widget.bindings[7].bShift and widget.bindings[7].bCtrl and widget.bindings[7].bAlt and widget.bindings[7].bCmd)",
    'saved seven-action profile restores Retry with exact modifiers': r"readRaw='OSPlusPracticeHotkeys=2\nreset_cooldowns=3:K\nfill_energy=0:\nrespawn_core=0:\nswitch_team=2:F10\nrun_bot_rule=1:F11\nstop_bot_rules=1:F12\nretry_setup=6:F9\n';init();start();held.LeftControl=true;held.LeftAlt=true;press('F9');assert(writes==0 and requests[1]=='retry_setup' and widget.bindings[7].bCtrl and widget.bindings[7].bAlt and not widget.bindings[7].bShift)",
    'Ctrl K persists and dispatches only the complete modifier chord': "init();start();set(1,'K',2);assert(savedRaw:find('reset_cooldowns=2:K',1,true) and widget.bindings[1].bCtrl and not widget.bindings[1].bShift);press('K');held.LeftControl=true;press('K');held.LeftShift=true;press('K');assert(#requests==1 and requests[1]=='reset_cooldowns')",
    'all sixteen modifier masks round trip display and require exact dispatch matches': "init();start();local names={'LeftShift','LeftControl','LeftAlt','LeftCommand'};for mask=0,15 do set(1,'K',mask);local b=widget.bindings[1];assert(b.bShift==((mask&1)~=0) and b.bCtrl==((mask&2)~=0) and b.bAlt==((mask&4)~=0) and b.bCmd==((mask&8)~=0));local before=#requests;for actual=0,15 do held={};for i,name in ipairs(names)do held[name]=(actual&(1<<(i-1)))~=0 end;press('K')end;assert(#requests==before+1 and M.status().bindings.reset_cooldowns.mod==mask)end",
    'right side modifiers and both sides of one modifier use the same mask': "init();start();set(1,'K',6);held.RightControl=true;held.RightAlt=true;press('K');held.LeftControl=true;held.LeftAlt=true;press('K');assert(#requests==2)",
    'distinct full chords sharing one key remain independent': "init();start();set(1,'K',2);set(2,'K',3);held.LeftControl=true;press('K');held.LeftShift=true;press('K');assert(requests[1]=='reset_cooldowns' and requests[2]=='fill_energy');set(3,'K',3);assert(writes==2 and widget.message:find('already used'))",
    'full chords retain reserved key and native base-key conflict rejection': "init();nativeKeys.K=true;set(1,'K',3);set(1,'F6',6);assert(writes==0);nativeKeys.K=nil;set(1,'K',3);assert(writes==1)",
    'native key conflict added later prevents complete chord dispatch': "init();start();set(1,'K',3);held.LeftControl=true;held.LeftShift=true;nativeKeys.K=true;press('K');assert(#requests==0 and M.status().rejected==1)",
    'legacy Alt and Command ordinals migrate without rewriting on read': r"readRaw='OSPlusPracticeHotkeys=1\nreset_cooldowns=3:K\nfill_energy=4:L\nrespawn_core=0:\nswitch_team=2:F10\n';init();assert(writes==0 and M.status().bindings.reset_cooldowns.mod==4 and M.status().bindings.fill_energy.mod==8 and widget.bindings[1].bAlt and not widget.bindings[1].bShift and widget.bindings[2].bCmd);set(3,'F9',3);assert(savedRaw:match('^OSPlusPracticeHotkeys=2\n') and savedRaw:find('reset_cooldowns=4:K',1,true) and savedRaw:find('fill_energy=8:L',1,true))",
    'version two full-chord file restores combinations without ordinal conversion': r"readRaw='OSPlusPracticeHotkeys=2\nreset_cooldowns=3:K\nfill_energy=12:L\nrespawn_core=0:\nswitch_team=2:F10\nrun_bot_rule=15:F11\nstop_bot_rules=0:\n';init();assert(writes==0 and M.status().bindings.reset_cooldowns.mod==3 and M.status().bindings.fill_energy.mod==12 and widget.bindings[1].bShift and widget.bindings[1].bCtrl and not widget.bindings[1].bAlt and widget.bindings[2].bAlt and widget.bindings[2].bCmd and widget.bindings[5].bShift and widget.bindings[5].bCtrl and widget.bindings[5].bAlt and widget.bindings[5].bCmd)",
    'version two out of range mask is preserved without applying malformed bindings': r"readRaw='OSPlusPracticeHotkeys=2\nreset_cooldowns=16:K\nfill_energy=0:\nrespawn_core=0:\nswitch_team=2:F10\n';init();assert(writes==0 and #logs==1 and M.status().bindings.reset_cooldowns.key=='')",
    'unbound chord rejects hidden modifier bits': "init();set(1,'',3);assert(writes==0 and widget.message:find('unsupported'))",
    'full chord save failure preserves existing exact modifier mask': "init();start();set(1,'K',3);failSave=true;set(1,'K',6);held.LeftShift=true;held.LeftControl=true;press('K');assert(#requests==1 and M.status().bindings.reset_cooldowns.mod==3 and widget.bindings[1].bShift and widget.bindings[1].bCtrl and not widget.bindings[1].bAlt)",
    'section copies current native templates before its first attachment': "init();local row=panel.KeyBindingEntries[1];assert(widget.NativeStyleApplied and widget.styleCalls==1 and widget.templates[1]==row.ActionText and widget.templates[2]==row.ActionBinding0.BindingText and widget.templates[3]==row.ActionBinding0.BindButton and widget.templates[4]==row.ActionBinding0.ClearButton and not widget.font);assert(row.ActionText.Font=='native label font' and row.ActionBinding0.BindButton.WidgetStyle=='native binding button')",
    'pooled page without built native rows waits for the completion event': "for _,row in ipairs(panel.KeyBindingEntries)do row:RemoveFromParent()end;panel.KeyBindingEntries=array();init();assert(widget==nil and widgetCreates==0 and M.status().preparation=='ready');rebuild();assert(widget.NativeStyleApplied and #box.children==6 and scans==1)",
    'foreign row templates are skipped in favor of a current owned native row': "panel.KeyBindingEntries[1].owner=obj();init();assert(widget.templates[1]==panel.KeyBindingEntries[2].ActionText)",
    'forged component from another widget tree cannot supply the section style': "for _,row in ipairs(panel.KeyBindingEntries)do row.ActionBinding0.ClearButton.outer=obj()end;init();assert(widgetCreates==0 and #box.children==5);nativeRows();hooks[NATIVE..':InitializeKeyBindings'](panel);assert(widget.NativeStyleApplied and #box.children==6)",
    'wrong template component class cannot cross the typed style boundary': "for _,row in ipairs(panel.KeyBindingEntries)do row.ActionText.class='/Script/UMG.Button'end;init();assert(widgetCreates==0 and #box.children==5)",
    'detached row receipts cannot supply native style': "for _,row in ipairs(panel.KeyBindingEntries)do row:RemoveFromParent()end;init();assert(widgetCreates==0 and #box.children==0)",
    'foreign panel container cannot be used as the attachment destination': "box.outer=obj();init();assert(widgetCreates==0 and #box.children==5)",
    'failed style application leaves native controls intact and permits a later event retry': "failStyle=true;init();assert(widgetCreates==1 and not widget.parent and #box.children==5 and #logs==1);failStyle=false;rebuild();assert(widgetCreates==2 and widget.NativeStyleApplied and #box.children==6)",
    'reusing a styled section does not rebuild or republish its native style': "init();local first=widget;for i=1,20 do rebuild()end;assert(widget==first and widget.styleCalls==1)",
    'startup section appears after every native row without altering native ownership': "init();assert(#box.children==6 and box.children[6]==widget and widgetCreates==1);for i,row in ipairs(panel.KeyBindingEntries)do assert(box.children[i]==row and row.parent==box and not row.removals)end;assert(#panel.KeyBindingEntries==5)",
    'pooled native rebuild moves only the owned section after the rebuilt rows': "init();local first=widget;nativeRows();assert(box.children[1]==first);local rows=panel.KeyBindingEntries;hooks[NATIVE..':InitializeKeyBindings'](panel);assert(widget==first and box.children[6]==first and first.removals==1 and widgetCreates==1 and scans==1);for i,row in ipairs(rows)do assert(box.children[i]==row and row.parent==box and not row.removals)end",
    'pooled controls and input actor refresh only their changed bindings': '''
        init();assert(widget.paints==1);start();assert(actor.keyWrites==1 and widget.paints==1)
        for i=1,20 do rebuild()end
        assert(actor.keyWrites==1 and widget.paints==1 and M.status().attachments==21)
        assert(M.status().maxAttachMs>=M.status().firstAttachMs)
        set(1,'K',2);assert(widget.paints==2 and actor.keyWrites==2)
        rebuild();assert(widget.message=='' and widget.paints==2 and actor.keyWrites==2)
        set(1,'F6',0);assert(widget.paints==3 and actor.keyWrites==2)
        assert(widget.bindings[1].Key.KeyName=='K' and widget.bindings[1].bCtrl)
        M.stop();start();assert(actor.keyWrites==1 and actor.keys[1].KeyName=='K' and widget.paints==3)
    ''',
    'twenty native rebuilds preserve one section and all native row order': "init();local first=widget;for n=1,20 do rebuild();assert(widget==first and #box.children==6 and box.children[6]==first and #panel.KeyBindingEntries==5);for i,row in ipairs(panel.KeyBindingEntries)do assert(box.children[i]==row and not row.removals)end end;assert(first.removals==20 and widgetCreates==1 and scans==1)",
    'already last section is not detached and capture needs no additional native readback': "init();events.OSPlus_BindingCapture(widget,2,true);local generation=M.status().captureGeneration;local adds=box.adds;local reads=captureReads;for i=1,20 do M.attach(panel)end;assert(box.adds==adds and not widget.removals and M.status().capturing and M.status().captureGeneration==generation and captureReads==reads)",
    'rebuild retires capture whose Slate selector was recreated by reparenting': "init();events.OSPlus_BindingCapture(widget,2,true);local generation=M.status().captureGeneration;rebuild();assert(not M.status().capturing and M.status().captureGeneration==generation+1 and box.children[6]==widget)",
    'rebuild preserves capture when UserWidget Slate survives reparenting': "init();start();events.OSPlus_BindingCapture(widget,2,true);local generation=M.status().captureGeneration;local reads=captureReads;retainSectionSlate=true;rebuild();assert(M.status().capturing and M.status().captureGeneration==generation and widget.Key2:GetIsSelectingKey() and captureReads==reads+#widget.bindings+1);held.LeftControl=true;press('F10');assert(#requests==0);events.OSPlus_BindingCapture(widget,2,false);press('F10');assert(#requests==1)",
    'failed append does not clear a still live native capture': "init();events.OSPlus_BindingCapture(widget,2,true);local generation=M.status().captureGeneration;nativeRows();failAppend=true;hooks[NATIVE..':InitializeKeyBindings'](panel);assert(M.status().capturing and M.status().captureGeneration==generation and widget.Key2:GetIsSelectingKey() and #logs==1)",
    'detached owned section is reused after native container replacement': "init();local first=widget;first:RemoveFromParent();panel.KeybindingVerticalBox=panelBox();nativeRows();M.attach(panel);assert(widget==first and widgetCreates==1 and #panel.KeybindingVerticalBox.children==6 and panel.KeybindingVerticalBox.children[6]==first)",
    'foreign panel rebuild cannot move or replace the current local section': "init();local first=widget;local other=obj{class=NATIVE,world=world,owner=obj(),KeybindingVerticalBox=panelBox()};rebuild(other);assert(widget==first and box.children[6]==first and not first.removals and widgetCreates==1 and #other.KeybindingVerticalBox.children==5)",
    'failed owned append reports failure without removing native children': "init();nativeRows();local rows=panel.KeyBindingEntries;failAppend=true;hooks[NATIVE..':InitializeKeyBindings'](panel);assert(#logs==1 and box.children[1]==widget and #box.children==6);for i,row in ipairs(rows)do assert(box.children[i+1]==row and not row.removals)end;failAppend=false;M.attach(panel);assert(box.children[6]==widget and widgetCreates==1)",
    'legacy four-action config preserves bindings and adds unbound actions': r"readRaw='OSPlusPracticeHotkeys=1\nreset_cooldowns=0:F12\nfill_energy=1:F8\nrespawn_core=0:\nswitch_team=2:F10\n';init();assert(#widget.bindings==14 and widget.bindings[1].Key.KeyName=='F12' and widget.bindings[5].Key.KeyName=='None' and widget.bindings[6].Key.KeyName=='None' and widget.bindings[7].Key.KeyName=='None' and writes==0)",
    'host programmable Start and Stop all bots keep the original profile keys': "init();start();set(5,'F11',1);set(6,'F12',1);held.LeftShift=true;press('F11');press('F12');assert(requests[1]=='run_bot_rule' and requests[2]=='stop_bot_rules' and #actor.keys==14)",
    'retry setup is programmable and dispatches only for host': "init();start();set(7,'K',3);held.LeftShift=true;held.LeftControl=true;press('K');assert(requests[1]=='retry_setup' and savedRaw:find('retry_setup=3:K',1,true));ctx.canEditArena=false;press('K');assert(#requests==1)",
    'existing six-action profile keeps all chords and adds unbound retry': r"readRaw='OSPlusPracticeHotkeys=2\nreset_cooldowns=3:K\nfill_energy=0:\nrespawn_core=0:\nswitch_team=2:F10\nrun_bot_rule=1:F11\nstop_bot_rules=1:F12\n';init();assert(writes==0 and #widget.bindings==14 and M.status().bindings.run_bot_rule.key=='F11' and M.status().bindings.reset_cooldowns.mod==3 and M.status().bindings.retry_setup.key=='')",
    'guest cannot route bot run or stop through forged keyboard input': "init();start();set(5,'F11',1);set(6,'F12',1);ctx.canEditArena=false;held.LeftShift=true;press('F11');press('F12');assert(#requests==0)",
    'new bot chord conflicts with an existing Practice chord': "init();set(5,'F12',1);set(6,'F12',1);assert(writes==1 and widget.message:find('already used'))",
    'bot capture suppresses all hotkeys until native capture finishes': "init();start();set(5,'F11',1);events.OSPlus_BindingCapture(widget,5,true);held.LeftShift=true;press('F11');assert(#requests==0);events.OSPlus_BindingCapture(widget,5,false);press('F11');assert(requests[1]=='run_bot_rule')",
    'new six-action file round trips both bot chords': "init();set(5,'F11',1);set(6,'F12',1);assert(savedRaw:find('run_bot_rule=1:F11',1,true) and savedRaw:find('stop_bot_rules=1:F12',1,true))",
    'game instance retains exact two helper classes before widget creation': 'init();assert(#gi.ReferencedObjects==2 and gi.ReferencedObjects[1]==objects[INPUT] and gi.ReferencedObjects[2]==objects[SETTINGS]);assert(widget and spawns==0)',
    'class retention preserves every preexisting ledger entry and order': 'local first=obj();local dead=obj();dead.nativeValid=false;gi.ReferencedObjects=array({first,dead});init();assert(#gi.ReferencedObjects==4 and gi.ReferencedObjects[1]==first and gi.ReferencedObjects[2]==dead and gi.ReferencedObjects[3]==objects[INPUT] and gi.ReferencedObjects[4]==objects[SETTINGS])',
    'already retained classes are not duplicated or reordered': 'local first=obj();gi.ReferencedObjects=array({objects[SETTINGS],first,objects[INPUT]});init();assert(#gi.ReferencedObjects==3 and gi.ReferencedObjects[1]==objects[SETTINGS] and gi.ReferencedObjects[2]==first and gi.ReferencedObjects[3]==objects[INPUT])',
    'only missing helper class is appended': 'gi.ReferencedObjects=array({objects[INPUT]});init();assert(#gi.ReferencedObjects==2 and gi.ReferencedObjects[2]==objects[SETTINGS])',
    'ordinary stop retains classes across twenty world transitions': "init();start();for i=1,20 do M.stop();world=obj();gi.world=world;pc.world=world;viewport.world=world;ctx.world=world;ctx.token='map'..i;start();assert(actor.Active and #gi.ReferencedObjects==2)end;assert(spawns==21)",
    'game instance replacement cannot arm a helper from the previous lifetime': 'init();viewport.GameInstance=obj{world=world,ReferencedObjects=array()};assert(not pcall(start) and spawns==0)',
    'game instance change during first class load prevents ledger mutation': 'onInputClass=function()viewport.GameInstance=obj{world=world,ReferencedObjects=array()}end;M.init(provider);assert(not M.prepare() and #gi.ReferencedObjects==0 and scans==0 and spawns==0)',
    'partial preparation keeps first class safely retained on later GI change': 'onSettingsClass=function()viewport.GameInstance=obj{world=world,ReferencedObjects=array()}end;M.init(provider);assert(not M.prepare() and #gi.ReferencedObjects==1 and gi.ReferencedObjects[1]==objects[INPUT] and scans==0)',
    'failed retention readback prevents property use and is reported once': 'dropReferenceWrite=true;M.init(provider);assert(not M.prepare() and #gi.ReferencedObjects==0 and widget==nil and scans==0);local n=engineCalls;assert(not M.prepare() and engineCalls==n and #logs==1)',
    'retained class identity mismatch is rejected rather than overwritten': 'init();local prior=objects[INPUT];obj{path=INPUT};assert(not pcall(start) and spawns==0 and gi.ReferencedObjects[1]==prior)',
    'repeated preparation and status never scan or mutate the GI ledger': 'init();local n=engineCalls;for i=1,100 do M.prepare();M.status()end;assert(engineCalls==n and #gi.ReferencedObjects==2)',
    'wrong epoch still fails strict admission and preserves cleanup receipt': 'init();onConfigure=function()actor.Epoch=426 end;assert(not pcall(start) and M.status().active and not actor.destroying);assert(not pcall(M.stop))',
    'Lua initialization registers callbacks but makes no engine calls even with saved keys': r"readRaw='OSPlusPracticeHotkeys=1\nreset_cooldowns=0:F12\nfill_energy=1:F8\nrespawn_core=0:\nswitch_team=2:F10\n';engineForbidden=true;M.init(provider);assert(engineCalls==0 and scans==0 and spawns==0 and widget==nil and hooks[NATIVE..':InitializeKeyBindings']==nil and events.OSPlus_HotkeyPressed and M.status().preparation=='pending');engineForbidden=false;assert(M.prepare() and widget.bindings[1].Key.KeyName=='F12')",
    'preparation waits for a viewport without attempting asset discovery': "local saved=viewport;viewport=nil;M.init(provider);for i=1,4 do assert(not M.prepare())end;assert(scans==0 and #logs==0 and not hooks[NATIVE..':InitializeKeyBindings'] and M.status().preparation=='pending');viewport=saved;assert(M.prepare() and scans==1 and M.status().preparation=='ready')",
    'preparation waits for the current local controller': "pc.remote=true;M.init(provider);assert(not M.prepare() and scans==0 and #logs==0);pc.remote=false;assert(M.prepare() and scans==1)",
    'hard preparation failure is reported once without repeated native work': "objects[NATIVE]=nil;M.init(provider);assert(not M.prepare());local count=engineCalls;for i=1,20 do assert(not M.prepare())end;assert(engineCalls==count and #logs==1 and scans==0 and M.status().preparation=='failed')",
    'input cannot arm before game-thread preparation completes': "M.init(provider);assert(not pcall(start) and spawns==0);assert(M.prepare());start();assert(actor.Active)",
    'completed preparation is scalar only and native rebuild owns later attachment': "init();local count=engineCalls;for i=1,100 do assert(M.prepare())end;assert(engineCalls==count and scans==1);local first=widget;hooks[NATIVE..':InitializeKeyBindings'](panel);assert(widget==first and scans==1)",
    'default Ctrl F10 switches own team and reset cooldowns starts unbound': "init();start();held.LeftControl=true;press('F10');assert(requests[1]=='switch_team' and #requests==1 and widget.bindings[1].Key.KeyName=='None')",
    'unmodified key cannot trigger the configured modifier chord': "init();start();press('F10');held.LeftAlt=true;press('F10');assert(#requests==0)",
    'multiple held modifiers never trigger a single modifier binding': "init();start();held.LeftControl=true;held.LeftShift=true;press('F10');assert(#requests==0)",
    'successful save updates section and active actor': "init();start();set(1,'F12',0);press('F12');assert(requests[1]=='reset_cooldowns' and savedRaw:find('reset_cooldowns=0:F12',1,true) and actor.keys[1].KeyName=='F12')",
    'saved file round trip restores exact single modifier chords': "init();set(2,'F8',1);readRaw=savedRaw;assert(readRaw:find('fill_energy=1:F8',1,true));local saved=readRaw;assert(saved:find('switch_team=2:F10',1,true))",
    'disk failure preserves old chord and shows save error': "init();start();failSave=true;set(4,'F7',0);held.LeftControl=true;press('F10');assert(#requests==1 and actor.keys[4].KeyName=='F10' and widget.message:find('Could not save'))",
    'native game key is rejected without changing native mappings': "init();nativeKeys.W=true;set(1,'W',2);assert(writes==0 and nativeKeys.W and widget.message:find('game control'))",
    'duplicate Practice chord is rejected but another modifier is distinct': "init();set(1,'F10',2);assert(writes==0);set(1,'F10',1);assert(writes==1)",
    'F7 has no default action and can be assigned to a Practice shortcut': "init();start();press('F7');assert(#requests==0);set(7,'F7',0);assert(writes==1 and savedRaw:find('retry_setup=0:F7',1,true));press('F7');assert(#requests==1 and requests[1]=='retry_setup')",
    'F7 still respects native bindings and exact modifiers': "init();start();nativeKeys.F7=true;set(1,'F7',6);assert(writes==0);nativeKeys.F7=nil;set(1,'F7',6);assert(writes==1);press('F7');assert(#requests==0);held.LeftControl=true;held.LeftAlt=true;press('F7');assert(#requests==1 and requests[1]=='reset_cooldowns')",
    'public users can assign F6 when free': "provider.diagnostics=false;init();set(1,'F6',0);assert(writes==1)",
    'reserved chat settings and diagnostic keys are rejected': "init();for _,k in ipairs({'Enter','Escape','Tab','F6','AnyKey'})do set(1,k,0)end;assert(writes==0)",
    'invalid mouse and bare modifier keys are rejected': "init();for _,k in ipairs({'InvalidKey','LeftMouseButton','LeftControl','bad-key'})do set(1,k,0)end;assert(writes==0)",
    'press-time chord remains complete after modifiers were released before callback': "init();held={};slateHeld={};set(1,'K',3);assert(writes==1 and M.status().bindings.reset_cooldowns.mod==3 and widget.bindings[1].bShift and widget.bindings[1].bCtrl)",
    'press-time chord does not gain modifiers pressed after its key-down': "init();slateHeld={LeftControl=true,LeftShift=true};set(1,'K',0);assert(writes==1 and M.status().bindings.reset_cooldowns.mod==0 and not widget.bindings[1].bCtrl and not widget.bindings[1].bShift)",
    'clear is persisted as unbound and disables the action': "init();start();set(4,'',0);held.LeftControl=true;press('F10');assert(#requests==0 and savedRaw:find('switch_team=0:',1,true))",
    'guest may reset own cooldowns and energy but not respawn Core': "init();start();ctx.canEditArena=false;set(1,'F12',0);set(2,'F7',0);set(3,'F9',0);press('F12');press('F7');press('F9');assert(#requests==2 and requests[2]=='fill_energy' and M.status().rejected==1)",
    'host may respawn Core': "init();start();set(3,'F9',0);press('F9');assert(requests[1]=='respawn_core')",
    'settings or typing guard prevents gameplay action': "init();start();held.LeftControl=true;blocked=true;press('F10');assert(#requests==0 and M.status().rejected==1)",
    'selection capture prevents input until capture closes': "init();start();held.LeftControl=true;events.OSPlus_BindingCapture(widget,1,true);press('F10');events.OSPlus_BindingCapture(widget,1,false);press('F10');assert(#requests==1)",
    'capture generation changes on start and end without native work in status': "init();local before=M.status().captureGeneration;events.OSPlus_BindingCapture(widget,1,true);assert(M.status().captureGeneration==before+1);events.OSPlus_BindingCapture(widget,1,true);assert(M.status().captureGeneration==before+1);events.OSPlus_BindingCapture(widget,1,false);assert(M.status().captureGeneration==before+2 and not M.status().capturing)",
    'late end from old selector cannot clear current selector capture': "init();events.OSPlus_BindingCapture(widget,1,true);events.OSPlus_BindingCapture(widget,2,true);local before=M.status().captureGeneration;events.OSPlus_BindingCapture(widget,1,false);assert(M.status().capturing and M.status().captureGeneration==before)",
    'changed native bindings are rechecked at dispatch': "init();start();held.LeftControl=true;nativeKeys.F10=true;press('F10');assert(#requests==0)",
    'outside Practice provider cannot arm actor': "init();local stale=ctx;ctx=nil;assert(not pcall(M.start,stale));assert(spawns==0)",
    'departed session callback never executes': "init();start();held.LeftControl=true;ctx=nil;press('F10');assert(#requests==0)",
    'world travel rejects a still valid old actor': "init();start();held.LeftControl=true;viewport.world=obj();press('F10');assert(#requests==0)",
    'revision replacement destroys prior helper and admits one new actor': "init();start();local old=actor;ctx.revision=2;start();held.LeftControl=true;press('F10',old,1);press('F10');assert(#requests==1 and old.destroying and spawns==2)",
    'same scope start is idempotent': "init();start();start();assert(spawns==1)",
    'wrong actor epoch ownership and replication are rejected': "init();start();held.LeftControl=true;press('F10',actor,99);actor.owner=obj();press('F10');actor.owner=pc;actor.bReplicates=true;press('F10');assert(#requests==0)",
    'remote controller fallback cannot arm or dispatch': "init();pc.remote=true;assert(not pcall(M.start,ctx));assert(spawns==0)",
    'stop failure retains receipt for a later retry': "init();start();failStop=true;assert(not pcall(M.stop));assert(M.status().active);failStop=false;M.stop();assert(not M.status().active and actor.destroying)",
    'stop removes input and stale callback cannot reenter': "init();start();local old=actor;M.stop();held.LeftControl=true;press('F10',old,1);assert(#requests==0 and not M.status().active)",
    'native pending-kill after stop clears a still-valid wrapper receipt': "init();start();function actor:OSPlus_Stop()self.Active=false;self.Epoch=0;self.nativeValid=false end;function actor:IsActorBeingDestroyed()error('getter on native-invalid context')end;M.stop();assert(actor:IsValid() and not actor.nativeValid and not M.status().active);start();assert(spawns==2 and actor.Active)",
    'externally destroyed native helper is retired without calling its stale methods': "init();start();actor.nativeValid=false;actor.Epoch=0;function actor:GetClass()error('class read after native destruction')end;function actor:OSPlus_Stop()error('stop after native destruction')end;M.stop();assert(not M.status().active);start();assert(spawns==2 and actor.Active)",
    'native-invalid helper never dispatches while its wrapper is tracked': "init();start();actor.nativeValid=false;held.LeftControl=true;press('F10');assert(#requests==0 and #logs==0)",
    'native-valid no-op stop still fails and preserves retry receipt': "init();start();local stop=actor.OSPlus_Stop;actor.OSPlus_Stop=function()end;assert(not pcall(M.stop)and M.status().active);actor.OSPlus_Stop=stop;M.stop();assert(not M.status().active)",
    'native-invalid viewport does not become an admitted input context': "init();viewport.nativeValid=false;assert(not pcall(start)and spawns==0)",
    'reentrant request is dispatched once': "init();start();held.LeftControl=true;reenter=true;press('F10');assert(#requests==1)",
    'context change during UI guard rejects action before dispatch': "init();start();held.LeftControl=true;onBlocked=function()ctx.token='new'end;press('F10');assert(#requests==0)",
    'settings rebuild reuses exactly one owned section': "init();local first=widget;hooks[NATIVE..':InitializeKeyBindings'](panel);assert(widget==first and first.parent==box)",
    'foreign settings callbacks cannot overwrite saved bindings': "init();local foreign=obj{class=SETTINGS,world=world,owner=pc};events.OSPlus_BindingRequested(foreign,1,{Key={KeyName='F12'}});assert(writes==0)",
    'status and valid presses perform no global searches after initialization': "init();start();local before=scans;held.LeftControl=true;for i=1,100 do M.status()end;press('F10');assert(scans==before)",
    'invalid config is preserved and reported without automatic writes': "readRaw='garbage';init();assert(writes==0 and #logs==1 and M.status().bindings.switch_team.key=='F10')",
    'valid persisted config loads before section and actor publication': r"readRaw='OSPlusPracticeHotkeys=1\nreset_cooldowns=0:F12\nfill_energy=1:F8\nrespawn_core=0:\nswitch_team=2:F10\n';init();start();press('F12');assert(requests[1]=='reset_cooldowns' and writes==0)",
    'failed configure cleans its unarmed helper and can retry': "init();failConfigure=true;assert(not pcall(start));assert(actor.destroying and not M.status().active);failConfigure=false;start();assert(actor.Active and spawns==2)",
    'failed configure and failed stop retain exact cleanup receipt': "init();failConfigure=true;failStop=true;assert(not pcall(start));assert(M.status().active and not actor.destroying);failStop=false;M.stop();assert(actor.destroying and not M.status().active)",
    'failed finish cleans the deferred owned helper': "init();onFinish=function()error('finish failed')end;assert(not pcall(start));assert(actor.destroying and not M.status().active)",
    'Practice cancellation during helper class load prevents spawning': "init();local saved=ctx;onInputClass=function()ctx=nil end;assert(not pcall(M.start,saved));assert(spawns==0)",
    'revision change during class lookup rejects a mutable provider snapshot': "init();onInputClass=function()ctx.revision=ctx.revision+1 end;assert(not pcall(start));assert(spawns==0)",
    'same-world cancellation during FinishSpawning cannot arm helper': "init();onFinish=function()ctx=nil end;assert(not pcall(start));assert(actor.destroying and not M.status().active)",
    'current local controller loss during FinishSpawning cannot arm helper': "init();onFinish=function()pc.remote=true end;assert(not pcall(start));assert(actor.destroying and not M.status().active)",
    'cancellation during Configure tears down newly enabled input': "init();onConfigure=function()ctx=nil end;assert(not pcall(start));assert(actor.destroying and not M.status().active)",
    'reentrant creation during native finish cannot duplicate actor': "init();onFinish=function()assert(not pcall(start))end;start();assert(spawns==1 and actor.Active)",
    'temporarily missing viewport retains receipt for later cleanup': "init();start();local prior=viewport;viewport=nil;assert(not pcall(M.stop));assert(M.status().active and not actor.destroying);viewport=prior;M.stop();assert(actor.destroying and not M.status().active)",
    'stop removes input even after local controller admission is lost': "init();start();pc.remote=true;M.stop();assert(actor.destroying and not M.status().active)",
    'changed owner retains cleanup receipt rather than altering another actor': "init();start();actor.owner=obj();assert(not pcall(M.stop));assert(M.status().active and not actor.destroying);actor.owner=pc;M.stop();assert(actor.destroying)",
    'localized labels follow current native game language': "language='pt-BR';init();assert(widget.pt);set(1,'F6',0);assert(widget.message:find('reservada'))",
    'real file save persists strict chords without temporary residue': "provider.readConfig=nil;provider.writeConfig=nil;provider.configPath=TEMP_CONFIG;init();set(1,'F12',0);local f=assert(io.open(TEMP_CONFIG,'rb'));local raw=f:read('*a');f:close();assert(raw:find('reset_cooldowns=0:F12',1,true) and not io.open(TEMP_CONFIG..'.pending','rb') and not io.open(TEMP_CONFIG..'.previous','rb'))",
    'real file existing backup blocks replacement without losing either file': "provider.readConfig=nil;provider.writeConfig=nil;provider.configPath=TEMP_CONFIG;init();set(1,'F12',0);local f=assert(io.open(TEMP_CONFIG..'.previous','wb'));f:write('prior recovery');f:close();set(2,'F7',0);f=assert(io.open(TEMP_CONFIG,'rb'));local raw=f:read('*a');f:close();assert(raw:find('fill_energy=0:',1,true) and M.status().bindings.fill_energy.key=='' and #logs==1);f=assert(io.open(TEMP_CONFIG..'.previous','rb'));assert(f:read('*a')=='prior recovery');f:close()",
    'real file failed final rename restores old file and active bindings': "provider.readConfig=nil;provider.writeConfig=nil;provider.configPath=TEMP_CONFIG;init();set(1,'F12',0);local rename=os.rename;os.rename=function(a,b)if a==TEMP_CONFIG..'.pending'then return nil,'simulated final rename failure'end;return rename(a,b)end;set(2,'F7',0);os.rename=rename;local f=assert(io.open(TEMP_CONFIG,'rb'));local raw=f:read('*a');f:close();assert(raw:find('fill_energy=0:',1,true) and M.status().bindings.fill_energy.key=='' and not io.open(TEMP_CONFIG..'.previous','rb'));set(2,'F7',0);assert(M.status().bindings.fill_energy.key=='F7')",
    'real invalid saved file is preserved byte for byte on initialization': "provider.readConfig=nil;provider.writeConfig=nil;provider.configPath=TEMP_CONFIG;local f=assert(io.open(TEMP_CONFIG,'wb'));f:write('unrecognized previous data');f:close();init();f=assert(io.open(TEMP_CONFIG,'rb'));assert(f:read('*a')=='unrecognized previous data');f:close();assert(#logs==1 and not io.open(TEMP_CONFIG..'.pending','rb'))",
}

results=[]
for name,case in CASES.items():
    lua=LuaRuntime(unpack_returned_tuples=True)
    lua.execute(SETUP)
    lua.globals().M=lua.execute(SOURCE.read_text(encoding='utf-8-sig'))
    try:
        # The only real filesystem cases use this private, newly created directory.
        with tempfile.TemporaryDirectory(prefix='osplus-hotkeys-fixture-') as directory:
            lua.globals().TEMP_CONFIG=str(Path(directory)/'practice-hotkeys.ini')
            lua.execute(case)
        results.append({'name':name,'passed':True})
    except Exception as exc:
        results.append({'name':name,'passed':False,'error':str(exc)})
receipt={'source':str(SOURCE),'sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'passed':sum(r['passed']for r in results),'total':len(results),'cases':results}
print(json.dumps(receipt,indent=2))
sys.exit(0 if receipt['passed']==receipt['total'] else 1)
