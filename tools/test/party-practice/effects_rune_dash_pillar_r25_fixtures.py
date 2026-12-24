"""Actual effects module: Rune secondary inherits both HV_Pillar visual tails.

The shipping HV_DashPillar data-only child overrides tags, not these events.
These mocks test event admission and native cosmetic contracts, not UE rendering.
"""
import hashlib
import json
from pathlib import Path
import sys

from effects_helper_fixtures import SOURCE_PATH, run_cases
from effects_roster_fixtures import ROSTER_SETUP


SETUP = ROSTER_SETUP + r'''
DASH_PILLAR='/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/Pillar/HV_DashPillar.HV_DashPillar_C'
function dashPillar(id,ps,pawn)
 local a=recipeActor('pillar',id,ps,pawn)
 a.classPath=DASH_PILLAR;a.kind='HV_DashPillar_C'
 return a
end
function endPillar(a)
 a.bDisabledAndMarkedForDestruction=true;a.key='pillar_end';recipeFire(a)
end
function assertPillar(a,pawn,ps)
 local c=wallSpawns[#wallSpawns]
 assert(c and c.target==a.VFXAttach and c.template==pawn.template)
 assert(c.location.X==0 and c.location.Y==0 and c.location.Z==0)
 assert(c.angle.Pitch==12 and c.angle.Yaw==23 and c.angle.Roll==-34)
 assert(c.mode==0 and c.destroy and c.activate and c.pool==0 and c.preCull)
 local color=colorCalls[#colorCalls];assert(color.component==c.component and color.key=='TeamColor')
 local d=driverCalls[#driverCalls]
 assert(d.method=='ConfigureMirrorScale' and d.target==a.VFXAttach and d.args[1]==a.Cylinder and #d.args==1)
 assert(d.driver.spawn.owner==a and d.driver.spawn.world==WORLD and d.driver.spawn.collision==1)
end
function assertPillarEnd(pawn,ps)
 local c=keeperCalls[#keeperCalls];assert(c and c.ps==ps and c.template==pawn.template)
 assert(c.location.X==51 and c.location.Y==-62 and c.location.Z==73)
 assert(c.angle.Pitch==0 and c.angle.Yaw==0 and c.angle.Roll==0)
 assert(c.scale.X==1 and c.scale.Y==1 and c.scale.Z==1)
 assert(c.flags[1] and c.flags[2] and c.flags[3] and not c.flags[4])
end
'''

