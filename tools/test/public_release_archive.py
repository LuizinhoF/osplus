"""Verify a combined OSPlus release against its reviewed build inputs, offline."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def verify(archive, bundle, pak, transport, launcher=None, setup=None):
    dist = ROOT / "dist"
    version = json.loads((dist / "version.json").read_bytes())
    require(archive.name == version["release_asset"] == "OSPlus.zip", "Updater asset name")
    require(version["channel"] == "stable", "Stable version required")
    has_launcher = tuple(map(int, version["version"].split("."))) >= (0, 5, 2)
    require((launcher is not None) == (setup is not None) == has_launcher,
            "Starting with 0.5.2 supply the launcher DLL and Setup EXE after the transport")
    source = json.loads((bundle / "bundle-manifest.json").read_bytes())
    require(source["schema"] == 20 and len(source["files"]) == 64, "Practice inputs")

    expected = {}
    for name in ("install.bat", "install.sh", "practice.py", "practice.ps1", "README.txt",
                 "uninstall.bat", "uninstall.sh", "update.bat", "update.sh", "update.ps1", "version.json"):
        expected[name] = dist / name
    runtime = ROOT / "ue4ss-bundle"
    for path in runtime.rglob("*"):
        if path.is_file():
            expected["ue4ss-files/" + path.relative_to(runtime).as_posix()] = path
    base = ROOT / "mod/OSPlus"
    for path in (base / "scripts").glob("*.lua"):
        if not path.name.startswith(("swap_test_", "probe_", "practice_", "game_content_catalog")):
            expected["mod/scripts/" + path.name] = path
    for directory in ("data/emotes", "data/localization/screens"):
        for path in (ROOT / directory).glob("*.json"):
            expected["mod/" + path.relative_to(ROOT).as_posix()] = path
    expected["mod/sidecar/launch_hidden.vbs"] = ROOT / "sidecar/launch_hidden.vbs"
    expected["mod/OSPlus.pak"] = pak
    binaries = {"mod/sidecar/OSPlus.exe", "practice/mod/native/party_practice_transport.exe",
                "ue4ss-files/dwmapi.dll", "ue4ss-files/UE4SS.dll"}
    if has_launcher:
        require(launcher.stat().st_size and setup.stat().st_size, "Empty launcher or Setup")
        expected["mod/sidecar/OSPlusLaunch.dll"] = launcher
        expected["OSPlus Setup.exe"] = setup
        binaries.update(("mod/sidecar/OSPlusLaunch.dll", "OSPlus Setup.exe"))
    practice = {}
    for row in source["files"]:
        key = row["path"]
        ref = bundle / key
        require(digest(ref.read_bytes()) == row["sha256"].lower(), key)
        path = "practice/" + key
        if key.startswith("shared/OSPlus/"):
            path = "mod/" + key[len("shared/OSPlus/"):].replace("Scripts/", "scripts/")
            if path.endswith(".lua"):
                ref = base / "scripts" / ref.name
        elif key == "mod/Scripts/main.lua":
            ref = base / "practice_main.lua"
        elif key.endswith(".lua"):
            options = [ROOT / "mod" / mod / "scripts" / ref.name for mod in ("OSPlus", "OmegaStrikersExplorer")]
            ref, = [item for item in options if item.exists()]
        elif key == "mod/native/party_practice_transport.exe":
            ref = transport
        expected[path] = ref
        practice[key] = path

    special = {"practice/bundle-manifest.json", "practice/SHA256SUMS", "mod/sidecar/config.json"}
    if has_launcher:
        special.add("launch.sha256")
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        require(len(set(n.casefold().rstrip("/") for n in names)) == len(names), "ZIP path collision")
        files = {n for n in names if not n.endswith("/")}
        require(files == expected.keys() | special, f"Payload mismatch: {files ^ (expected.keys() | special)}")
        for item in z.infolist():
            n = item.filename
            if item.is_dir():
                require(any(p.startswith(n) for p in files), n)
                continue
            if n.endswith((".exe", ".sh")):
                require((item.external_attr >> 16) & 0o111 == 0o111, "Missing execute bits: " + n)
            if n in expected:
                raw = expected[n].read_bytes()
                if n.endswith(".sh"):
                    raw = raw.replace(b"\r\n", b"\n")
                require(raw == z.read(n), "File differs from build input: " + n)
        require({p for p in files if p.endswith((".exe", ".dll"))} == binaries, "Unexpected native files")
        if has_launcher:
            pin = digest(z.read("mod/sidecar/OSPlusLaunch.dll")).encode("ascii")
            require(z.read("launch.sha256") in (pin + b"\n", pin + b"\r\n"), "Wrong launcher checksum")
        require(len([n for n in files if n.endswith(".pak")]) == 8, "Expected eight paks")
        require(json.loads(z.read("mod/sidecar/config.json")) == {"relay_url": "wss://play-osplus.duckdns.org"},
                "Unexpected relay settings")
        sums = z.read("practice/SHA256SUMS").decode("ascii").splitlines()
        require(sorted(sums) == sorted(digest(z.read(p)) + "  " + p for p in practice.values()), "SHA256SUMS")
        source["buildId"] = "OSPlus-" + version["version"]
        for row in source["files"]:
            row["sha256"] = digest(z.read(practice[row["path"]])).upper()
        require(source == json.loads(z.read("practice/bundle-manifest.json")), "Practice manifest mismatch")
    print(f"PASS {version['version']} | {len(files)} files | {len(practice)} Practice checksums | 8 paks")
    print(digest(archive.read_bytes()), archive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("archive", "bundle", "pak", "transport"):
        parser.add_argument(arg, type=Path)
    for arg in ("launcher", "setup"):
        parser.add_argument(arg, type=Path, nargs="?")
    verify(**vars(parser.parse_args()))
