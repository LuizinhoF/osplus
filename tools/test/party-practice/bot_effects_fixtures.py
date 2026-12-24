"""Exercise the real effects hooks with independent Practice AI, host and guest identities."""
import json

from bot_effect_audio_fixtures import BOT_SETUP, SOLO_PARTY
from effects_helper_fixtures import run_cases
from effects_entry_gates_fixtures import SETUP as CHARACTER
from effects_following_scale_fixtures import SETUP as SCALE
from effects_following_variants_fixtures import SETUP as STRIKE
from effects_lifecycle_visuals_fixtures import SETUP as IMPACT
from effects_rune_pool_fixtures import SETUP as ROSTER

RENDER = r"""
botCalls=0
HELPER.OSPlusParty_RestoreBotFollowingEffect=fn('/Test/BotFollowing',function(self,actor,ps,...)
 assert(ps==BPS and actor.owner==ps and actor.instigator==BPAWN)
 botCalls=botCalls+1
 self:OSPlusDebug_RestoreFollowingEffect(actor,ps,...)
end)
"""
PROJECTILES = r"""
preparePawn(BPAWN,BPS)
readbackBaseline=creationReadbackLogs
FOLLOWING[#FOLLOWING+1]={'Proj_EDMOniChainLightning_C',
 '/Game/Prometheus/Characters/EDMOni/Abilities/Primary/Proj_EDMOniChainLightning.Proj_EDMOniChainLightning_C',
 'SonicBoomProj','NiagaraId'}
function octavia(i)
 local a=following(#FOLLOWING,i or 9010,BPS,BPAWN)
 function a:GetOwnerPlayerState()error('must never re-enter own PRE hook')end
 return a
end
"""

CASES = {
    'Octavia primary uses its own team and skin exactly once, host still renders': r"""
        local a=octavia();followFire(a);followFire(a)
        assert(restores==1 and botCalls==1 and lastRestore.ps==BPS and lastRestore.id=='SonicBoomProj')
        followFire(following(1,9011,PS,PAWN))
        assert(restores==2 and botCalls==1 and lastRestore.ps==PS and M.status().active);quiet()
    """,
    'all seven flight types and Dubu wall use the casting bot': r"""
        for i,s in ipairs(FOLLOWING)do
            followFire(following(i,9000+i,BPS,BPAWN));assert(lastRestore and lastRestore.id==s[3])
        end
        assert(botCalls==7)
        EXPECTED_ID='WallProjectile';EXPECTED_PS=BPS
        followFire(projectile(9220,BPS,BPAWN));assert(botCalls==8)
        wallFire(wall(9221,BPS,BPAWN))
        assert(#wallSpawns==1 and wallSpawns[1].template==BPAWN.template);quiet()
    """,
    'AI creations, Atlas, Rune and Vyce use the eight live recipe boundaries': r"""
        for key in pairs(RECIPE_PATHS)do recipeFire(recipeActor(key,1000,BPS,BPAWN))end
        visualOkay(8);assert(#wallSpawns==4 and #drivers==3 and banishCalls==1 and #keeperCalls==2)
        for _,c in ipairs(wallSpawns)do assert(c.template==BPAWN.template)end
        quiet()
    """,
    'early Rune pool initializes once on readiness even if BeginPlay ran too soon': r"""
        BPAWN.classPath=RUNE_PATH;BPAWN.pending=true;local a=poolActor(7510,BPS);BPAWN.CurrentTeleportCircle=a
        readbackBaseline=creationReadbackLogs;poolFire(a);M.refreshOwnedVisuals();poolEmpty()
        BPAWN.pending=false;local ok,result=M.refreshOwnedVisuals();assert(ok and result.inspected==1)
        poolFire(a);M.refreshOwnedVisuals();visualOkay(1)
        assert(#wallSpawns==1 and wallSpawns[1].template==BPAWN.template and #meshCalls==1);quiet()
    """,
    'repeated actions avoid per-cast actor scans, logs and disk work': r"""
        for i=1,100 do followFire(octavia(10000+i))end
        assert(botCalls==100 and M.status().botFollowingReturns==100);quiet()
    """,
    'rejected bot helper cannot take down the human renderer': r"""
        HELPER.OSPlusParty_RestoreBotFollowingEffect=fn('/Test/RejectAI',function(self)
            self.LastSucceeded=false;self.LastResult=36
        end)
        followFire(octavia());assert(M.status().active and M.status().botFollowingRejected==1)
        followFire(following(1,8000));assert(restores==1 and lastRestore.ps==PS and M.status().active)
    """,
    'invalid bot flight data cannot disarm human projectile visuals': r'''
        local a=octavia();a.NiagaraId=name('Missing');followFire(a)
        assert(M.status().active and M.status().botFollowingRejected==1 and botCalls==0)
        followFire(following(1,8000));assert(restores==1 and lastRestore.ps==PS and M.status().active)
    ''',
    'missing bot template keeps human and later bot counters aligned': r'''
        local good=HELPER.OSPlusParty_RestoreBotFollowingEffect
        HELPER.OSPlusParty_RestoreBotFollowingEffect=fn('/Test/BotNoTemplate',function(self)
            self.EffectsActive=true;self.LastSucceeded=false;self.LastResult=71;self.AttemptCount=self.AttemptCount+1
        end)
        followFire(octavia());assert(M.status().active and M.status().botFollowingRejected==1)
        HELPER.OSPlusParty_RestoreBotFollowingEffect=good
        followFire(following(1,8000));followFire(octavia(9401))
        assert(restores==2 and botCalls==1 and M.status().active and M.status().botFollowingReturns==1)
    ''',
    'shared helper disarm is never swallowed as a harmless bot rejection': r'''
        HELPER.OSPlusParty_RestoreBotFollowingEffect=fn('/Test/BrokenPostSpawn',function(self)
            self.EffectsActive=false;self.LastSucceeded=false;self.LastResult=72;self.AttemptCount=self.AttemptCount+1
        end)
        followFire(octavia());assert(not M.status().active)
    ''',
    'broken bot Dubu wall cannot turn off player walls': r'''
        local a=wall(9401,BPS,BPAWN);a.CollisionCapsule=nil;wallFire(a)
        assert(M.status().botSlamWallDisabled and not M.status().slamWallDisabled)
        wallFire(wall(9402));assert(#wallSpawns==1 and M.status().slamWallReturns==1)
    ''',
    'old helper missing new function does not fall back to a player': r"""
        HELPER.OSPlusParty_RestoreBotFollowingEffect=nil
        followFire(octavia());assert(M.status().active and restores==0 and M.status().botFollowingRejected==1)
        followFire(following(1,8000));assert(restores==1 and lastRestore.ps==PS and M.status().active)
    """,
    'maximum six bots and two guests retain effects for the host too': r"""
        for i=#GS.PlayerArray+1,9 do GS.PlayerArray[i]=object(7800+i,'PlayerState_Game_C','/Test/PS'..i)end
        followFire(octavia());followFire(following(1,8000));assert(restores==2 and botCalls==1)
        assert(M.status().active);quiet()
    """,
}
for reason, change in {
    'departed': 'table.remove(GS.PlayerArray)',
    'duplicated': 'table.insert(GS.PlayerArray,BPS)',
    'oversized roster': 'for i=1,12 do table.insert(GS.PlayerArray,PS)end',
    'foreign keeper': 'KEEPER.owner=GM',
    'stale controller': 'AI.Pawn=PAWN',
    'wrong authority': 'BPS.authority=false',
    'old pawn': 'BPS.Pawn=PAWN',
    'dead pawn': 'BPAWN.dead=true',
    'retiring controller': 'AI.destroying=true',
    'unpossessed': 'BPAWN.Controller=nil',
    'unready': 'BPAWN.pending=true',
    'wrong role': 'BPAWN.botControlled=false',
    'wrong instigator': 'a.instigator=PAWN',
    'forged bot': 'AI.kind="PlayerController_Practice_C"',
    'foreign pawn': 'BPAWN.world=GM',
}.items():
    CASES['skip ' + reason] = 'local a=octavia();' + change + r"""
        followFire(a);assert(botCalls==0 and restores==0 and M.status().active);quiet()
    """

