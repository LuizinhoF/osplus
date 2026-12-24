"""Real effects/audio coordination requires an exact Atlas helper bind receipt."""
import json
from effects_helper_fixtures import LuaRuntime, SOURCE
from effects_attached_tails_fixtures import SETUP as VISUAL
from actor_audio_coordinator_fixtures import SETUP as AUDIO_SETUP, AUDIO, RECIPES
from attached_audio_coordinator_fixtures import HOOKS

SETUP=r'''
HALO='/Game/Prometheus/Characters/AngelicSupport/Abilities/Halo/HV_Halo.HV_Halo_C'
bindCalls={};HELPER.AtlasAudioBindReturns=0
function PS:GetPawn()return PC.Pawn end
HELPER.OSPlus_BindAtlasHaloDestroyed=fn('/Test/AtlasBind',function(self,actor,ps)
 bindCalls[#bindCalls+1]={actor=actor,ps=ps};if bindBoundary then bindBoundary()end
 self.AtlasAudioBound=not failedBind;self.AtlasAudioBindResult=failedBind and 0 or 1
 if not failedBind then self.AtlasAudioBindReturns=self.AtlasAudioBindReturns+1 end
end)
function halo(id,ps,pawn)
 local a=tail('octavia_bassdrop',id or 6700,ps,pawn);a.classPath=HALO;a.NiagaraRoot=a.VFXSpawn
 a.ParticleRef=object(6750,'NiagaraComponent',a.path..'/Niagara');a.ParticleRef.parent=a.NiagaraRoot
 function a.ParticleRef:GetAttachParent()return self.parent end
 function a:K2_GetActorLocation()return {X=11,Y=22,Z=33}end
 return a
end
function begin(a)hooks[HALO..':ReceiveBeginPlay'](a)end
function finish(a)a.destroying=true;hooks[HALO..':Destroyed'](a)end
'''
CASES={
 'real provider binds exact actor owner before posting cast and loop':r'''
  wallStarted();local a=halo();audioBoundary=function()assert(#bindCalls==1 and HELPER.AtlasAudioBound)end
  begin(a);assert(#bindCalls==1 and bindCalls[1].actor==a and bindCalls[1].ps==PS and #audioCalls==2)
  assert(M.status().actorAudioLoops==1 and M.status().actorAudioCoverage:find(':id=102:zero=0',1,true))
  finish(a);assert(#audioCalls==2 and M.status().actorAudioLoops==0)
 ''',
 'helper rejection creates no audio and is visible in status':r'''
  wallStarted();failedBind=true;begin(halo());assert(#bindCalls==1 and #audioCalls==0 and M.status().actorAudioErrors==1)
 ''',
 'unavailable helper fails before any cue':r'''
  wallStarted();HELPER.OSPlus_BindAtlasHaloDestroyed=nil;begin(halo());assert(#bindCalls==0 and #audioCalls==0)
 ''',
 'unrelated attachment cannot pass the authored visual gate':r'''
  wallStarted();local a=halo();a.ParticleRef.parent=KEEPER_SCENE;begin(a);assert(#bindCalls==0 and #audioCalls==0)
 ''',
 'stop during binding leaves no new audio':r'''
  wallStarted();bindBoundary=function()M.stop('exit')end;begin(halo());assert(#bindCalls==1 and #audioCalls==0 and not M.status().active)
 ''',
 'guest and previous owner never call typed binder':r'''
  wallStarted();local a=halo();a.authority=false;begin(a);a=halo(6701,PS,object(6999,'Character_Base_C','/Old'));begin(a)
  assert(#bindCalls==0 and #audioCalls==0)
 ''',
}
HOST={
 'host remote human reaches binder with its own PlayerState':r'''
  wallStarted();local a=halo(6700,RPS,RPAWN);begin(a);assert(#bindCalls==1 and bindCalls[1].ps==RPS and #audioCalls==2)
  REMOTE.NetConnection=nil;finish(a);assert(#audioCalls==3 and audioCalls[3].stop and M.status().actorAudioLoops==0)
 ''',
}
if __name__=='__main__':
 results=[]
 for host,cases in ((False,CASES),(True,HOST)):
  for name,code in cases.items():
   try:
    lua=LuaRuntime(unpack_returned_tuples=True);lua.globals().AudioRecipes=lua.execute(RECIPES.read_text(encoding='utf-8'))
    lua.execute(VISUAL+('\nhostSetup();RPAWN.GetNiagaraTemplate=tailTemplate\n' if host else '')+AUDIO_SETUP+HOOKS+SETUP)
    lua.globals().AudioModule=lua.execute(AUDIO.read_text(encoding='utf-8'));lua.globals().M=lua.execute(SOURCE)
    lua.execute(code);results.append({'name':name,'passed':True})
   except Exception as error:results.append({'name':name,'passed':False,'error':str(error)})
 report={'passed':sum(r['passed']for r in results),'total':len(results),'cases':results}
 print(json.dumps(report,indent=2));raise SystemExit(report['passed']!=report['total'])
