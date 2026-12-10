"""Train the parcel verifier. Save checkpoints in a fresh output directory."""
import argparse
import time
from pathlib import Path
import torch
from torch.nn import functional as F
from refiner import verifier


def train(root, output):
    output.mkdir()
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    torch.manual_seed(520);torch.set_num_threads(5)
    start=time.time()
    pairs=[torch.load(f,map_location='cpu',weights_only=True) for f in sorted(root.glob('*.pt'))]
    x=torch.cat([p[0] for p in pairs]).to(device)
    t=torch.cat([p[1] for p in pairs]).to(device)
    del pairs
    print('data',x.shape,round(time.time()-start,1))
    m=verifier().to(device)
    opt=torch.optim.AdamW(m.parameters(),lr=.002,weight_decay=.025)
    epochs=12
    sched=torch.optim.lr_scheduler.OneCycleLR(opt,.002,epochs=epochs,steps_per_epoch=(len(x)+191)//192,pct_start=.15)
    for ep in range(epochs):
        m.train()
        for ids in torch.randperm(len(x)).split(192):
            a,b=x[ids].float(),t[ids]
            if torch.rand(())<.5:
                a=a.flip(3);b[:,1]*=-1
            if torch.rand(())<.5:
                a=a.flip(2);b[:,2]*=-1
            opt.zero_grad(set_to_none=True)
            y=m(a)
            q=b[:,0].contiguous()
            target=((q-.28)/.44).clamp(0,1)
            loss=F.binary_cross_entropy_with_logits(y[:,0].contiguous(),target)
            reg=F.smooth_l1_loss(y[:,1:].contiguous(),b[:,1:].contiguous(),reduction='none',beta=.1).sum(1)
            loss=loss+2*(reg*(q>.3)).mean()
            loss.backward()
            opt.step();sched.step()
        print(ep,round(time.time()-start,1),round(loss.item(),4))
        if ep in [1,3,7,11]:torch.save({k:v.cpu() for k,v in m.state_dict().items()},output / f'verify{ep}.pt')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('crops', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    train(args.crops, args.output)
