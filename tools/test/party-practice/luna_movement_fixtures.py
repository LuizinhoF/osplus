"""Exercise the actual Luna native-setter bridge without emulating interpolation."""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
FILE=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice.lua'
TEXT=FILE.read_text(encoding='utf-8-sig')
SOURCE=TEXT.split('-- LUNA MOVEMENT BEGIN:',1)[1].split('\ndo\n',1)[1].split('-- LUNA MOVEMENT END',1)[0]
SOURCE='do\n'+SOURCE
SETUP=r'''
OBJECTS={};LOGS={};TIME=100;HOOKS={};READS=0
os.clock=function()return TIME end
lunaMovement={};entry={role='host',stage='active'}
function object(name,id,kind)
 local o={name=name,id=id,kind=kind or name,valid=true,authority=true,localPC=true}
 function o:IsValid()return self.valid end
 function o:GetAddress()return self.id end
 function o:GetFullName()return 'Object '..self.name end
 function o:GetClass()return object(self.kind,self.id+10000,'Class')end
 function o:GetWorld()return WORLD end
 function o:HasAuthority()return self.authority end
 function o:IsLocalController()return self.localPC end
 function o:GetController()return PC end
 function o:IsFullyInitialized()return not self.unready end
 function o:IsDead()return self.dead==true end
 function o:IsActorBeingDestroyed()return self.destroying==true end
 function o:GetPawn()return PC.Pawn end
 function o:GetOwner()return PC end
 function o:IsABot()return self.bot==true end
 OBJECTS[name]=o;return o
end
function valid(o)return o~=nil and o:IsValid()end
function path(o)return valid(o)and o.name or nil end
function class(o)return valid(o)and o.kind or 'none'end
function unwrap(v)return v end
function log(s)LOGS[#LOGS+1]=s end
function context()READS=READS+1;return WORLD,PC end
function cooldownCleanupContext(pc)
 assert(ADMITTED~=false and entry.role=='host' and entry.stage=='active','not admitted')
 assert(pc==PC and pc.PlayerState==PS and pc.Pawn==PAWN)
 return WORLD,PS,PAWN
end
function StaticFindObject(name)return OBJECTS[name]end
function RegisterHook(route,pre,post)HOOKS[route]={pre=pre,post=post}end
WORLD=object('world',1,'World');PC=object('pc',2,'PlayerController_Practice_C')
PS=object('ps',3,'PlayerState_Game_C');PAWN=object('pawn',4,'C_ChaoticRocketeer_C')
PC.PlayerState=PS;PC.Pawn=PAWN;PAWN.PlayerState=PS
PS.ChosenCharacterData=object('CD_ChaoticRocketeer',5,'CharacterData')
OTHER=object('CD_FlexibleBrawler',6,'CharacterData')
PC.CurrentMoveVector={X=0,Y=1,Z=0};PC.AutomaticMovementTurnSpeedDegreesPerSecond=45;PC.CurrentMovementType=0
CLASS='/Game/Prometheus/Characters/ChaoticRocketeer/Abilities/Juggernaut/GA_Juggernaut.GA_Juggernaut_C'
ABILITY=object('dash',7,CLASS);ABILITY.bIsActive=true;ABILITY.bIsAbilityEnding=false
ABILITY.NormalizedCastDirection={X=1,Y=0,Z=0};ABILITY.MaxTurnDegrees=90
function ABILITY:GetOwningCharacter()return PAWN end
function ABILITY:GetOwningPlayerState()return PS end
function getter(subject,pc)lunaMovement.getter(subject or ABILITY,pc or PC)end
function data(d,t)getter();lunaMovement.data(PC,d or ABILITY.NormalizedCastDirection,t or ABILITY.MaxTurnDegrees)end
function mode(m)getter();lunaMovement.mode(PC,m)end
function cast()data();mode(1)end
function ended()ABILITY.bIsActive=false;ABILITY.bIsAbilityEnding=true;mode(0)end
function normal()assert(PC.CurrentMovementType==0 and PC.AutomaticMovementTurnSpeedDegreesPerSecond==45)end
'''
CASES={
 'actual native getter and setter hook signatures': "for _,n in ipairs({'/Script/Prometheus.PMGameplayAbility:GetOwningController','/Script/Prometheus.PMPlayerControllerGame:SetAutomaticMovementData','/Script/Prometheus.PMPlayerControllerGame:SetMovementType'})do object(n,999,'Function')end;lunaMovement.install();assert(HOOKS['/Script/Prometheus.PMGameplayAbility:GetOwningController'].post==lunaMovement.getter)",
 'native source calls seed initial direction turn and automatic mode': "cast();assert(PC.CurrentMovementType==1 and PC.AutomaticMovementTurnSpeedDegreesPerSecond==90 and PC.CurrentMoveVector.X==1)",
 'ending restores normal and previous turn without rewinding native direction': "cast();PC.CurrentMoveVector={X=0.8,Y=0.6,Z=0};ended();normal();assert(PC.CurrentMoveVector.X==0.8)",
 'idle bridge performs no engine reads': "local before=READS;for i=1,100 do lunaMovement.data(PC,{X=1,Y=0,Z=0},90);lunaMovement.mode(PC,1)end;assert(READS==before);normal()",
 'no getter receipt means no mutation': "lunaMovement.data(PC,{X=1,Y=0,Z=0},90);lunaMovement.mode(PC,1);normal();assert(PC.CurrentMoveVector.Y==1)",
 'mode1 without observed data cannot arm': "mode(1);normal()",
 'mode0 while dash active cannot consume owned movement': "cast();mode(0);assert(PC.CurrentMovementType==1);ended();normal()",
 'direction changed between data and mode cannot be claimed': "data();PC.CurrentMoveVector={X=-1,Y=0,Z=0};mode(1);assert(PC.CurrentMovementType==0);lunaMovement.stop('abort');normal();assert(PC.CurrentMoveVector.X==-1)",
 'each setter consumes source receipt': "getter();lunaMovement.data(PC,ABILITY.NormalizedCastDirection,90);lunaMovement.mode(PC,1);assert(PC.CurrentMovementType==0);lunaMovement.stop('partial');normal()",
 'different ability getter revokes old source': "getter();lunaMovement.getter(object('other',9,'OtherClass'),PC);lunaMovement.data(PC,ABILITY.NormalizedCastDirection,90);normal()",
 'expired getter receipt cannot mutate': "getter();TIME=101;lunaMovement.data(PC,ABILITY.NormalizedCastDirection,90);normal()",
 'data direction must match actual authored cast': "data({X=0,Y=1,Z=0});normal();assert(PC.CurrentMoveVector.Y==1)",
 'data turn must match authored maximum': "data(nil,180);normal()",
 'nonplanar direction rejected': "ABILITY.NormalizedCastDirection={X=0,Y=0,Z=1};data();normal()",
 'zero direction rejected': "ABILITY.NormalizedCastDirection={X=0,Y=0,Z=0};data();normal()",
 'nonfinite turn rejected': "ABILITY.MaxTurnDegrees=0/0;data();normal()",
 'inactive source cannot seed movement': "ABILITY.bIsActive=false;data();normal()",
 'ending source cannot begin new movement': "ABILITY.bIsAbilityEnding=true;data();normal()",
 'guest native path remains untouched': "entry.role='guest';cast();normal()",
 'remote controller cannot seed local movement': "PC.localPC=false;cast();normal()",
 'non-authority rejected': "PC.authority=false;cast();normal()",
 'another character cannot seed movement': "PAWN.kind='C_FlexibleBrawler_C';cast();normal()",
 'outside admitted phase rejected': "ADMITTED=false;cast();normal()",
 'active unrelated movement override preserved': "PC.CurrentMovementType=1;cast();assert(PC.CurrentMovementType==1 and PC.AutomaticMovementTurnSpeedDegreesPerSecond==45)",
 'same character choice retains active dash': "cast();lunaMovement.departure(PC,PS.ChosenCharacterData);assert(PC.CurrentMovementType==1)",
 'character departure restores owned mode before replacement': "cast();lunaMovement.departure(PC,OTHER);normal()",
 'foreign controller departure cannot stop dash': "cast();lunaMovement.departure(object('foreign',20),OTHER);assert(PC.CurrentMovementType==1)",
 'stop restores owned current controller without requiring active session': "cast();entry.stage='returning';lunaMovement.stop('exit');normal()",
 'dead pawn native end restores mode': "cast();PAWN.dead=true;ended();normal()",
 'destroying same pawn native end restores mode': "cast();PAWN.destroying=true;ended();normal()",
 'world replacement cannot restore another world': "cast();WORLD=object('world2',77,'World');lunaMovement.stop('travel');assert(PC.CurrentMovementType==1)",
 'pawn replacement cannot write replacement state': "cast();PC.Pawn=object('newPawn',77,'C_ChaoticRocketeer_C');lunaMovement.stop('replacement');assert(PC.CurrentMovementType==1)",
 'same path different controller address cannot restore': "cast();PC.id=77;lunaMovement.stop('reused');assert(PC.CurrentMovementType==1)",
 'source instance substitution cannot enable mode': "data();ABILITY.id=77;mode(1);assert(PC.CurrentMovementType==0);lunaMovement.stop('end');normal()",
 'native source getter ownership mismatch rejected': "function ABILITY:GetOwningCharacter()return object('otherPawn',77)end;cast();normal()",
 'another owner modifying turn revokes restore': "cast();PC.AutomaticMovementTurnSpeedDegreesPerSecond=17;lunaMovement.stop('override');assert(PC.CurrentMovementType==1 and PC.AutomaticMovementTurnSpeedDegreesPerSecond==17)",
 'already reset mode is not overwritten': "cast();PC.CurrentMovementType=0;PC.AutomaticMovementTurnSpeedDegreesPerSecond=17;ended();assert(PC.CurrentMovementType==0 and PC.AutomaticMovementTurnSpeedDegreesPerSecond==17)",
 'partial seed stop restores only still owned initial vector': "data();lunaMovement.stop('partial');normal();assert(PC.CurrentMoveVector.Y==1)",
 'partial seed stop does not overwrite vector changed by native tick': "data();PC.CurrentMoveVector={X=-1,Y=0,Z=0};lunaMovement.stop('partial');normal();assert(PC.CurrentMoveVector.X==-1)",
 'repeated complete dash cycles restore baseline': "for i=1,20 do ABILITY.bIsActive=true;ABILITY.bIsAbilityEnding=false;cast();ended();normal()end",
}
failed=[]
for name,case in CASES.items():
 lua=LuaRuntime(unpack_returned_tuples=True)
 try:lua.execute(SETUP);lua.execute(SOURCE);lua.execute(case)
 except Exception as exc:failed.append({'case':name,'error':str(exc)})
result={'passed':not failed,'fixture_count':len(CASES),'failures':failed,
 'source_sha256':hashlib.sha256(FILE.read_bytes()).hexdigest()}
print(json.dumps(result,indent=2))
if failed:raise SystemExit(1)
