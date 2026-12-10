"""Rebuild appearance examples from held.mp4, reserving four frames for checks."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
import torch

from equipment import descriptors
from extract import Frozen


@torch.inference_mode()
def prepare(video, backbone, output):
    if hashlib.sha256(video.read_bytes()).hexdigest() != '94ba36ae4eda84888dcd52065cc49421f5786869be4adaddd061412da05dd0c7':
        raise ValueError('Expected the pinned held.mp4')
    rows = json.loads(Path(__file__).with_name('equipment-examples.json').read_text())
    if len(rows) != 12:
        raise ValueError('Expected twelve example frames')
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-nostdin', '-i', str(video),
        '-vf', r'select=eq(mod(n\,960)\,350),scale=304:304', '-frames:v', '12',
        '-fps_mode', 'passthrough', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'])
    rgb = torch.from_numpy(np.frombuffer(raw, np.uint8).reshape(12,304,304,3).copy())
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    encoder = Frozen(backbone, device, 48)
    samples = []
    for i, batch in enumerate(rgb.split(8)):
        features = encoder(batch.permute(0,3,1,2).contiguous().to(device)).half().float()
        crops = [a+b for a,b in rows[i*8:i*8+len(batch)]]
        samples.append(descriptors(features.contiguous().cpu(), crops))
    bank, check = samples
    labels = torch.tensor([y for arms, parcels in rows for y in [1]*len(arms)+[0]*len(parcels)])
    robot = bank[labels[:len(bank)] == 1]
    parcel = bank[labels[:len(bank)] == 0]
    normal = torch.nn.functional.normalize
    equipment = (normal(check) @ normal(robot).T).amax(1)
    packages = (normal(check) @ normal(parcel).T).amax(1)
    if not torch.equal((equipment >= .75) & (equipment-packages >= .17), labels[len(bank):].bool()):
        raise ValueError('Appearance check failed')
    with output.open('xb') as f:
        torch.save(dict(robot=robot, parcel=parcel), f)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('video', 'backbone', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    torch.set_num_threads(5)
    prepare(args.video, args.backbone, args.output)
