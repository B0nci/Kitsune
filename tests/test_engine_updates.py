import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile
import engine_core
import engine_updates as updates

def fake_pe(value, machine=b'\x64\x86'):
    header = bytearray(64)
    header[:2] = b'MZ'
    header[60:64] = (64).to_bytes(4, 'little')
    return bytes(header) + b'PE\x00\x00' + machine + value

class EngineUpdateTests(unittest.TestCase):
    def fixture(self, root, value):
        for name in engine_core.REQUIRED:
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(fake_pe(value) if target.suffix in ('.exe', '.dll', '.sys') else value)
        (root / 'utils').mkdir(exist_ok=True)
        (root / 'lua' / 'blobs.lua').write_text('local blobs = {\n  test = "test.bin",\n}\n', encoding='utf-8')
        (root / 'bin' / 'test.bin').write_bytes(value)

    def test_update_and_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.fixture(root / 'engine', b'old')
            self.fixture(root / 'new', b'new')
            settings = root / 'engine' / 'utils' / 'youtube_ws.enabled'
            settings.write_text('mode=disabled', encoding='utf-8')
            archive = root / 'new.zip'
            with zipfile.ZipFile(archive, 'w') as z:
                for path in (root / 'new').rglob('*'):
                    if path.is_file():
                        z.write(path, path.relative_to(root / 'new'))
                z.writestr('utils/', '')
            sha = hashlib.sha256(archive.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                updates.install_update(root, archive, '0' * 64)
            self.assertEqual((root / 'engine/bin/winws2.exe').read_bytes(), fake_pe(b'old'))
            updates.install_update(root, archive, sha)
            self.assertEqual((root / 'engine/bin/winws2.exe').read_bytes(), fake_pe(b'new'))
            self.assertTrue(updates.verify_engine_integrity(root / "engine"))
            self.assertEqual(settings.read_text(), 'mode=disabled')
            updates.rollback(root)
            self.assertEqual((root / 'engine/bin/winws2.exe').read_bytes(), fake_pe(b'old'))

    def test_integrity_blocks_recovery_of_modified_backup(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            previous = root / '.kitsune-engine-previous'
            self.fixture(previous, b'old')
            updates.write_engine_integrity(previous)
            self.assertTrue(updates.verify_engine_integrity(previous))
            (previous / 'lists/list-general.txt').write_text('custom', encoding='utf-8')
            self.assertTrue(updates.verify_engine_integrity(previous))
            (previous / 'bin/winws2.exe').write_bytes(fake_pe(b'changed'))
            with self.assertRaisesRegex(ValueError, 'winws2.exe'):
                updates.recover_interrupted_update(root)
            self.assertTrue(previous.is_dir())
            self.assertFalse((root / 'engine').exists())

    def test_unsafe_archive(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name in ('../escape', 'bin/../escape', 'bin/CON.exe', 'bin/evil:ads', 'bin\\evil.exe'):
                with self.subTest(name=name):
                    archive = root / 'unsafe.zip'
                    with zipfile.ZipFile(archive, 'w') as z:
                        info = zipfile.ZipInfo(name)
                        info.filename = name  # Keep the raw name even on Windows.
                        z.writestr(info, 'bad')
                    with self.assertRaises(ValueError):
                        updates.extract_checked(archive, root / 'stage')

    def test_interrupted_install_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.fixture(root / '.kitsune-engine-previous', b'old')
            self.assertTrue(updates.recover_interrupted_update(root))
            self.assertEqual((root / 'engine/bin/winws2.exe').read_bytes(), fake_pe(b'old'))
            self.assertFalse((root / '.kitsune-engine-previous').exists())

    def test_interrupted_rollback_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.fixture(root / '.kitsune-engine-swap', b'current')
            self.fixture(root / '.kitsune-engine-previous', b'old')
            self.assertTrue(updates.recover_interrupted_update(root))
            self.assertEqual((root / 'engine/bin/winws2.exe').read_bytes(), fake_pe(b'current'))
            self.assertEqual((root / '.kitsune-engine-previous/bin/winws2.exe').read_bytes(), fake_pe(b'old'))
            (root / '.kitsune-engine-previous').rename(root / '.kitsune-engine-swap')
            self.assertTrue(updates.recover_interrupted_update(root))
            self.assertEqual((root / '.kitsune-engine-previous/bin/winws2.exe').read_bytes(), fake_pe(b'old'))
            self.assertFalse((root / '.kitsune-engine-swap').exists())

    def test_ambiguous_interruption_is_not_modified(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name in ('engine', '.kitsune-engine-previous', '.kitsune-engine-swap'):
                self.fixture(root / name, name.encode())
            with self.assertRaises(ValueError):
                updates.recover_interrupted_update(root)
            for name in ('engine', '.kitsune-engine-previous', '.kitsune-engine-swap'):
                self.assertEqual((root / name / 'bin/winws2.exe').read_bytes(), fake_pe(name.encode()))

    def test_x86_candidate_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.fixture(root / 'engine', b'old')
            self.fixture(root / 'new', b'new')
            (root / 'new/bin/winws2.exe').write_bytes(fake_pe(b'new', b'\x4c\x01'))
            archive = root / 'new.zip'
            with zipfile.ZipFile(archive, 'w') as z:
                for path in (root / 'new').rglob('*'):
                    if path.is_file():
                        z.write(path, path.relative_to(root / 'new'))
                z.writestr('utils/', '')
            sha = hashlib.sha256(archive.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, 'Windows x64'):
                updates.install_update(root, archive, sha)
            self.assertEqual((root / 'engine/bin/winws2.exe').read_bytes(), fake_pe(b'old'))
            self.assertFalse((root / '.kitsune-engine-previous').exists())
