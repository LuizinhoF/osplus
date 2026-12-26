"""Linux/WSL installer regressions. Uses only generated files in TemporaryDirectory."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pty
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
        self.launcher = self.base / app.LAUNCHER
        put(self.game / "OmegaStrikers.exe")
        put(self.win / "OmegaStrikers-Win64-Shipping.exe")
        put(self.game / app.STEAM_PATH)
        for f in ("install.sh", "uninstall.sh"):
            shutil.copy2(DIST / f, put(self.pkg / f))
        put(self.pkg / "version.json", b'{"name":"OSPlus","version":"0.5.2"}')
        self.old = b"\xef\xbb\xbfBPModLoaderMod : 1\r\nExternal : 1\r\nOSPlus : 1\r\n; keep\r\nKeybinds : 1"
        runtime = ["UE4SS.dll", "dwmapi.dll", "UE4SS-settings.ini", "Mods/BPModLoaderMod/Scripts/main.lua",
                   "Mods/BPModLoaderMod/load_order.txt", "Mods/shared/UEHelpers/UEHelpers.lua", "Mods/mods.txt"]
        for f in runtime:
            put(self.pkg / "ue4ss-files" / f, self.old if f.endswith("mods.txt") else b"fixture")
        base = ["scripts/main.lua", "scripts/chat.lua", "OSPlus.pak", "sidecar/OSPlus.exe"]
        for f in base + [app.CONFIG]:
            put(self.pkg / "mod" / f, b"new")
        put(self.pkg / "mod" / app.LAUNCHER, b"launcher")
        put(self.pkg / "launch.sha256", (sha(b"launcher") + "\n").encode())
        self.practice_paks = ("OSPlusPracticeUI.pak", "OSPlusPartyPracticeEnergy.pak", "OSPlusDebugPracticeAssets.pak")
        practice_files = ["mod/Scripts/main.lua", "mod/native/party_practice_transport.exe"]
        practice_files.extend("pak/" + name for name in self.practice_paks)
        self.files = practice_files + ["shared/OSPlus/Scripts/chat.lua", "shared/OSPlus/sidecar/OSPlus.exe"]
        for f in practice_files:
            put(self.pkg / "practice" / f, b"new")
        self.hashes = self.pkg / "practice/SHA256SUMS"
        put(self.hashes, "".join(sha(b"new") + "  " + f + "\n" for f in
            ["practice/" + f for f in practice_files] + ["mod/scripts/chat.lua", "mod/sidecar/OSPlus.exe"]).encode())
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
        with patch.object(app.sys.stdin, "isatty", return_value=False), self.assertRaises(ValueError):
            app.run(self.game, self.pkg, action)
        self.assertEqual(before, snapshot(self.game))

    def test_shell_install_reinstall_uninstall(self):
        self.shell("install")
        installed = snapshot(self.game)
        self.assertEqual(self.txt.read_bytes(), self.old.replace(b"OSPlus : 1", b"OSPlus : 1\r\nOSPlusPartyPractice : 1"))
        self.assertEqual((self.party / "native/party_practice_transport.exe").stat().st_mode & 0o777, 0o755)
        self.assertEqual((self.base / "version.json").read_bytes(), (self.pkg / "version.json").read_bytes())
        self.assertEqual(self.launcher.read_bytes(), b"launcher")
        self.shell("install")
        self.assertEqual(installed, snapshot(self.game))
        self.config.write_bytes(b"custom")
        self.shell("uninstall")
        self.assertFalse(self.party.exists())
        self.assertFalse((self.paks / "OSPlusPracticeUI.pak").exists())
        self.assertFalse((self.base / "version.json").exists())
        self.assertFalse(self.launcher.exists())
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

    def test_legacy_recovery_requires_interactive_consent(self):
        put(self.paks / "OSPlus.pak", b"leftover")
        before = snapshot(self.game)
        result = self.shell("install", False, answers="yes\n")
        self.assertIn("bash install.sh in a terminal", result.stderr)
        with patch.object(app.sys.stdin, "isatty", return_value=True), patch("builtins.input", return_value="") as prompt:
            with self.assertRaisesRegex(ValueError, "terminal"):
                app.run(self.game, self.pkg, "check")
            prompt.assert_not_called()
            with self.assertRaisesRegex(ValueError, "cancelled"):
                app.run(self.game, self.pkg, "install")
            prompt.assert_called_once()
        self.assertEqual(snapshot(self.game), before)
        self.assertFalse((self.game / "OSPlus-backups").exists())

    def test_legacy_recovery_terminal_backup_and_reinstall(self):
        marker = put(self.base / "version.json", b'{"name":"OSPlus","version":"0.4.1"}')
        script = put(self.base / "Scripts/main.lua", b"custom")
        pak = put(self.paks / "OSPlus.pak", b"old")
        stale = put(self.paks / self.practice_paks[0], b"leftover UI")
        identical = put(self.paks / self.practice_paks[1], b"new")
        unrelated = put(self.paks / "OSPlusPracticeUI-extra.pak", b"another mod")
        put(self.txt, self.old)
        put(self.config, b"custom config")
        extra = put(self.base / "Scripts/other.lua", b"personal")
        expected = {f.relative_to(self.game): f.read_bytes() for f in (marker, script, pak, stale, identical, self.txt)}
        master, slave = pty.openpty()
        try:
            os.write(master, b"yes\n")
            result = subprocess.run(["bash", str(self.pkg / "install.sh"), str(self.game)], stdin=slave,
                                    capture_output=True, text=True, timeout=15)
        finally:
            os.close(slave)
            os.close(master)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        backup, = (self.game / "OSPlus-backups").iterdir()
        self.assertIn(str(backup), result.stdout)
        self.assertEqual(result.stdout.count("[y/N]"), 1)
        self.assertEqual({p: v[0] for p, v in snapshot(backup).items()}, expected)
        self.assertEqual(script.read_bytes(), b"new")
        self.shell("install")
        self.shell("uninstall")
        self.assertEqual({p: v[0] for p, v in snapshot(backup).items()}, expected)
        self.assertEqual(self.config.read_bytes(), b"custom config")
        self.assertEqual(extra.read_bytes(), b"personal")
        self.assertEqual(unrelated.read_bytes(), b"another mod")

    def test_identical_unowned_practice_pak_requires_backup(self):
        pak = put(self.paks / self.practice_paks[0], b"new")
        before = snapshot(self.game)
        self.reject()
        with patch.object(app.sys.stdin, "isatty", return_value=True), patch("builtins.input", return_value="n") as prompt:
            with self.assertRaisesRegex(ValueError, "cancelled"):
                app.run(self.game, self.pkg, "install")
            self.assertEqual(snapshot(self.game), before)
            prompt.return_value = "yes"
            app.run(self.game, self.pkg, "install")
        backup, = (self.game / "OSPlus-backups").iterdir()
        self.shell("uninstall")
        self.assertFalse(pak.exists())
        self.assertEqual((backup / pak.relative_to(self.game)).read_bytes(), b"new")

    def test_managed_pak_repair_only_on_install(self):
        self.shell("install")
        changed, missing, valid = [self.paks / n for n in self.practice_paks]
        missing.unlink()
        self.reject("uninstall")
        self.shell("install")
        self.assertEqual(missing.read_bytes(), b"new")
        self.assertFalse((self.game / "OSPlus-backups").exists())
        changed.write_bytes(b"custom")
        missing.unlink()
        self.reject("uninstall")
        self.reject()
        with patch.object(app.sys.stdin, "isatty", return_value=True), patch("builtins.input", return_value="yes") as prompt:
            for path in (self.party / "Scripts/main.lua", self.party / "native/party_practice_transport.exe",
                         self.base / "Scripts/main.lua"):
                path.write_bytes(b"edit")
                with self.assertRaises(ValueError):
                    app.run(self.game, self.pkg, "install")
                path.write_bytes(b"new")
            receipt = self.party / ".osplus-public.json"
            prior = receipt.read_bytes()
            record = json.loads(prior)
            record["files"]["practice/pak/" + missing.name] = None
            receipt.write_bytes(app.encoded(record))
            with self.assertRaisesRegex(ValueError, "receipt"):
                app.run(self.game, self.pkg, "install")
            receipt.write_bytes(prior)
            prompt.assert_not_called()
            app.run(self.game, self.pkg, "install")
            prompt.assert_called_once()
        backup, = (self.game / "OSPlus-backups").iterdir()
        self.assertEqual({p: v[0] for p, v in snapshot(backup).items()}, {changed.relative_to(self.game): b"custom"})
        self.assertTrue(all(p.read_bytes() == b"new" for p in (changed, missing, valid)))
        self.shell("uninstall")

    def test_recovery_refuses_unsafe_targets_before_prompt(self):
        marker = self.base / "version.json"
        put(self.base / "Scripts/main.lua", b"custom")
        put(self.paks / self.practice_paks[0], b"old")
        with patch.object(app.sys.stdin, "isatty", return_value=True), patch("builtins.input", return_value="yes") as prompt:
            for data in (b"{", b"{}", b"null", b'{"name":"Other","version":"0.3.0"}', b'{"name":"OSPlus","version":"0.5.0"}',
                         b'{"name":"OSPlus","version":"0.5.2"}', b'{"name":"OSPlus","version":"0.3.0x"}'):
                put(marker, data)
                with self.assertRaises(ValueError):
                    app.run(self.game, self.pkg, "install")
            marker.unlink()
            for target in (self.launcher, self.party / ".restore-linux.json", self.base / ".osplus-public.json",
                           self.party / "Scripts/main.lua", self.party / ".restore/other-file"):
                put(target, b"unowned")
                with self.assertRaises(ValueError):
                    app.run(self.game, self.pkg, "install")
                target.unlink()
            prompt.assert_not_called()
        self.assertFalse((self.game / "OSPlus-backups").exists())

    def test_recovery_aborts_on_changed_file_or_bad_backup(self):
        target = put(self.paks / "OSPlus.pak", b"old")
        with patch.object(app.sys.stdin, "isatty", return_value=True), patch("builtins.input", return_value="yes") as prompt:
            prompt.side_effect = lambda _: put(target, b"edited") and "yes"
            with self.assertRaisesRegex(ValueError, "Changed during preflight"):
                app.run(self.game, self.pkg, "install")
            self.assertFalse((self.game / "OSPlus-backups").exists())
            prompt.side_effect = None
            backup = self.game / "OSPlus-backups"
            backup.symlink_to(self.pkg)
            with self.assertRaisesRegex(ValueError, "symlink"):
                app.run(self.game, self.pkg, "install")
            backup.unlink()
            with patch.object(app, "replace", side_effect=lambda path, *_: put(path, b"bad copy")):
                with self.assertRaisesRegex(ValueError, "Backup verification failed"):
                    app.run(self.game, self.pkg, "install")
            self.assertEqual(target.read_bytes(), b"edited")
            self.assertFalse((self.base / "version.json").exists())
            self.assertFalse(list(backup.iterdir()))

    def test_markerless_recovery_keeps_verified_backup_on_rollback(self):
        target = put(self.paks / "OSPlus.pak", b"old")
        stale = put(self.paks / self.practice_paks[0], b"old UI")
        write = app.replace

        def fail_marker(path, *args):
            if path == self.base / "version.json":
                raise OSError("late failure")
            write(path, *args)

        with patch.object(app.sys.stdin, "isatty", return_value=True), patch("builtins.input", return_value="y"), \
                patch.object(app, "replace", fail_marker), self.assertRaisesRegex(OSError, "late failure"):
            app.run(self.game, self.pkg, "install")
        backup, = (self.game / "OSPlus-backups").iterdir()
        self.assertEqual((backup / target.relative_to(self.game)).read_bytes(), b"old")
        self.assertEqual(target.read_bytes(), b"old")
        self.assertEqual((backup / stale.relative_to(self.game)).read_bytes(), b"old UI")
        self.assertEqual(stale.read_bytes(), b"old UI")
        self.assertFalse((self.paks / self.practice_paks[1]).exists())
        self.assertFalse(self.launcher.exists())

    def old_install(self, version):
        self.shell("install")
        self.config.write_bytes(b"custom")
        self.launcher.unlink()
        marker, receipt = self.base / "version.json", self.base / ".osplus-public.json"
        marker.write_bytes(app.encoded({"name": "OSPlus", "version": version}))
        record = json.loads(receipt.read_bytes())
        del record["files"]["mod/" + app.LAUNCHER]
        record["files"]["version.json"] = sha(marker.read_bytes())
        receipt.write_bytes(app.encoded(record))

    def test_upgrade_from_both_pre_launcher_releases(self):
        for version in ("0.5.0", "0.5.1"):
            with self.subTest(version=version):
                self.old_install(version)
                put(self.launcher, b"launcher")
                self.reject()
                self.reject("uninstall")
                self.launcher.unlink()
                before = snapshot(self.game)
                app.run(self.game, self.pkg, "check")
                self.assertEqual(before, snapshot(self.game))
                self.shell("install")
                record = json.loads((self.base / ".osplus-public.json").read_bytes())
                self.assertEqual(record["files"]["mod/" + app.LAUNCHER], sha(b"launcher"))
                self.assertEqual(self.config.read_bytes(), b"custom")
                self.launcher.write_bytes(b"edited")
                self.reject()
                self.reject("uninstall")
                self.launcher.write_bytes(b"launcher")
                self.shell("uninstall")
                self.assertFalse(self.launcher.exists())

    def test_pre_launcher_uninstall_and_incomplete_receipt(self):
        self.old_install("0.5.1")
        self.shell("uninstall")
        self.assertFalse((self.base / "version.json").exists())
        self.assertEqual(self.config.read_bytes(), b"custom")
        self.old_install("0.5.2")
        self.reject()
        self.reject("uninstall")

    def test_launcher_integrity(self):
        pin = self.pkg / "launch.sha256"
        original = pin.read_bytes()
        for broken in (original + original, original.upper(), b"0" * 64 + b"\n", original[:-1]):
            pin.write_bytes(broken)
            self.reject()
        pin.unlink()
        self.reject()
        pin.write_bytes(original)
        dll = self.pkg / "mod" / app.LAUNCHER
        dll.write_bytes(b"damaged")
        self.reject()
        dll.unlink()
        self.reject()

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

    def test_partial_runtime_repair_preserves_player_files(self):
        put(self.win / "UE4SS.dll")
        put(self.txt, self.old.replace(b"BPModLoaderMod : 1\r\n", b""))
        retained = (self.win / "UE4SS-settings.ini", self.mods / "External/Scripts/main.lua")
        for target in retained:
            put(target, b"custom")
        before = snapshot(self.game)
        app.run(self.game, self.pkg, "check")
        self.assertEqual(before, snapshot(self.game))
        self.shell("install")
        for rel in app.RUNTIME_SUPPORT:
            self.assertEqual((self.win / rel).read_bytes(), b"fixture")
        self.assertEqual(self.txt.read_bytes(), b"\xef\xbb\xbfExternal : 1\r\nBPModLoaderMod : 1\r\n"
                         b"OSPlus : 1\r\nOSPlusPartyPractice : 1\r\n; keep\r\nKeybinds : 1")
        self.assertFalse((self.mods / "BPModLoaderMod/load_order.txt").exists())
        self.assertTrue(all(f.read_bytes() == b"custom" for f in retained))
        # Existing, customized support files remain in place while another is repaired.
        put(self.win / app.BP_LOADER, b"custom loader")
        put(self.win / "dwmapi.dll", b"custom proxy")
        helper = self.mods / "shared/UEHelpers/UEHelpers.lua"
        helper.unlink()
        self.shell("install")
        self.assertEqual(helper.read_bytes(), b"fixture")
        self.assertEqual((self.win / app.BP_LOADER).read_bytes(), b"custom loader")
        self.assertEqual((self.win / "dwmapi.dll").read_bytes(), b"custom proxy")

    def test_partial_runtime_missing_list_restores_full_distribution(self):
        put(self.win / "UE4SS.dll")
        settings = put(self.win / "UE4SS-settings.ini", b"custom settings")
        self.shell("install")
        self.assertEqual(self.txt.read_bytes(), self.old.replace(b"OSPlus : 1", b"OSPlus : 1\r\nOSPlusPartyPractice : 1"))
        self.assertEqual((self.mods / "BPModLoaderMod/load_order.txt").read_bytes(), b"fixture")
        self.assertEqual(settings.read_bytes(), b"custom settings")

    def test_partial_runtime_rejects_conflicts_and_incomplete_source(self):
        proxy = put(self.win / "dwmapi.dll", b"unknown without a matching loader")
        self.reject()
        proxy.unlink()
        loader = put(self.win / "UE4SS.dll", b"other version")
        put(self.txt, self.old)
        self.reject()
        loader.write_bytes(b"fixture")
        for listing in (b"BPModLoaderMod : 0", b"Keybinds : 1\nBPModLoaderMod : 1",
                        b"BPModLoaderMod : 1\nBPModLoaderMod : 1", b"bpmodloadermod : 1",
                        b"BPModLoaderMod", b"OmegaStrikersExplorer : 1"):
            self.txt.write_bytes(listing)
            self.reject()
        # A missing entry alone does not authorize enabling an existing loader.
        self.txt.write_bytes(b"Keybinds : 1")
        put(self.win / app.BP_LOADER)
        self.reject()
        self.txt.write_bytes(self.old)
        (self.pkg / "ue4ss-files/UE4SS.dll").write_bytes(b"other version")
        self.reject()
        (self.pkg / "ue4ss-files/UE4SS.dll").write_bytes(b"fixture")
        (self.pkg / "ue4ss-files/Mods/shared/UEHelpers/UEHelpers.lua").unlink()
        self.reject()

    def test_partial_runtime_repair_rolls_back_as_one_transaction(self):
        put(self.win / "UE4SS.dll")
        put(self.txt, b"External : 1\nKeybinds : 1")
        before = snapshot(self.game)
        write = app.replace

        def fail(path, *args):
            if path == self.base / "version.json":
                raise OSError("late failure")
            write(path, *args)

        with patch.object(app, "replace", fail), self.assertRaisesRegex(OSError, "late failure"):
            app.run(self.game, self.pkg, "install")
        self.assertEqual(before, snapshot(self.game))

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
                       self.mods / "OmegaStrikersExplorer/enabled.txt", self.base / "Scripts/main.lua",
                       self.launcher):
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
