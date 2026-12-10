"""Bounded offline export and the timing audit for overlapping stages."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
import json

from readiness import LENGTHS, audit_folder
from test_readiness import sample
from tile_review import export_frames


class ExportTests(TestCase):
    def test_writer_overlaps_next_frame_only_and_drains_in_order(self):
        started, second = Event(), Event()
        output = []

        def frames():
            yield 0
            self.assertTrue(started.wait(5))
            second.set()
            yield 1
            self.assertEqual(output[0], 0)
            yield 2

        def write(i):
            if i == 0:
                started.set()
                self.assertTrue(second.wait(5))
            output.append(i)

        export_frames(frames(), write, True)
        self.assertEqual(output, [0, 1, 2])

    def test_writer_failure_propagates_even_on_final_frame(self):
        for overlap in (False, True):
            for failed in (0, 1):
                output = []

                def write(i):
                    if i == failed:
                        raise OSError('encode failed')
                    output.append(i)

                with self.assertRaisesRegex(OSError, 'encode failed'):
                    export_frames(range(2), write, overlap)
                self.assertEqual(output, list(range(failed)))
            export_frames([], self.fail, overlap)

    def test_export_timing_lower_bound_and_legacy_serial_runs(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            rows = sample().values()
            (path / 'frames.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))

            def check(ms, **mode):
                clips = {k: (n * 50 + ms) / 1000 for k, n in LENGTHS.items()}
                doc = dict(clips=clips, startup=1, wall=1+sum(clips.values()), **mode)
                (path / 'timing.json').write_text(json.dumps(doc))
                return audit_folder(path, write=False)[1]

            self.assertFalse(check(500)['overlapExport'])
            self.assertTrue(check(5, overlap_export=True)['overlapExport'])
            for mode in ({}, {'overlap_export': False}, {'overlap_export': 1}):
                with self.assertRaises(ValueError):
                    check(5, **mode)
            with self.assertRaisesRegex(ValueError, 'shorter'):
                check(0, overlap_export=True)
