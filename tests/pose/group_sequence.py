"""Measure frame-local group coverage across adjacent frames without persistent identities."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
from time import perf_counter

from PIL import Image

from backend import load
from caviar_shoulders import ADDITIONAL_CLIP, ADDITIONAL_SHA
from mall_review import CLIPS, SHA, SHOP_EXIT, SHOP_EXIT_SHA, assign, references
from tile_review import matching_joints, same
from process_video import decode_command


def with_side_views(frame, infer, agreement, *, reject_edge=False, verify=None, scale_check=False):
    poses = list(infer(frame, compare_agreement=agreement)[-1])
    width, height = frame.size
    crop_width = (2 * width + 2) // 3
    for left in (0, width - crop_width):
        view = frame.crop((left, 0, left + crop_width, height))
        witnesses = None
        for local in infer(view, compare_agreement=agreement)[-1]:
            if reject_edge:
                # Reject joints within 2% of the artificial vertical crop boundary.
                # Preserve poses near the original image boundary.
                edge = 0 if left else crop_width - 1
                if any(abs(x - edge) <= crop_width * .02 for x, _ in local.values()):
                    continue
            pose = {joint: (x + left, y) for joint, (x, y) in local.items()}
            if any(same(pose, existing) for existing in poses):
                continue
            if scale_check:
                if witnesses is None:
                    wider = (5 * width + 5) // 6
                    origin = width - wider if left else 0
                    region = frame.crop((origin, 0, origin + wider, height))
                    witnesses = [{j: (x + origin, y) for j, (x, y) in other.items()}
                                 for other in infer(region, compare_agreement=agreement)[-1]]
                match = next((i for i, other in enumerate(witnesses)
                              if matching_joints(pose, other) >= 4), None)
                if match is None:
                    continue
                witnesses.pop(match)
            if verify is None or verify(frame, (0., pose), force=True):
                poses.append(pose)
    return poses


GROUP_CLIPS = {clip[0]: clip for clip in [ADDITIONAL_CLIP, *CLIPS] if clip[0] in
               ('OneShopOneWait2front', 'ThreePastShop2front')}


def export_windows(source, windows, length):
    """Match the exporter's actual output pixels to the source annotation indices."""
    def hashes(command):
        report = subprocess.check_output([*command, '-f', 'framemd5', '-'], text=True)
        return [line.rsplit(',', 1)[-1].strip() for line in report.splitlines()
                if line and not line.startswith('#')]

    source_hashes = hashes(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(source), '-map', '0:v:0',
                            '-vf', 'scale=640:480', '-fps_mode', 'passthrough', '-pix_fmt', 'rgb24'])
    if len(source_hashes) != length:
        raise ValueError('Annotation and decoded frame counts differ')
    by_hash = defaultdict(list)
    for index, digest in enumerate(source_hashes):
        by_hash[digest].append(index)
    command = decode_command(source, 640, 480, 12)
    exported = hashes(command[:command.index('-f')])
    kept = [[] for _ in windows]
    for digest in exported:
        indices = by_hash.get(digest)
        if not indices:
            raise ValueError('Exported pixels differ from the source benchmark')
        for samples, window in zip(kept, windows, strict=True):
            if any(index in window for index in indices):
                if len(indices) != 1:
                    raise ValueError('Ambiguous source annotation for a sampled output frame')
                samples.append(indices[0])
    if any(not samples or samples != sorted(set(samples)) for samples in kept):
        raise ValueError('Missing, repeated or reordered export frame in group interval')
    return kept


