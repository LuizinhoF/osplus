"""Linux/WSL installer regressions. Uses only generated files in TemporaryDirectory."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

DIST = Path(__file__).resolve().parents[2] / "dist"
spec = importlib.util.spec_from_file_location("installer", DIST / "practice.py")
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


def put(path, data=b"fixture"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(root):
    return {k.relative_to(root): (k.read_bytes(), k.stat().st_mode)
            for k in root.rglob("*") if k.is_file() and not k.is_symlink()}


class Installer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.game = Path(tmp.name) / "Steam library" / "OmegaStrikers"
        self.pkg = Path(tmp.name) / "OSPlus"
        self.win = self.game / "OmegaStrikers/Binaries/Win64"
        self.paks = self.game / "OmegaStrikers/Content/Paks/LogicMods"
        self.mods = self.win / "Mods"
        self.base = self.mods / "OSPlus"
        self.party = self.mods / app.MOD
        self.txt = self.mods / "mods.txt"
        self.config = self.base / app.CONFIG
        put(self.game / "OmegaStrikers.exe")
        put(self.win / "OmegaStrikers-Win64-Shipping.exe")
        put(self.game / app.STEAM_PATH)
        for f in ("install.sh", "uninstall.sh"):
            shutil.copy2(DIST / f, put(self.pkg / f))
        put(self.pkg / "version.json", b'{"name":"OSPlus","version":"0.5.0"}')
        self.old = b"\xef\xbb\xbfBPModLoaderMod : 1\r\nExternal : 1\r\nOSPlus : 1\r\n; keep\r\nKeybinds : 1"
        runtime = ["UE4SS.dll", "dwmapi.dll", "UE4SS-settings.ini", "Mods/BPModLoaderMod/Scripts/main.lua",
                   "Mods/BPModLoaderMod/load_order.txt", "Mods/shared/UEHelpers/UEHelpers.lua", "Mods/mods.txt"]
        for f in runtime:
            put(self.pkg / "ue4ss-files" / f, self.old if f.endswith("mods.txt") else b"fixture")
        base = ["scripts/main.lua", "scripts/chat.lua", "OSPlus.pak", "sidecar/OSPlus.exe"]
        for f in base + [app.CONFIG]:
            put(self.pkg / "mod" / f, b"new")
        self.files = ["mod/Scripts/main.lua", "mod/native/party_practice_transport.exe",
                      "pak/OSPlusPracticeUI.pak", "shared/OSPlus/Scripts/chat.lua", "shared/OSPlus/sidecar/OSPlus.exe"]
        for f in self.files[:3]:
            put(self.pkg / "practice" / f, b"new")
        self.hashes = self.pkg / "practice/SHA256SUMS"
        put(self.hashes, "".join(sha(b"new") + "  " + f + "\n" for f in
            ["practice/" + f for f in self.files[:3]] + ["mod/scripts/chat.lua", "mod/sidecar/OSPlus.exe"]).encode())
        meta = dict(schema=20, bundle=app.MOD, gameExeSha256=sha(b"fixture"), ue4ssSha256=sha(b"fixture"),
                    files=[dict(path=f, sha256=sha(b"new")) for f in self.files])
        put(self.pkg / "practice/bundle-manifest.json", app.encoded(meta))
        fake = dict(GAME=sha(b"fixture"), STEAM=sha(b"fixture"), UE4SS=sha(b"fixture"),
                    PRACTICE_PATHS=app.fingerprint(sorted(self.files)), BASE_PATHS=app.fingerprint(sorted(base)),
                    RUNTIME_PATHS=app.fingerprint(sorted(runtime)), BASE_041=app.fingerprint({k: sha(b"old") for k in base}))
        patched = patch.multiple(app, **fake, closed=lambda: None)
        patched.start()
        self.addCleanup(patched.stop)
        # Run the real shell entrypoints with an isolated copy of the helper.
        script = (DIST / "practice.py").read_text()
        overrides = "\n".join(f"{k} = {v!r}" for k, v in fake.items()) + "\nclosed = lambda: None\n"
        put(self.pkg / "practice.py", script.replace('if __name__ == "__main__":',
            overrides + 'if __name__ == "__main__":').encode())

    def shell(self, action, success=True, answers="n\nn\n"):
        result = subprocess.run(["bash", str(self.pkg / (action + ".sh")), str(self.game)],
                                text=True, input=answers, capture_output=True, timeout=15)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result

    def reject(self, action="install"):
        before = snapshot(self.game)
        with self.assertRaises(ValueError):
            app.run(self.game, self.pkg, action)
        self.assertEqual(before, snapshot(self.game))

    def test_shell_install_reinstall_uninstall(self):
        self.shell("install")
        installed = snapshot(self.game)
        self.assertEqual(self.txt.read_bytes(), self.old.replace(b"OSPlus : 1", b"OSPlus : 1\r\nOSPlusPartyPractice : 1"))
        self.assertEqual((self.party / "native/party_practice_transport.exe").stat().st_mode & 0o777, 0o755)
        self.assertEqual((self.base / "version.json").read_bytes(), (self.pkg / "version.json").read_bytes())
        self.shell("install")
        self.assertEqual(installed, snapshot(self.game))
        self.config.write_bytes(b"custom")
        self.shell("uninstall")
        self.assertFalse(self.party.exists())
        self.assertFalse((self.paks / "OSPlusPracticeUI.pak").exists())
        self.assertFalse((self.base / "version.json").exists())
        self.assertEqual(self.config.read_bytes(), b"custom")
        self.assertEqual(self.txt.read_bytes(), self.old.replace(b"OSPlus : 1\r\n", b""))

    def test_upgrade_from_041_and_modified_public_file(self):
        shutil.copytree(self.pkg / "ue4ss-files", self.win, dirs_exist_ok=True)
        put(self.base / "version.json", b'{"name":"OSPlus","version":"0.4.1"}')
        put(self.config, b"custom")
        for path in ("Scripts/main.lua", "Scripts/chat.lua", "sidecar/OSPlus.exe"):
            put(self.base / path, b"old")
        put(self.paks / "OSPlus.pak", b"old")
        extra = put(self.base / "Scripts/mine.lua", b"keep")
        self.shell("install")
        self.assertEqual(self.config.read_bytes(), b"custom")
        self.assertEqual(extra.read_bytes(), b"keep")
        for path in (self.party / "Scripts/main.lua", self.base / "Scripts/chat.lua", self.paks / "OSPlusPracticeUI.pak"):
            path.write_bytes(b"edited")
            self.reject()
            self.reject("uninstall")
            path.write_bytes(b"new")
        self.shell("uninstall")
        self.assertEqual(extra.read_bytes(), b"keep")

    def test_opt_in_runtime_removal_and_reinstall(self):
        self.shell("install")
        keep = (self.win / "UE4SS-settings.ini", self.mods / "BPModLoaderMod/load_order.txt",
                self.mods / "shared/custom/helper.lua", self.mods / "External/Scripts/main.lua")
        for f in keep:
            put(f, b"custom")
        installed_list = self.txt.read_bytes()
        self.shell("uninstall", answers="y\nn\n")
        for f in (self.win / "UE4SS.dll", self.win / "dwmapi.dll", self.mods / "shared/UEHelpers/UEHelpers.lua",
                  self.mods / "BPModLoaderMod/Scripts/main.lua"):
            self.assertFalse(f.exists())
        self.assertEqual(self.txt.read_bytes(), self.old.replace(b"OSPlus : 1\r\n", b""))
        self.assertTrue(all(f.read_bytes() == b"custom" for f in keep))
        self.shell("install")
        self.assertEqual(self.txt.read_bytes(), installed_list)
        self.assertEqual((self.win / "UE4SS.dll").read_bytes(), b"fixture")
        self.assertTrue(all(f.read_bytes() == b"custom" for f in keep))

    def test_bad_distribution_never_mutates_game(self):
        before = snapshot(self.game)
        original = self.hashes.read_bytes()
        for broken in (original + original, original[80:], b"0" * 64 + original[64:]):
            self.hashes.write_bytes(broken)
            self.reject()
        self.hashes.write_bytes(original)
        (self.pkg / "practice").rename(self.pkg / "missing")
        self.shell("install", False)
        self.assertEqual(snapshot(self.game), before)

    def test_unowned_files_and_active_private_install(self):
        for target in (self.paks / "OSPlusPracticeUI.pak", self.party / ".restore-linux.json",
                       self.mods / "OmegaStrikersExplorer/enabled.txt", self.base / "Scripts/main.lua"):
            put(target)
            self.reject()
            target.unlink()
        restore = put(self.party / ".restore/install-receipt.json", b'{"state":"installed"}')
        self.reject()
        restore.write_bytes(b'{"state":"restored"}')
        self.shell("install")
        self.shell("uninstall")
        self.assertEqual(restore.read_bytes(), b'{"state":"restored"}')

    def test_new_game_build_warns_and_installs(self):
        exe = self.win / "OmegaStrikers-Win64-Shipping.exe"
        exe.write_bytes(b"new game patch")
        result = self.shell("install")
        self.assertIn("has not been tested", result.stderr)
        self.assertEqual(exe.read_bytes(), b"new game patch")
        self.assertTrue((self.base / "version.json").is_file())
        exe.write_bytes(b"fixture")
        self.assertNotIn("has not been tested", self.shell("install").stderr)
        self.shell("uninstall")

    def test_missing_game_or_steam_file(self):
        exe = self.win / "OmegaStrikers-Win64-Shipping.exe"
        exe.unlink()
        self.reject()
        put(exe, b"")
        self.reject()
        put(exe)
        (self.game / app.STEAM_PATH).unlink()
        self.reject()

    def test_unsupported_steam_ue4ss_symlink(self):
        for binary in (self.game / app.STEAM_PATH, self.pkg / "ue4ss-files/UE4SS.dll"):
            binary.write_bytes(b"updated")
            self.reject()
            binary.write_bytes(b"fixture")
        self.mods.symlink_to(self.pkg)
        self.reject()

    def test_rollback_after_payload_and_before_version_marker(self):
        for action in ("install", "uninstall"):
            if action == "uninstall":
                app.run(self.game, self.pkg, "install")
            before = snapshot(self.game)
            write = app.replace

            def fail(path, *args):
                if path == (self.base / "version.json" if action == "install" else self.paks / "OSPlus.pak"):
                    raise OSError("simulated failure")
                write(path, *args)

            with patch.object(app, "replace", fail), self.assertRaises(OSError):
                app.run(self.game, self.pkg, action)
            self.assertEqual(before, snapshot(self.game))

    def test_concurrent_changes_and_process_guard(self):
        before = snapshot(self.game)
        with patch.object(app, "closed", side_effect=ValueError("running helper")):
            self.reject()
        self.assertEqual(before, snapshot(self.game))
        with patch.object(app, "closed", side_effect=lambda: put(self.paks / "OSPlusPracticeUI.pak", b"keep")):
            with self.assertRaisesRegex(ValueError, "Changed during preflight"):
                app.run(self.game, self.pkg, "install")
        self.assertEqual((self.paks / "OSPlusPracticeUI.pak").read_bytes(), b"keep")
        self.assertFalse((self.base / "version.json").exists())

    def test_mod_order_and_ambiguous_entries(self):
        for bad in (b"OSPlus : 1", b"Omega Strikers Explorer : 1", b"OSPlusParty Practice : 1",
                    b"OSPlusPartyPractice : 0", b"OSPlus:1:0", b"BPModLoaderMod : 0"):
            with self.assertRaises(ValueError):
                app.config_bytes(self.old + b"\n" + bad, False, False)
        with self.assertRaises(ValueError):
            app.config_bytes(b"Keybinds : 1\nBPModLoaderMod : 1", False, False)


if __name__ == "__main__":
    unittest.main()
