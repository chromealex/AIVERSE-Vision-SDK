"""Fixed benchmark backend, loaded after verifying external model files."""
import zipfile
from math import dist
import numpy as np
from PIL import Image
import onnxruntime as rt

# COCO 17-point skeleton, in model index order. The nose maps to itself.
COCO_FLIP = (0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15)


def unmirror_pose(pose, width):
    """Return reflected model output to the source image and anatomical sides."""
    return {COCO_FLIP[joint]: (width - 1 - x, y) for joint, (x, y) in pose.items()}


def mirror_agreement(pose, opposite):
    """Compare corresponding anatomical joints after reflecting the other view."""
    ys = [y for _, y in pose.values()]
    tolerance = 0.08 * (max(ys) - min(ys))
    if tolerance <= 0:
        return False
    matches = set()
    for joint, point in pose.items():
        if joint in opposite and dist(point, opposite[joint]) <= tolerance:
            matches.add(joint)
    return len(matches) >= 6 and min(matches) <= 8 and max(matches) >= 13


def prepare(image, mirror=False, *, out=None):
    """Resize into the model's planar BGR layout without a second float copy."""
    if mirror:
        image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    factor = 640 / max(image.size)
    size = tuple(round(d * factor) for d in image.size)
    resized = image.resize(size, Image.Resampling.BILINEAR)
    src = np.empty((1, 3, 640, 640), dtype=np.float32) if out is None else out
    if size != (640, 640):
        src.fill(114)
    src[0, :, :size[1], :size[0]] = np.asarray(resized).transpose(2, 0, 1)[::-1]
    return src


