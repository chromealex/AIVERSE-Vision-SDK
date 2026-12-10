"""Generate quality training rows using the same quantized detector as Studio."""
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import zipfile

import numpy as np
from PIL import Image
from train_dense_parcels import training_names, sorting_samples


def write(out, group, rgb, boxes):
    header = json.dumps(dict(group=group, boxes=boxes)).encode()
    out.write(struct.pack('<I', len(header)))
    out.write(header)
    out.write(rgb)


def main(archive, sorting):
    script = Path(__file__).with_name('quality-data.cjs')
    with subprocess.Popen(['node', script], stdin=subprocess.PIPE) as proc:
        with zipfile.ZipFile(archive) as z:
            train, dense = training_names(z.namelist())
            for i, name in enumerate(train+dense):
                boxes = []
                for line in z.read(name.replace('images/', 'labels/')[:-3]+'txt').splitlines():
                    pts = np.array(line.split()[1:],float).reshape(-1,2)*304
                    boxes.append([*pts.min(0),*np.ptp(pts,axis=0)])
                with Image.open(io.BytesIO(z.read(name))) as im:
                    rgb = im.convert('RGB').resize((304,304),Image.Resampling.BICUBIC)
                write(proc.stdin, 0 if i < len(train) else 1, rgb.tobytes(), boxes)
        images, labels = sorting_samples(sorting)
        for im, target in zip(images,labels):
            boxes = []
            for j,i in np.argwhere(target[0]>0):
                _,dx,dy,lw,lh = target[:,j,i]
                if not (-.5 <= dx < .5 and -.5 <= dy < .5):
                    continue
                w,h = 3*np.exp(lw),5*np.exp(lh)
                boxes.append([float(v*304/28) for v in (i+.5+dx-w/2,j+.5+dy-h/2,w,h)])
            write(proc.stdin, 2, im.tobytes(), boxes)
        proc.stdin.write(bytes(4))
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('Proposal extraction failed')


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
