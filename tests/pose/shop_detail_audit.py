"""Compare full-frame shop poses with a second full-coverage pass on native-resolution tiles."""
from pathlib import Path
import argparse
import json
import subprocess
import time
from PIL import Image
import tile_review as model
from census import classify, aggregate
from evaluate import decode
from backend import load


def compare(root, output):
    model.root=root
    model.initialize(verify_moderate=True)
    studio_infer=load(root/"Runtime")
    rows=[r for r in json.loads(Path(__file__).with_name('census.json').read_text()) if r['clip']=='shop']
    rows += [dict(clip='empty',frame=i,people=[],uncertain=[]) for i in range(18)]
    out=[]
    for row in rows:
        im=decode(root,row['clip'],row['frame'])
        size=tuple(round(v*640/max(im.size)) for v in im.size)
        # FFmpeg uses bicubic for the Studio downsize. Pass the original resolution to the tile pass.
        data=subprocess.check_output(['ffmpeg','-v','error','-i',str(root/'Runtime'/(row['clip']+'.mp4')),'-vf',f"select=eq(n\\,{row['frame']}),scale={size[0]}:{size[1]}",'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'])
        scaled=Image.frombytes('RGB',size,data)
        _,base=studio_infer(scaled)
        base=[{j:(x*im.width/size[0],y*im.height/size[1]) for j,(x,y) in pose.items()} for pose in base]
        start=time.perf_counter()
        extra,_=model.expanded(im,base,.4)
        out.append(dict(clip=row['clip'],frame=row['frame'],before=classify(row['people'],row['uncertain'],base),after=classify(row['people'],row['uncertain'],extra),extra_seconds=time.perf_counter()-start))
    summary={c:{k:aggregate([r[k] for r in out if r['clip']==c]) for k in ('before','after')} for c in ('shop','empty')}
    output.write_text(json.dumps(dict(summary=summary,frames=out),indent=2))
    print(summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    compare(args.root, args.output)
