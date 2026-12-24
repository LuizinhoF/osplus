"""AiMi explosion and Rasmus exact source audio emitter/retirement."""
import json
from actor_audio_fixtures import LuaRuntime,SOURCE,RECIPES,SETUP
from oni_projectile_audio_fixtures import EXTRA

CASES={
 'AiMi actual spawn admits only skin-gated destruction sound once':r'''
  A.start();local a=made('aimi_orb_begin');a.PowerOrbVFXId='OrbPop';fire('aimi_orb_begin',a);assert(#calls==0)
  fire('aimi_orb_impact',a);fire('aimi_orb_impact',a);assert(#calls==1)
  assert(calls[1].path:match('AkEventLocation$')and calls[1].args[2].path:find('powerorb_explode',1,true))
  assert(calls[1].args[3].X==1 and calls[1].args[4]==pawn and calls[1].args[5]==a)
 ''',
 'AiMi destruction without admission or without template is silent':r'''
  A.start();fire('aimi_orb_impact',made('aimi_orb_begin'))
  local a=made('aimi_orb_begin',3);fire('aimi_orb_begin',a);templateAvailable=false;fire('aimi_orb_impact',a);assert(#calls==0)
 ''',
 'AiMi stale owner or stop during template resolution is silent':r'''
  A.start();local a=made('aimi_orb_begin');fire('aimi_orb_begin',a);a.allowed=false;fire('aimi_orb_impact',a)
  local b=made('aimi_orb_begin',3);fire('aimi_orb_begin',b);boundary=function(k)if k=='template'then A.stop()end end
  fire('aimi_orb_impact',b);assert(#calls==0)
 ''',
 'Rasmus launch precedes skin-gated emitter with authored per-actor cue':r'''
  A.start();local a=made('rasmus_lasso_begin');a.VFXRoot=a.HitCollision;a.LassoVFXId='Lasso';a['Ak Event']=obj('/Skin/LassoLoop')
  fire('rasmus_lasso_begin',a);fire('rasmus_lasso_begin',a);assert(#calls==4 and #emitted==1 and A.status().loops==1)
  assert(calls[1].path:match('AkEventActorWithInstigator$')and calls[1].args[3]==a)
  assert(calls[2].args[4].X==11 and calls[2].args[4].Z==33 and emitted[1].parent==a.VFXRoot)
  assert(calls[4].args[2]==a['Ak Event']and calls[4].args[3]==emitted[1])
  fire('rasmus_lasso_end',a);fire('rasmus_lasso_end',a)
  assert(A.status().loops==0 and count('ExecuteActionOnPlayingID')==1 and calls[5].args[4]==700 and calls[5].args[5]==6)
 ''',
 'Rasmus missing template preserves launch but creates no loop':r'''
  A.start();local a=made('rasmus_lasso_begin');templateAvailable=false;fire('rasmus_lasso_begin',a)
  assert(#calls==1 and #emitted==0 and A.status().loops==0)
 ''',
 'Rasmus departed owner destruction stops owned loop':r'''
  A.start();local a=made('rasmus_lasso_begin');a.VFXRoot=a.HitCollision;a['Ak Event']=obj('/Skin/LassoLoop')
  fire('rasmus_lasso_begin',a);a.allowed=false;fire('rasmus_lasso_end',a)
  assert(A.status().loops==0 and count('ExecuteActionOnPlayingID')==1)
 ''',
 'Rasmus missing end hook prevents a persistent audio start':r'''
  local original=RegisterHook;RegisterHook=function(p,cb)if p==byKey('rasmus_lasso_end').class..':ReceiveDestroyed'then error('missing')end;original(p,cb)end
  assert(not A.start());fire('rasmus_lasso_begin',made('rasmus_lasso_begin'));assert(#calls==0)
 ''',
}

if __name__=='__main__':
 results=[]
 for name,code in CASES.items():
  try:
   lua=LuaRuntime(unpack_returned_tuples=True);lua.globals().R=lua.execute(RECIPES.read_text(encoding='utf-8'))
   lua.execute('package.preload.local_practice_actor_audio_recipes=function()return R end')
   lua.globals().M=lua.execute(SOURCE.read_text(encoding='utf-8'))
   lua.execute(SETUP+EXTRA+'\nA=M.new(D)\n'+code);results.append({'case':name,'pass':True})
  except Exception as e:results.append({'case':name,'pass':False,'error':str(e)})
 result={'passed':sum(r['pass']for r in results),'total':len(results),'cases':results}
 print(json.dumps(result,indent=2));raise SystemExit(result['passed']!=result['total'])
