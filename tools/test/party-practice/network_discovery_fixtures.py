"""Exercise actual network discovery, protocol and lifecycle closures without Unreal."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_network.lua'
SOURCE = SOURCE_PATH.read_text(encoding='utf-8')
PARTY_PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice.lua'
PARTY_SOURCE = PARTY_PATH.read_text(encoding='utf-8-sig')
DISPATCH_SOURCE = PARTY_SOURCE[PARTY_SOURCE.index('local function dispatchPlayerRequest('):
                             PARTY_SOURCE.index('local function prepareQueueHandoff(')] + '\nreturn dispatchPlayerRequest\n'
SETUP = r'''
OBJECTS={};ACTORS={};LOGS={};COUNTS={scan=0,spawn=0,notify=0,dispatch=0};local serial=0
CLASS_PATH='/Game/Mods/OSPlusDebugPartyPracticeBridge/BP_PracticeControls.BP_PracticeControls_C'
function object(path,kind)
 serial=serial+1
 local o={path=path,address=serial,alive=true,kind=kind,world=WORLD,authority=true}
 function o:IsValid()assert(not IN_NOTIFY);return self.alive end
 function o:GetAddress()assert(not IN_NOTIFY);return self.address end
 function o:GetFullName()assert(not IN_NOTIFY);return 'Object '..self.path end
 function o:GetClass()assert(not IN_NOTIFY);return self.kind end
 function o:GetFName()assert(not IN_NOTIFY);return {ToString=function()return self.path:match('([^./]+)$')end}end
 function o:GetWorld()assert(not IN_NOTIFY);return self.world end
 function o:GetOwner()assert(not IN_NOTIFY);return self.owner end
 function o:SetOwner(owner)assert(not IN_NOTIFY);self.owner=owner end
 function o:HasAuthority()assert(not IN_NOTIFY);return self.authority end
 function o:IsActorBeingDestroyed()assert(not IN_NOTIFY);return self.destroying==true end
 function o:IsLocalController()assert(not IN_NOTIFY);return self.localController==true end
 function o:IsABot()assert(not IN_NOTIFY);return self.bot==true end
 function o:IsAnyClass()assert(not IN_NOTIFY);return self==ACTOR_CLASS and self.isClass~=false end
 function o:ForceNetUpdate()assert(not IN_NOTIFY)end
 OBJECTS[path]=o;return o
end
function array(values)values=values or {};function values:GetArrayNum()return #self end;return values end
ACTOR_CLASS=object(CLASS_PATH);PC_CLASS=object('/Game/PlayerController_Practice.PlayerController_Practice_C')
WORLD=object('/World1');DRIVER=object('/Driver1');WORLD.NetDriver=DRIVER;DRIVER.ClientConnections=array()
function controller(path,localController,connection)
 local pc=object(path,PC_CLASS);pc.localController=localController
 pc.Player=connection or object(path..'.Player');pc.NetConnection=connection
 pc.PlayerState=object(path..'.State');pc.PlayerState.owner=pc
 return pc
end
PC=controller('/PC1',true)
CURRENT={world=WORLD,pc=PC,driver=DRIVER,revision=1,role='host',members=1,stage='active'}
function ledger(values)
 local values=values or {}
 return setmetatable({}, {__index=function(_,k)
  if k=='GetArrayNum' then return function()COUNTS.ledger=(COUNTS.ledger or 0)+1;return LEDGER_COUNT or #values end end
  return values[k]
 end,__newindex=function(_,k,v)
  COUNTS.ledgerWrites=(COUNTS.ledgerWrites or 0)+1
  if not DROP_REFERENCE then values[k]=v end
  if ON_REFERENCE then ON_REFERENCE()end
 end})
end
GI=object('/GameInstance');GI.ReferencedObjects=ledger()
function GI:GetWorld()return self.worldOverride or WORLD end
VIEWPORT=object('/Viewport');VIEWPORT.GameInstance=GI
function VIEWPORT:GetWorld()return self.worldOverride or WORLD end
function notify()
 if OBSERVER then
  IN_NOTIFY=true;OBSERVER(setmetatable({},{__index=function()error('Notification touched construction wrapper')end}));IN_NOTIFY=false
 end
end
function channel(path,owner,epoch,authority,silent)
 local actor=object(path,ACTOR_CLASS)
 actor.owner=owner;actor.Epoch=epoch or '';actor.authority=authority~=false
 actor.RequestPending=false;actor.ReplySequence=0;actor.ReplyCode=0;actor.TravelSerial=0;actor.TravelStage=0;actor.TravelMap=''
 function actor:OSPlus_ServerRequest(epoch,seq,kind,id,enabled)
  self.PendingEpoch=epoch;self.PendingSequence=seq;self.PendingKind=kind;self.PendingId=id;self.PendingEnabled=enabled
  self.RequestPending=true
 end
 ACTORS[#ACTORS+1]=actor;if not silent then notify()end;return actor
end
function WORLD:SpawnActor(kind)
 assert(kind==ACTOR_CLASS);COUNTS.spawn=COUNTS.spawn+1
 return channel(self.path..'.Channel'..COUNTS.spawn,nil,'',true)
end
function StaticFindObject(path)assert(not IN_NOTIFY);return OBJECTS[path]end
function FindAllOf(name)
 assert(not IN_NOTIFY);assert(name=='BP_PracticeControls_C','Unexpected global discovery '..name)
 COUNTS.scan=COUNTS.scan+1;return ACTORS
end
function NotifyOnNewObject(path,callback)
 assert(not RUNTIME,'Observer registered after initialization');assert(path==CLASS_PATH)
 COUNTS.notify=COUNTS.notify+1;if FAIL_OBSERVER then error('Fixture notification failure')end
 assert(not OBSERVER,'Observer duplicated');OBSERVER=callback
end
package.loaded.UEHelpers={GetGameViewportClient=function()COUNTS.viewport=(COUNTS.viewport or 0)+1;return VIEWPORT end}
M=assert(load(SOURCE,'party_practice_network.lua','t'))()
PROVIDER={valid=function(o)return o~=nil and o:IsValid()end,context=function()
 if not CURRENT then return end;local c={};for k,v in pairs(CURRENT)do c[k]=v end;return c end,
 loadAsset=function(path)assert(path==CLASS_PATH);COUNTS.loads=(COUNTS.loads or 0)+1;if ON_LOAD then ON_LOAD()end;return ACTOR_CLASS end,
 log=function(msg)LOGS[#LOGS+1]=msg end,
 dispatch=function(pc,kind,id,enabled)COUNTS.dispatch=COUNTS.dispatch+1;DISPATCH={pc=pc,kind=kind,id=id,enabled=enabled}end,
 prepareTravel=function(map,serial)PREPARED={map=map,serial=serial}end,coverReady=function()return true end}
function init()M.init(PROVIDER);RUNTIME=true end
function localChannel()
 for _,a in ipairs(ACTORS)do if a.alive and a.world==WORLD and a.owner==PC then return a end end
end
function readyHost()init();M.tick();M.tick();assert(M.ready());return localChannel()end
function readyGuest()
 CURRENT.role='guest';local actor=channel('/GuestChannel',PC,'guest-epoch',false)
 init();M.tick();actor.RequestPending=false;actor.ReplyCode=1;actor.ReplySequence=actor.PendingSequence
 M.tick();assert(M.ready());return actor
end
function remote(path)
 local connection=object(path..'.Connection');connection.Driver=DRIVER
 local pc=controller(path,false,connection);connection.OwningActor=pc
 DRIVER.ClientConnections[#DRIVER.ClientConnections+1]=connection
 return pc,connection
end
function request(actor,kind,id,seq)
 actor.PendingEpoch=actor.Epoch;actor.PendingSequence=seq or 1;actor.PendingKind=kind
 actor.PendingId=id or '';actor.PendingEnabled=false;actor.RequestPending=true
end
function throws(fn,fragment)
 local ok,err=pcall(fn);assert(not ok,'Expected failure '..fragment)
 assert(tostring(err):find(fragment,1,true),tostring(err))
end
function installGameplayDispatch()
 function M.requireSetupReleased()assert(not SETUP_HELD,'Start the restored setup before changing it')end
 function configurationContext(pc)assert(not CONFIG_BUSY,'Configuration is busy');assert(pc and not pc.PlayerState.bot)end
 function applyTeam(pc,team)GAMEPLAY={kind=2,pc=pc,value=team}end
 function applyAwakeningPreset(preset,id,enabled,unused,pc)GAMEPLAY={kind=preset==0 and 5 or 3,pc=pc,id=id}end
 local adapter={}
 function adapter:setLevel(token,value,pc)assert(token=='self');GAMEPLAY={kind=6,pc=pc,value=value}end
 function adapter:resetCooldowns(pc)GAMEPLAY={kind=7,pc=pc}end
 function adapter:fillEnergy(pc)GAMEPLAY={kind=8,pc=pc}end
 function M.ensureControls()return adapter end
 PROVIDER.dispatch=assert(load(DISPATCH_SOURCE,'dispatchPlayerRequest','t'))()
end
function readyRemote()
 readyHost();CURRENT.members=2;local pc=remote('/Peer2');M.tick();local actor=ACTORS[#ACTORS]
 request(actor,100,'protocol-2');M.tick();assert(actor.ReplyCode==1)
 return pc,actor
end
'''

CASES = {
    'held host setup denies authenticated guest mutations and resumes afterward': '''
      local pc,a=readyRemote();installGameplayDispatch();SETUP_HELD=true
      for i,kind in ipairs({2,3,5,6,7,8})do
        request(a,kind,(kind==2 or kind==6) and '1' or '',i+1);M.tick()
        assert(a.ReplyCode==-1 and GAMEPLAY==nil)
      end
      SETUP_HELD=false;request(a,7,'',8);M.tick();assert(a.ReplyCode==1 and GAMEPLAY.pc==pc)
    ''',
    'host retains exact class before any channel discovery or property initialization': '''
      local old=FindAllOf;FindAllOf=function(name)assert(GI.ReferencedObjects[1]==ACTOR_CLASS);return old(name)end
      readyHost();assert(GI.ReferencedObjects:GetArrayNum()==1 and COUNTS.ledgerWrites==1)
    ''',
    'guest retains class before discovering its nonauthority replicated channel': '''
      PC.authority=false
      local old=FindAllOf;FindAllOf=function(name)assert(GI.ReferencedObjects[1]==ACTOR_CLASS);return old(name)end
      readyGuest();assert(GI.ReferencedObjects:GetArrayNum()==1 and COUNTS.spawn==0)
    ''',
    'retention preserves unrelated and invalid ledger entries and their order': '''
      local first=object('/Unrelated');local dead=object('/Dead');dead.alive=false
      GI.ReferencedObjects=ledger({first,dead});readyHost()
      assert(GI.ReferencedObjects:GetArrayNum()==3 and GI.ReferencedObjects[1]==first
        and GI.ReferencedObjects[2]==dead and GI.ReferencedObjects[3]==ACTOR_CLASS)
    ''',
    'existing exact class is not appended or reordered': '''
      local first=object('/Unrelated');GI.ReferencedObjects=ledger({first,ACTOR_CLASS})
      readyHost();assert(GI.ReferencedObjects:GetArrayNum()==2 and not COUNTS.ledgerWrites)
      assert(GI.ReferencedObjects[1]==first and GI.ReferencedObjects[2]==ACTOR_CLASS)
    ''',
    'retention unwraps native remote parameter ledger items': '''
      GI.ReferencedObjects=ledger({REFERENCE_CONNECTION(ACTOR_CLASS)})
      readyHost();assert(GI.ReferencedObjects:GetArrayNum()==1 and not COUNTS.ledgerWrites)
    ''',
    'twenty stops and world transfers preserve one native class reference': '''
      readyHost();local cls=ACTOR_CLASS;local spawn=WORLD.SpawnActor
      for i=2,21 do
       M.stop();assert(GI.ReferencedObjects[1]==cls)
       WORLD=object('/World'..i);WORLD.NetDriver=DRIVER;WORLD.SpawnActor=spawn
       PC.world=WORLD;PC.PlayerState.world=WORLD;CURRENT.world=WORLD;CURRENT.revision=i
       M.tick();M.tick();assert(M.ready() and localChannel().kind==cls)
      end
      assert(COUNTS.spawn==21 and COUNTS.ledgerWrites==1 and GI.ReferencedObjects:GetArrayNum()==1)
    ''',
    'idle ticks and readiness perform no additional retention lookup or ledger access': '''
      readyHost();local v,l,w,n=COUNTS.viewport,COUNTS.ledger,COUNTS.ledgerWrites,COUNTS.loads
      for i=1,100 do M.tick();assert(M.ready())end
      assert(COUNTS.viewport==v and COUNTS.ledger==l and COUNTS.ledgerWrites==w and COUNTS.loads==n)
    ''',
    'game instance replacement rejects before discovery or spawning another helper': '''
      readyHost();M.stop();local scans=COUNTS.scan
      VIEWPORT.GameInstance=object('/ReplacementGI');VIEWPORT.GameInstance.ReferencedObjects=ledger()
      throws(M.tick,'game instance changed');assert(COUNTS.scan==scans and COUNTS.spawn==1)
      assert(GI.ReferencedObjects[1]==ACTOR_CLASS)
    ''',
    'retained class replacement is rejected before reflected channel access': '''
      readyHost();M.stop();local prior=ACTOR_CLASS;ACTOR_CLASS=object(CLASS_PATH);local scans=COUNTS.scan
      throws(M.tick,'Retained Practice control class changed');assert(COUNTS.scan==scans and COUNTS.spawn==1)
      assert(GI.ReferencedObjects[1]==prior)
    ''',
    'game instance replacement during loading leaves the original ledger unchanged': '''
      ON_LOAD=function()VIEWPORT.GameInstance=object('/OtherGI');VIEWPORT.GameInstance.ReferencedObjects=ledger()end
      init();throws(M.tick,'game instance changed while loading')
      assert(GI.ReferencedObjects:GetArrayNum()==0 and COUNTS.scan==0 and COUNTS.spawn==0)
    ''',
    'admission revoked during class loading prevents retention and discovery': '''
      ON_LOAD=function()CURRENT=nil end;init();throws(M.tick,'retention context changed')
      assert(GI.ReferencedObjects:GetArrayNum()==0 and COUNTS.scan==0 and COUNTS.spawn==0)
    ''',
    'revision change during class loading rejects stale retention scope': '''
      ON_LOAD=function()CURRENT.revision=2 end;init();throws(M.tick,'retention context changed')
      assert(GI.ReferencedObjects:GetArrayNum()==0 and COUNTS.scan==0)
    ''',
    'nonlocal PC and mismatched viewport fail before loading helper class': '''
      PC.localController=false;init();throws(M.tick,'retention context changed');assert(not COUNTS.loads)
      PC.localController=true;VIEWPORT.worldOverride=object('/WrongWorld')
      throws(M.tick,'retention context changed');assert(not COUNTS.loads)
    ''',
    'invalid or foreign loaded asset cannot be retained': '''
      init();ACTOR_CLASS.isClass=false;throws(M.tick,'class unavailable')
      ACTOR_CLASS.isClass=true;ACTOR_CLASS.path='/ForeignClass';throws(M.tick,'class unavailable')
      assert(GI.ReferencedObjects:GetArrayNum()==0 and COUNTS.scan==0)
    ''',
    'bounded ledger and failed append readback prevent all property access': '''
      LEDGER_COUNT=4096;init();throws(M.tick,'reference ledger is unavailable')
      LEDGER_COUNT=nil;DROP_REFERENCE=true;throws(M.tick,'retention did not apply')
      assert(GI.ReferencedObjects:GetArrayNum()==0 and COUNTS.scan==0 and COUNTS.spawn==0)
    ''',
    'post-append scope revocation does not publish a session or duplicate retained class on retry': '''
      ON_REFERENCE=function()CURRENT.revision=2;ON_REFERENCE=nil end
      init();throws(M.tick,'retention context changed');assert(COUNTS.scan==0 and COUNTS.spawn==0)
      assert(GI.ReferencedObjects:GetArrayNum()==1);M.tick();M.tick();assert(M.ready())
      assert(COUNTS.ledgerWrites==1 and GI.ReferencedObjects[1]==ACTOR_CLASS)
    ''',
    'one initialization observer only, construction callback retains no engine wrapper': '''
      init();assert(COUNTS.notify==1);notify();notify();throws(function()M.init(PROVIDER)end,'already initialized')
      assert(COUNTS.notify==1)
    ''',
    'host idle ticks and readiness reuse checked scalar channels without global scans': '''
      readyHost();local scans=COUNTS.scan
      for i=1,100 do M.tick();assert(M.ready());assert(M.ready())end
      assert(COUNTS.scan==scans and COUNTS.spawn==1)
    ''',
    'guest idle ticks and readiness reuse checked scalar channels without global scans': '''
      readyGuest();local scans=COUNTS.scan
      for i=1,100 do M.tick();assert(M.ready())end
      assert(COUNTS.scan==scans and COUNTS.spawn==0)
    ''',
    'missing replicated channel retries once per pump, not for repeated readiness queries': '''
      CURRENT.role='guest';init();M.tick();assert(COUNTS.scan==1)
      for i=1,10 do assert(not M.ready())end;assert(COUNTS.scan==1)
      M.tick();assert(COUNTS.scan==2)
      local a=channel('/LateChannel',PC,'late',false);M.tick();assert(a.PendingKind==100)
      a.RequestPending=false;a.ReplyCode=1;a.ReplySequence=a.PendingSequence;M.tick();assert(M.ready())
    ''',
    'new actor notification refreshes only once after construction completes': '''
      readyHost();local scans=COUNTS.scan
      local foreign=object('/ForeignOwner');channel('/OtherChannel',foreign,'other')
      M.tick();assert(COUNTS.scan==scans+1);M.tick();assert(COUNTS.scan==scans+1)
    ''',
    'owner assigned after construction discovery is rechecked on explicit request': '''
      local actor=readyGuest();local late=channel('/LateOwner',nil,actor.Epoch,false)
      M.tick();late.owner=PC
      throws(function()M.request(2,'team',false)end,'Duplicate owned Practice control channel')
    ''',
    'new native connection adds one authenticated controller and channel': '''
      readyHost();CURRENT.members=2;local pc=remote('/Peer2');M.tick()
      assert(COUNTS.spawn==2);local actor=ACTORS[#ACTORS];assert(actor.owner==pc)
      request(actor,100,'protocol-2');M.tick();assert(actor.ReplyCode==1)
      local scans=COUNTS.scan;M.tick();assert(COUNTS.scan==scans)
    ''',
    'connecting peer waits for its live owning-controller relationships': '''
      readyHost();CURRENT.members=2;local pc,connection=remote('/Peer2');pc.NetConnection=nil
      M.tick();assert(COUNTS.spawn==1)
      pc.NetConnection=connection;M.tick();assert(COUNTS.spawn==2)
    ''',
    'native connection array accepts an already-unwrapped UObject userdata': '''
      readyHost();CURRENT.members=2;local pc,connection=remote('/Peer2')
      DRIVER.ClientConnections[1]=RAW_CONNECTION(connection)
      assert(type(DRIVER.ClientConnections[1])=='userdata');M.tick();assert(COUNTS.spawn==2)
    ''',
    'native connection array unwraps a RemoteUnrealParam userdata': '''
      readyHost();CURRENT.members=2;local pc,connection=remote('/Peer2')
      DRIVER.ClientConnections[1]=REFERENCE_CONNECTION(connection)
      assert(type(DRIVER.ClientConnections[1])=='userdata');M.tick();assert(COUNTS.spawn==2)
    ''',
    'foreign connection driver cannot become a control owner': '''
      readyHost();CURRENT.members=2;local pc,connection=remote('/Peer2');connection.Driver=object('/ForeignDriver')
      throws(M.tick,'connection driver changed');assert(COUNTS.spawn==1)
    ''',
    'duplicate native connection ownership is rejected': '''
      readyHost();CURRENT.members=3;local pc,connection=remote('/Peer2')
      DRIVER.ClientConnections[#DRIVER.ClientConnections+1]=connection
      throws(M.tick,'Duplicate Practice connection owner')
    ''',
    'remote authority and player-state owner are checked on every idle tick': '''
      readyHost();CURRENT.members=2;local pc=remote('/Peer2');M.tick()
      pc.authority=false;throws(M.tick,'not an authoritative player')
      pc.authority=true;pc.PlayerState.owner=PC;throws(M.tick,'not an authoritative player')
    ''',
    'duplicate owned channel after notification is rejected before readiness': '''
      local actor=readyGuest();channel('/Duplicate',PC,actor.Epoch,false)
      assert(not M.ready());throws(M.tick,'Duplicate owned Practice control channel')
    ''',
    'explicit guest request finds a late duplicate even without construction notification': '''
      local actor=readyGuest();channel('/LateDuplicate',PC,actor.Epoch,false,true)
      throws(function()M.request(2,'team',false)end,'Duplicate owned Practice control channel')
    ''',
    'incoming host request forces duplicate audit before dispatch': '''
      local actor=readyHost();channel('/SilentDuplicate',PC,actor.Epoch,true,true)
      request(actor,2,'team',2);throws(M.tick,'Duplicate owned Practice control channel')
      assert(COUNTS.dispatch==0)
    ''',
    'deleted and replaced local channels fail established session receipts': '''
      local actor=readyGuest();actor.alive=false
      channel(actor.path,PC,actor.Epoch,false,true)
      assert(not M.ready());throws(M.tick,'Owned Practice control channel changed')
    ''',
    'reowned cached channel fails before any pending request dispatch': '''
      local actor=readyHost();actor.owner=object('/ForeignOwner')
      throws(M.tick,'Owned Practice control channel disappeared');assert(COUNTS.dispatch==0)
    ''',
    'cached class world authority and epoch are checked live': '''
      local actor=readyGuest();actor.Epoch='changed';assert(not M.ready())
      throws(M.tick,'Owned Practice control channel changed')
    ''',
    'same-address-name receipt does not permit wrong class': '''
      local actor=readyGuest();actor.kind=object('/OtherClass');assert(not M.ready())
      throws(M.tick,'Owned Practice control channel changed')
    ''',
    'cached guest authority is not accepted after it changes': '''
      local actor=readyGuest();actor.authority=true;assert(not M.ready())
      throws(M.tick,'Owned Practice control channel changed')
    ''',
    'cached channel must still belong to the current world': '''
      local actor=readyGuest();actor.world=object('/ForeignWorld');assert(not M.ready())
      throws(M.tick,'Owned Practice control channel changed')
    ''',
    'driver or revision change retires request and handshake receipts': '''
      readyGuest();CURRENT.revision=2;assert(not M.ready());M.tick();assert(not M.ready())
      local actor=localChannel();actor.RequestPending=false;actor.ReplyCode=1;actor.ReplySequence=actor.PendingSequence
      M.tick();assert(M.ready());WORLD.NetDriver=object('/NewDriver');assert(not M.ready())
    ''',
    'travel requires freshly unique ready channels for every native member': '''
      readyHost();CURRENT.members=2;local pc=remote('/Peer2');M.tick();local actor=ACTORS[#ACTORS]
      throws(function()M.beginTravel('GTD_OniVillage')end,'not ready for map changes')
      request(actor,100,'protocol-2');M.tick();local serial=M.beginTravel('GTD_OniVillage')
      assert(not M.travelCovered(serial));request(actor,90,tostring(serial),2);M.tick();assert(M.travelCovered(serial))
    ''',
    'travel discovers silently introduced duplicate before announcing': '''
      local actor=readyHost();channel('/SilentDuplicate',PC,actor.Epoch,true,true)
      throws(function()M.beginTravel('GTD_OniVillage')end,'Duplicate owned Practice control channel')
      assert(actor.TravelStage==0)
    ''',
    'travel catches a duplicate owner assigned after notification was consumed': '''
      local actor=readyHost();local late=channel('/LateTravelOwner',nil,actor.Epoch,true)
      M.tick();late.owner=PC
      throws(function()M.beginTravel('GTD_OniVillage')end,'Duplicate owned Practice control channel')
      assert(actor.TravelStage==0)
    ''',
    'departed native peer cannot dispatch through its retained actor or roster receipt': '''
      readyHost();CURRENT.members=2;local pc=remote('/Peer2');M.tick();local actor=ACTORS[#ACTORS]
      request(actor,100,'protocol-2');M.tick();request(actor,2,'team',2)
      DRIVER.ClientConnections=array();CURRENT.members=1;M.tick()
      assert(COUNTS.dispatch==0 and actor.RequestPending==true and M.ready())
    ''',
    'world travel creates fresh channels and rejects old-world discovery': '''
      local old=readyHost();local spawn=WORLD.SpawnActor
      WORLD=object('/World2');WORLD.NetDriver=DRIVER;WORLD.SpawnActor=spawn
      PC.world=WORLD;PC.PlayerState.world=WORLD;CURRENT.world=WORLD;CURRENT.revision=2
      M.tick();assert(COUNTS.spawn==2);M.tick();assert(M.ready());assert(localChannel()~=old)
    ''',
    'stopping drops scalar discovery and readiness without re-registering': '''
      readyHost();M.stop();assert(not M.ready());CURRENT=nil;M.tick();assert(COUNTS.notify==1)
    ''',
    'observer failure keeps one fallback discovery pass per idle tick': '''
      FAIL_OBSERVER=true;readyHost();local scans=COUNTS.scan
      M.tick();assert(COUNTS.scan==scans+1);assert(M.ready());assert(COUNTS.scan==scans+1)
      assert(LOGS[1]:find('keeps its existing fallback',1,true))
    ''',
    'protocol one cannot dispatch a level request until protocol two is acknowledged': '''
      readyHost();CURRENT.members=2;local pc=remote('/Peer2');M.tick();local a=ACTORS[#ACTORS]
      installGameplayDispatch();request(a,100,'protocol-1');M.tick();assert(a.ReplyCode==-1)
      request(a,6,'7',2);M.tick();assert(a.ReplyCode==-1 and GAMEPLAY==nil)
      request(a,100,'protocol-2',3);M.tick();assert(a.ReplyCode==1)
      request(a,6,'7',4);M.tick();assert(a.ReplyCode==1 and GAMEPLAY.pc==pc and GAMEPLAY.value==7)
    ''',
    'new self level cooldown and energy requests preserve native RPC owner': '''
      local pc,a=readyRemote();installGameplayDispatch()
      request(a,6,'0',2);M.tick();assert(a.ReplyCode==1 and GAMEPLAY.kind==6 and GAMEPLAY.pc==pc and GAMEPLAY.value==0)
      request(a,7,'',3);M.tick();assert(a.ReplyCode==1 and GAMEPLAY.kind==7 and GAMEPLAY.pc==pc)
      request(a,8,'',4);M.tick();assert(a.ReplyCode==1 and GAMEPLAY.kind==8 and GAMEPLAY.pc==pc)
    ''',
    'new level payload accepts only bounded decimal scalar values': '''
      local pc,a=readyRemote();installGameplayDispatch()
      for i,id in ipairs({'-1','1.5','101','NaN','0x2','target_1_3','5,otherPlayer',''})do
        GAMEPLAY=nil;request(a,6,id,i+1);M.tick();assert(a.ReplyCode==-1 and GAMEPLAY==nil,id)
      end
    ''',
    'cooldown and energy reject target payload and nonempty enabled flag': '''
      local pc,a=readyRemote();installGameplayDispatch()
      request(a,7,'otherPlayer',2);M.tick();assert(a.ReplyCode==-1 and GAMEPLAY==nil)
      request(a,8,'otherPlayer',3);M.tick();assert(a.ReplyCode==-1 and GAMEPLAY==nil)
      request(a,7,'',4);a.PendingEnabled=true;M.tick();assert(a.ReplyCode==-1 and GAMEPLAY==nil)
      request(a,8,'',5);a.PendingEnabled=true;M.tick();assert(a.ReplyCode==-1 and GAMEPLAY==nil)
    ''',
    'level rejects a nonempty enabled flag': '''
      local pc,a=readyRemote();installGameplayDispatch()
      request(a,6,'7',2);a.PendingEnabled=true;M.tick();assert(a.ReplyCode==-1 and GAMEPLAY==nil)
    ''',
    'removed cycle awakenings kind four is denied before gameplay dispatch': '''
      local pc,a=readyRemote();installGameplayDispatch();request(a,4,'',2);M.tick()
      assert(a.ReplyCode==-1 and GAMEPLAY==nil)
    ''',
    'shared host operations are not guest request kinds': '''
      local pc,a=readyRemote();installGameplayDispatch()
      for i,kind in ipairs({1,9,10,11,12})do request(a,kind,'GTD_Lab',i+1);M.tick();assert(a.ReplyCode==-1 and GAMEPLAY==nil)end
    ''',
    'new actions cannot enter an active configuration exclusion': '''
      local pc,a=readyRemote();installGameplayDispatch();CONFIG_BUSY=true
      request(a,6,'7',2);M.tick();assert(a.ReplyCode==-1 and GAMEPLAY==nil)
    ''',
    'new actions are consumed once before a reentrant native callback': '''
      local pc,a=readyRemote();local count=0
      PROVIDER.dispatch=function(owner,kind,id,enabled)
        assert(a.RequestPending==false and owner==pc and kind==8);count=count+1
        M.tick()
      end
      request(a,8,'',2);M.tick();assert(a.ReplyCode==1 and count==1)
      request(a,8,'',2);M.tick();assert(count==1)
    ''',
    'new actions remain denied during the party map barrier': '''
      local pc,a=readyRemote();installGameplayDispatch();M.beginTravel('GTD_ClarionCorpProjectObscura')
      request(a,6,'7',2);M.tick();assert(a.ReplyCode==-1 and GAMEPLAY==nil)
    ''',
    'terrain variant ID is retained rather than collapsed to persistent map': '''
      local pc,a=readyRemote();local serial=M.beginTravel('GTD_ClarionCorpProjectObscura')
      assert(a.TravelMap=='GTD_ClarionCorpProjectObscura' and localChannel().TravelMap==a.TravelMap)
      request(a,90,tostring(serial),2);M.tick();assert(M.travelCovered(serial))
    ''',
    'guest receives the exact second terrain variant ID and acknowledges cover': '''
      local a=readyGuest();a.TravelMap='GTD_ClarionCorpProjectExpanse';a.TravelStage=1;a.TravelSerial=9
      M.tick();assert(PREPARED.map=='GTD_ClarionCorpProjectExpanse' and PREPARED.serial==9)
      assert(a.PendingKind==90 and a.PendingId=='9' and not M.ready())
    ''',
    'guest cannot announce shared map travel': '''
      readyGuest();throws(function()M.beginTravel('GTD_ClarionCorpDefault')end,'Only a ready host')
    ''',
}

class RawConnection:
    """A Python userdata forwarding to the reflected UObject double, without get()."""

    def __init__(self, value):
        self.value = value
        self.Driver = value['Driver']
        self.OwningActor = value['OwningActor']

    def IsValid(self):
        return self.value['alive']

    def GetAddress(self):
        return self.value['address']

    def GetFullName(self):
        return 'Object ' + self.value['path']


class ReferenceConnection:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


results = []
for name, body in CASES.items():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.globals().SOURCE = SOURCE
    runtime.globals().DISPATCH_SOURCE = DISPATCH_SOURCE
    runtime.globals().RAW_CONNECTION = RawConnection
    runtime.globals().REFERENCE_CONNECTION = ReferenceConnection
    try:
        runtime.execute(SETUP)
        runtime.execute(body)
    except Exception as error:
        raise AssertionError(name) from error
    results.append({'name': name, 'passed': True})
print(json.dumps({'source': str(SOURCE_PATH.resolve()),
                  'sha256': hashlib.sha256(SOURCE.encode()).hexdigest(),
                  'dispatch_source_sha256': hashlib.sha256(PARTY_PATH.read_bytes()).hexdigest(),
                  'passed': len(results), 'cases': results}, indent=2))
