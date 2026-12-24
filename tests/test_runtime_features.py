import json
from pathlib import Path
import tempfile
import unittest
from runtime_features import (ProbeResult, RestartBudget, best_strategy, diagnose,
                              save_profiles, load_profiles, backup_settings, restore_settings,
                              load_history, record_history, decode_native_info)

class RuntimeFeaturesTests(unittest.TestCase):
    def test_best_strategy(self):
        self.assertEqual(best_strategy([('a', ProbeResult(403, 1)), ('b', ProbeResult(200, 30)), ('c', ProbeResult(200, 10))]), 'c')
        self.assertIsNone(best_strategy([('a', ProbeResult(None, None, 'timeout'))]))

    def test_restart_budget(self):
        budget = RestartBudget(2, 60)
        self.assertTrue(budget.permit(0))
        self.assertTrue(budget.permit(1))
        self.assertFalse(budget.permit(2))
        self.assertTrue(budget.permit(60))

    def test_diagnostics(self):
        self.assertIn('Lua', diagnose("desync function 'wssize_first_retry' does not exist"))
        self.assertIn('параметр', diagnose('Код: 87.'))

    def test_profiles(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'profiles.json'
            save_profiles(path, {'Discord': 'general.bat'}, {'general.bat'})
            self.assertEqual(load_profiles(path, {'general.bat'}), {'Discord': 'general.bat'})
            self.assertEqual(load_profiles(path, set()), {})
            with self.assertRaises(ValueError):
                save_profiles(path, {'Discord': 'arbitrary.bat'}, {'general.bat'})

    def test_backup_restore(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            config = root / 'settings.json'
            backup = root / 'backup.json'
            config.write_text('old', encoding='utf-8')
            with self.assertRaises(ValueError):
                backup_settings(config, {'settings': config})
            backup_settings(backup, {'settings': config})
            config.write_text('new', encoding='utf-8')
            restore_settings(backup, {'settings': config})
            self.assertEqual(config.read_text(encoding='utf-8'), 'old')
            backup.write_text(json.dumps({'schema': 1, 'files': {'../evil': 'x'}}), encoding='utf-8')
            with self.assertRaises(ValueError):
                restore_settings(backup, {'settings': config})
            self.assertEqual(config.read_text(encoding='utf-8'), 'old')

    def test_native_identity(self):
        info = {'engine': 'winws2', 'fork': 'Kitsune', 'build': '3.7.0-dev.2',
                'upstream_version': 'v1.0.7', 'upstream_commit': '038c97e5819df10f8e8c22a2f1fffe57f2f7379b'}
        self.assertIn('038c97e', decode_native_info(json.dumps(info)))
        with self.assertRaises(ValueError):
            decode_native_info('{}')

    def test_history_bounded(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'history.json'
            for i in range(110):
                record_history(path, f'event {i}')
            records = load_history(path)
            self.assertEqual(len(records), 100)
            self.assertEqual(records[0]['event'], 'event 10')
            self.assertEqual(records[-1]['event'], 'event 109')

    def test_restore_rejects_invalid_json_before_writing(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            prefs = root / 'preferences.json'
            prefs.write_text('{}', encoding='utf-8')
            backup = root / 'backup.json'
            backup.write_text(json.dumps({'schema': 1, 'files': {'preferences': 'invalid-json'}}), encoding='utf-8')
            with self.assertRaises(ValueError):
                restore_settings(backup, {'preferences': prefs})
            self.assertEqual(prefs.read_text(), '{}')
