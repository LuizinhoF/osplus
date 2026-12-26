"""Exercise production polling/IPC with isolated Lua schedulers and memory-only IO.

This checks scheduling and recovery, not Unreal rendering or native thread safety.
No game, sidecar, shell command, or real IPC file is used by the Lua harness.
"""
from pathlib import Path
import argparse
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime


SETUP = r'''
NOW=0; THREAD='init'; FILES={}; WRITES={}; READS={}; COMMANDS={}
EVENTS={}; COUNTS={}; FAIL={}; FILEFAIL={}; WRONG_THREAD={}; ESCAPED={}
LOOPS={game={},async={}}; REGISTRATIONS=0; DEFERRED={}; MAP_HOOKS={}
local epoch=1700000000
os.getenv=function(name) if name=='LOCALAPPDATA' then return 'fixture' end end
os.time=function()return epoch+math.floor(NOW/1000)end
os.date=function()return 'fixture time'end
print=function()end
os.execute=function()error("unexpected shell launch")end
package.loadlib=function(path,entry)
    if path~=[[.\ue4ss\Mods\OSPlus\sidecar\OSPlusLaunch.dll]] then return nil end
    return function(ok)
        COMMANDS[#COMMANDS+1]={command=entry,time=NOW,heartbeat=FILES[CONFIG.HEARTBEAT_FILE],
                               outbox=FILES[CONFIG.OUTBOX_FILE]}
        return ok
    end
end
io.open=function(path,mode)
    mode=mode or 'r'
    mode=mode:gsub('b','')
    if (FILEFAIL[path] or 0)>0 then
        FILEFAIL[path]=FILEFAIL[path]-1
        error('injected file failure: '..path)
    end
    if mode=='r' and FILES[path]==nil then return nil end
    if mode=='w' then FILES[path]='' end
    if mode=='a' then FILES[path]=FILES[path] or '' end
    local handle={}
    function handle:read(format)
        assert(format=='*a' or format==4097)
        READS[#READS+1]={path=path,thread=THREAD,time=NOW}
        return FILES[path]
    end
    function handle:write(value)
        value=tostring(value);FILES[path]=(FILES[path] or '')..value
        WRITES[#WRITES+1]={path=path,value=value,thread=THREAD,time=NOW}
        return self
    end
    function handle:close()return true end
    return handle
end
os.remove=function(path)FILES[path]=nil;return true end
os.rename=function(src,dst)
    if not FILES[src] or FILES[dst] or FAIL[dst] then return nil,'move failed' end
    FILES[dst],FILES[src]=FILES[src],nil
    return true
end

local function register(kind,delay,fn)
    assert(type(delay)=='number' and delay>0 and type(fn)=='function')
    REGISTRATIONS=REGISTRATIONS+1
    local action={fn=fn,delay=delay,due=NOW+delay,active=true}
    table.insert(LOOPS[kind],action)
    return REGISTRATIONS
end
function LoopAsync(delay,fn)return register('async',delay,fn)end
function LoopInGameThreadWithDelay(delay,fn)return register('game',delay,fn)end
function ExecuteInGameThread(fn)
    REGISTRATIONS=REGISTRATIONS+1
    DEFERRED[#DEFERRED+1]=fn
end
function RegisterLoadMapPostHook(fn)MAP_HOOKS[#MAP_HOOKS+1]=fn end

-- Time advances independently for each scheduler. A paused game queue never
-- runs while the async queue advances, matching a loading/focus stall.
function advance(duration,game,async)
    local deadline=NOW+duration
    while true do
        local nextTime,nextAction,nextKind=nil,nil,nil
        for _,kind in ipairs({'game','async'}) do
            if (kind=='game' and game) or (kind=='async' and async) then
                for _,action in ipairs(LOOPS[kind]) do
                    local due=math.max(NOW,action.due)
                    if action.active and due<=deadline and (not nextTime or due<nextTime) then
                        nextTime,nextAction,nextKind=due,action,kind
                    end
                end
            end
        end
        if not nextAction then break end
        NOW=nextTime;THREAD=nextKind
        local ok,result=pcall(nextAction.fn)
        if not ok then ESCAPED[#ESCAPED+1]={thread=THREAD,error=tostring(result)} end
        -- Pinned UE4SS ignores a game-loop return value; async true stops.
        if nextKind=='async' and result==true then nextAction.active=false end
        nextAction.due=NOW+nextAction.delay
        if nextKind=='game' then
            local queued=DEFERRED;DEFERRED={}
            for _,fn in ipairs(queued) do
                local worked,err=pcall(fn)
                if not worked then ESCAPED[#ESCAPED+1]={thread=THREAD,error=tostring(err)} end
            end
        end
    end
    NOW=deadline;THREAD='test'
end

function engine(name,...)
    COUNTS[name]=(COUNTS[name] or 0)+1
    EVENTS[#EVENTS+1]={name=name,thread=THREAD,time=NOW,args={...}}
    if THREAD~='init' and THREAD~='game' then WRONG_THREAD[#WRONG_THREAD+1]=name end
    if (FAIL[name] or 0)>0 then
        FAIL[name]=FAIL[name]-1;error('injected handler failure: '..name)
    end
end
function method(name)return function(...)return engine(name,...)end end
CHAT={init=method('chat.init'),reset=method('chat.reset'),onMapLoaded=method('chat.map'),
    isEnabled=function()return CHAT.enabled end,
    setEnabled=function(value)CHAT.enabled=value;return true end,
    tickMatchProbe=method('chat.probe'),pollPending=method('chat.input'),
    addMessage=method('chat.message'),setPresence=method('chat.presence')}
UPDATE={init=method('update.init'),reset=method('update.reset'),onMapLoaded=method('update.map'),
    onUpdateAvailable=method('update.available'),onMatchCompleted=method('update.match')}
package.preload.chat=function()return CHAT end
SETTINGS={init=method('settings.init'),tick=method('settings.tick'),
    onNavigation=method('settings.nav'),reset=method('settings.reset')}
CHAT.settings=SETTINGS
package.preload.update_notification=function()return UPDATE end
package.preload.localization=function()return {init=method('locale.init'),tick=method('locale.tick')}end
package.preload.profile=function()return {init=method('profile.init'),tick=method('profile.tick')}end
package.preload.emote_loadout=function()return {init=method('emotes.init')}end
package.preload.assets=function()
    return {initUIAudio=method('audio.init'),prepareUI=function()
        engine('audio.prepare')
        return COUNTS['audio.prepare']==13
    end}
end
package.preload.identity=function()return {}end
package.preload.utils=function()return {}end
package.preload.log=function()return {log=function()end}end

function receive(message)
    FILES[CONFIG.INBOX_FILE]=(FILES[CONFIG.INBOX_FILE] or '')..JSON.encode(message)..'\n'
end
function events(name)
    local found={}
    for _,event in ipairs(EVENTS)do if event.name==name then found[#found+1]=event end end
    return found
end
function heartbeatWrites()
    local found={}
    for _,write in ipairs(WRITES)do
        if write.path==CONFIG.HEARTBEAT_FILE then found[#found+1]=write end
    end
    return found
end
function steady()
    assert(#WRONG_THREAD==0,'engine-facing work escaped the game scheduler')
    assert(#ESCAPED==0,'a Lua error escaped a polling callback')
    assert(REGISTRATIONS==INITIAL_REGISTRATIONS,'polling registered additional callbacks')
    assert(#DEFERRED==0,'polling left deferred engine work queued')
end
'''


