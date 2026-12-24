#!/usr/bin/env python3
"""Linux/Proton companion for the unpacked private Practice bundle. No downloads."""
import argparse
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

MOD = "OSPlusPartyPractice"
DLL = "DF9E6E9A2280972B1C28CE590700FEACC752B447204F8BAADEB95F5776957055"
GAME = "2100F77FD72283B4AE436E7824998DF334D571E895314C24A0E0CCB8661B3E1C"
STEAM = "4DF999C0C8CB12589F0864D52BE5D4C775577AEB27FEE28B49B188F9BA083EEA"
STEAM_PATH = "Engine/Binaries/ThirdParty/Steamworks/Steamv153/Win64/steam_api64.dll"
# Reviewed file names and allowed OSPlus baseline digests, including
# chat/localization encoding variants. The bundle supplies individual payload hashes.
INVENTORY = "56B5BCB4F348BED92D443A3B55B7526A8CD54BA37043F6797F3F8E4A26FBB76A"
SHARING_INVENTORY = "195378943BB0A69C03E8D37A3A300A6CB7EBF70BEF7CDCF5B4C2E7F1AF3A2EA3"
SIDECAR = "shared/OSPlus/sidecar/OSPlus.exe"
ENTRY = MOD + " : 1"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest().upper()


def file_digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest().upper()


def child(root, name):
    """Reject symlinks and case aliases that Proton would see as the same file."""
    path = root
    for part in name.split("/"):
        require(part not in ("", ".", "..") and "\\" not in part, f"Invalid path: {name}")
        if path.is_dir():
            matches = [p.name for p in path.iterdir() if p.name.casefold() == part.casefold()]
            require(not matches or matches == [part], f"Ambiguous capitalization under {path}: {part}")
        path = path / part
        require(not path.is_symlink(), f"Refusing symlink: {path}")
    return path


def image(path):
    if not path.exists():
        return None
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1,
            f"Expected an ordinary, unlinked file: {path}")
    return path.read_bytes()


def load_bundle(root):
    data = child(root, "bundle-manifest.json").read_bytes()
    manifest = json.loads(data)
    require(manifest["schema"] in (19, 20) and manifest["bundle"] == MOD and
            manifest["ue4ssSha256"] == DLL and manifest["gameExeSha256"] == GAME,
            "This installer needs the private schema 19 or 20 package.")
    records = manifest["files"]
    inventory = sorted([r["path"], sorted(set([r.get("baselineSha256")] +
                                              r.get("baselineVariants", [])))] for r in records)
    expected = SHARING_INVENTORY if manifest["schema"] == 20 else INVENTORY
    require(digest(json.dumps(inventory, separators=(",", ":")).encode()) == expected,
            "Unexpected files or shared baselines in the bundle.")
    payload = {}
    for record in records:
        key = record["path"]
        require(key != SIDECAR or "baselineVariants" not in record, "Unexpected sidecar baseline variants.")
        value = image(child(root, key))
        require(value and digest(value) == record["sha256"], f"Missing or damaged bundle file: {key}")
        if manifest["schema"] == 19 and key == "mod/Scripts/practice_preset_ui.lua":
            require(not re.search(rb"""\brequire\s*\(?\s*["']practice_setup_share["']""", value),
                    "This saved setup UI requires the schema 20 package.")
        payload[key] = value
    return digest(data), payload, dict(inventory)


def is_game(cmdline, include_sidecar=False):
    # Wine can pack a quoted executable and its arguments into one argv entry.
    names = rb'omegastrikers(?:-win64-shipping)?|party_practice_transport'
    if include_sidecar:
        names += rb'|osplus'
    return re.search(rb'(?:^|[/\x00"\s])(?:' + names + rb')\.exe(?=$|[\x00"\s])',
                     cmdline.replace(b"\\", b"/"), re.I)


def closed(include_sidecar=False):
    proc = Path("/proc")
    require((proc / "self/cmdline").is_file(), "Cannot check Linux processes.")
    for path in proc.glob("[0-9]*/cmdline"):
        try:
            args = path.read_bytes()
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        if is_game(args, include_sidecar):
            raise ValueError("Close Omega Strikers and wait for its helpers to exit before continuing.")


