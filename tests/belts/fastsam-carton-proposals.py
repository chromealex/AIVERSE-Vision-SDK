"""Generate fixed experimental carton proposals using pixels and image names only."""
import argparse
import io
import json
import zipfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps
from ultralytics import FastSAM

from parcel_instance_masks import encode_instances, load_model

SIDE = 304
OPTIONS = dict(device='cpu', retina_masks=True, verbose=False)


def views(dataset, images, archive):
    names = json.loads((dataset / 'names.json').read_text())
    pixels = None if images or archive else np.memmap(dataset/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names),SIDE,SIDE,3)
    with zipfile.ZipFile(archive) if archive else __import__('contextlib').nullcontext() as zipped:
        for i, name in enumerate(names):
            if pixels is not None:
                yield name, Image.fromarray(pixels[i])
                continue
            with Image.open(images / name if images else io.BytesIO(zipped.read(name))) as raw:
                yield name, ImageOps.exif_transpose(raw).convert('RGB')


def bgr(image, size):
    rgb = np.asarray(image.resize((size,size), Image.Resampling.BILINEAR))
    return np.ascontiguousarray(rgb[:,:,::-1])


def masks(result, rect):
    if result.masks is None:
        return []
    x,y,r,b = rect
    entries = []
    for mask, confidence in zip(result.masks.data.cpu().numpy(),result.boxes.conf.cpu().numpy(),strict=True):
        field = np.zeros((SIDE,SIDE),bool)
        field[y:b,x:r] = cv2.resize(mask,(r-x,b-y),interpolation=cv2.INTER_AREA) >= .5
        entries.append((field,float(confidence)))
    return entries


def extra_masks(proposals, support, occupied):
    ranked = []
    for order, (mask, confidence) in enumerate(proposals):
        area = int(mask.sum())
        if area < 100 or area > SIDE*SIDE*.5 or (mask & occupied).sum() > .2*area:
            continue
        for index,(evidence,_) in enumerate(support):
            intersect = int((mask & evidence).sum())
            union = area + int(evidence.sum()) - intersect
            if intersect >= .50 * union:
                ranked.append((intersect/union,confidence,order,index))
    seen_masks, seen_support, extras = set(),set(),[]
    for _,_,order,index in sorted(ranked,key=lambda item:(-item[0],-item[1],item[2],item[3])):
        if order in seen_masks or index in seen_support:
            continue
        mask = proposals[order][0]
        visible = mask & ~occupied
        if visible.sum() < .80*mask.sum():
            continue
        extras.append(visible)
        occupied |= visible
        seen_masks.add(order)
        seen_support.add(index)
    return extras


def infer(pilot, sam, image):
    full = bgr(image,640)
    direct = masks(pilot.predict(full,imgsz=640,conf=.08,**OPTIONS)[0],(0,0,SIDE,SIDE))
    strong = [(mask,score) for mask,score in direct if score >= .25]
    baseline = encode_instances(np.stack([m for m,_ in strong]),np.array([s for _,s in strong])) if strong else []
    occupied = np.logical_or.reduce([m for m,_ in strong]) if strong else np.zeros((SIDE,SIDE),bool)
    result = sam.predict(full,imgsz=640,conf=.40,iou=.90,**OPTIONS)[0]
    proposals = masks(result,(0,0,SIDE,SIDE))
    if not proposals:
        return baseline,baseline
    ends = [(0.,.6),(.4,1.)]
    tiles,rects = [],[]
    w,h = image.size
    for top,bottom in ends:
        for left,right in ends:
            rect = (left,top,right,bottom)
            tile = image.crop(tuple(round(v*s) for v,s in zip(rect,(w,h,w,h))))
            tiles.append(bgr(tile,320))
            rects.append(tuple(round(v*SIDE) for v in rect))
    support = direct.copy()
    for prediction,rect in zip(pilot.predict(tiles,imgsz=320,conf=.25,**OPTIONS),rects,strict=True):
        support.extend(masks(prediction,rect))
    extras = extra_masks(proposals,support,occupied.copy())
    encoded = encode_instances(np.stack(extras),np.arange(len(extras),0,-1)) if extras else []
    return baseline,baseline+encoded


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('pilot','sam','dataset','out'):
        parser.add_argument(key,type=Path)
    src = parser.add_mutually_exclusive_group()
    src.add_argument('--images',type=Path)
    src.add_argument('--archive',type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    pilot,sam = load_model(args.pilot), FastSAM(args.sam)
    with (args.out/'baseline.jsonl').open('w',buffering=1) as first, (args.out/'combined.jsonl').open('w',buffering=1) as second:
        for name,image in views(args.dataset,args.images,args.archive):
            before,after = infer(pilot,sam,image)
            for stream,runs in ((first,before),(second,after)):
                stream.write(json.dumps({'image':name,'runs':runs},separators=(',',':'))+'\n')
