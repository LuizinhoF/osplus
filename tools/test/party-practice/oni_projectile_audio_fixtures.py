"""Actual dynamic-emitter Lua path for the two reviewed Oni child graphs."""
import json,hashlib
from actor_audio_fixtures import LuaRuntime,SOURCE,RECIPES,SETUP

EXTRA=r'''
world=obj('/World',500);currentWorld=world
D.world=function()return currentWorld end;D.name=function(s)return s end
local originalActor=actor
function actor(class,address)
 local a=originalActor(class,address)
 function a:GetWorld()return world end
 a.HitCollision=obj(a.path..'/HitCollision');a.HitCollision.owner=a
 function a.HitCollision:K2_GetComponentLocation()return {X=11,Y=22,Z=33}end
 return a
end
emitted={};destroyed={}
local originalInvoke=D.invoke
D.invoke=function(path,...)
 local args={...}
 if path:find('SpawnAkComponentAtLocation',1,true)then
  calls[#calls+1]={path=path,args=args}
  local c=obj('/DynamicAk/'..(#emitted+1),1000+#emitted);c.class=obj('/Script/AkAudio.AkComponent')
  function c:GetClass()return self.class end;function c:GetWorld()return world end
  function c:GetAttachParent()return self.parent end
  emitted[#emitted+1]=c
  if boundary then boundary('spawn',path,args)end
  return emptySpawn and nil or c
 elseif path:find('K2_AttachToComponent',1,true)then
  calls[#calls+1]={path=path,args=args};if badAttach then args[1].parent=nil else args[1].parent=args[2]end
  if boundary then boundary('attach',path,args)end
  return not badAttach
 elseif path:find('K2_DestroyComponent',1,true)then
  assert(args[1]==args[2]);destroyed[#destroyed+1]=args[1];args[1].valid=false;return
 end
 return originalInvoke(path,...)
end
'''

