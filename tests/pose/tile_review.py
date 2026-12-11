"""Fixed offline evaluation with optional local confirmation and drawing filters."""
import sys, time, subprocess, json, statistics, itertools
from pathlib import Path
from math import hypot, ceil
from PIL import Image,ImageDraw
from review_fonts import review_font
from backend import load, prepare
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
src = Path(__file__).resolve().parent
root = src.parent
sys.path.append(str(src))
from evaluate import read_checked, associate
from metrics import score, summarize, joint_matches
from overlay import render
from captions import Captions
from display_filter import Stability, display_window, smooth
batch_estimate=None
def initialize(verify_moderate=False,coreml=False,batch_tiles=False,small_poses=False,fast_batches=False):
    global infer,estimate,supported,refs,joints,batch_estimate
    read_checked(root)
    infer,estimate,supported,*extra=load(root/'Runtime',include_tiles=True,verify_moderate=verify_moderate,coreml=coreml,batch_tiles=batch_tiles,small_poses=small_poses,fast_batches=fast_batches)
    batch_estimate=extra[0] if extra else None
    refs=json.loads((src/'video/pose-reference.json').read_text())
    joints=json.loads((src/'reference.json').read_text())
def origins(length,side):
    count=ceil((length-side)/(.8*side))
    return [round((length-side)*i/count) for i in range(count+1)] if count else [0]
def candidate_tiles(im,side):
    w,h=im.size
    for x,y in itertools.product(origins(w,side),origins(h,side)):
        yield x,y,im.crop((x,y,x+side,y+side))
def geom(p):
    xs,ys=zip(*p.values())
    return statistics.mean(xs),statistics.mean(ys),max(max(ys)-min(ys),max(xs)-min(xs),1)
