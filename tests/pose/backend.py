"""Fixed benchmark backend, loaded after verifying external model files."""
import zipfile
import numpy as np
from PIL import Image
import onnxruntime as rt

def prepare(image, mirror=False):
    """Resize into the model's planar BGR layout without a second float copy."""
    if mirror:
        image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    factor = 640 / max(image.size)
    size = tuple(round(d * factor) for d in image.size)
    resized = image.resize(size, Image.Resampling.BILINEAR)
    src = np.empty((1, 3, 640, 640), dtype=np.float32)
    if size != (640, 640):
        src.fill(114)
    src[0, :, :size[1], :size[0]] = np.asarray(resized).transpose(2, 0, 1)[::-1]
    return src


def load(runtime, *, include_tiles=False, verify_moderate=False, coreml=False):
    opts = rt.SessionOptions()
    opts.intra_op_num_threads = 4
    primary = opts
    providers = ['CPUExecutionProvider']
    if coreml:
        if 'CoreMLExecutionProvider' not in rt.get_available_providers():
            raise RuntimeError('Core ML execution provider unavailable')
        primary = rt.SessionOptions()
        primary.intra_op_num_threads = 2
        # The decoder can return an empty set on background patches.
        # Leave dynamic postprocessing to CPU and offload static layers.
        primary.add_free_dimension_override_by_name('batch', 1)
        providers.insert(0, ('CoreMLExecutionProvider', {
            'ModelFormat': 'MLProgram', 'MLComputeUnits': 'CPUAndGPU',
            'RequireStaticInputShapes': '1',
        }))
    with zipfile.ZipFile(runtime / 'rtmo.zip') as archive:
        sess = rt.InferenceSession(archive.read('end2end.onnx'),
                                   sess_options=primary, providers=providers)
    if coreml and 'CoreMLExecutionProvider' not in sess.get_providers():
        raise RuntimeError('Core ML initialization fell back to CPU')
    links = [(5, 6), (5, 7), (7, 9), (6, 8), (8, 10), (5, 11), (6, 12), (11, 12), (11, 13), (13, 15), (12, 14), (14, 16)]

    def estimate(im, mirror=False, prepared=None):
        w, h = im.size
        a = 640 / max(w, h)
        if prepared is None:
            prepared = prepare(im, mirror)
        (boxes, kps) = sess.run(None, {'input': prepared})
        poses = []
        for (box, pts) in zip(boxes[0], kps[0]):
            if box[4] < 0.3:
                continue
            p = {i: (round(x / a), round(y / a)) for (i, (x, y, score)) in enumerate(pts) if i >= 5 and score >= 0.55 and (0 <= x < w * a) and (0 <= y < h * a)}
            edges = [(p[i], p[j]) for (i, j) in links if i in p and j in p]
            if len(edges) >= 3 and len(p) >= 4:
                if mirror:
                    p = {i: (w - 1 - x, y) for (i, (x, y)) in p.items()}
                    edges = [(p[i], p[j]) for (i, j) in links if i in p and j in p]
                poses.append((float(box[4]), p, edges))
        return poses

    def center(q):
        return np.array(list(q[1].values())).mean(axis=0)

    def close(q, r):
        height = max((y for (x, y) in q[1].values())) - min((y for (x, y) in q[1].values()))
        return np.linalg.norm(center(q) - center(r)) < max(10, height * 0.28)
    z = zipfile.ZipFile(runtime / 'rtm.zip')
    verify = rt.InferenceSession(z.read(next((a for a in z.namelist() if a.endswith('end2end.onnx')))), sess_options=opts, providers=['CPUExecutionProvider'])
    mean = np.array([123.675, 116.28, 103.53], dtype='float32')
    std = np.array([58.395, 57.12, 57.375], dtype='float32')

    skip_verification = .65 if verify_moderate else .55

    def supported(im, q):
        if q[0] >= skip_verification:
            return True
        xy = np.array(list(q[1].values()))
        (lo, hi) = (xy.min(axis=0), xy.max(axis=0))
        span = max((hi[1] - lo[1]) * 1.55, (hi[0] - lo[0]) * 1.8)
        (left, top) = (lo + hi) / 2 - [0.375 * span, 0.56 * span]
        step = span / 256
        src = im.transform((192, 256), Image.Transform.AFFINE, (step, 0, left, 0, step, top), Image.Resampling.BILINEAR)
        x = ((np.asarray(src, dtype=np.float32) - mean) / std).transpose(2, 0, 1)[None]
        (xx, yy) = verify.run(None, {verify.get_inputs()[0].name: x})
        confirmed = 0
        for (j, pt) in q[1].items():
            for k in (j, j + 1 if j % 2 else j - 1):
                if min(xx[0, k].max(), yy[0, k].max()) < 0.55:
                    continue
                candidate = np.array([left + np.argmax(xx[0, k]) * step * 0.5, top + np.argmax(yy[0, k]) * step * 0.5])
                if np.linalg.norm(candidate - pt) < span * 0.1:
                    confirmed += 1
                    break
        return confirmed >= 4

    def select(raw, flipped):
        out = []
        for q in sorted(raw + flipped, key=lambda s: -s[0]):
            other = flipped if any((z is q for z in raw)) else raw
            if q[0] < 0.55 and (not any((close(q, z) for z in other))):
                continue
            if any((close(q, z) for z in out)):
                continue
            out.append(q)
        return out

    def infer(frame):
        raw = estimate(frame)
        initial = [q[1] for q in raw if q[0] >= 0.4]
        checked = [q[1] for q in select(raw, estimate(frame, True)) if supported(frame, q)]
        return (initial, checked)
    return (infer, estimate, supported) if include_tiles else infer