CASES={
 'Nao flight loop uses authored hit attachment and two hundred ms retirement':r'''
  A.start();local a=made('nao_drone_projectile_begin');fire('nao_drone_projectile_begin',a)
  assert(#emitted==1 and emitted[1].parent==a.HitCollision and A.status().loops==1)
  assert(calls[1].args[4].X==1 and calls[1].args[4].Y==2 and calls[1].args[4].Z==3)
  assert(calls[3].args[2].path:find('sfx_cha_healer_sentrydrone_projectile_loop',1,true))
  fire('nao_drone_projectile_end',a);fire('nao_drone_projectile_end',a)
  local stop=calls[#calls];assert(stop.args[4]==200 and stop.args[5]==4)
  assert(A.status().loops==0 and count('ExecuteActionOnPlayingID')==1)
 ''',
 'both child cues use exact spawn attach and post arguments':r'''
  A.start()
  for i,key in ipairs({'vyce_chain_projectile_begin','octavia_chain_projectile_begin'})do
   local a=made(key,i+10);fire(key,a)
   local s=calls[(i-1)*3+1];assert(s.args[2]==a and s.args[3]==nil and s.args[4].X==11 and s.args[4].Z==33)
   assert(s.args[5].Yaw==0 and s.args[6]==false and s.args[7]=='' and s.args[8]==true)
   local at=calls[(i-1)*3+2];assert(at.args[2]==a.HitCollision and at.args[3]=='None')
   assert(at.args[4]==0 and at.args[5]==0 and at.args[6]==0 and at.args[7]==true)
   local p=calls[(i-1)*3+3];assert(p.args[2].path==byKey(key).steps[1].cue and p.args[3]==emitted[i] and p.args[4]==pawn and p.args[5]==a)
  end
  assert(A.status().loops==2 and #destroyed==0)
 ''',
 'duplicate Begin and Destroy cannot replay loop or fade':r'''
  A.start();local a=made('vyce_chain_projectile_begin');fire('vyce_chain_projectile_begin',a);fire('vyce_chain_projectile_begin',a)
  fire('vyce_chain_projectile_end',a);fire('vyce_chain_projectile_end',a)
  assert(#emitted==1 and count('ExecuteActionOnPlayingID')==1 and A.status().loops==0)
  local stop=calls[#calls];assert(stop.args[2]==0 and stop.args[3]==101 and stop.args[4]==300 and stop.args[5]==4)
 ''',
 'departed pawn destruction stops owned loop without new audio':r'''
  A.start();local a=made('octavia_chain_projectile_begin');fire('octavia_chain_projectile_begin',a);a.allowed=false
  fire('octavia_chain_projectile_end',a);assert(A.status().loops==0 and count('ExecuteActionOnPlayingID')==1)
 ''',
 'Stop during spawn destroys unplayed component before attach':r'''
  A.start();boundary=function(k)if k=='spawn'then A.stop()end end
  fire('vyce_chain_projectile_begin',made('vyce_chain_projectile_begin'));assert(#calls==1 and #destroyed==1 and A.status().loops==0)
 ''',
 'travel during spawn skips old world component calls':r'''
  A.start();boundary=function(k)if k=='spawn'then currentWorld=obj('/NextWorld',501);A.stop()end end
  fire('vyce_chain_projectile_begin',made('vyce_chain_projectile_begin'));assert(#calls==1 and #destroyed==0)
 ''',
 'Stop during attach prevents event and retires component':r'''
  A.start();boundary=function(k)if k=='attach'then A.stop()end end
  fire('vyce_chain_projectile_begin',made('vyce_chain_projectile_begin'));assert(#calls==2 and #destroyed==1 and A.status().loops==0)
 ''',
 'Stop inside Wwise post stops newly returned ID':r'''
  A.start();boundary=function(k,p)if k=='invoke'and p:find('AkEventComponentWithInstigator',1,true)then A.stop()end end
  fire('vyce_chain_projectile_begin',made('vyce_chain_projectile_begin'))
  assert(A.status().loops==0 and count('ExecuteActionOnPlayingID')==1 and #destroyed==1)
 ''',
 'failed attachment retires new local component without posting':r'''
  A.start();badAttach=true;fire('vyce_chain_projectile_begin',made('vyce_chain_projectile_begin'))
  assert(#calls==2 and #destroyed==1 and row('vyce_chain_projectile_begin').failures==1)
 ''',
 'zero playing ID retires otherwise idle auto-destroy component':r'''
  A.start();zeroId=true;fire('vyce_chain_projectile_begin',made('vyce_chain_projectile_begin'))
  assert(#calls==3 and #destroyed==1 and A.status().loops==0 and row('vyce_chain_projectile_begin').rejected==1)
 ''',
 'missing cue fails before creating component':r'''
  A.start();missing=byKey('vyce_chain_projectile_begin').steps[1].cue
  fire('vyce_chain_projectile_begin',made('vyce_chain_projectile_begin'));assert(#calls==0 and #emitted==0)
 ''',
 'guest foreign class and unauthenticated owner never spawn':r'''
  A.start();local a=made('vyce_chain_projectile_begin');a.allowed=false;fire('vyce_chain_projectile_begin',a)
  a=made('vyce_chain_projectile_begin',3);a.class=obj('/OtherClass');fire('vyce_chain_projectile_begin',a)
  assert(#emitted==0)
 ''',
 'paired end hook failure rejects loop even if Begin hook installed':r'''
  local original=RegisterHook;RegisterHook=function(p,cb)
   if p==byKey('vyce_chain_projectile_end').class..':ReceiveDestroyed'then error('no end hook')end
   original(p,cb)
  end
  assert(not A.start());fire('vyce_chain_projectile_begin',made('vyce_chain_projectile_begin'));assert(#emitted==0)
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
 result={'sourceSha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'passed':sum(r['pass']for r in results),'total':len(results),'cases':results}
 print(json.dumps(result,indent=2));raise SystemExit(result['passed']!=result['total'])
