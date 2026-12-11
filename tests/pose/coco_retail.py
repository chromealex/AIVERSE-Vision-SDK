"""Frame-local, anatomically sided joint coverage on a fixed COCO retail photo sample."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from math import dist
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageOps

from backend import load
from mall_review import assign
from tile_review import same

# Selected from val2017 captions before inference. Includes indoor and outdoor retail.
IMAGES = (69356, 90891, 125936, 136633, 210230, 213547, 231125, 245311, 293794,
          303566, 313562, 323263, 356428, 376307, 378515, 388903, 397303, 411817,
          450399, 453708, 479155, 488592, 527029, 529122, 571718)
GROUPS = ('shoulder', 'elbow', 'wrist', 'hip', 'knee', 'ankle')


def assess(refs, poses, y_scale):
    pairs = assign(refs, poses)
    counts = Counter(photos=1, references=len(refs), predictions=len(poses), matched=len(pairs),
                     unpaired=len(poses)-len(pairs))
    joints = defaultdict(Counter)
    heights = defaultdict(Counter)
    for i, ref in enumerate(refs):
        pose = poses[pairs[i]] if i in pairs else {}
        height = ref['box'][3] - ref['box'][1]
        group = 'under_64' if height*y_scale < 64 else '64_to_127' if height*y_scale < 128 else '128_plus'
        heights[group].update(references=1, matched=int(i in pairs))
        for j, xy in ref['visible'].items():
            stats = joints[GROUPS[(j-5)//2]]
            stats.update(visible=1, returned=int(j in pose),
                         hit=int(j in pose and dist(xy, pose[j]) <= .10 * height))
    return counts, joints, heights


def detail_poses(frame, infer, default):
    """Cover the export raster with four overlapping views; discard truncated interior edges."""
    result = list(default)
    for x in (0, 240):
        for y in (0, 160):
            tile = frame.crop((x, y, x+400, y+320))
            for pose in infer(tile)[-1]:
                if len(pose) < 6:
                    continue
                xs, ys = zip(*pose.values())
                if (x and min(xs) < 8 or not x and max(xs) >= 392
                        or y and min(ys) < 8 or not y and max(ys) >= 312):
                    continue
                mapped = {j:(u+x,v+y) for j,(u,v) in pose.items()}
                if not any(same(mapped, other) for other in result):
                    result.append(mapped)
    return result


def evaluate(images, annotations, runtime):
    with ZipFile(annotations) as z:
        data = json.loads(z.read('annotations/person_keypoints_val2017.json'))
    sizes = {r['id']:(r['width'], r['height']) for r in data['images']}
    labels = defaultdict(list)
    for r in data['annotations']:
        if r['image_id'] not in IMAGES or r['iscrowd']:
            continue
        coords = r['keypoints']
        visible = {j:tuple(coords[3*j:3*j+2]) for j in range(5, 17) if coords[3*j+2] == 2}
        if visible:
            x, y, w, h = r['bbox']
            labels[r['image_id']].append(dict(box=[x,y,x+w,y+h], visible=visible))
    assets = json.loads(Path(__file__).with_name('assets.json').read_text())
    for name in ('rtm.zip', 'rtmo.zip'):
        if hashlib.sha256((runtime/name).read_bytes()).hexdigest() != assets['Runtime/'+name]:
            raise ValueError('Unexpected model archive: '+name)
    infer = load(runtime)
    modes = {k:{'people':Counter(), 'joints':defaultdict(Counter), 'heights':defaultdict(Counter)} for k in ('default','agreement','detail')}
    for image_id in IMAGES:
        with Image.open(images/f'{image_id:012}.jpg') as src:
            if src.size != sizes[image_id]:
                raise ValueError(f'Unexpected dimensions for {image_id}')
            rgb = ImageOps.contain(src.convert('RGB'), (640,480), Image.Resampling.BILINEAR)
        offset = ((640-rgb.width)//2,(480-rgb.height)//2)
        frame = Image.new('RGB',(640,480))
        frame.paste(rgb, offset)
        _, _, default, agreement = infer(frame, compare_agreement=True)
        for key, predictions in [('default',default), ('agreement',agreement),
                                 ('detail',detail_poses(frame, infer, default))]:
            w, h = sizes[image_id]
            poses = [{j:((x-offset[0]+.5)*w/rgb.width-.5, (y-offset[1]+.5)*h/rgb.height-.5)
                      for j,(x,y) in pose.items()} for pose in predictions]
            people, joints, heights = assess(labels[image_id], poses, rgb.height/h)
            modes[key]['people'].update(people)
            for group, count in heights.items():
                modes[key]['heights'][group].update(count)
            for joint, count in joints.items():
                modes[key]['joints'][joint].update(count)
    return modes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('images','annotations','runtime'):
        parser.add_argument(key, type=Path)
    print(json.dumps(evaluate(**vars(parser.parse_args())), indent=2))
