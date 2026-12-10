"""Run from the trusted demo directory with a40_steady.py and near_layout.py."""
from pathlib import Path
import json
import sys
sys.path.insert(0, str(Path.cwd()))
import a40_steady as s
from near_layout import position

out = {}
for name in ('A40', 'E18', 'Ayalon'):
    path = ('A40-All' if name == 'A40' else name) + '-boxes.json'
    original = json.loads(Path(path).read_text())['frames']
    expected = json.loads(Path(name+'-Local-metrics.json').read_text())
    s.threshold = expected['labelThresholdPx']
    s.Y = {'A40': 299, 'E18': 151, 'Ayalon': 115}[name]
    s.raw = original
    if name == 'Ayalon':
        s.raw = [[[x, y+144, r, d+144, c] for x, y, r, d, c in f] for f in original]
        s.H = 864
    boxes, rows, _ = s.prepare()
    layout = position(boxes, rows)
    out[name] = [dict(width=s.W, height=s.H, inputCount=len(raw), boxes=frame,
                      captions={i: loc[k][:2] for i, k in row.items() if k in loc})
                 for raw, frame, row, loc in zip(original, boxes, rows, layout, strict=True)]
    assert sum(len(f['captions']) for f in out[name]) == expected['after']['visibleBadges']
Path('Traffic-layouts.json').write_text(json.dumps(out, separators=(',', ':')))
