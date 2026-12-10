"""One-to-one figure review on fixed anonymized shop and wide warehouse stills."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import io
import json
from pathlib import Path
import subprocess
from statistics import mean

HERE = Path(__file__).resolve().parent


def classify(people, uncertain, poses):
    """Maximize distinct matches, even when two figure extents overlap."""
    centers = [(mean(x for x, _ in p.values()), mean(y for _, y in p.values()))
               for p in poses]

    def inside(i, box):
        x, y = centers[i]
        l, t, r, b = box
        return l <= x <= r and t <= y <= b

    owner = {}

    def assign(j, seen):
        for i in range(len(centers)):
            if i in seen or not inside(i, people[j]):
                continue
            seen.add(i)
            if i not in owner or assign(owner[i], seen):
                owner[i] = j
                return True
        return False

    for j in range(len(people)):
        assign(j, set())
    extra = set(range(len(centers))) - owner.keys()
    duplicates = {i for i in extra if any(inside(i, b) for b in people)}
    ambiguous = {i for i in extra - duplicates if any(inside(i, b) for b in uncertain)}
    return dict(reference=len(people), predicted=len(poses), matched=len(owner),
                missed=len(people)-len(owner), duplicates=len(duplicates),
                background=len(extra - duplicates - ambiguous), uncertain=len(ambiguous))


def aggregate(rows):
    out = {k: sum(row[k] for row in rows) for k in rows[0]}
    n, m = out['predicted'], out['matched']
    out.update(recall=m/out['reference'] if out['reference'] else None,
               precisionCountingUncertainAsErrors=m/n if n else None,
               precisionExcludingUncertain=m/(n-out['uncertain']) if n > out['uncertain'] else None)
    return out


def still(root, row):
    from evaluate import decode
    from PIL import Image
    if row['clip'] == 'shop':
        return decode(root, 'shop', row['frame'])
    source = root / f"Docks-{row['clip'][-1]}-1080.webm"
    data = subprocess.check_output(['ffmpeg', '-nostdin', '-v', 'error', '-ss', str(row['second']),
        '-i', str(source), '-vf', 'scale=1280:720', '-frames:v', '1', '-f', 'image2pipe',
        '-vcodec', 'png', '-'])
    return Image.open(io.BytesIO(data)).convert('RGB')


def review(image, row, poses, path):
    from PIL import ImageDraw
    from overlay import render
    output = image.copy()
    draw = ImageDraw.Draw(output)
    for field, color in [('uncertain', '#ff9e59'), ('people', '#94dfff')]:
        for box in row[field]:
            draw.rectangle(box, outline=color, width=2)
    if poses:
        render(output, poses)
    output.save(path, quality=94)


def run(root, coreml, previews=None, mirror_check=False, batch_tiles=False, small_poses=False, wide_review=False, fast_batches=False, retail_detector=None):
    import tile_review as model
    model.root = root
    model.initialize(verify_moderate=True, coreml=coreml, batch_tiles=batch_tiles, small_poses=small_poses, fast_batches=fast_batches)
    supplement = None
    if retail_detector:
        from retail_pose import RetailPose
        supplement = RetailPose(root,retail_detector,coreml)
    rows = json.loads((HERE / ('wide-review.json' if wide_review else 'census.json')).read_text())
    if previews:
        previews.mkdir(parents=True, exist_ok=True)
    frames = {}
    prior = {}
    with (ThreadPoolExecutor(max_workers=7) if fast_batches else nullcontext()) as pool:
        for row in rows:
            image = still(root, row)
            _, base = model.infer(image)
            poses, _ = model.expanded(image, base, .25, pool=pool, mirror_check=mirror_check, small_poses=small_poses)
            name = row['clip'] + ('-frame-' + str(row['frame']) if 'frame' in row
                                 else '-second-' + str(row['second']))
            if supplement is not None:
                prior[name] = classify(row['people'],row['uncertain'],poses)
                poses = supplement.supplement(image,poses,grid=True)
            frames[name] = classify(row['people'], row['uncertain'], poses)
            if previews:
                review(image, row, poses, previews / (name + '.jpg'))
    result = dict(fast_batches=fast_batches, wide_review=wide_review, small_poses=small_poses, batch_tiles=batch_tiles, mirror_check=mirror_check, provider='coreml' if coreml else 'cpu', frames=frames,
                groups={group: aggregate([v for k, v in frames.items() if k.startswith(group)])
                        for group in (('dock',) if wide_review else ('shop', 'dock'))}, total=aggregate(list(frames.values())))
    if prior:
        result['prior'] = dict(frames=prior,total=aggregate(list(prior.values())))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--coreml', action='store_true')
    parser.add_argument('--mirror-check', action='store_true')
    parser.add_argument('--batch-tiles', action='store_true')
    parser.add_argument('--small-poses', action='store_true')
    parser.add_argument('--wide-review', action='store_true')
    parser.add_argument('--fast-batches', action='store_true')
    parser.add_argument('--retail-detector',type=Path,help='Experimentally supplement the entire image using overlapping tiles')
    parser.add_argument('--previews', type=Path)
    args = parser.parse_args()
    if args.fast_batches and not args.batch_tiles:
        parser.error('--fast-batches requires --batch-tiles')
    if args.batch_tiles and not args.coreml:
        parser.error('--batch-tiles requires --coreml')
    result = run(args.root, args.coreml, args.previews, args.mirror_check, args.batch_tiles, args.small_poses, args.wide_review, args.fast_batches, args.retail_detector)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(result['groups'])
