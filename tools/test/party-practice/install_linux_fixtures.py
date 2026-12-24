"""Synthetic Linux tests. Only creates files under TemporaryDirectory."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("installer", Path(__file__).with_name("install-linux.py"))
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(value)
    return path


def snapshot(root):
    return {str(p.relative_to(root)): (p.read_bytes(), p.stat().st_mode)
            for p in root.rglob("*") if p.is_file()}


class LinuxInstall(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.game = Path(tmp.name) / "Steam Library/OmegaStrikers"
        self.bundle = Path(tmp.name) / "Extracted"
        self.win = self.game / "OmegaStrikers/Binaries/Win64"
        self.paks = self.game / "OmegaStrikers/Content/Paks/LogicMods"
        self.mods = self.win / "Mods"
        self.party = self.mods / app.MOD
        self.config = put(self.mods / "mods.txt", b"\xef\xbb\xbfOSPlus : 1\r\nBPModLoaderMod : 1")
        self.config.chmod(0o640)
        self.chat = put(self.mods / "OSPlus/Scripts/chat.lua", b"original\r\n")
        put(self.win / "UE4SS.dll", b"fixture")
        put(self.win / "dwmapi.dll", b"proxy")
        put(self.game / app.STEAM_PATH, b"fixture")
        put(self.win / "OmegaStrikers-Win64-Shipping.exe", b"fixture")
        put(self.mods / "OSPlus/Scripts/main.lua", b"entry")
        put(self.mods / "BPModLoaderMod/Scripts/main.lua", b"loader")
        put(self.paks / "OSPlus.pak", b"base")
        keys = ["mod/Scripts/main.lua", "pak/Practice.pak", "shared/OSPlus/Scripts/chat.lua",
                "mod/native/party_practice_transport.exe"]
        shape = [[key, [app.digest(self.chat.read_bytes()) if key.startswith("shared/") else None]]
                 for key in keys]
        records = []
        for key, baseline in shape:
            put(self.bundle / key, b"payload")
            records.append(dict(path=key, baselineSha256=baseline[0], sha256=app.digest(b"payload")))
        self.manifest = put(self.bundle / "bundle-manifest.json", json.dumps(dict(
            bundle=app.MOD, schema=19, files=records, ue4ssSha256=app.digest(b"fixture"),
            gameExeSha256=app.digest(b"fixture"))).encode())
        fake = patch.multiple(app, GAME=app.digest(b"fixture"), DLL=app.digest(b"fixture"),
                              STEAM=app.digest(b"fixture"),
                              INVENTORY=app.digest(json.dumps(sorted(shape), separators=(",", ":")).encode()),
                              closed=lambda *args: None)
        fake.start()
        self.addCleanup(fake.stop)

    def call(self, action):
        app.run(self.game, self.bundle, action)

    def refusal(self, action="install"):
        before = snapshot(self.game)
        with self.assertRaises(ValueError):
            self.call(action)
        self.assertEqual(before, snapshot(self.game))

    def test_ambiguous_mod_entries(self):
        original = self.config.read_bytes()
        for line in (b"OSPlusParty Practice : 1", b"OSPlusPartyPractice:1:0",
                     b"Omega Strikers Explorer : 1", b"osplus:0"):
            self.config.write_bytes(original + b"\n" + line)
            self.refusal()

    def test_roundtrip(self):
        before = snapshot(self.game)
        self.call("check")
        self.assertEqual(before, snapshot(self.game))
        self.call("install")
        self.assertEqual(self.chat.read_bytes(), b"payload")
        self.assertTrue(self.config.read_bytes().endswith(b"\r\nOSPlusPartyPractice : 1\r\n"))
        self.assertEqual(self.config.stat().st_mode & 0o777, 0o640)
        self.assertEqual((self.party / "native/party_practice_transport.exe").stat().st_mode & 0o777, 0o755)
        self.call("verify")
        self.refusal()
        self.call("uninstall")
        self.assertFalse(self.party.exists())
        self.assertEqual(before, snapshot(self.game))

    def test_nested_layout_and_unrelated_edits(self):
        runtime = self.win / "ue4ss"
        runtime.mkdir()
        for path in (self.mods, self.win / "UE4SS.dll"):
            path.rename(runtime / path.name)
        txt = runtime / "Mods/mods.txt"
        txt.write_bytes(b"OSPlus:1\nBPModLoaderMod:1\n")
        self.call("install")
        extra = b"PersonalMod : 1\n"
        txt.write_bytes(txt.read_bytes() + extra)
        self.call("verify")
        self.call("uninstall")
        self.assertEqual(txt.read_bytes(), b"OSPlus:1\nBPModLoaderMod:1\n" + extra)

    def test_broken_bundle_and_invalid_path(self):
        src = self.bundle / "pak/Practice.pak"
        src.write_bytes(b"corrupted")
        self.refusal()
        src.write_bytes(b"payload")
        original = json.loads(self.manifest.read_bytes())
        for path in ("../outside", "mod/Scripts/main.lua"):
            parsed = dict(original)
            parsed["files"][1]["path"] = path
            self.manifest.write_text(json.dumps(parsed))
            self.refusal()

    def test_wrong_build_or_baseline(self):
        for path in (self.win / "UE4SS.dll", self.win / "OmegaStrikers-Win64-Shipping.exe",
                     self.game / app.STEAM_PATH, self.chat):
            before = path.read_bytes()
            path.write_bytes(b"updated")
            self.refusal()
            path.write_bytes(before)
        (self.win / "dwmapi.dll").unlink()
        self.refusal()

    def test_wine_process_names(self):
        self.assertTrue(app.is_game(b'wine\0"Z:\\Steam Library\\OmegaStrikers-Win64-Shipping.exe" -arg'))
        self.assertTrue(app.is_game(b'/path/party_practice_transport.EXE\0--dll\0'))
        self.assertTrue(app.is_game(b'OmegaStrikers.exe'))
        helper = b'wine\0"C:\\Program Files\\OSPlus\\sidecar\\OSPlus.exe"\0'
        self.assertFalse(app.is_game(helper))
        self.assertTrue(app.is_game(helper, True))
        self.assertFalse(app.is_game(b'notOmegaStrikers.exe\0/tmp/OmegaStrikers.exe.bak\0'))

    def test_sharing_upgrade_and_backup(self):
        base = put(self.mods / "OSPlus/sidecar/OSPlus.exe", b"old sidecar")
        base.chmod(0o755)
        cfg = put(base.parent / "config.json", b"custom")
        spec = json.loads(self.manifest.read_bytes())
        spec["schema"] = 20
        for key, default in (("mod/Scripts/practice_setup_share.lua", None), (app.SIDECAR, app.digest(base.read_bytes()))):
            put(self.bundle / key, b"new")
            spec["files"].append(dict(path=key, sha256=app.digest(b"new"), baselineSha256=default))
        self.manifest.write_text(json.dumps(spec))
        shape = sorted([r["path"], [r["baselineSha256"]]] for r in spec["files"])
        with patch.object(app, "SHARING_INVENTORY", app.digest(json.dumps(shape, separators=(",", ":")).encode())):
            before = snapshot(self.game)
            base.write_bytes(b"local edit")
            self.refusal()
            base.write_bytes(b"old sidecar")
            self.call("install")
            self.call("verify")
            self.assertEqual(base.read_bytes(), b"new")
            self.assertEqual(base.stat().st_mode & 0o777, 0o755)
            self.assertEqual(cfg.read_bytes(), b"custom")
            backup = self.party / ".restore/baseline-sidecar.bin"
            self.assertEqual(backup.read_bytes(), b"old sidecar")
            backup.write_bytes(b"broken")
            self.refusal("uninstall")
            backup.write_bytes(b"old sidecar")
            self.call("uninstall")
            self.assertEqual(before, snapshot(self.game))
            for target in (backup, self.config):
                normal_write = app.write

                def stop(path, *args):
                    if path == target:
                        raise SystemExit("simulated interruption")
                    normal_write(path, *args)

                with patch.object(app, "write", stop), self.assertRaises(SystemExit):
                    self.call("install")
                self.call("uninstall")
                self.assertEqual(before, snapshot(self.game))

    def test_unowned_or_wrong_case_paths(self):
        for path in (self.mods / "OmegaStrikersExplorer/enabled.txt", self.paks / "Practice.pak",
                     self.paks / "practice.pak"):
            put(path, b"keep")
            self.refusal()
            path.unlink()
        self.party.mkdir()
        self.refusal()

    def test_symlink(self):
        (self.paks / "Practice.pak").symlink_to(self.game / "other")
        self.refusal()
        self.assertFalse((self.game / "other").exists())

    def test_mod_entries(self):
        for lines in (b"OSPlus:0\nBPModLoaderMod:1", b"OSPlus:1\n", b"OSPlus:1\nBPModLoaderMod:1\nOSPlus:1",
                      b"OSPlus:1\nBPModLoaderMod:1\nOmegaStrikersExplorer:1",
                      b"OSPlus:1\nBPModLoaderMod:1\nOSPlusPartyPractice:0"):
            self.config.write_bytes(lines)
            self.refusal()

    def test_do_not_overwrite_changed_files(self):
        self.call("install")
        for path in (self.chat, self.party / "Scripts/main.lua", self.party / ".restore-linux.json", self.config):
            before = path.read_bytes()
            path.write_bytes(b"local edits")
            self.refusal("uninstall")
            self.refusal("verify")
            path.write_bytes(before)

    def test_interrupted_changes(self):
        for action in ("install", "uninstall"):
            before = snapshot(self.game)
            if action == "uninstall":
                self.call("install")
            normal_write = app.write

            def stop(path, *args):
                if path == self.paks / "Practice.pak":
                    raise SystemExit("simulated interruption")
                normal_write(path, *args)

            with patch.object(app, "write", stop), self.assertRaises(SystemExit):
                self.call(action)
            self.call("uninstall")
            self.assertEqual(before, snapshot(self.game))

    def test_rollback(self):
        for action in ("install", "uninstall"):
            if action == "uninstall":
                self.call("install")
            before = snapshot(self.game)
            normal_write = app.write

            def fail(path, *args):
                if path == self.paks / "Practice.pak":
                    raise OSError("simulated write failure")
                normal_write(path, *args)

            with patch.object(app, "write", fail), self.assertRaises(OSError):
                self.call(action)
            self.assertEqual(before, snapshot(self.game))


if __name__ == "__main__":
    unittest.main()
