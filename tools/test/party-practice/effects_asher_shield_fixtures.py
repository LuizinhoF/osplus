"""Asher passive-shield height follows its original cosmetic BeginPlay suffix."""
import json
from effects_helper_fixtures import run_cases
from effects_wall_fixtures import WALL_SETUP

SETUP = WALL_SETUP + r'''
SHIELD='/Game/Prometheus/Characters/Shieldz/HV_ShieldzShield.HV_ShieldzShield_C'
registry[SHIELD]=object(2600,'BlueprintGeneratedClass',SHIELD)
function PAWN:IsFullyInitialized()return true end
shieldCalls={};shieldAdmissions=0
oldOwner=PAWN.GetOwner
registry['/Script/Engine.SceneComponent:SetWorldScale3D']=fn('SetWorldScale3D',function(c,scale)
 assert(c.kind=='NiagaraComponent','collision component must not be resized')
 shieldCalls[#shieldCalls+1]={component=c,scale=scale}
 if shieldBoundary then shieldBoundary('write',c)end
 c.scale={X=scale.X,Y=scale.Y,Z=scale.Z}
end)
function shield(id,cls,owner,pawn)
 local a=object(id or 2602,'HV_ShieldzShield_C','/Test/Shield'..(id or 2602),cls or SHIELD)
 a.owner=owner or PS;a.instigator=pawn or PAWN
 function a:GetOwnerPlayerState()error('must not query the existing native getter hook')end
 function a:GetOwner()shieldAdmissions=shieldAdmissions+1;return self.owner end
 local c=object(2610+(id or 0),'NiagaraComponent',a.path..'.ShieldForce');c.owner=a
 c.scale={X=.22,Y=.275,Z=1.5};c.kind='NiagaraComponent'
 function c:K2_GetComponentScale()if shieldBoundary then shieldBoundary('read',self)end;return self.scale end
 a.ShieldForce=c
 for _,field in ipairs({'CoreShield','CharactersShield','Box'})do
  local b=object(2630,'PrimitiveComponent',a.path..'.'..field);b.owner=a;b.scale={X=2,Y=3,Z=4}
  b.bHiddenInGame=true;a[field]=b
 end
 function a:ReceiveTick()error('must not replay native gameplay Tick')end
 return a
end
function shieldFire(a,event)hooks[SHIELD..':'..(event or 'ReceiveBeginPlay')](a)end
'''

