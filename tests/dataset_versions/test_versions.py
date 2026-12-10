"""Run python3 -B -m unittest discover -s tests/dataset_versions."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import versions as v


class Versions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.a = self.fixture("A")
        self.b = self.fixture("B")
        self.record(self.a)
        self.record(self.b, self.a)

    def fixture(self, name):
        root = self.root / name
        root.mkdir()
        (root / "head.pt").write_bytes(name.encode())
        (root / "aux.pt").write_bytes(b"aux")
        (root / "labels.json").write_text('{"frame": []}')
        (root / "score.json").write_text('{"summary":{"expected":0,"recall":null},"frames":[]}')
        return root

    def record(self, root, previous=None, model="parcel", rev=None):
        return v.record(root, model, rev or root.name, ["head.pt", "aux.pt"],
                        "labels.json", "score.json", previous)

    def tree(self):
        return {p: p.read_bytes() for p in self.root.glob("*/*")}

    def test_cli_dry_run_changes_nothing(self):
        before = self.tree()
        result = subprocess.check_output([sys.executable, "-B", v.__file__,
                                          "check-rollback", self.b, self.a])
        plan = json.loads(result)
        self.assertTrue(plan["dry_run"] and plan["same_labels"])
        self.assertEqual((plan["current"], plan["target"]), ("B", "A"))
        self.assertEqual(before, self.tree())

    def test_changed_evaluation_set_is_visible(self):
        c = self.fixture("C")
        (c / "labels.json").write_text('{"another": []}')
        (c / "score.json").write_text('{"pck10": 0.75}')
        self.record(c, self.b)
        self.assertFalse(v.check_rollback(c, self.b)["same_labels"])

    def test_tampering_on_either_side_fails_closed(self):
        for path, data in self.tree().items():
            with self.subTest(path=path):
                path.write_bytes(data.replace(b"null", b"0") if path.suffix == ".json"
                                 and b"null" in data else data + b" ")
                with self.assertRaises(ValueError):
                    v.check_rollback(self.b, self.a)
                path.write_bytes(data)

    def test_forged_predecessor_with_same_revision(self):
        fake = self.fixture("fake")
        self.record(fake, rev="A")
        with self.assertRaisesRegex(ValueError, "predecessor"):
            v.check_rollback(self.b, fake)

    def test_missing_and_mismatched_history(self):
        c = self.fixture("C")
        for kwargs in (dict(model="other"), dict(rev="B")):
            with self.assertRaises(ValueError):
                self.record(c, self.b, **kwargs)
        with self.assertRaises(ValueError):
            v.check_rollback(self.a, self.b)
        with self.assertRaises(FileExistsError):
            self.record(self.b)
        self.assertFalse((c / v.MANIFEST).exists())

    def test_changed_weight_set_or_missing_file(self):
        c = self.fixture("C")
        with self.assertRaisesRegex(ValueError, "weight filenames"):
            v.record(c, "parcel", "C", ["head.pt"], "labels.json", "score.json", self.b)
        (self.a / "aux.pt").unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            v.check_rollback(self.b, self.a)

    def test_reject_unsafe_paths_and_nonfinite_metrics(self):
        c = self.fixture("C")
        for unsafe in ("../A/head.pt", str(self.a / "head.pt"), "missing.pt"):
            with self.assertRaises(ValueError):
                v.record(c, "parcel", "C", [unsafe], "labels.json", "score.json")
        (c / "link.pt").symlink_to(self.a / "head.pt")
        with self.assertRaises(ValueError):
            v.record(c, "parcel", "C", ["link.pt"], "labels.json", "score.json")
        for invalid in ("{}", '{"recall":NaN}', '{"recall":1e999}', '{"recall":true}'):
            (c / "score.json").write_text(invalid)
            with self.assertRaises(ValueError):
                self.record(c)
        self.assertFalse((c / v.MANIFEST).exists())


if __name__ == "__main__":
    unittest.main()
