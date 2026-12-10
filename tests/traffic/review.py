"""Audit exported demo layouts, with no model or external Python code required."""
from pathlib import Path
from collections import Counter
import json
import sys
from callouts import inspect_frame


def review(frames):
    totals, failures = Counter(), Counter()
    for f in frames:
        if len(f['boxes']) != f['inputCount']:
            raise ValueError('changed box count')
        captions = {int(i): c for i, c in f['captions'].items()}
        if len(captions) != len(f['captions']):
            raise ValueError('ambiguous caption index')
        stats = inspect_frame(f['boxes'], captions, f['width'], f['height'])
        totals.update(stats)
        failures.update(k for k, v in stats.items() if v and k not in ('boxes', 'captions'))
    if not frames:
        raise ValueError('empty clip')
    return dict(frames=len(frames), totals=dict(totals), framesWith=dict(failures))


def rail(data):
    raw, shown = data['raw'], data['displayed']
    if not raw or len(raw) != len(shown) or any(type(a) is not int or type(b) is not int
                                               or not 0 <= b <= a for a, b in zip(raw, shown)):
        raise ValueError('invalid rail data')
    return dict(frames=len(raw), rawMultiple=sum(n > 1 for n in raw),
                shownMultiple=sum(n > 1 for n in shown), missing=shown.count(0),
                extraCaptionFrames=[i for i, n in enumerate(shown) if n > 1])


if __name__ == '__main__':
    source = json.loads(Path(sys.argv[1]).read_text())
    output = {name: review(rows) for name, rows in source.items()}
    output['passengerTrain'] = rail(json.loads(Path(sys.argv[2]).read_text()))
    print(json.dumps(output, indent=2))
