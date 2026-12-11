from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from mall_review import assign, excerpt_frames, measure, references, run_clip


def label(x, width=20):
    return {'box':[x,0,x+width,40], 'points':{'shoulder':[(x+8,12),(x+12,12)]}}


class MallReviewTests(TestCase):
    def test_overlapping_people_cannot_share_a_prediction(self):
        rows = [label(0,40),label(10)]
        a, b = {5:(20,12)}, {5:(4,12)}
        self.assertEqual(assign(rows,[a,b]),{0:1,1:0})
        self.assertEqual(measure(rows,[a])['matched'],1)
        self.assertEqual(measure(rows,[a])['complete'],0)
        self.assertEqual(measure(rows,[b,a])['complete'],1)

    def test_missing_person_counts_against_shoulders(self):
        row = measure([label(0),label(80)], [{5:(8,12),6:(12,16)}, {5:(50,12)}])
        self.assertEqual((row['matched'],row['missed'],row['unmatched']), (1,1,1))
        self.assertEqual((row['shoulders'],row['hits'],row['strict'],row['missing']), (4,2,1,2))
        self.assertEqual(measure([], [{5:(5,6)}])['unmatched'],1)

    def test_omit_groups_and_hidden_joints(self):
        with TemporaryDirectory() as directory:
            p = Path(directory)/'data.xml'
            frames = ''.join(f'<frame number="{i}"/>' for i in range(12))
            p.write_text('<dataset name="mall">'+frames+"""
            <frame number="12"><objectlist><object><box xc="10" yc="20" w="20" h="40"/>
            <body><shoulders><left evaluation="1" occluded="no" xc="8" yc="12"/>
            <right evaluation="1" occluded="yes" xc="12" yc="12"/></shoulders></body>
            </object></objectlist><grouplist><group/></grouplist></frame></dataset>""")
            self.assertEqual(references(p,'mall',13)[12], [
                dict(box=[0,0,20,40],points={'shoulder':[(8,12)]})])
            with self.assertRaises(ValueError):
                references(p,'other',13)
            with self.assertRaises(ValueError):
                references(p,'mall',14)

    def test_excerpt_frame_numbers_and_short_input(self):
        with TemporaryDirectory() as directory:
            video = Path(directory) / 'frames.mkv'
            raw = b''.join(bytes([n, 0, 0]) * (384*288) for n in range(8))
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'rawvideo', '-s', '384x288',
                            '-pix_fmt', 'rgb24', '-i', '-', '-c:v', 'ffv1', str(video)],
                           input=raw, check=True)
            selected = [(i, f.getpixel((0, 0))) for i, f in excerpt_frames(video, range(1, 8, 3))]
            self.assertEqual(selected, [(1, (1, 0, 0)), (4, (4, 0, 0)), (7, (7, 0, 0))])
            with self.assertRaisesRegex(ValueError, 'frame 9'):
                list(excerpt_frames(video, range(7, 10, 2)))

    def test_incomplete_video_rejected(self):
        with patch('mall_review.references',return_value={12:[]}), patch('mall_review.samples',return_value=[]):
            with self.assertRaisesRegex(ValueError,'Incomplete'):
                run_clip(Path('.'),'clip','xml',13,None)

    def test_isolated_triplets_do_not_bridge_one_second_gaps(self):
        from test_small_poses import body
        refs = {12:[],37:[]}
        images = [(n,None) for n in (10,12,14,35,37,39)]
        proposals = [(0,.45,body())]
        detections = [([],[]),([],proposals),([body()],[]),([],[]),([],proposals),([],[])]
        with patch('mall_review.references',return_value=refs), patch('mall_review.samples',return_value=images), \
             patch('mall_review.detect',side_effect=detections):
            result = run_clip(Path('.'),'clip','xml',50,None)
        self.assertEqual(result['processed'],6)
        self.assertEqual(result['frames'][12]['confirmed']['predicted'],1)
        self.assertEqual(result['frames'][37]['confirmed']['predicted'],0)

    def test_larger_tiles_can_keep_a_full_torso_in_low_resolution_video(self):
        from PIL import Image
        from test_small_poses import body
        import tile_review
        def batch(parts, pool):
            return [[(.90,body(scale=2),[])]] + [[] for _ in parts[1:]]
        with patch.object(tile_review,'batch_estimate',batch), \
             patch.object(tile_review,'supported',return_value=True,create=True):
            image = Image.new('RGB',(384,288))
            self.assertEqual(tile_review.expanded(image, [], .40)[0],[])
            self.assertEqual(tile_review.expanded(image, [], .40, larger_poses=True)[0],[body(scale=2)])

    def test_rounding_keeps_original_shoulders_and_tolerance(self):
        row = dict(box=[0, 0, 20.5, 40], points={'shoulder':[(21,10)]})
        with self.assertRaisesRegex(ValueError, 'outside'):
            measure([row], [])
        result = measure([row], [{5:(17,10)}], half_pixel=True)
        self.assertEqual((result['shoulders'], result['hits'], result['strict']), (1,1,0))
        row['points']['shoulder'] = [(22,10)]
        with self.assertRaisesRegex(ValueError, 'outside'):
            measure([row], [], half_pixel=True)

    def test_detail_grid_requires_detector_before_decode(self):
        with self.assertRaisesRegex(ValueError, 'retail detector'):
            run_clip(Path('.'), 'clip', 'xml', 50, None, detail_grid=True)

    def test_detail_retains_full_frame_and_flags_unannotated_detections(self):
        from unittest.mock import Mock
        refs = {12:[label(0),label(80)],37:[]}
        images = [(n,n) for n in (10,12,14,35,37,39)]
        a, b = {5:(8,12),6:(12,12)}, {5:(88,12),6:(92,12)}
        detector = Mock()
        detector.supplement.side_effect = [[a], [a,b], [], [a]]
        with patch('mall_review.references',return_value=refs), patch('mall_review.samples',return_value=images), \
             patch('mall_review.detect',return_value=([],[])):
            report = run_clip(Path('.'),'clip','xml',50,None,supplement=detector,detail_grid=True)
        self.assertEqual(detector.supplement.call_args_list[1].args,(12,[a]))
        self.assertEqual(detector.supplement.call_args_list[1].kwargs,{'grid':True})
        totals = report['totals']['detail']
        self.assertEqual((totals['gained'],totals['lost'],totals['complete']), (1,0,1))
        self.assertEqual((totals['empty'],totals['posesWithoutAnnotations'],totals['fullyMatched']), (1,1,1))

        self.assertEqual(report['framesForManualReview']['detail'], [37])
        self.assertEqual(report['framesForManualReview']['combined'], [])

    def test_entrance_demo_uses_equal_times_for_both_views(self):
        from mall_demo import excerpt
        def fake(source, length, indices):
            self.assertEqual(length, 1645)
            self.assertEqual(list(indices), list(range(212,412,2)))
            return [(i,i) for i in range(210,414,2)]
        with patch('mall_demo.samples', side_effect=fake), patch('mall_demo.detect',return_value=([],[])):
            for view in ('cor','front'):
                frames = list(excerpt(None,None,True,entrance=view))
                self.assertEqual([i for i,_ in frames],list(range(212,412,2)))
