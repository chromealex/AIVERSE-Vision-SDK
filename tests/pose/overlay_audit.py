"""Measure visible badge motion in the encoded clips, without matching people."""
import json
from math import dist
from pathlib import Path
from statistics import mean

from readiness import LENGTHS, audit


def movements(badges):
    """Compare equal screen slots, including when other slots disappear."""
    shifts = [dist(p,q) for a,b in zip(badges, badges[1:]) for p,q in zip(a,b)]
    return dict(pairs=len(shifts),
                meanPx=round(mean(shifts), 2) if shifts else None,
                maxPx=round(max(shifts), 2) if shifts else None,
                jumpsOver8Px=sum(s > 8 for s in shifts),
                countChanges=sum(len(a)!=len(b) for a,b in zip(badges,badges[1:])))


def local_motion(layouts):
    """Separate nearby slot motion from large changes of the same screen index."""
    from nearby import anchor
    lengths = [dist((x,y), anchor(x,y,u,v)) for layout in layouts for x,y,u,v in layout]
    pairs = [(dist(a[:2],b[:2]), dist(a[2:],b[2:]))
             for prev, curr in zip(layouts, layouts[1:]) for a,b in zip(prev,curr)]
    local = [shift for step,shift in pairs if step < 56]
    return dict(localPairs=len(local), localJumps=sum(s > 8 for s in local),
                distantPairs=len(pairs)-len(local),
                distantJumps=sum(step >= 56 and s > 8 for step,s in pairs),
                labels=len(lengths),
                meanLeaderPx=round(mean(lengths),2) if lengths else None,
                maxLeaderPx=round(max(lengths),2) if lengths else None)


def compare(raw, steady, verify):
    def read(folder):
        rows = list(map(json.loads, (folder/'frames.jsonl').read_text().splitlines()))
        audit(rows)
        return sorted(rows, key=lambda x: (x['key'], x['i']))

    before, after = read(raw), read(steady)
    shifts = json.loads((steady/'timing.json').read_text())['overlay']
    report = {}
    for a,b in zip(before, after, strict=True):
        if a.get('steady_overlay') or b.get('steady_overlay') is not True:
            raise ValueError('Expected original and stabilized video in that order')
        # All recognition counts and joint scores must still match.
        def measured(r):
            return {k:v for k,v in r.items() if not k.endswith('_ms') and k not in ('steady_overlay','badges','parallel_tiles','batch_tiles')}
        if measured(a) != measured(b):
            raise ValueError(f"Different inference at {a['key']} frame {a['i']}")
    for key in LENGTHS:
        rows=[r for r in after if r['key']==key]
        w,h=(854,480) if key=='new' else ((1280,720) if key.startswith('dock') else (720,1280))
        result=dict(joints=shifts[key], frames=len(rows),
                    missed=sum(r['reference']-r['tile_matches'] for r in rows if 'reference' in r),
                    annotated=sum(r.get('reference',0) for r in rows))
        for variant,folder in [('original',raw),('steady',steady)]:
            badges=[]
            verify(folder/f'{key}.mp4', [r for r in (before if variant=='original' else after) if r['key']==key], w, h, slots=badges)
            result[variant]=movements(badges)
        if all('badges' in r for r in rows):
            result['local'] = local_motion([r['badges'] for r in rows])
        report[key]=result
    return report
