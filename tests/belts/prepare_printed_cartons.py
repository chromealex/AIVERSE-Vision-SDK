"""Generate training proposals only for the pinned development recording."""
import hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np
import torch

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'parcel_model'))
from dual import DualDetector

if len(sys.argv) != 4:
    sys.exit('Usage: prepare_printed_cartons.py file-001.mp4 backbone.safetensors output')
src, backbone, dst = map(Path, sys.argv[1:])
ref = json.loads((root / 'sorting-reference.json').read_text())
if hashlib.sha256(src.read_bytes()).hexdigest() != ref['sha256']:
    raise ValueError('Expected the file-001 training recording')
dst.mkdir(parents=True, exist_ok=True)
device = 'mps' if torch.backends.mps.is_available() else 'cpu'
ids=list(range(35,28321,70))
sel='select=eq(mod(n\\,70)\\,35),scale=304:304'
subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(src),'-vf',sel,'-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo',str(dst/'train.rgb')],check=True)
raw=np.memmap(dst/'train.rgb',mode='c',dtype=np.uint8).reshape(-1,304,304,3)
if len(raw)!=len(ids):
    raise ValueError('Unexpected decoded frame count')
torch.set_num_threads(5)
model=DualDetector(str(backbone),device,retry=True,reduced=True,gaps=True,zoom=True)
out=[]
for i in range(0,len(ids),8):
 batch=torch.from_numpy(raw[i:i+8]).permute(0,3,1,2).contiguous().to(device)
 out.extend(model(batch))
 if i%80==0:print(i,len(ids),sum(map(len,out)),flush=True)
(dst/'pseudo.json').write_text(json.dumps(out))
print(len(out),sum(map(len,out)))
