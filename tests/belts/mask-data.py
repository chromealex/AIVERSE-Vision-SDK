"""Read the actual Package-Seg polygons in the same order as package-seg.py."""
import json, sys, zipfile
from pathlib import Path
archive, folder = map(Path, sys.argv[1:])
names = json.loads((folder/'names.json').read_text())
with zipfile.ZipFile(archive) as z:
    assert names == sorted(n for n in z.namelist() if n.startswith('images/test/') and n.endswith('.jpg'))
    polys = []
    for name in names:
        rows = z.read(name.replace('images/', 'labels/')[:-3]+'txt').splitlines()
        polys.append([[304*float(v) for v in row.split()[1:]] for row in rows])
(folder/'polygons.json').write_text(json.dumps(polys))
