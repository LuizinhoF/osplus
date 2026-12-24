"""Generate scalar player-facing content metadata from decoded shipping assets.

No game access/network. Decoded files come from the existing audit_assets.py
pipeline. A separately reviewed, dated public map-rotation snapshot is included;
it is not inferred from packaged availability. Refresh that input for releases.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct

# GameMode_ClarionCorp.ReceiveBeginPlay removes its first available terrain
# before choosing gameplay. That exact terrain's streamed level contains only
# BP_ClarionCorp_TransitionDefault and no PlayerStart/gameplay markers. Keep the
# five actual Clarion projects; the staging scene is not a selectable arena.
STAGING_TERRAINS = {"GTD_ClarionCorpDefault": "native_transition_staging_only"}

# Two named leftovers contradict their authored effects: temporary haste maps
# to infinite PowerStat; stacking power is an unchanged child of Orb Dancer.
# Keep valid retired variants; neither an old icon nor absence from today's
# rotation is sufficient to exclude an awakening.
INCONSISTENT_TRAININGS = {"TD_LevelUpSpeedUp", "TD_EnhancedOrbsPower"}
LEGACY_PAIRS = {
    "TD_AvoidHittingGainSpeed": {"counterpart": "TD_AvoidKnockoutGainSpeed", "description": {
        "en": "Speed builds over time and resets when you use an ability.",
        "pt-BR": "A velocidade aumenta com o tempo e reinicia ao usar uma habilidade."}},
    "TD_IncreasedPowerWithMaxStagger": {"counterpart": "TD_ResistFirstHit", "description": {
        "en": "Gain knockback resistance and damage reduction while not staggered.",
        "pt-BR": "Ganhe resistência a empurrões e redução de dano enquanto não estiver atordoado."}},
    "TD_MaxStaggerIncrease": {"counterpart": "TD_SizeIncrease2", "description": {
        "en": "Power Orbs build max Stagger and eventually grant knockback resistance.",
        "pt-BR": "Orbes de poder aumentam o stagger máximo e, ao atingir o limite, concedem resistência a empurrões."}},
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def props(asset):
    return {p["Name"]: p for e in asset["Exports"] for p in e.get("Data", []) if isinstance(p, dict)}


def value(ps, key, default=None):
    return ps.get(key, {}).get("Value", default)


def ref(asset, index):
    assert index < 0
    imp = asset["Imports"][-index - 1]
    outer = asset["Imports"][-imp["OuterIndex"] - 1]["ObjectName"]
    assert outer.startswith("/Game/")
    return outer + "." + imp["ObjectName"]


def soft(ps, key):
    path = value(ps, key, {}).get("AssetPath", {})
    package, name = path.get("PackageName"), path.get("AssetName")
    return package + "." + name if package and package != "None" and name else None


def string_table(asset):
    exp = asset["Exports"][0]
    if "Table" in exp:
        return dict(exp["Table"]["Value"])
    # Pinned cooked StringTable: empty unversioned property stream and GUID flag,
    # followed by FTextKey namespace, TMap<FString,FString>, empty metadata map.
    blob = base64.b64decode(exp["Data"])
    assert blob[:6] == b"\x00\x01\x00\x00\x00\x00"
    pos = 6

    def string():
        nonlocal pos
        n = struct.unpack_from("<i", blob, pos)[0]
        pos += 4
        assert abs(n) <= 32768
        if n == 0:
            return ""
        size = abs(n) * (2 if n < 0 else 1)
        raw = blob[pos:pos + size]
        pos += size
        assert len(raw) == size and raw.endswith(b"\0\0" if n < 0 else b"\0")
        return raw[:-2].decode("utf-16-le") if n < 0 else raw[:-1].decode("utf-8")

    string()
    count = struct.unpack_from("<i", blob, pos)[0]
    pos += 4
    assert 0 < count < 10000
    rows = {string(): string() for _ in range(count)}
    assert len(rows) == count and blob[pos:] == b"\0\0\0\0"
    return rows


def text(ps, key, tables):
    item = ps.get(key, {})
    if item.get("HistoryType") == "StringTableEntry":
        table, name = item["TableId"], item["Value"]
        return {"name_table": table, "name_key": name,
                "name": tables[table.rsplit(".", 1)[1]].get(name, "")}
    return {"name": item.get("CultureInvariantString") or item.get("SourceString") or ""}


def lua(x):
    if x is None:
        return "nil"
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, str):
        return json.dumps(x, ensure_ascii=False)
    if isinstance(x, (int, float)):
        return str(x)
    if isinstance(x, list):
        return "{" + ",".join(lua(v) for v in x) + "}"
    return "{" + ",".join("[" + lua(k) + "]=" + lua(v) for k, v in sorted(x.items())) + "}"


def generate(decoded, maps, inventory, exe, rotation=None):
    sources = {}
    def read(path):
        sources[str(path).replace("\\", "/")] = hashlib.sha256(path.read_bytes()).hexdigest()
        return load(path)
    listing = inventory.read_text(encoding="utf-8-sig").splitlines()
    packages = {"/Game/" + p.removeprefix("OmegaStrikers/Content/").rsplit(".", 1)[0]
                for p in listing if p.startswith("OmegaStrikers/Content/") and p.endswith((".uasset", ".umap"))}
    def require_path(path):
        assert path and path.split(".", 1)[0] in packages, f"Missing shipping package: {path}"
        return path
    tables = {"ST_CharactersAbilitiesAndTrainings": string_table(read(decoded / "Localization/StringTables/ST_CharactersAbilitiesAndTrainings.json")),
              "ST_UserInterface": string_table(read(maps / "ST_UserInterface.json"))}
    assert len(tables) == 2
    setup = read(decoded / "Prometheus/DataAssets/SharedGameData/TrainingsSetup.json")
    sp = props(setup)
    roles = {}
    for key, role in (("ForwardRoleLoadoutSelectTrainings", "forward"), ("GoalieRoleLoadoutSelectTrainings", "goalie")):
        for p in value(sp, key, []):
            roles[ref(setup, p["Value"]).rsplit(".", 1)[1]] = role
    intermission = {ref(setup, p["Value"]).rsplit(".", 1)[1] for p in value(sp, "IntermissionTrainings", [])}
    training, excluded = [], []
    for path in sorted((decoded / "Prometheus/DataAssets/TrainingData").glob("TD_*.json")):
        asset = read(path); ps = props(asset); ident = path.stem
        if ident in INCONSISTENT_TRAININGS:
            proof_root = Path(__file__).resolve().parents[2] / ".codex-work/presentation-audit-20260919/inventory/decoded/Prometheus/Blueprints"
            if ident == "TD_EnhancedOrbsPower":
                cls = read(proof_root / "Trainings/Passive/TRN_EnhancedOrbsPower.json")
                parent = read(proof_root / "Trainings/Passive/TRN_EnhancedOrbsSpeed.json")
                generated = next(e for e in cls["Exports"] if "ClassExport" in e["$type"])
                functions = [e for e in cls["Exports"] if "FunctionExport" in e["$type"]]
                assert soft(ps, "TrainingClass").endswith("/TRN_EnhancedOrbsPower.TRN_EnhancedOrbsPower_C")
                assert ref(cls, generated["SuperIndex"]).endswith("/TRN_EnhancedOrbsSpeed.TRN_EnhancedOrbsSpeed_C")
                assert not props(cls) and [e["ObjectName"] for e in functions] == ["GetBuffTooltip"]
                assert [op["$type"].split(",")[0].rsplit(".", 1)[-1] for op in functions[0]["ScriptBytecode"]] == ["EX_Return", "EX_EndOfScript"]
                assert ref(parent, value(props(parent), "TemporarySpeedBoostEffectSelf")).endswith("/GE_EnhancedOrbSpeed.GE_EnhancedOrbSpeed_C")
                excluded.append({"id": ident, "reason": "inconsistent_unfinished_training",
                                 "advertised": "Power Orbs grant stacking temporary Power.",
                                 "actual": "Empty child of TRN_EnhancedOrbsSpeed; inherits Orb Dancer speed effects and only returns an empty tooltip.",
                                 "evidence": ["TRN_EnhancedOrbsPower:SuperIndex,empty CDO,GetBuffTooltip", "TRN_EnhancedOrbsSpeed:TemporarySpeedBoostEffectSelf"]})
                continue
            cls = read(proof_root / "Trainings/LevelUp/TRN_LevelUpSpeedUp.json")
            cp = props(cls)
            effect = read(proof_root / "GameplayEffects/Trainings/GE_TakedownPowerUp.json")
            ep = props(effect)
            assert soft(ps, "TrainingClass").endswith("/TRN_LevelUpSpeedUp.TRN_LevelUpSpeedUp_C")
            assert value(cp, "SpeedUpAmount") == 150 and value(cp, "SpeedUpDuration") == 10
            assert ref(cls, value(cp, "SpeedUpEffect")).endswith("/GE_TakedownPowerUp.GE_TakedownPowerUp_C")
            assert value(ep, "DurationPolicy") == "Infinite"
            modifier = {p["Name"]: p for p in value(ep, "Modifiers")[0]["Value"]}
            attribute = {p["Name"]: p for p in value(modifier, "Attribute")}
            assert value(attribute, "AttributeName") == "PowerStat" and value(modifier, "ModifierOp") == "Additive"
            excluded.append({"id": ident, "reason": "inconsistent_unfinished_training",
                             "advertised": "Level Ups grant 150 HASTE for 10s.",
                             "actual": "TRN_LevelUpSpeedUp applies GE_TakedownPowerUp: infinite additive PowerStat; SpeedUpAmount=150.",
                             "evidence": ["TRN_LevelUpSpeedUp:SpeedUpEffect", "GE_TakedownPowerUp:DurationPolicy,Modifiers"]})
            continue
        row = dict(id=ident, kind=2, **text(ps, "InGameName", tables))
        cls = soft(ps, "TrainingClass")
        if not row["name"] or not cls:
            excluded.append({"id": ident, "reason": "no_authored_display_name" if cls else "no_training_class"})
            continue
        row.update(asset_path=require_path("/Game/Prometheus/DataAssets/TrainingData/" + ident + "." + ident),
                   class_path=require_path(cls), icon_path=require_path(soft(ps, "TrainingIcon")),
                   sort_position=value(ps, "SortPosition", 0),
                   packaged_role=roles.get(ident, "intermission" if ident in intermission else "unlisted"),
                   category="gear" if ident in roles else "awakening")
        if ident in LEGACY_PAIRS:
            pair = LEGACY_PAIRS[ident]
            row.update(legacy_counterpart=pair["counterpart"], legacy_suffix={"en": " (Legacy)", "pt-BR": " (Legado)"},
                       variant_description=pair["description"])
        training.append(row)
    training_by_id = {row["id"]: row for row in training}
    for ident, pair in LEGACY_PAIRS.items():
        assert training_by_id[ident]["name"] == training_by_id[pair["counterpart"]]["name"], "Legacy pair no longer shares its shipped name"
    terrains = {p.stem: read(p) for p in sorted(maps.glob("GTD_*.json"))}
    arena, map_excluded = [], []
    # Native playable formats establish which map/terrain pairs have authored
    # gameplay wrappers; they are NOT a claim about current matchmaking weights.
    format_for = {"CoreStrike": (2, "GFD_Normal"), "CoreStrikeVariant5": (8, "GFD_RGM")}
    used = set()
    for path in sorted(maps.glob("GMD_*.json")):
        asset = read(path); ps = props(asset)
        for key, data in value(ps, "PerFormatAvailableTerrains", []):
            fmt = key["Value"].split("::")[-1]
            if fmt not in format_for:
                continue
            fmt_number, fmt_id = format_for[fmt]
            for item in data["Value"][0]["Value"]:
                terrain_path = ref(asset, item["Value"]); ident = terrain_path.rsplit(".", 1)[1]
                tp = props(terrains[ident]); used.add(ident)
                if ident in STAGING_TERRAINS:
                    if not any(r["id"] == ident for r in map_excluded):
                        map_excluded.append({"id": ident, "reason": STAGING_TERRAINS[ident],
                                             "native_filter": "GameMode_ClarionCorp.ReceiveBeginPlay:Array_Remove(0)",
                                             "streamed_level": "MapClarionCorpDefault"})
                    continue
                row = dict(id=ident, kind=4, **text(tp, "Name", tables))
                assert row["name"] and value(tp, "StreamingId")
                level = value(ps, "PersistentLevelName")
                matches = [p for p in packages if p.endswith("/" + level)]
                assert len(matches) == 1, (level, matches)
                row.update(asset_path=require_path(terrain_path), map_id=path.stem,
                           map_path=require_path("/Game/Prometheus/DataAssets/GameMapData/" + path.stem + "." + path.stem),
                           persistent_level=level, persistent_path=matches[0], streaming_id=value(tp, "StreamingId"),
                           audio_level=value(ps, "AudioLevelName"), format_type=fmt_number, format_name=fmt,
                           format_path=require_path("/Game/Prometheus/DataAssets/GameFormatData/" + fmt_id + "." + fmt_id),
                           category="variant" if path.stem in ("GMD_ClarionCorp", "GMD_RGM") else "arena",
                           native_customs=value(tp, "bIsAllowedInCustomGames"),
                           icon_path=soft(tp, "Image") or soft(ps, "Image"), sort_position=len(arena) + 1)
                row["team_layers"] = {x[0]["Value"]: x[1]["Value"] for x in value(ps, "PerTeamLayerStreamingId", [])}
                row["format_layers"] = {x[0]["Value"]: x[1]["Value"] for x in value(ps, "PerFormatLayerStreamingId", [])}
                row["native_mode_overrides"] = {ref(asset, x[0]["Value"]): soft({"mode": x[1]}, "mode")
                                                for x in value(ps, "PerFormatGameModeClassOverride", []) if soft({"mode": x[1]}, "mode")}
                arena.append(row)
    for ident in sorted(set(terrains) - used):
        map_excluded.append({"id": ident, "reason": "not_bound_to_playable_format"})
    rotation = read(rotation or Path(__file__).resolve().parents[2] / "data/game-content/map-rotation.json")
    assert rotation["source"] == "official_stats_snapshot"
    assert rotation["source_url"] == "https://stats.omegastrikers.gg/map_rotation"
    assert len(rotation["verified_at"]) == 20 and rotation["verified_at"].endswith("Z")
    active_ids = rotation["ids"]
    assert 0 < len(active_ids) <= len(arena) and len(set(active_ids)) == len(active_ids)
    assert set(active_ids) <= {row["id"] for row in arena}, "Rotation contains an unavailable/staging terrain"
    result = {"schema": 1, "gameExeSha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
              "inventorySha256": hashlib.sha256(inventory.read_bytes()).hexdigest(),
              "mapRotation": rotation, "trainings": training, "maps": arena}
    receipt = {"sources_sha256": sources, "excluded_trainings": excluded, "excluded_terrains": map_excluded,
               "legacy_name_pairs": LEGACY_PAIRS,
               "training_count": len(training), "map_count": len(arena), "metadata": {k: v for k, v in result.items() if k not in ("trainings", "maps")}}
    return result, receipt


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for option in ("decoded", "maps", "inventory", "exe", "out", "receipt"):
        ap.add_argument("--" + option, type=Path, required=True)
    ap.add_argument("--map-rotation", type=Path)
    args = ap.parse_args()
    data, receipt = generate(args.decoded, args.maps, args.inventory, args.exe, args.map_rotation)
    lines = ["-- Generated by tools/re/generate_game_content_catalog.py; do not hand edit.", "return {"]
    for key in ("schema", "gameExeSha256", "inventorySha256", "mapRotation"):
        lines.append("    " + key + "=" + lua(data[key]) + ",")
    for key in ("trainings", "maps"):
        lines.append("    " + key + "={")
        lines.extend("        " + lua(row) + "," for row in data[key])
        lines.append("    },")
    lines.append("}")
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    receipt["output_sha256"] = hashlib.sha256(args.out.read_bytes()).hexdigest()
    args.receipt.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(json.dumps({k: receipt[k] for k in ("training_count", "map_count", "output_sha256")}))
