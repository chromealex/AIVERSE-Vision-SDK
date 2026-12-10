"""Secondary scale comparison on the same held-out annotated wide views."""
from pathlib import Path
import argparse
import json
import time

import tile_review as trial
from evaluate import decode


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", type=Path, default=trial.root)
    parser.add_argument("--out", type=Path, default=trial.root/"Tile-Checked")
    args = parser.parse_args()
    trial.root = args.assets.resolve()
    trial.initialize()
    result = []
    for key in ["dock-1", "dock-2"]:
        for index, boxes in trial.refs[key].items():
            frame = decode(trial.root, key, int(index))
            _, base = trial.infer(frame)
            t = time.perf_counter()
            other, rejected = trial.expanded(frame, base, .25)
            elapsed = time.perf_counter() - t
            result.append(dict(clip=key, index=int(index), manual=len(boxes),
                               detected=len(other), matched=trial.counts(other,boxes),
                               suppressed=rejected, elapsed_ms=round(elapsed*1000,1)))
    print(json.dumps(result, indent=2))
    (args.out/"scale-check.json").write_text(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
