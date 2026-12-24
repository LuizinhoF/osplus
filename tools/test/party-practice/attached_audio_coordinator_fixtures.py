"""Actual audio/VFX modules preserve their distinct native event boundaries."""
import hashlib
import json
from effects_helper_fixtures import LuaRuntime, SOURCE
from effects_attached_tails_fixtures import SETUP as TAIL_SETUP
from actor_audio_coordinator_fixtures import SETUP as AUDIO_SETUP, AUDIO, RECIPES

HOOKS=r'''
-- UE4SS RegisterHook admits independent callbacks for the same function.
function RegisterHook(path,callback)
 registrationCount[path]=(registrationCount[path]or 0)+1
 local previous=hooks[path]
 hooks[path]=function(...)if previous then previous(...)end;callback(...)end
end
function makoCast(a)
 a=a or tail('mako_drumroll')
 hooks[TAILS.mako_drumroll..':ReceiveBeginPlay'](a)
 -- Native GA applies the size buff after HV Begin, before channel POST.
 a.fixtureBuffApplied=true;tailFire('mako_drumroll',a);return a
end
'''
CASES={
 'Mako audio starts at HV Begin and VFX follows post-buff channel return':r'''
  wallStarted();local a=tail('mako_drumroll')
  hooks[TAILS.mako_drumroll..':ReceiveBeginPlay'](a)
  assert(#audioCalls==1 and #tailSpawns==0)
  a.fixtureBuffApplied=true
  tailBoundary=function(stage)if stage=='spawn' then assert(a.fixtureBuffApplied)end end
  tailFire('mako_drumroll',a)
  assert(#tailSpawns==1 and #tailScales==1 and #audioCalls==1 and audioCalls[1].emitter==PAWN)
  assert(M.status().actorAudioLoops==1 and M.status().visualComponentsCreated==1)
  a.destroying=true;hooks[TAILS.mako_drumroll..':ReceiveDestroyed'](a)
  assert(#audioCalls==2 and audioCalls[2].stop and M.status().actorAudioLoops==0)
 ''',
 'Octavia repeated pulse actor events cannot duplicate either emission':r'''
  wallStarted();local a=tail('octavia_bassdrop');tailFire('octavia_bassdrop',a);tailFire('octavia_bassdrop',a)
  assert(#tailSpawns==1 and #audioCalls==1 and audioCalls[1].emitter==PAWN and M.status().actorAudioLoops==0)
 ''',
 'missing VFX template leaves independent native Mako audio intact':r'''
  wallStarted();tailMissing=true;makoCast()
  assert(#tailSpawns==0 and #audioCalls==1 and M.status().actorAudioLoops==1)
 ''',
 'Stop from channel visual callback retires the earlier Begin audio loop':r'''
  wallStarted();tailBoundary=function(stage)if stage=='spawn'then M.stop('interrupted visual')end end
  makoCast();assert(#tailSpawns==1 and #audioCalls==2 and audioCalls[2].stop and not M.status().active)
 ''',
 'closed menu idle path has no scanning or logging after grouped casts':r'''
  wallStarted();makoCast();tailFire('octavia_bassdrop',tail('octavia_bassdrop',5301))
  -- One bounded Mako readback belongs to its cast, never the idle status path.
  assert(prints==printBaseline+1 and fileOpens==fileBaseline+1)
  local castPrints,castFiles=prints,fileOpens
  for i=1,50 do M.status()end
  assert(scans==scanBaseline and prints==castPrints and fileOpens==castFiles)
 ''',
}
HOST_CASES={
 'host remote pulse uses remote skin and remote pawn emitter':r'''
  wallStarted();tailFire('octavia_bassdrop',tail('octavia_bassdrop',5201,RPS,RPAWN))
  assert(#tailSpawns==1 and tailSpawns[1].template==RPAWN.template and #audioCalls==1 and audioCalls[1].emitter==RPAWN)
 ''',
 'host disconnected remote cast dispatches neither cosmetic system':r'''
  wallStarted();REMOTE.NetConnection=nil;makoCast(tail('mako_drumroll',5201,RPS,RPAWN))
  assert(#tailSpawns==0 and #audioCalls==0)
 ''',
}

def run():
    results=[]
    for host,cases in ((False,CASES),(True,HOST_CASES)):
        for name,code in cases.items():
            try:
                lua=LuaRuntime(unpack_returned_tuples=True)
                lua.globals().AudioRecipes=lua.execute(RECIPES.read_text(encoding='utf-8'))
                lua.execute(TAIL_SETUP+('\nhostSetup();RPAWN.GetNiagaraTemplate=tailTemplate\n' if host else '')+AUDIO_SETUP+HOOKS)
                lua.globals().AudioModule=lua.execute(AUDIO.read_text(encoding='utf-8'))
                lua.globals().M=lua.execute(SOURCE)
                lua.execute(code);results.append(dict(name=name,passed=True))
            except Exception as error:results.append(dict(name=name,passed=False,error=str(error)))
    report=dict(effectsSha256=hashlib.sha256(SOURCE.encode()).hexdigest(),cases=results,
        passed=sum(x['passed']for x in results),total=len(results))
    print(json.dumps(report,indent=2));return int(report['passed']!=report['total'])

if __name__=='__main__':raise SystemExit(run())
