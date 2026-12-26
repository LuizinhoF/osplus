"""Real OSPlus Lua + catalog, with a simulated UE4SS widget and frame clock."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "mod/OSPlus/scripts"
sys.path.insert(0, str(ROOT / ".codex-work/re-python"))
from lupa.lua54 import LuaRuntime


SETUP = r"""
events, hooks, grid, chips, slots = {}, {}, {}, {}, {}
calls, scans, filtered, clears, ticks, decodes, reads, work, tileCost = 0,0,0,0,0,0,0,0,0
os.clock = function() return work end
os.getenv = function(k) return k == "OSPLUS_LOCALE" and "en" or "mock" end
io.open = function(path)
    local body = files[path:gsub("\\", "/")]
    if not body then return nil end
    if body == files["data/emotes/catalog.json"] then reads = reads + 1 end
    return {read=function() return body end, close=function() end}
end
local json = require("json")
local decode = json.decode
json.decode = function(body)
    if body == files["data/emotes/catalog.json"] then decodes = decodes + 1 end
    return decode(body)
end
require("config").DATA_DIR_CANDIDATES = {"data"}
package.loaded.log = {log=function(s) message=s end}
function obj(class, name)
    local x = {class=class,name=name,alive=true}
    function x:GetFullName() return self.class .. " " .. self.name end
    function x:IsValid() return self.alive end
    function x:GetAddress() return tostring(self) end
    function x:GetClass() return {GetFName=function() return {ToString=function()return self.class end} end} end
    return x
end
function param(value) return {get=function()return value end} end
function RegisterCustomEvent(name, f) events[name]=f end
function RegisterHook(name, pre, post) hooks[name]=post or pre end
function RegisterLoadMapPostHook(f) travel=f end
function FName(s) return s end
function LoopInGameThreadAfterFrames(n, cb)
    assert(n == 1 and not frame)
    frame=cb
    paused=false
    return 42
end
function PauseDelayedAction(id) assert(id==42) paused=true return true end
function UnpauseDelayedAction(id) assert(id==42) paused=false return true end
function tick()
    if paused then return end
    ticks=ticks+1
    local prev=calls
    frame()
    assert(calls-prev<=10, "exceeded per-frame widget cap")
end
function drain()
    while not paused do
        tick()
        assert(ticks<1500, "frame job did not stop")
    end
end
local menu=obj("WBP_Menu_Striker_C","/Engine/Transient.Customize")
parent=obj("WBP_Panel_StrikerCosmetics_C",menu.name..".Cosmetics")
switcher=obj("WidgetSwitcher",parent.name..".WidgetTree.CosmeticsPanelSwitcher")
panel=obj("WBP_Panel_StrikerEmoticons_C",switcher.name..".Emoticons")
other=obj("WBP_Panel_StrikerSkins_C",switcher.name..".Skins")
function panel:GetParent() return switcher end
function switcher:AddChild(x) x.parent=self end
function parent:GetOwningPlayer() return self end
function parent:SetActivePanel(w)
    events.SetActivePanel(param(self),param(w))
    self.active=w
end
function open() events.SetActivePanel(param(parent),param(panel)) end
function close() events.SetActivePanel(param(parent),param(other)) end
function leave()
    hooks["/Script/OdyUI.OdyUIRouter:OnMenuDisplayStateChanged"](nil,param(menu),nil,param(0))
