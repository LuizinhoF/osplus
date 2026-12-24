"""Actual terrain adapter against UE4SS's streamed Actor.GetWorld boundary.

These tests model the pinned actor helper's vestigial outer-world result and
native component-world dispatch separately. They do not prove a live pop event.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa import LuaRuntime

BASE_FIXTURE = Path(__file__).with_name('terrain_presentation_fixtures.py')
setup_assignment = next(n for n in ast.parse(BASE_FIXTURE.read_text(encoding='utf-8')).body
                        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'SETUP' for t in n.targets))
SETUP = ast.literal_eval(setup_assignment.value) + r'''
ATLAS='/Game/Prometheus/Maps/GameMap/LevelActors/GTV_UnstableAnomaly_AtlasLab.GTV_UnstableAnomaly_AtlasLab_C'
assetWorld=object('/MapLab.AssetWorld',20)
function atlas(id)
 local a=anomaly(id,true);a.class=object(ATLAS,nil,'BlueprintGeneratedClass')
 a.level=level;a.world=assetWorld
 return a
end
function reject(a)
 fireAnomaly(a);assert(#calls==0 and A.status().anomalyReturns==0 and A.status().errors==0)
end
'''

CASES = {
    'Atlas inherited pop hides the active meshes despite vestigial Actor.GetWorld': r'''
        assert(A.start());local a=atlas(1);a.Enabled=false
        a.GravityWellBigCapsule.collision=0;a.ExplodeCapsule.collision=0
        fireAnomaly(a)
        assert(#calls==3 and not a.Outter.visible and not a.Inner.visible and a.Plane.visible)
        assert(not a.Enabled and a.GravityWellBigCapsule.collision==0 and a.ExplodeCapsule.collision==0)
        assert(a.ServerRechargeTimeRemaining==10 and a.CurrentLifeTime==a.RechargeTime)
        assert(A.status().anomalyReturns==1 and A.status().errors==0)
    ''',
    'Atlas native recharge shows the active meshes and repeated receipts deduplicate': r'''
        assert(A.start());local a=atlas(1);a.Enabled=false;fireAnomaly(a)
        a.Enabled=true;a.GravityWellBigCapsule.collision=1;a.ExplodeCapsule.collision=1
        fireAnomaly(a);fireAnomaly(a)
        assert(#calls==6 and a.Outter.visible and a.Inner.visible and not a.Plane.visible)
        assert(A.status().anomalyReturns==2 and A.status().duplicates==1)
        assert(a.Enabled and a.GravityWellBigCapsule.collision==1 and a.ExplodeCapsule.collision==1)
    ''',
    'Obscura authored streamed teleporter retains owned audio visual and cleanup': r'''
        assert(A.start());local a=actor(1);a.level=level;a.world=assetWorld
        fire('Enabled',a);fire('Enable Countdown Started',a)
        assert(A.status().enabledReturns==1 and A.status().countdownReturns==1)
        assert(lastComponent:GetWorld()==world and lastComponent:GetOwner()==a)
        assert(A.stop());assert(lastComponent.destroyed and A.status().loops==0)
    ''',
    'same outer world cannot admit a level owned by another world': r'''
        assert(A.start());local a=anomaly(1);a.level=object('/otherLevel',30)
        a.level.OwningWorld=object('/otherWorld',31);reject(a)
    ''',
    'same owning world cannot admit a different loaded terrain or scenery level': r'''
        assert(A.start());local a=anomaly(1);a.level=object('/oldTerrainLevel',30)
        a.level.OwningWorld=world;reject(a)
    ''',
    'unloaded selected terrain rejects before any native presentation writes': r'''
        assert(A.start());stream.loaded=false;reject(atlas(1))
    ''',
    'invisible selected terrain rejects before any native presentation writes': r'''
        assert(A.start());stream.visible=false;reject(atlas(1))
    ''',
    'pending terrain transition rejects before any native presentation writes': r'''
        assert(A.start());stream.pending=true;reject(atlas(1))
    ''',
    'missing selected terrain cannot relax admission to any same-world actor': r'''
        assert(A.start());gs.CurrentTerrainData=nil;reject(atlas(1))
    ''',
    'old level identity cannot pass through a replacement wrapper with reused name': r'''
        assert(A.start());local a=atlas(1);a.level=object(level.path,9999);a.level.OwningWorld=world
        reject(a)
    ''',
    'native identity admits unequal Lua proxy wrappers for the same level and world': r'''
        assert(A.start());local a=atlas(1);local proxy=object(level.path,level.address)
        proxy.OwningWorld=object(world.path,world.address);a.level=proxy;fireAnomaly(a)
        assert(#calls==3 and A.status().anomalyReturns==1)
    ''',
    'terrain change during streaming getter cancels before writes': r'''
        assert(A.start());local a=atlas(1)
        boundary=function(kind)if kind=='streaming'then gs.CurrentTerrainData=object('/nextTerrain',77)end end
        reject(a)
    ''',
    'world departure during streaming getter cancels before writes': r'''
        assert(A.start());local a=atlas(1)
        boundary=function(kind)if kind=='streaming'then world=object('/nextWorld',77)end end
        reject(a)
    ''',
    'stop during streaming getter cancels before writes': r'''
        assert(A.start());local a=atlas(1)
        boundary=function(kind)if kind=='streaming'then A.stop()end end
        reject(a);assert(not A.status().active)
    ''',
    'admission revoked during streaming getter cancels before writes': r'''
        assert(A.start());local a=atlas(1)
        boundary=function(kind)if kind=='streaming'then allowed=false end end
        reject(a)
    ''',
    'driver replaced during streaming getter cancels before writes': r'''
        assert(A.start());local a=atlas(1)
        boundary=function(kind)if kind=='streaming'then world.NetDriver=object('/newDriver',77)end end
        reject(a)
    ''',
    'native component world remains independently required after actor level admission': r'''
        assert(A.start());local a=atlas(1);a.Inner.world=assetWorld;fireAnomaly(a)
        assert(#calls==0 and A.status().errors==1 and A.status().anomalyReturns==0)
    ''',
    'guest and destroyed actor remain untouched despite valid selected level': r'''
        assert(A.start());local a=atlas(1);a.authority=false;reject(a)
        a.authority=true;a.ending=true;reject(a)
    ''',
    'real native state change after reentry remains event-driven and registers once': r'''
        assert(A.start());local a=atlas(1);fireAnomaly(a);assert(A.stop());assert(A.start())
        a.Enabled=false;fireAnomaly(a);assert(#calls==6 and registerCount==7)
        assert(A.status().anomalyReturns==1)
    ''',
}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_terrain_presentation.lua')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    source = args.source.read_text(encoding='utf-8')
    results = []
    for name, body in CASES.items():
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SETUP)
        lua.globals().M = lua.execute(source)
        lua.execute('A=M.new(D)')
        try:
            lua.execute(body)
            results.append({'name': name, 'passed': True})
        except Exception as exc:
            results.append({'name': name, 'passed': False, 'error': str(exc)})
    result = {'source': str(args.source.resolve()), 'source_sha256': hashlib.sha256(args.source.read_bytes()).hexdigest(),
              'fixture_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'base_fixture_sha256': hashlib.sha256(BASE_FIXTURE.read_bytes()).hexdigest(),
              'passed': sum(r['passed'] for r in results), 'total': len(results), 'cases': results,
              'limit': 'Native-call doubles, not live gameplay or rendered pop acceptance.'}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['passed'] == result['total'] else 1)
