"""Regression check for machine-generated files accidentally tracked in Git."""
from pathlib import Path
import re
import subprocess
import unittest


class RepositoryHygieneTests(unittest.TestCase):
    def test_no_installed_local_state_tracked(self):
        root = Path(__file__).resolve().parents[1]
        if not (root / '.git').exists():
            self.skipTest('No Git checkout')
        paths = subprocess.check_output(['git', 'ls-files', '-z'], cwd=root).decode('utf-8').split('\0')
        unsafe = []
        for path in paths:
            name = Path(path).name.casefold()
            if name in {'kitsune.ini', 'preferences.json', 'profiles.json', 'service-history.json', 'user-rules.txt', 'user-strategy-rules.json', 'user-domains.txt', 'user-ips.txt'} or re.fullmatch(r'unins\d+\.(dat|exe|msg)', name):
                unsafe.append(path)
        self.assertEqual(unsafe, [], 'Machine-specific installed files must not be tracked')


if __name__ == '__main__':
    unittest.main()

