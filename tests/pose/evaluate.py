"""Reproduce the fixed, local, still-frame benchmark. No live or tracking interfaces."""
from collections import defaultdict
from pathlib import Path
from statistics import mean
import argparse
import hashlib
import io
import json
import subprocess
import time

from PIL import Image, ImageDraw
from metrics import JOINTS, score, summarize

HERE = Path(__file__).resolve().parent


def read_checked(root):
    for name, digest in json.loads((HERE / "assets.json").read_text()).items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected benchmark asset {name}")


def decode(root, key, index, original=False):
    if original:
        source = root / f"Docks-{key[-1]}-1080.webm"
        inputs = ["-ss", "7.5", "-i", str(source)]
        vf = "fps=12,"
    else:
        inputs = ["-i", str(root / "Runtime" / (key + ".mp4"))]
        vf = ""
    args = ["ffmpeg", "-nostdin", "-loglevel", "error", *inputs,
            "-vf", vf + f"select=eq(n\\,{index})", "-frames:v", "1",
            "-f", "image2pipe", "-vcodec", "png", "-"]
    frame = subprocess.check_output(args)
    return Image.open(io.BytesIO(frame)).convert("RGB")


def associate(rows, poses):
    """Match distinct, non-overlapping manually annotated test subjects once."""
    available = list(poses)
    output = []
    for row in rows:
        l,t,r,b = row["box"]
        candidates = []
        for i, joints in enumerate(available):
            x = mean(p[0] for p in joints.values())
            y = mean(p[1] for p in joints.values())
            if l <= x <= r and t <= y <= b:
                candidates.append(((x-(l+r)/2)**2 + (y-(t+b)/2)**2, i))
        output.append(available.pop(min(candidates)[1]) if candidates else {})
    return output


def proof(im, rows, pairs, out):
    left = im.copy()
    right = im.copy()
    d, e = ImageDraw.Draw(left), ImageDraw.Draw(right)
    for row in rows:
        d.rectangle(row["box"], outline="#ffcc5e", width=1)
    for _, (x,y), pred, delta, tol in pairs:
        d.ellipse((x-4,y-4,x+4,y+4), "#ffd36b", "#061a29", 1)
        if pred is None:
            e.line((x-4,y-4,x+4,y+4),"#ff5470",3)
            e.line((x-4,y+4,x+4,y-4),"#ff5470",3)
        else:
            a,b = pred
            color = "#56efd0" if delta <= tol else "#ff9d47"
            e.line((x,y,a,b),color,2)
            e.ellipse((a-4,b-4,a+4,b+4),color,"#061a29",1)
    # Display crop only, applied after full-frame model inference.
    rect = (max(0,min(r["box"][0] for r in rows)-25),max(0,min(r["box"][1] for r in rows)-25),
            min(im.width,max(r["box"][2] for r in rows)+25),min(im.height,max(r["box"][3] for r in rows)+25))
    a,b = left.crop(rect),right.crop(rect)
    panel = Image.new("RGB",(2*a.width+6,a.height),"#071827")
    panel.paste(a);panel.paste(b,(a.width+6,0))
    panel.resize((panel.width*2,panel.height*2),Image.Resampling.LANCZOS).save(out)


def evaluate(root, output):
    read_checked(root)
    from backend import load
    infer = load(root / "Runtime")
    output.mkdir(parents=True,exist_ok=True)
    records = json.loads((HERE / "reference.json").read_text())
    frames = defaultdict(list)
    for row in records:
        frames[row["clip"], row["frame"]].append(row)
    results, pools, timings = [], defaultdict(list), []
    for (key,index), rows in frames.items():
        im = decode(root,key,index)
        t = time.perf_counter()
        before,after = infer(im)
        timings.append(time.perf_counter()-t)
        item = {"clip":key,"index":index,"poses":len(after)}
        for name, poses in (("initial",before),("checked",after)):
            pairs = [p for r,q in zip(rows,associate(rows,poses)) for p in score(r,q)]
            item[name] = summarize(pairs)
            pools[key,name].extend(pairs)
            pools["all",name].extend(pairs)
        if key.startswith("dock"):
            hd = decode(root,key,index,True)
            _,other = infer(hd)
            item["poses_at_1080p"] = len(other)
            item["pixels_high_at_model_input"] = round((rows[0]["box"][3]-rows[0]["box"][1])*640/im.width,1)
        proof(im,rows,pairs,output/f"{key}-{index}.png")
        results.append(item)
    report = {"frames":results,"count":len(frames),"mean_inference_ms":round(mean(timings)*1000,2),
              "summary":{k:{m:summarize(pools[k,m]) for m in ["initial","checked"]}
                         for k in ["shop","new","dock-1","dock-2","all"]},
              "by_joint":{j:summarize([p for p in pools["all","checked"] if p[0]==j]) for j in JOINTS}}
    (output / "joints.json").write_text(json.dumps(report,indent=2)+"\n")
    html = (HERE / "report.tpl").read_text().replace("##DATA##",json.dumps(report))
    (output / "index.html").write_text(html)
    print(json.dumps(report["summary"],indent=1))


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--assets",type=Path,default=HERE.parent)
    parser.add_argument("--out",type=Path,default=HERE.parent / "Joint-Review")
    args=parser.parse_args()
    evaluate(args.assets.resolve(),args.out.resolve())
