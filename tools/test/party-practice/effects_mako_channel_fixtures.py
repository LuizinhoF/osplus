"""Actual module: Mako channel POST, post-buff scale and exact borrowed HV."""
import json
from effects_helper_fixtures import run_cases
from effects_attached_tails_fixtures import SETUP

CASES = {
    'only channel POST registers the Mako visual suffix': r'''
        wallStarted()
        assert(registrationCount[MAKO_CHANNEL]==1)
        assert(hooks[TAILS.mako_drumroll..':ReceiveBeginPlay']==nil)
        assert(hooks[MAKO_ABILITY..':ReceiveTick']==nil)
        assert(hooks[TAILS.mako_drumroll..':ReceiveTick']==nil)
    ''',
    'post-buff attachment produces native ground height and preserves later growth': r'''
        wallStarted();local a=tail('mako_drumroll');local ability=makoAbility(a)
        local parentScale=.5
        -- Native channel body creates/attaches HV, then applies its size GE.
        -- There is no visual at that earlier BeginPlay boundary.
        assert(#tailSpawns==0);parentScale=.5*math.sqrt(1.2)
        registry['/Script/Engine.SceneComponent:SetWorldScale3D']=fn('SetWorldScale3D',function(c,v)
            c.relativeZ=v.Z/parentScale;c.scale={X=v.X,Y=v.Y,Z=c.relativeZ*parentScale}
            tailScales[#tailScales+1]={component=c,scale=v}
        end)
        hooks[MAKO_CHANNEL](ability)
        assert(#tailSpawns==1 and #tailScales==1)
        local c=tailComponents[1]
        assert(close(c.relativeZ,2/math.sqrt(1.2)))
        assert(close(67.8767433-62.8767395*c.relativeZ*parentScale,5.0000038))
        -- Future native size changes still inherit normally: no absolute scale
        -- and no timer/tick resets this component after the event.
        parentScale=parentScale*1.1
        assert(close(c.relativeZ*parentScale,1.1))
        local beforePrint,beforeFile=prints,fileOpens
        for i=1,50 do M.status()end
        assert(#tailScales==1 and scans==scanBaseline and prints==beforePrint and fileOpens==beforeFile)
    ''',
    'same reusable ability emits once for each distinct active HV': r'''
        wallStarted();local a=tail('mako_drumroll');local ability=makoAbility(a)
        hooks[MAKO_CHANNEL](ability);hooks[MAKO_CHANNEL](ability)
        local b=tail('mako_drumroll',5400);ability.ActiveHitVolume=b
        hooks[MAKO_CHANNEL](ability);hooks[MAKO_CHANNEL](ability)
        assert(#tailSpawns==2 and tailSpawns[1].target==a.VFXSpawn and tailSpawns[2].target==b.VFXSpawn)
        assert(M.status().visualDuplicates==2)
    ''',
    'an absent native active HV performs no visual work': r'''
        wallStarted();local ability=makoAbility(tail('mako_drumroll'));ability.ActiveHitVolume=nil
        hooks[MAKO_CHANNEL](ability);assert(#tailSpawns==0 and M.status().visualErrors==0)
    ''',
    'a different active HV class cannot enter Mako suffix': r'''
        wallStarted();local a=tail('octavia_bassdrop');hooks[MAKO_CHANNEL](makoAbility(a))
        assert(#tailSpawns==0 and M.status().visualErrors==0)
    ''',
    'native canceled or destroying HV is rejected after channel return': r'''
        wallStarted();local a=tail('mako_drumroll');a.destroying=true;hooks[MAKO_CHANNEL](makoAbility(a))
        a.destroying=false;a.bDisabledAndMarkedForDestruction=true;hooks[MAKO_CHANNEL](makoAbility(a))
        assert(#tailSpawns==0 and M.status().visualErrors==0)
    ''',
    'foreign ability class or nonauthoritative ability cannot spawn': r'''
        wallStarted();local ability=makoAbility(tail('mako_drumroll'));ability.classPath='/Other/Ability'
        hooks[MAKO_CHANNEL](ability);ability.classPath=MAKO_ABILITY;ability.authority=false
        hooks[MAKO_CHANNEL](ability);assert(#tailSpawns==0)
    ''',
    'ability owner and native active HV owner must both match current pawn': r'''
        wallStarted();local a=tail('mako_drumroll');local ability=makoAbility(a)
        ability.ps=object(9001,'PlayerState_Game_C','/OtherPS');hooks[MAKO_CHANNEL](ability)
        ability.ps=PS;a.owner=object(9002,'PlayerState_Game_C','/OtherHVPS');hooks[MAKO_CHANNEL](ability)
        a.owner=PS;a.instigator=object(9003,'Character_Base_C','/OldPawn');hooks[MAKO_CHANNEL](ability)
        assert(#tailSpawns==0)
    ''',
    'active HV replacement during template lookup cancels old attachment': r'''
        wallStarted();local a=tail('mako_drumroll');local ability=makoAbility(a)
        tailBoundary=function(stage)if stage=='template'then ability.ActiveHitVolume=tail('mako_drumroll',5400)end end
        hooks[MAKO_CHANNEL](ability);assert(#tailSpawns==0 and M.status().visualErrors==0)
    ''',
    'channel cancellation during spawn prevents later color or scale writes': r'''
        wallStarted();local ability=makoAbility(tail('mako_drumroll'))
        tailBoundary=function(stage)if stage=='spawn' then ability.ActiveHitVolume=nil end end
        hooks[MAKO_CHANNEL](ability)
        assert(#tailSpawns==1 and #tailColors==0 and #tailScales==0 and M.status().visualErrors==0)
    ''',
    'ability replacement during color return prevents stale scale write': r'''
        wallStarted();local ability=makoAbility(tail('mako_drumroll'))
        tailBoundary=function(stage)if stage=='color'then ability.nativeAlive=false end end
        hooks[MAKO_CHANNEL](ability);assert(#tailColors==1 and #tailScales==0)
    ''',
    'owner change during template lookup cancels before spawn': r'''
        wallStarted();local ability=makoAbility(tail('mako_drumroll'))
        tailBoundary=function(stage)if stage=='template'then ability.pawn=object(9004,'Character_Base_C','/NewPawn')end end
        hooks[MAKO_CHANNEL](ability);assert(#tailSpawns==0)
    ''',
    'a reentrant channel callback cannot emit twice': r'''
        wallStarted();local ability=makoAbility(tail('mako_drumroll'))
        tailBoundary=function(stage)if stage=='spawn' then hooks[MAKO_CHANNEL](ability)end end
        hooks[MAKO_CHANNEL](ability);assert(#tailSpawns==1 and #tailScales==1)
    ''',
    'stopped callback cannot emit and reentry keeps one hook registration': r'''
        wallStarted();local a=tail('mako_drumroll');local ability=makoAbility(a)
        assert(M.stop('leave'));hooks[MAKO_CHANNEL](ability);assert(#tailSpawns==0)
        wallStarted();hooks[MAKO_CHANNEL](ability)
        assert(registrationCount[MAKO_CHANNEL]==1 and #tailSpawns==1)
    ''',
}

if __name__ == '__main__':
    result = run_cases(SETUP, CASES)
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result['passed'] != result['total']))
