"""Atlas bound native destruction plus lifecycle audio receipts and diagnostics."""
import json
from actor_audio_fixtures import LuaRuntime,SOURCE,RECIPES,SETUP

EXTRA=r'''
prepared=0
D.prepare=function(key,a,p)
 assert(key=='atlas_halo'and p==pawn);prepared=prepared+1
 if prepareBoundary then prepareBoundary(a)end
 return prepareAccepted~=false
end
'''
CASES={
 'binding admission precedes both cues and duplicate Begin is silent':r'''
  A.start();local a=made('atlas_halo_begin');fire('atlas_halo_begin',a);fire('atlas_halo_begin',a)
  assert(prepared==1 and #calls==2 and A.status().loops==1)
  assert(calls[1].path:match('AkEventLocation$')and calls[1].args[2].path:find('expanse_cast',1,true))
  assert(calls[2].path:match('AkEventActorWithInstigator$')and calls[2].args[2].path:find('expanse_loop',1,true))
  assert(row('atlas_halo_begin').lastPlayingId==102 and row('atlas_halo_begin').zeroReturns==0)
 ''',
 'custom Destroyed post hook retires receipt after original end cue without duplicate sound':r'''
  A.start();local a=made('atlas_halo_begin');fire('atlas_halo_begin',a)
  fire('atlas_halo_end',a);fire('atlas_halo_end',a);assert(#calls==2 and A.status().loops==0)
  assert(row('atlas_halo_end').attempted==1 and row('atlas_halo_end').duplicates==1)
 ''',
 'missing or declined binding cannot start audio':r'''
  A.start();prepareAccepted=false;fire('atlas_halo_begin',made('atlas_halo_begin'));assert(#calls==0)
  D.prepare=nil;fire('atlas_halo_begin',made('atlas_halo_begin',3));assert(#calls==0)
 ''',
 'stop during binding leaves no audio or owned receipt':r'''
  A.start();prepareBoundary=function()A.stop()end;fire('atlas_halo_begin',made('atlas_halo_begin'))
  assert(#calls==0 and A.status().loops==0)
 ''',
 'custom destruction hook is mandatory before starting Atlas loop':r'''
  local original=RegisterHook;RegisterHook=function(p,cb)if p==byKey('atlas_halo_end').class..':Destroyed'then error('missing')end;original(p,cb)end
  assert(not A.start());fire('atlas_halo_begin',made('atlas_halo_begin'));assert(#calls==0 and prepared==0)
 ''',
 'departed owner and stop retire captured loop IDs':r'''
  A.start();local a=made('atlas_halo_begin');fire('atlas_halo_begin',a);a.allowed=false;fire('atlas_halo_end',a)
  assert(A.status().loops==0 and count('ExecuteActionOnPlayingID')==1)
  local b=made('atlas_halo_begin',3);fire('atlas_halo_begin',b);A.stop();assert(count('ExecuteActionOnPlayingID')==2)
 ''',
 'owner change during returned loop stops the fresh ID immediately':r'''
  A.start();local a=made('atlas_halo_begin');boundary=function(k,p)if k=='invoke'and p:match('AkEventActorWithInstigator$')then a.allowed=false end end
  fire('atlas_halo_begin',a);assert(A.status().loops==0 and count('ExecuteActionOnPlayingID')==1)
 ''',
 'zero playing IDs are explicit rejected observations':r'''
  A.start();zeroId=true;fire('atlas_halo_begin',made('atlas_halo_begin'))
  assert(row('atlas_halo_begin').zeroReturns==2 and row('atlas_halo_begin').lastPlayingId==0 and row('atlas_halo_begin').returned==0)
  assert(A.status().loops==0)
 ''',
 'Kai valid and zero playing IDs are distinguishable without duplicate fallback':r'''
  A.start();local a=made('kai_big_blast_begin');fire('kai_big_blast_begin',a)
  assert(row('kai_big_blast_begin').lastPlayingId==101 and row('kai_big_blast_begin').returned==1)
  zeroId=true;fire('kai_big_blast_begin',made('kai_big_blast_begin',3))
  assert(row('kai_big_blast_begin').lastPlayingId==0 and row('kai_big_blast_begin').zeroReturns==1 and #calls==2)
 ''',
}
if __name__=='__main__':
 results=[]
 for name,code in CASES.items():
  try:
   lua=LuaRuntime(unpack_returned_tuples=True);lua.globals().R=lua.execute(RECIPES.read_text(encoding='utf-8'))
   lua.execute('package.preload.local_practice_actor_audio_recipes=function()return R end')
   lua.globals().M=lua.execute(SOURCE.read_text(encoding='utf-8'));lua.execute(SETUP+EXTRA+'\nA=M.new(D)\n'+code)
   results.append({'case':name,'pass':True})
  except Exception as e:results.append({'case':name,'pass':False,'error':str(e)})
 result={'passed':sum(r['pass']for r in results),'total':len(results),'cases':results}
 print(json.dumps(result,indent=2));raise SystemExit(result['passed']!=result['total'])
