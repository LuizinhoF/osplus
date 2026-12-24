"""Check authored following pairs against independently decoded shipping defaults.

Executable saved-graph controls live in TestPracticeEffectsRoster (Unreal).
This check proves the literal authoring input matches the extracted game data.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CPP = ROOT / 'ue-assets/debug-schema/OSPlusDebugSchema/Source/OSPlusDebugAuthoring/Private/OSPlusPracticeEffectsAuthoring.cpp'
ACTORS = {'Proj_HomingMissile', 'Proj_BigBlast', 'Proj_Blast', 'Proj_BigRocket', 'Proj_Thunderstruck'}

def run(evidence):
    records = json.loads(evidence.read_text(encoding='utf-8'))
    expected = {}
    for actor in sorted(ACTORS):
        data = records[actor]
        ids = [p for p in data['properties'] if p['name'].casefold() == 'niagaraid']
        assert len(ids) == 1 and ids[0]['type'] == 'NameProperty', actor
        path = data['source'].replace('\\', '/')
        assert path.startswith('decoded/Prometheus/') and path.endswith(f'/{actor}.json'), path
        class_path = '/Game/' + path[len('decoded/'): -len('.json')] + f'.{actor}_C'
        assert class_path not in expected, class_path
        expected[class_path] = ids[0]['value']
    primary_evidence = evidence.with_name('vyce-primary-id.json')
    primary = json.loads(primary_evidence.read_text(encoding='utf-8'))
    assert primary['actor'] == 'Proj_RockOniChainLightning_C' and primary['field'] == 'NiagaraId'
    assert primary['serializedIndex'] == 5 and primary['parentIndex'] == 3 and primary['offset'] == 16
    expected['/Game/Prometheus/Characters/RockOni/Abilities/Primary/Proj_RockOniChainLightning.Proj_RockOniChainLightning_C'] = primary['id']
    source = CPP.read_text(encoding='utf-8')
    block = re.search(r'constexpr FFollowingPair RosterFollowingPairs\[\] = \{(.*?)\n\};', source, re.S)
    assert block, 'Missing roster whitelist'
    pairs = re.findall(r'\{TEXT\("([^"]+)"\), TEXT\("([^"]+)"\)\}', block[1])
    # This evidence file owns the initial six projectile defaults. Later
    # specialized/inherited families have separate shipping source contracts;
    # adding one must not silently remove or alter these original pairs.
    authored = dict(pairs)
    assert len(expected) == 6 and len(authored) == len(pairs)
    observed = {path: authored.get(path) for path in expected}
    assert observed == expected, {'authored': observed, 'shipping': expected}
    assert list(expected.values()).count('BigRocketProj') == 2
    return {
        'pass': True, 'shipping_pairs_verified': 6, 'shared_id_exact_classes': 2,
        'pairs': expected,
        'evidence_sha256': hashlib.sha256(evidence.read_bytes()).hexdigest(),
        'primary_evidence_sha256': hashlib.sha256(primary_evidence.read_bytes()).hexdigest(),
        'source_sha256': hashlib.sha256(CPP.read_bytes()).hexdigest(),
        'scope': 'Original six projectile defaults; excludes later specialized and inherited families',
        'saved_graph_execution': 'Separate Unreal TestPracticeEffectsRoster: current full class/ID matrix',
    }

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--evidence', type=Path, default=ROOT / '.codex-work/ability-audit-20260914/following-cdo-prefixes.json')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = run(args.evidence)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