def tile_batches(parts, pool, session, decode, single, buffers):
    """Keep order and use the single-image session for any incomplete group."""
    size = buffers.shape[1]
    def fill(pair):
        image, dest = pair
        prepare(image, out=dest)
    def submit(group, index):
        data = buffers[index % 2]
        work = [(image, data[i:i+1]) for i, image in enumerate(group)]
        return data, (pool.map(fill, work) if pool else map(fill, work))
    count = len(parts) // size * size
    pending = submit(parts[:size], 0) if count else None
    for start in range(0, count, size):
        data, work = pending
        list(work)
        stop = start + size
        pending = submit(parts[stop:stop+size], stop // size) if stop < count else None
        boxes, joints = session.run(None, {'input': data})
        for im, b, j in zip(parts[start:stop], boxes, joints, strict=True):
            yield decode(im, False, b, j)
    for image in parts[count:]:
        yield single(image)


def concurrent_tiles(parts, pool, session, decode, single, buffers):
    """Run up to three complete batches. Never share a writable input between calls."""
    size = buffers.shape[1]
    count = len(parts) // size * size
    def fill(pair):
        im, dest = pair
        prepare(im, out=dest)
    for start in range(0, count, size * len(buffers)):
        pending = []
        try:
            for i, data in enumerate(buffers):
                offset = start + i * size
                if offset >= count:
                    break
                group = parts[offset:offset+size]
                list(pool.map(fill, [(im, data[j:j+1]) for j, im in enumerate(group)]))
                pending.append((group, pool.submit(session.run, None, {'input': data})))
            for group, future in pending:
                boxes, joints = future.result()
                for im, b, j in zip(group, boxes, joints, strict=True):
                    yield decode(im, False, b, j)
        finally:
            # Finish readers before a failed or cancelled frame can reuse the buffers.
            for _, future in pending:
                future.exception()
    for im in parts[count:]:
        yield single(im)


def cached_model(data, providers, batch):
    """Optional Core ML compilation cache. Separate graphs and static batch sizes."""
    import os
    folder = os.getenv('AIVERSE_POSE_COREML_CACHE')
    if not folder or not isinstance(providers[0], tuple) or providers[0][0] != 'CoreMLExecutionProvider':
        return data, providers
    import hashlib
    import onnx
    from pathlib import Path
    root = Path(folder).resolve()
    root.mkdir(exist_ok=True, parents=True)
    name, flags = providers[0]
    key = hashlib.sha256(data)
    key.update(repr((batch, rt.__version__, sorted(flags.items()))).encode())
    graph = onnx.load_model_from_string(data)
    prop = graph.metadata_props.add()
    prop.key, prop.value = 'COREML_CACHE_KEY', key.hexdigest()[:40]
    return graph.SerializeToString(), [(name, dict(flags, ModelCacheDirectory=str(root))), *providers[1:]]


def load(runtime, *, include_tiles=False, verify_moderate=False, coreml=False, batch_tiles=False, small_poses=False, fast_batches=False, cpu_threads=4):
    if fast_batches and not batch_tiles:
        raise ValueError("Fast batches require batched tiles")
    if batch_tiles and not (coreml and include_tiles):
        raise ValueError("Batched tiles require Core ML and tile evaluation")
    opts = rt.SessionOptions()
    if cpu_threads < 1:
        raise ValueError("CPU thread count must be positive")
    opts.intra_op_num_threads = cpu_threads
    if fast_batches:
        opts.add_session_config_entry('session.intra_op.allow_spinning', '0')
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
        model = archive.read('end2end.onnx')
    if fast_batches:
        from compact import compact
        model = compact(model)
    def session(options):
        if fast_batches:
            options.add_session_config_entry('session.intra_op.allow_spinning', '0')
        data, engines = cached_model(model, providers, 1 if options is primary else 5)
        result = rt.InferenceSession(data, sess_options=options, providers=engines)
        if coreml and 'CoreMLExecutionProvider' not in result.get_providers():
            raise RuntimeError('Core ML initialization fell back to CPU')
        return result

    sess = session(primary)
    if batch_tiles:
        batch_options = rt.SessionOptions()
        batch_options.intra_op_num_threads = 2
        batch_options.add_free_dimension_override_by_name('batch', 5)
        batched = session(batch_options)
        # Bounded workspace for one offline stream. Inputs stay live until inference returns.
        buffers = np.empty((3 if fast_batches else 2, 5, 3, 640, 640), dtype=np.float32)
        def many(parts, pool):
            if fast_batches and pool is not None:
                return concurrent_tiles(parts, pool, batched, decode, estimate, buffers)
            return tile_batches(parts, pool, batched, decode, estimate, buffers)
    links = [(5, 6), (5, 7), (7, 9), (6, 8), (8, 10), (5, 11), (6, 12), (11, 12), (11, 13), (13, 15), (12, 14), (14, 16)]

    def estimate(im, mirror=False, prepared=None):
        if prepared is None:
            prepared = prepare(im, mirror)
        (boxes, kps) = sess.run(None, {'input': prepared})
        return decode(im, mirror, boxes[0], kps[0])

    def decode(im, mirror, boxes, kps):
        w, h = im.size
        a = 640 / max(w, h)
        poses = []
        for (box, pts) in zip(boxes, kps, strict=True):
            if box[4] < (.15 if small_poses else .30):
                continue
            p = {i: (round(x / a), round(y / a)) for (i, (x, y, score)) in enumerate(pts) if i >= 5 and score >= 0.55 and (0 <= x < w * a) and (0 <= y < h * a)}
            edges = [(p[i], p[j]) for (i, j) in links if i in p and j in p]
            if len(edges) >= 3 and len(p) >= 4:
                if mirror:
                    p = unmirror_pose(p, w)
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

    def supported(im, q, *, force=False):
        if not force and q[0] >= skip_verification:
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

    def infer(frame, *, include_selected=False, compare_agreement=False, batch_mirror=False, mirror_pool=None):
        if mirror_pool is not None:
            if coreml or batch_mirror:
                raise ValueError('Concurrent mirror inference requires separate CPU calls')
            pending = mirror_pool.submit(estimate, frame, True)
            try:
                raw = estimate(frame)
            finally:
                pending.exception()
            flipped = pending.result()
        elif batch_mirror:
            if coreml:
                raise ValueError('Mirror batching requires the dynamic CPU session')
            inputs = np.empty((2, 3, 640, 640), dtype=np.float32)
            prepare(frame, out=inputs[:1])
            prepare(frame, mirror=True, out=inputs[1:])
            boxes, joints = sess.run(None, {'input': inputs})
            raw, flipped = [decode(frame, mirror, b, j)
                            for mirror, b, j in zip((False, True), boxes, joints, strict=True)]
        else:
            raw, flipped = estimate(frame), estimate(frame, True)
        raw = [q for q in raw if q[0] >= .30]
        flipped = [q for q in flipped if q[0] >= .30]
        initial = [q[1] for q in raw if q[0] >= 0.4]
        selected = select(raw, flipped)
        checked = [q[1] for q in selected if supported(frame, q)]
        if compare_agreement:
            accepted = {id(p) for p in checked}
            original = {id(q) for q in raw}
            recovered = [q[1] for q in selected if id(q[1]) not in accepted
                         and any(mirror_agreement(q[1], z[1])
                                 for z in (flipped if id(q) in original else raw))]
            return initial, [q[1] for q in selected], checked, checked + recovered
        if include_selected:
            return initial, [q[1] for q in selected], checked
        return (initial, checked)
    if batch_tiles:
        return infer, estimate, supported, many
    return (infer, estimate, supported) if include_tiles else infer
