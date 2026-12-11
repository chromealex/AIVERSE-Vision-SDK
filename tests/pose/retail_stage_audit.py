"""Count where annotated figures are lost in a fixed retail skeleton review."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import onnxruntime as rt
from backend import load, prepare
from evaluate import read_checked
from mall_review import assign, ENTRANCE, ENTRANCE_SHA, references
from shop_camera_audit import studio_samples


def box_iou(a, b):
    overlap = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1])-overlap
    return overlap/union if union > 0 else 0


def inspect(root, folder, output):
    read_checked(root)
    source, xml, length = ENTRANCE[0]
    video, labels = folder/(source+'.mpg'), folder/(xml+'.xml')
    for f in (video, labels):
        if hashlib.sha256(f.read_bytes()).hexdigest() != ENTRANCE_SHA[f.name]:
            raise ValueError(f'Unexpected file {f.name}')
    refs = references(labels, source, length)
    opts = rt.SessionOptions()
    opts.intra_op_num_threads = 4
    with ZipFile(root/'Runtime/rtmo.zip') as archive:
        raw = rt.InferenceSession(archive.read('end2end.onnx'), sess_options=opts,
                                  providers=['CPUExecutionProvider'])
    infer = load(root/'Runtime')
    totals = Counter()
    by_height = {}
    frames = []
    for (index, rows), im in zip(refs.items(), studio_samples(video), strict=True):
        _, selected, checked = infer(im, include_selected=True)
        def matched(poses):
            return set(assign(rows, [{j: (x*.6, y*.6) for j,(x,y) in p.items()} for p in poses]))
        visible = matched(checked)
        proposed = matched(selected)
        # Raw boxes diagnose spatial coverage only. Nearby annotations may overlap
        # the same candidate, so these rows do not measure additional detections.
        candidates = []
        for mirror in (False, True):
            boxes, _ = raw.run(None, {'input': prepare(im, mirror)})
            for box in boxes[0]:
                if box[4] <= 0:
                    continue
                x,y,r,b,conf = map(float,box[:5])
                if mirror:
                    x,r = im.width-r,im.width-x
                candidates.append(([x*.6,y*.6,r*.6,b*.6],conf))
        counts = Counter()
        for j, row in enumerate(rows):
            if j in visible:
                reason = 'checked'
            elif j in proposed:
                reason = 'lost_at_verification'
            else:
                confidence = max((c for box,c in candidates if box_iou(box,row['box'])>=.5), default=0)
                reason = ('raw_box_at_default_threshold' if confidence>=.30 else
                          'only_lower_confidence_box' if confidence else 'no_overlapping_raw_box')
            height = row['box'][3]-row['box'][1]
            group = 'below_40px' if height < 40 else '40_to_79px' if height < 80 else '80px_or_more'
            by_height.setdefault(group, Counter())[reason] += 1
            counts[reason] += 1
        counts['unmatched_checked'] = len(checked)-len(visible)
        counts['unmatched_selected'] = len(selected)-len(proposed)
        frames.append(dict(index=index, counts=dict(counts)))
        totals.update(counts)
    report = dict(clip=source, references=sum(map(len, refs.values())), totals=dict(totals), by_height=by_height, frames=frames)
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(report['totals'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('root','folder','output'):
        parser.add_argument(key,type=Path)
    inspect(**vars(parser.parse_args()))
