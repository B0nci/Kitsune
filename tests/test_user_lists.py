import os
import json
from pathlib import Path
import tempfile
import unittest

import user_lists
from runtime_features import backup_settings, restore_settings
from strategy_catalog import STRATEGY_COMMANDS


class UserListsTests(unittest.TestCase):
    def test_normalize(self):
        for text, expected in {
            'HTTPS://Example.COM/video?x=1': ('domain', 'example.com'),
            'https://www.youtube.com/watch?v=example&feature=share#t=1': ('domain', 'www.youtube.com'),
            'тест.example': ('domain', 'xn--e1aybc.example'),
            '192.0.2.1': ('ip', '192.0.2.1'),
            '2001:0db8::1': ('ip', '2001:db8::1'),
            '192.0.2.0/24': ('ip', '192.0.2.0/24'),
            '2001:db8::/32': ('ip', '2001:db8::/32'),
        }.items():
            self.assertEqual(user_lists.normalize(text), expected)
        for text in ['--lua-init=evil', 'a', '999.1.1.1', '*.example.com',
                     'user@example.com', '192.0.2.9/24', 'https://x:y@example.com',
                     'file:///example.com', 'fe80::1%12', 'example.com:443', 'example.com"']:
            with self.subTest(text=text), self.assertRaises(ValueError):
                user_lists.normalize(text)

    def test_persistence(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            entries = user_lists.parse('# comment\nExample.com\nexample.com\n192.0.2.1\n')
            self.assertEqual(len(entries), 2)
            self.assertEqual(user_lists.load(directory), [])
            user_lists.save(directory, entries)
            self.assertEqual(user_lists.load(directory), entries)
            user_lists.save(directory, [])
            self.assertEqual(user_lists.load(directory), [])

    def test_browse_large_lists_and_filters(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            lists = root / 'engine' / 'lists'
            lists.mkdir(parents=True)
            data = {
                'list-general.txt': 'alpha.example\n# ignored\n',
                'list-google.txt': 'youtube.com\n',
                'list-exclude.txt': 'blocked.example\n',
                'ipset-all.txt': ''.join(f'2001:db8::{i:x}\n' for i in range(25000)),
                'ipset-exclude.txt': '',
            }
            for name, value in data.items():
                (lists / name).write_text(value, encoding='utf-8')
            profile = next(iter(STRATEGY_COMMANDS))
            user_lists.save_scope(root / 'data', None, user_lists.parse('my.example'))
            user_lists.save_scope(root / 'data', profile, user_lists.parse('scoped.example'))
            args = (root / 'engine', root / 'data')
            page = user_lists.browse_page(*args, source='ipset-all.txt')
            self.assertEqual(len(page.rows), 300)
            self.assertEqual(page.total, 25000)
            self.assertEqual(page.rows[0].value, '2001:db8::0')
            page = user_lists.browse_page(*args, source='ipset-all.txt', offset=24900)
            self.assertEqual(len(page.rows), 100)
            self.assertEqual(page.total, 25000)
            self.assertEqual(page.rows[-1].value, f'2001:db8::{24999:x}')
            page = user_lists.browse_page(*args, query='YouTube')
            self.assertEqual([(r.value, r.source) for r in page.rows], [('youtube.com', 'list-google.txt')])
            page = user_lists.browse_page(*args, query='blocked.example')
            self.assertTrue(page.rows[0].excluded)
            page = user_lists.browse_page(*args, query='scoped.example')
            self.assertEqual(page.rows[0].source, user_lists.profile_source(profile))
            page = user_lists.browse_page(*args, query='discord.media')
            self.assertEqual(page.rows[0].source, user_lists.INLINE_SOURCE)
            cancelled = iter([False] * 8 + [True])
            self.assertIsNone(user_lists.browse_page(*args, source='ipset-all.txt',
                                                     cancelled=lambda: next(cancelled)))
            self.assertEqual({p.name: p.read_text() for p in lists.iterdir()}, data)

    def test_connected_lookup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            lists = root / 'engine' / 'lists'
            lists.mkdir(parents=True)
            data = {
                'list-general.txt': 'notyoutube.com\n# youtube.com\nparent.example\n',
                'list-google.txt': 'YouTube.COM\n*.wild.example\n',
                'list-exclude.txt': 'excluded.example\n',
                'ipset-all.txt': '192.0.2.0/24\n2001:db8::/32\n',
                'ipset-exclude.txt': '192.0.2.9\n',
            }
            for name, value in data.items():
                (lists / name).write_text(value, encoding='utf-8')
            entries = user_lists.parse('https://youtube.com/watch\nchild.parent.example\n'
                                       'wild.example\nx.wild.example\n192.0.2.9\n'
                                       '198.51.100.1\n2001:db8:1::/48\nexcluded.example\n')
            found, unavailable = user_lists.lookup_existing(root / 'engine', root / 'data', entries)
            self.assertEqual(unavailable, [])
            self.assertEqual([x.source for x in found[('domain', 'youtube.com')]], ['list-google.txt'])
            self.assertEqual(found[('domain', 'child.parent.example')][0].value, 'parent.example')
            self.assertNotIn(('domain', 'wild.example'), found)
            self.assertIn(('domain', 'x.wild.example'), found)
            self.assertEqual({x.source for x in found[('ip', '192.0.2.9')]},
                             {'ipset-all.txt', 'ipset-exclude.txt'})
            self.assertTrue(any(x.excluded for x in found[('ip', '192.0.2.9')]))
            self.assertNotIn(('ip', '198.51.100.1'), found)
            self.assertIn(('ip', '2001:db8:1::/48'), found)
            self.assertTrue(found[('domain', 'excluded.example')][0].excluded)
            self.assertEqual({p.name: p.read_text() for p in lists.iterdir()}, data)
            self.assertFalse((root / 'data').exists())

    def test_lookup_other_scopes_and_unavailable(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            first, second = list(STRATEGY_COMMANDS)[:2]
            rule = user_lists.parse('existing.example')
            user_lists.save_scope(root, None, rule)
            user_lists.save_scope(root, second, rule)
            matches, unavailable = user_lists.lookup_existing(root / 'missing', root, rule, first)
            self.assertEqual(matches[rule[0]][0].source, 'Общий список Kitsune')
            self.assertIn('list-general.txt', unavailable)
            matches, _ = user_lists.lookup_existing(root / 'missing', root, rule)
            self.assertEqual(matches[rule[0]][0].source, second + ' (Мои адреса)')

    def test_strategy_scopes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            first, second = list(STRATEGY_COMMANDS)[:2]
            common = user_lists.parse('example.com\n192.0.2.1')
            scope = user_lists.parse('example.com\nonly-first.example\n2001:db8::/32')
            user_lists.save_scope(root, None, common)
            user_lists.save_scope(root, first, scope)
            self.assertEqual(user_lists.load_scope(root), common)
            self.assertEqual(user_lists.load_scope(root, first), scope)
            self.assertEqual(user_lists.effective_entries(root, first),
                             user_lists.parse('example.com\n192.0.2.1\nonly-first.example\n2001:db8::/32'))
            self.assertEqual(user_lists.effective_entries(root, second), common)
            with self.assertRaises(ValueError):
                user_lists.save_scope(root, 'unknown.bat', scope)
            user_lists.save_scope(root, first, [])
            self.assertEqual(user_lists.effective_entries(root, first), common)
            self.assertEqual(user_lists.load_profiles(root), {})

    def test_scope_limit_atomic(self):
        with tempfile.TemporaryDirectory() as folder:
            from unittest.mock import patch
            root = Path(folder)
            name = next(iter(STRATEGY_COMMANDS))
            user_lists.save_scope(root, None, user_lists.parse('common.example'))
            with patch.object(user_lists, 'MAX_RULES', 2):
                user_lists.save_scope(root, name, user_lists.parse('specific.example'))
                with self.assertRaises(ValueError):
                    user_lists.save_scope(root, None, user_lists.parse('a.example\nb.example'))
                self.assertEqual(user_lists.load_scope(root), user_lists.parse('common.example'))
                self.assertEqual(user_lists.load_scope(root, name), user_lists.parse('specific.example'))

    def test_profiles_backup_restore(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            name = next(iter(STRATEGY_COMMANDS))
            files = {'user_rules': root / user_lists.RULES_NAME,
                     'user_strategy_rules': root / user_lists.PROFILES_NAME}
            common = user_lists.parse('common.example')
            specific = user_lists.parse('specific.example')
            user_lists.save_scope(root, None, common)
            user_lists.save_scope(root, name, specific)
            backup = root / 'backup.json'
            backup_settings(backup, files)
            user_lists.save_scope(root, name, [])
            restore_settings(backup, files)
            self.assertEqual(user_lists.effective_entries(root, name), common + specific)
            backup.write_text(json.dumps({'schema': 1, 'files': {
                'user_rules': 'replacement.example',
                'user_strategy_rules': '{"bad.bat": "--invalid"}'}}))
            with self.assertRaises(ValueError):
                restore_settings(backup, files)
            self.assertEqual(user_lists.load_scope(root), common)
            self.assertEqual(user_lists.load_scope(root, name), specific)
            # Old backups have no strategy rules: leave current profiles intact.
            backup.write_text(json.dumps({'schema': 1, 'files': {'user_rules': 'new.example'}}))
            restore_settings(backup, files)
            self.assertEqual(user_lists.load_scope(root, name), specific)

    def test_backup_restore(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = {'user_rules': root / user_lists.RULES_NAME}
            backup = root / 'backup.json'
            entries = user_lists.parse('example.com\n192.0.2.0/24')
            user_lists.save(root, entries)
            backup_settings(backup, files)
            user_lists.save(root, [])
            restore_settings(backup, files)
            self.assertEqual(user_lists.load(root), entries)
            backup.write_text(json.dumps({'schema': 1, 'files': {'user_rules': '--invalid'}}))
            with self.assertRaises(ValueError):
                restore_settings(backup, files)
            self.assertEqual(user_lists.load(root), entries)

    def test_all_strategies(self):
        with tempfile.TemporaryDirectory(prefix='Kitsune list test ') as folder:
            root = Path(folder)
            engine = root / 'engine'
            directory = root / 'user data'
            (engine / 'lists').mkdir(parents=True)
            base = engine / 'lists' / 'list-general-user.txt'
            base.write_bytes(b'unchanged')
            entries = user_lists.parse('example.com\n192.0.2.1\n2001:db8::/32\n')
            for name, template in STRATEGY_COMMANDS.items():
                with self.subTest(name=name):
                    command = template.replace('%LISTS%', str(engine / 'lists') + os.sep)
                    output = user_lists.attach_command(command, engine, directory, entries)
                    self.assertEqual(output.count(f'--hostlist="{directory / user_lists.DOMAINS_NAME}"'), 2)
                    self.assertEqual(output.count(f'--ipset="{directory / user_lists.IPS_NAME}"'),
                                     command.count('--ipset='))
                    self.assertEqual(user_lists.attach_command(command, engine, directory, []), command)
                    self.assertEqual(base.read_bytes(), b'unchanged')
            self.assertEqual((directory / user_lists.DOMAINS_NAME).read_text(), 'example.com\n')
            self.assertEqual((directory / user_lists.IPS_NAME).read_text(), '192.0.2.1\n2001:db8::/32\n')

    def test_missing_strategy_target(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                user_lists.attach_command('--other', Path(folder), Path(folder),
                                          user_lists.parse('example.com'))


if __name__ == '__main__':
    unittest.main()
