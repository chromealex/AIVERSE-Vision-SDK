"""Export a skeleton-only, frame-scored CAVIAR shop excerpt for Studio."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter

from PIL import Image
from backend import load
from mall_review import SHA, assign, references, samples
from metrics import score, summarize
from overlay import render
from studio_review import package_review


def crop_estimator(weights, runtime):
    import numpy as np
    from ultralytics import YOLO
    from retail_pose import JOINTS, session
    from shop_exit_stages import crop_poses

    if hashlib.sha256(weights.read_bytes()).hexdigest() != '85a76fe86dd8afe384648546b56a7a78580c7cb7b404fc595f97969322d502d5':
        raise ValueError('Expected the benchmark YOLO11s checkpoint')
    detector = YOLO(str(weights))
    joints = session(runtime / 'rtm.zip', JOINTS)

    def estimate(frame):
        bgr = np.asarray(frame)[:, :, ::-1].copy()
        result, = detector.predict(bgr, imgsz=640, conf=.30, classes=[0], device='cpu', verbose=False)
        return [pose for _, pose in crop_poses(result, frame, joints, partial=True) if pose]

    return estimate


def rescale(poses, sx, sy):
    return [{j: (x * sx, y * sy) for j, (x, y) in pose.items()} for pose in poses]


def export(source_dir, runtime, output, *, continuation=False, mirror_agreement=False, crop_weights=None):
    export_started = perf_counter()
    if crop_weights and mirror_agreement:
        raise ValueError('Choose crop estimation or mirror agreement')
    name = 'ShopAssistant1cor'
    source = source_dir / (name + '.mpg')
    annotations = source_dir / 'csa1gt.xml'
    model_hashes = json.loads(Path(__file__).with_name('assets.json').read_text())
    for path, digest in [(source, SHA[source.name]), (annotations, SHA[annotations.name]),
                         *((runtime / n, model_hashes['Runtime/' + n]) for n in ('rtm.zip', 'rtmo.zip'))]:
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected file: {path.name}')
    output.mkdir(parents=True, exist_ok=False)
    infer = crop_estimator(crop_weights, runtime) if crop_weights else load(runtime)
    refs = references(annotations, name, 1675, all_frames=True)
    start = 300 if continuation else 200
    indices = range(start, start + 100, 2)
    rows, layout = [], []
    totals = Counter()
    inference_seconds = 0.0
    stage_counts = {stage: Counter() for stage in ('selected', 'checked')}
    shoulder_points = []
    misses = []
    # One distant figure is visible throughout the continuation but absent from the XML.
    # This manually checked envelope is used only after scoring the official annotations.
    background = [dict(box=[127, 6, 149, 51])]
    supplemental = Counter()
    with TemporaryDirectory(dir=output) as temp:
        video = Path(temp) / ('shop-group-entry.mp4' if continuation else 'shop-group.mp4')
        cmd = ['ffmpeg', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', '640x480', '-r', '25/2', '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
               '-metadata', 'comment=EC Funded CAVIAR project/IST 2001 37540, https://homepages.inf.ed.ac.uk/rbf/CAVIAR/ | CC BY-SA | skeleton-only rendering',
               '-movflags', '+faststart', str(video)]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as writer:
            for index, frame in samples(source, 1675, indices):
                if index not in indices:
                    continue
                if crop_weights:
                    started = perf_counter()
                    native = infer(frame)
                    inference_seconds += perf_counter() - started
                    poses = rescale(native, 640 / frame.width, 480 / frame.height)
                else:
                    resized = frame.resize((640, 480), Image.Resampling.BILINEAR)
                    started = perf_counter()
                    stages = infer(resized, compare_agreement=mirror_agreement)
                    inference_seconds += perf_counter() - started
                    poses = stages[-1]
                    native = rescale(poses, frame.width / 640, frame.height / 480)
                    if mirror_agreement:
                        for key, items in zip(stage_counts, stages[1:3], strict=True):
                            hits = len(assign(refs[index], rescale(items, frame.width / 640, frame.height / 480)))
                            stage_counts[key].update(matched=hits, unmatched=len(items)-hits)
                pairs = assign(refs[index], native)
                matched = len(pairs)
                if continuation:
                    remaining = [pose for k, pose in enumerate(native) if k not in pairs.values()]
                    background_match = len(assign(background, remaining))
                    supplemental.update(backgroundAppearances=1, backgroundMatched=background_match,
                                        stillUnmatched=len(remaining)-background_match,
                                        exactFrames=int(matched == len(refs[index]) and
                                                        len(remaining) == background_match == 1))
                for j, row in enumerate(refs[index]):
                    prediction = native[pairs[j]] if j in pairs else {}
                    shoulder_points.extend(score(row, prediction, half_pixel=True))
                    if j not in pairs:
                        misses.append(dict(sourceFrame=index, box=row['box'],
                                           visibleShoulders=len(row['points']['shoulder'])))
                expected = len(refs[index])
                canvas = Image.new('RGB', (640, 480), '#172235')
                count = render(canvas, poses, steady=True, layout=layout)
                rows.append(dict(key=video.stem, i=len(rows), after=count, skeleton_only=True,
                                 reference=expected, tile_matches=matched))
                totals.update(reference=expected, matched=matched, missed=expected-matched,
                              unmatched=count-matched, exactFrames=int(count == matched == expected))
                writer.stdin.write(canvas.tobytes())
        if writer.returncode or len(rows) != len(indices):
            raise ValueError('Incomplete shop group export')
        package_review(video, rows, 640, 480, fps=12.5)
        for path in (video, video.with_suffix('.pose.json')):
            path.replace(output / path.name)
    report = dict(frames=len(rows), **totals, shoulders=summarize(shoulder_points),
                  missedAnnotations=misses, mirrorAgreement=mirror_agreement,
                  inferenceSeconds=inference_seconds, exportSeconds=perf_counter()-export_started,
                  estimator='box-crop' if crop_weights else 'full-frame')
    if mirror_agreement:
        report['officialMatchesBeforeRecovery'] = stage_counts
    if continuation:
        report['additionalVisualCheck'] = dict(supplemental, sourceBox=background[0]['box'])
    (output / (video.stem + '-metrics.json')).write_text(json.dumps(report, indent=2) + '\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source_dir', 'runtime', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--continuation', action='store_true', help='Score the next four seconds as the third person enters')
    parser.add_argument('--mirror-agreement', action='store_true', help='Recover rejected poses supported by both views')
    parser.add_argument('--crop-weights', type=Path, help='Use the benchmark YOLO11s and partial RTMPose estimator')
    print(json.dumps(export(**vars(parser.parse_args()))))
