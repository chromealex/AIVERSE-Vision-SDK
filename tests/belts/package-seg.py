"""Decode the official Package-Seg test split without extracting archive paths."""
import json,sys,zipfile,subprocess
from pathlib import Path
out=Path(sys.argv[2])
out.mkdir(exist_ok=True,parents=True)
with zipfile.ZipFile(sys.argv[1]) as z:
    names=sorted(n for n in z.namelist() if n.startswith('images/test/') and n.endswith('.jpg'))
    if len(names)!=292: raise ValueError('Expected 292 test images')
    (out/"names.json").write_text(json.dumps(names))
    labels=[]
    for name in names:
        boxes=[]
        for line in z.read(name.replace('images/','labels/')[:-3]+'txt').decode().splitlines():
            values=list(map(float,line.split()[1:]))
            if len(values)<6 or len(values)%2: raise ValueError(f"Bad polygon in {name}")
            x,y=values[::2],values[1::2]
            boxes.append([min(x)*304,min(y)*304,(max(x)-min(x))*304,(max(y)-min(y))*304])
        labels.append(boxes)
    (out/'test.json').write_text(json.dumps(labels))
    subprocess.run(['ffmpeg','-v','error','-y','-f','image2pipe','-c:v','mjpeg','-i','-','-vf','scale=304:304','-pix_fmt','rgb24','-f','rawvideo',out/'test.rgb'],input=b''.join(z.read(n) for n in names),check=True)