def entries(data, name):
    values = []
    for line in data.decode("utf-8-sig").splitlines():
        # Match the UE4SS space removal used by the Windows installer, so
        # even an unusually spaced entry cannot enable the same mod twice.
        key, sep, value = line.replace(" ", "").partition(":")
        if sep and ";" not in line and key.strip().casefold() == name.casefold():
            require(key == name and value in ("0", "1"), f"Unrecognized mods.txt entry: {line}")
            values.append(value)
    require(len(values) <= 1, f"Duplicate {name} in mods.txt.")
    return values


def enable(data):
    require(not entries(data, MOD), f"Another {MOD} entry already exists.")
    eol = b"\r\n" if b"\r\n" in data or b"\n" not in data else b"\n"
    return data + (eol if data and not data.endswith(b"\n") else b"") + ENTRY.encode() + eol


def write(path, old, new, mode=0o644):
    """Never truncate in place. Compare again just before committing a change."""
    require(image(path) == old, f"File was changed during the operation: {path}")
    if new is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            os.fchmod(stream.fileno(), mode)
            stream.write(new)
            stream.flush()
            os.fsync(stream.fileno())
            require(image(path) == old, f"File changed before commit: {path}")
            if old is None:
                os.link(tmp, path)  # atomically fail if an unowned target appeared
            else:
                tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def transact(changes):
    done = []
    try:
        for path, old, new, mode in changes:
            if old == new:
                continue
            write(path, old, new, mode)
            done.append((path, old, new, mode))
            require(image(path) == new, f"Verification failed: {path}")
    except (Exception, KeyboardInterrupt):
        for path, old, new, mode in reversed(done):
            write(path, new, old, mode)
        raise


