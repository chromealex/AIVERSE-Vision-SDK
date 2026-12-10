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


def joints(xx, yy, transform, size):
    x,y,step = transform
    width,height = size
    result = {}
    for j in range(5,17):
        if min(xx[j].max(),yy[j].max()) < .25:
            continue
        a = round(x+int(xx[j].argmax())*.5*step)
        b = round(y+int(yy[j].argmax())*.5*step)
        if 0 <= a < width and 0 <= b < height:
            result[j] = a,b
    if len(result) >= 6 and {5,6,11,12}.issubset(result) and sum(i in result and j in result for i,j in links) >= 5:
        return result
    return {}


class RetailPose:
    def __init__(self, assets, detector, coreml=False, *, compact_grid=False):
        self.compact_grid = compact_grid
        self.grid_pool = None
        self.detector = session(detector, DETECTOR, coreml)
        self.pose = session(assets/'Runtime/rtm.zip', JOINTS)

    def estimate(self, image, threshold=.50):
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
        for start in range(0,len(crops),8):
            group = crops[start:start+8]
            xx, yy = self.pose.run(None, {'input':np.stack([r[0] for r in group])})
            for a,b,(_,rect,confidence) in zip(xx,yy,group,strict=True):
                points = joints(a,b,rect,image.size)
                if points:
                    output.append((confidence,points))
        return output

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
        if pool is None:
            rows = ((x,y,self.estimate(tile)) for x,y,tile in tiles)
        else:
            # Keep scan order even if concurrent crops finish out of order.
            # Tie-breaking in supplement() and badge layout both depend on it.
            parts = list(tiles)
            results = pool.map(self.estimate, (tile for _,_,tile in parts))
            rows = ((x,y,items) for (x,y,_),items in zip(parts,results,strict=True))
        for x,y,items in rows:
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
