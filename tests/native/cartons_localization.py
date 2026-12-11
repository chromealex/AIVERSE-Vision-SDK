"""Measure dense proposal coverage on the labelled cartons.mp4 conveyor frames."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from slam_localization import iou


def review(video, trace, binary):
    belts = Path(__file__).resolve().parents[1] / 'belts'
    reference = json.loads((belts/'cartons-reference.json').read_text())
    digest = json.loads((belts/'parcel-passes.json').read_text())['cartons.mp4']['sha256']
    if hashlib.sha256(video.read_bytes()).hexdigest() != digest:
        raise ValueError('Unexpected cartons.mp4 recording')
    for width, height in [(304,304), (304,171), (160,90)]:
        left, top = (304-width)//2, (304-height)//2
        filters = f'fps=1,scale={width}:{height},format=rgb24,pad=304:304:{left}:{top}'
        rgb = subprocess.check_output(['ffmpeg','-v','error','-i',video,'-vf',filters,
                                      '-f','rawvideo','-pix_fmt','rgb24','-'])
        if len(rgb) != len(reference)*304*304*3:
            raise ValueError('Incorrect sample length')
        def run(*command):
            return list(map(json.loads, subprocess.check_output(command, input=rgb).splitlines()))
        normal, weak, final = run(trace), run(trace,'--weak'), run(binary,'--printed-cartons')
        stages = {name:[] for name in ('raw','suppressed','weak_raw','final')}
        accepted = 0
        for labels, a, b, output in zip(reference, normal, weak, final, strict=True):
            accepted += a['acceptedFrame']
            for x,y,w,h in labels:
                target = [left+x*width/360, top+y*height/202, w*width/360, h*height/202]
                for name, candidates in [('raw',a['beforeSuppression']),('suppressed',a['proposals']),
                                         ('weak_raw',b['beforeSuppression']),('final',output['objects'])]:
                    stages[name].append(max((iou(target, box) for box in candidates),default=0))
        print(json.dumps(dict(source=[width,height], accepted=accepted,
            predictions=sum(len(s['objects']) for s in final),
            coverage={name:dict(hits=sum(v>=.5 for v in scores), best=round(max(scores),3))
                      for name,scores in stages.items()})))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('video','trace','binary'):
        parser.add_argument(key, type=Path)
    review(**vars(parser.parse_args()))
