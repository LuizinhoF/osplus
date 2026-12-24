"""Actual-module invariant: Mako's held circle is not its hidden native preview.

Previous r25 takeover fixtures are preserved with their receipts in mako-r26.
"""
import json
import sys
from effects_helper_fixtures import run_cases
from effects_attached_tails_fixtures import SETUP as TAIL_SETUP

SETUP = TAIL_SETUP + r'''
MAKO='/Game/Prometheus/Characters/DrumOni/C_DrumOni.C_DrumOni_C'
PAWN.classPath=MAKO
targetLookups,visibilityWrites=0,0
function PAWN:GetTargetingActorForAbilitySlot()
 targetLookups=targetLookups+1;error('Mako held circle is not its native targeting preview')
end
registry['/Script/Engine.Actor:SetActorHiddenInGame']=fn('SetActorHiddenInGame',function()
 visibilityWrites=visibilityWrites+1;error('Mako must not override native preview visibility')
end)
function makoBegin(id)
 local actor=tail('mako_drumroll',id or 6300);tailFire('mako_drumroll',actor);return actor
end
function noPreviewOverride()
 assert(targetLookups==0 and visibilityWrites==0)
 assert(M.status().makoTargetingOutcome==nil and M.status().makoTargetingShown==nil)
end
'''

CASES = {
    'Mako drum suffix never resolves or overrides native preview': r'''
        wallStarted();makoBegin();assert(#tailSpawns==1 and #tailColors==1);noPreviewOverride()
    ''',
    'duplicate Begin preserves one authored drum suffix and native preview': r'''
        wallStarted();local a=makoBegin();tailFire('mako_drumroll',a)
        assert(#tailSpawns==1);noPreviewOverride()
    ''',
    'recast and session stop preserve native targeting ownership': r'''
        wallStarted();makoBegin(6300);makoBegin(6400);assert(#tailSpawns==2)
        assert(M.stop('exit'));assert(M.stop('again'));noPreviewOverride()
    ''',
    'world transition stop makes no targeting calls': r'''
        wallStarted();makoBegin();VIEW.world=object(9000,'World','/NewWorld')
        assert(M.stop('travel'));noPreviewOverride()
    ''',
    'idle diagnostics cannot reintroduce a targeting visibility repair': r'''
        wallStarted();makoBegin();local beforePrint,beforeFile=prints,fileOpens
        for i=1,50 do M.status()end
        assert(scans==scanBaseline and prints==beforePrint and fileOpens==beforeFile);noPreviewOverride()
    ''',
}
HOST = {
    'host local and remote drum suffixes preserve native targeting previews': r'''
        wallStarted();makoBegin();RPAWN.classPath=MAKO;RPAWN.GetNiagaraTemplate=tailTemplate
        local remote=tail('mako_drumroll',7100,RPS,RPAWN);tailFire('mako_drumroll',remote)
        assert(#tailSpawns==2 and tailSpawns[2].template==RPAWN.template);noPreviewOverride()
    ''',
}

if __name__ == '__main__':
    result = run_cases(SETUP, CASES)
    host = run_cases(SETUP + '\nhostSetup()\n', HOST)
    result['cases'] += host['cases']; result['passed'] += host['passed']; result['total'] += host['total']
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['passed'] == result['total'] else 1)