CASES = {
    'preferences default on and persist independent choices outside the game': r'''
        THREAD="game"
        local path=CONFIG.LOG_DIR..[[\preferences.json]]
        assert(CHAT.enabled and events("emotes.init")[1].args[1]==true and not FILES[path])
        CHAT.onSettingsNavigation("menu",true)
        assert(#events("settings.nav")==1 and SETTINGS.isEnabled())
        SETTINGS.onChanged(false)
        local choices=JSON.decode(FILES[path])
        assert(not SETTINGS.isEnabled() and choices.matchChat==false and choices.osplusEmotes)
        require("emote_loadout").onViewChanged(false)
        SETTINGS.onChanged(true)
        choices=JSON.decode(FILES[path])
        assert(choices.matchChat==true and choices.osplusEmotes==false)
        assert(not FILES[path..".pending"] and not FILES[path..".previous"])
        for _,cb in ipairs(MAP_HOOKS) do cb() end
        assert(#events("settings.reset")==1 and SETTINGS.isEnabled())
        steady()
    ''',
    'new game restores opt outs before entering the map': r'''
        assert(not SETTINGS.isEnabled() and events("emotes.init")[1].args[1]==false)
        assert(#events("settings.init")==1 and #events("chat.init")==1)
        advance(60,true,false)
        assert(#events("settings.tick")>0)
        steady()
    ''',
    'preferences handle interrupted writes and invalid data without blocking opt out': r'''
        local path=CONFIG.LOG_DIR..[[\preferences.json]]
        local prefs=require("config")
        FILES[path..".previous"]='{"matchChat":false,"osplusEmotes":"bad"}'
        local saved=prefs.loadPreferences()
        assert(not saved.matchChat and saved.osplusEmotes)
        FILES[path..".previous"]=nil
        FILES[path]="{broken"
        assert(prefs.loadPreferences().matchChat)
        assert(prefs.setPreference("osplusEmotes",false))
        local prior=FILES[path]
        local rename=os.rename
        os.rename=function(a,b)
            if a==path..".pending" then return nil,"in use" end
            return rename(a,b)
        end
        SETTINGS.onChanged(false)
        assert(not CHAT.enabled and prior==FILES[path] and not FILES[path..".pending"])
    ''',
    'audio prewarm shares the game scheduler across Home visits until complete': r'''
        assert(#events('audio.init')==1)
        advance(1000,true,true);assert(#events('audio.prepare')==0)
        UPDATE.homeHubActive=true;advance(90,true,true)
        local before=#events('audio.prepare');assert(before>0 and before<=3)
        UPDATE.homeHubActive=false;advance(1000,true,true)
        assert(#events('audio.prepare')==before)
        UPDATE.homeHubActive=true;advance(CONFIG.HEARTBEAT_INTERVAL_MS,true,true)
        assert(#events('audio.prepare')==13)
        assert(#events('chat.probe')>100 and #heartbeatWrites()>1)
        steady()
    ''',
    'startup heartbeat is written before the sidecar launch': r'''
        local writes=heartbeatWrites()
        assert(#writes==1 and writes[1].thread=='init')
        assert(#COMMANDS==2 and COMMANDS[1].command=='Prepare' and COMMANDS[2].command=='StartSidecar')
        assert(tonumber(COMMANDS[2].heartbeat)==os.time(), 'sidecar launched without a fresh lease')
        assert(JSON.decode(COMMANDS[2].outbox).type=='room_leave', 'reused sidecar stayed in previous room')
    ''',
    'chat, presence and update inbox callbacks run on the game scheduler': r'''
        receive({type='chat',sender='Remote',text='olá <hello>',audience='team',targetTeam=1})
        receive({type='presence',members='Remote\nLocal',room='abc',presenceRevision=7,revealOpponents=false})
        receive({type='update_available',latestVersion='2.3.4',installedVersion='2.3.3',
            releaseUrl='https://example.invalid/release',assetUrl='https://example.invalid/archive'})
        advance(1000,false,true)
        assert(#events('chat.message')==0 and #events('chat.probe')==0 and IPC.inboxOffset==0)
        advance(1000,true,false)
        local messages=events('chat.message');local presence=events('chat.presence');local updates=events('update.available')
        assert(#messages==1 and #presence==1 and #updates==1)
        assert(messages[1].thread=='game' and messages[1].args[1]=='Remote')
        assert(messages[1].args[2]=='olá <hello>' and messages[1].args[3]=='team'
            and messages[1].args[4]==1 and messages[1].args[5]==true)
        assert(presence[1].args[1][1]=='Remote' and presence[1].args[1][2]=='Local')
        assert(presence[1].args[2]=='abc' and presence[1].args[3]==7 and presence[1].args[4]==false)
        assert(updates[1].args[1]=='2.3.4' and updates[1].args[2]=='2.3.3')
        for _,name in ipairs({'chat.probe','chat.input','locale.tick','profile.tick'}) do
            assert((COUNTS[name] or 0)>0,'missing periodic feature: '..name)
        end
        steady()
    ''',
    'heartbeat survives a 30-second game stall without consuming queued chat': r'''
        receive({type='chat',sender='Waiting',text='after loading'})
        local oldEvents=#EVENTS
        advance(30000,false,true)
        assert(#EVENTS==oldEvents and #READS==0 and IPC.inboxOffset==0)
        local writes=heartbeatWrites();assert(#writes>=3)
        for i=2,#writes do
            assert(writes[i].thread=='async')
            assert(writes[i].time-writes[i-1].time<20000,'sidecar lease expired during game stall')
        end
        assert(os.time()-tonumber(FILES[CONFIG.HEARTBEAT_FILE])<20)
        advance(1000,true,false)
        assert(#events('chat.message')==1 and events('chat.message')[1].args[1]=='Waiting')
        steady()
    ''',
    'inbox polling never renews the independent heartbeat': r'''
        local initial=#heartbeatWrites()
        THREAD='game'
        for i=1,1000 do IPC.poll()end
        assert(#heartbeatWrites()==initial)
        advance(10000,true,false)
        assert(#heartbeatWrites()==initial and #events('chat.probe')>0)
        steady()
    ''',
    'handler errors do not stop subsequent feature ticks or incoming messages': r'''
        for _,name in ipairs({'chat.probe','chat.input','locale.tick','profile.tick','chat.message'}) do FAIL[name]=1 end
        receive({type='chat',sender='First',text='handler fails once'})
        advance(1000,true,true)
        receive({type='chat',sender='Second',text='handler recovered'})
        advance(1000,true,true)
        for _,name in ipairs({'chat.probe','chat.input','locale.tick','profile.tick'})do
            assert((COUNTS[name] or 0)>1,'feature stopped after its exception: '..name)
        end
        local messages=events('chat.message')
        assert(#messages==2 and messages[2].args[1]=='Second')
        steady()
    ''',
    'an IPC poll exception does not escape or disable later polling': r'''
        local poll=IPC.poll;local first=true
        IPC.poll=function()
            if first then first=false;error('injected IPC poll failure')end
            return poll()
        end
        receive({type='chat',sender='Recovered',text='still received'})
        advance(1000,true,true)
        assert(#events('chat.message')==1 and (COUNTS['profile.tick'] or 0)>1)
        steady()
    ''',
    'a transient heartbeat file error does not terminate the background lease': r'''
        FILEFAIL[CONFIG.HEARTBEAT_FILE]=1
        advance(19000,false,true)
        local writes=heartbeatWrites()
        assert(#writes>=3 and writes[#writes].thread=='async')
        assert(os.time()-tonumber(FILES[CONFIG.HEARTBEAT_FILE])<10)
        assert(#events('chat.probe')==0)
        steady()
    ''',
    'repeated polling retains one game callback and one file-only background callback': r'''
        assert(#LOOPS.game==1 and #LOOPS.async==1)
        advance(60000,true,true)
        assert((COUNTS['chat.probe'] or 0)>100 and #heartbeatWrites()>2)
        for _,read in ipairs(READS) do
            if read.path==CONFIG.INBOX_FILE then assert(read.thread=='game')end
        end
        steady()
    ''',
}


