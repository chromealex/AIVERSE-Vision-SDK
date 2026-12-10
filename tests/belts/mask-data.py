"""Read the actual Package-Seg polygons in the same order as package-seg.py."""
import json, zipfile
from parcel_split import arguments, frames
args = arguments()
archive, folder = args.archive, args.folder
names = json.loads((folder/'names.json').read_text())
with zipfile.ZipFile(archive) as z:
    if names != frames(z.namelist(), args.development):
        raise ValueError('Wrong split or frame order')
    polys = []
    for name in names:
        rows = z.read(name.replace('images/', 'labels/')[:-3]+'txt').splitlines()
        polys.append([[304*float(v) for v in row.split()[1:]] for row in rows])
(folder/'polygons.json').write_text(json.dumps(polys))
