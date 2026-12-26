"""Exercise the built Windows launcher via Lua 5.4 against local console test doubles.

py -3.11 -B tools/windows-launch/test_launch.py --dll <path to OSPlusLaunch.dll>
"""
from pathlib import Path
import argparse
import ctypes
from ctypes import wintypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / ".codex-work/re-python"))


def build_child(target):
    args = ["cl.exe", "/nologo", "/EHsc", "/W4", "/WX", "/MT", "/std:c++17", "/utf-8",
            str(HERE / "TestChild.cpp"), "/link", "/SUBSYSTEM:CONSOLE", "/OUT:stub.exe"]
    if not shutil.which("cl.exe") or os.environ.get("VSCMD_ARG_TGT_ARCH") != "x64":
        vswhere = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
        vs = subprocess.check_output([str(vswhere), "-latest", "-products", "*", "-requires",
                                      "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                                      "-property", "installationPath"], text=True).strip()
        vcvars = Path(vs) / "VC/Auxiliary/Build/vcvars64.bat"
        env_out = subprocess.check_output(
            f'"{os.environ["COMSPEC"]}" /d /c call "{vcvars}" >nul && set',
            cwd=target, creationflags=subprocess.CREATE_NO_WINDOW, encoding="oem", errors="replace")
        environ = dict(line.split("=", 1) for line in env_out.splitlines() if "=" in line and line[0] != "=")
        args[0] = shutil.which("cl.exe", path=next(v for k, v in environ.items() if k.lower() == "path"))
    else:
        environ = None
    subprocess.run(args, cwd=target, env=environ, check=True)
    return target / "stub.exe"


def await_report(directory):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        reports = list(directory.glob("*.report"))
        if reports:
            assert len(reports) == 1, reports
            return reports[0], reports[0].read_text(encoding="utf-16-le").splitlines()
        time.sleep(.02)
    raise AssertionError(f"No child report in {directory}")


def worker(layout):
    from lupa.lua54 import LuaRuntime
    # Never inspect the user's real game, helper, Steam, or profile.
    path = Path.cwd()
    assert (path / "fixture-only").exists()
    local = path / "Perfil João & 100%!"
    assert Path(os.environ["LOCALAPPDATA"]) == local
    ipc = local / "OSPlus/PartyPractice"
    game = path / "Jogo & Tests (1)!"
    bin_dir = game / "OmegaStrikers/Binaries/Win64"
    mods = (bin_dir if layout == "flat" else bin_dir / "ue4ss") / "Mods"
    sidecar = mods / "OSPlus/sidecar"
    native = mods / "OSPlusPartyPractice/native"
    local.mkdir()
    sidecar.mkdir(parents=True)
    native.mkdir(parents=True)
    steam = game / "Engine/Binaries/ThirdParty/Steamworks/Steamv153/Win64/steam_api64.dll"
    steam.parent.mkdir(parents=True)
    game_exe = bin_dir / "OmegaStrikers-Win64-Shipping.exe"
    appid = native / "steam_appid.txt"
    helper = native / "party_practice_transport.exe"
    node = sidecar / "OSPlus.exe"
    launcher = sidecar / "OSPlusLaunch.dll"
    for target in (node, helper):
        shutil.copyfile(path.parent / "stub.exe", target)
    shutil.copyfile(path.parent / "OSPlusLaunch.dll", launcher)
    lua = LuaRuntime()
    os.chdir(mods.parent if layout == "runtime-cwd" else bin_dir)
    load = lua.eval("function(p,k) local f=assert(package.loadlib(p,k)); return function() return f(true)==true end end")
    dll = os.path.relpath(launcher)
    prepare, start, practice = [load(dll, action) for action in ("Prepare", "StartSidecar", "StartPractice")]
    checks = []
    assert prepare() and prepare() and ipc.is_dir()
    checks.append("idempotent profile preparation")
    assert not start() and not practice()
    checks.append("missing game rejected")
    game_exe.touch()
    # A foreign stale PID must not be mistaken for the sidecar or terminated.
    pid_file = ipc.parent / "sidecar.pid"
    pid_file.write_text(str(os.getpid()))
    ipc.rmdir()
    ipc.touch()
    assert not prepare() and start()
    ipc.unlink()
    assert prepare()
    checks.append("base launch independent of Practice profile")
    receipt, result = await_report(sidecar)
    assert result == ["no-window", str(sidecar), str(node)], result
    assert pid_file.read_text() == receipt.stem
    assert start() and start()
    assert pid_file.read_text() == receipt.stem
    checks.append("no sidecar window, exact cwd, stale PID ignored, duplicate prevented")
    expected = ["no-window", str(native), str(helper), "--run", "--dll", str(steam),
                "--game-exe", str(game_exe), "--context", str(ipc / "context.txt"),
                "--status", str(ipc / "status.txt"), "--revision"]
    revision = ipc / "launch-revision.txt"
    revision.write_bytes(b"1")
    assert not practice()
    steam.touch()
    assert not practice()
    appid.touch()
    revision.unlink()
    assert not practice()
    checks.append("missing Steam API, appid and revision rejected")
    for invalid in (b"", b"0", b"01", b"1\r\n", b"1\0", b"-1", b"8 ", b"1234567890123456", b"1 & exit"):
        revision.write_bytes(invalid)
        assert not practice(), invalid
    checks.append("malformed, oversized and nonpositive revisions rejected")
    # The stale heartbeat file must never supply the new revision.
    (ipc / "context.txt").write_bytes(b"version=1\nrevision=555\n")
    for token in ("1", "987654", "999999999999999"):
        revision.write_text(token, encoding="ascii")
        assert practice()
        report, result = await_report(native)
        assert result == expected + [token], result
        report.unlink()
    checks.append("no Practice window, exact arguments, three successive revisions")
    assert list(sidecar.glob("*.report")) == [receipt]
    wrong = bin_dir / "OSPlusLaunch.dll"
    shutil.copyfile(launcher, wrong)
    assert not load(str(wrong), "StartSidecar")()
    assert not load(str(wrong), "StartPractice")()
    checks.append("wrong DLL layout rejected")
    print(json.dumps(dict(checks=checks, child=int(receipt.stem))), flush=True)
    input()  # Parent obtains a handle before this process and Lua state exit.


def check_layout(path, layout):
    path.mkdir()
    (path / "fixture-only").touch()
    env = dict(os.environ, LOCALAPPDATA=str(path / "Perfil João & 100%!"))
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    with subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "--worker", layout],
                          cwd=path, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, creationflags=subprocess.CREATE_NO_WINDOW) as host:
        line = host.stdout.readline()
        assert line, "Lua test process failed before reporting"
        info = json.loads(line)
        handle = kernel.OpenProcess(0x100000, False, info["child"])  # SYNCHRONIZE
        try:
            assert handle and kernel.WaitForSingleObject(handle, 0) == 258  # WAIT_TIMEOUT
            host.communicate("\n", timeout=5)
            assert host.returncode == 0
            assert kernel.WaitForSingleObject(handle, 3000) == 0, "Sidecar survived host exit"
        finally:
            if handle:
                kernel.CloseHandle(handle)
    return info["checks"] + ["child exited with host"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dll", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    results = {}
    with tempfile.TemporaryDirectory(prefix="osplus-launch-") as tmp:
        root = Path(tmp)
        build_child(root)
        shutil.copyfile(args.dll, root / "OSPlusLaunch.dll")
        try:
            for layout in ("flat", "nested", "runtime-cwd"):
                results[layout] = check_layout(root / layout, layout)
        finally:
            # Also retire stubs if a test fails before the job was established.
            for sidecar in root.glob("*/**/OSPlus/sidecar"):
                (sidecar / "release").touch()
            time.sleep(.15)
    passed = sum(map(len, results.values()))
    text = json.dumps(dict(passed=passed, total=passed, layouts=results), indent=2)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(sys.argv[2])
    else:
        main()
