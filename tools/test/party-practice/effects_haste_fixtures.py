"""Era buff's cosmetic initialization, with a non-Actor source and live owner."""
import json
import sys
from effects_helper_fixtures import run_cases
from effects_roster_fixtures import ROSTER_SETUP

SETUP = ROSTER_SETUP + r'''
function haste(pawn,ps,id)
 local b=object(id or 9000,'Buff_EmpoweringEnchanterTeamHaste_C','/Test/Haste/'..(id or 9000),HASTE_PATH)
 b.pawn=pawn or PAWN;b.ps=ps or PS;b.Range=600;b.VFXTemplateId=name('TeamHasteLive')
 function b:GetOwnerCharacter()return self.pawn end
 function b:GetOwnerPlayerState()return self.ps end
 for _,key in ipairs({'HasAuthority','IsActorBeingDestroyed','GetInstigatorCharacter','GetWorld','K2_GetActorLocation'})do
  b[key]=function()error('Actor API on buff: '..key)end
 end
 return b
end
function hasteFire(b)hooks[HASTE_PATH..':OnInitialized'](b)end
function PAWN:K2_GetActorLocation()record('pawnLocation',self);return {X=51,Y=-62,Z=73}end
'''

CASES = {
    'exact native cosmetic transform and flags, once per buff': r'''
        rosterStarted();local b=haste();hasteFire(b);hasteFire(b);visualOkay(1)
        assert(#keeperCalls==1 and #drivers==0 and #wallSpawns==0)
        local c=keeperCalls[1];assert(c.ps==PS and c.template==PAWN.template)
        assert(c.location.X==51 and c.location.Y==-62 and c.location.Z==1)
        assert(c.angle.Pitch==0 and c.angle.Yaw==0 and c.angle.Roll==0)
        assert(math.abs(c.scale.X-6)<0.000001 and c.scale.X==c.scale.Y and math.abs(c.scale.Z-1.2)<0.000001)
        assert(c.flags[1] and c.flags[2] and c.flags[3] and c.flags[4]==false)
        assert(M.status().visualDuplicates==1);quiet()
    ''',
    'new native buff may show its own cast without reapplying gameplay': r'''
        rosterStarted();hasteFire(haste());hasteFire(haste(nil,nil,9001));visualOkay(2);assert(#keeperCalls==2);quiet()
    ''',
    'stale source character cannot render on the new pawn': r'''
        rosterStarted();local b=haste();PC.Pawn=object(123,'Character_Base_C','/Test/NewPawn')
        function PC.Pawn:IsDead()return true end
        hasteFire(b);assert(#keeperCalls==0 and M.status().visualAttempts==0)
    ''',
    'foreign player state cannot use local character': r'''
        rosterStarted();hasteFire(haste(PAWN,object(124,'PlayerState_Game_C','/Other/PS')))
        assert(#keeperCalls==0 and M.status().visualAttempts==0);quiet()
    ''',
    'missing template is reported and not retried': r'''
        rosterStarted();templateMissing=true;local b=haste();hasteFire(b);hasteFire(b)
        assert(#keeperCalls==0 and M.status().visualTemplatesMissing==1 and M.status().visualLastMissingTemplate=='TeamHasteLive');quiet()
    ''',
    'expired buff during template resolution has no late visual': r'''
        rosterStarted();local b=haste();templateCallback=function()b.nativeAlive=false end
        hasteFire(b);assert(#keeperCalls==0)
    ''',
    'stop during template resolution has no late visual': r'''
        rosterStarted();templateCallback=function()M.stop('exit')end
        hasteFire(haste());assert(#keeperCalls==0 and not M.status().active)
    ''',
    'travel during position getter has no late visual': r'''
        rosterStarted();boundary=function(kind)if kind=='pawnLocation'then M.stop('travel')end end
        hasteFire(haste());assert(#keeperCalls==0 and M.status().visualErrors==0)
    ''',
    'invalid range isolates this recipe': r'''
        rosterStarted();local b=haste();b.Range=0;hasteFire(b)
        assert(#keeperCalls==0 and M.status().visualErrors==1 and M.status().active)
        recipeFire(recipeActor('banish'));assert(banishCalls==1)
    ''',
    'remote connected human uses their own template and pose': r'''
        function RPAWN:K2_GetActorLocation()return {X=7,Y=8,Z=9}end
        rosterStarted(true);hasteFire(haste(RPAWN,RPS));visualOkay(1)
        assert(#keeperCalls==1 and keeperCalls[1].ps==RPS and keeperCalls[1].template==RPAWN.template)
        assert(keeperCalls[1].location.X==7 and keeperCalls[1].location.Y==8 and keeperCalls[1].location.Z==1);quiet()
    ''',
    'disconnected human is excluded': r'''
        rosterStarted(true);REMOTE.NetConnection=nil
        hasteFire(haste(RPAWN,RPS));assert(#keeperCalls==0 and M.status().visualAttempts==0)
    ''',
}

if __name__ == '__main__':
    host_cases = {key: CASES.pop(key) for key in (
        'remote connected human uses their own template and pose', 'disconnected human is excluded')}
    result = run_cases(SETUP, CASES)
    host = run_cases(SETUP + '\nhostSetup();preparePawn(RPAWN,RPS)\n', host_cases)
    result['cases'].extend(host['cases'])
    result['passed'] += host['passed']
    result['total'] += host['total']
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['passed'] == result['total'] else 1)
