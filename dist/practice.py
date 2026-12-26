#!/usr/bin/env python3
"""Transactional Linux/Proton installer for the public Free Practice package."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

MOD = "OSPlusPartyPractice"
GAME = "2100f77fd72283b4ae436e7824998df334d571e895314c24a0e0ccb8661b3e1c"
STEAM = "4df999c0c8cb12589f0864d52be5d4c775577aeb27fee28b49b188f9ba083eea"
STEAM_PATH = "Engine/Binaries/ThirdParty/Steamworks/Steamv153/Win64/steam_api64.dll"
UE4SS = "df9e6e9a2280972b1c28ce590700feacc752b447204f8baadeb95f5776957055"
# Pin the exact schema-20 paths separately from the changing payload bytes.
PRACTICE_PATHS = "99508ac9a14abf6858ef546ef28b070034f21a0474e211a05efd4fcb316bb4cd"
BASE_PATHS = "2afe3df6a34472c724c187f3784c1b49c91f4509d87e79d039c678af94cfebf1"
RUNTIME_PATHS = "24ff8226c1cf8664e3c4b9771e052990538a296ee7bce5ada3ecb1cd077457b3"
BASE_041 = "87c63431d0d57463f4414f620041c5f2b2baff3bbef61b7b2a71e0205a1368f4"
CONFIG = "sidecar/config.json"
LAUNCHER = "sidecar/OSPlusLaunch.dll"
BP_LOADER = "Mods/BPModLoaderMod/Scripts/main.lua"
RUNTIME_SUPPORT = ("dwmapi.dll", BP_LOADER, "Mods/shared/UEHelpers/UEHelpers.lua")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def fingerprint(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def child(root, name):
    """Treat differently cased paths as aliases under Proton."""
    path = root
    for part in name.split("/"):
        require(part not in ("", ".", "..") and "\\" not in part, f"Invalid path: {name}")
        if path.is_dir():
            matches = [f.name for f in path.iterdir() if f.name.casefold() == part.casefold()]
            require(not matches or matches == [part], f"Ambiguous capitalization: {path / part}")
        path /= part
        require(not path.is_symlink(), f"Refusing symlink: {path}")
    return path


def checksum(path):
    require(not path.is_symlink(), f"Refusing symlink: {path}")
    if not path.exists():
        return None
    require(path.is_file() and path.stat().st_nlink == 1, f"Expected ordinary file: {path}")
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def closed():
    proc = Path("/proc")
    require((proc / "self/cmdline").is_file(), "Cannot check running processes.")
    pattern = re.compile(rb'(?:^|[/\x00"\s])(?:omegastrikers(?:-win64-shipping)?|osplus|'
                         rb'party_practice_transport|omegastrikerschat)\.exe(?=$|[\x00"\s])', re.I)
    for path in proc.glob("[0-9]*/cmdline"):
        try:
            args = path.read_bytes()
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        require(not pattern.search(args.replace(b"\\", b"/")), "Close Omega Strikers and wait for its helpers to exit.")


def read_package(root):
    info = json.loads(child(root, "version.json").read_bytes())
    version = info["version"]
    require(info["name"] == "OSPlus" and re.fullmatch(r"\d+\.\d+\.\d+", version)
            and tuple(map(int, version.split("."))) >= (0, 5, 2), "Invalid OSPlus version.")
    meta = json.loads(child(root, "practice/bundle-manifest.json").read_bytes())
    require(meta["schema"] == 20 and meta["bundle"] == MOD and
            meta["ue4ssSha256"].lower() == UE4SS and meta["gameExeSha256"].lower() == GAME,
            "Unsupported Free Practice package.")
    require(fingerprint(sorted(f["path"] for f in meta["files"])) == PRACTICE_PATHS,
            "Unexpected Free Practice payload list.")
    sums = {}
    for line in child(root, "practice/SHA256SUMS").read_text(encoding="utf-8-sig").splitlines():
        match = re.fullmatch(r"([a-fA-F0-9]{64}) [ *](.+)", line)
        require(match and match[2] not in sums, "Malformed or duplicate Free Practice checksum.")
        sums[match[2]] = match[1].lower()
    require(len(sums) == len(meta["files"]), "Incomplete Free Practice checksums.")
    for row in meta["files"]:
        key = row["path"]
        name = ("mod/" + key[len("shared/OSPlus/"):].replace("Scripts/", "scripts/")
                if key.startswith("shared/") else "practice/" + key)
        require(sums.get(name) == row["sha256"].lower() == checksum(child(root, name)),
                f"Missing or damaged package file: {name}")
    base = child(root, "mod")
    names = sorted(f.relative_to(base).as_posix() for f in base.rglob("*") if f.is_file())
    names.remove(CONFIG)
    # BASE_PATHS covers the original, pre-launcher inventory.
    require(LAUNCHER in names and fingerprint([k for k in names if k != LAUNCHER]) == BASE_PATHS
            and checksum(child(base, CONFIG)), "Incomplete OSPlus package.")
    dll = child(base, LAUNCHER)
    digest = checksum(dll)
    pin = child(root, "launch.sha256")
    require(digest and dll.stat().st_size and pin.is_file() and pin.stat().st_size in (65, 66)
            and re.fullmatch(digest.encode("ascii") + rb"\r?\n", pin.read_bytes()),
            "Missing or damaged OSPlus launcher. Extract the full archive again.")
    return version, {k: v for k, v in sums.items() if k.startswith("practice/")}, names, digest


def config_bytes(data, removing, managed, installing_loader=False):
    """Keep unrelated lines, BOM, line endings and loader order."""
    bom = b"\xef\xbb\xbf" if data.startswith(b"\xef\xbb\xbf") else b""
    eol = "\r\n" if b"\r\n" in data else "\n"
    lines = data.decode("utf-8-sig").splitlines(keepends=True)
    tracked = ["OSPlus", MOD, "OmegaStrikersExplorer", "BPModLoaderMod", "Keybinds"]
    entries = {}
    keep = []
    for line in lines:
        key, colon, val = line.strip().replace(" ", "").partition(":")
        name = next((n for n in tracked if key.casefold() == n.casefold()), None)
        if name:
            require(colon and key == name and val in ("0", "1") and name not in entries,
                    f"Ambiguous mods.txt entry: {line.strip()}")
            entries[name] = (len(keep), val)
            if name in ("OSPlus", MOD):
                continue
        keep.append(line)
    require(managed or MOD not in entries, "An unowned Free Practice mods.txt entry exists.")
    if not removing:
        require(entries.get("OmegaStrikersExplorer", (0, "0"))[1] != "1", "Disable OmegaStrikersExplorer first.")
        loader, active = entries.get("BPModLoaderMod", (-1, "0"))
        index = entries.get("Keybinds", (len(keep), ""))[0]
        insert_loader = installing_loader and "BPModLoaderMod" not in entries
        require(insert_loader or (active == "1" and loader < index),
                "Enable BPModLoaderMod before Keybinds in mods.txt.")
        # Keep the comments preceding Keybinds attached to its entry.
        while index > loader + 1 and (not keep[index - 1].strip() or keep[index - 1].lstrip().startswith(";")):
            index -= 1
        if index and not keep[index - 1].endswith(("\r", "\n")):
            keep[index - 1] += eol
        prefix = f"BPModLoaderMod : 1{eol}" if insert_loader else ""
        keep.insert(index, f"{prefix}OSPlus : 1{eol}{MOD} : 1{eol}")
    return bom + "".join(keep).encode()


def replace(path, previous, source, mode):
    """Check the old bytes at commit time and replace only complete files."""
    if source is None:
        require(checksum(path) == previous, f"Changed during removal: {path}")
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            if isinstance(source, bytes):
                f.write(source)
            else:
                with source.open("rb") as stream:
                    shutil.copyfileobj(stream, f)
            os.fchmod(f.fileno(), mode)
            f.flush()
            os.fsync(f.fileno())
            require(checksum(path) == previous, f"Changed during installation: {path}")
            if previous is None:
                os.link(temp, path)
            else:
                temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def apply(plan):
    completed = []
    scratch = Path(tempfile.mkdtemp(prefix="osplus-restore-"))
    keep = False
    try:
        for i, (target, old, source, expected) in enumerate(plan):
            if old == expected:
                continue
            backup = None
            mode = 0o755 if target.suffix == ".exe" else 0o644
            if old is not None:
                backup = scratch / str(i)
                shutil.copyfile(target, backup)
                require(checksum(backup) == old, f"Changed before backup: {target}")
                mode = target.stat().st_mode & 0o777
            replace(target, old, source, mode)
            completed.append((target, backup, expected, mode))
            require(checksum(target) == expected, f"Verification failed: {target}")
    except (Exception, KeyboardInterrupt):
        for target, backup, expected, mode in reversed(completed):
            try:
                replace(target, expected, backup, mode)
            except (OSError, ValueError):
                keep = True
        if keep:
            (scratch / "targets.json").write_bytes(encoded({backup.name: str(target)
                for target, backup, _, _ in completed if backup is not None}))
            raise ValueError(f"Recovery needed. Backups retained at {scratch}")
        raise
    finally:
        if not keep:
            shutil.rmtree(scratch)


def back_up_legacy(game, files):
    """Preserve only known installation targets before the normal transaction."""
    parent = child(game, "OSPlus-backups")
    parent.mkdir(mode=0o700, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix="legacy-", dir=parent))
    try:
        for path, expected in files.items():
            relative = path.relative_to(game).as_posix()
            source = child(game, relative)
            target = child(backup, relative)
            replace(target, None, source, source.stat().st_mode & 0o777)
            require(checksum(target) == expected, f"Backup verification failed: {path}")
    except (Exception, KeyboardInterrupt):
        shutil.rmtree(backup, ignore_errors=True)
        raise
    print(f"[OK] Verified backup saved to {backup}", flush=True)


def run(game, root, action, remove_runtime=False):
    removing = action == "uninstall"
    require(removing or not remove_runtime, "Runtime removal is only available during uninstall.")
    _, practice, names, launcher_digest = read_package(root)
    win = child(game, "OmegaStrikers/Binaries/Win64")
    mods = child(win, "Mods")
    base = child(mods, "OSPlus")
    party = child(mods, MOD)
    paks = child(game, "OmegaStrikers/Content/Paks/LogicMods")
    txt = child(mods, "mods.txt")
    marker = child(base, "version.json")
    receipt = child(party, ".osplus-public.json")
    base_receipt = child(base, ".osplus-public.json")
    require(not child(win, "ue4ss/UE4SS.dll").exists(), "This release requires a flat UE4SS installation.")
    private = child(party, ".restore")
    restored = child(party, ".restore/install-receipt.json")
    require(not child(party, ".restore-linux.json").exists() and
            (not private.exists() or (restored.is_file() and json.loads(restored.read_bytes()).get("state") == "restored")),
            "Uninstall the private Free Practice build with its own installer first.")
    original = {p: checksum(p) for p in (receipt, base_receipt, marker, txt)}
    managed = original[receipt] is not None
    require(managed == (original[base_receipt] is not None), "Incomplete public OSPlus receipts.")
    prior = {}
    if managed:
        record = json.loads(receipt.read_bytes())
        prior = record["files"]
        require(record["schema"] == 1 and prior.keys() == practice.keys()
                and all(isinstance(v, str) and re.fullmatch("[a-f0-9]{64}", v) for v in prior.values()),
                "Unexpected public Practice receipt.")
    elif party.exists():
        require(party.is_dir() and not any((x.is_file() or x.is_symlink()) and private not in x.parents for x in party.rglob("*")),
                "Unknown Practice installation. Restore it before installing OSPlus.")
    require(not removing or managed, "Missing public Practice receipt. No files removed.")
    require(not child(party, "enabled.txt").exists(), "Remove the manually created Practice enable marker first.")

    plan = []

    def change(target, source, expected=None):
        if source is not None and expected is None:
            expected = hashlib.sha256(source).hexdigest() if isinstance(source, bytes) else checksum(source)
            require(expected, f"Missing source: {source}")
        plan.append((target, original.get(target), source, expected))

    runtime = child(win, "UE4SS.dll")
    runtime_src = child(root, "ue4ss-files")
    fresh = not runtime.exists()
    installing_loader = False
    if not removing:
        # The catalog records the tested game build. The native Practice
        # helper separately requires the exact Steam library it loads.
        exe = child(win, "OmegaStrikers-Win64-Shipping.exe")
        installed_game = checksum(exe)
        require(installed_game and exe.stat().st_size, f"Missing, empty or inaccessible game executable: {exe}")
        steam = child(game, STEAM_PATH)
        installed_steam = checksum(steam)
        require(installed_steam, f"Missing or inaccessible Steam library: {steam}")
        require(installed_steam == STEAM,
                f"Free Practice requires a different steam_api64.dll. Check for an OSPlus update. File: {steam}")
        if installed_game != GAME:
            print("[WARNING] This Omega Strikers build has not been tested with OSPlus. Continuing.", file=sys.stderr)
        if not fresh:
            require(checksum(runtime) == UE4SS, f"Unsupported or missing binary: {runtime}")
        loader = child(runtime_src, "UE4SS.dll")
        require(checksum(loader) == UE4SS, f"Unsupported or missing binary: {loader}")
        require(not child(mods, "OmegaStrikersExplorer/enabled.txt").exists(), "Disable OmegaStrikersExplorer first.")

    if not removing or remove_runtime:
        files = sorted(p.relative_to(runtime_src).as_posix() for p in runtime_src.rglob("*") if p.is_file())
        require(fingerprint(files) == RUNTIME_PATHS, "Unexpected runtime package contents.")
        # Repair only missing dependencies when the user has their own mods.txt.
        # Restoring the bundled list requires the complete set of mods it enables.
        if not fresh and original[txt] is not None and not removing:
            files = RUNTIME_SUPPORT
        for rel in files:
            if rel == "Mods/mods.txt":
                continue
            target, src = child(win, rel), child(runtime_src, rel)
            original[target] = checksum(target)
            if remove_runtime:
                if original[target] == checksum(src):
                    change(target, None)
                elif original[target] is not None:
                    print(f"[OK] Preserved modified runtime file: {target}")
            elif original[target] is None:
                if rel in RUNTIME_SUPPORT:
                    require(src.is_file() and src.stat().st_size, f"Missing required runtime file: {rel}")
                change(target, src)
                if rel == BP_LOADER:
                    installing_loader = True
            elif fresh and rel.endswith(".dll"):
                require(original[target] == checksum(src), f"Unrecognized runtime binary: {target}")
            # Never overwrite retained settings, loader priorities or a third-party
            # proxy belonging to an existing supported UE4SS installation.

    listing = child(runtime_src, "Mods/mods.txt") if not removing and original[txt] is None else txt
    require(checksum(listing), "Missing mods.txt.")
    next_list = config_bytes(listing.read_bytes(), removing, managed, installing_loader)
    base_paths = {name: (child(paks, name) if name == "OSPlus.pak" else
                         child(base, name.replace("scripts/", "Scripts/"))) for name in names}
    existing = {name: checksum(path) for name, path in base_paths.items()}
    original.update({path: existing[name] for name, path in base_paths.items()})
    incoming = {name: launcher_digest if name == LAUNCHER else checksum(child(root, "mod/" + name))
                for name in names}
    installed = json.loads(marker.read_bytes()) if original[marker] else {}
    require(isinstance(installed, dict), "Invalid OSPlus version marker.")
    installed_version = installed.get("version")
    recovery = {}
    # Neither legacy installation format owned this DLL. Never adopt a pre-existing
    # binary, even when its hash happens to match the incoming distribution.
    if not managed or installed_version in ("0.5.0", "0.5.1"):
        require(existing.pop(LAUNCHER) is None, f"Unowned OSPlus launcher: {base_paths[LAUNCHER]}")
    if managed:
        record = json.loads(base_receipt.read_bytes())
        current = {"mod/" + k: v for k, v in existing.items()}
        current["version.json"] = original[marker]
        require(all(current.values()) and record["schema"] == 1 and record["files"] == current,
                "Missing or modified OSPlus files. Preserve your edits and restore the original build first.")
    elif any(existing.values()) or original[marker]:
        if original[marker]:
            require(installed.get("name") == "OSPlus" and isinstance(installed_version, str)
                    and re.fullmatch(r"0\.[0-9]+\.[0-9]+", installed_version)
                    and tuple(map(int, installed_version.split("."))) <= (0, 4, 1),
                    "Unrecognized version marker or missing OSPlus receipts. Restore the matching release first.")
        if installed_version != "0.4.1" or fingerprint(existing) != BASE_041:
            recovery = {p: original[p] for p in (*base_paths.values(), marker, txt) if original[p]}
    base_files = {"mod/" + k: v for k, v in incoming.items()}
    base_files["version.json"] = checksum(child(root, "version.json"))
    for name, target in base_paths.items():
        change(target, None if removing else child(root, "mod/" + name), None if removing else incoming[name])
    config = child(base, CONFIG)
    if not removing and not config.exists():
        change(config, child(root, "mod/" + CONFIG))
    for key, digest in practice.items():
        _, section, rel = key.split("/", 2)
        target = child(party if section == "mod" else paks, rel)
        original[target] = checksum(target)
        if original[target] != prior.get(key):
            # Only the verified manifest's Practice PAKs can be recovered. An
            # unowned copy needs consent even if its bytes already match.
            require(not removing and section == "pak" and rel.endswith(".pak"),
                    f"Unowned, missing or modified Practice file: {target}")
            if original[target] is not None:
                recovery[target] = original[target]
        change(target, None if removing else child(root, key), None if removing else digest)
    change(receipt, None if removing else encoded({"schema": 1, "files": practice}))
    change(base_receipt, None if removing else encoded({"schema": 1, "files": base_files}))
    change(txt, next_list)
    change(marker, None if removing else child(root, "version.json"), None if removing else base_files["version.json"])
    if recovery:
        if original[txt] and next_list != txt.read_bytes():
            recovery[txt] = original[txt]
        require(action == "install" and sys.stdin.isatty(),
                "Found existing OSPlus files. Run bash install.sh in a terminal to review and back them up.")
        closed()
        print("Setup will back up these files before taking ownership or replacing them:")
        for path in recovery:
            print(f"  {path.relative_to(game)}")
        try:
            answer = input("Back up to OSPlus-backups and install OSPlus? [y/N] ")
        except EOFError:
            answer = ""
        require(answer.strip().casefold() in ("y", "yes"), "Installation cancelled. No files changed.")
    if action == "check":
        return
    closed()
    # Protect against another updater or a local editor racing preflight.
    for target, previous, _, _ in plan:
        require(checksum(child(game, target.relative_to(game).as_posix())) == previous,
                f"Changed during preflight: {target}")
    if recovery:
        back_up_legacy(game, recovery)
        closed()
    if removing:
        plan.reverse()
    try:
        apply(plan)
    finally:
        # Only remove empty installer directories. Custom files and previous
        # private restore records belong to the player.
        for folder in (party / "Scripts", party / "native", party, base / "Scripts",
                       base / "data/emotes", base / "data/localization/screens",
                       base / "data/localization", base / "data", base / "sidecar", base):
            try:
                folder.rmdir()
            except OSError:
                pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "uninstall", "check"))
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--remove-runtime", action="store_true")
    args = parser.parse_args()
    game = args.game.expanduser().resolve(strict=True)
    require(child(game, "OmegaStrikers.exe").is_file(), "Omega Strikers executable missing.")
    fd = os.open(game, os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(game, Path(__file__).resolve().parent, args.action, args.remove_runtime)
    finally:
        os.close(fd)
    print(f"[OK] OSPlus and Free Practice {args.action} completed.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        sys.exit(f"OSPlus stopped: {exc}")
