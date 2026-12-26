"""Actual scalar asset catalog and generator checks; no game/editor required."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SPEC = importlib.util.spec_from_file_location('asset_catalog_generator', ROOT / 'tools/re/generate_practice_asset_catalog.py')
GENERATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GENERATOR)
SOURCE_PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/local_practice_asset_catalog.lua'
SOURCE = SOURCE_PATH.read_text(encoding='utf-8')
CHARACTER = '/Game/Prometheus/DataAssets/CharacterData/CD_DrumOni.CD_DrumOni'
SKIN = '/Game/Prometheus/DataAssets/SkinData/DrumOni/SD_DrumOni_Default.SD_DrumOni_Default'
SETUP = f'''
local function forbidden()error("Unexpected runtime side effect")end
StaticFindObject=forbidden;FindAllOf=forbidden;RegisterHook=forbidden;GetAsset=forbidden
io={{open=forbidden}};print=forbidden
CHARACTER={json.dumps(CHARACTER)};SKIN={json.dumps(SKIN)}
function arrayEqual(a,b)assert(#a==#b);for i=1,#a do assert(a[i]==b[i])end end
'''

CASES = {
    'Octavia and Juno leave outlines and shadows to the game while keeping bodies, parts and effects': '''
        for _,row in ipairs({
            {'EDMOni', 'EDMOni_Default_Speaker', 'BassDrop', 62},
            {'CleverSummoner', 'CleverSummoner_Blob_Default', 'FriendsCast', 56},
        }) do
            local id,part,effect,count=table.unpack(row)
            local data='/Game/Prometheus/DataAssets/'
            local char=data..'CharacterData/CD_'..id..'.CD_'..id
            local skin=data..'SkinData/'..id..'/SD_'..id..'_Default.Default__SD_'..id..'_Default_C'
            local paths,receipt=M.resolve(char,skin)
            local set={}
            for _,p in ipairs(paths) do set[p]=true end
            local function has(dir,name)
                return set['/Game/Prometheus/Characters/'..id..'/Default/'..dir..'/'..name..'.'..name]
            end
            local base='SK_'..id..'_Default'
            assert(not has('Meshes',base..'_Outline') and not has('Meshes',base..'_Shadow'), id)
            assert(has('Meshes',base) and has('Meshes','SK_'..part), id)
            assert(has('VFX','NS_VFX_'..id..'_'..effect), id)
            assert(#paths==count and receipt.pathCount==count, id)
        end
    ''',
    'Rune gameplay shadow is still required': '''
        local data='/Game/Prometheus/DataAssets/'
        local char=data..'CharacterData/CD_ManipulatingMastermind.CD_ManipulatingMastermind'
        local skin=data..'SkinData/ManipulatingMastermind/SD_ManipulatingMastermind_Default.SD_ManipulatingMastermind_Default'
        local paths=M.resolve(char,skin)
        for _,p in ipairs(paths) do
            if p:match('%.SK_ManipulatingMastermind_Default_VFXShadow$') then return end
        end
        error('VFX shadow missing')
    ''',
    'Mako first-use effects and primary assets are covered': '''
        local paths,r=M.resolve(CHARACTER,SKIN);local set={}
        for i,p in ipairs(paths)do assert(type(p)=='string');assert(not set[p]);set[p]=true
            if i>1 then assert(paths[i-1]<p)end
        end
        local base='/Game/Prometheus/Characters/DrumOni/Default/VFX/'
        for _,name in ipairs({'NS_VFX_DrumOni_DrumRoll','NS_VFX_DrumOni_DrumRoll_Buff_Teamhaste',
            'NS_VFX_DrumOni_DrumRoll_End','NS_VFX_DrumOni_DrumRollCast'})do
            assert(set[base..name..'.'..name])
        end
        assert(set[CHARACTER] and set[SKIN..'_C'] and not set[SKIN])
        assert(r.character=='CharacterData:CD_DrumOni' and r.skin=='SkinData:Default__SD_DrumOni_Default_C')
        assert(r.pathCount==#paths and #paths<=110 and r.excludedPortraits==0)
    ''',
    'exact Blueprint class and CDO aliases give the same paths': '''
        local original=M.resolve(CHARACTER,SKIN)
        arrayEqual(original,M.resolve(CHARACTER,SKIN..'_C'))
        local cdo=SKIN:gsub('%.SD_DrumOni_Default$','.Default__SD_DrumOni_Default_C')
        arrayEqual(original,M.resolve(CHARACTER,cdo))
    ''',
    'returned arrays and receipts cannot corrupt later resolutions': '''
        local paths,r=M.resolve(CHARACTER,SKIN);local first=paths[1]
        paths[1]='corrupted';paths[#paths+1]='extra';r.skin='other'
        local again,nextReceipt=M.resolve(CHARACTER,SKIN)
        assert(again[1]==first and nextReceipt.skin~='other')
    ''',
    'wrong family cannot be exchanged for a skin or character': '''
        assert(not pcall(M.resolve,SKIN,CHARACTER))
        assert(not pcall(M.resolve,SKIN,SKIN))
        assert(not pcall(M.resolve,CHARACTER,CHARACTER))
    ''',
    'unknown assets cannot be guessed or loaded': '''
        assert(not pcall(M.resolve,CHARACTER,SKIN..'Missing'))
        assert(not pcall(M.resolve,CHARACTER..'Missing',SKIN))
        assert(not pcall(M.resolve,CHARACTER,SKIN..'_C_123'))
    ''',
    'malformed paths and wrappers are rejected': '''
        for _,bad in ipairs({'','/Other/A.A','/Game/A/../B.B',SKIN..':Subobject',
            "Class "..SKIN,SKIN..'\\n',string.rep('x',513),{},12,false})do
            assert(not pcall(M.resolve,CHARACTER,bad))
            assert(not pcall(M.resolve,bad,SKIN))
        end
        assert(not pcall(M.resolve,nil,SKIN))
    ''',
    'metadata is pinned to the inspected executable and registry': '''
        assert(M.gameExeSha256=='2100f77fd72283b4ae436e7824998df334d571e895314c24a0e0ccb8661b3e1c')
        assert(M.assetRegistrySha256=='e8bcfa3c9f5b2cf7fbc1c6944b43c7579dacd2d27f6c706621bff9c58131b848')
        assert(M.recordCount==114 and M.excludedPortraitCount==23)
    ''',
    'Rune retains real assets and excludes only its removed Versus portrait': '''
        local character='/Game/Prometheus/DataAssets/CharacterData/CD_ManipulatingMastermind.CD_ManipulatingMastermind'
        local skin='/Game/Prometheus/DataAssets/SkinData/ManipulatingMastermind/SD_ManipulatingMastermind_StreetArtist.SD_ManipulatingMastermind_StreetArtist'
        local paths,r=M.resolve(character,skin);local vfx=0
        local removed='/Game/Prometheus/UI/Art/Characters/Versus/T_UI_Portrait_Versus_ManipulatingMastermind_Base.T_UI_Portrait_Versus_ManipulatingMastermind_Base'
        for _,p in ipairs(paths)do assert(p~=removed);if p:find('/VFX/',1,true)then vfx=vfx+1 end end
        assert(r.excludedPortraits==1 and vfx>0)
    ''',
}


def runtime():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(SETUP)
    lua.globals().M = lua.execute(SOURCE)
    return lua


def generator_case():
    # Complete minimal dump verifies the special bundle section, not a fake tag.
    missing_portrait = '/Game/Prometheus/UI/Art/Characters/Versus/T_UI_Portrait_Versus_Test_Base.T_UI_Portrait_Versus_Test_Base'
    outline = '/Game/Prometheus/Characters/Test/Default/Meshes/SK_Test_Outline.SK_Test_Outline'
    assets = [CHARACTER, SKIN, SKIN + '_C', '/Engine/A.A', '/Game/Icon-1.Icon-1', outline]
    asset_section = '--- Begin CachedAssetsByObjectPath ---\n' + ''.join('\t' + path + '\n' for path in assets) + '--- End CachedAssetsByObjectPath ---\n'
    packages = {GENERATOR.package_path(path) for path in assets}
    text = asset_section + f'''--- Begin AssetTags ---
  {CHARACTER}
    PrimaryAssetType : CharacterData
    PrimaryAssetName : CD_DrumOni
  {SKIN}
    PrimaryAssetType : SkinData
    PrimaryAssetName : Default__SD_DrumOni_Default_C
    GeneratedClass : /Script/Engine.BlueprintGeneratedClass'{SKIN}_C'
--- End AssetTags : 2 entries ---
--- Begin AssetBundles ---
  Owner: {CHARACTER} BundleName: Client
    /Engine/A.A
  Owner: {CHARACTER} BundleName: UI
    /Game/Icon-1.Icon-1
  Owner: {CHARACTER} BundleName: Server
    /Game/ServerOnly.ServerOnly
  Owner: {SKIN} BundleName: Client
    /Engine/A.A
    {outline}
    {missing_portrait}
  Owner: {SKIN} BundleName: UI
    /Game/Icon-1.Icon-1
    {missing_portrait}
--- End AssetBundles : 2 entries ---
'''
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'Page_00000.txt'
        path.write_text(text, encoding='utf-16')
        records = GENERATOR.parse_dump(Path(directory), packages)
        assert len(records) == 2
        assert '/Game/ServerOnly.ServerOnly' not in records[CHARACTER]['paths']
        assert records[SKIN]['aliases'][2].endswith('.Default__SD_DrumOni_Default_C')
        assert records[SKIN]['excluded_portraits'] == [missing_portrait]
        assert missing_portrait not in records[SKIN]['paths']
        assert outline in records[SKIN]['paths']  # Client-only paths still require warmup.
        server = f'  Owner: {SKIN} BundleName: Server\n    {outline}\n'
        with_server = text.replace('--- End AssetBundles', server + '--- End AssetBundles')
        path.write_text(with_server, encoding='utf-8')
        shared = GENERATOR.parse_dump(Path(directory), packages)
        assert shared[SKIN]['native_skin_parts'] == [outline] and outline not in shared[SKIN]['paths']
        expected = GENERATOR.generate(records, 'a' * 64, 'b' * 64)
        assert GENERATOR.generate(dict(reversed(list(records.items()))), 'a' * 64, 'b' * 64) == expected
        path.write_text(text.replace('/Engine/A.A', '/Game/../Escape.Escape'), encoding='utf-8')
        try:
            GENERATOR.parse_dump(Path(directory), packages)
        except AssertionError:
            pass
        else:
            raise AssertionError('Unsafe native metadata was not rejected')
        for label, altered, altered_packages in (
            ('native outline missing from pak', with_server, packages - {GENERATOR.package_path(outline)}),
            ('native outline missing from registry', with_server.replace('\t' + outline + '\n', ''), packages),
            ('missing effect', text.replace(missing_portrait, '/Game/VFX/NS_Required.NS_Required'), packages),
            ('portrait has registry record', text.replace('--- Begin AssetTags ---', '\t' + missing_portrait + '\n--- Begin AssetTags ---').replace('--- End CachedAssetsByObjectPath ---\n', ''), packages),
            ('portrait has package', text, packages | {GENERATOR.package_path(missing_portrait)}),
            ('portrait is server gameplay dependency', text.replace(f'  Owner: {SKIN} BundleName: UI', f'  Owner: {SKIN} BundleName: Server\n    {missing_portrait}\n  Owner: {SKIN} BundleName: UI'), packages),
        ):
            path.write_text(altered, encoding='utf-8')
            try:
                GENERATOR.parse_dump(Path(directory), altered_packages)
            except AssertionError:
                pass
            else:
                raise AssertionError('Unproven omission accepted: ' + label)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dump', type=Path, help='Also verify every generated record against the original full registry dump')
    args = parser.parse_args()
    checks = []
    for name, code in CASES.items():
        try:
            runtime().execute(code)
            checks.append({'case': name, 'ok': True})
        except Exception as error:
            checks.append({'case': name, 'ok': False, 'error': str(error)})
    name = 'generator checks shared skin meshes, removed portraits and missing required assets'
    try:
        generator_case()
        checks.append({'case': name, 'ok': True})
    except Exception as error:
        checks.append({'case': name, 'ok': False, 'error': str(error)})
    if args.dump:
        lua = runtime()
        records = GENERATOR.parse_dump(args.dump)
        native, server, active, bundle = {}, {}, False, None
        for page in sorted(args.dump.glob('Page_*.txt')):
            for line in GENERATOR.read_page(page).splitlines():
                if line == '--- Begin AssetBundles ---':
                    active = True
                elif line.startswith('--- End AssetBundles'):
                    active = False
                elif active and line.startswith('  Owner: '):
                    owner, bundle = line[len('  Owner: '):].split(' BundleName: ')
                    native.setdefault(owner, set())
                elif active and bundle in ('Client', 'UI') and line.startswith('    '):
                    native[owner].add(line.strip())
                elif active and bundle == 'Server' and line.startswith('    '):
                    server.setdefault(owner, set()).add(line.strip())
        omissions = {p for record in records.values() for p in record['excluded_portraits']}
        assert len(omissions) == 23
        assert sum(bool(record['excluded_portraits']) for record in records.values()) == 61
        assert len({p for record in records.values() for p in record['native_skin_parts']}) == 146
        for owner, record in records.items():
            primary = record['aliases'][1] if record['kind'] == 'SkinData' else owner
            wanted = native[owner] | {primary}
            excluded = set(record['excluded_portraits'])
            parts = set(record['native_skin_parts'])
            if parts:
                assert record['kind'] == 'SkinData' and parts <= server[owner] & native[owner]
                assert all(p.lower().endswith(('_outline', '_outline_2', '_shadow', '_shadows')) for p in parts)
            assert excluded <= wanted and set(record['paths']) == wanted - excluded - parts
            assert all(GENERATOR.VERSUS_PORTRAIT.fullmatch(path) for path in excluded)
            for alias in record['aliases']:
                character, skin = (alias, SKIN) if record['kind'] == 'CharacterData' else (CHARACTER, alias)
                got, receipt = lua.globals().M.resolve(character, skin)
                expected = sorted(set(record['paths'] + records[SKIN if record['kind'] == 'CharacterData' else CHARACTER]['paths']))
                assert list(got.values()) == expected, alias
                assert receipt.pathCount == len(expected)
            checks.append({'case': 'warmup, native skin parts and proven portraits: ' + record['primary_id'], 'ok': True})
    report = {'passed': sum(c['ok'] for c in checks), 'total': len(checks),
              'sourceSha256': hashlib.sha256(SOURCE_PATH.read_bytes()).hexdigest(), 'checks': checks}
    print(json.dumps(report, indent=2))
    return 0 if report['passed'] == report['total'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
