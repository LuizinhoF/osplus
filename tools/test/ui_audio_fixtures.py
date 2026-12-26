"""Run the shipped UI dispatcher with local doubles for UE4SS and Wwise."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".codex-work/re-python"))
from lupa.lua54 import LuaRuntime

SOURCE = (ROOT / "mod/OSPlus/scripts/assets.lua").read_text(encoding="utf-8-sig")
SETUP = r"""
time=0;posts={};loaded={};loads=0;registered=0;messages={}
function os.clock() return time end
function param(value)return {get=function()return value end}end
function object(name)
 local o={name=name}
 function o:IsValid()return not self.dead end
 function o:GetAddress()return self.name end
 function o:GetFullName()return (self.kind or 'Object')..' '..self.name end
 function o:GetWorld()return self.world or WORLD end
 function o:GetClass()return {GetFName=function()return {ToString=function()return self.name end}end}end
 function o:GetOwningPlayer()return PC end
 function o:GetIsEnabled()return not self.disabled end
 function o:IsHovered()return not self.left end
 return o
end
WORLD=object('World');PC=object('PC');GI=object('GI');VIEW=object('Viewport');VIEW.GameInstance=GI
refs={GetArrayNum=function(t)return #t end};GI.ReferencedObjects=refs
function PC:IsLocalController()return not remote end
function widget(name)
 local w=object(name)
 w.TileButton=object('TileButton');w.Button_41=object('Button_41');w.HitButton=object('HitButton')
 return w
end
PICKER=widget('WBP_PracticePicker_C');HOME=widget('WBP_PracticeHomeHint_C')
EMOTE=widget('WBP_OSPlusEmoteLoadout_C')
local api=object('ak')
function api:PostGlobalEventFromAkStatics(event)
 assert(self==api and event.kind=='AkAudioEvent')
 posts[#posts+1]=event.name:match('%.([^%.]+)$')
 if failPost then error('No audio device')end
 return 0
end
local registry=object('registry')
function registry:GetAsset(data)
 loads=loads+1
 assert(preparing,'Asset request outside prewarm')
 if changeGI then VIEW.GameInstance=object('ChangedGI')end
 if data.AssetName==missing then return end
 local path=data.PackageName..'.'..data.AssetName
 local e=object(path);e.kind='AkAudioEvent';loaded[path]=e;return e
end
function StaticFindObject(path)
 if path=='/Script/Engine.KismetSystemLibrary:IsValid' then return function(_,o)return not o.pendingKill end end
 if path=='/Script/UMG.Default__WidgetBlueprintLibrary' then return {IsDragDropping=function()return dragging end} end
 if path=='/Script/AkAudio.Default__AkGameplayStatics' and not offline then return api end
 if path=='/Script/AssetRegistry.Default__AssetRegistryHelpers' then return registry end
 return loaded[path]
end
package.loaded.UEHelpers={GetGameViewportClient=function()return VIEW end,
 GetKismetSystemLibrary=function()return {}end,FindOrAddFName=function(s)return s end}
package.loaded.config={};package.loaded.log={log=function(msg)messages[#messages+1]=msg end}
function RegisterCustomEvent(name,callback)
 assert(name=='OSPlus_UIFeedback')
 registered=registered+1;hook=callback
end
function warm()
 preparing=true
 for i=1,13 do assert(M.prepareUI()==(i==13)) end
 preparing=false
end
function fire(w,id) hook(param(w),param(id)) end
function path(name)return '/Game/WwiseAudio/Events/ui/'..name..'.'..name end
"""

CASES = {
    "one listener and bounded Home warmup, no duplicate GC references": """
        M.initUIAudio();assert(registered==1)
        local e=object(path('ui_button_generic_hover'));e.kind='AkAudioEvent';loaded[e.name]=e
        refs[1]=param(e);warm();assert(M.prepareUI())
        assert(#refs==13 and loads==12 and #posts==0 and messages[1]:find('13/13'))
    """,
    "all pointer and session IDs resolve to native event names exactly once": """
        warm()
        for i,name in ipairs({'ui_button_generic_hover','ui_button_genericsmall','ui_button_genericselect',
            'ui_button_genericdeselect','ui_button_genericclose','ui_button_characterselect',
            'ui_button_gamemodeopen','ui_button_textbutton_hover','ui_practice_reset',
            'ui_practice_core_spawn','ui_practice_enemy_spawn','ui_practice_enemy_despawn'}) do
            time=time+1;fire((i==7 or i==8) and HOME or PICKER,i)
            assert(#posts==i and posts[i]==name,name)
        end
        assert(loads==13)
    """,
    "hover cap crosses grids but rapid clicks and deliberate repeat are distinct": """
        warm();fire(HOME,8)
        for i=1,60 do time=i/1000;fire(widget('WBP_PracticeTile_C'),1)end
        assert(#posts==1)
        time=.066;fire(PICKER,1);fire(PICKER,2);fire(PICKER,2);fire(PICKER,1)
        time=.110;fire(HOME,8);assert(#posts==4)
        time=.145;fire(HOME,8);assert(#posts==5)
    """,
    "emote swap coalesces only equip confirmations on one widget": """
        warm();assert(M.playUI('select',EMOTE));time=.010;assert(not M.playUI('select',EMOTE))
        fire(PICKER,3);fire(PICKER,3);time=.040;assert(M.playUI('select',EMOTE));assert(#posts==4)
    """,
    "drag, disabled targets, hidden pointer and old worlds stay quiet": """
        warm();dragging=true;fire(PICKER,1);dragging=false
        local w=widget('WBP_OSPlusEmoteTile_C')
        w.disabled=true;fire(w,1);w.disabled=false
        w.TileButton.disabled=true;fire(w,1);w.TileButton.disabled=false
        w.TileButton.left=true;fire(w,1)
        remote=true;fire(PICKER,2);remote=false
        PICKER.world=object('Stale');fire(PICKER,9);PICKER.world=nil
        PC.world=object('Old');fire(PICKER,2);PC.world=nil
        PICKER.pendingKill=true;fire(PICKER,2);PICKER.pendingKill=false
        assert(#posts==0);fire(PICKER,2);assert(#posts==1)
    """,
    "all authored grid and input surfaces reach the shared handler": """
        warm()
        for i,class in ipairs({'WBP_PracticeHotkeySettings_C','WBP_PracticeTile_C','WBP_PracticeSequenceRow_C',
            'WBP_OSPlusFilterChip_C','WBP_OSPlusEmoteTile_C','WBP_OSPlusEquippedSlot_C','WBP_OSPlusSlotPickerCard_C'})do
            time=time+1;hook(param(widget(class)),1);assert(#posts==i,class)
        end
    """,
    "cold callbacks, malformed events and unowned widgets never load assets": """
        fire(PICKER,1);fire(PICKER,9);assert(loads==0);warm();hook(nil,nil)
        fire(widget('NativeButton'),2);fire(PICKER,13);fire(PICKER,0);fire(EMOTE,9)
        assert(#posts==0 and loads==13)
    """,
    "fallback only before posting, no retries on device error or zero ID": """
        missing='ui_button_genericclose';warm();assert(#refs==12)
        fire(PICKER,5);assert(posts[1]=='ui_button_generic' and #posts==1)
        loaded[path('ui_button_generic_hover')].kind='Other';time=1;fire(PICKER,1)
        assert(posts[2]=='ui_button_textbutton_hover')
        failPost=true;fire(PICKER,2);assert(#posts==3)
        offline=true;fire(PICKER,2);assert(#posts==3 and loads==13)
    """,
    "preparation refuses changed game instance and invalid event types": """
        changeGI=true;preparing=true;M.prepareUI()
        assert(#refs==0);VIEW.GameInstance=GI;changeGI=false
        local e=object(path('ui_button_genericsmall'));loaded[e.name]=e
        M.prepareUI();assert(#refs==0)
    """,
}

results = []
for name, case in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(SETUP)
    lua.globals().M = lua.execute(SOURCE)
    lua.execute("M.initUIAudio()")
    try:
        lua.execute(case)
    except Exception as error:
        raise RuntimeError(name) from error
    results.append(name)
print(json.dumps({"passed": len(results), "total": len(CASES), "cases": results}, indent=2))
