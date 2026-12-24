"""Actual effects module: HV_BellyFlop's skipped client-only landing suffix.

The shipping BeginPlay scales its collision capsules before skipping JumpCracks
on authority. These checks assert only the native keeper call; they do not prove
Niagara rendering, material appearance, or paired in-game acceptance.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import effects_helper_fixtures as helper
from effects_roster_fixtures import ROSTER_SETUP


SETUP = ROSTER_SETUP + r'''
function PAWN:IsFullyInitialized()return self.initialized~=false end
DUBU='/Game/Prometheus/Blueprints/Gameplay/HV_BellyFlop.HV_BellyFlop_C'
RECIPE_PATHS.dubu_landing=DUBU
registry[DUBU]=object(650,'BlueprintGeneratedClass',DUBU)
function landing(id,ps,pawn)
 local a=recipeActor('dubu_landing',id,ps,pawn)
 a.NiagaraId=name('JumpCracks');a.VolumeSize={X=2.5,Y=3.75,Z=1.25}
 a.location={X=-145,Y=279,Z=62.15};a.bHidden=true
 a.BaseCapsule={nativeScale={X=2.5,Y=3.75,Z=1.25}}
 a.CoreCapsule={nativeScale={X=2.75,Y=4.125,Z=1.375}}
 function a:K2_GetActorLocation()record('landingLocation',self);return self.location end
 return a
end
function assertLanding(a,pawn,ps)
 local c=keeperCalls[#keeperCalls];assert(c and c.ps==ps and c.template==pawn.template)
 assert(c.location.X==a.location.X and c.location.Y==a.location.Y and c.location.Z==a.location.Z)
 assert(c.angle.Pitch==0 and c.angle.Yaw==0 and c.angle.Roll==0)
 assert(c.scale.X==a.VolumeSize.X and c.scale.Y==a.VolumeSize.Y and c.scale.Z==a.VolumeSize.Z)
 assert(c.flags[1]==true and c.flags[2]==true and c.flags[3]==true and c.flags[4]==false)
 assert(#scaleCalls==0 and #driverCalls==0 and #wallSpawns==0 and #colorCalls==0)
 assert(a.bHidden and a.BaseCapsule.nativeScale.X==2.5 and a.CoreCapsule.nativeScale.X==2.75)
 for _,e in ipairs(events)do
  assert(e.kind=='template' or e.kind=='landingLocation' or e.kind=='keeper',e.kind)
 end
end
'''

CASES = {
    'hidden landing HV emits native keeper effect with exact size position and flags': r'''
        rosterStarted();local a=landing();recipeFire(a)
        assert(#keeperCalls==1);assertLanding(a,PAWN,PS);visualOkay(1);quiet()
    ''',
    'same HV BeginPlay observation is deduplicated while distinct casts each render': r'''
        rosterStarted();local a=landing(1000);local b=landing(1001)
        recipeFire(a);recipeFire(a);recipeFire(b)
        assert(#keeperCalls==2 and M.status().visualDuplicates==1);visualOkay(2);quiet()
    ''',
    'event uses current native VolumeSize without unit conversion or radius replacement': r'''
        rosterStarted();local a=landing();a.VolumeSize={X=7,Y=8,Z=9};recipeFire(a)
        assertLanding(a,PAWN,PS);visualOkay(1);quiet()
    ''',
    'selected skin template and authored NiagaraId are resolved instead of hardcoded assets': r'''
        rosterStarted();PAWN.template=object(651,'NiagaraSystem','/Skin/Ludwig/CrackBlossom')
        local a=landing();a.NiagaraId=name('SkinLandingOverride');recipeFire(a)
        assertLanding(a,PAWN,PS)
        assert(events[1].kind=='template' and events[1].args[2]=='SkinLandingOverride');quiet()
    ''',
    'missing skin template creates no fallback effect': r'''
        rosterStarted();templateMissing=true;recipeFire(landing())
        assert(#keeperCalls==0 and M.status().visualTemplatesMissing==1 and M.status().visualErrors==0);quiet()
    ''',
    'client role is left to native client presentation': r'''
        rosterStarted();local a=landing();a.authority=false;recipeFire(a)
        assert(#events==0 and #keeperCalls==0);visualOkay(0);quiet()
    ''',
    'unreviewed derived class is not admitted by inherited hook': r'''
        rosterStarted();local a=landing();a.classPath=DUBU..'_Unreviewed';recipeFire(a)
        assert(#events==0);visualOkay(0);quiet()
    ''',
    'foreign world and destroying or disabled source create no cosmetic': r'''
        rosterStarted();local a=landing(1000);a.world=object(900,'World','/Other');recipeFire(a)
        local b=landing(1001);b.destroying=true;recipeFire(b)
        local c=landing(1002);c.bDisabledAndMarkedForDestruction=true;recipeFire(c)
        assert(#events==0);visualOkay(0);quiet()
    ''',
    'foreign owner and replaced pawn cannot receive the current local template': r'''
        rosterStarted();local a=landing(1000);a.owner=object(900,'PlayerState_Game_C','/OtherPS');recipeFire(a)
        local b=landing(1001);b.instigator=object(901,'Character_Base_C','/OldPawn');recipeFire(b)
        assert(#events==0);visualOkay(0);quiet()
    ''',
    'nonauthority PlayerState is rejected before template lookup': r'''
        rosterStarted();PS.authority=false;recipeFire(landing())
        assert(#events==0 and #keeperCalls==0)
    ''',
    'nonlocal current pawn is rejected before template lookup': r'''
        rosterStarted();function PAWN:IsLocallyControlled()return false end;recipeFire(landing())
        assert(#events==0 and #keeperCalls==0)
    ''',
    'uninitialized current pawn is rejected before template lookup': r'''
        rosterStarted();PAWN.initialized=false;recipeFire(landing())
        assert(#events==0 and #keeperCalls==0)
    ''',
    'Stop inside template lookup prevents the keeper call': r'''
        rosterStarted();templateCallback=function()assert(M.stop('fixture'))end
        recipeFire(landing());assert(#keeperCalls==0 and not M.status().active)
    ''',
    'Stop inside actor location getter prevents the keeper call': r'''
        rosterStarted();boundary=function(kind)if kind=='landingLocation'then assert(M.stop('fixture'))end end
        recipeFire(landing());assert(#keeperCalls==0 and not M.status().active)
    ''',
    'owner replacement during template lookup prevents the keeper call': r'''
        rosterStarted();local a=landing();templateCallback=function()a.owner=object(900,'PlayerState_Game_C','/OtherPS')end
        recipeFire(a);assert(#keeperCalls==0)
    ''',
    'instigator replacement during location getter prevents the keeper call': r'''
        rosterStarted();local a=landing();boundary=function(kind)
         if kind=='landingLocation'then a.instigator=object(901,'Character_Base_C','/OtherPawn')end
        end
        recipeFire(a);assert(#keeperCalls==0)
    ''',
    'source world departure during template lookup prevents the keeper call': r'''
        rosterStarted();local a=landing();templateCallback=function()a.world=object(900,'World','/Next')end
        recipeFire(a);assert(#keeperCalls==0)
    ''',
    'nested BeginPlay during render is suppressed and does not duplicate the landing': r'''
        rosterStarted();local a=landing();boundary=function(kind)if kind=='keeper'then recipeFire(a)end end
        recipeFire(a);assert(#keeperCalls==1);visualOkay(1);quiet()
    ''',
    'native auto-destroy lifetime remains independent of HV destruction or adapter Stop': r'''
        rosterStarted();local a=landing();recipeFire(a);a.destroying=true;recipeFire(a)
        assert(#keeperCalls==1);assertLanding(a,PAWN,PS);assert(M.stop('fixture'))
        recipeFire(landing(1001));assert(#keeperCalls==1 and #drivers==0)
    ''',
    'Stop and reentry install one event hook and admit the next fresh HV': r'''
        rosterStarted();recipeFire(landing(1000));assert(M.stop('fixture'));rosterStarted()
        recipeFire(landing(1001));assert(#keeperCalls==2 and registrationCount[recipeHook('dubu_landing')]==1)
        visualOkay(1);quiet()
    ''',
}

HOST_CASES = {
    'listen host local landing preserves native replication and keeper ownership': r'''
        rosterStarted(true);local a=landing();recipeFire(a);assertLanding(a,PAWN,PS)
        assert(#keeperCalls==1 and M.status().preserveReplicationHost and not M.status().localNiagara);visualOkay(1);quiet()
    ''',
    'connected remote human landing uses remote owner and current remote skin': r'''
        rosterStarted(true);local a=landing(2000,RPS,RPAWN);recipeFire(a);recipeFire(a)
        assertLanding(a,RPAWN,RPS);assert(#keeperCalls==1 and M.status().visualDuplicates==1);visualOkay(1);quiet()
    ''',
    'disconnected remote controller is rejected before render': r'''
        rosterStarted(true);REMOTE.NetConnection=nil;recipeFire(landing(2000,RPS,RPAWN))
        assert(#events==0);visualOkay(0);quiet()
    ''',
    'remote bot and duplicate native connection remain rejected': r'''
        rosterStarted(true);RPS.bot=true;recipeFire(landing(2000,RPS,RPAWN));RPS.bot=false
        DRIVER.ClientConnections[2]=CONNECTION;recipeFire(landing(2001,RPS,RPAWN))
        assert(#events==0);visualOkay(0);quiet()
    ''',
    'remote disconnection during template lookup prevents the keeper call': r'''
        rosterStarted(true);templateCallback=function()REMOTE.NetConnection=nil end
        recipeFire(landing(2000,RPS,RPAWN));assert(#keeperCalls==0)
    ''',
}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=helper.SOURCE_PATH)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    helper.SOURCE_PATH = args.source.resolve()
    helper.SOURCE = helper.SOURCE_PATH.read_text(encoding='utf-8')
    source_hash = hashlib.sha256(helper.SOURCE_PATH.read_bytes()).hexdigest()
    result = helper.run_cases(SETUP, CASES)
    hosts = helper.run_cases(SETUP + '\nhostSetup();preparePawn(RPAWN,RPS)\n', HOST_CASES)
    result['cases'].extend(hosts['cases'])
    result['passed'] += hosts['passed']
    result['total'] += hosts['total']
    result['source_bytes_sha256'] = source_hash
    result['fixture_bytes_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    assert source_hash == hashlib.sha256(helper.SOURCE_PATH.read_bytes()).hexdigest(), 'Source changed during fixtures'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['passed'] == result['total'] else 1)
