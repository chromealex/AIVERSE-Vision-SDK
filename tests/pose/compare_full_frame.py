"""Compare the initial and verified full-frame pose outputs against CAVIAR boxes."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
from xml.etree import ElementTree

from PIL import Image

from backend import load
from mall_review import assign, references


def compare(video, xml, infer):
    length = len(ElementTree.parse(xml).getroot().findall('frame'))
    sampled = references(xml, video.stem, length)
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(video), '-vf',
               "select=eq(mod(n\\,25)\\,12),scale=640:480", '-fps_mode', 'passthrough',
               '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
    frames = []
    totals = Counter()
    with subprocess.Popen(command, stdout=subprocess.PIPE) as reader:
        try:
            for index, rows in sampled.items():
                pixels = reader.stdout.read(640 * 480 * 3)
                frame = Image.frombytes('RGB', (640, 480), pixels)
                boxes = [dict(box=[v * 640 / 384 for v in row['box']]) for row in rows]
                initial, selected, verified, candidate = infer(frame, compare_agreement=True)
                before = set(assign(boxes, initial))
                middle = set(assign(boxes, selected))
                after = set(assign(boxes, verified))
                proposed = set(assign(boxes, candidate))
                counts = dict(annotated=len(rows), candidateMatched=len(proposed),
                              candidateUnmatched=len(candidate)-len(proposed),
                              candidateLost=len(after-proposed), candidateGained=len(proposed-after), initialMatched=len(before),
                              verifiedMatched=len(after), initialUnmatched=len(initial)-len(before),
                              verifiedUnmatched=len(verified)-len(after), gained=len(after-before),
                              lost=len(before-after), selectedMatched=len(middle),
                              selectedUnmatched=len(selected)-len(middle),
                              selectionLost=len(before-middle), selectionGained=len(middle-before),
                              verificationLost=len(middle-after), verificationGained=len(after-middle))
                frames.append(dict(frame=index, **counts))
                totals.update(counts)
            if reader.stdout.read(1) or reader.wait():
                raise ValueError('Decoded samples do not agree with annotation length')
        finally:
            reader.stdout.close()
            if reader.poll() is None:
                reader.kill()
    return dict(clip=video.stem, totals=dict(totals), frames=frames)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runtime', type=Path)
    parser.add_argument('data', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--extra', nargs=2, type=Path, action='append', default=[],
                        metavar=('VIDEO', 'XML'), help='Additional annotated 384x288 CAVIAR clip')
    args = parser.parse_args()
    infer = load(args.runtime)
    reports = []
    for view, prefix in [('cor', 'c'), ('front', 'f')]:
        reports.append(compare(args.data / f'EnterExitCrossingPaths1{view}.mpg',
                               args.data / f'{prefix}eecp1gt.xml', infer))
    for video, xml in args.extra:
        reports.append(compare(video, xml, infer))
    args.output.write_text(json.dumps(reports, indent=2) + '\n')
    for report in reports:
        print(report['clip'], len(report['frames']), report['totals'])
