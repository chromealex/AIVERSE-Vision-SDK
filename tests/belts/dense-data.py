"""Decode Package-Seg using aggregate counts only. No mask coordinates are exported."""
import json
from pathlib import Path
import subprocess
import sys
import zipfile

archive, output, split = sys.argv[1:]
out = Path(output)
out.mkdir(exist_ok=True, parents=True)
with zipfile.ZipFile(archive) as z:
    names = sorted(n for n in z.namelist() if n.startswith(f'images/{split}/') and n.endswith('.jpg'))
    if len(names) != {'train': 1638, 'val': 267, 'test': 292}[split]:
        raise ValueError('Unexpected Package-Seg split')
    counts = [len(z.read(n.replace('images/', 'labels/')[:-3] + 'txt').strip().splitlines()) for n in names]
    (out / (split+'.json')).write_text(json.dumps(counts))
    with subprocess.Popen(['ffmpeg','-v','error','-y','-f','image2pipe','-c:v','mjpeg','-i','-',
                           '-vf','scale=304:304','-pix_fmt','rgb24','-f','rawvideo',out / (split+'.rgb')],
                          stdin=subprocess.PIPE) as proc:
        for name in names:
            proc.stdin.write(z.read(name))
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('FFmpeg failed')
