"""Actual Lua pause transaction against native ownership/late-failure fixtures.

These prove transaction behavior, not a live network pause acknowledgement.
"""
from pathlib import Path
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
PATH=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice_scenario_pause.lua'
SETUP=r'''
NEXT=0;OBJECTS={};CALLS={};PAUSED=false;DECLINE=false;REFUSE_RELEASE=false;FAIL_AFTER_PAUSE=false;FAIL_AFTER_RELEASE=false;DELAYED=false
function object(name)
 NEXT=NEXT+1;local o={id=NEXT,name=name,alive=true};OBJECTS[name]=o
 function o:GetAddress()return self.id end
 function o:GetFullName()return 'Object '..self.name end
 function o:GetLevel()return LEVEL end
 function o:IsActorBeingDestroyed()return not self.alive end
 function o:HasAuthority()return self.authority~=false end
 function o:GetOwner()return self.owner end
 return o
end
function valid(o)return type(o)=='table'and o.alive==true end
WORLD=object('world');LEVEL=object('level');LEVEL.OwningWorld=WORLD
PC=object('pc');GM=object('gm');GS=object('gs');WS=object('settings');DRIVER=object('driver');LP=object('localplayer');PS=object('playerstate')
LIB=object('library');FN=object('function');WORLD.NetDriver=DRIVER;WORLD.GameState=GS;GM.bPauseable=false;GS.CurrentMatchPhase=5
PC.Player=LP;LP.PlayerController=PC;PC.PlayerState=PS;PS.owner=PC
function PC:IsLocalController()return true end
function PC:IsInPracticeGameMode()return true end
function findObject(p)
 if p==MISSING then return nil end
 if p=='/Script/Engine.Default__GameplayStatics'then return LIB end
 if p:find('/Script/',1,true)==1 then return FN end
 return OBJECTS[p]
end
function invoke(p,receiver,a,b)
 local fn=p:match(':([^:]+)$')
 if fn=='K2_GetWorldSettings'then return WS end
 if fn=='GetGameMode'then return GM end
 if fn=='GetPlayerController'then return LP.PlayerController end
 if fn=='IsGamePaused'then return PAUSED end
 if fn=='SetGamePaused'then
  table.insert(CALLS,b and 'pause' or 'release')
  if b then
   if DECLINE then return false end
   assert(GM.bPauseable);PAUSED=not DELAYED;WS.PauserPlayerState=PS
   if PAUSE_HOOK then PAUSE_HOOK()end
   if FAIL_AFTER_PAUSE then error('late pause exception')end
   return true
  else
   if REFUSE_RELEASE then return false end
   PAUSED=false;WS.PauserPlayerState=nil
   if RELEASE_HOOK then RELEASE_HOOK()end
   if FAIL_AFTER_RELEASE then error('late release exception')end
   return true
  end
 end
 error('unknown function '..fn)
end
function deps()return {valid=valid,context=function()assert(not NO_CONTEXT,'active context unavailable');return WORLD,PC,GM,GS end,
 findObject=findObject,invoke=invoke}end
function fails(fn,text)local ok,e=pcall(fn);assert(not ok and tostring(e):find(text,1,true),tostring(e))end
'''
CASES={
 'single reads per level keep local ownership checks across pause callbacks':r'''
   local reads=0
   for _,o in ipairs({PC,GS,GM,WS,PS})do
      function o:GetLevel()reads=reads+1;return LEVEL end
   end
   m:acquire();m:requireOwned();m:release()
   assert(reads<=37 and not PAUSED and not GM.bPauseable)
   PAUSE_HOOK=function()LP.PlayerController=object('replacement')end
   fails(function()m:acquire()end,'local controller changed')
   assert(PAUSED and #CALLS==3)
   LP.PlayerController=PC;assert(m:stop()and not PAUSED)
 ''',
 'owned pause and release preserve original flag':"assert(m:acquire());assert(PAUSED and GM.bPauseable and WS.PauserPlayerState==PS);assert(m:requireOwned());assert(m:release());assert(not PAUSED and not GM.bPauseable and not WS.PauserPlayerState)",
 'original enabled pause setting retained':"GM.bPauseable=true;m:acquire();m:release();assert(GM.bPauseable)",
 'acquire is idempotent without extra delegate':"m:acquire();m:acquire();assert(#CALLS==1);m:release();assert(#CALLS==2)",
 'release and stop without ownership are noops':"assert(m:release());assert(m:stop());assert(#CALLS==0)",
 'already paused foreign world untouched':"PAUSED=true;WS.PauserPlayerState=object('other');fails(function()m:acquire()end,'already paused');assert(#CALLS==0 and not GM.bPauseable and PAUSED)",
 'already paused same host is still foreign':"PAUSED=true;WS.PauserPlayerState=PS;fails(function()m:acquire()end,'already paused');assert(#CALLS==0 and PAUSED)",
 'delayed foreign pause rejected':"WS.PauserPlayerState=object('other');fails(function()m:acquire()end,'already paused');assert(#CALLS==0)",
 'unowned native loading pause rejected':"PAUSED=true;fails(function()m:acquire()end,'already paused');assert(#CALLS==0)",
 'missing function refuses before changing flag':"MISSING='/Script/Engine.GameplayStatics:SetGamePaused';fails(function()m:acquire()end,'function unavailable');assert(#CALLS==0 and not GM.bPauseable)",
 'native pause decline restores flag':"DECLINE=true;fails(function()m:acquire()end,'did not accept');assert(#CALLS==1 and not PAUSED and not GM.bPauseable);assert(m:stop())",
 'late successful pause exception automatically cleans':"FAIL_AFTER_PAUSE=true;fails(function()m:acquire()end,'late pause exception');assert(not PAUSED and not GM.bPauseable and #CALLS==2)",
 'delayed owned pause failure still cleans':"DELAYED=true;fails(function()m:acquire()end,'no longer owns');assert(not PAUSED and not WS.PauserPlayerState and not GM.bPauseable and #CALLS==2)",
 'refused unpause keeps cleanup receipt and flag':"m:acquire();REFUSE_RELEASE=true;fails(function()m:release()end,'cleanup is pending');assert(PAUSED and GM.bPauseable);REFUSE_RELEASE=false;assert(m:stop());assert(not PAUSED and not GM.bPauseable)",
 'late unpause exception can finish cleanup later':"m:acquire();FAIL_AFTER_RELEASE=true;fails(function()m:release()end,'late release exception');assert(not PAUSED and GM.bPauseable);FAIL_AFTER_RELEASE=false;assert(m:stop());assert(not GM.bPauseable and #CALLS==2)",
 'foreign pause takeover never unpaused':"m:acquire();WS.PauserPlayerState=object('other');local n=#CALLS;local ok,why=m:stop();assert(not ok and why:find('Another pause',1,true));assert(#CALLS==n and PAUSED and GM.bPauseable)",
 'already externally resumed restores own flag only':"m:acquire();PAUSED=false;WS.PauserPlayerState=nil;fails(function()m:requireOwned()end,'no longer owns');assert(m:release());assert(#CALLS==1 and not GM.bPauseable)",
 'external flag edit is preserved':"GM.bPauseable=true;m:acquire();GM.bPauseable=false;fails(function()m:requireOwned()end,'setting changed');assert(m:release());assert(not PAUSED and not GM.bPauseable)",
 'cleanup works outside phase five without active context':"m:acquire();GS.CurrentMatchPhase=7;NO_CONTEXT=true;assert(m:stop());assert(not PAUSED and not GM.bPauseable)",
 'travel replacement retires obsolete receipt without calls':"m:acquire();OBJECTS.world=object('replacement');local n=#CALLS;assert(m:stop());assert(#CALLS==n and PAUSED);assert(m:stop() and #CALLS==n)",
 'destroyed world retires receipt without wrapper writes':"m:acquire();WORLD.alive=false;local n=#CALLS;assert(m:stop());assert(#CALLS==n and GM.bPauseable);assert(m:stop() and #CALLS==n)",
 'retired world receipt allows a later clean scope':"m:acquire();OBJECTS.world=nil;assert(m:stop());OBJECTS.world=WORLD;PAUSED=false;WS.PauserPlayerState=nil;GM.bPauseable=false;assert(m:acquire());assert(m:release());assert(not PAUSED)",
 'recycled address with changed path rejected':"m:acquire();local old=OBJECTS.pc;local fake=object('newpc');fake.id=old.id;OBJECTS.pc=fake;local n=#CALLS;assert(not m:stop());assert(#CALLS==n)",
 'new local controller in same game instance untouched':"m:acquire();LP.PlayerController=object('newpc');local n=#CALLS;assert(not m:stop());assert(#CALLS==n and PAUSED)",
 'driver changed prevents unpause':"m:acquire();WORLD.NetDriver=object('newdriver');local n=#CALLS;assert(not m:stop());assert(#CALLS==n)",
 'world settings replaced prevents unpause':"m:acquire();WS=object('newsettings');local n=#CALLS;assert(not m:stop());assert(#CALLS==n)",
 'playerstate changed prevents unpause':"m:acquire();PC.PlayerState=object('replacementps');local n=#CALLS;assert(not m:stop());assert(#CALLS==n)",
 'lost authority prevents unpause':"m:acquire();PC.authority=false;local n=#CALLS;assert(not m:stop());assert(#CALLS==n)",
 'client connection rejected before pause':"DRIVER.ServerConnection=object('server');fails(function()m:acquire()end,'authority changed');assert(#CALLS==0 and not GM.bPauseable)",
 'phase transition during acquire cleans owned pause':"PAUSE_HOOK=function()GS.CurrentMatchPhase=7 end;fails(function()m:acquire()end,'changed while acquiring');assert(not PAUSED and not GM.bPauseable)",
 'stop during native acquisition safely cancels after return':"PAUSE_HOOK=function()local ok=m:stop();assert(not ok)end;fails(function()m:acquire()end,'changed while acquiring');assert(not PAUSED and not GM.bPauseable and #CALLS==2)",
 'nested acquire cannot add native pause':"PAUSE_HOOK=function()fails(function()m:acquire()end,'already running')end;m:acquire();assert(#CALLS==1);m:release()",
 'nested stop during release does not recurse':"m:acquire();RELEASE_HOOK=function()assert(not m:stop())end;m:release();assert(#CALLS==2 and not PAUSED and not GM.bPauseable)",
 'acquisition error retains uncertain foreign pause':"FAIL_AFTER_PAUSE=true;PAUSE_HOOK=function()WS.PauserPlayerState=object('foreign')end;fails(function()m:acquire()end,'pause cleanup pending');assert(PAUSED and #CALLS==1);WS.PauserPlayerState=nil;PAUSED=false;assert(m:stop());assert(not GM.bPauseable)",
 'twenty save retry start cycles do not leak pause':"for i=1,20 do assert(m:acquire());assert(m:requireOwned());assert(m:release());assert(not PAUSED and not GM.bPauseable)end;assert(#CALLS==40)",
}
results=[]
for name,body in CASES.items():
 lua=LuaRuntime(unpack_returned_tuples=True)
 try:
  lua.execute(SETUP);lua.globals().module=lua.execute(PATH.read_text(encoding='utf-8'));lua.execute('m=module.new(deps())');lua.execute(body)
  results.append({'name':name,'passed':True})
 except Exception as error:results.append({'name':name,'passed':False,'error':str(error)})
report={'passed':sum(x['passed']for x in results),'total':len(results),'sourceSha256':hashlib.sha256(PATH.read_bytes()).hexdigest(),'results':results}
print(json.dumps(report,indent=2))
raise SystemExit(0 if report['passed']==report['total']else 1)
