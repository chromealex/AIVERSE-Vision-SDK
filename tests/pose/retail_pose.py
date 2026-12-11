"""Two-stage pose baseline for the fixed, offline anonymized video checks."""
import hashlib
from pathlib import Path
import zipfile

import numpy as np
import onnxruntime as rt
from PIL import Image

from backend import prepare, cached_model
from overlay import links

DETECTOR = 'a000224fd8ba283202bc62d4a5fcdfe353adb9f468777dbac1ea2ada2093adde'
JOINTS = '7673922e531014906ca4f0f239b7e233b740146a10b632deaa2a28d45470d802'


def session(path, digest, coreml=False):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != digest:
        raise ValueError(f'Unexpected model archive: {path}')
    with zipfile.ZipFile(path) as archive:
        name, = [n for n in archive.namelist() if n.endswith('/end2end.onnx')]
        data = archive.read(name)
    opts = rt.SessionOptions()
    opts.intra_op_num_threads = 4
    opts.add_session_config_entry('session.intra_op.allow_spinning', '0')
    providers = ['CPUExecutionProvider']
    if coreml:
        if 'CoreMLExecutionProvider' not in rt.get_available_providers():
            raise RuntimeError('Core ML unavailable')
        providers.insert(0, ('CoreMLExecutionProvider', {
            'ModelFormat':'MLProgram','MLComputeUnits':'CPUAndGPU','RequireStaticInputShapes':'1'}))
    data, providers = cached_model(data, providers, 1)
    model = rt.InferenceSession(data, sess_options=opts, providers=providers)
    if coreml and 'CoreMLExecutionProvider' not in model.get_providers():
        raise RuntimeError('Core ML initialization failed')
    return model


def crop(image, box):
    left, top, right, bottom = map(float, box)
    span = 1.25 * max(bottom-top, (right-left)*4/3)
    x = (left+right)/2 - span*3/8
    y = (top+bottom)/2 - span/2
    step = span/256
    region = image.transform((192,256), Image.Transform.AFFINE,
                             (step,0,x,0,step,y), Image.Resampling.BILINEAR)
    rgb = np.asarray(region,dtype=np.float32)
    rgb -= np.array([123.675,116.28,103.53],np.float32)
    rgb /= np.array([58.395,57.12,57.375],np.float32)
    return rgb.transpose(2,0,1), (x,y,step)


def joints(xx, yy, transform, size, *, partial=False):
    x,y,step = transform
    width,height = size
    result = {}
    for j in range(5,17):
        if min(xx[j].max(),yy[j].max()) < (.20 if partial else .25):
            continue
        a = round(x+int(xx[j].argmax())*.5*step)
        b = round(y+int(yy[j].argmax())*.5*step)
        if 0 <= a < width and 0 <= b < height:
            result[j] = a,b
    if partial:
        return result
    if len(result) >= 6 and {5,6,11,12}.issubset(result) and sum(i in result and j in result for i,j in links) >= 5:
        return result
    return {}


def upright_retry(points, anchors, span):
    """Require standing geometry and independent lower-body evidence."""
    if not {5,6,11,12,13,14,15,16}.issubset(points):
        return False
    for side in (0,1):
        ys = [points[j+side][1] for j in (5,11,13,15)]
        if any(b-a < .06*span for a,b in zip(ys,ys[1:])):
            return False
    from math import dist
    # Compare pairs without assuming that mirrored legs have the same ordering.
    for joint in (11,13,15):
        if not any(j in anchors and dist(anchors[j],points[i]) <= .12*span
                   for j in (joint,joint+1) for i in (joint,joint+1)):
            return False
    return True


