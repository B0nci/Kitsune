import tempfile
import unittest
from pathlib import Path
import engine_core as core
from strategy_catalog import STRATEGY_COMMANDS

class CoreTests(unittest.TestCase):
    def fixture(self, root):
        for name in core.REQUIRED:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'test')
        (root / 'utils').mkdir()
        (root / 'lua' / 'blobs.lua').write_text('local blobs = {\n  test = "test.bin",\n}\n', encoding='utf-8')
        (root / 'bin' / 'test.bin').write_bytes(b'test')

    def test_preflight(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.fixture(root)
            self.assertEqual(core.check_engine(root), 1)

    def test_missing_blob(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.fixture(root)
            (root / 'bin' / 'test.bin').unlink()
            with self.assertRaises(OSError):
                core.check_engine(root)

    def test_config(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'utils').mkdir()
            for game in core.GAME_MODES:
                for ws in core.WS_MODES:
                    core.save_config(root, game, '1000-2000', '3000', ws)
                    cfg = core.load_config(root)
                    self.assertEqual(cfg['game_mode'], game)
                    self.assertEqual(cfg['ws_mode'], ws)

    def test_youtube_ws_lua_init(self):
        with tempfile.TemporaryDirectory(prefix="Kitsune test ") as d:
            root = Path(d)
            self.fixture(root)
            for ws in core.WS_MODES:
                core.save_config(root, "disabled", "1000", "3000", ws)
                values = core.prepare_config(root)
                options = values["youtubewsoptions"]
                if ws == "disabled":
                    self.assertEqual(options, "")
                    self.assertEqual(values["youtubewsprofile"], "")
                    continue
                for script in ("wssize-compensate.lua", "wssize-retry.lua"):
                    self.assertIn(f'--lua-init=@"{(root / "lua" / script).resolve()}"', options)
                self.assertIn("--wf-tcp-empty=1", options)
                self.assertIn("--ipcache-hostname=1", options)
                self.assertIn("--lua-desync=wssize_first_retry", values["youtubewsprofile"])
                self.assertEqual("--blob=gz:0x00000000" in options, ws == "ws-fake")
        for command in STRATEGY_COMMANDS.values():
            self.assertLess(command.index("%YoutubeWSOptions%"), command.index("%YoutubeWSProfile%"))

    def test_invalid_ranges(self):
        for value in ('0', '65536', '500-1', '1,', ''):
            with self.assertRaises(ValueError):
                core.normalize_range(value)

    def test_catalogue(self):
        self.assertEqual(len(STRATEGY_COMMANDS), 24)

if __name__ == '__main__':
    unittest.main()
