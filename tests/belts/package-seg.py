"""Decode the selected Package-Seg split without extracting archive paths."""
import json,zipfile,subprocess
from parcel_split import arguments, frames
args = arguments()
out = args.folder
out.mkdir(exist_ok=True,parents=True)
with zipfile.ZipFile(args.archive) as z:
    names = frames(z.namelist(), args.development)
    if (out/'names.json').exists() and json.loads((out/'names.json').read_text()) != names:
        raise ValueError('Choose a separate output directory for each split')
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