class RetailPose:
    def __init__(self, assets, detector, coreml=False, *, compact_grid=False, retry_small=False):
        self.compact_grid = compact_grid
        self.retry_small = retry_small
        self.grid_pool = None
        self.empty_tiles = None
        self.detector = session(detector, DETECTOR, coreml)
        self.pose = session(assets/'Runtime/rtm.zip', JOINTS)

    def estimate(self, image, threshold=.50):
        return self._scan(image, threshold, check_empty=False)[0]

    def _scan(self, image, threshold=.50, *, check_empty=True):
        dets, labels = self.detector.run(None, {'input': prepare(image)})
        ratio = max(image.size)/640
        crops = []
        for box, label in zip(dets[0], labels[0], strict=True):
            if label != 0 or box[4] < threshold:
                continue
            bounds = box[:4]*ratio
            if min(bounds[2:]-bounds[:2]) < 4:
                continue
            tensor, transform = crop(image,bounds)
            crops.append((tensor, transform, float(box[4])))
        output = []
        retries = []
        for start in range(0,len(crops),8):
            group = crops[start:start+8]
            xx, yy = self.pose.run(None, {'input':np.stack([r[0] for r in group])})
            for a,b,(_,rect,confidence) in zip(xx,yy,group,strict=True):
                points = joints(a,b,rect,image.size)
                if points:
                    output.append((confidence,points))
                # Only retry tiny figures upsampled at least fourfold for the pose model.
                elif getattr(self, 'retry_small', False) and rect[2] <= .25:
                    anchors = joints(a,b,rect,image.size,partial=True)
                    if all(j in anchors or j+1 in anchors for j in (11,13,15)):
                        x,y,step = rect
                        cx,cy = x+96*step,y+128*step
                        half = step*128*1.15/1.25
                        tensor,region = crop(image,(cx-half*.75,cy-half,cx+half*.75,cy+half))
                        retries.append((tensor,region,anchors,step*256,confidence))
        for start in range(0,len(retries),8):
            group = retries[start:start+8]
            xx, yy = self.pose.run(None, {'input':np.stack([r[0] for r in group])})
            for a,b,(_,rect,anchors,span,confidence) in zip(xx,yy,group,strict=True):
                points = joints(a,b,rect,image.size)
                if upright_retry(points,anchors,span):
                    # Retry candidates sort after all first-pass poses across tiles.
                    output.append((confidence-1,points))
        empty = check_empty and not any(label == 0 and box[4] >= .25
                        for box, label in zip(dets[0], labels[0], strict=True))
        return output, empty

    def grid_candidates(self, image):
        """Scan the whole frame in overlapping tiles at twice the linear scale or more."""
        from tile_review import candidate_tiles
        width,height = image.size
        # For 16:9 video this changes only the secondary scan from 5 × 3
        # to 4 × 2 tiles. Keep the same overlap and include every edge.
        fraction = .32 if getattr(self, 'compact_grid', False) else .25
        side = min(width,height,max(1,round(max(image.size)*fraction)))
        tiles = candidate_tiles(image,side)
        pool = getattr(self, 'grid_pool', None)
        # Preserve tie-breaking order even with concurrent inference.
        parts = list(tiles)
        memo = getattr(self, 'empty_tiles', None)
        if memo is not None:
            parts = memo.select(parts)
        scan = self._scan if memo is not None else self.estimate
        results = (pool.map if pool else map)(scan, (tile for _,_,tile in parts))
        rows = ((x,y,items) for (x,y,_),items in zip(parts,results,strict=True))
        for x,y,items in rows:
            if memo is not None:
                items, empty = items
                if empty:
                    memo.remember(x, y)
            for confidence,pose in items:
                yield confidence,{j:(a+x,b+y) for j,(a,b) in pose.items()}

    def supplement(self, image, original, *, grid=False):
        """Keep all accepted skeletons and avoid adding partial duplicates."""
        candidates = self.grid_candidates(image) if grid else self.estimate(image)
        return self.merge_grid(original, candidates)

    @staticmethod
    def merge_grid(original, candidates):
        from tile_review import same, nested
        result = list(original)
        for _, pose in sorted(candidates, key=lambda row: -row[0]):
            if not any(same(pose, q) or nested(pose, q) or nested(q, pose) for q in result):
                result.append(pose)
        return result


class EmptyTiles:
    """One clip, one secondary scan at a time. Never reuse a skeleton."""

    def __init__(self):
        self.cache = {}
        self.skipped = 0

    def select(self, parts):
        # Consume every entry. Only newly evaluated tiles can repopulate it.
        previous, self.cache = self.cache, {}
        self.skipped = 0
        self.current = {}
        pending = []
        for x, y, tile in parts:
            signature = np.asarray(tile.reduce(6), dtype=np.int16)
            old = previous.get((x, y))
            if old is not None and old[0] == tile.size and np.max(np.abs(signature-old[1])) <= 32:
                self.skipped += 1
                continue
            self.current[x, y] = tile.size, signature
            pending.append((x, y, tile))
        return pending

    def remember(self, x, y):
        self.cache[x, y] = self.current[x, y]