def run(game, bundle, action):
    installing = action in ("check", "install")
    removing = action == "uninstall"
    if action in ("install", "uninstall"):
        closed()
    fingerprint, payload, baselines = load_bundle(bundle)
    win = child(game, "OmegaStrikers/Binaries/Win64")
    paks = child(game, "OmegaStrikers/Content/Paks/LogicMods")
    runtimes = [p for p in (win, child(win, "ue4ss")) if child(p, "UE4SS.dll").is_file()]
    require(len(runtimes) == 1, "Expected exactly one existing UE4SS installation.")
    runtime, = runtimes
    mods = child(runtime, "Mods")
    mod = child(mods, MOD)
    receipt = child(mod, ".restore-linux.json")
    txt = child(mods, "mods.txt")
    current = image(txt)
    require(current is not None, "Missing UE4SS mods.txt.")
    if not removing:
        require(child(win, "dwmapi.dll").is_file(), "Missing the OSPlus Proton proxy dwmapi.dll.")
        for path, expected in ((child(runtime, "UE4SS.dll"), DLL), (child(game, STEAM_PATH), STEAM),
                               (child(win, "OmegaStrikers-Win64-Shipping.exe"), GAME)):
            require(file_digest(path) == expected, f"Unsupported build: {path}")
        require(child(paks, "OSPlus.pak").is_file(), "Install base OSPlus before Free Practice.")
        for name in ("OSPlus", "BPModLoaderMod"):
            enabled = entries(current, name) == ["1"] or child(mods, name + "/enabled.txt").is_file()
            require(enabled and child(mods, name + "/Scripts/main.lua").is_file(),
                    f"Install and enable {name} first.")
        require("1" not in entries(current, "OmegaStrikersExplorer") and
                not child(mods, "OmegaStrikersExplorer/enabled.txt").exists(), "Disable OmegaStrikersExplorer first.")

    roots = {"mod": mod, "pak": paks, "shared": mods}
    paths = {}
    for key in payload:
        prefix, name = key.split("/", 1)
        paths[key] = child(roots[prefix], name)
    paths["mods.txt"] = txt  # enable last, disable first on uninstall
    journal = image(receipt)
    # Keep the 80 MB executable out of the base64 JSON journal. The installer
    # verifies the backup against the independently pinned inventory on restore.
    backup = child(mod, ".restore/baseline-sidecar.bin") if SIDECAR in paths else None
    backup_image = image(backup) if backup else None
    if installing:
        require(not mod.exists(), f"Existing {MOD} folder. Restore the previous version first.")
        originals = {key: image(path) for key, path in paths.items()}
        for key in payload:
            before = originals[key]
            if key.startswith("shared/"):
                require(before and digest(before) in baselines[key], f"Missing or modified OSPlus base: {key}")
            else:
                require(before is None, f"File already exists: {paths[key]}")
        record = {"bundle": fingerprint, "originals": {
            k: base64.b64encode(v).decode() for k, v in originals.items() if v is not None and k != SIDECAR}}
    else:
        require(journal, "Missing Linux restore receipt. No files changed.")
        checksum, raw = journal.split(b"\n", 1)
        require(digest(raw).encode() == checksum, "Damaged Linux receipt.")
        record = json.loads(raw)
        require(record["bundle"] == fingerprint, "Use the exact original extracted bundle.")
        originals = {k: None for k in paths}
        for key in ("mods.txt", *(k for k in payload if k.startswith("shared/"))):
            if key == SIDECAR:
                value = backup_image
                # A stopped transaction may have the verified original still
                # in place before backup creation or just after restoration.
                if value is None and removing and record["state"] == "changing":
                    value = image(paths[key])
                require(value, "Sidecar backup missing.")
            else:
                value = base64.b64decode(record["originals"][key], validate=True)
            require(key == "mods.txt" or digest(value) in baselines[key], f"Invalid backup: {key}")
            originals[key] = value
    payload["mods.txt"] = enable(originals["mods.txt"])

    def receipt_data(state):
        raw = json.dumps(dict(record, state=state), sort_keys=True).encode()
        return digest(raw).encode() + b"\n" + raw

    pending = receipt_data("changing")
    installed = receipt_data("installed")
    if not installing:
        require(journal == installed or (removing and journal == pending),
                "Incomplete or damaged receipt. Use uninstall to restore an interrupted change.")
        if current != payload["mods.txt"] and (journal == installed or entries(current, MOD)):
            # Remove only our own exact line, preserving independent edits.
            require(entries(current, MOD) == ["1"], "Managed mods.txt entry changed.")
            lines = current.splitlines(keepends=True)
            kept = [line for line in lines if line.rstrip(b"\r\n") != ENTRY.encode()]
            require(len(lines) == len(kept) + 1, "Managed mods.txt line was edited.")
            originals["mods.txt"] = b"".join(kept)
            payload["mods.txt"] = current
            record["restoreMods"] = base64.b64encode(originals["mods.txt"]).decode()
            pending = receipt_data("changing")
        elif removing and journal == pending and "restoreMods" in record:
            originals["mods.txt"] = base64.b64decode(record["restoreMods"], validate=True)
    plan = []
    if backup:
        plan.append((backup, backup_image, None if removing else originals[SIDECAR], 0o600))
    for key, path in paths.items():
        before = image(path)
        baseline = originals[key]
        require(before == (baseline if installing else payload[key]) or
                (removing and journal == pending and before == baseline),
                f"Modified or missing file, refusing to replace: {path}")
        mode = (path.stat().st_mode & 0o777 if before is not None else
                0o755 if key.endswith(".exe") else 0o644)
        plan.append((path, before, baseline if removing else payload[key], mode))
    if action in ("check", "verify"):
        return
    start = (receipt, journal, pending, 0o600)
    end = (receipt, pending, None if removing else installed, 0o600)
    if removing:
        plan.reverse()
    closed(SIDECAR in paths)
    try:
        transact([start, *plan, end])
    finally:
        if not receipt.exists():
            for folder in (mod / "Scripts", mod / "native", mod / ".restore", mod):
                try:
                    folder.rmdir()  # empty directories only
                except OSError:
                    pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "install", "verify", "uninstall"))
    parser.add_argument("--game", required=True, type=Path, help="Path to the top-level OmegaStrikers directory")
    args = parser.parse_args()
    game = args.game.expanduser().resolve(strict=True)
    fd = os.open(game, os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(game, Path(__file__).resolve().parent, args.action)
    finally:
        os.close(fd)
    print(f"Free Practice {args.action} succeeded for {game}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, TypeError) as exc:
        sys.exit(f"Free Practice stopped: {exc}")
