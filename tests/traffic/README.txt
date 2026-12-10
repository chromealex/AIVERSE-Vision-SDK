Civil traffic overlay regression checks

From the SDK root, Python 3.10+ without additional dependencies:
python3 -B -m unittest discover -s tests/traffic

Local video audit: the optional exporter runs the existing trusted local demo
scripts a40_steady.py and near_layout.py with NumPy, SciPy and Pillow. It uses
the A40-All, E18 and Ayalon box JSONs and their Local metric sidecars.
From Vision-Test-Videos/Traffic-Demo:
D=../../AIVERSE-Vision-SDK/tests/traffic
python3 -B "$D/export_local.py"
python3 -B "$D/review.py" Traffic-layouts.json ../Rail-Demo/Checked/counts.json > Traffic-local-review.json
python3 -B "$D/regression.py" Traffic-local-review.json

The independent review accepts a JSON object mapping clip names to frame lists.
Each frame has width, height, inputCount, boxes (xyxy pixel coordinates with
optional score), and captions mapping zero-based box indices to center [x,y].
Use the Local renderer's 112x34 badge and its exact leader endpoints. Counts
are geometric events, before the renderer masks lines under boxes and badges.
Proper segment crossings exclude shared endpoints. Box contact includes edge
touches for leaders and positive-area overlap for badges.

The baseline preserves coverage and caps existing conflicts. It does not claim
zero conflicts. Road detections lack individual class labels. Car, truck, bus
and train sizes are exercised by synthetic geometry tests only. Passenger rail
uses real per-frame counts, with one known extra caption on zero-based frame 55.
No accuracy claim for class labels or unique vehicle counts is made.
