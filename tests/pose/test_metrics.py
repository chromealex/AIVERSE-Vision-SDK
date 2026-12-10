import json
from pathlib import Path
import unittest
from metrics import joint_matches, score, summarize

BOX = dict(box=[0,0,100,100], points={"knee": [[10,50],[80,55]]})


class JointReview(unittest.TestCase):
    def test_reflection(self):
        self.assertEqual(summarize(score(BOX, {13:[80,55],14:[10,50]}))["correct"],2)

    def test_one_prediction_once(self):
        result = summarize(score(BOX, {13:[80,55]}))
        self.assertEqual((result["missing"],result["correct"],result["pck10"]),(1,1,.5))

    def test_occlusion_and_type(self):
        self.assertEqual(summarize(score(BOX, {15:[80,55]}))["missing"],2)
        self.assertEqual(summarize(score(BOX, {}))["pck10"],0)

    def test_exact_boundary_and_error(self):
        result = summarize(score(BOX, {13:[20,50],14:[91,55]}))
        self.assertEqual((result["correct"],result["outside"],result["missing"]),(1,1,0))

    def test_unscorable(self):
        self.assertIsNone(summarize([])["pck10"])
        self.assertIsNone(summarize([])["median_pixel_error"])

    def test_invalid(self):
        with self.assertRaises(ValueError):
            joint_matches([[0,0]]*3,[],5)
        with self.assertRaises(ValueError):
            score(dict(box=[0,0,10,10],points={"unknown":[[5,5]]}),{})

    def test_reference(self):
        refs=json.loads(Path(__file__).with_name("reference.json").read_text())
        self.assertEqual(len({(r['clip'],r['frame']) for r in refs}),11)
        self.assertEqual(sum(not row['points'] for row in refs),2)
        self.assertEqual(sum(len(score(r,{})) for r in refs),sum(len(p) for r in refs for p in r['points'].values()))

    def test_stricter_tolerance(self):
        actual = summarize(score(BOX, {13:[15,50],14:[88,55]}))
        self.assertEqual((actual["pck05"],actual["pck10"]),(.5,1.0))

    def test_match_does_not_duplicate_one_pose(self):
        from evaluate import associate
        self.assertEqual(associate([BOX,BOX],[{5:(20,20)}]),[{5:(20,20)},{}])
