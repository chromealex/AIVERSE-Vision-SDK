"""Score anatomical left and right shoulders against the published CAVIAR annotations."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from math import dist
from pathlib import Path
from statistics import median
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

import onnxruntime
from PIL import Image, ImageDraw, ImageFilter

from overlay import render
from review_fonts import review_font

from backend import load
from mall_review import assign, CLIPS, ENTRANCE, SHA, ENTRANCE_SHA


ADDITIONAL_CLIP = ('OneShopOneWait2front', 'fosow2gt', 1462)
ADDITIONAL_SHA = {
    'OneShopOneWait2front.mpg': 'f3857f8d0b39b7677de26def9d7ef4669a3bd99836b3805b6d872907942cbe75',
    'fosow2gt.xml': '3fe770546f34d1f0aa836eb77951e3e1877fb5eab23d12c2be5e8873dbb32173',
}


def visible_shoulder(person, side):
    landmark = person.find('body/shoulders/'+side)
    if landmark is None or landmark.get('occluded') != 'no' or landmark.get('evaluation') != '1':
        return None
    return tuple(int(landmark.get(axis)) for axis in ('xc', 'yc'))


def summarize(observations):
    found = [(actual, expected, height) for actual, expected, height in observations if actual is not None]
    errors = [dist(actual, expected) for actual, expected, _ in found]
    n = len(observations)
    return {
        'annotated': n, 'returned': len(found), 'missing': n-len(found),
        'within_5pct_height': sum(error <= height*.05 for error, (_, _, height) in zip(errors, found)),
        'within_10pct_height': sum(error <= height*.10 for error, (_, _, height) in zip(errors, found)),
        'median_error_px_found': round(median(errors), 2) if found else None,
        'mean_absolute_xy_error_px_found': [
            round(sum(abs(actual[axis]-expected[axis]) for actual, expected, _ in found)/len(found), 2)
            for axis in (0, 1)
        ] if found else None,
    }


def review_frame(image, poses, rows, matched, frame_number):
    preview = image.filter(ImageFilter.GaussianBlur(7))
    render(preview, poses, steady=True)
    canvas = Image.new('RGB', (640, 554), '#101923')
    canvas.paste(preview)
    draw = ImageDraw.Draw(canvas)
    draw.text((14, 488), f'People in reference  {len(rows)}     Skeletons  {len(poses)}     Matched  {matched}',
              font=review_font(19), fill='#eef5fd')
    draw.text((14, 524), f'CAVIAR  /  OneShopOneWait2front     Frame {frame_number}     Sample interval 1 s',
              font=review_font(14, bold=False), fill='#afc4d6')
    return canvas


def evaluate(folder, metadata, infer, estimate, review_dir=None, extra_model=None, supplement_size=640,
             verify_extra=None):
    name, annotation, length = metadata
    frames = ElementTree.parse(folder/(annotation+'.xml')).getroot()
    if frames.get('name') != name or len(frames.findall('frame')) != length:
        raise ValueError('Unexpected annotation sequence')
    samples = frames.findall('frame')[12::25]
    # Scale the same full frame as process_video.py and select by presentation index.
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(folder/(name+'.mpg')),
               '-vf', r'select=eq(mod(n\,25)\,12),scale=640:480', '-fps_mode', 'passthrough',
               '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
    observed = {'left': [], 'right': []}
    matched_shoulders = []
    unmatched_person_shoulders = 0
    groups = defaultdict(list)
    visibility = defaultdict(list)
    coverage = defaultdict(lambda: defaultdict(Counter))
    people = matched = predictions = 0
    with subprocess.Popen(command, stdout=subprocess.PIPE) as stream:
        try:
            for index, frame in enumerate(samples):
                if int(frame.get('number')) != 12 + index*25:
                    raise ValueError('Unexpected annotation frame number')
                raw = stream.stdout.read(640*480*3)
                if len(raw) != 640*480*3:
                    raise ValueError('Incomplete frame')
                image = Image.frombytes('RGB', (640, 480), raw)
                initial, selected, results, recovered = infer(image, compare_agreement=True)
                # Diagnose the orientation used by the exporter without changing it.
                original = [row[1] for row in estimate(image)]
                reflected = [row[1] for row in estimate(image, mirror=True)]
                def orientation(pose):
                    if pose in original and pose in reflected:
                        return 'both'
                    if pose in original:
                        return 'original'
                    if pose in reflected:
                        return 'reflected'
                    raise ValueError('Pose did not originate in either inference pass')
                default_results = results
                origins = [orientation(pose) for pose in results]
                if extra_model is not None:
                    from caviar_single_pass import predict_poses
                    from tile_review import same
                    results = list(results)
                    for candidate in predict_poses(extra_model, image, supplement_size):
                        if any(same(candidate, pose) for pose in results):
                            continue
                        if verify_extra and not verify_extra(image, (None, candidate), force=True):
                            continue
                        results.append(candidate)
                        origins.append('supplement')
                # Pixel-centre mapping from 640x480 to the native 384x288 labels.
                def to_source(items):
                    return [{joint: tuple((v+.5)*.6-.5 for v in point) for joint, point in pose.items()}
                            for pose in items]
                poses = to_source(results)
                rows = []
                for obj in frame.findall('objectlist/object'):
                    box = obj.find('box')
                    x,y,w,h = (int(box.get(attr)) for attr in ('xc','yc','w','h'))
                    rows.append({'box': [x-w/2,y-h/2,x+w/2,y+h/2], 'person': obj, 'height': h})
                pairs = assign(rows, poses)
                if review_dir is not None:
                    preview = review_frame(image, results, rows, len(pairs), frame.get('number'))
                    preview.save(review_dir / f'{index:04d}.png')
                occupancy = 'multiple' if len(rows) >= 2 else 'single' if rows else 'empty'
                stages = [('initial', initial), ('selected', selected), ('default', default_results),
                          ('agreement', recovered)]
                if extra_model is not None:
                    stages.append(('supplemented', results))
                for stage, items in stages:
                    matched_count = len(pairs) if items is results else len(assign(rows, to_source(items)))
                    coverage[occupancy][stage].update(
                        frames=1, references=len(rows), matched=matched_count,
                        missed=len(rows)-matched_count, unmatched=len(items)-matched_count,
                        complete=int(matched_count == len(rows) == len(items)))
                people += len(rows)
                matched += len(pairs)
                predictions += len(poses)
                for i, row in enumerate(rows):
                    for side, joint in [('left', 5), ('right', 6)]:
                        expected = visible_shoulder(row['person'], side)
                        if expected is None:
                            continue
                        actual = poses[pairs[i]].get(joint) if i in pairs else None
                        observation = (actual, expected, row['height'])
                        observed[side].append(observation)
                        if i in pairs:
                            matched_shoulders.append(observation)
                        else:
                            unmatched_person_shoulders += 1
                        other_side = 'right' if side == 'left' else 'left'
                        other = row['person'].find('body/shoulders/'+other_side)
                        other_state = 'unscored'
                        if other is not None and other.get('evaluation') == '1':
                            other_state = {'yes': 'occluded', 'no': 'visible'}.get(other.get('occluded'), 'unscored')
                        visibility[other_state].append(observation)
                        opposite = poses[pairs[i]].get(11-joint) if i in pairs else None
                        origin = origins[pairs[i]] if i in pairs else 'unmatched'
                        axis = row['person'].findtext('orientation', 'unset')
                        for group in ('all', 'pass:'+origin, 'xml_axis_degrees:'+axis):
                            groups[group].append((actual, opposite, expected, row['height']))
            if stream.stdout.read(1) or stream.wait():
                raise ValueError('Unexpected sample count or decode failure')
        finally:
            if stream.poll() is None:
                stream.kill()
    diagnostics = {}
    for group, items in groups.items():
        diagnostics[group] = {
            'points': len(items),
            'reported_PCK10_hits': sum(a is not None and dist(a, e) <= .10*h for a,b,e,h in items),
            'swapped_PCK10_hits': sum(b is not None and dist(b, e) <= .10*h for a,b,e,h in items),
        }
    return {'shoulders_on_matched_people': summarize(matched_shoulders),
            'visible_shoulders_on_missed_people': unmatched_person_shoulders,
            'opposite_shoulder': {k: summarize(v) for k, v in visibility.items()},
            'diagnostic': diagnostics, 'coverage': coverage, 'frames': len(samples), 'annotated_people': people, 'predicted_people': predictions,
            'matched_people': matched}, observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('runtime', type=Path)
    parser.add_argument('--held-out', action='store_true',
                        help='Evaluate only the prespecified OneShopOneWait2front sequence')
    parser.add_argument('--review-video', type=Path, help='Export a sampled held-out review at 2 fps')
    parser.add_argument('--supplement', type=Path, help='Compare an additional full-frame COCO pose model')
    parser.add_argument('--supplement-size', type=int, default=640, choices=(640, 1280))
    parser.add_argument('--verify-supplement', action='store_true', help='Require crop model agreement on extra poses')
    args = parser.parse_args()
    if args.verify_supplement and not args.supplement:
        parser.error('--verify-supplement requires --supplement')
    if args.review_video and not args.held_out:
        parser.error('--review-video requires --held-out')
    clips = [CLIPS[1], CLIPS[2], ENTRANCE[0]]
    checksums = {**SHA, **ENTRANCE_SHA}
    if args.held_out:
        clips = [ADDITIONAL_CLIP]
        checksums = ADDITIONAL_SHA
    runtime = json.loads(Path(__file__).with_name('assets.json').read_text())
    inputs = {args.runtime/name: runtime['Runtime/'+name] for name in ('rtmo.zip','rtm.zip')}
    for name, annotation, _ in clips:
        for filename in (name+'.mpg', annotation+'.xml'):
            inputs[args.data/filename] = checksums[filename]
    for path, digest in inputs.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Unexpected input '+path.name)
    infer, estimate, supported = load(args.runtime, include_tiles=True)
    report = {'onnxruntime': onnxruntime.__version__, 'sequences': {}}
    extra_model = None
    if args.supplement:
        from ultralytics import YOLO
        extra_model = YOLO(args.supplement)
        if extra_model.task != 'pose':
            raise ValueError('Expected COCO pose weights')
        report['verify_supplement'] = args.verify_supplement
        report['supplement_size'] = args.supplement_size
        report['supplement_sha256'] = hashlib.sha256(args.supplement.read_bytes()).hexdigest()
    verify_extra = supported if args.verify_supplement else None
    combined = []
    for clip in clips:
        if args.review_video:
            with TemporaryDirectory() as temp:
                stats, observed = evaluate(args.data, clip, infer, estimate, Path(temp), extra_model,
                                           args.supplement_size, verify_extra)
                subprocess.run(['ffmpeg', '-n', '-v', 'error', '-framerate', '2', '-i', str(Path(temp) / '%04d.png'),
                                '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
                                str(args.review_video)], check=True)
        else:
            stats, observed = evaluate(args.data, clip, infer, estimate, extra_model=extra_model,
                                       supplement_size=args.supplement_size, verify_extra=verify_extra)
        report['sequences'][clip[0]] = {**stats, **{side: summarize(rows) for side, rows in observed.items()}}
        combined.extend(observed['left']+observed['right'])
    report['combined'] = summarize(combined)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
