"""Exercise the actual orb timer closure, including native game-time pulse gates."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/local_practice_orbs.lua'
SOURCE = PATH.read_text(encoding='utf-8')
SETUP = r'''
registrations=0; engineCalls=0; asyncCalls=0; now=0; paused=false
H={GetGameViewportClient=function()return VIEWPORT end,GetGameplayStatics=function()return {
 GetTimeSeconds=function()engineCalls=engineCalls+1;if clockAction then clockAction()end;return now end,
 IsGamePaused=function()return paused end
}end}
function require(name) if name=='UEHelpers' then return H end;error('absent optional module')end
function LoopInGameThreadWithDelay(delay,fn)
 registrations=registrations+1
 if delay==1 then assert(registrations==1);visualTimer=fn else assert(delay==250 and registrations==2);timer=fn end
end
function ExecuteInGameThread()asyncCalls=asyncCalls+1;error('unsafe deferred registration')end
function ExecuteWithDelay()asyncCalls=asyncCalls+1;error('unsafe async timer')end
function cell(fn,name,value,set)
 for i=1,100 do local key,old=debug.getupvalue(fn,i);if not key then break end
  if key==name then if set then debug.setupvalue(fn,i,value)end;return old end
 end
 error('missing closure upvalue '..name)
end
function put(fn,name,value)return cell(fn,name,value,true)end
function get(fn,name)return cell(fn,name,nil,false)end
function installSession()
 WORLD={alive=true,IsValid=function(self)return self.alive end,GetAddress=function()return 10 end,GetFullName=function()return 'World test'end}
 VIEWPORT={alive=true,IsValid=function(self)return self.alive end,GetWorld=function()return WORLD end}
 s={epoch=1,active=true,world=10,worldName='World test',nextDue=12,
  getContext=function()contextCalls=contextCalls+1;return WORLD end}
 contextCalls=0; pulses=0; failures=0; visuals={}
 put(timer,'nativeValidity',function()return function(o)return o~=nil and o:IsValid()end end)
 put(timer,'session',s)
 actualPulse=get(timer,'pulse')
 put(timer,'pulse',function(epoch)assert(epoch==s.epoch);pulses=pulses+1;s.nextDue=now+15 end)
 put(timer,'fail',function(err,epoch)failures=failures+1;lastError=err;assert(epoch==s.epoch);s.active=false end)
 put(visualTimer,'startScaleVisual',function(epoch,index,address,name)visuals[#visuals+1]={epoch,index,address,name}end)
end
'''

CASES = {
 'fixed_registrations_inactive_no_engine_work': '''for i=1,300 do visualTimer();timer()end;assert(registrations==2 and engineCalls==0 and asyncCalls==0)''',
 'waits_for_native_game_time': '''installSession();now=11;timer();assert(pulses==0 and contextCalls==0)''',
 'idle_poll_never_acquires_action_context': '''installSession();now=11;for i=1,100 do timer()end;assert(engineCalls==100 and contextCalls==0 and pulses==0)''',
 'due_pulse_once': '''installSession();now=12;timer();timer();assert(pulses==1 and s.nextDue==27 and asyncCalls==0)''',
 'stalled_game_does_not_catch_up_burst': '''installSession();now=1000;timer();assert(pulses==1 and s.nextDue==1015)''',
 'clock_failure_stops_epoch': '''installSession();now=0/0;timer();timer();assert(failures==1 and engineCalls==1)''',
 'changed_world_rejected': '''installSession();WORLD.GetAddress=function()return 11 end;timer();assert(failures==1 and engineCalls==0)''',
 'viewport_cancellation_no_engine_work': '''installSession();VIEWPORT.GetWorld=function()s.active=false;return WORLD end;timer();assert(engineCalls==0 and failures==0)''',
 'invalid_viewport_stops_epoch': '''installSession();VIEWPORT.alive=false;timer();assert(failures==1 and engineCalls==0 and contextCalls==0)''',
 'invalid_world_stops_epoch': '''installSession();WORLD.alive=false;timer();assert(failures==1 and engineCalls==0 and contextCalls==0)''',
 'changed_world_name_rejected': '''installSession();WORLD.GetFullName=function()return 'World replaced'end;timer();assert(failures==1 and engineCalls==0)''',
 'pulse_error_is_contained': '''installSession();put(timer,'pulse',function()error('pulse fault')end);now=12;timer();assert(failures==1)''',
 'stale_visual_epoch_discarded': '''installSession();put(visualTimer,'visualQueue',{[1]={epoch=0,index=1,address=3,name='old'}});visualTimer();assert(#visuals==0)''',
 'visuals_wait_until_next_pass': '''installSession();put(timer,'pulse',function()get(visualTimer,'visualQueue')[1]={epoch=1,index=1,address=3,name='new'};s.nextDue=now+15 end);now=12;visualTimer();timer();assert(#visuals==0);visualTimer();assert(#visuals==1)''',
 'visual_reentry_waits_next_pass': '''installSession();put(visualTimer,'visualQueue',{[1]={epoch=1,index=1,address=3,name='first'}});put(visualTimer,'startScaleVisual',function(...)visuals[#visuals+1]={...};get(visualTimer,'visualQueue')[2]={epoch=1,index=2,address=4,name='second'}end);visualTimer();assert(#visuals==1);visualTimer();assert(#visuals==2)''',
 'inactive_clears_pending_visuals': '''installSession();put(visualTimer,'visualQueue',{[1]={epoch=1,index=1,address=3,name='old'}});s.active=false;visualTimer();s.active=true;visualTimer();assert(#visuals==0)''',
 'visual_error_contained': '''installSession();put(visualTimer,'visualQueue',{[1]={epoch=1,index=1,address=3,name='orb'}});put(visualTimer,'startScaleVisual',function()error('visual fault')end);visualTimer();assert(failures==1 and engineCalls==0)''',
 'empty_visual_frame_does_no_engine_work': '''installSession();for i=1,300 do visualTimer()end;assert(contextCalls==0 and engineCalls==0)''',
 'actual_pulse_honors_pause': '''installPulse();now=12;paused=true;timer();assert(not s.pulses and s.nextDue==12 and failures==0)''',
 'actual_pulse_uses_current_time_for_next_due': '''installPulse();now=1000;timer();assert(s.pulses==1 and s.nextDue==1015 and failures==0)''',
 'actual_pulse_does_not_repeat_same_time': '''installPulse();now=12;timer();timer();assert(s.pulses==1 and s.nextDue==27)''',
 'actual_pulse_native_pool_takes_over': '''installPulse();put(actualPulse,'nativePools',function()return true end);M.stop=function()s.active=false end;now=12;timer();assert(not s.active and s.nativeManaged and not s.pulses)''',
 'actual_due_pulse_requires_fresh_admission': '''installPulse();now=11;timer();assert(contextCalls==0);now=12;timer();assert(contextCalls==1 and s.pulses==1)''',
 'actual_due_pulse_rejects_changed_role': '''installPulse();now=11;timer();put(actualPulse,'current',function()contextCalls=contextCalls+1;error('role revoked')end);now=12;timer();assert(contextCalls==1 and failures==1 and not s.pulses)''',
 'actual_due_pulse_rejects_changed_world_after_clock': '''installPulse();clockAction=function()WORLD.GetAddress=function()return 11 end end;now=12;timer();assert(contextCalls==1 and failures==1 and not s.pulses)''',
 'actual_pulse_cancelled_during_clock_read': '''installPulse();clockAction=function()s.active=false end;now=12;timer();assert(contextCalls==0 and not s.pulses and failures==0)''',
}
PULSE_SETUP = r'''
function installPulse()
 installSession();put(timer,'pulse',actualPulse)
 s.settings={normal=0,goalie=0,interval=15};s.tags={'a','b','c','d'}
 s.alive=0;s.aliveByTeam={0,0,0};s.slots={}
 local gm={PowerUpSpawnTag='a',GoaliePowerUpSpawnTag='b',TeamOnePowerUpTag='c',TeamTwoPowerUpTag='d'}
 put(actualPulse,'nativeValidity',function()return function()return true end end)
 put(actualPulse,'current',function()contextCalls=contextCalls+1;assert(WORLD:GetAddress()==s.world,'world changed');return WORLD,{},gm,{}end)
 put(actualPulse,'nativePools',function()return false end)
 put(actualPulse,'terrainLevel',function()end)
 put(actualPulse,'settings',function()return s.settings end)
 put(actualPulse,'orbClass',function()return {}end)
 put(actualPulse,'recount',function()end)
 put(actualPulse,'log',function()end)
 function StaticFindObject()return {}end
end
'''

results = []
for name, code in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(SETUP)
    lua.globals().M = lua.execute(SOURCE)
    lua.execute(PULSE_SETUP)
    try:
        lua.execute(code)
        results.append({'name': name, 'passed': True})
    except Exception as exc:
        results.append({'name': name, 'passed': False, 'error': str(exc)})
result = {'sourceSha256': hashlib.sha256(SOURCE.encode()).hexdigest(),
          'passed': sum(x['passed'] for x in results), 'total': len(results), 'cases': results}
print(json.dumps(result, indent=2))
sys.exit(0 if result['passed'] == result['total'] else 1)
