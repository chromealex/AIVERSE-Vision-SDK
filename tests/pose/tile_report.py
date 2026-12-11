"""Decode every rendered frame, validate the count of badges and summarize paired trials."""
from pathlib import Path
import json
import shutil
from overlay_audit import compare
from collections import Counter
import argparse
from readiness import audit_folder
from studio_review import package_review
import subprocess
import numpy as np

def verify(mp4,rows,width,height,*,slots=None):
    probe = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
        '-show_entries', 'stream=width,height', '-of', 'json', str(mp4)])
    stream, = json.loads(probe)['streams']
    if (stream['width'], stream['height']) != (width, height):
        raise ValueError(f"Unexpected encoded dimensions in {mp4}")
    with subprocess.Popen(['ffmpeg','-nostdin','-loglevel','error','-i',str(mp4),'-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE) as player:
        try:
            counts=[]
            while raw:=player.stdout.read(width*height*3):
                if len(raw) != width*height*3 or len(counts) >= len(rows):
                    raise ValueError(f"Unexpected decoded frame {len(counts)} in {mp4}")
                im=np.frombuffer(raw,'uint8').reshape(height,width,3)
                row=rows[len(counts)]
                if "badges" in row:
                    from nearby import WIDTH, HEIGHT
                    locations=[]
                    for _,_,x,y in row["badges"]:
                        if not (0 <= x <= width-WIDTH and 0 <= y <= height-HEIGHT):
                            raise ValueError("Caption outside frame")
                        if any(abs(x-u)<WIDTH and abs(y-v)<HEIGHT for u,v in locations):
                            raise ValueError("Overlapping captions")
                        crop=im[y+7:y+30,x:x+WIDTH].astype('int16')
                        ink=(np.abs(crop[:,60:]-[7,24,39])<35).all(axis=2).mean()
                        tint=max((np.abs(crop[:,8:53]-color)<45).all(axis=2).mean()
                                 for color in ([130,202,255],[255,211,107],[86,239,208]))
                        if ink<.43 or tint<.43:
                            raise ValueError((mp4,len(counts),x,y,ink,tint))
                        locations.append((x,y))
                    counts.append(len(locations))
                    if slots is not None:
                        slots.append(locations)
                    continue
                n=0
                badges=[]
                for y in ([round(height*.205)+32*j for j in range(5)] if width<height else [height-70]):
                    strip=im[y+7:y+30].astype('int16')
                    dark=(np.abs(strip-[7,24,39])<22).all(axis=2)
                    blocks=np.convolve(dark.mean(axis=0),np.ones(76)/76,'valid')
                    seen=[]
                    for color in ([130,202,255],[255,211,107],[86,239,208]):
                        badge=(np.abs(strip-color)<40).all(axis=2).mean(axis=0)
                        bc=np.convolve(badge,np.ones(43)/43,'valid')
                        good=np.flatnonzero((bc[:len(blocks)-56]>.43)&(blocks[56:]>.43))
                        for x in good:
                            if all(abs(prev-x)>56 for prev in seen):
                                seen.append(x)
                    n+=len(seen)
                    badges.extend((int(x),y) for x in seen)
                counts.append(n)
                if slots is not None:
                    slots.append(sorted(badges))
        finally:
            player.stdout.close()
    if player.wait() or counts!=[r['after'] for r in rows]:
        raise ValueError((mp4,len(counts),[(i,c,row['after']) for i,(c,row) in enumerate(zip(counts,rows)) if c!=row['after']]))
    return len(counts)

def generate(out, original=None):
    records, report = audit_folder(out)
    if original is not None and any(r.get('skeleton_only') for r in records):
        other = [json.loads(line) for line in (original/'frames.jsonl').read_text().splitlines()]
        if not other or not all(r.get('skeleton_only') is True for r in other):
            raise ValueError('A skeleton-only comparison requires a skeleton-only reference export')
    data={}
    for key in ['dock-1','dock-2','shop','new','empty']:
        rows=[r for r in records if r['key']==key]
        w,h=(854,480) if key=='new' else ((1280,720) if key.startswith('dock') else (720,1280))
        n=verify(out/f'{key}.mp4',rows,w,h)
        assert n=={'shop':79,'new':24}.get(key,18)
        package_review(out/f'{key}.mp4', rows, w, h, processing_fps=report['clips'][key].get('exportFps'))
        def total(field):return sum(r.get(field,0) for r in rows)
        def points(group,field):return sum(r.get(group,{}).get(field,0) for r in rows)
        pairs=[r for r in rows if 'reference' in r or 'tiles' in r]
        for r in pairs:
            assert (out/f"{key}-{r['i']}.jpg").stat().st_size>10000
        data[key]=dict(reuse_empty_tiles=report["reuse_empty_tiles"],retry_small=report["retry_small"],compact_grid=report["compact_grid"],parallel_grid=report["parallel_grid"],retail_grid=report["retail_grid"],confirm_nearby=report["confirm_nearby"],fast_batches=report["fast_batches"],small_poses=report["small_poses"],batch_tiles=report["batch_tiles"],mirror_check=report["mirror_check"],provider=report["provider"],verify_moderate=report["verify_moderate"],audit=report["clips"][key],fraction=report["fraction"],decoded=n,before_hist=dict(Counter(r['before'] for r in rows)),
            after_hist=dict(Counter(r['after'] for r in rows)),duplicates_removed=total('duplicates_removed'),
            manual=total('reference'),before=total('baseline_matches'),after=total('tile_matches'),
            points=points('tiles','reference'),hits_before=points('baseline','correct'),hits_after=points('tiles','correct'),
            missing_before=points('baseline','missing'),missing_after=points('tiles','missing'),
            base_fps=round(1000*n/total('raw_ms'),2),experiment_fps=round(1000*n/total('total_ms'),2),
            including_render_fps=round(1000*n/(total('total_ms')+total('render_ms')),2),pairs=pairs)
        print(key,{k:v for k,v in data[key].items() if k!='pairs'})
    if original is not None:
        comparison = compare(original, out, verify)
        raw = out/'original'
        raw.mkdir(exist_ok=True)
        for key, metrics in comparison.items():
            data[key]['stability'] = metrics
            shutil.copyfile(original/f'{key}.mp4', raw/f'{key}.mp4')
        (out/'stability.json').write_text(json.dumps(comparison, indent=2, allow_nan=False)+'\n')
    (out/'results.json').write_text(json.dumps(data,indent=2))
    (out/'index.html').write_text(Path(__file__).with_name('tiles.tpl').read_text().replace('##RESULTS##',json.dumps(data)))
    subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-ss','0.5','-i',str(out/'dock-1.mp4'),'-frames:v','1','-y',str(out/'preview.png')],check=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,default=Path(__file__).resolve().parents[1]/'Tile-Checked')
    parser.add_argument('--compare-overlay',type=Path,help='Verified run without display filtering')
    args=parser.parse_args()
    generate(args.out,args.compare_overlay)
