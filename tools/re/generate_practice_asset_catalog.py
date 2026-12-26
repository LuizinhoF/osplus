"""Generate Practice's client asset lists from UE 5.1 DumpAssetRegistry -All.

Extract only OmegaStrikers/AssetRegistry.bin with the existing repak tool, then
run the source-built UnrealEditor-Cmd -run=DumpAssetRegistry -Path=<file>
-OutDir=<directory> -All -unattended -NullRHI. This does not load game assets.
The runtime cannot use GetTagValue("AssetBundleData"): FAssetData removes that
tag into its unreflected TaggedAssetBundles member when reading the registry.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "mod/OmegaStrikersExplorer/scripts/local_practice_asset_catalog.lua"
PATH = re.compile(r"^/(?:Game|Engine)/[A-Za-z0-9_/-]+\.[A-Za-z0-9_-]+$")
CHARACTER = "/Game/Prometheus/DataAssets/CharacterData/"
SKIN = "/Game/Prometheus/DataAssets/SkinData/"
PAK_INVENTORY = ROOT / "data/re/raw/pak-inventory/OmegaStrikers-Windows.list.txt"
VERSUS_PORTRAIT = re.compile(
    r"^/Game/Prometheus/UI/Art/Characters/Versus/(?:Skins/)?"
    r"(T_UI_Portrait_Versus_[A-Za-z0-9_]+)\.\1$")
# These dedicated visual slots are optional in the native skin manager. Keep
# body meshes, attachments and effects such as Rune's *_VFXShadow in warmup.
SKIN_VISUAL = re.compile(
    r"/Game/Prometheus/Characters/[^/]+/[^/]+/(?:Mesh|Meshes)/(?:[^/]+/)*"
    r"(S[KM]_\w+_(?:Outline(?:_2)?|[Ss]hadows?))\.\1")


def read_page(path):
    raw = path.read_bytes()
    return raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")


def package_path(path):
    package = path.split(".", 1)[0]
    if package.startswith("/Game/"):
        return "OmegaStrikers/Content/" + package[len("/Game/"):] + ".uasset"
    if package.startswith("/Engine/"):
        return "Engine/Content/" + package[len("/Engine/"):] + ".uasset"
    raise AssertionError("Unsupported package mount: " + path)


def registry_present(path, assets, tags):
    if path in assets:
        return True
    if path.endswith("_C"):
        base = path[:-2]
        return base in assets and tags.get(base, {}).get("GeneratedClass") == (
            "/Script/Engine.BlueprintGeneratedClass'" + path + "'")
    return False


def parse_dump(directory, pak_inventory=None):
    packages = set(read_page(PAK_INVENTORY).splitlines()) if pak_inventory is None else set(pak_inventory)
    bundles, tags, assets, active, owner, entry = {}, {}, set(), None, None, None
    for page in sorted(directory.glob("Page_*.txt")):
        for line in read_page(page).splitlines():
            if line.startswith("--- Begin "):
                active = line[len("--- Begin "):].split(" ---")[0]
            elif line.startswith("--- End "):
                active, owner, entry = None, None, None
            elif active == "CachedAssetsByObjectPath" and line.startswith("\t"):
                assets.add(line.strip())
            elif active == "AssetTags":
                match = re.fullmatch(r"  (\S+)", line)
                if match:
                    owner = match[1]
                    assert owner not in tags, owner
                    tags[owner] = {}
                elif line.startswith("    ") and " : " in line and owner:
                    name, value = line.strip().split(" : ", 1)
                    tags[owner][name] = value
            elif active == "AssetBundles":
                match = re.fullmatch(r"  Owner: (\S+) BundleName: (\S+)", line)
                if match:
                    owner, name = match.groups()
                    assert name not in bundles.setdefault(owner, {}), (owner, name)
                    entry = bundles[owner][name] = []
                elif line.startswith("    "):
                    assert entry is not None
                    path = line.strip()
                    assert PATH.fullmatch(path) and len(path) <= 512, path
                    entry.append(path)
    assert bundles and tags and assets and packages, "Use the complete registry dump and shipping pak inventory"
    records = {}
    for owner, groups in bundles.items():
        if owner.startswith(CHARACTER):
            kind = "CharacterData"
        elif owner.startswith(SKIN):
            kind = "SkinData"
        else:
            continue
        meta = tags.get(owner, {})
        if meta.get("PrimaryAssetType") != kind:
            continue
        assert PATH.fullmatch(owner) and {"Client", "UI"} <= groups.keys(), owner
        primary_id = kind + ":" + meta["PrimaryAssetName"]
        aliases = [owner]
        if kind == "SkinData":
            match = re.fullmatch(r"/Script/Engine.BlueprintGeneratedClass'([^']+)'", meta["GeneratedClass"])
            assert match and PATH.fullmatch(match[1]), owner
            primary_path = match[1]
            aliases += [primary_path, owner.rsplit(".", 1)[0] + "." + meta["PrimaryAssetName"]]
            assert aliases[2].endswith(".Default__" + primary_path.rsplit(".", 1)[1]), owner
        else:
            primary_path = owner
        paths, excluded, native_parts = [], [], []
        for path in sorted(set([primary_path] + groups["Client"] + groups["UI"])):
            has_record = registry_present(path, assets, tags)
            has_package = package_path(path) in packages
            if has_record and has_package:
                # The host already requests this skin's Server bundle. An extra
                # exact-object load would reject mods that replace an outline
                # or shadow package with a differently named export.
                if kind == "SkinData" and path in groups.get("Server", ()) and SKIN_VISUAL.fullmatch(path):
                    native_parts.append(path)
                else:
                    paths.append(path)
            else:
                # Some shipping skins retain removed Versus portrait references.
                # Only this UI texture category may be omitted, and only when
                # BOTH independent shipping sources prove it absent. All other
                # missing or ambiguous assets remain generation failures.
                assert (not has_record and not has_package and VERSUS_PORTRAIT.fullmatch(path)
                        and path in groups["UI"] and path not in groups.get("Server", [])), (
                    owner, path, "Unresolved required asset", has_record, has_package)
                excluded.append(path)
        assert 0 < len(paths) <= 512
        records[owner] = dict(kind=kind, primary_id=primary_id, aliases=aliases, paths=paths,
                              client_count=len(groups["Client"]), ui_count=len(groups["UI"]),
                              excluded_portraits=excluded, native_skin_parts=native_parts)
    assert records and len(records) <= 512
    return records


RESOLVER = '''
local function validPath(path)
    return type(path) == "string" and #path <= 512
        and (path:match("^/Game/[A-Za-z0-9_/%-]+%.[A-Za-z0-9_%-]+$")
            or path:match("^/Engine/[A-Za-z0-9_/%-]+%.[A-Za-z0-9_%-]+$")) ~= nil
end

-- Inputs are already admitted native asset paths. This module only selects
-- generated scalar metadata; ownership and async residency belong to warmup.
function M.resolve(characterPath, skinPath)
    assert(validPath(characterPath) and validPath(skinPath), "Invalid Practice asset path")
    local character, skin = records[aliases[characterPath]], records[aliases[skinPath]]
    assert(character and character.kind == "CharacterData", "Character absent from build-matched asset catalog")
    assert(skin and skin.kind == "SkinData", "Skin absent from build-matched asset catalog")
    local paths, seen = {}, {}
    for _, record in ipairs({character, skin}) do
        for _, path in ipairs(record.paths) do
            if not seen[path] then
                seen[path] = true
                paths[#paths + 1] = path
            end
        end
    end
    assert(#paths > 0 and #paths <= M.maxResolvedPaths, "Practice asset list exceeds catalog bound")
    table.sort(paths)
    return paths, {character=character.primaryId, skin=skin.primaryId,
        characterPaths=#character.paths, skinPaths=#skin.paths, pathCount=#paths,
        excludedPortraits=character.excludedPortraits+skin.excludedPortraits,
        gameExeSha256=M.gameExeSha256, assetRegistrySha256=M.assetRegistrySha256}
end

return M
'''


def generate(records, game_hash, registry_hash):
    quote = lambda value: json.dumps(value, ensure_ascii=True)
    lines = ["-- Generated by tools/re/generate_practice_asset_catalog.py; do not edit asset lists.",
             "-- Source: shipping UE 5.1 AssetRegistry Client/UI bundles, including primary assets.",
             "-- The native Server bundle handles shared skin outline and shadow meshes.",
             "-- Removed Versus portraits are omitted only when registry AND pak inventory lack them.",
             "-- Independent async references must not mutate PMAssetManager's native owner union.",
             "local M = {}", f"M.gameExeSha256 = {quote(game_hash)}",
             f"M.assetRegistrySha256 = {quote(registry_hash)}", "M.maxResolvedPaths = 128",
             f"M.excludedPortraitCount = {len({p for r in records.values() for p in r['excluded_portraits']})}",
             f"M.recordCount = {len(records)}", "local records = {"]
    aliases = {}
    for owner, record in sorted(records.items()):
        lines += [f"    [{quote(owner)}] = {{kind={quote(record['kind'])}, primaryId={quote(record['primary_id'])}, excludedPortraits={len(record['excluded_portraits'])}, paths={{"]
        lines += [f"        {quote(path)}," for path in record["paths"]]
        lines += ["    }},"]
        for alias in record["aliases"]:
            assert alias not in aliases, alias
            aliases[alias] = owner
    lines += ["}", "local aliases = {"]
    lines += [f"    [{quote(alias)}] = {quote(owner)}," for alias, owner in sorted(aliases.items())]
    lines += ["}", RESOLVER.strip(), ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dump", type=Path, required=True)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--game-exe", type=Path, required=True)
    parser.add_argument("--pak-inventory", type=Path, default=PAK_INVENTORY)
    parser.add_argument("--exclusions-output", type=Path)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    inventory = read_page(args.pak_inventory)
    records = parse_dump(args.dump, inventory.splitlines())
    game_hash = hashlib.sha256(args.game_exe.read_bytes()).hexdigest()
    registry_hash = hashlib.sha256(args.registry.read_bytes()).hexdigest()
    result = generate(records, game_hash, registry_hash)
    if args.check:
        assert args.output.read_text(encoding="utf-8") == result, "Generated catalog differs"
    else:
        args.output.write_text(result, encoding="utf-8", newline="\n")
    excluded = {}
    for owner, record in records.items():
        for path in record['excluded_portraits']:
            excluded.setdefault(path, []).append(owner)
    if args.exclusions_output:
        receipt = dict(gameExeSha256=game_hash, assetRegistrySha256=registry_hash,
                       pakInventorySha256=hashlib.sha256(args.pak_inventory.read_bytes()).hexdigest(),
                       excludedUniquePaths=len(excluded), affectedRecords=sum(bool(r['excluded_portraits']) for r in records.values()),
                       reason="Removed Versus UI portrait absent from both shipping asset registry and pak inventory",
                       exclusions=[dict(path=p, package=package_path(p), selectedBy=sorted(owners)) for p, owners in sorted(excluded.items())])
        args.exclusions_output.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(json.dumps({"records": len(records), "bytes": len(result.encode()),
                      "excludedPortraits": len(excluded),
                      "nativeSkinParts": len({p for r in records.values() for p in r["native_skin_parts"]}),
                      "gameExeSha256": game_hash, "assetRegistrySha256": registry_hash,
                      "catalogSha256": hashlib.sha256(result.encode()).hexdigest(),
                      "maxRecordPaths": max(len(r["paths"]) for r in records.values())}, indent=2))


if __name__ == "__main__":
    main()
