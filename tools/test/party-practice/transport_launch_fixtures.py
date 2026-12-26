"""Exercise the public shell-free launcher and legacy diagnostics without starting a process."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

source = (ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice.lua').read_text(encoding='utf8')
launcher = source[source.index('local function prepareLauncher()'):source.index('local function stopMovement()')]
cases = []
for signal in ('', 'WINEPREFIX', 'STEAM_COMPAT_DATA_PATH', 'STEAM_COMPAT_CLIENT_INSTALL_PATH'):
    for nested in ('flat', 'nested', 'runtime-cwd'):
        base = ('./ue4ss/' if nested=='nested' else './') + 'Mods/OSPlusPartyPractice/'
        for failure in ('', 'missing', 'prepare', 'context', 'launch', 'revision'):
            lua = LuaRuntime()
            parent = nested=='runtime-cwd'
            win = r'%CD%\..' if parent else '%CD%'
            lua.globals().shipping = ('../' if parent else './')+'OmegaStrikers-Win64-Shipping.exe'
            g = lua.globals()
            g.signal, g.base, g.failure = signal, base, failure
            lua.execute(r'''
                M={diagnostics=true}
                package.loadlib=function() return nil end
                state={revision=failure=='revision' and 0 or 98762134}
                calls={}
                function log() end
                function os.getenv(name) if name==signal then return 'path (test) & 1' end end
                function io.open(path,mode)
                    if path==shipping then return {close=function()end} end
                    local leaf=signal=='' and 'launch_hidden.vbs' or 'native/party_practice_transport.exe'
                    if failure~='missing' and path==base..leaf and mode=='rb' then return {close=function()end}end
                end
                function os.execute(line)
                    calls[#calls+1]=line
                    if failure=='prepare' or failure=='launch' and #calls==2 then return nil,'exit',1 end
                    return true
                end
                function writeContext()assert(#calls==1);return failure~='context'end
            ''' + launcher + '\nlaunch=launchHelper')
            ok, reason = lua.eval("function() local ok,err=pcall(launch);return ok,err end")()
            assert ok == (not failure), (signal, base, failure, reason)
            assert bool(g.helperLaunched) == ok
            if ok:
                g.launch()
                assert len(g.calls) == 2
                if not signal:
                    assert g.calls[1] == f'wscript.exe "{base}launch_hidden.vbs" prepare'
                    assert g.calls[2] == f'wscript.exe "{base}launch_hidden.vbs" run 98762134'
                else:
                    profile = r'%LOCALAPPDATA%\OSPlus\PartyPractice'
                    native = '%CD%\\' + base[2:].replace('/', '\\') + 'native'
                    assert g.calls[1] == f'if not exist "{profile}" mkdir "{profile}"'
                    assert g.calls[2] == (
                        rf'start "" /D "{native}" "{native}\party_practice_transport.exe" --run'
                        rf' --dll "{win}\..\..\..\Engine\Binaries\ThirdParty\Steamworks\Steamv153\Win64\steam_api64.dll"'
                        rf' --game-exe "{win}\OmegaStrikers-Win64-Shipping.exe"'
                        rf' --context "{profile}\context.txt" --status "{profile}\status.txt" --revision 98762134')
            else:
                assert len(g.calls) == (0 if failure=='missing' else 2 if failure=='launch' else 1)
            cases.append([signal or 'windows', nested, failure or 'success'])
for layout in ('flat', 'nested'):
    for failure in ('', 'missing', 'prepare', 'context', 'revision', 'open', 'write', 'close', 'launch'):
        lua = LuaRuntime()
        g = lua.globals()
        g.failure = failure
        g.dll = (r'.\ue4ss' if layout == 'nested' else '.') + r'\Mods\OSPlus\sidecar\OSPlusLaunch.dll'
        lua.execute(r'''
            M={};DATA='fixture';state={revision=failure=='revision' and 0 or 98762134}
            calls=0;prepared=0;commands=0
            function log() end
            function os.execute() commands=commands+1;error("shell launched") end
            function package.loadlib(path,name)
                if failure=='missing' or path~=dll then return nil end
                if name=='Prepare' then return function(ok)
                    prepared=prepared+1;return failure~='prepare' and ok
                end end
                assert(name=='StartPractice')
                return function(ok)
                    calls=calls+1
                    assert(closed and revision==tostring(state.revision))
                    return failure~='launch' and ok
                end
            end
            function io.open(path,mode)
                assert(path==DATA..'/launch-revision.txt' and mode=='wb')
                if failure=='open' then return nil end
                closed=false
                return {write=function(_,r)revision=r;return failure~='write'end,
                    close=function()closed=true;return failure~='close'end}
            end
            function writeContext()assert(prepared==1);return failure~='context'end
        ''' + launcher + '\nlaunch=launchHelper')
        ok, reason = lua.eval("function()local ok,why=pcall(launch);return ok,why end")()
        assert ok == (not failure) and bool(g.helperLaunched)==ok, (layout, failure, reason)
        assert g.commands == 0 and g.calls == int(failure in ('', 'launch'))
        if ok:
            lua.execute('launch();helperLaunched=false;state.revision=98762135;launch()')
            assert g.calls == 2 and g.prepared == 1 and g.revision == '98762135'
        cases.append(['native', layout, failure or 'success'])
print(json.dumps(dict(total=len(cases), passed=len(cases), cases=cases)))