CASES={
 'cosmetic height uses its world X while preserving Y and all collisions': r'''
  wallStarted();local a=shield();shieldFire(a,'ReceiveBeginPlay')
  assert(#shieldCalls==1 and shieldCalls[1].component==a.ShieldForce)
  assert(a.ShieldForce.scale.X==.22 and a.ShieldForce.scale.Y==.275 and a.ShieldForce.scale.Z==.22)
  for _,field in ipairs({'CoreShield','CharactersShield','Box'})do
   assert(a[field].scale.Z==4 and a[field].bHiddenInGame)
  end
  local s=M.status();assert(s.asherShieldReady and s.asherShieldWrites==1)
  assert(s.asherShieldOutcome=='normalized')
  assert(s.asherShieldBefore=='0.22,0.275,1.5' and s.asherShieldAfter=='0.22,0.275,0.22')
 ''',
 'repeated Begin events skip writes and ownership admission without Tick scans or logs': r'''
  wallStarted();local a=shield();shieldFire(a);local admissions=shieldAdmissions
  assert(hooks[SHIELD..':ReceiveTick']==nil)
  for i=1,1000 do shieldFire(a)end
  assert(#shieldCalls==1 and shieldAdmissions==admissions)
  local s=M.status();assert(s.asherShieldCallbacks==1001 and s.asherShieldUnchanged==1000)
  assert(s.asherShieldMaxMs>=0 and s.asherShieldAverageMs>=0)
  assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
 ''',
 'each new cast uses the final native volume-size transform instead of default dimensions': r'''
  wallStarted();local a=shield();shieldFire(a)
  local b=shield(2650);b.ShieldForce.scale={X=.33,Y=.45,Z=.66};shieldFire(b)
  assert(#shieldCalls==2 and b.ShieldForce.scale.X==.33 and b.ShieldForce.scale.Y==.45 and b.ShieldForce.scale.Z==.33)
  assert(a.ShieldForce.scale.Z==.22)
 ''',
 'strong and six skin children retain their authored Niagara and inherited event': r'''
  wallStarted()
  local classes={SHIELD,(SHIELD:gsub('HV_ShieldzShield','HV_ShieldzShield_Child_Strong'))}
  for _,skin in ipairs({'Moist','Shogun','SummerSplash'})do
   for _,kind in ipairs({'HV_ShieldzShield','HV_ShieldzShield_Child_Strong'})do
    classes[#classes+1]='/Game/Prometheus/Characters/Shieldz/'..skin..'/'..kind..'_'..skin..'.'..kind..'_'..skin..'_C'
   end
  end
  for i,cls in ipairs(classes)do local a=shield(2700+i,cls);shieldFire(a);assert(shieldCalls[i].component==a.ShieldForce)end
  assert(#shieldCalls==8)
 ''',
 'foreign or unreviewed actor classes cannot reuse the event': r'''
  wallStarted();shieldFire(shield(2603,'/Unknown.Child_C'));assert(#shieldCalls==0)
 ''',
 'guest foreign-world old-pawn or destroying actors stay untouched': r'''
  wallStarted();local a=shield();a.authority=false;shieldFire(a)
  a=shield(2603);a.world=object(3000,'World','/Other');shieldFire(a)
  a=shield(2604);a.instigator=object(3001,'Character_Base_C','/Old');shieldFire(a)
  a=shield(2605);a.destroying=true;shieldFire(a)
  assert(#shieldCalls==0)
 ''',
 'foreign non-Niagara or invalid components stay untouched': r'''
  wallStarted();local a=shield();a.ShieldForce.owner=PAWN;shieldFire(a)
  a=shield(2603);a.ShieldForce.nativeAlive=false;shieldFire(a)
  a=shield(2604);a.ShieldForce=a.CoreShield;shieldFire(a)
  assert(#shieldCalls==0)
 ''',
 'component replacement during scale read prevents stale write': r'''
  wallStarted();local a=shield();shieldBoundary=function(stage)if stage=='read'then a.ShieldForce=shield(2700).ShieldForce end end
  shieldFire(a);assert(#shieldCalls==0 and not M.status().asherShieldDisabled)
 ''',
 'stop during scale read prevents any write': r'''
  wallStarted();local a=shield();shieldBoundary=function(stage)if stage=='read'then M.stop('interrupted')end end
  shieldFire(a);assert(#shieldCalls==0 and not M.status().active)
 ''',
 'pawn changes before the write do not alter the old cast': r'''
  wallStarted();local a=shield();shieldBoundary=function(stage)if stage=='read'then PC.Pawn=object(3000,'Character_Base_C','/NewPawn')end end
  shieldFire(a);assert(#shieldCalls==0)
  assert(M.status().asherShieldOutcome=='admission_rejected' and M.status().asherShieldBefore=='0.22,0.275,1.5')
 ''',
 'stop during write prevents stale readback and hooks remain inert': r'''
  wallStarted();local a=shield();shieldBoundary=function(stage)if stage=='write'then M.stop('interrupted')end end
  shieldFire(a);assert(#shieldCalls==1 and M.status().asherShieldWrites==0)
  shieldFire(a);assert(#shieldCalls==1)
 ''',
 'reentrant scale writes cannot duplicate the correction': r'''
  wallStarted();local a=shield();shieldBoundary=function(stage)if stage=='write'then shieldFire(a)end end
  shieldFire(a);assert(#shieldCalls==1 and M.status().asherShieldWrites==1)
 ''',
 'nonfinite dimensions disable only this supplement': r'''
  wallStarted();local a=shield();a.ShieldForce.scale.Z=0/0;shieldFire(a)
  assert(#shieldCalls==0 and M.status().asherShieldDisabled and M.status().active)
  a.ShieldForce.scale.Z=2;shieldFire(a);assert(#shieldCalls==0)
 ''',
 'listen host corrects the connected guest shield': r'''
  wallStarted();function RPAWN:IsFullyInitialized()return true end
  local a=shield(2800,nil,RPS,RPAWN);shieldFire(a);assert(#shieldCalls==1)
 ''',
 'disconnected guest receives no scale writes': r'''
  wallStarted();function RPAWN:IsFullyInitialized()return true end
  local a=shield(2800,nil,RPS,RPAWN);CONNECTION.OwningActor=PC;shieldFire(a);assert(#shieldCalls==0)
 ''',
}

if __name__=='__main__':
 solo=dict(list(CASES.items())[:-2]);host=dict(list(CASES.items())[-2:])
 results=[run_cases(SETUP,solo),run_cases(SETUP+'\nhostSetup()\n',host)]
 result={'passed':sum(x['passed']for x in results),'total':sum(x['total']for x in results),'cases':[c for x in results for c in x['cases']]}
 print(json.dumps(result,indent=2));raise SystemExit(int(result['passed']!=result['total']))