def run_case(sources, case):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(SETUP)
    globals_ = lua.globals()
    for name, global_name in [('config', 'CONFIG'), ('json', 'JSON'), ('ipc', 'IPC')]:
        globals_[global_name] = lua.execute(sources[name])
        globals_.package.preload[name] = lua.eval(f'function() return {global_name} end')
    if case == CASES['new game restores opt outs before entering the map']:
        lua.execute(r'''FILES[CONFIG.LOG_DIR..[[\preferences.json]]]='{"matchChat":false,"osplusEmotes":false}' ''')
    lua.execute(sources['main'])
    lua.execute('INITIAL_REGISTRATIONS=REGISTRATIONS; THREAD="test"')
    lua.execute(case)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-dir', type=Path, default=ROOT / 'mod/OSPlus/scripts')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    raw = {name: (args.source_dir / f'{name}.lua').read_bytes()
           for name in ('main', 'ipc', 'config', 'json')}
    sources = {name: content.decode('utf-8-sig') for name, content in raw.items()}
    results = []
    for name, case in CASES.items():
        try:
            run_case(sources, case)
            results.append({'name': name, 'passed': True})
        except Exception as exc:
            results.append({'name': name, 'passed': False, 'error': str(exc)})
    receipt = {
        'source_dir': str(args.source_dir.resolve()),
        'sha256': {name: hashlib.sha256(content).hexdigest() for name, content in raw.items()},
        'passed': sum(result['passed'] for result in results),
        'total': len(results),
        'cases': results,
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(receipt, indent=2))
    return int(receipt['passed'] != receipt['total'])


if __name__ == '__main__':
    raise SystemExit(main())