end
function lang(locale) events.SetTextLanguage(nil,param(locale)) end
local widgetLibrary = {}
function widgetLibrary:Create()
    local w=obj("WBP_OSPlusEmoteLoadout_C","/Engine/Transient.Widget_1")
    w.ActiveFilterKey=""
    w.SearchBox={GetText=function()return {ToString=function()return search or "" end}end}
    function w:GetParent() return self.parent end
    function w:OSPlus_SetStrikerHeader(name) title=name end
    function w:OSPlus_SetLocalizedText(text) hint=text end
    function w:OSPlus_BeginEquippedRow() slots={} end
    function w:OSPlus_AddEquippedSlot(i,id) slots[i]=id end
    function w:OSPlus_SetSelectedEmoteDetails(name) details=name end
    function w:OSPlus_BeginOwnedGrid() grid={} clears=clears+1 end
    function w:OSPlus_AddOwnedEmote(id,name,icon,description,tags,query,source,path)
        if fail then error("injected tile failure") end
        grid[#grid+1]={id,name,icon,description,tags,query,source,path}
        calls=calls+1 work=work+tileCost
    end
    function w:OSPlus_BeginFilterChips() chips={} end
    function w:OSPlus_AddFilterChip(key,label) chips[#chips+1]={key,label} calls=calls+1 end
    function w:RefreshOwnedFilter() filtered=#grid end
    widget=w
    return w
end
local kismet=obj("Kismet","kismet")
function kismet:Conv_SoftObjectReferenceToString(v) return v end
package.loaded.UEHelpers={GetKismetSystemLibrary=function() return kismet end}
function StaticFindObject(path)
    if legacyAudio and path:find(":OSPlus_UIFeedback") then return nil end
    if path=="/Script/Engine.KismetSystemLibrary:IsValid" then return function(_,w) return w.alive end end
    if path=="/Script/Engine.Default__KismetSystemLibrary" then return kismet end
    if path=="/Script/UMG.Default__WidgetBlueprintLibrary" then return widgetLibrary end
    if path:find("/Game/Mods/OSPlus/UI/") then return obj("Class",path) end
    if widget and path==widget.name then return widget end
end
function FindAllOf() scans=scans+1 return {switcher} end
function item(id)
    local x=obj("Emoticon",id)
    x.DataAsset={GetIdentifierString=function()return "Type:"..id end,
        InGameName={ToString=function()return id end},Image="/Game/Icons/"..id}
    return x
end
parent.UIData=item("First")
function array() return {GetArrayNum=function(self)return #self end} end
owned=array()
equipped=array()
for i=1,#ids do owned[i]=item(ids[i]) end
for i=1,7 do equipped[i]=owned[#owned-i+1] end
owned[1].DataAsset.AnimatedTexture="/Game/Anim/First"
catalog=require("catalog")
function catalog.getOwnedEmoticons()return owned end
function catalog.getReactionsForCharacter(character) return {Emoticons=equipped} end
function catalog.equipEmoticonToSlot(emote,character,slot)
    equipped[slot]=emote lastCharacter=character return true
end
function equip(id,i) events.OSPlus_OnEmoteEquipRequested(param(widget),param(id),param(i)) end
function init()
    require("localization").init()
    require("emote_loadout").init()
end
function verify()
    local displays=catalog.getOwnedEmoteDisplays()
    assert(#grid==#displays, message)
    for i,d in ipairs(displays) do
        assert(grid[i][1]==d.Id and grid[i][2]==d.Name and grid[i][3]==d.Icon)
        assert(grid[i][4]==d.Description and grid[i][5]==d.TagsPacked and grid[i][6]==d.SearchText)
        assert(grid[i][7]==d.Source and grid[i][8]==d.VisualAssetPath)
    end
    local expected=catalog.getEmoteFilterChips(displays)
    assert(#expected==#chips)
    for i,c in ipairs(expected) do assert(c.Key==chips[i][1] and c.Label==chips[i][2]) end
end
"""

VIEW = r"""
local tabClass="WBP_TabHeader_IconAndTextItem_C"
local clickEvent="BndEvt__WBP_TabHeader_IconAndTextItem_TabHeaderButton_K2Node_ComponentBoundEvent_5_OnButtonClickedEvent__DelegateSignature"
local find=StaticFindObject
function StaticFindObject(path)
    if path==parent.name then return parent end
    if path=="/Game/Prometheus/UI/Shared/WBP_TabHeader_IconAndTextItem."..tabClass then
        return obj(tabClass,path)
    end
    if path=="/Script/UMG.HorizontalBox" or path=="/Script/UMG.SizeBox" then return obj("Class",path) end
    if missing and path:find("WBP_OSPlusEmoteLoadout",1,true) then return end
    return find(path)
end
function FText(t) return t end
local function node(kind,tree)
    local n=obj(kind,kind)
    n.children={}
    function n:GetParent()return self.parent end
    function n:GetOuter()return tree end
    function n:GetChildAt(i)return self.children[i+1] end
    function n:GetChildrenCount()return #self.children end
    function n:IsA(c)return self.class==c end
    function n:RemoveFromParent()
        if self.parent then
            local siblings=self.parent.children
            for i,v in ipairs(siblings) do if v==self then table.remove(siblings,i) break end end
            self.parent=nil
        end
    end
    function n:AddChild(child)
        child:RemoveFromParent()
        table.insert(self.children,child)
        child.parent=self
        child.slot={SetPadding=function(s,p)s.padding=p end,SetSize=function(s,v)s.fill=v.SizeRule end,
            SetHorizontalAlignment=function(s,v)s.h=v end,SetVerticalAlignment=function(s,v)s.v=v end}
        return child.slot
    end
    n.AddChildToHorizontalBox=n.AddChild
    n.AddChildToVerticalBox=n.AddChild
    function n:SetMinDesiredWidth(v)self.min=v end
    function n:SetMaxDesiredWidth(v)self.max=v end
    function n:SetWidthOverride(v)self.width=v end
    function n:SetHeightOverride(v)self.height=v end
    function n:SetVisibility(v)self.visibility=v end
    function n:SetIsSelected(v)self.selected=v end
    function n:SetText(v)self.text=v end
    return n
end
function StaticConstructObject(kind,tree) assert(kind and tree) return node(kind.name,tree) end
local library=StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
local create=library.Create
tabCount=0
function library:Create(player,cls)
    if cls.class~=tabClass then
        local w=create()
        w.WidgetTree=obj("WidgetTree","NewTree")
        w.StrikerNameText=node("TextBlock")
        header=node("/Script/UMG.HorizontalBox",w.WidgetTree)
        header:AddChild(node("Portrait"))
        header:AddChild(w.StrikerNameText)
        return w
    end
    tabCount=tabCount+1
    local t=node(tabClass)
    t.HeaderInfo={Text_5_D80AFE444BF30EE2054C75807116B1BB=""}
    function t:PreConstruct()
        self.HeaderText:SetText(self.HeaderInfo.Text_5_D80AFE444BF30EE2054C75807116B1BB)
    end
    t.SelectedOverlay=node("Overlay")
    node("SizeBox"):AddChild(t.SelectedOverlay)
    t.ContentImage=node("Image")
    t.HeaderText=node("TextBlock")
    local strip=node("HorizontalBox")
    strip:AddChild(t.ContentImage)
    strip:AddChild(node("Spacer"))
    strip:AddChild(t.HeaderText)
    return t
end
panel.WidgetTree=obj("WidgetTree","NativeTree")
nativeRoot=node("/Script/UMG.VerticalBox",panel.WidgetTree)
nativeContent=node("/Script/UMG.HorizontalBox",panel.WidgetTree)
panel.EmoticonsTileView=node("TileView")
nativeContent:AddChild(node("ScaleBox"))
nativeContent:AddChild(panel.EmoticonsTileView)
nativeRoot:AddChild(nativeContent)
parent.CosmeticsPanelSwitcher=switcher
parent.WBP_Panel_StrikerEmoticons=panel
function switcher:GetActiveWidget()return parent.active end
nativeRefreshes=0
function panel:UpdateEquippedEmoticons(...)
    assert(select("#",...)==0 and switcher:GetActiveWidget()==self)
    nativeRefreshes=nativeRefreshes+1
    if failNativeRefresh then error("native refresh unavailable") end
    nativeSlots={}
    for i=1,7 do nativeSlots[i]=equipped[i] end
end
function parent:SetActivePanel(w)
    if reject==w then return end
    self.active=w
    events.SetActivePanel(param(self),param(w))
end
function open()parent:SetActivePanel(panel)end
function close()parent:SetActivePanel(other)end
function buttons(isNew)
    local row=isNew and header:GetChildAt(2) or nativeRoot:GetChildAt(0)
    assert(row.slot.h==3 and row:GetChildrenCount()==2)
    assert(row:GetChildAt(0).slot.padding.Right==18)
    if isNew then assert(row.slot.fill==1 and row.slot.v==2)
    else assert(row.slot.padding.Right==18 and row.slot.padding.Top==15) end
    local new,vanilla=row:GetChildAt(0):GetChildAt(0),row:GetChildAt(1):GetChildAt(0)
    assert(new.HeaderText.text=="New" and vanilla.HeaderText.text=="Vanilla")
    assert(new.selected==isNew and vanilla.selected==not isNew)
    for _,item in ipairs({new,vanilla}) do
        assert(item.ContentImage.visibility==1 and item.HeaderText:GetParent():GetChildAt(1).visibility==1)
        assert(item:GetParent().height==40 and item:GetParent().width==112)
    end
    return new,vanilla
end
function click(button)events[clickEvent](param(button))end
saved={}
function start(isNew)
    require("localization").init()
    local loadout=require("emote_loadout")
    loadout.onViewChanged=function(v)saved[#saved+1]=v end
    loadout.init(isNew)
    open()
end
"""

VIEW_CASES = {
    "direct lobby return rebuilds both captions after the tab has already routed": """
        start(false)
        for _,isNew in ipairs({false,true}) do
            local a,b=buttons(isNew)
            leave() open()
            -- Direct entry can run the native PreConstruct after SetActivePanel.
            a:PreConstruct() b:PreConstruct()
            buttons(isNew)
            click(isNew and b or a)
            assert(parent.active==(isNew and panel or widget))
        end
        assert(tabCount==4 and #saved==2)
    """,
    "Vanilla refreshes the seven equipped slots after edits in New without re-equipping": """
        start(true)
        local _,vanilla=buttons(true)
        local writes=0
        local assign=catalog.equipEmoticonToSlot
        function catalog.equipEmoticonToSlot(...)
            writes=writes+1
            return assign(...)
        end
        equip(ids[1],1) equip(ids[2],7)
        assert(writes==2 and nativeRefreshes==0)
        reject=panel click(vanilla) assert(nativeRefreshes==0)
        reject=nil click(vanilla)
        assert(nativeRefreshes==1 and nativeSlots[1]==owned[1] and nativeSlots[7]==owned[2])
        for i=1,7 do assert(nativeSlots[i]==equipped[i]) end
        close() open() assert(nativeRefreshes==1 and writes==2)
    """,
    "a failed native redraw leaves the accepted panel switch usable": """
        start(true)
        local _,vanilla=buttons(true)
        failNativeRefresh=true click(vanilla)
        assert(parent.active==panel and saved[1]==false and nativeRefreshes==1)
        local new=buttons(false) click(new)
        assert(saved[2] and parent.active==widget)
    """,
    "switch while loading, equip in Vanilla, return to the current striker": """
        start(true)
        local new,vanilla=buttons(true)
        click(new) assert(#saved==0 and not paused)
        click(vanilla) tick()
        assert(parent.active==panel and paused and #saved==1 and saved[1]==false,message)
        assert(nativeRoot:GetChildAt(1)==nativeContent and nativeContent.slot.fill==1)
        local useNew,stay=buttons(false)
        click(stay) click(new) assert(#saved==1)
        local prev=slots[1]
        equipped[1]=owned[3] parent.UIData=item("Second")
        events.OnUIDataSet(param(parent),param(parent.UIData))
        equip(ids[4],1) assert(equipped[1]==owned[3] and slots[1]==prev)
        lang("pt-BR") click(useNew)
        assert(#saved==2 and saved[2] and parent.active==widget and title=="Second",message)
        assert(slots[1]==ids[3] and hint=="Pesquisar emotes")
        drain() verify()
    """,
    "Vanilla startup avoids grid work, navigation and travel discard stale clicks": """
        start(false)
        assert(parent.active==panel and widget==nil and calls==0 and paused)
        local new=buttons(false)
        close() click(new) assert(parent.active==other and not widget)
        open() leave() click(new) assert(parent.active==panel and not widget)
        open() travel() click(new) assert(not widget and #saved==0)
        open() click(new) assert(parent.active==widget and saved[1]==true,message)
    """,
    "pooled header rebuilds, unrelated tabs, repeat changes and shared slot identity": """
        start(true) drain()
        local a,b=buttons(true)
        click(other) assert(#saved==0)
        a.HeaderText.text="" close() open() buttons(true)
        for i=1,8 do
            click(b) assert(parent.active==panel)
            local useNew=buttons(false) click(useNew) assert(parent.active==widget)
        end
        assert(tabCount==4 and #saved==16 and clears==1)
        assert(nativeRoot:GetChildrenCount()==2 and nativeRoot:GetChildAt(1)==nativeContent)
        assert(header:GetChildrenCount()==3 and header:GetChildAt(1)==widget.StrikerNameText)
    """,
    "missing or changed widgets keep the working view and do not save a failed switch": """
        missing=true start(false)
        local new=buttons(false)
        click(new) assert(not widget and #saved==0 and parent.active==panel)
        missing=false click(new) assert(saved[1] and parent.active==widget)
        local _,vanilla=buttons(true)
        reject=panel click(vanilla) assert(#saved==1 and parent.active==widget)
        reject=nil click(vanilla) assert(saved[2]==false and parent.active==panel)
        header.children[4]=other click(new) assert(#saved==2 and parent.active==panel)
    """,
}

CASES = {
    "equip feedback follows accepted assignments, never refreshes": """
        local cues={}
        package.loaded.assets={playUI=function(cue,w) cues[#cues+1]={cue,w} end}
        init() open() drain() assert(#cues==0)
        equip(ids[1],1) drain()
        assert(#cues==1 and cues[1][1]=="select" and cues[1][2]==widget)
        local save=catalog.equipEmoticonToSlot
        catalog.equipEmoticonToSlot=function() return false end
        equip(ids[2],1) assert(#cues==1)
        catalog.equipEmoticonToSlot=save
        legacyAudio=true
        equip(ids[2],1) assert(#cues==1 and slots[1]==ids[2])
        legacyAudio=false
        package.loaded.assets.playUI=function() error("audio unavailable") end
        equip(ids[3],1) assert(slots[1]==ids[3])
    """,
    "cold click, full order and payload, warm revisit": """
        init() assert(paused and reads==1 and decodes==1)
        open() assert(#slots==7 and #grid==10 and calls==10 and scans==0 and parent.active==widget)
        assert(grid[1][8]=="/Game/Anim/First.First" and grid[1][2]=="5up")
        drain() verify() assert(decodes==1 and reads==1 and filtered==0)
        local n=calls close() open() tick() assert(paused and calls==n and clears==1)
    """,
    "first slot swap, selection and equip while tiles load": """
        init() open()
        equip(ids[#ids],3) assert(slots[3]==ids[#ids])
        events.OSPlus_OnEmoteSelected(param(widget),param(ids[1]))
        assert(details==grid[1][2])
        equip(ids[1],2) assert(slots[2]==ids[1] and details==grid[1][2])
        local second=item("Second")
        events.OnUIDataSet(param(parent),param(second)) equip(ids[2],1)
        assert(lastCharacter==second and title=="Second")
        open() drain() verify() assert(clears==1)
    """,
    "slow tile yields and unfinished grids stop on navigation": """
        tileCost=0.004 init() open() assert(#grid==1)
        tick() assert(#grid==2) close() tick() assert(paused and #grid==2)
        open() tick() leave() tick() assert(paused and #grid==2)
        tileCost=0 open() drain() verify()
    """,
    "filter and language change mid-load, invalidation while hidden": """
        init() open() search="5up" tick() assert(filtered==#grid)
        lang("pt-BR") drain() verify()
        assert(hint=="Pesquisar emotes" and grid[1][4]=="Homenagem ao 5up." and filtered==#grid)
        close() lang("en") assert(paused and clears==2) open() drain() verify()
        assert(grid[1][4]=="5up tribute." and clears==3 and decodes==1)
    """,
    "travel, replacement widget, stale pointer": """
        init() open() widget.alive=false tick() assert(paused and #grid==10)
        travel() open() widget.parent=nil tick() assert(paused and #grid==10)
        travel() open() widget.name="stale" tick() assert(paused and #grid==10)
        travel() open() travel() tick() assert(paused and #grid==10)
        open() drain() verify()
    """,
    "no scheduler, no metadata, empty inventory": """
        LoopInGameThreadAfterFrames=nil files["data/emotes/catalog.json"]=nil
        init() local old=owned owned=array() open() assert(parent.active==widget and #grid==0)
        owned=old open() verify() assert(grid[1][2]==ids[1] and grid[1][8]=="/Game/Anim/First.First")
    """,
    "interrupted tile build and inventory change": """
        init() open() fail=true tick() assert(paused)
        fail=false open() table.remove(owned,8) tick()
        drain() verify() assert(clears==3)
    """,
    "fallback switcher and mid-load chip filter": """
        panel.GetParent=nil init() open() assert(scans==1)
        widget.ActiveFilterKey="tag:collab" tick() assert(filtered==#grid)
        drain() verify()
    """,
    "replaced widget with reused name and changed switcher": """
        init() open() drain() local first=widget
        first.parent=other open() assert(widget~=first and #slots==7 and clears==2)
        local second=widget second.alive=false tick() assert(paused)
        open() assert(widget~=second and clears==3) drain() verify()
    """,
    "scheduler unavailable on unsupported builds": """
        LoopInGameThreadAfterFrames=function()error("EngineTick unavailable")end
        init() open() verify() assert(not frame and reads==1 and decodes==1)
    """,
    "missing search property falls back to one final filter pass": """
        init() open() widget.SearchBox=nil tick() assert(filtered==0)
        drain() verify() assert(filtered==#grid)
    """,
}


def fixture(scripts=SCRIPTS):
    lua = LuaRuntime(unpack_returned_tuples=True)
    for mod in ("config", "json", "localization", "catalog", "emote_metadata", "emote_loadout"):
        source = scripts / f"{mod}.lua"
        if not source.exists():
            source = SCRIPTS / source.name
        lua.globals().package.preload[mod] = lua.compile(source.read_text(encoding="utf-8-sig"))
    files = {f"data/{name}": (ROOT / "data" / name).read_text(encoding="utf-8-sig")
             for name in ("emotes/catalog.json", "localization/screens/emote_loadout.json")}
    lua.globals().ids = lua.table_from([r["id"] for r in json.loads(files["data/emotes/catalog.json"])["emotes"]])
    lua.globals().files = lua.table_from(files)
    lua.execute(SETUP)
    return lua


if __name__ == "__main__":
    CASES.update({name: VIEW + case for name, case in VIEW_CASES.items()})
    results = {}
    for name, case in CASES.items():
        try:
            fixture().execute(case)
            results[name] = True
        except Exception as exc:
            results[name] = str(exc)
    passed = sum(v is True for v in results.values())
    print(json.dumps({"passed": passed, "total": len(CASES), "cases": results}, indent=2))
    raise SystemExit(passed != len(CASES))
