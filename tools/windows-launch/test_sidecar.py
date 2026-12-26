"""Exercise packaged startup with the actual sidecar, an empty profile and loopback only.

Run with py -3.11 -B tools/windows-launch/test_sidecar.py <extracted OSPlus>.
The subprocess hosts the Lua state. Only its own PID receipt is inspected.
"""
import ctypes
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))


def host():
    from lupa.lua54 import LuaRuntime
    work = Path.cwd()
    assert Path(os.environ["LOCALAPPDATA"]) == work / "private"
    assert (work / "test-only").exists()
    os.chdir(work / "Win64")
    source = Path("Mods/OSPlus/main.lua").read_text(encoding="utf8")
    lua = LuaRuntime()
    lua.execute("log={log=function()end};os.execute=function()error('unexpected shell')end")
    start = source.index("local function sidecarLauncher()")
    end = source.index("local f = io.open(cfg.LOG_FILE", start)
    ready, launch, dirs = lua.execute(source[start:end] + "\nreturn launcherOK,launchSidecar,foldersReady")
    assert ready and dirs and launch
    profile = work / "private/OSPlus"
    (profile / "heartbeat.txt").write_text(str(int(time.time())))
    assert launch(True)
    pid = (profile / "sidecar.pid").read_text()
    assert launch(True) and (profile / "sidecar.pid").read_text() == pid
    print(pid, flush=True)
    input()


def check(package):
    with tempfile.TemporaryDirectory(prefix="osplus-local-") as td, socket.socket() as local:
        temp = Path(td)
        (temp / "test-only").touch()
        (temp / "private").mkdir()
        base = temp / "Win64/Mods/OSPlus"
        sidecar = base / "sidecar"
        sidecar.mkdir(parents=True)
        (temp / "Win64/OmegaStrikers-Win64-Shipping.exe").touch()
        for name in ["OSPlus.exe", "OSPlusLaunch.dll"]:
            shutil.copyfile(package / "mod/sidecar" / name, sidecar / name)
        shutil.copyfile(package / "mod/scripts/main.lua", base / "main.lua")
        shutil.copyfile(package / "version.json", base / "version.json")
        local.bind(("127.0.0.1", 0))
        local.listen(4)
        local.settimeout(6)
        endpoint = "127.0.0.1:" + str(local.getsockname()[1])
        (sidecar / "config.json").write_text(json.dumps(dict(relay_url="ws://" + endpoint)))
        env = dict(os.environ, LOCALAPPDATA=str(temp / "private"), OSPLUS_UPDATE_URL="http://" + endpoint + "/updates/latest")
        env.pop("NODE_OPTIONS", None)
        with subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "--host"],
                              cwd=td, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              creationflags=subprocess.CREATE_NO_WINDOW, text=True) as child:
            pid = int(child.stdout.readline())
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.OpenProcess.restype = ctypes.c_void_p
            handle = ctypes.c_void_p(kernel.OpenProcess(0x100000, False, pid))
            try:
                assert handle.value and kernel.WaitForSingleObject(handle, 0) == 258
                requests = set()
                for _ in range(2):
                    conn, address = local.accept()
                    with conn:
                        assert address[0] == "127.0.0.1"
                        conn.settimeout(4)
                        data = conn.recv(4096)
                        requests.add(data.split(b"\r\n",1)[0])
                        conn.sendall(b"HTTP/1.1 503 Test\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                assert requests == {b"GET / HTTP/1.1", b"GET /updates/latest HTTP/1.1"}, requests
                log = (temp / "private/OSPlus/sidecar.log").read_text(encoding="utf8")
                assert "[FATAL]" not in log and "ws://" + endpoint in log and "[SIDECAR] Watchdog" in log
                assert kernel.WaitForSingleObject(handle, 0) == 258
            finally:
                child.communicate("\n", timeout=6)
                if handle.value:
                    try:
                        assert kernel.WaitForSingleObject(handle, 4000) == 0
                    finally:
                        kernel.CloseHandle(handle)
        assert child.returncode == 0
        print("PASS: packaged Lua, actual Node sidecar, isolated profile, single PID, loopback WS and update requests, host exit")


if __name__ == "__main__":
    if sys.argv[1] == "--host":
        host()
    else:
        check(Path(sys.argv[1]).resolve())
