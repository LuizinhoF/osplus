"""Check the public Setup entry and Back route across real storage and both UI adapters."""
from pathlib import Path
import ast
import json
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

scripts = ROOT/'mod/OSPlus/scripts'
# Reuse only the disposable party, files and widget doubles, not the test runner.
tree = ast.parse(Path(__file__).with_name('practice_preset_ui_fixtures.py').read_text(encoding='utf8'))
harness, = (ast.literal_eval(n.value) for n in tree.body
            if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='HARNESS')

flow = r'''
package.loaded.practice_preset_ui=presets
w.SetupPendingAction=0;w.BotPendingAction=0;w.SequencePendingAction=0
w.ScenarioPendingAction=0;w.OverlayPendingAction=0
function w:OSPlus_Navigate(kind) self.ActiveKind=kind end
function w:OSPlus_SetSetupState() end
function w:OSPlus_SetSetupRow() end
function w:OSPlus_SetSetupBotControls() end
function w:OSPlus_SetBackAvailable(v)self.OverlayCanBack=v end
function p.scenarioGeneration()return generation end
function w:OSPlus_SetScenarioState() end
function p.setupGeneration()return generation end
ss.roster[1].name="Player";ss.roster[1].level=1;ss.roster[1].maxLevel=10
cards()
w.ActiveKind=3
local adapter=setup.new(p)
local function send(action,revision)
    w.OverlayPendingRevision=revision or 10
    w.OverlayBackKind=w.ActiveKind
    w.OverlayPendingAction=action or 0
    adapter:tick(ctx,w,false,pt)
    assert(w.OverlayPendingAction==0)
end
for i=1,19 do layout.name=('Séries %02d'):format(i);addSave(layout) end
send()
if origin==6 then w:OSPlus_Navigate(6);send()end
send(15)
assert(w.ActiveKind==8 and w.OverlayBrowsing and w.OverlayCanBack and sc.paused,status or logged)
assert(#library.rows==6 and library.rows[1].name=='Séries 19')
local opened=0
local realOpen=io.open
io.open=function(...)opened=opened+1;return realOpen(...)end
for i=1,200 do send()end
assert(opened==0 and paintsBrowse==1)
search='series'; w.OverlayLibraryQueryRevision=1; send(35)
assert(w.OverlayBrowsing)
send(17)
assert(library.rows[1].name=='Séries 13' and library.prev and library.next)
assert(opened==0)
send(36)
assert(w.ActiveKind==8 and not w.OverlayBrowsing and input=='Séries 12',logged)
send(33)
assert(view.cancel and not view.load)
send(28,9)
assert(view.cancel)
send(28)
assert(not view.cancel and not w.OverlayBrowsing and w.ActiveKind==8)
send(28)
assert(w.OverlayBrowsing and search=='series' and library.rows[2].name=='Séries 12')
send(28)
assert(w.ActiveKind==origin)
if origin==6 then send(28);assert(w.ActiveKind==3)end
-- A tab has no parent, but the selected row and its destructive
-- confirmation both retain their own Back step inside Saved.
send(43)
assert(w.ActiveKind==7 and not w.OverlayCanBack)
send(44)
assert(w.ActiveKind==8 and w.OverlayBrowsing and not w.OverlayCanBack)
send(28)
assert(w.ActiveKind==8 and w.OverlayBrowsing and not w.OverlayCanBack)
send(35)
assert(w.ActiveKind==8 and not w.OverlayBrowsing and w.OverlayCanBack)
send(41)
assert(w.ActiveKind==8 and not w.OverlayBrowsing and w.OverlayCanBack)
send(33)
assert(view.cancel and w.OverlayCanBack)
send(28)
assert(not view.cancel and not w.OverlayBrowsing and w.OverlayCanBack)
send(28)
assert(w.ActiveKind==8 and w.OverlayBrowsing and not w.OverlayCanBack)
send(42)
assert(w.ActiveKind==6 and not w.OverlayCanBack)
send(44)
assert(w.ActiveKind==8 and w.OverlayBrowsing and not w.OverlayCanBack)
send(41)
assert(w.ActiveKind==3 and not w.OverlayCanBack and sc.paused and loads==0 and writes==0)
-- A delayed Saved click must not reset a non-tab child's return path.
send(15)
send(35)
send(44)
send(28)
assert(w.OverlayBrowsing and w.OverlayCanBack)
send(28)
assert(w.ActiveKind==3 and not w.OverlayCanBack)
send(15)
assert(library.rows[1].name=='Séries 19' and search=='')
send(35)
ctx.host=false;send(33)
assert(not w.IsOpen and writes==0 and loads==0)
'''
cases=[]
for pt in (False,True):
    for origin in (3,6):
        with tempfile.TemporaryDirectory() as folder:
            lua=LuaRuntime()
            g=lua.globals()
            g.TMP=Path(folder).as_posix()
            lua.execute('os.getenv=function()return nil end')
            def load_module(name):
                return lua.execute((scripts/(name+'.lua')).read_text(encoding='utf-8-sig'))
            g.codec=load_module('practice_presets')
            lua.execute(harness)
            g.package.loaded.practice_setup_share=load_module('practice_setup_share')
            g.presets=load_module('practice_preset_ui')
            g.setup=load_module('practice_setup_ui')
            g.pt,g.origin=pt,origin
            lua.execute(flow)
            cases.append([pt,origin])
print(json.dumps(dict(total=len(cases),passed=len(cases),cases=cases)))
