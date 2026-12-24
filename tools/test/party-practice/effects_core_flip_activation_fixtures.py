"""Actual effects-module contracts for the authored Core Flip activation tail.

These test the exact event/sink and admission, not rendered pixels or networking.
"""
import argparse,hashlib,json,sys
from pathlib import Path
import effects_helper_fixtures as helper
from effects_roster_fixtures import ROSTER_SETUP

SETUP=ROSTER_SETUP+r'''
FLIP='/Game/Prometheus/Blueprints/Gameplay/HV_Sphere_Dribble.HV_Sphere_Dribble_C'
TEMPLATE='/Game/Prometheus/Commons/VFX/Strike/FilpStrike/NS_VFX_FlipStrike.NS_VFX_FlipStrike'
RECIPE_PATHS.core_flip_activation=FLIP
registry[FLIP]=object(651,'BlueprintGeneratedClass',FLIP)
registry[TEMPLATE]=object(652,'NiagaraSystem',TEMPLATE)
function PAWN:IsFullyInitialized()return true end
function PS:GetPawn()return PC.Pawn end
function activation(id,ps,pawn)
 local a=recipeActor('core_flip_activation',id,ps,pawn)
 a.bHidden=true;a.VolumeSize={X=300,Y=300,Z=300}
 local c=component(a,'Sphere','SphereComponent');c.scale={X=1.25,Y=2.5,Z=3.75}
 c.location={X=123,Y=-234,Z=62.15};c.angle={Pitch=3,Yaw=4,Roll=5};c.radius=150
 function c:K2_GetComponentRotation()record('sourceRotation',self);return self.angle end
 function c:K2_GetComponentLocation()record('sourceLocation',self);return self.location end
 function c:SetSphereRadius()error('must not replay collision setup')end
 function a:ReceiveBeginPlay()error('must not replay BeginPlay')end
 function a:OnVolumeBeginOverlap()error('must not replay hit gameplay')end
 function a:K2_AttachToActor()error('must not replay gameplay attachment')end
 return a
end
function exact(a,ps)
 local x=keeperCalls[#keeperCalls];assert(x and x.ps==ps and x.template==registry[TEMPLATE])
 assert(x.location.X==a.Sphere.location.X and x.location.Y==a.Sphere.location.Y and x.location.Z==a.Sphere.location.Z)
 assert(x.angle.Pitch==3 and x.angle.Yaw==4 and x.angle.Roll==5)
 assert(x.scale.X==a.Sphere.scale.X and x.scale.Y==a.Sphere.scale.Y and x.scale.Z==a.Sphere.scale.Z)
 assert(x.flags[1] and x.flags[2] and x.flags[3] and not x.flags[4])
 assert(a.Sphere.radius==150 and a.VolumeSize.X==300 and a.bHidden)
 assert(#scaleCalls==0 and #driverCalls==0 and #wallSpawns==0 and #colorCalls==0 and count('template')==0)
 for _,e in ipairs(events)do assert(e.kind=='sourceScale' or e.kind=='sourceRotation' or e.kind=='sourceLocation' or e.kind=='keeper',e.kind)end
end
'''
CASES={
'exact native HV renders hardcoded system using final Sphere world transform and TTTF flags':r'''rosterStarted();local a=activation();recipeFire(a);exact(a,PS);visualOkay(1);quiet()''',
'distinct casts each render while repeated native BeginPlay deduplicates':r'''rosterStarted();local a=activation(1000);recipeFire(a);recipeFire(a);recipeFire(activation(1001));assert(#keeperCalls==2 and M.status().visualDuplicates==1);visualOkay(2);quiet()''',
'native Sphere scale is copied without radius or actor size replacement':r'''rosterStarted();local a=activation();a.Sphere.scale={X=4,Y=5,Z=6};recipeFire(a);exact(a,PS);quiet()''',
'no activation event causes no guessed buff or energy based effect':r'''rosterStarted();PS.Energy=100;PAWN.Elusive=true;for i=1,20 do M.status()end;assert(#events==0 and #keeperCalls==0);visualOkay(0);quiet()''',
'client native presentation is never supplemented':r'''rosterStarted();local a=activation();a.authority=false;recipeFire(a);assert(#events==0);visualOkay(0);quiet()''',
'unknown derived hit volume is rejected':r'''rosterStarted();local a=activation();a.classPath=FLIP..'_Unknown';recipeFire(a);assert(#events==0);visualOkay(0)''',
'foreign world destroyed and disabled hit volumes are rejected':r'''rosterStarted();local a=activation(1000);a.world=object(900,'World','/Other');recipeFire(a);local b=activation(1001);b.destroying=true;recipeFire(b);local c=activation(1002);c.bDisabledAndMarkedForDestruction=true;recipeFire(c);assert(#events==0);visualOkay(0)''',
'foreign owner or instigator is rejected before transform reads':r'''rosterStarted();local a=activation(1000);a.owner=object(901,'PlayerState_Game_C','/Other');recipeFire(a);a=activation(1001);a.instigator=object(902,'Character_Base_C','/Other');recipeFire(a);assert(#events==0);visualOkay(0)''',
'foreign Sphere owner fails before native rendering':r'''rosterStarted();local a=activation();a.Sphere.owner=PAWN;recipeFire(a);assert(#keeperCalls==0 and M.status().visualErrors==1)''',
'missing hard template fails without fallback or cast-time asset load':r'''rosterStarted();registry[TEMPLATE]=nil;local loads=assetLoads;recipeFire(activation());assert(#keeperCalls==0 and assetLoads==loads and M.status().visualErrors==1)''',
'wrong template class cannot masquerade as a loaded NiagaraSystem':r'''rosterStarted();registry[TEMPLATE].kind='Material';recipeFire(activation());assert(#keeperCalls==0 and M.status().visualErrors==1)''',
'nonfinite rotation fails before native call':r'''rosterStarted();local a=activation();a.Sphere.angle.Yaw=0/0;recipeFire(a);assert(#keeperCalls==0 and M.status().visualErrors==1)''',
'nonfinite scale fails before native call':r'''rosterStarted();local a=activation();a.Sphere.scale.Z=0/0;recipeFire(a);assert(#keeperCalls==0 and M.status().visualErrors==1)''',
'Stop during scale read cancels later work':r'''rosterStarted();boundary=function(k)if k=='sourceScale'then assert(M.stop('exit'))end end;recipeFire(activation());assert(#keeperCalls==0 and not M.status().active)''',
'owner change during rotation read cancels native call':r'''rosterStarted();local a=activation();boundary=function(k)if k=='sourceRotation'then a.owner=object(901,'PlayerState_Game_C','/Next')end end;recipeFire(a);assert(#keeperCalls==0)''',
'instigator change during location read cancels native call':r'''rosterStarted();local a=activation();boundary=function(k)if k=='sourceLocation'then a.instigator=object(902,'Character_Base_C','/Next')end end;recipeFire(a);assert(#keeperCalls==0)''',
'Sphere identity replacement during transform read cancels native call':r'''rosterStarted();local a=activation();boundary=function(k)if k=='sourceScale'then local c=component(a,'Sphere','SphereComponent');c.id=c.id+1 end end;recipeFire(a);assert(#keeperCalls==0)''',
'nested BeginPlay from native rendering never duplicates the burst':r'''rosterStarted();local a=activation();boundary=function(k)if k=='keeper'then recipeFire(a)end end;recipeFire(a);assert(#keeperCalls==1);visualOkay(1);quiet()''',
'Stop and reentry preserve one hook and admit the next exact cast':r'''rosterStarted();recipeFire(activation(1000));assert(M.stop('exit'));rosterStarted();recipeFire(activation(1001));assert(#keeperCalls==2 and registrationCount[recipeHook('core_flip_activation')]==1);visualOkay(1);quiet()''',
'native lifetime and host gameplay remain untouched after HV destruction':r'''rosterStarted();local a=activation();recipeFire(a);a.destroying=true;recipeFire(a);assert(M.stop('exit'));recipeFire(activation(1001));assert(#keeperCalls==1 and #drivers==0)''',
}
HOST_CASES={
'listen-host local event keeps native replication and keeper ownership':r'''rosterStarted(true);local a=activation();recipeFire(a);exact(a,PS);assert(M.status().preserveReplicationHost and not M.status().localNiagara);visualOkay(1);quiet()''',
'connected remote human uses its own native owner exactly once on host':r'''rosterStarted(true);local a=activation(2000,RPS,RPAWN);recipeFire(a);recipeFire(a);exact(a,RPS);assert(#keeperCalls==1);visualOkay(1);quiet()''',
'disconnected remote owner is rejected':r'''rosterStarted(true);REMOTE.NetConnection=nil;recipeFire(activation(2000,RPS,RPAWN));assert(#events==0);visualOkay(0)''',
'remote bot and duplicated connection remain rejected':r'''rosterStarted(true);RPS.bot=true;recipeFire(activation(2000,RPS,RPAWN));RPS.bot=false;DRIVER.ClientConnections[2]=CONNECTION;recipeFire(activation(2001,RPS,RPAWN));assert(#events==0);visualOkay(0)''',
'remote disconnect during transform read cancels native call':r'''rosterStarted(true);boundary=function(k)if k=='sourceRotation'then REMOTE.NetConnection=nil end end;recipeFire(activation(2000,RPS,RPAWN));assert(#keeperCalls==0)''',
}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--source',type=Path,default=helper.SOURCE_PATH);p.add_argument('--output',type=Path);args=p.parse_args()
 helper.SOURCE_PATH=args.source.resolve();helper.SOURCE=helper.SOURCE_PATH.read_text(encoding='utf-8');h=hashlib.sha256(helper.SOURCE_PATH.read_bytes()).hexdigest()
 result=helper.run_cases(SETUP,CASES);host=helper.run_cases(SETUP+'\nhostSetup();preparePawn(RPAWN,RPS)\n',HOST_CASES)
 result['normalized_source_sha256']=result.pop('sha256')
 result['cases']+=host['cases'];result['passed']+=host['passed'];result['total']+=host['total'];result['source_bytes_sha256']=h;result['fixture_bytes_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
 assert h==hashlib.sha256(helper.SOURCE_PATH.read_bytes()).hexdigest(),'Source changed during fixture run'
 if args.output:args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(result,indent=2));sys.exit(result['passed']!=result['total'])
