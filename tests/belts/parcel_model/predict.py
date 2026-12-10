from extract import Frozen
from head import torch, np, parcel_head
from pathlib import Path
import sys,time
torch.set_num_threads(5)
device='mps' if torch.backends.mps.is_available() else 'cpu'
backbone=Frozen('dino.safetensors',device)
net=parcel_head()
net.load_state_dict(torch.load(Path(__file__).with_name('head.pt'),weights_only=True,map_location='cpu'))
net=net.to(device).eval()
with torch.inference_mode():
    def run(a):
        return net(backbone(a.to(device)).half().float()).cpu()
    for arg in sys.argv[1:]:
        data=np.memmap(arg,dtype=np.uint8,mode='c').reshape(-1,304,304,3)
        x=torch.from_numpy(data).permute(0,3,1,2).contiguous()
        for _ in range(3):run(x[:1])
        times=[]
        for a in x[:min(50,len(x))]:
            start=time.perf_counter();run(a[None]);times.append(1000*(time.perf_counter()-start))
        print(device,arg,len(x),'single frame ms p50 / p95',np.percentile(times,[50,95]))
        np.save(Path(arg).stem+'.npy',torch.cat([run(a) for a in x.split(8)]).numpy())