GROUPS = [
    (ROSTER, RENDER + PROJECTILES, CASES),
    (STRIKE, RENDER + 'BOT_MATH.Conv_VectorToRotator=MATH.Conv_VectorToRotator\n', {
        'variant strikes use their native angle and size': r"""
            for i=1,5 do vfire(variant(i,8300+i,BPS,BPAWN));assert(lastRestore and lastRestore.ps==BPS)
                if i~=3 then assert(lastRestore.angle.Yaw==90 and lastRestore.scale.X==1.3)end
            end
            assert(botCalls==5 and M.status().active)
        """,
    }),
    (SCALE, RENDER, {
        'AiMi uses only the bot owned managed component and drops later scales after removal': r"""
            local a=projectile('orb',8600,BPS,BPAWN);event(a,'OnRep_CurrentScale')
            a.CurrentScale.X=2;event(a,'OnRep_CurrentScale')
            assert(botCalls==1 and updates==2 and a.ProjVFX.scale.X==2)
            table.remove(GS.PlayerArray);event(a,'OnRep_CurrentScale');assert(updates==2 and M.status().active)
        """,
    }),
    (CHARACTER, '', {
        'X arms and drops both attachments on his own pawn': r"""
            character('x',BPAWN);entry('x',BPAWN);assert(#entryCalls==3 and entryCalls[3].kind=='activate')
            BPAWN.XBrawlVFXState=false;entry('x',BPAWN);assert(#entryCalls==6 and entryCalls[6].kind=='deactivate')
        """,
        'Kazan form cosmetic uses bot owner': "entry('kazan',character('kazan',BPAWN));assert(#entryCalls==1)",
    }),
    (IMPACT, r"""
        HELPER.OSPlus_RestoreBotVyceTargeting=HELPER.OSPlus_RestoreVyceTargeting
        HELPER.OSPlus_RestoreVyceTargeting=nil;BPAWN.GetNiagaraTemplate=tailTemplate
    """, {
        'Luna uses both typed bot warning rings and one real destruction boundary': r"""
            local a=impact('luna',8000,BPS,BPAWN);impactBegin('luna',a);impactBegin('luna',a)
            assert(#warningCalls==2 and warningCalls[1].ps==BPS and warningCalls[2].ps==BPS)
            impactEnd('luna',a);assert(#impactSpawns==1 and #warningCalls==2)
        """,
    }),
]

if __name__ == '__main__':
    results = []
    for role, init in [('solo', SOLO_PARTY), ('host', 'hostSetup()\n')]:
        for setup, before, tests in GROUPS:
            report = run_cases(setup + init + BOT_SETUP + before,
                               {role+' '+key: 'wallStarted();\n'+case for key, case in tests.items()})
            results.extend(report['cases'])
    passed = sum(case['pass'] for case in results)
    print(json.dumps(dict(total=len(results), passed=passed, cases=results), indent=2))
    raise SystemExit(passed != len(results))
