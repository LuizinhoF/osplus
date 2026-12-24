"""Exercise the real Lua helper adapter with the shipping content catalog.

Configure is inherited from the mocked helper in asset_warmup_fixtures.py.
Guest cases prove Lua admission and receipt handling, not cooked host/guest
authorization; the authorer's saved-Blueprint TestPracticeAssetWarmup covers that.
"""
from pathlib import Path
import ast
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
BASE=Path(__file__).with_name('asset_warmup_fixtures.py')
tree=ast.parse(BASE.read_text(encoding='utf-8-sig'))
SETUP=next(ast.literal_eval(n.value)for n in tree.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='SETUP'for t in n.targets))
FILES={
 'adapter':ROOT/'mod/OmegaStrikersExplorer/scripts/local_practice_asset_warmup.lua',
 'catalog':ROOT/'mod/OSPlus/scripts/game_content_catalog.lua',
 'data':ROOT/'mod/OSPlus/scripts/game_content_catalog_data.lua',
}
EXTEND=r'''
WORLD.NetDriver=object('driver')
baseRequire=require
function require(p)
 if p=='game_content_catalog_data'then return DATA end
 if p=='game_content_catalog'then return CONTENT end
 return baseRequire(p)
end
baseGameplay=H.GetGameplayStatics
function H.GetGameplayStatics()
 local g=baseGameplay();local original=g.BeginDeferredActorSpawnFromClass
 function g:BeginDeferredActorSpawnFromClass(...)
  local a=original(self,...);local configure=a.OSPlus_Configure
  function a:OSPlus_Configure(list,epoch)
   self.requestedPaths={};for i,v in ipairs(list)do self.requestedPaths[i]=v end
   return configure(self,list,epoch)
  end
  return a
 end
 local finish=g.FinishSpawningActor
 function g:FinishSpawningActor(...)finish(self,...);if CHANGE_DRIVER_AFTER_FINISH then WORLD.NetDriver=object('newDriver')end end
 return g
end
function content()REC=M.beginContent(WORLD,PC,'catalog:100');return REC end
'''
# A passing guest case here cannot establish that the saved Blueprint accepts a
# native local nonauthority controller. Keep that assertion in the authorer test.
CASES={
 'host content uses exact sorted shipping catalog union once': "content();local expected=CONTENT.preparationPaths();assert(REC.kind=='content' and REC.token=='catalog:100' and REC.count==#expected and #ACTOR.requestedPaths==#expected and resolves==0 and starts==1 and spawns==1);for i,v in ipairs(expected)do assert(ACTOR.requestedPaths[i]==v and v:sub(1,6)=='/Game/' and(i==1 or v>expected[i-1]))end",
 'guest content preparation is admitted without character authority': "PC.authority=false;content();assert(REC.kind=='content' and spawns==1 and starts==1);assert(not M.poll(REC,WORLD,PC));ACTOR.Ready=true;ACTOR.LoadedCount=REC.count;assert(M.poll(REC,WORLD,PC));M.retire(REC,WORLD,PC);assert(REC.retired and stops==1)",
 'guest character preparation remains forbidden': "PC.authority=false;assert(not pcall(begin));assert(spawns==0 and resolves==0)",
 'existing character receipt preserves skin metadata count and lifecycle': "begin();assert(REC.kind==nil and REC.netDriver==nil and REC.character=='character' and REC.skin=='skin' and REC.token==100 and REC.count==2 and REC.metadata.count==2 and resolves==1);ACTOR.Ready=true;ACTOR.LoadedCount=2;assert(M.poll(REC,WORLD,PC));M.retire(REC,WORLD,PC);assert(stops==1)",
 'character and content helpers retain independent receipts and references': "content();local catalogReceipt,catalogActor=REC,ACTOR;begin();local characterReceipt=REC;assert(spawns==2 and catalogActor.alive and catalogReceipt.address~=characterReceipt.address);M.retire(characterReceipt,WORLD,PC);assert(catalogActor.alive and not catalogReceipt.retired);M.retire(catalogReceipt,WORLD,PC);assert(stops==2)",
 'pending content checks do not re-resolve catalog or restart loads': "content();local n=0;CONTENT.preparationPaths=function()n=n+1;error('should not reload')end;for i=1,100 do assert(not M.poll(REC,WORLD,PC))end;assert(n==0 and starts==1 and spawns==1)",
 'content completion needs all paths and preserves one ready timestamp': "content();ACTOR.Ready=true;ACTOR.LoadedCount=REC.count-1;assert(not pcall(M.poll,REC,WORLD,PC));ACTOR.LoadedCount=REC.count;CPU=2;assert(M.poll(REC,WORLD,PC)and REC.seconds==1);CPU=3;assert(M.poll(REC,WORLD,PC)and REC.seconds==1)",
 'content load failure is surfaced instead of marking ready': "content();ACTOR.Failed=true;ACTOR.FailedPath='/Game/Missing.Missing';local ok,err=pcall(M.poll,REC,WORLD,PC);assert(not ok and tostring(err):find('/Game/Missing.Missing',1,true)and not REC.ready)",
 'content timeout remains bounded by existing transition pump': "content();NOW=41;assert(not pcall(M.poll,REC,WORLD,PC));assert(not REC.ready and starts==1)",
 'content metadata binds actual shipping inventory': "content();local expected=CONTENT.metadata();assert(REC.metadata.gameExeSha256==expected.gameExeSha256 and REC.metadata.inventorySha256==expected.inventorySha256 and REC.character==nil and REC.skin==nil)",
 'empty or oversized catalog refuses helper creation': "CONTENT.preparationPaths=function()return {}end;assert(not pcall(content));CONTENT.preparationPaths=function()local a={}for i=1,4097 do a[i]='/Game/A.A'end;return a end;assert(not pcall(content));assert(spawns==0)",
 'remote controller cannot prepare local catalog': "PC.localPC=false;assert(not pcall(content));assert(spawns==0)",
 'non-Practice world cannot prepare catalog': "PC.practice=false;assert(not pcall(content));assert(spawns==0)",
 'departed viewport rejects new content load before creating helper': "VIEW.world=object('next');assert(not pcall(content));assert(spawns==0)",
 'travel during content spawn cannot start old helper': "CHANGE_AFTER_SPAWN=true;assert(not pcall(content));assert(starts==0 and not ACTOR.alive)",
 'travel during content finish cannot start old helper': "CHANGE_AFTER_FINISH=true;assert(not pcall(content));assert(starts==0 and not ACTOR.alive)",
 'net driver replacement during content finish invalidates scope': "CHANGE_DRIVER_AFTER_FINISH=true;assert(not pcall(content));assert(starts==0 and not ACTOR.alive)",
 'same-world new net driver cannot advance retained content receipt': "content();WORLD.NetDriver=object('nextDriver');assert(not pcall(M.poll,REC,WORLD,PC))",
 'wrong owner or epoch cannot publish catalog readiness': "content();ACTOR.owner=object('stranger');assert(not pcall(M.poll,REC,WORLD,PC));ACTOR.owner=PC;ACTOR.Epoch=ACTOR.Epoch+1;assert(not pcall(M.poll,REC,WORLD,PC))",
 'failed content stop retains receipt and retry releases only own helper': "PC.authority=false;content();STOP_NOOP=true;assert(not pcall(M.retire,REC,WORLD,PC));assert(not REC.retired);STOP_NOOP=false;M.retire(REC,WORLD,PC);assert(REC.retired and stops==2)",
 'departed content world retirement never touches old actor': "content();local a=ACTOR;M.retire(REC,object('next'),PC);assert(REC.retired and stops==0 and a.alive)",
 'reused helper path cannot impersonate content scope': "content();object(REC.actor);assert(not pcall(M.poll,REC,WORLD,PC))",
}
results=[]
for name,code in CASES.items():
 lua=LuaRuntime(unpack_returned_tuples=True);lua.execute(SETUP);lua.execute(EXTEND)
 lua.globals().DATA=lua.execute(FILES['data'].read_text(encoding='utf-8-sig'))
 lua.globals().CONTENT=lua.execute(FILES['catalog'].read_text(encoding='utf-8-sig'))
 lua.globals().M=lua.execute(FILES['adapter'].read_text(encoding='utf-8-sig'))
 try:
  lua.execute(code);results.append({'name':name,'passed':True})
 except Exception as exc:results.append({'name':name,'passed':False,'error':str(exc)})
receipt={'passed':sum(r['passed']for r in results),'total':len(results),'cases':results,
 'sources_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()for p in FILES.values()}}
print(json.dumps(receipt,indent=2))
raise SystemExit(0 if receipt['passed']==receipt['total'] else 1)
