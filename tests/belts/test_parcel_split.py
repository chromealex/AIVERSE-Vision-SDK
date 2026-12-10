"""Small synthetic archive manifests, without dataset or model dependencies."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from parcel_split import frames


class SplitTests(unittest.TestCase):
    def setUp(self):
        self.test = [f'images/test/{i}.jpg' for i in range(292)]
        self.train = [f'images/val/{i}_count_wugu_x.jpg' for i in range(120)]
        self.dev = [f'images/val/{i}_wugu20230215_x.jpg' for i in range(147)]
        self.entries = self.train + self.dev + self.test

    def test_disjoint_sorted_manifests(self):
        self.assertEqual(frames(reversed(self.entries)), sorted(self.test))
        self.assertEqual(frames(self.entries, True), sorted(self.dev))

    def test_reject_duplicate_and_unexpected_groups(self):
        for group in (self.test, self.dev, self.train):
            invalid = self.entries.copy()
            invalid[invalid.index(group[0])] = group[1]
            with self.assertRaises(ValueError):
                frames(invalid, group is not self.test)
        with self.assertRaises(ValueError):
            frames(self.entries[1:] + ['images/val/other.jpg'], True)

    def test_refuse_mixed_or_reordered_outputs_before_decoding(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            archive = root / 'sample.zip'
            with zipfile.ZipFile(archive, 'w') as z:
                for name in self.entries:
                    z.writestr(name, b'')
            for script, names, error in [
                ('package-seg.py', self.test, 'separate output directory'),
                ('mask-data.py', sorted(self.dev, reverse=True), 'frame order'),
            ]:
                manifest = root / 'names.json'
                manifest.write_text(json.dumps(names))
                run = subprocess.run([sys.executable, '-B', Path(__file__).with_name(script),
                                      archive, root, '--development'], capture_output=True, text=True)
                self.assertNotEqual(run.returncode, 0)
                self.assertIn(error, run.stderr)
                self.assertEqual(json.loads(manifest.read_text()), names)
                self.assertFalse((root / 'test.rgb').exists())
                self.assertFalse((root / 'polygons.json').exists())
