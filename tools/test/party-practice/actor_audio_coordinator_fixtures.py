"""Real effects coordinator + real actor-audio module; admission and teardown."""
import hashlib
import json
from effects_helper_fixtures import LuaRuntime, ROOT, SOURCE
from effects_wall_fixtures import WALL_SETUP

AUDIO=ROOT/'mod/OmegaStrikersExplorer/scripts/local_practice_actor_audio.lua'
RECIPES=ROOT/'mod/OmegaStrikersExplorer/scripts/local_practice_actor_audio_recipes.lua'
SETUP=r'''
audioCalls={};audioPlaying=100
function PAWN:IsFullyInitialized()return true end
local prevRequire=require
function require(key)
 if key=='local_practice_actor_audio_recipes'then return AudioRecipes end
 if key=='local_practice_actor_audio'then return AudioModule end
 return prevRequire(key)
end
for _,r in ipairs(AudioRecipes)do
 registry[r.class]=object(888,'BlueprintGeneratedClass',r.class)
 for _,step in ipairs(r.steps)do if step.cue then registry[step.cue]=object(889,'AkAudioEvent',step.cue)end end
end
registry['/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C']=object(880,'Lib_Audio_C','/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C')
registry['/Script/AkAudio.Default__AkGameplayStatics']=object(881,'AkGameplayStatics','/Script/AkAudio.Default__AkGameplayStatics')
for _,method in ipairs({'AkEventActorWithInstigator','AkEventComponentWithInstigator','AkEventLocation'})do
 local p='/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:'..method
 registry[p]=fn(p,function(cdo,cue,emitter,pawn,actor)
  audioCalls[#audioCalls+1]={cue=cue,emitter=emitter,pawn=pawn,actor=actor};audioPlaying=audioPlaying+1
  if audioBoundary then audioBoundary()end
  return audioPlaying
 end)
end
local stop='/Script/AkAudio.AkGameplayStatics:ExecuteActionOnPlayingIDFromAkStatics'
registry[stop]=fn(stop,function(cdo,action,id,fade,curve)
 audioCalls[#audioCalls+1]={stop=id};if stopFailure then error('stop failure')end
end)
BLAST='/Game/Prometheus/Characters/SpeedySkirmisher/Abilities/Blast/Proj_Blast.Proj_Blast_C'
function blast(ps,pawn)
 local a=object(990,'Proj_Blast_C','/Test/Blast',BLAST);a.owner=ps or PS;a.instigator=pawn or PAWN
 a.Ak=object(991,'AkComponent',a.path..'.Ak');a.Ak.owner=a
 return a
end
function audioBegin(a)hooks[BLAST..':ReceiveBeginPlay'](a)end
function audioEnd(a)hooks[BLAST..':ReceiveDestroyed'](a)end
'''
CASES={
 'current local human actor accepted with real fresh resolver':r'''
  wallStarted();local a=blast();audioBegin(a)
  assert(#audioCalls==2 and audioCalls[1].pawn==PAWN and M.status().actorAudioLoops==1)
 ''',
 'foreign world actor excluded':r'''
  wallStarted();local a=blast();a.world=object(77,'World','/Other');audioBegin(a);assert(#audioCalls==0)
 ''',
 'previous pawn excluded after character replacement':r'''
  wallStarted();audioBegin(blast(PS,object(99,'Character_Base_C','/Old')));assert(#audioCalls==0)
 ''',
 'uninitialized or destroying local pawn excluded':r'''
  wallStarted();function PAWN:IsFullyInitialized()return false end;audioBegin(blast());assert(#audioCalls==0)
 ''',
 'non-authoritative actor excluded':r'''
  wallStarted();local a=blast();a.authority=false;audioBegin(a);assert(#audioCalls==0)
 ''',
 'destroyed actor ending allowed for owned loop without new Begin':r'''
  wallStarted();local a=blast();audioBegin(a);a.destroying=true;audioEnd(a)
  assert(#audioCalls==3 and not audioCalls[3].stop and M.status().actorAudioLoops==0)
 ''',
 'departed pawn end retires captured ID without replaying stop cue':r'''
  wallStarted();local a=blast();audioBegin(a);function PAWN:IsDead()return true end;audioEnd(a)
  assert(#audioCalls==3 and audioCalls[3].stop and M.status().actorAudioLoops==0)
 ''',
 'world change permits only playing ID cleanup':r'''
  wallStarted();local a=blast();audioBegin(a);WORLD.id=70;audioEnd(a)
  assert(#audioCalls==3 and audioCalls[3].stop and M.status().actorAudioLoops==0)
 ''',
 'coordinator Stop disarms and preserves failed audio cleanup result':r'''
  wallStarted();local a=blast();audioBegin(a);stopFailure=true
  local ok,err=M.stop('fixture');assert(not ok and err:find('Actor audio cleanup',1,true))
  assert(stops==1 and not M.status().actorAudioActive and M.status().actorAudioStopError)
  audioBegin(a);assert(#audioCalls==3)
 ''',
 'Stop during invoke cancels sequence and retires returned loop':r'''
  wallStarted();audioBoundary=function()M.stop('reentrant')end;audioBegin(blast())
  assert(#audioCalls==2 and audioCalls[2].stop and not M.status().active)
 ''',
}
HOST_CASES={
 'connected remote human accepted with its PlayerState and pawn':r'''
  wallStarted();local a=blast(RPS,RPAWN);audioBegin(a);assert(#audioCalls==2 and audioCalls[1].pawn==RPAWN)
 ''',
 'remote human requires current roster and connection':r'''
  wallStarted();REMOTE.NetConnection=nil;audioBegin(blast(RPS,RPAWN));assert(#audioCalls==0)
 ''',
 'bot rejected even with matching world and controller':r'''
  wallStarted();RPS.bot=true;audioBegin(blast(RPS,RPAWN));assert(#audioCalls==0)
 ''',
 'roster removal during first sound stops remainder':r'''
  wallStarted();audioBoundary=function()GS.PlayerArray={PS,GetArrayNum=function(self)return #self end}end
  audioBegin(blast(RPS,RPAWN));assert(#audioCalls==2 and audioCalls[2].stop and M.status().actorAudioReturns==0 and M.status().actorAudioLoops==0)
 ''',
}
def run():
 results=[]
 for host,cases in ((False,CASES),(True,HOST_CASES)):
  for name,code in cases.items():
   try:
    lua=LuaRuntime(unpack_returned_tuples=True)
    lua.globals().AudioRecipes=lua.execute(RECIPES.read_text(encoding='utf-8'))
    lua.execute(WALL_SETUP+('\nhostSetup()' if host else '')+SETUP)
    lua.globals().AudioModule=lua.execute(AUDIO.read_text(encoding='utf-8'))
    lua.globals().M=lua.execute(SOURCE)
    lua.execute(code);results.append(dict(name=name,passed=True))
   except Exception as error:results.append(dict(name=name,passed=False,error=str(error)))
 report=dict(effectsSha256=hashlib.sha256(SOURCE.encode()).hexdigest(),audioSha256=hashlib.sha256(AUDIO.read_bytes()).hexdigest(),cases=results,
  passed=sum(x['passed'] for x in results),total=len(results))
 print(json.dumps(report,indent=2));return int(report['passed']!=report['total'])
if __name__=='__main__':raise SystemExit(run())
