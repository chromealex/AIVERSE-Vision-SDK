"""Fixed offline CAVIAR checks. No identities, tracking or manual inference regions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import time
from xml.etree import ElementTree

from PIL import Image
import tile_review as model
from metrics import score, summarize

SHOP_EXIT = ('TwoLeaveShop2front', 'f2ls2gt', 600)
SHOP_EXIT_SHA = {
    'TwoLeaveShop2front.mpg': 'ba3b7f2ebf36d52e085ac3f0e9e044276862020b20381b728a10dd23f07b9f7f',
    'f2ls2gt.xml': 'e506b952abcad2282e7d9bf9f41d0d77861b6b4b152bc06b1a47bbc6b5be8821',
}

CLIPS = [('ThreePastShop1front', 'f3ps1gt', 1650), ('ShopAssistant1cor', 'csa1gt', 1675),
         ('ThreePastShop2front', 'f3ps2gt', 1521)]
SHA = {
    'ThreePastShop2front.mpg': 'ed3023bb70e4f4b3c1e208b0e6eaa757f4cdadf69aef324c4b6c9df0c7dd03e7',
    'f3ps2gt.xml': '7ced3721a76499dc0cc19cdaa3585588efec6220428967c2ad72488cd00ecbd3',
    'ShopAssistant1cor.mpg': '504caed65c426688f1002426dbabdf9513ff78a6bfde6b971e6a6866198eba8a',
    'ThreePastShop1front.mpg': 'fcbc1134f54898e9c2f29c37bef4ecb1f50d3f3bbac1f0e61488987579c108d9',
    'csa1gt.xml': '9e053fc7a7460ddfd6049eafdee5fd718789967f34b6b21d27110f9c83c25b7c',
    'f3ps1gt.xml': '5e8ff1b7cd2a508710aeefcaff946eb3f79d0d8b1f726c8e49d32e6029169147',
}


ENTRANCE = [('TwoEnterShop1front', 'f2es1gt', 1645), ('TwoEnterShop1cor', 'c2es1gt', 1645)]
ENTRANCE_SHA = {
    'TwoEnterShop1cor.mpg': '6dbee6a37f09f0fc0fba9f6409dbf4876dec6389579da6ecdbab962378b5408b',
    'TwoEnterShop1front.mpg': '42e167669e422f462e9b3954c133d719607d398715701141381ba0987f067b9f',
    'c2es1gt.xml': '5f8b728417644c47cd109b8ce30a5c317939c9fc194b92e1dcb5910de15de495',
    'f2es1gt.xml': 'f5d1309b50fe6e135ff5a14476c68465c0550d0896bf8010b8a79d1e592245e0',
}


def references(path, name, length, *, all_frames=False):
    doc = ElementTree.parse(path).getroot()
    frames = doc.findall('frame')
    if doc.get('name') != name or len(frames) != length:
        raise ValueError('Wrong CAVIAR sequence')
    samples = {}
    for i, frame in enumerate(frames):
        if int(frame.attrib['number']) != i:
            raise ValueError('Discontinuous annotation sequence')
        if not all_frames and i % 25 != 12:
            continue
        rows = []
        for obj in frame.findall('objectlist/object'):
            box = obj.find('box')
            x, y, w, h = [int(box.attrib[k]) for k in ('xc','yc','w','h')]
            visible = [(int(p.attrib['xc']), int(p.attrib['yc']))
                       for p in obj.findall('body/shoulders/*')
                       if p.get('occluded') == 'no' and p.get('evaluation') == '1']
            rows.append(dict(box=[x-w/2,y-h/2,x+w/2,y+h/2], points={'shoulder':visible}))
        samples[i] = rows
    return samples


def assign_centres(rows, centres):
    """Match centres inside boxes once, maximizing coverage then minimizing distance."""
    # At most seven annotations per sample. Keep the cheapest solution per subset.
    best = {0: (0, {})}
    for i, (x, y) in enumerate(centres):
        previous = best.copy()
        for j, row in enumerate(rows):
            l,t,r,b = row['box']
            if not (l <= x <= r and t <= y <= b):
                continue
            distance = ((x-(l+r)/2)/(r-l))**2 + ((y-(t+b)/2)/(b-t))**2
            for mask, (cost, pairs) in previous.items():
                dest = mask | (1 << j)
                if dest != mask and (dest not in best or cost+distance < best[dest][0]):
                    best[dest] = (cost+distance, {**pairs, j:i})
    return min(best.values(), key=lambda item: (-len(item[1]), item[0]))[1]


def assign(rows, poses):
    return assign_centres(rows, (model.geom(pose)[:2] for pose in poses))


def measure(rows, poses, *, half_pixel=False):
    pairs = assign(rows, poses)
    joints = summarize([p for j, row in enumerate(rows)
                        for p in score(row, poses[pairs[j]] if j in pairs else {}, half_pixel=half_pixel)])
    return dict(reference=len(rows), predicted=len(poses), matched=len(pairs),
                unmatched=len(poses)-len(pairs), missed=len(rows)-len(pairs),
                shoulders=joints['reference'], hits=joints['correct'],
                strict=joints['correct_at_5pct'], missing=joints['missing'],
                groups=int(len(rows)>=2), complete=int(len(rows)>=2 and len(rows)==len(pairs)))


def excerpt_frames(source, indices):
    """Read the fixed-size CAVIAR raster in presentation order, including the first selected index."""
    if not indices or indices.start < 0 or indices.step <= 0:
        raise ValueError('Expected an increasing, nonempty excerpt')
    select = f"trim=start_frame={indices.start}:end_frame={indices.stop},select='not(mod(n,{indices.step}))'"
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(source), '-map', '0:v:0',
               '-vf', select, '-frames:v', str(len(indices)), '-fps_mode', 'passthrough',
               '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
    frame_bytes = 384 * 288 * 3
    with subprocess.Popen(command, stdout=subprocess.PIPE) as reader:
        try:
            for index in indices:
                pixels = reader.stdout.read(frame_bytes)
                if len(pixels) != frame_bytes:
                    raise ValueError(f'Incomplete CAVIAR excerpt at frame {index}')
                yield index, Image.frombytes('RGB', (384, 288), pixels)
            if reader.stdout.read(1) or reader.wait():
                raise ValueError('Unexpected excerpt bytes or FFmpeg decode failure')
        finally:
            if reader.poll() is None:
                reader.kill()
            reader.stdout.close()


def samples(source, length, indices):
    # Decode in presentation order. Legacy MPEG timestamps can report an incorrect duration.
    cmd = ['ffmpeg','-nostdin','-v','error','-i',str(source),'-fps_mode','passthrough',
           '-pix_fmt','rgb24','-f','rawvideo','-']
    needed = {i+d for i in indices for d in (-2,0,2)}
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as process:
        try:
            for index in range(length):
                data = process.stdout.read(384*288*3)
                if len(data) != 384*288*3:
                    raise ValueError('Truncated video')
                if index in needed:
                    yield index, Image.frombytes('RGB',(384,288),data)
            if process.stdout.read(1) or process.wait():
                raise ValueError('Unexpected video length or decode failure')
        finally:
            if process.poll() is None:
                process.kill()


def detect(image, pool, larger=False):
    def full():
        return model.infer(image)[1], None
    weak = []
    poses, _ = model.expanded(image, (), .40 if larger else .25, pool, mirror_check=True,
                              small_poses=True, full_task=pool.submit(full), proposals=weak,
                              larger_poses=larger)
    return poses, weak


def run_clip(folder, name, xml, length, pool, larger=False, supplement=None, *, entrance=False, detail_grid=False):
    if detail_grid and supplement is None:
        raise ValueError('Detail grid requires the retail detector')
    refs = references(folder/(xml+'.xml'), name, length)
    def evaluate(rows, poses):
        values = measure(rows, poses, half_pixel=entrance)
        if entrance or detail_grid:
            values.update(empty=int(not rows), posesWithoutAnnotations=len(poses) if not rows else 0,
                          exact=int(len(rows)==len(poses)), fullyMatched=int(not values['missed'] and not values['unmatched']))
        return values
    frames = {}
    duration = grid_duration = 0
    context = []
    for index, image in samples(folder/(name+'.mpg'), length, refs):
        start = time.perf_counter()
        context.append(detect(image, pool, larger))
        if len(context) == 2:
            middle = image
        if len(context) == 3:
            before, (current, weak), after = context
            confirmed = model.confirm_nearby(current, weak, before[0], after[0])
            if supplement is not None:
                combined = supplement.supplement(middle, confirmed)
                if detail_grid:
                    tick = time.perf_counter()
                    detailed = supplement.supplement(middle, combined, grid=True)
                    grid_duration += time.perf_counter()-tick
        duration += time.perf_counter()-start
        if len(context) == 3:
            i = index-2
            frames[i] = dict(raw=evaluate(refs[i], current), confirmed=evaluate(refs[i], confirmed))
            if supplement is not None:
                frames[i]['combined'] = evaluate(refs[i], combined)
                if detail_grid:
                    frames[i]['detail'] = evaluate(refs[i], detailed)
                    prior = set(assign(refs[i], combined))
                    current_ids = set(assign(refs[i], detailed))
                    frames[i]['detail'].update(gained=len(current_ids-prior), lost=len(prior-current_ids))
            context.clear()
    if context or frames.keys() != refs.keys():
        raise ValueError('Incomplete context')
    totals = {mode: {key:sum(f[mode][key] for f in frames.values()) for key in frames[12][mode]}
              for mode in frames[12]}
    result = dict(larger=larger, frames=frames, totals=totals, inferenceSeconds=duration, processed=3*len(frames))
    result['framesForManualReview'] = {
        mode: [i for i, frame in frames.items()
               if frame[mode]['reference'] == 0 and frame[mode]['predicted'] > 0]
        for mode in totals
    }
    if detail_grid:
        result['gridSeconds'] = grid_duration
    return result


def run(assets, folder, larger=False, detector=None, *, entrance=False, detail_grid=False):
    if detail_grid and detector is None:
        raise ValueError('Detail grid requires the retail detector')
    clips = ENTRANCE if entrance else CLIPS
    for name, digest in (ENTRANCE_SHA if entrance else SHA).items():
        if hashlib.sha256((folder/name).read_bytes()).hexdigest() != digest:
            raise ValueError('Unexpected CAVIAR file '+name)
    model.root = assets
    model.initialize(True, True, True, True, True)
    supplement = None
    if detector is not None:
        from retail_pose import RetailPose
        supplement = RetailPose(assets,detector,coreml=True,compact_grid=detail_grid)
    with ThreadPoolExecutor(max_workers=7) as pool:
        if detail_grid:
            supplement.grid_pool = pool
        return {name:run_clip(folder,name,xml,length,pool,larger,supplement,entrance=entrance,detail_grid=detail_grid) for name,xml,length in clips}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('assets', type=Path)
    parser.add_argument('folder', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--larger', action='store_true', help='Test larger fragments and pose spans on low-resolution footage')
    parser.add_argument('--retail-detector', type=Path, help='Also measure a second full-frame pose pass')
    parser.add_argument('--entrance', action='store_true', help='Run both TwoEnterShop1 views with separate metrics')
    parser.add_argument('--detail-grid', action='store_true', help='Also verify small figures in overlapping crops')
    args = parser.parse_args()
    result = run(args.assets, args.folder, args.larger, args.retail_detector, entrance=args.entrance, detail_grid=args.detail_grid)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    for key, clip in result.items():
        print(key, clip['totals'], round(clip['inferenceSeconds'], 2))
