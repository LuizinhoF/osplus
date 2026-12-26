"""Exercise the Gameplay row against a mock of the shipping Settings widget tree."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime


SETUP = r'''
local settings = '/Game/Prometheus/UI/OutOfGame/HomeHub/Settings/'
local hubClass = settings..'WBP_SettingsHub.WBP_SettingsHub_C'
toggleClass = settings..'WBP_SettingsExclusiveCheckmark.WBP_SettingsExclusiveCheckmark_C'
local classes,objects,id = {},{},0
logs,changes,reads,created,writes,enabled = {},{},0,0,0,true
local function class(path)
    if not classes[path] then
        classes[path]={path=path,IsValid=function()return true end,GetFullName=function()return 'Class '..path end}
    end
    return classes[path]
end
local widget = {}
local function obj(kind,outer,name)
    id=id+1
    local path=(outer and outer.path..'.' or '')..(name or 'Widget'..id)
    local w=setmetatable({path=path,id=id,kind=kind,outer=outer,children={}}, {__index=widget})
    objects[path]=w
    return w
end
function widget:GetFullName() return self.kind..' '..self.path end
function widget:GetAddress() return self.id end
function widget:GetClass() return class(self.kind) end
function widget:IsValid() return true end
function widget:GetOwner() return self.pc end
function widget:GetOwningPlayer() return self.pc end
function widget:GetWorld() return self.world end
function widget:IsLocalController() return not self.remote end
function widget:GetOuter() return self.outer end
function widget:GetParent() return self.parent end
function widget:GetChildAt(i) return self.children[i+1] end
function widget:GetChildrenCount() return #self.children end
function widget:GetContent() return self.children[1] end
function widget:GetText() return self.Text end
function widget:IsChecked() reads=reads+1; return self.checked end
function widget:SetIsChecked(value)
    assert(not self.native and type(value)=='boolean')
    self.checked=value;writes=writes+1
end
function widget:RemoveFromParent()
    assert(not self.native)
    for i,v in ipairs(self.parent.children) do if v==self then table.remove(self.parent.children,i);break end end
    self.parent,self.Slot=nil,nil
end
function widget:AddChildToGrid(child,row,column)
    if failColumn and column==failColumn then error('grid rejected child') end
    assert(not child.parent)
    local s=obj('Slot');s.Row,s.Column,s.RowSpan=row,column,1
    child.Slot=s;child.parent=self
    table.insert(self.children,child)
    return s
end
widget.SetContent=widget.AddChildToGrid
widget.AddChildToHorizontalBox=widget.AddChildToGrid
widget.AddChildToCanvas=widget.AddChildToGrid
for _,name in ipairs({'Brush','Text','Font','ColorAndOpacity','AutoWrapText','HeightOverride','RowSpan',
    'Padding','VerticalAlignment','Size','Anchors','Alignment','Position','AutoSize'}) do
    widget['Set'..name]=function(self,value)
        assert(not self.native)
        if name=='Text' then assert(value.ftext) end
        self[name]=value;writes=writes+1
    end
end
function FText(s) return {ftext=s} end
function StaticFindObject(path)
    if path=='/Script/Engine.KismetSystemLibrary:IsValid' then return function(_,w) return not w.dead end end
    if path:match('^/Script/UMG%.') or path==toggleClass then return class(path) end
    return objects[path]
end
function StaticConstructObject(cls,tree,name,...)
    assert(select('#',...)==0 and (not name or not objects[tree.path..'.'..name]))
    created=created+1
    return obj(cls.path,tree,name)
end
local world=obj('World')
viewport=obj('Viewport');viewport.world=world
function makeHub(name)
    -- StaticFindObject resolves paths through the current outer hierarchy.
    for path in pairs(objects) do
        if path:sub(1,#name+1)==name..'.' then objects[path]=nil end
    end
    local h=obj(hubClass,nil,name)
    h.world=world;h.pc=obj('PC');h.pc.world=world
    local t=obj('WidgetTree',h,'WidgetTree')
    local grid=obj('/Script/UMG.GridPanel',t,'BigMainGrid')
    h.WidgetTree,h.BigMainGrid=t,grid
    local function native(kind,key,row,column,span)
        local w=obj(kind,t,key);w.native=true;h[key]=w
        local s=grid:AddChildToGrid(w,row,column);s.RowSpan=span;s.native=true
        return w
    end
    local function option(key,text)
        local w=obj(toggleClass,t,key);w.native=true;h[key]=w
        local c=obj('/Script/UMG.CanvasPanel',t);w:SetContent(c)
        local b=obj('/Script/UMG.TextBlock',t)
        b.Font='native extra bold';b.ColorAndOpacity='white';b.Text=FText(text);b.native=true
        c:AddChildToCanvas(b)
        return b
    end
    h.yes=option('StrikeIndicatorsOn','ON');h.no=option('StrikeIndicatorsOff','OFF')
    local label=native('/Script/UMG.TextBlock','TextBlockAbilitiesVisual',33,0,2)
    label.Font='native bold 22';label.ColorAndOpacity='ink'
    native('/Script/UMG.Image','AbilitiesVisualRow',33,1,2).Brush='settings BG'
    native('/Script/UMG.SizeBox','AbilitiesVisualOptions',33,1,2)
    native('/Script/UMG.Image','GraphicsDivider',50,0,1)
    return h
end
hub=makeHub('Settings')
package.loaded.UEHelpers={
    GetGameViewportClient=function() return viewport end,
    GetKismetSystemLibrary=function()return {} end,
    FindOrAddFName=function(name)return name end,
}
package.loaded.log={log=function(msg)table.insert(logs,msg)end}
package.loaded.config,package.loaded.utils,package.loaded.identity,package.loaded.assets={},{},{},{}
package.loaded.localization={
    onLocaleChanged=function(cb)localeChanged=cb end,
    localize=function(text)return translation and text["pt-BR"] or text.en end
}
function init()
    M.isEnabled=function()return enabled end
    M.onChanged=function(value)
        table.insert(changes,value)
        if failSave then error('rejected') end
        if not declined then enabled=value end
    end
    M.init()
end
function open(h)
    h=h or hub
    M.onNavigation(h,true)
    local grid=h.BigMainGrid
    assert(#grid.children==7,table.concat(logs,'\n'))
    label,bg,box=grid.children[5],grid.children[6],grid.children[7]
    strip=box:GetContent()
    on,off=strip:GetChildAt(0),strip:GetChildAt(1)
end
function close(h) M.onNavigation(h or hub,false) end
function state(value) assert(enabled==value and on.checked==value and off.checked==not value) end
'''

CASES = {
    'matches the adjacent Gameplay row, uses fresh on/off controls and native style': r'''
        open();state(true)
        for _,w in ipairs({label,bg,box}) do assert(w.Slot.Row==35 and w.Slot.RowSpan==2) end
        assert(label.Slot.Column==0 and label.Slot.Padding.Right==30 and label.Slot.VerticalAlignment==2)
        assert(label.Text.ftext=='Enable in-game chat' and label.Font=='native bold 22')
        assert(label.AutoWrapText and label.ColorAndOpacity=='ink')
        assert(bg.Brush=='settings BG' and bg.Slot.Column==1 and bg.Slot.Padding.Left==-20 and bg.Slot.Padding.Right==-20)
        assert(box.HeightOverride==60 and box.Slot.Padding.Top==20 and box.Slot.Padding.Bottom==20)
        assert(on.Slot.Padding.Right==20 and off.Slot.Padding.Right==0)
        for _,w in ipairs({on,off}) do
            assert(not w.native and w.kind==toggleClass and w.Slot.Size.SizeRule==1)
            local text=w:GetContent():GetChildAt(0)
            assert(text.Text.ftext==(w==on and 'ON' or 'OFF'))
            assert(text.Font=='native extra bold' and text.ColorAndOpacity=='white')
            assert(text.Slot.Alignment.X==0.5 and text.Slot.Anchors.Minimum.Y==0.5 and text.Slot.AutoSize)
        end
        assert(#changes==0 and #logs==0)
    ''',
    'disabled on entry, repeated click, switch both ways, no idle writes': r'''
        enabled=false;open();state(false)
        off.checked=false;M.tick();state(false);assert(#changes==0)
        on.checked=true;M.tick();state(true);assert(changes[1]==true)
        local before=writes
        for _=1,100 do M.tick() end
        assert(writes==before and #changes==1)
        off.checked=true;M.tick();state(false);assert(changes[2]==false)
    ''',
    'close flushes the last click once and stops all further polling': r'''
        for _=1,30 do M.tick() end
        assert(reads==0)
        open();off.checked=true;close();close();state(false)
        local before=reads
        for _=1,30 do M.tick() end
        assert(reads==before and #changes==1)
    ''',
    'open notifications, repeated visits and pooled hub across travel are idempotent': r'''
        open();local count=created
        off.checked=true;open();state(false)
        close();open();M.reset();open()
        assert(created==count and #changes==1);state(false)
    ''',
    'a partial grid rebuild restores the row in paint order without replacing native slots': r'''
        open();local count=created;close()
        bg:RemoveFromParent();open();state(true)
        assert(created==count and bg.Brush=='settings BG' and box:GetContent()==strip)
        assert(hub.GraphicsDivider.Slot.Row==50 and hub.TextBlockAbilitiesVisual.Slot.Row==33)
    ''',
    'changed control identity cancels a pending read': r'''
        open();strip.children[2]=hub.StrikeIndicatorsOff
        hub.StrikeIndicatorsOff.checked=true;M.tick()
        assert(#changes==0 and hub.StrikeIndicatorsOff.checked)
    ''',
    'language changes refresh native captions and OSPlus label without rebuilding': r'''
        open();local count=created
        translation='Ativar chat na partida'
        hub.yes.Text=FText('LIGADO');hub.no.Text=FText('DESLIGADO');localeChanged();M.tick()
        assert(created==count and label.Text.ftext==translation)
        assert(on:GetContent():GetChildAt(0).Text.ftext=='LIGADO' and off:GetContent():GetChildAt(0).Text.ftext=='DESLIGADO')
    ''',
    'save rejection restores the previous selection with no retry loop': r'''
        open();failSave=true;off.checked=true;M.tick();M.tick();state(true)
        failSave=false;declined=true;off.checked=true;M.tick();state(true)
        assert(#changes==2 and #logs==1)
    ''',
    'stale close cannot stop a different active menu and travel rejects pending clicks': r'''
        open();local newer=makeHub('Other');open(newer);close(hub)
        off.checked=true;M.tick();state(false)
        on.checked=true;M.reset();M.tick();assert(#changes==1)
    ''',
    'replacement at same path cannot submit from the previous owner': r'''
        open();off.checked=true;local replacement=makeHub('Settings')
        M.tick();assert(#changes==0);open(replacement);state(true)
    ''',
    'foreign, pending kill and stale worlds cannot own the controls': r'''
        hub.pc.remote=true;M.onNavigation(hub,true);assert(created==0)
        hub.pc.remote=false;open();off.checked=true;hub.dead=true;M.tick()
        hub.dead=false;open();off.checked=true;viewport.world=nil;M.tick()
        assert(#changes==0)
    ''',
    'a conflicting grid slot leaves the other mod untouched': r'''
        hub.GraphicsDivider.Slot.Row=36;M.onNavigation(hub,true)
        assert(#hub.BigMainGrid.children==4 and #logs==1 and hub.GraphicsDivider.Slot.Row==36)
    ''',
    'missing style source or partial attachment leaves no half-row, next open recovers': r'''
        local source=hub.StrikeIndicatorsOff;hub.StrikeIndicatorsOff=nil;M.onNavigation(hub,true)
        assert(#hub.BigMainGrid.children==4)
        hub.StrikeIndicatorsOff=source;failColumn=1;M.onNavigation(hub,true)
        assert(#hub.BigMainGrid.children==4);failColumn=nil;open();state(true)
    ''',
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=ROOT / 'mod/OSPlus/scripts/chat.lua')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    raw = args.source.read_bytes()
    results = []
    for name, case in CASES.items():
        try:
            lua = LuaRuntime(unpack_returned_tuples=True)
            lua.execute(SETUP)
            lua.globals().M = lua.execute(raw.decode('utf-8-sig')).settings
            lua.execute('init()')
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
