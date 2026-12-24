"""Native Practice hint ownership using the real UI module's private seams."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE = ROOT / 'mod/OSPlus/scripts/practice_ui.lua'
SETUP = r'''
objects={};serial=0;hideCalls=0;restoreCalls=0
function object(name)
 serial=serial+1
 local o={name=name,address=serial,valid=true}
 function o:IsValid()return self.valid end
 function o:GetAddress()return self.address end
 function o:GetFullName()return 'Fixture '..self.name end
 function o:GetWorld()return self.world end
 function o:GetOwningPlayer()return self.pc end
 function o:GetOuter()return self.outer end
 function o:IsA(cls)return cls==richClass end
 function o:GetVisibility()return self.visibility end
 function o:SetVisibility(v)restoreCalls=restoreCalls+1;self.visibility=v end
 objects[name]=o;return o
end
richClass=object('/Script/UMG.RichTextBlock')
world=object('world');pc=object('pc');menu=object('menu');tree=object('menu.WidgetTree');hint=object('menu.WidgetTree.PracticeModeIntoText')
menu.world=world;menu.pc=pc;menu.WidgetTree=tree;menu.PracticeModeIntoText=hint;tree.outer=menu;hint.outer=tree;hint.visibility=3
function menu:HidePracticeModeIntroText()hideCalls=hideCalls+1;if not rejectHide then self.PracticeModeIntoText.visibility=1 end end
function StaticFindObject(name)
 if name=='/Script/Engine.KismetSystemLibrary:IsValid'then return function(_,v)return v.valid end end
 return objects[name]
end
package.preload.UEHelpers=function()return {GetKismetSystemLibrary=function()return {}end}end
package.preload.practice_catalog=function()return {}end
local function find(fn,name,seen)
 seen=seen or {};if seen[fn]then return end;seen[fn]=true
 for i=1,100 do
  local n,v=debug.getupvalue(fn,i);if not n then break end
  if n==name then return v end
  if type(v)=='function'then local result=find(v,name,seen);if result then return result end end
 end
end
function seams(module)
 hide=assert(find(module.tick,'hideNativePracticeHint'))
 restore=assert(find(module.tick,'restoreNativePracticeHints'))
end
'''
CASES = {
    'native hide runs once per owned HUD':
        'hide(world,pc,menu);hide(world,pc,menu);assert(hideCalls==1 and hint.visibility==1 and restoreCalls==0)',
    'retirement restores original visibility once':
        'hide(world,pc,menu);assert(not restore(world,pc));assert(hint.visibility==3 and restoreCalls==1);restore(world,pc);assert(restoreCalls==1)',
    'already hidden native hint is not claimed':
        'hint.visibility=1;hide(world,pc,menu);assert(not restore(world,pc));assert(hideCalls==0 and restoreCalls==0 and hint.visibility==1)',
    'native visibility change wins over restoration':
        'hide(world,pc,menu);hint.visibility=0;assert(not restore(world,pc));assert(restoreCalls==0 and hint.visibility==0)',
    'wrong current world defers until pooled widget adopts new ownership':
        'hide(world,pc,menu);local newWorld=object("new-world");local newPC=object("new-pc");assert(restore(newWorld,newPC));assert(restoreCalls==0);menu.world=newWorld;menu.pc=newPC;assert(not restore(newWorld,newPC));assert(hint.visibility==3 and restoreCalls==1)',
    'different controller never receives restoration calls':
        'hide(world,pc,menu);assert(restore(world,object("other-pc")));assert(restoreCalls==0);assert(not restore(world,pc));assert(restoreCalls==1)',
    'reused hint path does not transfer ownership to new object':
        'hide(world,pc,menu);local replacement=object(hint.name);replacement.visibility=1;replacement.outer=tree;menu.PracticeModeIntoText=replacement;assert(not restore(world,pc));assert(replacement.visibility==1 and restoreCalls==0)',
    'reused HUD path does not transfer ownership to new menu':
        'hide(world,pc,menu);object(menu.name);assert(not restore(world,pc));assert(restoreCalls==0)',
    'reparented tree refuses restoration':
        'hide(world,pc,menu);tree.outer=object("different-menu");assert(not restore(world,pc));assert(restoreCalls==0)',
    'replaced native hint property refuses restoration':
        'hide(world,pc,menu);menu.PracticeModeIntoText=object("different-hint");assert(not restore(world,pc));assert(restoreCalls==0)',
    'retired object drops scalar receipt':
        'hide(world,pc,menu);hint.valid=false;assert(not restore(world,pc));assert(restoreCalls==0)',
    'failed hide cannot create an unowned restore write':
        'rejectHide=true;assert(not pcall(hide,world,pc,menu));assert(not restore(world,pc));assert(hint.visibility==3 and restoreCalls==0)',
    'foreign HUD cannot be hidden':
        'menu.pc=object("foreign-pc");assert(not pcall(hide,world,pc,menu));assert(hideCalls==0 and hint.visibility==3)',
}
results = []
for name, case in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(SETUP)
    lua.globals().module = lua.execute(SOURCE.read_text(encoding='utf-8-sig'))
    try:
        lua.execute('seams(module)\n' + case)
        results.append({'name': name, 'passed': True})
    except Exception as exc:
        results.append({'name': name, 'passed': False, 'error': str(exc)})
receipt = {'passed': sum(r['passed'] for r in results), 'total': len(results), 'cases': results}
print(json.dumps(receipt, indent=2))
raise SystemExit(0 if receipt['passed'] == receipt['total'] else 1)
