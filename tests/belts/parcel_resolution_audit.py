"""Cross source detail and inference resolution with the same parcel mask weights."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np
from parcel_instance_masks import encode_instances, load_model


def export(weights, dataset, archive, output, source_size=None, model_size=None):
    names = json.loads((dataset/'names.json').read_text())
    rgb = np.memmap(dataset/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    model = load_model(weights)
    output.mkdir(parents=True, exist_ok=False)
    with ZipFile(archive) as sources:
        for native in ((False, True) if source_size is None else (source_size == 640,)):
            for size in ((320, 640) if model_size is None else (model_size,)):
                path = output/f'source-{640 if native else 304}-model-{size}.jsonl'
                with path.open('w') as stream:
                    for start in range(0, len(names), 8):
                        batch = names[start:start+8]
                        if native:
                            images = [cv2.imdecode(np.frombuffer(sources.read(name), np.uint8), cv2.IMREAD_COLOR)
                                      for name in batch]
                            if any(im is None or im.shape != (640, 640, 3) for im in images):
                                raise ValueError('Expected 640px Package-Seg originals')
                        else:
                            images = [np.ascontiguousarray(im[..., ::-1]) for im in rgb[start:start+8]]
                        results = model.predict(images, imgsz=size, conf=.25, retina_masks=True,
                                                device='cpu', verbose=False)
                        for name, result in zip(batch, results, strict=True):
                            runs = []
                            if len(result.boxes):
                                masks = result.masks.data.cpu().numpy()
                                if native:
                                    masks = np.stack([cv2.resize(m.astype(np.uint8), (304, 304),
                                                      interpolation=cv2.INTER_NEAREST_EXACT) for m in masks])
                                if masks.shape != (len(result.boxes), 304, 304):
                                    raise ValueError('Audit mask size mismatch')
                                runs = encode_instances(masks.astype(bool), result.boxes.conf.cpu().numpy())
                            stream.write(json.dumps(dict(image=name, runs=runs))+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('weights','dataset','archive','output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--source-size', choices=(304, 640), type=int)
    parser.add_argument('--model-size', choices=(320, 640), type=int)
    export(**vars(parser.parse_args()))