CASES = {
    'secondary child inherited BeginPlay restores the exact parent cosmetic tail': r'''
        rosterStarted();local a=dashPillar();recipeFire(a)
        assert(#wallSpawns==1 and #driverCalls==1 and #colorCalls==1)
        assertPillar(a,PAWN,PS);visualOkay(1);quiet()
    ''',
    'secondary child inherited disable event restores independent despawn tail once': r'''
        rosterStarted();local a=dashPillar();recipeFire(a);endPillar(a);endPillar(a)
        assert(#wallSpawns==1 and #driverCalls==1 and #keeperCalls==1)
        assertPillarEnd(PAWN,PS);assert(M.status().visualDuplicates==1);visualOkay(2);quiet()
    ''',
    'primary and secondary retain separate actor and lifecycle receipts': r'''
        rosterStarted();local primary=recipeActor('pillar',1000);local secondary=dashPillar(1001)
        recipeFire(primary);recipeFire(secondary);recipeFire(primary);recipeFire(secondary)
        assert(#wallSpawns==2 and #driverCalls==2 and M.status().visualDuplicates==2)
        assertPillar(secondary,PAWN,PS);endPillar(primary);endPillar(secondary)
        assert(#keeperCalls==2);visualOkay(4);quiet()
    ''',
    'secondary source scale comes from native Cylinder without gameplay field writes': r'''
        rosterStarted();local a=dashPillar();a.CurrentScale=99;a.StartScale=7;a.Cylinder.scale={X=3,Y=4,Z=1}
        recipeFire(a);assert(#scaleCalls==1 and scaleCalls[1].component==a.VFXAttach)
        assert(scaleCalls[1].value.X==3 and scaleCalls[1].value.Y==4 and scaleCalls[1].value.Z==1)
        assert(a.CurrentScale==99 and a.StartScale==7 and a.Cylinder.scale.X==3)
        visualOkay(1);quiet()
    ''',
    'unreviewed subclasses remain rejected at both inherited events': r'''
        rosterStarted();local a=dashPillar();a.classPath=DASH_PILLAR..'_Unreviewed'
        recipeFire(a);endPillar(a);assert(#events==0);visualOkay(0);quiet()
    ''',
    'client role gets no supplemental child cosmetics': r'''
        rosterStarted();local a=dashPillar();a.authority=false
        recipeFire(a);endPillar(a);assert(#events==0);visualOkay(0);quiet()
    ''',
    'replaced owning pawn rejects both child tails': r'''
        rosterStarted();local a=dashPillar();PC.Pawn=object(9876,'Character_Base_C','/Test/Replacement')
        PC.Pawn.PlayerState=PS
        function PC.Pawn:IsDead()return false end
        function PC.Pawn:IsLocallyControlled()return true end
        recipeFire(a);endPillar(a);assert(#events==0);visualOkay(0);quiet()
    ''',
    'destroying secondary actor cannot emit either tail': r'''
        rosterStarted();local a=dashPillar();a.destroying=true
        recipeFire(a);endPillar(a);assert(#events==0);visualOkay(0);quiet()
    ''',
    'stop during secondary source getter prevents spawn and driver creation': r'''
        rosterStarted();boundary=function(kind)if kind=='sourceScale'then assert(M.stop('fixture'))end end
        recipeFire(dashPillar());assert(#scaleCalls==0 and #wallSpawns==0 and #drivers==0)
    ''',
    'stop and reentry reuse only parent registrations and admit a fresh secondary': r'''
        rosterStarted();recipeFire(dashPillar(1000));assert(M.stop('fixture'));rosterStarted()
        recipeFire(dashPillar(1001));assert(#wallSpawns==2 and #drivers==2)
        assert(registrationCount[recipeHook('pillar')]==1 and registrationCount[recipeHook('pillar_end')]==1)
        assert(hooks[DASH_PILLAR..':ReceiveBeginPlay']==nil and hooks[DASH_PILLAR..':OnDisabledAndMarkedForDestruction']==nil)
        visualOkay(1);quiet()
    ''',
}

HOST_CASES = {
    'party host repairs current remote human secondary with remote skin and owner': r'''
        rosterStarted(true);local a=dashPillar(1000,RPS,RPAWN);recipeFire(a);endPillar(a)
        assert(#wallSpawns==1 and #driverCalls==1 and #keeperCalls==1)
        assertPillar(a,RPAWN,RPS);assertPillarEnd(RPAWN,RPS)
        assert(drivers[1].spawn.cls.path==PARTY_DRIVER);visualOkay(2);quiet()
    ''',
    'party host repairs local human secondary once': r'''
        rosterStarted(true);local a=dashPillar();recipeFire(a);endPillar(a)
        assert(#wallSpawns==1 and #keeperCalls==1);assertPillar(a,PAWN,PS);assertPillarEnd(PAWN,PS)
        visualOkay(2);quiet()
    ''',
    'party host rejects bot disconnected and wrong-instigator secondaries': r'''
        rosterStarted(true);RPS.bot=true;local a=dashPillar(1000,RPS,RPAWN);recipeFire(a);endPillar(a);RPS.bot=false
        local connection=REMOTE.NetConnection;REMOTE.NetConnection=nil
        a=dashPillar(1001,RPS,RPAWN);recipeFire(a);endPillar(a);REMOTE.NetConnection=connection
        a=dashPillar(1002,RPS,PAWN);recipeFire(a);endPillar(a)
        assert(#events==0);visualOkay(0);quiet()
    ''',
}


if __name__ == '__main__':
    source_sha256 = hashlib.sha256(SOURCE_PATH.read_bytes()).hexdigest()
    output = run_cases(SETUP, CASES)
    hosts = run_cases(SETUP + '\nhostSetup();preparePawn(RPAWN,RPS)\n', HOST_CASES)
    output['cases'].extend(hosts['cases'])
    output['passed'] += hosts['passed']
    output['total'] += hosts['total']
    output['source_bytes_sha256'] = source_sha256
    output['fixture_bytes_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    assert hashlib.sha256(SOURCE_PATH.read_bytes()).hexdigest() == source_sha256, 'Source changed during fixtures'
    print(json.dumps(output, indent=2))
    sys.exit(0 if output['passed'] == output['total'] else 1)
