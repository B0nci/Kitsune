import json
from pathlib import Path
import tempfile
import unittest

from collect_runtime_notices import collect


class RuntimeNoticeTests(unittest.TestCase):
    def test_inventory_and_path_containment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base = root / 'site'
            base.mkdir()
            (base / 'LICENSE.txt').write_text('test license', encoding='utf-8')
            (root / 'LICENSE.txt').write_text('outside', encoding='utf-8')
            (base / 'unrelated.txt').write_text('unrelated', encoding='utf-8')

            class FakeDistribution:
                metadata = {'Name': 'Demo', 'License-Expression': 'MIT'}
                version = '1.0'
                files = [Path('LICENSE.txt'), Path('../LICENSE.txt'), Path('unrelated.txt')]

                def locate_file(self, relative):
                    return base / relative

            destination = root / 'out'
            collect(destination, [FakeDistribution()])
            records = json.loads((destination / 'inventory.json').read_text(encoding='utf-8'))
            self.assertEqual(records['distributions'][0]['version'], '1.0')
            notices = records['distributions'][0]['notices']
            self.assertEqual(len(notices), 1)
            self.assertEqual((destination / notices[0]).read_text(encoding='utf-8'), 'test license')


if __name__ == '__main__':
    unittest.main()