def group_samples(data, runtime, clip):
    if clip == SHOP_EXIT[0]:
        (name, annotation, length), hashes = SHOP_EXIT, SHOP_EXIT_SHA
    else:
        name, annotation, length = GROUP_CLIPS[clip]
        hashes = ADDITIONAL_SHA if clip == ADDITIONAL_CLIP[0] else SHA
    for filename in (name+'.mpg', annotation+'.xml'):
        digest = hashes[filename]
        if hashlib.sha256((data/filename).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected file: {filename}')
    if runtime is not None:
        assets = json.loads(Path(__file__).with_name('assets.json').read_text())
        for filename in ('rtm.zip', 'rtmo.zip'):
            if hashlib.sha256((runtime/filename).read_bytes()).hexdigest() != assets['Runtime/'+filename]:
                raise ValueError(f'Unexpected weights: {filename}')
    refs = references(data/(annotation+'.xml'), name, length, all_frames=True)
    windows = []
    for third in range(3):
        start = next(i for i in range(length*third//3, length*(third+1)//3-24)
                     if all(len(refs[j]) >= 2 for j in range(i, i+25)))
        windows.append(range(start,start+25))
    return name, length, refs, windows


def review(data, runtime, mirror_agreement=False, side_views=False, clip=ADDITIONAL_CLIP[0], export_cadence=False, weights=None, image_size=640, coreml=False, empty_control=False, crop_check=None):
    if crop_check is not None and not side_views:
        raise ValueError("Crop checks require side views")
    if coreml and weights is not None:
        raise ValueError("Core ML requires the archive-backed pose model")
    if image_size <= 0 or (weights is None and image_size != 640):
        raise ValueError('A custom positive input size requires single-pass weights')
    name, length, refs, windows = group_samples(data, runtime if weights is None else None, clip)
    expr = '+'.join(f'between(n\\,{w.start}\\,{w.stop-1})' for w in windows)
    if export_cadence:
        windows = export_windows(data/(name+'.mpg'), windows, length)
        expr = '+'.join(f'eq(n\\,{index})' for window in windows for index in window)
    if empty_control:
        if export_cadence:
            raise ValueError('Empty controls are sampled on the original timeline')
        indices = [i for i in range(12, length, 25) if not refs[i]]
        if not indices:
            raise ValueError('No annotated empty control frames')
        expr = '+'.join(f'eq(n\\,{i})' for i in indices)
    cmd = ['ffmpeg','-nostdin','-v','error','-i',str(data/(name+'.mpg')),'-vf',
           'select='+expr+',scale=640:480','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-']
    model_digest = None
    if weights is not None:
        if mirror_agreement or side_views:
            raise ValueError('The single-pass model expects a whole frame')
        from caviar_single_pass import YOLO, predict_poses
        path = weights.resolve(strict=True)
        model_digest = hashlib.sha256(path.read_bytes()).hexdigest()
        model = YOLO(str(path))
        if model.task != 'pose':
            raise ValueError('Expected COCO pose weights')
        def predict(image):
            return predict_poses(model, image, image_size)
    else:
        verify = None
        if crop_check == 'joints':
            infer, _, verify = load(runtime, coreml=coreml, include_tiles=True)
        else:
            infer = load(runtime, coreml=coreml)
        def predict(image):
            if side_views:
                return with_side_views(image, infer, mirror_agreement, reject_edge=crop_check == 'edge',
                                       verify=verify, scale_check=crop_check == 'scale')
            return infer(image, compare_agreement=mirror_agreement)[-1]
    if empty_control:
        total = affected = 0
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as reader:
            for index in indices:
                pixels = reader.stdout.read(640*480*3)
                if len(pixels) != 640*480*3:
                    raise ValueError(f'Incomplete control frame at {index}')
                count = len(predict(Image.frombytes('RGB', (640,480), pixels)))
                total += count
                affected += int(count > 0)
            if reader.stdout.read(1) or reader.wait():
                raise ValueError('Unexpected decoded control frames')
        return dict(clip=clip, frames=len(indices), frames_with_extras=affected,
                    unpaired=total, coreml=coreml, mirror_agreement=mirror_agreement,
                    crop_check=crop_check, side_views=side_views, weights_sha256=model_digest, image_size=image_size)
    timings, results = [], []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as reader:
        for window in windows:
            counts = Counter()
            previous = None
            missing_streak = longest_missing_streak = 0
            for index in window:
                raw = reader.stdout.read(640*480*3)
                frame = Image.frombytes('RGB',(640,480),raw)
                t = perf_counter()
                poses = predict(frame)
                timings.append(1000*(perf_counter()-t))
                native = [{joint: tuple((c+.5)*.6-.5 for c in xy) for joint,xy in pose.items()}
                          for pose in poses]
                hits = len(assign(refs[index],native))
                missing = len(refs[index]) - hits
                extra = len(poses) - hits
                missing_streak = missing_streak + 1 if missing else 0
                longest_missing_streak = max(longest_missing_streak, missing_streak)
                counts.update(frames_with_misses=int(missing > 0),
                              frames_with_extras=int(extra > 0),
                              frames_with_both=int(missing > 0 and extra > 0))
                complete = missing == extra == 0
                counts.update(references=len(refs[index]), matched=hits, unpaired=len(poses)-hits,
                              complete=int(complete), consecutive_complete=int(bool(previous and complete)),
                              completeness_changes=int(previous is not None and previous != complete))
                previous = complete
            results.append(dict(first=window[0],last=window[-1],frames=len(window),
                                longest_miss_streak=longest_missing_streak, **counts))
        if reader.stdout.read(1) or reader.wait():
            raise ValueError('Unexpected decoded frame count or decoder failure')
    return dict(clip=clip, provider='coreml' if coreml else 'cpu', weights_sha256=model_digest, image_size=image_size, export_cadence=export_cadence, crop_check=crop_check, side_views=side_views, mirror_agreement=mirror_agreement,
                windows=results, median_inference_ms=round(median(timings),2),
                frames_per_inference_second=round(1000*len(timings)/sum(timings),2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('data','runtime'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--clip', choices=(*GROUP_CLIPS, SHOP_EXIT[0]), default=ADDITIONAL_CLIP[0])
    parser.add_argument('--empty-control', action='store_true', help='Score sampled empty frames from the clip annotations')
    parser.add_argument('--export-cadence', action='store_true', help='Score the actual 12 fps export samples')
    parser.add_argument('--weights', type=Path, help='Evaluate a local single-pass COCO pose model')
    parser.add_argument('--image-size', type=int, default=640, help='Single-pass network input size')
    parser.add_argument('--coreml', action='store_true', help='Use Core ML for supported archive model layers')
    parser.add_argument('--mirror-agreement', action='store_true')
    parser.add_argument('--crop-check', choices=('edge', 'joints', 'scale'), help='Check supplemental poses at the crop boundary, on the full frame or at another scale')
    parser.add_argument('--side-views', action='store_true',
                        help='Benchmark full frame plus two overlapping magnified views')
    print(json.dumps(review(**vars(parser.parse_args())), indent=2))
