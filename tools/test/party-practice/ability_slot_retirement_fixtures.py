"""Run the slot adapter against native-style grant, scope-lock and removal lifetimes."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE_PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/local_practice_ability_slots.lua'
SOURCE = SOURCE_PATH.read_text(encoding='utf-8-sig')
SETUP = r'''
OBJECTS={};LOGS={};CALLS={clear=0,validate=0,find=0};TIME=100;NEXT=100
os.time=function()return TIME end
function object(name,id,kind)
 local o={name=name,id=id,kind=kind or name,valid=true,authority=true,bIsAbilityEnding=false}
 function o:IsValid()return self.valid end
 function o:GetAddress()return self.id end
 function o:GetFullName()return self.kind..' '..self.name end
 function o:GetClass()
  local k=self.kind
  return {IsValid=function()return true end,GetFullName=function()return 'BlueprintGeneratedClass '..k end,
   GetFName=function()return {ToString=function()return k end}end}
 end
 function o:GetWorld()return WORLD end
 function o:HasAuthority()return self.authority end
 OBJECTS[name]=o;return o
end
ROUTE='/Script/Prometheus.PMCharacter:SetNewAbilityForSlot'
object(ROUTE,900,'Function')
function StaticFindObject(name)CALLS.find=CALLS.find+1;return OBJECTS[name]end
function RegisterHook(route,pre,post)
 assert(route==ROUTE);PRE=pre;POST=post
 CALLS.hooks=(CALLS.hooks or 0)+1
 if THROW_REGISTER then error('ambiguous native hook registration')end
end
function array(values)values.GetArrayNum=function(self)return #self end;return values end
function map(values)
 return setmetatable({ForEach=function(self,visit)
  for slot,handle in pairs(values)do
   visit({get=function()return slot end},{get=function()return {Handle=handle}end})
  end
 end},{__len=function()local n=0;for _ in pairs(values)do n=n+1 end;return n end})
end
function classes(values)
 return setmetatable({ForEach=function(self,visit)
  for slot,value in pairs(values)do
   visit({get=function()return slot end},{get=function()return value end})
  end
 end},{__len=function()local n=0;for _ in pairs(values)do n=n+1 end;return n end})
end
NAMES={Bomb='Primary/GA_GrowingBomb',BombRecast='Primary/GA_GrowingBombRecast',
 Heal='Special/GA_HealDash',HealRecast='Special/GA_BlindingAegisHealerRecast'}
CLASSES={};DATA={}
for key,relative in pairs(NAMES)do
 local leaf=relative:match('([^/]+)$')
 CLASSES[key]='/Game/Prometheus/Characters/Healer/Abilities/'..relative..'.'..leaf..'_C'
 local name='AD_'..leaf:sub(4)
 DATA[key]=object('/Game/Prometheus/DataAssets/AbilityData/'..name..'.'..name,1000+#relative,'AbilityData')
end
for key,entry in pairs({
 XStrike={'AD_Strike_Med_HulkingBeast','Blueprints/Abilities/Strike/GA_Strike_Med_HulkingBeast'},
 XBrawl={'AD_XStrike','Characters/HulkingBeast/Abilities/XStrike/GA_XStrike'},
 ZenStrike={'AD_Strike_FlashySwordsman','Blueprints/Abilities/Strike/GA_FlashySwordsman_Strike'},
 ZenDash={'AD_LightDash','Characters/FlashySwordsman/Abilities/LightDash/GA_LightDash'},
 MakoStrike={'AD_DrumOniStrike','Characters/DrumOni/Abilities/StrikePassive/GA_DrumOniStrike'},
 MakoEnhanced={'AD_DrumOniStrikeEnhanced','Characters/DrumOni/Abilities/StrikePassive/GA_DrumOniStrikeEnhanced'}
})do
 local leaf=entry[2]:match('([^/]+)$')
 CLASSES[key]='/Game/Prometheus/'..entry[2]..'.'..leaf..'_C'
 DATA[key]=object('/Game/Prometheus/DataAssets/AbilityData/'..entry[1]..'.'..entry[1],2000+#entry[1],'AbilityData')
end
function spec(kind,handle,input,active)
 local a=object('ability'..handle,handle+10000,CLASSES[kind] or kind)
 return {Handle={Handle=handle},Ability=a,InputID=input,ActiveCount=active or 0,
  PendingRemove=false,RemoveAfterActivation=false,kind=kind,
  NonReplicatedInstances=array({}),ReplicatedInstances=array({})}
end
function has(asc,handle)
 for _,v in ipairs(asc.ActivatableAbilities.Items)do if v.Handle.Handle==handle then return v end end
end
function inputs(asc,input)
 local result=0
 for _,v in ipairs(asc.ActivatableAbilities.Items)do
  if v.InputID==input and not v.PendingRemove and not v.RemoveAfterActivation then result=result+1 end
 end
 return result
end
WORLD=object('world',1,'World')
HEALER=object('/Game/Prometheus/DataAssets/CharacterData/CD_Healer.CD_Healer',700,'CharacterData')
OTHER=object('/Game/Prometheus/DataAssets/CharacterData/CD_FlexibleBrawler.CD_FlexibleBrawler',701,'CharacterData')
function player(id,remote)
 local pc=object('pc'..id,id,'PlayerController_Practice_C')
 local ps=object('ps'..id,id+10,'PlayerState_Game_C')
 local pawn=object('pawn'..id,id+20,'C_Healer_C')
 local asc=object('asc'..id,id+30,'PMAbilitySystemComponent')
 pc.PlayerState=ps;pc.Pawn=pawn;pc.remote=remote;pc.connected=true
 ps.AbilitySystemComponent=asc;ps.ChosenCharacterData=HEALER;ps.bot=false;pawn.PlayerState=ps;pawn.ready=true
 function pawn:GetController()return pc end
 function pawn:IsFullyInitialized()return self.ready end
 function pawn:IsDead()return self.dead==true end
 function pawn:IsActorBeingDestroyed()return self.destroying==true end
 function ps:GetOwner()return pc end
 function ps:GetPawn()return pc.Pawn end
 function ps:IsABot()return self.bot end
 asc.OwnerActor=ps;asc.AvatarActor=pawn;asc.ActivatableAbilities={Items=array({})};asc.cleared={}
 pawn.grants={};pawn.GrantedAbilities=map(pawn.grants)
 pawn.abilityClasses={};pawn.CharacterAbilities=classes(pawn.abilityClasses)
 function asc:ClearAbility(handle)
  assert(type(handle)=='table'and type(handle.Handle)=='number')
 CALLS.clear=CALLS.clear+1;self.cleared[#self.cleared+1]=handle.Handle
  if THROW_CLEAR then error('uncertain native result')end
  -- Native ClearAbility removes exact pending adds before consulting Items or
  -- the ability-list lock. GiveAbility has not activated these queued specs.
  for index,entry in ipairs(QUEUED or {})do
   if entry.pawn.PlayerState.AbilitySystemComponent==self and entry.spec.Handle.Handle==handle.Handle then
    assert(entry.spec.ActiveCount==0,'QUEUED GIVE MUST NOT BE ACTIVATED')
    table.remove(QUEUED,index)
    if ON_CLEAR then ON_CLEAR()end
    return
   end
  end
  local values=self.ActivatableAbilities.Items
  for index,v in ipairs(values)do
   if v.Handle.Handle==handle.Handle then
    assert(v.ActiveCount==0,'MUST NOT CANCEL AN ACTIVE ABILITY')
    if DEFER_CLEAR then v.PendingRemove=true
    elseif IGNORE_CLEAR then
    else values[index]=values[#values];values[#values]=nil end
    break
   end
  end
  if ON_CLEAR then ON_CLEAR()end
 end
 return pc,ps,pawn,asc
end
PC,PS,PAWN,ASC=player(10,false)
function validate(pawn)
 CALLS.validate=CALLS.validate+1
 assert(ADMITTED~=false,'Practice not admitted')
 local pc=pawn:GetController();assert(pc.connected,'Remote human disconnected')
 if ON_VALIDATE then ON_VALIDATE()end
 return WORLD,pc,pc.PlayerState,pc.PlayerState.AbilitySystemComponent
end
function log(v)LOGS[#LOGS+1]=v end
function grant(pawn,kind,handle,input,active)
 local asc=pawn.PlayerState.AbilitySystemComponent
 asc.ActivatableAbilities.Items[#asc.ActivatableAbilities.Items+1]=spec(kind,handle,input,active)
 pawn.grants[input]=handle
 pawn.abilityClasses[input]=object(CLASSES[kind] or kind,handle+20000,'BlueprintGeneratedClass')
end
function swap(pawn,kind,slot)
 PRE(pawn,DATA[kind],slot)
 NEXT=NEXT+1;local handle=NEXT
 grant(pawn,kind,handle,slot)
 if IN_NATIVE then IN_NATIVE(pawn,kind,slot)end
 POST(pawn,DATA[kind],slot)
 return handle
end
QUEUED={}
function queuedSwap(pawn,kind,slot)
 PRE(pawn,DATA[kind],slot)
 NEXT=NEXT+1;local handle=NEXT
 QUEUED[#QUEUED+1]={pawn=pawn,spec=spec(kind,handle,slot)}
 pawn.grants[slot]=handle
 pawn.abilityClasses[slot]=object(CLASSES[kind],handle+20000,'BlueprintGeneratedClass')
 POST(pawn,DATA[kind],slot)
 return handle
end
function flushAdds()
 for _,entry in ipairs(QUEUED)do
  local values=entry.pawn.PlayerState.AbilitySystemComponent.ActivatableAbilities.Items
  values[#values+1]=entry.spec
 end
 QUEUED={}
end
function nativeForget(asc,handle)
 for index,v in ipairs(asc.ActivatableAbilities.Items)do
  if v.Handle.Handle==handle then table.remove(asc.ActivatableAbilities.Items,index);return end
 end
end
function forgetMap(pawn)
 for slot in pairs(pawn.grants)do pawn.grants[slot]=nil end
end
function xDeparture()
 strikeBoot('C_HulkingBeast_C','XStrike')
 local h=swap(PAWN,'XBrawl',1)
 assert(M.status().pending==0 and CALLS.clear==1)
 M.observeDeparture(PC,OTHER)
 return h
end
function strikeBoot(character,original)
 assert(M.start(validate,log));PAWN.kind=character;grant(PAWN,original,10,1)
end
function begin(pawn,kind,slot)PRE(pawn,DATA[kind],slot)end
function finish(pawn,kind,slot)POST(pawn,DATA[kind],slot)end
function replace(pc,requested)
 local ps,old=pc.PlayerState,pc.Pawn
 local asc=ps.AbilitySystemComponent
 local kept={}
 -- Native RemoveAbilities only clears handles still in the old pawn map.
 local protected={};for _,handle in pairs(old.grants)do protected[handle]=true end
 for _,v in ipairs(asc.ActivatableAbilities.Items)do
  if not protected[v.Handle.Handle]then kept[#kept+1]=v end
 end
 asc.ActivatableAbilities.Items=array(kept)
 local pawn=object('new'..old.name,old.id+40000,'C_FlexibleBrawler_C')
 pawn.PlayerState=ps;pawn.ready=true;pawn.grants={};pawn.GrantedAbilities=map(pawn.grants)
 pawn.abilityClasses={};pawn.CharacterAbilities=classes(pawn.abilityClasses)
 function pawn:GetController()return pc end
 function pawn:IsFullyInitialized()return self.ready end
 function pawn:IsDead()return self.dead==true end
 function pawn:IsActorBeingDestroyed()return self.destroying==true end
 pc.Pawn=pawn;asc.AvatarActor=pawn;ps.ChosenCharacterData=requested
 NEXT=NEXT+1;grant(pawn,'NewStrike',NEXT,1)
 NEXT=NEXT+1;grant(pawn,'NewSpecial',NEXT,4)
 return pawn
end
function boot()
 assert(M.start(validate,log));grant(PAWN,'Bomb',10,3);grant(PAWN,'Heal',20,4)
end
'''

CASES = {
    'X teardown removes queued new base before pending adds can materialize': "local h=xDeparture();grant(PAWN,'Ultimate',50,4,1);nativeForget(ASC,h);local r=queuedSwap(PAWN,'XStrike',1);assert(#QUEUED==0 and CALLS.clear==2 and ASC.cleared[2]==r and has(ASC,50).ActiveCount==1);flushAdds();forgetMap(PAWN);replace(PC,OTHER);M.finishDeparture(PC);assert(not has(ASC,r) and inputs(ASC,1)==1 and M.status().teardownObserved==1 and M.status().teardownRetired==1)",
    'X teardown removes materialized new base synchronously': "local h=xDeparture();nativeForget(ASC,h);local r=swap(PAWN,'XStrike',1);assert(not has(ASC,r) and CALLS.clear==2);forgetMap(PAWN);replace(PC,OTHER);M.finishDeparture(PC);assert(inputs(ASC,1)==1)",
    'X teardown accepts explicit native pending removal proof': "local h=xDeparture();has(ASC,h).PendingRemove=true;local r=queuedSwap(PAWN,'XStrike',1);assert(#QUEUED==0 and has(ASC,h).PendingRemove and ASC.cleared[2]==r)",
    'teardown still observed when departing pawn is destroying': "local h=xDeparture();nativeForget(ASC,h);PAWN.destroying=true;local r=queuedSwap(PAWN,'XStrike',1);assert(#QUEUED==0 and M.status().teardownRetired==1)",
    'deferred End callback after request return retains exact departure watch': "local h=xDeparture();nativeForget(ASC,h);forgetMap(PAWN);replace(PC,OTHER);M.finishDeparture(PC);local r=queuedSwap(PAWN,'XStrike',1);assert(#QUEUED==0 and inputs(ASC,1)==1 and M.status().teardownRetired==1)",
    'failed request then normal ultimate end uses normal replacement': "local h=xDeparture();M.finishDeparture(PC);local r=swap(PAWN,'XStrike',1);assert(not has(ASC,h) and has(ASC,r) and inputs(ASC,1)==1 and M.status().teardownObserved==0)",
    'failed request and later native removal cannot delete current restored Strike': "local h=xDeparture();M.finishDeparture(PC);nativeForget(ASC,h);local r=swap(PAWN,'XStrike',1);assert(has(ASC,r) and CALLS.clear==1 and M.status().teardownRetired==0);M.pulse();TIME=111;M.pulse();assert(has(ASC,r))",
    'same character request cannot arm teardown retirement': "strikeBoot('C_HulkingBeast_C','XStrike');local h=swap(PAWN,'XBrawl',1);M.observeDeparture(PC,HEALER);M.finishDeparture(PC);local r=swap(PAWN,'XStrike',1);assert(has(ASC,r) and not has(ASC,h) and M.status().teardownObserved==0)",
    'queued initial grant absence does not prove native teardown': "strikeBoot('C_HulkingBeast_C','XStrike');local h=queuedSwap(PAWN,'XBrawl',1);M.observeDeparture(PC,OTHER);local r=queuedSwap(PAWN,'XStrike',1);assert(#QUEUED==2 and CALLS.clear==1 and M.status().teardownRetired==0);M.finishDeparture(PC);flushAdds();M.pulse();assert(has(ASC,r));TIME=111;M.pulse();assert(has(ASC,r))",
    'normal X ultimate ending without departure preserves restored base': "strikeBoot('C_HulkingBeast_C','XStrike');local h=swap(PAWN,'XBrawl',1);local r=swap(PAWN,'XStrike',1);assert(not has(ASC,h) and has(ASC,r) and inputs(ASC,1)==1 and M.status().teardownObserved==0)",
    'reverse native slot iteration retires obsolete old binding': "local h=xDeparture();local r=swap(PAWN,'XStrike',1);assert(not has(ASC,h) and has(ASC,r));nativeForget(ASC,r);forgetMap(PAWN);replace(PC,OTHER);M.finishDeparture(PC);M.pulse();assert(inputs(ASC,1)==1 and M.status().errors==0)",
    'teardown new active spec is preserved until native lifetime ends': "local h=xDeparture();nativeForget(ASC,h);IN_NATIVE=function(p,k,s)has(ASC,p.grants[s]).ActiveCount=1 end;local r=swap(PAWN,'XStrike',1);IN_NATIVE=nil;assert(has(ASC,r).ActiveCount==1 and CALLS.clear==1);forgetMap(PAWN);replace(PC,OTHER);M.finishDeparture(PC);assert(has(ASC,r));has(ASC,r).ActiveCount=0;M.pulse();assert(not has(ASC,r) and inputs(ASC,1)==1)",
    'teardown new ending instance is not cancelled': "local h=xDeparture();nativeForget(ASC,h);local a=object('endingbase',999,CLASSES.XStrike);a.bIsActive=false;a.bIsAbilityEnding=true;IN_NATIVE=function(p,k,s)has(ASC,p.grants[s]).NonReplicatedInstances=array({a})end;local r=swap(PAWN,'XStrike',1);assert(has(ASC,r) and CALLS.clear==1);IN_NATIVE=nil;forgetMap(PAWN);replace(PC,OTHER);M.finishDeparture(PC);assert(has(ASC,r));a.bIsAbilityEnding=false;M.pulse();assert(not has(ASC,r))",
    'teardown rejects wrong replacement class before native removal': "local h=xDeparture();nativeForget(ASC,h);IN_NATIVE=function(p,k,s)has(ASC,p.grants[s]).Ability.kind='Other'end;local r=swap(PAWN,'XStrike',1);assert(has(ASC,r) and CALLS.clear==1 and M.status().errors==1)",
    'teardown rejects wrong native class map': "local h=xDeparture();nativeForget(ASC,h);IN_NATIVE=function()PAWN.abilityClasses[1]=object('Other',999,'BlueprintGeneratedClass')end;local r=swap(PAWN,'XStrike',1);assert(has(ASC,r) and CALLS.clear==1 and M.status().errors==1)",
    'teardown does not mutate destination protected handle': "local h=xDeparture();nativeForget(ASC,h);forgetMap(PAWN);local current=replace(PC,OTHER);M.finishDeparture(PC);IN_NATIVE=function(p,k,s)current.grants[2]=p.grants[s]end;local r=swap(PAWN,'XStrike',1);assert(has(ASC,r) and CALLS.clear==1);M.pulse();assert(has(ASC,r))",
    'teardown admission loss never clears a new grant': "local h=xDeparture();nativeForget(ASC,h);ADMITTED=false;local r=queuedSwap(PAWN,'XStrike',1);assert(#QUEUED==1 and CALLS.clear==1);flushAdds();forgetMap(PAWN);replace(PC,OTHER);M.finishDeparture(PC);M.pulse();assert(has(ASC,r))",
    'teardown world change invalidates scalar owner proof': "local h=xDeparture();nativeForget(ASC,h);WORLD=object('newworld',2,'World');local r=queuedSwap(PAWN,'XStrike',1);assert(#QUEUED==1 and CALLS.clear==1)",
    'teardown watch expires without later cleanup guesses': "local h=xDeparture();nativeForget(ASC,h);M.finishDeparture(PC);TIME=111;M.pulse();local r=swap(PAWN,'XStrike',1);assert(has(ASC,r) and CALLS.clear==1 and M.status().teardownObserved==0)",
    'teardown stop revokes observations before late callback': "local h=xDeparture();nativeForget(ASC,h);M.stop();local r=queuedSwap(PAWN,'XStrike',1);assert(#QUEUED==1 and CALLS.clear==1 and not M.status().active)",
    'teardown clears are one shot after ambiguous native error': "local h=xDeparture();nativeForget(ASC,h);THROW_CLEAR=true;queuedSwap(PAWN,'XStrike',1);assert(CALLS.clear==2 and M.status().pending==0 and M.status().errors==1);THROW_CLEAR=false;M.pulse();assert(CALLS.clear==2)",
    'Nao queued native GiveAbility is not a definition error': "boot();local h=queuedSwap(PAWN,'HealRecast',4);assert(not has(ASC,h) and M.status().pending==1 and M.status().errors==0);flushAdds();M.pulse();assert(not has(ASC,20) and has(ASC,h) and M.status().errors==0)",
    'Nao two queued swaps preserve exact observed chain': "boot();local r=queuedSwap(PAWN,'HealRecast',4);local h=queuedSwap(PAWN,'Heal',4);assert(M.status().pending==2 and M.status().errors==0);flushAdds();M.pulse();assert(inputs(ASC,4)==1 and has(ASC,h) and not has(ASC,20) and not has(ASC,r) and CALLS.clear==2)",
    'queued outgoing is not guessed from unrelated missing spec': "boot();PAWN.grants[4]=999;queuedSwap(PAWN,'HealRecast',4);flushAdds();M.pulse();assert(CALLS.clear==0 and has(ASC,20))",
    'queued chain still checks actual outgoing definition': "boot();queuedSwap(PAWN,'HealRecast',4);local h=queuedSwap(PAWN,'Heal',4);QUEUED[1].spec.Ability.kind='Other';flushAdds();M.pulse();assert(has(ASC,h) and M.status().errors==1 and CALLS.clear==1)",
    'queued replacement checks class on materialization': "boot();local h=queuedSwap(PAWN,'HealRecast',4);QUEUED[1].spec.Ability.kind='Other';flushAdds();M.pulse();assert(CALLS.clear==0 and has(ASC,20) and M.status().errors==1)",
    'queued replacement map mismatch rejects before mutation': "boot();begin(PAWN,'HealRecast',4);PAWN.grants[4]=888;PAWN.abilityClasses[4]=object('Other',888,'BlueprintGeneratedClass');finish(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0 and M.status().errors==1)",
    'materialized replacement removed without transition fails closed': "boot();local h=swap(PAWN,'HealRecast',4);for i,v in ipairs(ASC.ActivatableAbilities.Items)do if v.Handle.Handle==h then table.remove(ASC.ActivatableAbilities.Items,i)break end end;M.pulse();assert(CALLS.clear==0 and has(ASC,20) and M.status().errors==1)",
    'pending receipts never flush inside another native slot call': "boot();swap(PAWN,'HealRecast',4);IN_NATIVE=function()M.pulse();assert(CALLS.clear==0)end;swap(PAWN,'BombRecast',3);M.pulse();assert(CALLS.clear==2)",
    'X inactive Strike retires before next input': "strikeBoot('C_HulkingBeast_C','XStrike');local h=swap(PAWN,'XBrawl',1);assert(not has(ASC,10) and has(ASC,h) and CALLS.clear==1 and inputs(ASC,1)==1)",
    'X native locked replacement immediately marks obsolete Strike': "strikeBoot('C_HulkingBeast_C','XStrike');DEFER_CLEAR=true;local h=queuedSwap(PAWN,'XBrawl',1);assert(has(ASC,10).PendingRemove and not has(ASC,h) and CALLS.clear==1 and M.status().errors==0);flushAdds();assert(has(ASC,h) and inputs(ASC,1)==1)",
    'X active Strike retains lifetime until pump observes end': "strikeBoot('C_HulkingBeast_C','XStrike');has(ASC,10).ActiveCount=1;local h=swap(PAWN,'XBrawl',1);assert(CALLS.clear==0 and has(ASC,10).ActiveCount==1);has(ASC,10).ActiveCount=0;M.pulse();assert(CALLS.clear==1 and has(ASC,h))",
    'X ending instance retained through native callback': "strikeBoot('C_HulkingBeast_C','XStrike');local a=object('ending',555,CLASSES.XStrike);a.bIsActive=false;a.bIsAbilityEnding=true;has(ASC,10).NonReplicatedInstances=array({a});swap(PAWN,'XBrawl',1);assert(CALLS.clear==0);a.bIsAbilityEnding=false;M.pulse();assert(CALLS.clear==1)",
    'X to Era departure cannot retain observed Strike chain': "strikeBoot('C_HulkingBeast_C','XStrike');local h=swap(PAWN,'XBrawl',1);has(ASC,h).ActiveCount=1;swap(PAWN,'XStrike',1);M.observeDeparture(PC,OTHER);replace(PC,OTHER);M.finishDeparture(PC);M.pulse();assert(has(ASC,h) and not has(ASC,10));has(ASC,h).ActiveCount=0;M.pulse();assert(not has(ASC,h) and inputs(ASC,1)==1)",
    'Zentaro empowered and restored Strike leave only current handle': "strikeBoot('C_FlashySwordsman_C','ZenStrike');local r=swap(PAWN,'ZenDash',1);local h=swap(PAWN,'ZenStrike',1);assert(not has(ASC,10) and not has(ASC,r) and has(ASC,h) and inputs(ASC,1)==1)",
    'Zentaro active departure preserves new Rasmus grants': "strikeBoot('C_FlashySwordsman_C','ZenStrike');has(ASC,10).ActiveCount=1;swap(PAWN,'ZenDash',1);M.observeDeparture(PC,OTHER);replace(PC,OTHER);M.finishDeparture(PC);has(ASC,10).ActiveCount=0;M.pulse();assert(not has(ASC,10) and inputs(ASC,1)==1 and inputs(ASC,4)==1)",
    'Mako buff and restoration preserve auxiliary event grant': "strikeBoot('C_DrumOni_C','MakoStrike');ASC.ActivatableAbilities.Items[#ASC.ActivatableAbilities.Items+1]=spec('MakoEnhanced',777,-1);local r=swap(PAWN,'MakoEnhanced',1);local h=swap(PAWN,'MakoStrike',1);assert(not has(ASC,10) and not has(ASC,r) and has(ASC,h) and has(ASC,777) and inputs(ASC,1)==1)",
    'Mako deferred current grant survives post cleanup': "strikeBoot('C_DrumOni_C','MakoStrike');DEFER_CLEAR=true;local h=queuedSwap(PAWN,'MakoEnhanced',1);assert(has(ASC,10).PendingRemove and CALLS.clear==1);flushAdds();M.pulse();assert(has(ASC,h) and not has(ASC,h).PendingRemove)",
    'wrong character cannot use whitelisted Strike pair': "strikeBoot('C_DrumOni_C','XStrike');swap(PAWN,'XBrawl',1);M.pulse();assert(CALLS.clear==0 and has(ASC,10))",
    'new Strike with mismatched map is not accepted': "strikeBoot('C_HulkingBeast_C','XStrike');IN_NATIVE=function()PAWN.abilityClasses[1]=object('Other',777,'BlueprintGeneratedClass')end;swap(PAWN,'XBrawl',1);assert(CALLS.clear==0 and M.status().errors==1)",
    'no cooldown or input flag mutation during Strike replacement': "strikeBoot('C_HulkingBeast_C','XStrike');ASC.cooldown=0.9;PC.held=true;swap(PAWN,'XBrawl',1);assert(ASC.cooldown==0.9 and PC.held)",
    'ultimate retires only outgoing base after return': "boot();local h=swap(PAWN,'HealRecast',4);assert(CALLS.clear==0 and inputs(ASC,4)==2);M.pulse();assert(CALLS.clear==1 and not has(ASC,20) and has(ASC,h) and has(ASC,10) and inputs(ASC,4)==1)",
    'secondary recast transition': "boot();local h=swap(PAWN,'BombRecast',3);M.pulse();assert(not has(ASC,10) and has(ASC,h) and has(ASC,20))",
    'return window restores original special': "boot();swap(PAWN,'HealRecast',4);M.pulse();local h=swap(PAWN,'Heal',4);M.pulse();assert(inputs(ASC,4)==1 and has(ASC,h) and CALLS.clear==2)",
    'fast full recast before pump': "boot();local r=swap(PAWN,'HealRecast',4);local h=swap(PAWN,'Heal',4);assert(inputs(ASC,4)==3);M.pulse();assert(not has(ASC,20) and not has(ASC,r) and has(ASC,h) and inputs(ASC,4)==1 and CALLS.clear==2)",
    'both independent slots can replace quickly': "boot();swap(PAWN,'HealRecast',4);swap(PAWN,'BombRecast',3);local h=swap(PAWN,'Heal',4);local b=swap(PAWN,'Bomb',3);M.pulse();assert(inputs(ASC,4)==1 and inputs(ASC,3)==1 and has(ASC,h) and has(ASC,b) and CALLS.clear==4)",
    'active outgoing survives until end': "boot();has(ASC,20).ActiveCount=1;swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0 and M.status().pending==1);has(ASC,20).ActiveCount=0;M.pulse();assert(CALLS.clear==1)",
    'active original and quick recast chain': "boot();has(ASC,20).ActiveCount=1;local r=swap(PAWN,'HealRecast',4);local h=swap(PAWN,'Heal',4);M.pulse();assert(has(ASC,20) and not has(ASC,r) and has(ASC,h));has(ASC,20).ActiveCount=0;M.pulse();assert(inputs(ASC,4)==1)",
    'active outgoing expires without cancellation': "boot();has(ASC,20).ActiveCount=1;swap(PAWN,'HealRecast',4);TIME=111;M.pulse();assert(CALLS.clear==0 and M.status().pending==0 and M.status().expired==1)",
    'replacement can remain active': "boot();local h=swap(PAWN,'HealRecast',4);has(ASC,h).ActiveCount=1;M.pulse();assert(CALLS.clear==1 and has(ASC,h).ActiveCount==1)",
    'no retirement inside native callback': "boot();IN_NATIVE=function()M.pulse();assert(CALLS.clear==0)end;swap(PAWN,'HealRecast',4);assert(CALLS.clear==0);M.pulse();assert(CALLS.clear==1)",
    'native no-op leaves original': "boot();begin(PAWN,'HealRecast',4);finish(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0 and M.status().pending==0 and has(ASC,20))",
    'unobserved replacement invalidates receipt': "boot();swap(PAWN,'HealRecast',4);grant(PAWN,'Heal',333,4);M.pulse();assert(CALLS.clear==0 and M.status().pending==0 and has(ASC,20))",
    'replacement class mismatch rejected': "boot();begin(PAWN,'HealRecast',4);grant(PAWN,'Other',333,4);finish(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0 and M.status().errors==1)",
    'outgoing class changed after receipt': "boot();swap(PAWN,'HealRecast',4);has(ASC,20).Ability.kind='Other';M.pulse();assert(CALLS.clear==0 and M.status().errors==1)",
    'current handle referenced in another slot protected': "boot();swap(PAWN,'HealRecast',4);PAWN.grants[2]=20;M.pulse();assert(CALLS.clear==0 and has(ASC,20))",
    'matching extra spec not captured remains': "boot();ASC.ActivatableAbilities.Items[#ASC.ActivatableAbilities.Items+1]=spec('Heal',555,4);swap(PAWN,'HealRecast',4);M.pulse();assert(has(ASC,555) and not has(ASC,20) and CALLS.clear==1)",
    'shared auxiliary and strike preserved': "boot();grant(PAWN,'Strike',50,1);ASC.ActivatableAbilities.Items[#ASC.ActivatableAbilities.Items+1]=spec('GA_Strike_Auto',51,-1);swap(PAWN,'HealRecast',4);M.pulse();assert(has(ASC,50) and has(ASC,51) and CALLS.clear==1)",
    'current Kazan ignored': "boot();PAWN.kind='C_UmbrellaUser_C';swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0)",
    'unrelated ability data ignored': "boot();DATA.Other=object('OtherData',999,'AbilityData');PRE(PAWN,DATA.Other,4);POST(PAWN,DATA.Other,4);M.pulse();assert(CALLS.clear==0 and M.status().pending==0)",
    'known data wrong slot ignored': "boot();swap(PAWN,'HealRecast',3);M.pulse();assert(CALLS.clear==0)",
    'unknown original spec not repaired': "boot();has(ASC,20).Ability.kind='Other';swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0)",
    'guest authority rejected': "boot();PC.authority=false;swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0)",
    'bot rejected': "boot();PS.bot=true;swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0)",
    'remote connected human is independently repaired': "boot();local pc,ps,p,a=player(200,true);grant(p,'Heal',77,4);local h=swap(p,'HealRecast',4);M.pulse();assert(not has(a,77) and has(a,h) and has(ASC,20) and CALLS.clear==1)",
    'remote disconnect revokes pending': "boot();local pc,ps,p,a=player(200,true);grant(p,'Heal',77,4);swap(p,'HealRecast',4);pc.connected=false;M.pulse();assert(CALLS.clear==0 and has(a,77))",
    'stopped adapter is inert': "boot();M.stop();swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0)",
    'stop revokes before pump': "boot();swap(PAWN,'HealRecast',4);M.stop();M.pulse();assert(CALLS.clear==0)",
    'reentry does not reuse pending': "boot();swap(PAWN,'HealRecast',4);M.stop();assert(M.start(validate,log));M.pulse();assert(CALLS.clear==0)",
    'world replacement revokes pending': "boot();swap(PAWN,'HealRecast',4);WORLD=object('newworld',2,'World');M.pulse();assert(CALLS.clear==0)",
    'world same address different path rejected': "boot();swap(PAWN,'HealRecast',4);WORLD.name='differentWorld';M.pulse();assert(CALLS.clear==0)",
    'player state replacement rejected': "boot();swap(PAWN,'HealRecast',4);PC.PlayerState=object('newps',999,'PlayerState_Game_C');M.pulse();assert(CALLS.clear==0)",
    'pawn replacement rejected': "boot();swap(PAWN,'HealRecast',4);PC.Pawn=object('newpawn',999,'C_Healer_C');M.pulse();assert(CALLS.clear==0)",
    'ASC avatar replacement rejected': "boot();swap(PAWN,'HealRecast',4);ASC.AvatarActor=object('foreign',999,'C_Healer_C');M.pulse();assert(CALLS.clear==0)",
    'invalid outgoing object fails safely': "boot();swap(PAWN,'HealRecast',4);PAWN.valid=false;M.pulse();assert(CALLS.clear==0)",
    'native already removed spec is not repeated': "boot();swap(PAWN,'HealRecast',4);for i,v in ipairs(ASC.ActivatableAbilities.Items)do if v.Handle.Handle==20 then table.remove(ASC.ActivatableAbilities.Items,i)break end end;M.pulse();assert(CALLS.clear==0 and M.status().pending==0)",
    'native pending spec is not repeated': "boot();swap(PAWN,'HealRecast',4);has(ASC,20).PendingRemove=true;M.pulse();assert(CALLS.clear==0)",
    'native remove-after-activation preserved': "boot();swap(PAWN,'HealRecast',4);has(ASC,20).RemoveAfterActivation=true;M.pulse();assert(CALLS.clear==0)",
    'deferred native removal accepted': "boot();swap(PAWN,'HealRecast',4);DEFER_CLEAR=true;M.pulse();assert(CALLS.clear==1 and has(ASC,20).PendingRemove and inputs(ASC,4)==1 and M.status().pending==0)",
    'uncertain mutation is never retried': "boot();swap(PAWN,'HealRecast',4);THROW_CLEAR=true;M.pulse();M.pulse();assert(CALLS.clear==1 and M.status().pending==0 and M.status().errors==1)",
    'unsuccessful native mutation is never retried': "boot();swap(PAWN,'HealRecast',4);IGNORE_CLEAR=true;M.pulse();M.pulse();assert(CALLS.clear==1 and M.status().errors==1)",
    'reentrant stop aborts remaining retirements': "boot();swap(PAWN,'HealRecast',4);swap(PAWN,'BombRecast',3);ON_CLEAR=function()M.stop()end;M.pulse();assert(CALLS.clear==1)",
    'reentrant travel aborts remaining native calls': "boot();swap(PAWN,'HealRecast',4);swap(PAWN,'BombRecast',3);ON_CLEAR=function()WORLD=object('newworld',2,'World')end;M.pulse();assert(CALLS.clear==1)",
    'reentrant PS replacement aborts remaining calls': "boot();swap(PAWN,'HealRecast',4);swap(PAWN,'BombRecast',3);ON_CLEAR=function()PC.PlayerState=object('newps',999,'PlayerState_Game_C')end;M.pulse();assert(CALLS.clear==1)",
    'pulse reentry cannot repeat mutation': "boot();swap(PAWN,'HealRecast',4);ON_CLEAR=function()M.pulse()end;M.pulse();assert(CALLS.clear==1)",
    'nested same-slot mutation is conservatively ignored': "boot();local once=false;IN_NATIVE=function(p,k,s)if not once then once=true;swap(p,'Heal',s)end end;swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0 and M.status().pending==0)",
    'simultaneous independent nested slot requests': "boot();local once=false;IN_NATIVE=function()if not once then once=true;swap(PAWN,'BombRecast',3)end end;swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==2)",
    'large all-cast array supported': "boot();for i=1,500 do ASC.ActivatableAbilities.Items[#ASC.ActivatableAbilities.Items+1]=spec('SharedAux',1000+i,-1)end;swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==1 and #ASC.ActivatableAbilities.Items==502)",
    'oversized array rejected at capture': "boot();for i=1,1023 do ASC.ActivatableAbilities.Items[#ASC.ActivatableAbilities.Items+1]=spec('SharedAux',1000+i,-1)end;swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0 and M.status().errors>=1)",
    'array grows oversized before retirement': "boot();swap(PAWN,'HealRecast',4);for i=1,1023 do ASC.ActivatableAbilities.Items[#ASC.ActivatableAbilities.Items+1]=spec('SharedAux',1000+i,-1)end;M.pulse();assert(CALLS.clear==0)",
    'duplicate handle rejected': "boot();ASC.ActivatableAbilities.Items[#ASC.ActivatableAbilities.Items+1]=spec('Heal',20,4);swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0 and M.status().errors>=1)",
    'repeated complete recast cycles stay bounded': "boot();for i=1,40 do swap(PAWN,'HealRecast',4);swap(PAWN,'Heal',4);swap(PAWN,'BombRecast',3);swap(PAWN,'Bomb',3);M.pulse();assert(inputs(ASC,4)==1 and inputs(ASC,3)==1 and #ASC.ActivatableAbilities.Items==2)end;assert(CALLS.clear==160)",
    'idle pulse performs no native discovery': "boot();local v,f=CALLS.validate,CALLS.find;for i=1,100 do M.pulse()end;assert(CALLS.validate==v and CALLS.find==f and CALLS.clear==0)",
    'no target or cooldown writes': "boot();ASC.cooldown=45;PAWN.target='native ally';swap(PAWN,'HealRecast',4);M.pulse();assert(ASC.cooldown==45 and PAWN.target=='native ally')",
    'negative control native replacement leaves two inputs': "boot();swap(PAWN,'HealRecast',4);assert(inputs(ASC,4)==2 and has(ASC,20));M.pulse();assert(inputs(ASC,4)==1)",
    'active instance protects even with zero spec count': "boot();local instance=object('activeInstance',555,CLASSES.Heal);instance.bIsActive=true;has(ASC,20).NonReplicatedInstances=array({instance});swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0);instance.bIsActive=false;M.pulse();assert(CALLS.clear==1)",
    'active replicated instance protects': "boot();local instance=object('activeInstance',555,CLASSES.Heal);instance.bIsActive=true;has(ASC,20).ReplicatedInstances=array({instance});swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0)",
    'ending instance protects until callback completion': "boot();local instance=object('endingInstance',555,CLASSES.Heal);instance.bIsActive=false;instance.bIsAbilityEnding=true;has(ASC,20).NonReplicatedInstances=array({instance});swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0);instance.bIsAbilityEnding=false;M.pulse();assert(CALLS.clear==1)",
    'instance class mismatch fails closed': "boot();local instance=object('wrongInstance',555,'Other');instance.bIsActive=false;has(ASC,20).NonReplicatedInstances=array({instance});swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0)",
    'missing instance activity fails closed': "boot();local instance=object('instance',555,CLASSES.Heal);has(ASC,20).NonReplicatedInstances=array({instance});swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0)",
    'hook registration is not retried after ambiguity': "THROW_REGISTER=true;assert(not M.start(validate,log));THROW_REGISTER=false;assert(not M.start(validate,log));assert(CALLS.hooks==1)",
    'successful hook registration reused across sessions': "boot();M.stop();assert(M.start(validate,log));assert(CALLS.hooks==1)",
    'hook nesting overflow revokes all receipts': "boot();for i=1,9 do begin(PAWN,'HealRecast',4)end;for i=1,9 do finish(PAWN,'HealRecast',4)end;M.pulse();assert(CALLS.clear==0 and not M.status().active)",
    'despawn callback is not admitted': "boot();PAWN.destroying=true;swap(PAWN,'HealRecast',4);M.pulse();assert(CALLS.clear==0 and M.status().pending==0)",
    'despawn after transition revokes pending': "boot();swap(PAWN,'HealRecast',4);PAWN.destroying=true;M.pulse();assert(CALLS.clear==0 and M.status().pending==0)",
    'death after transition revokes pending': "boot();swap(PAWN,'HealRecast',4);PAWN.dead=true;M.pulse();assert(CALLS.clear==0 and M.status().pending==0)",
    'reentrant despawn stops further native mutation': "boot();swap(PAWN,'HealRecast',4);swap(PAWN,'BombRecast',3);ON_CLEAR=function()PAWN.destroying=true end;M.pulse();assert(CALLS.clear==1)",
    'immediate character departure retires captured orphan': "boot();swap(PAWN,'HealRecast',4);M.observeDeparture(PC,OTHER);local p=replace(PC,OTHER);M.finishDeparture(PC);assert(has(ASC,20));M.pulse();assert(not has(ASC,20) and inputs(ASC,4)==1 and CALLS.clear==1)",
    'rapid recast then departure retires entire observed chain': "boot();local r=swap(PAWN,'HealRecast',4);swap(PAWN,'Heal',4);M.observeDeparture(PC,OTHER);replace(PC,OTHER);M.finishDeparture(PC);M.pulse();assert(not has(ASC,20) and not has(ASC,r) and inputs(ASC,4)==1 and CALLS.clear==2)",
    'departure waits for native request return': "boot();swap(PAWN,'HealRecast',4);M.observeDeparture(PC,OTHER);replace(PC,OTHER);M.pulse();assert(CALLS.clear==0);M.finishDeparture(PC);M.pulse();assert(CALLS.clear==1)",
    'departure waits for fully ready new pawn': "boot();swap(PAWN,'HealRecast',4);M.observeDeparture(PC,OTHER);local p=replace(PC,OTHER);p.ready=false;M.finishDeparture(PC);M.pulse();assert(CALLS.clear==0);p.ready=true;M.pulse();assert(CALLS.clear==1)",
    'failed departure leaves current pawn untouched': "boot();swap(PAWN,'HealRecast',4);M.observeDeparture(PC,OTHER);M.finishDeparture(PC);M.pulse();assert(CALLS.clear==0);TIME=111;M.pulse();assert(CALLS.clear==0 and M.status().pending==0)",
    'departure still protects active orphan': "boot();has(ASC,20).ActiveCount=1;swap(PAWN,'HealRecast',4);M.observeDeparture(PC,OTHER);replace(PC,OTHER);M.finishDeparture(PC);M.pulse();assert(CALLS.clear==0);has(ASC,20).ActiveCount=0;M.pulse();assert(CALLS.clear==1)",
    'departure preserves destination granted handle': "boot();swap(PAWN,'HealRecast',4);M.observeDeparture(PC,OTHER);local p=replace(PC,OTHER);p.grants[2]=20;M.finishDeparture(PC);M.pulse();assert(CALLS.clear==0 and has(ASC,20))",
    'departure does not capture matching unobserved auxiliary': "boot();ASC.ActivatableAbilities.Items[#ASC.ActivatableAbilities.Items+1]=spec('Heal',555,4);swap(PAWN,'HealRecast',4);M.observeDeparture(PC,OTHER);replace(PC,OTHER);M.finishDeparture(PC);M.pulse();assert(has(ASC,555) and not has(ASC,20) and CALLS.clear==1)",
    'departure requires same ASC': "boot();swap(PAWN,'HealRecast',4);M.observeDeparture(PC,OTHER);replace(PC,OTHER);ASC.name='replacementASC';M.finishDeparture(PC);M.pulse();assert(CALLS.clear==0)",
    'departure requires requested character': "boot();swap(PAWN,'HealRecast',4);M.observeDeparture(PC,OTHER);replace(PC,HEALER);M.finishDeparture(PC);M.pulse();assert(CALLS.clear==0)",
    'departure on map change is revoked': "boot();swap(PAWN,'HealRecast',4);M.observeDeparture(PC,OTHER);replace(PC,OTHER);M.finishDeparture(PC);WORLD=object('newworld',2,'World');M.pulse();assert(CALLS.clear==0)",
    'same character request does not transfer pending': "boot();swap(PAWN,'HealRecast',4);M.observeDeparture(PC,HEALER);M.finishDeparture(PC);M.pulse();assert(CALLS.clear==1 and M.status().pending==0)",
    'remote departure retains connected human ownership': "boot();local pc,ps,p,a=player(200,true);grant(p,'Heal',77,4);swap(p,'HealRecast',4);M.observeDeparture(pc,OTHER);replace(pc,OTHER);M.finishDeparture(pc);M.pulse();assert(not has(a,77) and has(ASC,20) and CALLS.clear==1)",
    'reentrant departure cleanup stop halts further calls': "boot();swap(PAWN,'HealRecast',4);swap(PAWN,'BombRecast',3);M.observeDeparture(PC,OTHER);replace(PC,OTHER);M.finishDeparture(PC);ON_CLEAR=function()M.stop()end;M.pulse();assert(CALLS.clear==1)",
}

def main():
    failed = []
    for name, case in CASES.items():
        lua = LuaRuntime(unpack_returned_tuples=True)
        try:
            lua.execute(SETUP)
            lua.globals().M = lua.execute(SOURCE)
            lua.execute(case)
        except Exception as exc:
            failed.append({'case': name, 'error': str(exc)})
    result = {'passed': not failed, 'fixture_count': len(CASES), 'failures': failed,
              'sources_sha256': {str(SOURCE_PATH.relative_to(ROOT)).replace('\\', '/'):
                  hashlib.sha256(SOURCE_PATH.read_bytes()).hexdigest()}}
    print(json.dumps(result, indent=2))
    if failed:
        raise SystemExit(1)

if __name__ == '__main__':
    main()
