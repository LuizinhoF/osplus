"""Exercise actual event-armed Kazan cooldown cleanup and ownership boundaries."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE = (ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice.lua').read_text(encoding='utf-8-sig')
START = SOURCE.index('local function cooldownCleanupContext(pc)')
END = SOURCE.index('local function terrainStreaming(world, terrain)', START)
ROUTINE = SOURCE[START:END]
SETUP = r'''
LOGS={};OBJECTS={};CALLS={removals=0,counts=0,finds=0,context=0,abilities=0};TIME=100
lunaMovement={} -- The extracted coordinator region also defines the isolated Luna bridge.
local nativeTime=os.time
os.time=function()return TIME end
state={revision=1};entry={role='host',stage='active',world=1};assignedTravel=false
function valid(o)return o~=nil and o.valid~=false end
function class(o)return valid(o)and o.kind or 'none'end
function path(o)return valid(o)and o.name or nil end
function text(v)return v end
function unwrap(v)return v end
function log(message)LOGS[#LOGS+1]=message end
function has(fragment)
 for _,line in ipairs(LOGS)do if line:find(fragment,1,true)then return true end end
 return false
end
function object(name,id,kind)
 local o={name=name,id=id,kind=kind or name,authority=true}
 function o:GetAddress()return self.id end
 function o:GetWorld()return WORLD end
 function o:HasAuthority()return self.authority end
 OBJECTS[name]=o;return o
end
function array(values)values.GetArrayNum=function(self)return #self end;return values end
function granted(values)
 return setmetatable({ForEach=function(self,visit)
  for slot,handle in pairs(values)do
   visit({get=function()return slot end},{get=function()return {Handle=handle}end})
  end
  if ON_GRANTED then ON_GRANTED()end
 end},{__len=function()local n=0;for _ in pairs(values)do n=n+1 end;return n end})
end
KAZAN_PATHS={
 Closed='Strike_Umbrella_Closed/GA_Strike_Umbrella_Closed',Open='Strike_Umbrella_Open/GA_Strike_Umbrella_Open',
 ShortDash='ShortDash/GA_ShortDash',TopSpin='TopSpin/GA_TopSpin',Float='FloatSting/GA_Float',
 UmbrellaHook='UmbrellaHook/GA_UmbrellaHook',ToOpen='FormSwap/GA_FormSwapToOpen',ToClose='FormSwap/GA_FormSwapToClose',
 Sting='FloatSting/GA_Sting',ClosedAuto='Strike_Umbrella_Closed/GA_Strike_Umbrella_Closed_Auto',
 OpenAuto='Strike_Umbrella_Open/GA_Strike_Umbrella_Open_Auto',
}
function spec(kind,handle,input)
 local relative=KAZAN_PATHS[kind]
 local name=relative and('/Game/Prometheus/Characters/UmbrellaUser/Abilities/'..relative..'.'..relative:match('([^/]+)$')..'_C')or kind
 local ability=object('ability'..handle,handle+9000)
 function ability:GetClass()return {name=name}end
 return {Handle={Handle=handle},Ability=ability,InputID=input,PendingRemove=false,kind=kind}
end
function hasSpec(asc,handle)
 for _,value in ipairs(asc.ActivatableAbilities.Items)do if value.Handle.Handle==handle then return value end end
end
function nativeInput(asc,input)
 local normal,obsolete=0,0
 for _,value in ipairs(asc.ActivatableAbilities.Items)do
  if value.InputID==input and not value.PendingRemove then
   if KAZAN_PATHS[value.kind]then
    obsolete=obsolete+1
    if value.kind=='Closed'or value.kind=='Open'then
     asc.effects[#asc.effects+1]={kind=value.kind=='Closed'and CLOSED or OPEN,source=asc}
    end
   elseif value.kind=='NormalStrike'then
    local blocked=false
    for _,effect in ipairs(asc.effects)do if effect.kind==CLOSED or effect.kind==OPEN then blocked=true end end
    if not blocked then normal=normal+1 end
   end
  end
 end
 return normal,obsolete
end
WORLD=object('world',1);WORLD.NetDriver={ClientConnections=array({})}
GS={CurrentMatchPhase=5}
function character(id)return {GetCharacterId=function()return id end}end
TARGET=character('CD_Healer')
CLOSED='/Game/Prometheus/Blueprints/Abilities/Strike/GE_StrikeUmbrella_Closed_Cooldown.GE_StrikeUmbrella_Closed_Cooldown_C'
OPEN='/Game/Prometheus/Blueprints/Abilities/Strike/GE_StrikeUmbrella_Open_Cooldown.GE_StrikeUmbrella_Open_Cooldown_C'
object(CLOSED,201,'BlueprintGeneratedClass');object(OPEN,202,'BlueprintGeneratedClass')
function StaticFindObject(name)CALLS.finds=CALLS.finds+1;return OBJECTS[name]end
function makePlayer(id,isLocal)
 local pc=object('pc'..id,id,'PlayerController_Practice_C')
 local ps=object('ps'..id,id+10,'PlayerState_Game_C')
 local pawn=object('pawn'..id,id+20,'C_UmbrellaUser_C')
 local asc=object('asc'..id,id+30,'PMAbilitySystemComponent')
 pc.PlayerState=ps;pc.Pawn=pawn;pc.Player=object('connection'..id,id+40)
 ps.AbilitySystemComponent=asc;ps.ChosenCharacterData=character('CD_UmbrellaUser');ps.bot=false
 function pc:IsLocalController()return isLocal end
 function ps:IsLocalPlayer()return isLocal end
 function ps:IsABot()return self.bot end
 function ps:GetOwner()return pc end
 function ps:GetPawn()return pc.Pawn end
 pawn.PlayerState=ps;pawn.ready=true;pawn.GrantedAbilities=granted({})
 function pawn:GetController()return pc end
 function pawn:IsFullyInitialized()return self.ready end
 function pawn:IsDead()return false end
 asc.OwnerActor=ps;asc.AvatarActor=pawn;asc.removals=0
 asc.ActivatableAbilities={Items=array({})};asc.cleared={}
 function asc:ClearAbility(handle)
  CALLS.abilities=CALLS.abilities+1
  assert(type(handle)=='table'and type(handle.Handle)=='number','native spec handle required')
  if THROW_ABILITY then error('uncertain native ability removal')end
  local values=self.ActivatableAbilities.Items
  for i,value in ipairs(values)do
   if value.Handle.Handle==handle.Handle then
    self.cleared[#self.cleared+1]=handle.Handle
    -- UE ClearAbility uses RemoveAtSwap. Borrowed indices cannot survive it.
    if DEFER_ABILITY then value.PendingRemove=true else values[i]=values[#values];values[#values]=nil end
    break
   end
  end
  if ON_ABILITY then ON_ABILITY(CALLS.abilities)end
 end
 asc.effects={{kind=CLOSED,source=asc},{kind=OPEN,source=asc},
  {kind='NormalStrikeCooldown',source=asc},{kind='SecondaryCooldown',source=asc},
  {kind=CLOSED,source='foreign'}}
 function asc:GetGameplayEffectCount(effectClass,source,ongoing)
  assert(source==self and ongoing==false,'count scope changed')
  CALLS.counts=CALLS.counts+1
  local count=0
  for _,effect in ipairs(self.effects)do
   if effect.kind==effectClass.name and effect.source==source then count=count+1 end
  end
  if ON_COUNT then ON_COUNT(CALLS.counts)end
  return count
 end
 function asc:RemoveActiveGameplayEffectBySourceEffect(effectClass,source,stacks)
  assert(source==self and stacks==-1,'removal scope changed')
  CALLS.removals=CALLS.removals+1;self.removals=self.removals+1
  if THROW_REMOVAL then error('uncertain native mutation')end
  local result={}
  for _,effect in ipairs(self.effects)do
   if not(effect.kind==effectClass.name and effect.source==source)then result[#result+1]=effect end
  end
  self.effects=result
  if ON_REMOVE then ON_REMOVE(CALLS.removals)end
 end
 return pc,ps,pawn,asc
end
HOST,PS,PAWN,ASC=makePlayer(50,true)
PC=HOST
function admitted()CALLS.context=CALLS.context+1;return WORLD,HOST,{},GS end
function readyControlledPawn(pc)
 return valid(pc.Pawn)and pc.Pawn.ready and pc.Pawn.PlayerState==pc.PlayerState
  and pc.PlayerState:GetPawn()==pc.Pawn and pc.Pawn:GetController()==pc
end
function replacePawn(pc,id,kind)
 local ps=pc.PlayerState;local pawn=object('newpawn'..pc.id,pc.id+100,kind or 'C_Healer_C')
 pawn.PlayerState=ps;pawn.ready=true;pawn.GrantedAbilities=granted({})
 function pawn:GetController()return pc end
 pc.Pawn=pawn;ps.ChosenCharacterData=character(id or 'CD_Healer')
 ps.AbilitySystemComponent.AvatarActor=pawn
 return pawn
end
function scalar(value)
 assert(type(value)~='userdata'and type(value)~='function')
 if type(value)=='table'then for k,v in pairs(value)do scalar(k);scalar(v)end end
end
'''
CASES = {
    'host waits for returned request and replacement ready pawn then removes exact self effects once': r'''
      arm();scalar(entry.kazanCooldownDepartures);pump();assert(CALLS.removals==0)
      finish();pump();assert(CALLS.removals==0)
      local pawn=replacePawn(PC);pawn.ready=false;pump();assert(CALLS.removals==0)
      pawn.ready=true;pump();assert(CALLS.removals==2 and entry.kazanCooldownDepartures==nil)
      assert(#ASC.effects==3 and ASC.effects[1].kind=='NormalStrikeCooldown')
      assert(ASC.effects[2].kind=='SecondaryCooldown'and ASC.effects[3].source=='foreign')
      assert(has('effect=GE_StrikeUmbrella_Closed_Cooldown before=1 after=0 character=CD_Healer'))
      local finds,contexts=CALLS.finds,CALLS.context
      for i=1,30 do pump()end
      assert(CALLS.finds==finds and CALLS.context==contexts and CALLS.removals==2)
    ''',
    'host repairs connected remote human without touching host effects': r'''
      local remote,ps,pawn,asc=makePlayer(150,false);PC=remote
      WORLD.NetDriver.ClientConnections=array({remote.Player})
      arm();finish();replacePawn(PC);pump()
      assert(asc.removals==2 and ASC.removals==0 and #asc.effects==3)
      assert(has('local=false'))
    ''',
    'same character request leaves both Kazan cooldowns intact': r'''
      TARGET=character('CD_UmbrellaUser');arm();finish();pump()
      assert(CALLS.removals==0 and entry.kazanCooldownDepartures==nil)
    ''',
    'non Kazan source never arms cleanup': r'''
      PAWN.kind='C_Healer_C';PS.ChosenCharacterData=character('CD_Healer')
      arm();assert(entry.kazanCooldownDepartures==nil)
    ''',
    'guest cannot arm authority cleanup': r'''
      entry.role='guest';arm();assert(entry.kazanCooldownDepartures==nil and CALLS.context==0)
    ''',
    'bot is excluded': r'''
      PS.bot=true;arm();assert(entry.kazanCooldownDepartures==nil and CALLS.removals==0)
    ''',
    'unconnected remote controller is excluded': r'''
      PC=makePlayer(150,false);WORLD.NetDriver.ClientConnections=array({object('other',300)})
      arm();assert(entry.kazanCooldownDepartures==nil and CALLS.removals==0)
    ''',
    'player state replacement retires pending work': r'''
      arm();finish();PS.id=400;replacePawn(PC);pump()
      assert(entry.kazanCooldownDepartures==nil and CALLS.removals==0)
    ''',
    'ability system replacement retires pending work': r'''
      arm();finish();ASC.id=400;replacePawn(PC);pump()
      assert(entry.kazanCooldownDepartures==nil and CALLS.removals==0)
    ''',
    'world change drops pending work before object resolution': r'''
      arm();finish();entry.world=400;pump()
      assert(entry.kazanCooldownDepartures==nil and CALLS.finds==0)
    ''',
    'reentry revision drops pending work before object resolution': r'''
      arm();finish();state.revision=2;pump()
      assert(entry.kazanCooldownDepartures==nil and CALLS.finds==0)
    ''',
    'map transition retires pending work': r'''
      arm();finish();entry.mapSelection={};pump()
      assert(entry.kazanCooldownDepartures==nil and CALLS.finds==0)
    ''',
    'stop retires pending work': r'''
      arm();finish();entry.stage='failed';pump()
      assert(entry.kazanCooldownDepartures==nil and CALLS.finds==0)
    ''',
    'native handoff retires pending work': r'''
      arm();finish();assignedTravel=true;pump()
      assert(entry.kazanCooldownDepartures==nil and CALLS.finds==0)
    ''',
    'timeout retires pending work without acting on old pawn': r'''
      arm();finish();TIME=115;pump()
      assert(entry.kazanCooldownDepartures==nil and CALLS.finds==0)
    ''',
    'unexpected destination character is never cleaned': r'''
      arm();finish();replacePawn(PC,'CD_FlexibleBrawler','C_FlexibleBrawler_C');pump()
      assert(entry.kazanCooldownDepartures==nil and CALLS.removals==0)
    ''',
    'new Kazan pawn preserves its current cooldowns': r'''
      arm();finish();replacePawn(PC,'CD_Healer','C_UmbrellaUser_C');pump()
      assert(entry.kazanCooldownDepartures==nil and CALLS.removals==0)
    ''',
    'uncertain native removal is never retried': r'''
      arm();finish();replacePawn(PC);THROW_REMOVAL=true;pump()
      assert(entry.kazanCooldownDepartures==nil and CALLS.removals==1)
      THROW_REMOVAL=false;for i=1,10 do pump()end;assert(CALLS.removals==1)
    ''',
    'absent cooldown class is never loaded or replaced by a broader removal': r'''
      arm();finish();replacePawn(PC);OBJECTS[CLOSED]=nil;OBJECTS[OPEN]=nil;pump()
      assert(entry.kazanCooldownDepartures==nil and CALLS.removals==0)
    ''',
    'no obsolete self effect avoids a native mutation': r'''
      ASC.effects={{kind='NormalStrikeCooldown',source=ASC},{kind=CLOSED,source='foreign'}}
      arm();finish();replacePawn(PC);pump()
      assert(CALLS.removals==0 and #ASC.effects==2)
      assert(has('effect=GE_StrikeUmbrella_Closed_Cooldown before=0 after=0'))
    ''',
    'count callback stopping Practice prevents removal': r'''
      arm();finish();replacePawn(PC)
      ON_COUNT=function()entry.stage='failed'end;pump()
      assert(CALLS.counts==1 and CALLS.removals==0 and entry.kazanCooldownDepartures==nil)
    ''',
    'count callback changing world prevents removal': r'''
      arm();finish();replacePawn(PC)
      ON_COUNT=function()WORLD.id=1001;entry.world=1001 end;pump()
      assert(CALLS.counts==1 and CALLS.removals==0 and entry.kazanCooldownDepartures==nil)
    ''',
    'count callback replacing PlayerState prevents removal': r'''
      arm();finish();replacePawn(PC)
      ON_COUNT=function()PC.PlayerState=object('replacementPS',500)end;pump()
      assert(CALLS.counts==1 and CALLS.removals==0 and entry.kazanCooldownDepartures==nil)
    ''',
    'removal callback stopping Practice prevents after-count and second class': r'''
      arm();finish();replacePawn(PC)
      ON_REMOVE=function()entry.stage='failed'end;pump()
      assert(CALLS.counts==1 and CALLS.removals==1 and entry.kazanCooldownDepartures==nil)
    ''',
    'removal callback changing world prevents further native operations': r'''
      arm();finish();replacePawn(PC)
      ON_REMOVE=function()WORLD.id=1001;entry.world=1001 end;pump()
      assert(CALLS.counts==1 and CALLS.removals==1 and entry.kazanCooldownDepartures==nil)
    ''',
    'removal callback replacing PlayerState prevents further native operations': r'''
      arm();finish();replacePawn(PC)
      ON_REMOVE=function()PC.PlayerState=object('replacementPS',500)end;pump()
      assert(CALLS.counts==1 and CALLS.removals==1 and entry.kazanCooldownDepartures==nil)
    ''',
    'removal callback deleting session cannot dereference it after return': r'''
      arm();finish();replacePawn(PC)
      ON_REMOVE=function()entry=nil end;pump()
      assert(CALLS.counts==1 and CALLS.removals==1 and entry==nil)
    ''',
    'after-count callback replacing pawn prevents second class': r'''
      arm();finish();replacePawn(PC)
      ON_COUNT=function(call)if call==2 then PC.Pawn=object('foreignpawn',501)end end;pump()
      assert(CALLS.counts==2 and CALLS.removals==1 and entry.kazanCooldownDepartures==nil)
    ''',
    'native callback replacing session preserves new session work': r'''
      arm();finish();replacePawn(PC)
      local newPending={new='newreceipt'}
      ON_REMOVE=function()entry={role='host',stage='active',world=1,kazanCooldownDepartures=newPending}end
      pump();assert(CALLS.counts==1 and CALLS.removals==1 and entry.kazanCooldownDepartures==newPending)
    ''',
    'runtime regression clears old four inputs before first Nao click with no cooldown at readiness': r'''
      ASC.effects={}
      ASC.ActivatableAbilities.Items=array({spec('Closed',70,1),spec('ShortDash',71,2),
       spec('UmbrellaHook',72,3),spec('ToOpen',73,4)})
      arm();finish();local pawn=replacePawn(PC)
      for slot=1,4 do ASC.ActivatableAbilities.Items[#ASC.ActivatableAbilities.Items+1]=spec(slot==1 and 'NormalStrike'or'NaoAbility',84+slot,slot)end
      pawn.GrantedAbilities=granted({[1]=85,[2]=86,[3]=87,[4]=88})
      pump();assert(CALLS.abilities==4 and CALLS.removals==0)
      for handle=70,73 do assert(not hasSpec(ASC,handle))end
      for handle=85,88 do assert(hasSpec(ASC,handle))end
      local fired,obsolete=nativeInput(ASC,1);assert(fired==1 and obsolete==0 and #ASC.effects==0)
      for slot=2,4 do local _,old=nativeInput(ASC,slot);assert(old==0)end
    ''',
    'regression model without departure repair recreates cooldown on Nao click': r'''
      ASC.effects={};ASC.ActivatableAbilities.Items=array({spec('Closed',70,1),spec('NormalStrike',85,1)})
      replacePawn(PC);local fired,obsolete=nativeInput(ASC,1)
      assert(fired==0 and obsolete==1 and #ASC.effects==1)
    ''',
    'open form departure removes all open abilities while preserving current Nao': r'''
      ASC.ActivatableAbilities.Items=array({spec('Open',10,1),spec('TopSpin',11,2),spec('Float',12,3),spec('ToClose',13,4)})
      arm();finish();local pawn=replacePawn(PC)
      ASC.ActivatableAbilities.Items[5]=spec('NormalStrike',80,1);pawn.GrantedAbilities=granted({[1]=80})
      pump();assert(CALLS.abilities==4 and hasSpec(ASC,80)and #ASC.ActivatableAbilities.Items==1)
    ''',
    'both form histories and Kazan only extra abilities retire while shared abilities remain': r'''
      local i=0;for name in pairs(KAZAN_PATHS)do i=i+1;ASC.ActivatableAbilities.Items[i]=spec(name,10+i,i%4+1)end
      ASC.ActivatableAbilities.Items[12]=spec('GA_Strike_Auto_C',90,-1)
      ASC.ActivatableAbilities.Items[13]=spec('GA_Dribble_C',91,-1)
      arm();scalar(entry.kazanCooldownDepartures);finish();replacePawn(PC);pump()
      assert(CALLS.abilities==11 and #ASC.ActivatableAbilities.Items==2 and hasSpec(ASC,90)and hasSpec(ASC,91))
    ''',
    'unbound Kazan auto strikes and Sting are still retired': r'''
      ASC.ActivatableAbilities.Items=array({spec('Sting',70,-1),spec('ClosedAuto',71,-1),spec('OpenAuto',72,-1)})
      arm();finish();replacePawn(PC);pump()
      assert(CALLS.abilities==3 and #ASC.ActivatableAbilities.Items==0)
    ''',
    'repeated Kazan to Nao cycles retire newly captured specs each time': r'''
      for cycle=1,4 do
       PAWN=replacePawn(PC,'CD_UmbrellaUser','C_UmbrellaUser_C')
       PAWN.name='kazancycle'..cycle
       ASC.ActivatableAbilities.Items[#ASC.ActivatableAbilities.Items+1]=spec(cycle%2==0 and'Closed'or'Open',cycle*100,1)
       arm();finish();local pawn=replacePawn(PC)
       ASC.ActivatableAbilities.Items[#ASC.ActivatableAbilities.Items+1]=spec('NormalStrike',cycle*100+1,1)
       pawn.GrantedAbilities=granted({[1]=cycle*100+1});pump()
       assert(not hasSpec(ASC,cycle*100)and hasSpec(ASC,cycle*100+1))
      end
      assert(CALLS.abilities==4)
    ''',
    'remote human cleanup retires only remote captured form handles': r'''
      local remote,ps,pawn,asc=makePlayer(150,false);PC=remote
      WORLD.NetDriver.ClientConnections=array({remote.Player})
      asc.ActivatableAbilities.Items=array({spec('Closed',70,1)})
      ASC.ActivatableAbilities.Items=array({spec('Closed',700,1)})
      arm();finish();replacePawn(PC);pump()
      assert(not hasSpec(asc,70)and hasSpec(ASC,700)and CALLS.abilities==1)
    ''',
    'same character selection never clears current Kazan abilities': r'''
      ASC.ActivatableAbilities.Items=array({spec('Closed',70,1)})
      TARGET=character('CD_UmbrellaUser');arm();finish();pump()
      assert(CALLS.abilities==0 and hasSpec(ASC,70))
    ''',
    'matching form class granted after receipt is never removed': r'''
      ASC.ActivatableAbilities.Items=array({spec('Closed',70,1)})
      arm();finish();replacePawn(PC);ASC.ActivatableAbilities.Items[2]=spec('Closed',80,1);pump()
      assert(CALLS.abilities==1 and not hasSpec(ASC,70)and hasSpec(ASC,80))
    ''',
    'destination granted map protects a captured handle': r'''
      ASC.ActivatableAbilities.Items=array({spec('Closed',70,1)})
      arm();finish();local pawn=replacePawn(PC);pawn.GrantedAbilities=granted({[1]=70});pump()
      assert(CALLS.abilities==0 and hasSpec(ASC,70))
    ''',
    'destination map is reread after each native removal': r'''
      ASC.ActivatableAbilities.Items=array({spec('Closed',70,1),spec('Open',71,1)})
      arm();finish();local pawn=replacePawn(PC)
      ON_ABILITY=function()pawn.GrantedAbilities=granted({[1]=71})end;pump()
      assert(CALLS.abilities==1 and not hasSpec(ASC,70)and hasSpec(ASC,71))
    ''',
    'oversized native spec array rejects receipt without indexing': r'''
      ASC.ActivatableAbilities.Items=setmetatable({GetArrayNum=function()return 1025 end},
       {__index=function()error('must not index oversized array')end})
      arm();finish();replacePawn(PC);pump()
      assert(CALLS.abilities==0 and CALLS.removals==0 and has('Unexpected Practice ability spec count'))
    ''',
    'all cast session above old 128 spec limit can retire exact form handle': r'''
      for i=1,240 do ASC.ActivatableAbilities.Items[i]=spec('Auxiliary',1000+i,-1)end
      ASC.ActivatableAbilities.Items[241]=spec('Closed',70,1)
      arm();finish();replacePawn(PC);pump()
      assert(CALLS.abilities==1 and #ASC.ActivatableAbilities.Items==240 and not hasSpec(ASC,70))
    ''',
    'captured handle with changed class fails closed': r'''
      ASC.ActivatableAbilities.Items=array({spec('Closed',70,1)})
      arm();finish();replacePawn(PC);ASC.ActivatableAbilities.Items[1]=spec('NormalStrike',70,1);pump()
      assert(CALLS.abilities==0 and CALLS.removals==0 and hasSpec(ASC,70))
    ''',
    'already natively retired handle does not receive a second clear': r'''
      ASC.ActivatableAbilities.Items=array({spec('Closed',70,1)})
      arm();finish();replacePawn(PC);ASC.ActivatableAbilities.Items=array({});pump()
      assert(CALLS.abilities==0 and CALLS.removals==2)
    ''',
    'deferred native removal blocks later input and is not retried': r'''
      ASC.ActivatableAbilities.Items=array({spec('Closed',70,1)})
      arm();finish();replacePawn(PC);DEFER_ABILITY=true;pump()
      assert(CALLS.abilities==1 and hasSpec(ASC,70).PendingRemove)
      local _,old=nativeInput(ASC,1);assert(old==0)
      pump();assert(CALLS.abilities==1)
    ''',
    'uncertain native ability clear retires receipt and is never retried': r'''
      ASC.ActivatableAbilities.Items=array({spec('Closed',70,1)})
      arm();finish();replacePawn(PC);THROW_ABILITY=true;pump()
      assert(CALLS.abilities==1 and CALLS.counts==0 and entry.kazanCooldownDepartures==nil)
      THROW_ABILITY=false;pump();assert(CALLS.abilities==1)
    ''',
    'native ability removal stopping Practice prevents all further calls': r'''
      ASC.ActivatableAbilities.Items=array({spec('Closed',70,1),spec('Open',71,1)})
      arm();finish();replacePawn(PC);ON_ABILITY=function()entry.stage='failed'end;pump()
      assert(CALLS.abilities==1 and CALLS.counts==0 and hasSpec(ASC,71))
    ''',
    'native ability removal triggering travel prevents remaining cleanup': r'''
      ASC.ActivatableAbilities.Items=array({spec('Closed',70,1),spec('Open',71,1)})
      arm();finish();replacePawn(PC);ON_ABILITY=function()assignedTravel=true end;pump()
      assert(CALLS.abilities==1 and CALLS.counts==0 and hasSpec(ASC,71))
    ''',
    'native ability removal replacing PlayerState prevents remaining cleanup': r'''
      ASC.ActivatableAbilities.Items=array({spec('Closed',70,1),spec('Open',71,1)})
      arm();finish();replacePawn(PC);ON_ABILITY=function()PC.PlayerState=object('newps',600)end;pump()
      assert(CALLS.abilities==1 and CALLS.counts==0 and hasSpec(ASC,71))
    ''',
    'destination map read stopping Practice prevents first removal': r'''
      ASC.ActivatableAbilities.Items=array({spec('Closed',70,1)})
      arm();finish();replacePawn(PC);ON_GRANTED=function()entry.stage='failed'end;pump()
      assert(CALLS.abilities==0 and CALLS.counts==0)
    ''',
}
hook_start = SOURCE.index('    RegisterHook("/Script/Prometheus.PMPlayerControllerGame:PracticeModeRequestChosenCharacter_Server",')
hook_end = SOURCE.index('\n    if parity then', hook_start)
hook_lua = LuaRuntime(unpack_returned_tuples=True)
hook_lua.execute('''
  local pre,post
  function RegisterHook(route,before,after)pre=before;post=after end
  local counts={lpre=0,kpre=0,kpost=0,npre=0,npost=0}
  local order={}
  -- Luna's actual source/owner cleanup has its own fixtures. Here prove its
  -- integration runs before native departure and the existing observers.
  lunaMovement={departure=function(pc,data)
    assert(pc==11 and data==12);counts.lpre=counts.lpre+1;order[#order+1]='lpre'
  end}
  function observeKazanDeparture(pc,data)
    assert(pc==11 and data==12);counts.kpre=counts.kpre+1;order[#order+1]='kpre'
  end
  function finishKazanDepartureRequest(pc)
    assert(pc==11);counts.kpost=counts.kpost+1;order[#order+1]='kpost'
  end
''' + SOURCE[hook_start:hook_end] + '''
  pre(11,12);order[#order+1]='native';post(11)
  assert(table.concat(order,',')=='lpre,kpre,native,kpost')
  order={}
  abilitySlots={observeDeparture=function(pc,data)
      assert(pc==11 and data==12);counts.npre=counts.npre+1;order[#order+1]='npre'
    end,finishDeparture=function(pc)
      assert(pc==11);counts.npost=counts.npost+1;order[#order+1]='npost'
    end}
  pre(11,12);order[#order+1]='native';post(11)
  assert(table.concat(order,',')=='lpre,kpre,npre,native,kpost,npost')
  assert(counts.lpre==2 and counts.kpre==2 and counts.kpost==2 and counts.npre==1 and counts.npost==1)
''')
assert SOURCE.count('            progressKazanCooldownCleanup()') == 1
for name, body in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(SETUP + ROUTINE + '''
      function arm()observeKazanDeparture(PC,TARGET)end
      function finish()finishKazanDepartureRequest(PC)end
      function pump()progressKazanCooldownCleanup()end
    ''')
    try:
        lua.execute(body)
    except Exception as exc:
        raise RuntimeError(name) from exc
print(json.dumps({'passed': len(CASES)+1, 'cases': list(CASES)+['native request restores Luna before native departure and forwards ordered existing observers with optional module']}, indent=2))
