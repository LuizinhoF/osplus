"""Execute actual phase-five routing and guest map departure coordinator code."""
from pathlib import Path
import hashlib,json,sys
R=Path(__file__).resolve().parents[3];sys.path.insert(0,str(R/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
P=R/'mod/OmegaStrikersExplorer/scripts/party_practice.lua';s=P.read_text(encoding='utf-8-sig')
a=s.index('    if not entry.arenaServicesPrepared then');b=s.index('    if entry.role == "host" and initializeGoalWalls',a)
ROUTE='function route()\n'+s[a:b]+'\nend'
a=s.index('local function stopArenaServices()');b=s.index('-- Retain only our native loading task',a)
STOP=s[a:b].replace('local function stopArenaServices','function stopArenaServices',1)
a=s.index('local function prepareGuestMap(');b=s.index('local function dispatchPlayerRequest(',a)
DEPART=s[a:b].replace('local function prepareGuestMap','function prepareGuestMap',1)
SETUP=r'''
entry={role='host',stage='terrain'};state={revision=17};party={members={'host','guest'}}
made={};prepared={};stopped={};events={};arenaServices={factories={},active={}}
function object(n)return {GetAddress=function()return n end}end
world=object(1);pc=object(2);gm=object(3);gs=object(4);world.NetDriver=object(5);pc.Player=object(6)
receiverChecks=0
function arenaServices.ensureGoalSaveReceiver(w,g)
 assert(entry.role=='host' and w==world and g==gm and g~=nil)
 receiverChecks=receiverChecks+1
 if refuseReceiver then error('goal receiver was not bound')end
end
function admitted()return world,pc,gm,gs end
for _,key in ipairs({'floor_presentation','obscura'})do
 arenaServices.factories[key]={new=function(provider,rev)
  if key=='obscura'then assert(entry.role=='host','guest reached host-only initializer')end
  made[key]=(made[key]or 0)+1;local service={provider=provider,revision=rev}
  function service:prepare()
   local w,p,g,s,r=self.provider();assert(w==world and p==pc and g==gm and s==gs and r==17 and self.revision==17)
   prepared[key]=(prepared[key]or 0)+1
   if pending==key then return false end
   return true
  end
  function service:stop()stopped[key]=(stopped[key]or 0)+1;events[#events+1]='stop:'..key end
  return service
 end}
end
ARENAS={GameMapRGM=true};package.loaded.practice_catalog={resolveMap=function()return nil,{id='AboutFaceXL',persistent_level='GameMapRGM',map_path='/map',asset_path='/terrain'}end}
function loadAsset(p)return p end
function stopAssetPreparation()events[#events+1]='assets'end
function stopAbilitySlots()events[#events+1]='abilities'end
parity={stop=function()events[#events+1]='parity'end}
function beginLoadingCover()events[#events+1]='cover'end
function log()end
'''
CASES={
 'host rechecks the goal receiver before starting arena services':"route();route();assert(receiverChecks==1)",
 'rejected goal receiver stops host preparation before arena services':"refuseReceiver=true;assert(not pcall(route));assert(not entry.arenaServicesPrepared and next(made)==nil)",
 'guest has no local medal receiver':"entry.role='guest';gm=nil;route();assert(receiverChecks==0)",
 'host routes both one-shot services':"route();assert(made.obscura==1 and made.floor_presentation==1 and entry.arenaServicesPrepared)",
 'guest never invokes authority-only Obscura on any arena':"entry.role='guest';gm=nil;route();assert(made.obscura==nil and made.floor_presentation==1 and entry.arenaServicesPrepared)",
 'prepared entry does no repeated service work':"route();route();assert(prepared.obscura==1 and prepared.floor_presentation==1)",
 'pending native scenery retries same service then completes':"pending='floor_presentation';route();assert(not entry.arenaServicesPrepared and entry.stage=='arena_presentation');pending=nil;route();assert(made.floor_presentation==1 and entry.arenaServicesPrepared)",
 'provider denies ended admission before service work':"entry.menuExitRequested=true;assert(not pcall(route));assert(not entry.arenaServicesPrepared)",
 'explicit stop clears both services and readiness':"route();stopArenaServices();assert(stopped.floor_presentation==1 and stopped.obscura==1 and next(arenaServices.active)==nil and not entry.arenaServicesPrepared)",
 'guest departure stops floor before map cover':"entry.role='guest';gm=nil;route();entry.stage='active';prepareGuestMap('AboutFaceXL',1);assert(stopped.floor_presentation==1 and next(arenaServices.active)==nil and not entry.arenaServicesPrepared and entry.stage=='map_cover');local seen=false;for _,event in ipairs(events)do if event=='stop:floor_presentation'then seen=true elseif event=='cover'then assert(seen)end end;assert(events[#events]=='cover')",
 'guest destination creates fresh floor service':"entry.role='guest';gm=nil;route();entry.stage='active';prepareGuestMap('AboutFaceXL',1);entry.stage='terrain';entry.mapSelection=nil;world=object(21);pc=object(22);route();assert(made.floor_presentation==2 and made.obscura==nil and entry.arenaServicesPrepared)",
}
rows=[]
for name,body in CASES.items():
 l=LuaRuntime(unpack_returned_tuples=True)
 try:l.execute('\n'.join((SETUP,STOP,ROUTE,DEPART)));l.execute(body);rows.append({'name':name,'passed':True})
 except Exception as e:rows.append({'name':name,'passed':False,'error':str(e)})
out={'source_sha256_raw':hashlib.sha256(P.read_bytes()).hexdigest(),'passed':sum(x['passed']for x in rows),'total':len(rows),'cases':rows,'boundary':'Actual coordinator closures with native services doubled; no network/live acceptance claim.'}
outpath=R/'.codex-work/practice-20260927/terrain-r32/arena-audit/service-routing-fixtures.json';outpath.write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));sys.exit(0 if out['passed']==out['total']else 1)
