"""Non-regression checks for the three Local road demos and one passenger clip."""
import json
from pathlib import Path
import sys

# frames, boxes, minimum badges, maximum intersections of each kind
BASE = {'A40': (490, 12273, 1939, 1, 40, 154),
        'E18': (200, 6578, 1020, 4, 49, 119),
        'Ayalon': (200, 13743, 1037, 24, 75, 223)}


def failures(report):
    for name, (frames, boxes, badges, crosses, obscured, blocked) in BASE.items():
        row = report[name]
        stats = row['totals']
        if row['frames'] != frames or stats['boxes'] != boxes or stats['captions'] < badges:
            yield name + ': frame, box or caption coverage changed'
        for key, limit in [('outside', 0), ('badgeOnBadge', 0), ('badgeOnBox', 0),
                           ('crossingLeaders', crosses), ('leaderOnBadge', obscured),
                           ('leaderOnOtherBox', blocked)]:
            if stats[key] > limit:
                yield f'{name}: {key} {stats[key]} > {limit}'
    train = report['passengerTrain']
    if train['frames'] != 144 or train['missing'] or train['shownMultiple'] > 1:
        yield 'passengerTrain: missing or duplicate train captions'


if __name__ == '__main__':
    errors = list(failures(json.loads(Path(sys.argv[1]).read_text())))
    if errors:
        sys.exit('\n'.join(errors))
    print('PASS: traffic overlay baseline, 3 road clips and 1 passenger train clip')