def same(p,q):
    x,y,a=geom(p);u,v,b=geom(q)
    if hypot(x-u,y-v)<max(12,.33*max(a,b)):return True
    agree=sum(any((i-5)//2==(j-5)//2 and hypot(c-d,e-f)<.17*max(a,b) for j,(d,f) in q.items()) for i,(c,e) in p.items())
    return agree>=max(3,.5*min(len(p),len(q)))
def matching_joints(pose, other):
    """Count matching joint locations of each type, without reusing a joint."""
    tolerance = .14 * min(geom(pose)[2], geom(other)[2])
    hits = 0
    for start in range(5, 17, 2):
        pair = (start, start+1)
        a = [pose[i] for i in pair if i in pose]
        b = [other[i] for i in pair if i in other]
        hits += sum(d is not None and d <= tolerance
                    for _, _, d in joint_matches(a, b, tolerance))
    return hits


def recover_small(keep, candidates, side):
    """Use two overlapping tiles from this frame only, with the original poses first."""
    required = {5, 6, 11, 12, 13, 14, 15, 16}
    prior, ranked = [], []
    for tile, score, pose in candidates:
        if score < .20 or not required.issubset(pose) or geom(pose)[2] > side/8:
            continue
        for other_tile, other_score, other in prior:
            if tile == other_tile or max(score, other_score) < .25:
                continue
            if matching_joints(pose, other) >= max(7, .70 * max(len(pose), len(other))):
                ranked.append((max(score, other_score), pose if score >= other_score else other))
        prior.append((tile, score, pose))
    result = list(keep)
    for _, pose in sorted(ranked, key=lambda pair: -pair[0]):
        if not any(same(pose, q) or nested(pose, q) for q in result):
            result.append(pose)
    # For weaker evidence, require shoulders and hips in both views,
    # one complete lower body and at least nine distinct matching joints.
    torso = {5, 6, 11, 12}
    prior, paired = [], []
    for tile, score, pose in candidates:
        if (score < .15 or len(pose) < 9 or not torso.issubset(pose)
                or geom(pose)[2] > side/8):
            continue
        # Avoid apparent agreement from quantized coordinates when the
        # whole skeleton occupies fewer than 20 source rows.
        ys = [y for _, y in pose.values()]
        if max(ys)-min(ys) < 20:
            continue
        for other_tile, other_score, other in prior:
            if tile == other_tile or not (required.issubset(pose) or required.issubset(other)):
                continue
            # Neither tile is mirrored. Reject left/right reversals that can
            # otherwise turn symmetric background objects into skeletons.
            if any((pose[a][0]-pose[b][0])*(other[a][0]-other[b][0]) <= 0
                   for a,b in ((5,6),(11,12))):
                continue
            tolerance = .14 * min(geom(pose)[2], geom(other)[2])
            hits = sum(hypot(pose[j][0]-other[j][0], pose[j][1]-other[j][1]) <= tolerance
                       for j in pose.keys() & other.keys())
            if hits < max(9, .75*max(len(pose),len(other))):
                continue
            # Keep one observed skeleton. Do not invent joints by stitching views.
            best = max(((score, pose), (other_score, other)),
                       key=lambda item: (required.issubset(item[1]), len(item[1]), item[0]))
            paired.append(best)
        prior.append((tile, score, pose))
    for _, pose in sorted(paired, key=lambda pair: -pair[0]):
        if not any(same(pose, q) or nested(pose, q) or nested(q, pose) for q in result):
            result.append(pose)
    return result


def corroborates(conf, pose, flipped):
    """Require distinct joints of the same kind after undoing the horizontal flip."""
    for other_conf, other, _ in flipped:
        if min(conf, other_conf) < .4 or max(conf, other_conf) < .55:
            continue
        hits = matching_joints(pose, other)
        if hits >= max(5, .5 * max(len(pose), len(other))):
            return True
    return False


def nested(pose, existing):
    """A small fragment of an accepted torso must not get a second badge."""
    x, y, size = geom(pose)
    if 2*size >= geom(existing)[2]:
        return False
    xs, ys = zip(*existing.values())
    return min(xs)-size/2 <= x <= max(xs)+size/2 and min(ys)-size/2 <= y <= max(ys)+size/2


def expanded(im,base,fraction=.40,pool=None,mirror_check=False,parallel_tiles=False,small_poses=False,full_task=None,proposals=None,larger_poses=False):
    side=round(fraction*max(im.size))
    max_span = .65*side if larger_poses else round(.40*max(im.size))*.25
    weak=[]
    extra=[]
    retry=[]
    parts=list(candidate_tiles(im,side))
    # Keep tile order fixed so equal-confidence duplicates resolve identically.
    if batch_estimate is not None:
        results=batch_estimate([part for _,_,part in parts],pool)
    elif parallel_tiles:
        results=pool.map(estimate,(part for _,_,part in parts))
    else:
        prepared=pool.map(prepare,(part for _,_,part in parts)) if pool else (None for _ in parts)
        results=(estimate(part,prepared=tensor) for (_,_,part),tensor in zip(parts,prepared))
    def check_tile(tile, predictions):
        x,y,part = tile
        weak,extra,retry = [],[],[]
        pending=[]
        for q in predictions:
            conf,p,_=q
            if conf<.4 and not small_poses: continue
            if not any(j in p for j in (11,12)):continue
            u,v,size=geom(p)
            if size>max_span or min(u,v,side-u,side-v)<.09*size:continue
            mapped={j:(a+x,b+y) for j,(a,b) in p.items()}
            if small_poses:
                weak.append(((x,y),conf,mapped))
            if conf<.4: continue
            if supported(part,q):
                extra.append((conf,mapped))
            elif mirror_check and len(p)>=5:
                pending.append((conf,p,mapped))
        if pending:
            flipped=estimate(part,True)
            retry.extend((c,m) for c,p,m in pending if corroborates(c,p,flipped))
        return weak, extra, retry

    work = []
    for tile, predictions in zip(parts,results,strict=True):
        if full_task is None:
            work.append(check_tile(tile,predictions))
        else:
            work.append(pool.submit(check_tile,tile,predictions))
    for item in work:
        tile_proposals, verified, mirrored = item if full_task is None else item.result()
        weak.extend(tile_proposals)
        extra.extend(verified)
        retry.extend(mirrored)
    if full_task is not None:
        base,_=full_task.result()
    keep=list(base)
    for conf,p in sorted(extra,key=lambda a:-a[0]):
        if not any(same(p,q) for q in keep):keep.append(p)
    for _,p in sorted(retry,key=lambda a:-a[0]):
        if not any(same(p,q) or nested(p,q) for q in keep):
            keep.append(p)
    if proposals is not None:
        proposals.extend(weak)
    removed=len(extra)+len(retry)-(len(keep)-len(base))
    return (recover_small(keep,weak,side) if small_poses else keep),removed
def confirm_nearby(current, candidates, previous, following):
    """Only retain observed joints. Never reuse an added pose as evidence."""
    result = list(current)
    used = set()
    for _, confidence, pose in sorted(candidates, key=lambda row: -row[1]):
        if confidence < .20 or len(pose) < 6 or not (pose.keys() & {11, 12}):
            continue
        if any(same(pose, other) or nested(pose, other) for other in result):
            continue
        needed = max(6, .70 * len(pose))
        support = []
        for side, neighbours in enumerate((previous, following)):
            matches = [(side, i) for i, other in enumerate(neighbours)
                       if matching_joints(pose, other) >= needed]
            if len(matches) > 1:
                break
            support.extend(matches)
        else:
            if len(support) >= (1 if confidence >= .40 else 2) and used.isdisjoint(support):
                result.append(pose)
                used.update(support)
    return result


def confirmed_frames(stream, supplement=None, coordinator=None):
    """One frame of lookahead within a single clip, without feedback."""
    previous = []
    pending = None
    task = None
    def scan(image):
        start = time.perf_counter()
        values = list(supplement.grid_candidates(image))
        return values, 1000*(time.perf_counter()-start)
    for frame in itertools.chain(stream, (None,)):
        if pending is not None:
            image, rows, manual, report, candidates, original = pending
            start = time.perf_counter()
            result = confirm_nearby(original, candidates, previous, frame[-1] if frame else [])
            if supplement is not None:
                if getattr(supplement,'grid_pool',None) is not None:
                    report['parallel_grid'] = True
                if getattr(supplement,'compact_grid',False):
                    report['compact_grid'] = True
                if getattr(supplement,'retry_small',False):
                    report['retry_small'] = True
                before = result
                grid_start = time.perf_counter()
                if task is None:
                    result = supplement.supplement(image, before, grid=True)
                    report['grid_ms'] = round(1000*(time.perf_counter()-grid_start), 2)
                else:
                    values, elapsed = task.result()
                    result = supplement.merge_grid(before, values)
                    report['grid_work_ms'] = round(elapsed, 2)
                    report['grid_ms'] = round(1000*(time.perf_counter()-grid_start), 2)
                if getattr(supplement, 'empty_tiles', None) is not None:
                    report['skipped_empty_tiles'] = supplement.empty_tiles.skipped
                report['grid_added'] = len(result)-len(before)
                if manual is not None:
                    report['prior_boxes'] = matched_boxes(before, manual)
                    report['prior_matches'] = len(report['prior_boxes'])
            report['total_ms'] = round(report['total_ms'] + 1000*(time.perf_counter()-start), 2)
            report['confirmed'] = len(result) - len(original) - report.get('grid_added', 0)
            report['after'] = len(result)
            if manual is not None:
                report['matched_boxes'] = matched_boxes(result, manual)
                report['tile_matches'] = len(report['matched_boxes'])
            if rows:
                report['tiles'] = summarize([item for r,q in zip(rows,associate(rows,result))
                                             for item in score(r,q)])
            yield image, rows, manual, report, result
            previous = original
        pending = frame
        if coordinator is not None and frame is not None:
            task = coordinator.submit(scan, frame[0])


def matched_boxes(poses,boxes):
    assigned=associate([{'box':b} for b in boxes],poses)
    return [i for i,p in enumerate(assigned) if p]
def counts(poses,boxes):
    return len(matched_boxes(poses,boxes))
def export_frames(stream, write, overlap):
    """Overlap inference with one ordered writer, retaining at most one export."""
    if not overlap:
        for frame in stream:
            write(frame)
        return
    # Captions, layout, log and encoder are stateful. Only this worker uses them.
    # Do not use the inference pool here — tile jobs can wait for one another.
    with ThreadPoolExecutor(max_workers=1) as writer:
        pending = None
        for frame in stream:
            if pending is not None:
                pending.result()
            pending = writer.submit(write, frame)
        if pending is not None:
            pending.result()


def run(key,out,log,fraction=.40,verify_moderate=False,coreml=False,pool=None,steady=False,mirror_check=False,parallel_tiles=False,small_poses=False,fast_batches=False,confirm=False,overlap_export=False,supplement=None,coordinator=None,*,skeleton_only=False):
    w,h=(854,480) if key=='new' else ((1280,720) if key.startswith('dock') else (720,1280))
    p=subprocess.Popen(['ffmpeg','-nostdin','-loglevel','error','-i',str(root/'Runtime'/(key+'.mp4')),'-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
    encoder=subprocess.Popen(['ffmpeg','-nostdin','-loglevel','error','-f','rawvideo','-s',f'{w}x{h}','-pix_fmt','rgb24','-r','12','-i','-','-c:v','libx264','-preset','veryfast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart','-y',str(out/(key+'.mp4'))],stdin=subprocess.PIPE)
    def frames():
        i=-1
        while raw:=p.stdout.read(w*h*3):
            i+=1
            rows=[r for r in joints if r['clip']==key and r['frame']==i]
            manual=refs[key].get(str(i))

            im=Image.frombytes('RGB',(w,h),raw)
            t=time.perf_counter()
            proposals = [] if confirm else None
            if fast_batches:
                def full(image):
                    _, poses = infer(image)
                    return poses, time.perf_counter()
                task = pool.submit(full, im)
                tiled,dupes=expanded(im,(),fraction,pool,mirror_check,parallel_tiles,small_poses,task,proposals)
                base,u=task.result()
            else:
                _,base=infer(im)
                u=time.perf_counter()
                tiled,dupes=expanded(im,base,fraction,pool,mirror_check,parallel_tiles,small_poses,proposals=proposals)
            v=time.perf_counter()
            report={'fast_batches':fast_batches,'small_poses':small_poses,'batch_tiles':batch_estimate is not None,'parallel_tiles':parallel_tiles,'mirror_check':mirror_check,'provider':'coreml' if coreml else 'cpu','fraction':fraction,'verify_moderate':verify_moderate,'key':key,'i':i,'raw_ms':round(1000*(u-t),2),'total_ms':round(1000*(v-t),2),'duplicates_removed':dupes,'before':len(base),'after':len(tiled)}
            if manual is not None:
                report['matched_boxes'] = matched_boxes(tiled,manual)
                report.update(reference=len(manual),baseline_matches=counts(base,manual),tile_matches=len(report['matched_boxes']))
            if rows:
                for label,poses in [('baseline',base),('tiles',tiled)]:
                    report[label]=summarize([item for r,q in zip(rows,associate(rows,poses)) for item in score(r,q)])

            if confirm:
                yield im, rows, manual, report, proposals, tiled
            else:
                yield im, rows, manual, report, tiled

    captions = Captions()
    layout=[]
    measurement = Stability() if steady else None
    raw_frames = confirmed_frames(frames(), supplement, coordinator) if confirm else frames()
    stream = display_window(raw_frames) if steady else ((f,None,None,None) for f in raw_frames)
    plain_background = Image.new("RGB", (w, h), "#172235") if skeleton_only else None
    def write(frame):
        (im, rows, manual, report, tiled), prev, current, following = frame
        i = report['i']
        t0=time.perf_counter()
        if skeleton_only:
            report['skeleton_only'] = True
        background = plain_background if skeleton_only else im
        overlay=background.copy()
        if steady:
            displayed = smooth(prev, current, following)
            render(overlay, displayed, steady=True, layout=layout, captions=captions)
            report["badges"]=[list(row) for row in layout]
        else:
            render(overlay,tiled,captions=captions)
        report['render_ms']=round((time.perf_counter()-t0)*1000,2)
        if steady:
            measurement.add(current, displayed)
            report['steady_overlay'] = True
        encoder.stdin.write(overlay.tobytes())
        if manual is not None or rows:
            left=background.copy()
            pen=ImageDraw.Draw(left)
            for box in (manual or [row["box"] for row in rows]):
                pen.rectangle(box,outline="#ffd36b",width=2)
            for row in rows:
                for points in row["points"].values():
                    for x,y in points:
                        pen.ellipse((x-3,y-3,x+3,y+3),"#ffd36b","#071827",1)
            pair=Image.new("RGB",(2*w+8,h+50),"#071827")
            pen=ImageDraw.Draw(pair)
            font=review_font(20)
            pen.text((16,12),f'Ручная проверка · кадр {i}',font=font,fill="#ffd36b")
            pen.text((w+24,12),'Результат модели',font=font,fill="#56efd0")
            pair.paste(left,(0,50));pair.paste(overlay,(w+8,50))
            pair.save(out/f'{key}-{i}.jpg',quality=92)
        print(json.dumps(report),file=log,flush=True)
    try:
        export_frames(stream, write, overlap_export)
    except BaseException:
        for process in (encoder, p):
            if process.poll() is None:
                process.kill()
            process.wait()
        raise
    finally:
        p.stdout.close()
        encoder.stdin.close()
    if encoder.wait() or p.wait():raise ValueError(key)
    return measurement.summary() if steady else None

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--skeleton-only', action='store_true',
                        help='Render both video and reference previews on a plain background')
    parser.add_argument("--assets",type=Path,default=root)
    parser.add_argument("--out",type=Path,default=root/"Tile-Checked")
    parser.add_argument('--fraction',type=float,choices=(.25,.40),default=.40)
    parser.add_argument('--verify-moderate',action='store_true',
                        help='Also verify medium confidence poses with the second model')
    parser.add_argument('--mirror-check',action='store_true',
                        help='Recheck rejected tile poses on mirrored crops')
    parser.add_argument('--coreml',action='store_true',help='Use Core ML for static RTMO layers on Mac')
    parser.add_argument('--steady-overlay',action='store_true',
                        help='Place callouts near each pose with a three-frame display filter')
    parser.add_argument('--parallel-tiles',action='store_true',
                        help='Run independent tile estimates concurrently with Core ML')
    parser.add_argument('--batch-tiles',action='store_true',
                        help='Process five tiles together on Core ML')
    parser.add_argument('--small-poses',action='store_true',
                        help='Recover small poses confirmed by overlapping tiles in the same frame')
    parser.add_argument('--fast-batches',action='store_true',
                        help='Trim empty joint rows and run independent Core ML batches concurrently')
    parser.add_argument('--overlap-export',action='store_true',
                        help='Render and encode one frame while evaluating the next')
    parser.add_argument('--confirm-nearby',action='store_true',
                        help='Confirm weak current poses using adjacent frames of this clip')
    parser.add_argument('--retail-detector',type=Path,help='Optional overlapping full-image tiles on the five fixed evaluation clips')
    parser.add_argument('--retry-small',action='store_true',help='Recheck small rejected poses in a wider crop')
    parser.add_argument('--compact-grid',action='store_true',
                        help='Use wider overlapping tiles for the secondary scan only')
    parser.add_argument('--parallel-grid',action='store_true',
                        help='Use the existing Core ML worker pool for independent retail tiles')
    parser.add_argument('--prefetch-grid',action='store_true',
                        help='Scan the pending image while processing the next full frame')
    parser.add_argument('--reuse-empty-tiles', action='store_true',
                        help='Skip at most one secondary scan of a nearly unchanged empty tile')
    args=parser.parse_args()
    if args.reuse_empty_tiles and not args.retail_detector:
        parser.error('--reuse-empty-tiles requires --retail-detector')
    if args.retry_small and not args.retail_detector:
        parser.error('--retry-small requires --retail-detector')
    if args.compact_grid and not args.retail_detector:
        parser.error('--compact-grid requires --retail-detector')
    if args.prefetch_grid and not args.parallel_grid:
        parser.error('--prefetch-grid requires --parallel-grid')
    if args.parallel_grid and not (args.coreml and args.retail_detector):
        parser.error('--parallel-grid requires --coreml and --retail-detector')
    if args.retail_detector and not args.confirm_nearby:
        parser.error('--retail-detector requires --confirm-nearby')
    if args.confirm_nearby and not args.small_poses:
        parser.error('--confirm-nearby requires --small-poses')
    if args.fast_batches and not args.batch_tiles:
        parser.error('--fast-batches requires --batch-tiles')
    if args.batch_tiles and (not args.coreml or args.parallel_tiles):
        parser.error('--batch-tiles requires --coreml and excludes --parallel-tiles')
    if args.parallel_tiles and not args.coreml:
        parser.error('--parallel-tiles requires --coreml')
    root=args.assets.resolve()
    out=args.out.resolve()
    if src==out or src in out.parents:parser.error('Use a folder outside the source tree')
    if args.skeleton_only and out.exists() and any(out.iterdir()):
        parser.error('Choose an empty directory for a skeleton-only review')
    started=time.perf_counter()
    initialize(args.verify_moderate,args.coreml,args.batch_tiles,args.small_poses,args.fast_batches)
    supplement=None
    if args.retail_detector:
        from retail_pose import RetailPose
        supplement=RetailPose(root,args.retail_detector,args.coreml,compact_grid=args.compact_grid,retry_small=args.retry_small)
    ready=time.perf_counter()
    elapsed={}
    overlays={}
    out.mkdir(exist_ok=True,parents=True)
    pool_context=ThreadPoolExecutor(max_workers=7 if args.fast_batches else 4) if args.coreml else nullcontext()
    # The coordinator waits for grid workers, so it must have its own
    # executor and shut down before the workers. Keep only one scan pending.
    workers = ThreadPoolExecutor(5) if args.prefetch_grid else nullcontext()
    scans = ThreadPoolExecutor(1) if args.prefetch_grid else nullcontext()
    with pool_context as pool, workers as grid_pool, scans as coordinator, (out/"frames.jsonl").open("w") as log:
        if args.parallel_grid:
            supplement.grid_pool = grid_pool or pool
        for key in ["dock-1","dock-2","new","empty","shop"]:
            if args.reuse_empty_tiles:
                from retail_pose import EmptyTiles
                supplement.empty_tiles = EmptyTiles()
            tick=time.perf_counter()
            overlays[key]=run(key,out,log,args.fraction,args.verify_moderate,args.coreml,pool,args.steady_overlay,args.mirror_check,args.parallel_tiles,args.small_poses,args.fast_batches,args.confirm_nearby,args.overlap_export,supplement,coordinator,skeleton_only=args.skeleton_only)
            elapsed[key]=time.perf_counter()-tick
            print("Finished",key,flush=True)
    timing=dict(overlap_export=args.overlap_export,startup=ready-started, clips=elapsed, wall=time.perf_counter()-started)
    if args.steady_overlay:
        timing['overlay'] = overlays
    (out/"timing.json").write_text(json.dumps(timing,indent=2)+"\n")
