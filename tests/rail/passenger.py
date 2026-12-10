"""Reproduce the fixed, silent passenger train demonstration."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess as sp

SOURCE = '9639b8f827abf814f0355b4eb197bba3c69df5150ae1144c504be69c6cd578cb'
WEIGHTS = '85a76fe86dd8afe384648546b56a7a78580c7cb7b404fc595f97969322d502d5'
CREDIT = ('Саныч82 · EP2DM-0217 arriving at station · CC BY 3.0 '
          'https://creativecommons.org/licenses/by/3.0/ · '
          'https://commons.wikimedia.org/wiki/File:EP2DM-0217_arriving_at_station.webm '
          '· silent excerpt, resized with train captions')


def panels(boxes):
    """Avoid a second caption on a window or carriage inside a larger train."""
    def area(b):
        return (b[2]-b[0])*(b[3]-b[1])

    keep = []
    for box in sorted(boxes, key=area, reverse=True):
        x, y, r, b = box
        if area(box) <= 0:
            raise ValueError('Invalid train rectangle')
        if all(max(0, min(r, u)-max(x, a))*max(0, min(b, v)-max(y, t)) < .80*area(box)
               for a, t, u, v in keep):
            keep.append(box)
    return keep


def run(source, weights, output):
    for path, digest in [(source, SOURCE), (weights, WEIGHTS)]:
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected passenger demo file {path}')
    import torch
    from PIL import Image, ImageDraw, ImageFont
    from ultralytics import YOLO
    torch.set_num_threads(4)
    model = YOLO(weights)
    if model.names[6] != 'train':
        raise ValueError('Unexpected label map')
    font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf', 19)
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    output.mkdir(parents=True, exist_ok=False)
    decode = ['ffmpeg', '-v', 'error', '-i', str(source), '-vf', 'fps=12,scale=1280:720',
              '-frames:v', '144', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
    encode = ['ffmpeg', '-n', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
              '-s', '1280x720', '-r', '12', '-i', '-', '-an', '-vcodec', 'libx264',
              '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags',
              '+faststart', '-metadata', 'comment='+CREDIT, str(output/'passenger.mp4')]
    raw, shown = [], []
    with sp.Popen(decode, stdout=sp.PIPE) as reader, sp.Popen(encode, stdin=sp.PIPE) as writer:
        with reader.stdout, writer.stdin:
            for _ in range(36):
                frames = [Image.frombytes('RGB', (1280,720), reader.stdout.read(1280*720*3))
                          for _ in range(4)]
                results = model.predict(frames, classes=[6], conf=.4, imgsz=960,
                                        device=device, verbose=False)
                for frame, result in zip(frames, results, strict=True):
                    boxes = result.boxes.xyxy.cpu().tolist()
                    captions = panels(boxes)
                    raw.append(len(boxes))
                    shown.append(len(captions))
                    draw = ImageDraw.Draw(frame)
                    for i, rect in enumerate(captions):
                        x, y, r, t = map(round, rect)
                        color, ink = '#65f1d0', '#061728'
                        draw.rounded_rectangle((x,y,r,t), 6, outline=ink, width=4)
                        draw.rounded_rectangle((x+1,y+1,r-1,t-1), 5, outline=color, width=2)
                        u = max(68, min(1212, (x+r)//2))
                        v = y-43-i*46 if y>80+i*46 else min(695,t+44)
                        for fill, width in [(ink,4), (color,2)]:
                            draw.line([(u,y if v<y else t),(u,v)], fill, width)
                        draw.rounded_rectangle((u-58,v-19,u+58,v+19), 9, fill=ink, outline=color, width=2)
                        draw.text((u,v), 'Поезд', font=font, fill='white', anchor='mm')
                    if len(raw)==68:
                        frame.save(output/'preview.jpg', quality=94)
                    writer.stdin.write(frame.tobytes())
        if reader.wait() or writer.wait() or len(raw)!=144:
            raise RuntimeError('Incomplete demo')
    report = dict(credit=CREDIT, device=device, raw=raw, displayed=shown)
    (output/'counts.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print('Frames with one train box, before and after layout:', raw.count(1), shown.count(1))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source','weights','output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.source, args.weights, args.output)
