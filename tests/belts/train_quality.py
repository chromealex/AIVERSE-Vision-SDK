"""Fit a small parcel proposal classifier from quality_data.py output."""
import json
from pathlib import Path
import sys
import numpy as np
import torch
from torch import nn


def fit(source, output):
    torch.manual_seed(716)
    torch.set_num_threads(2)
    rows = torch.from_numpy(np.array([json.loads(r) for r in source.read_text().splitlines()], np.float32))
    if rows.ndim != 2 or rows.shape[1] != 53 or set(rows[:,0].tolist()) != {0,1,2} or not torch.isfinite(rows).all():
        raise ValueError('Expected finite training rows from all three sources')
    x = rows[:,2:]
    mu, sd = x.mean(0), x.std(0).clamp(min=1e-4)
    x = ((x-mu)/sd).clamp(-5,5)
    y = (rows[:,1:2] >= .5).float()
    net = nn.Sequential(nn.Linear(51,32),nn.ReLU(),nn.Dropout(.12),nn.Linear(32,16),nn.ReLU(),nn.Linear(16,1))
    optimizer = torch.optim.AdamW(net.parameters(),lr=.004)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,45)
    for _ in range(45):
        for idx in torch.randperm(len(x)).split(384):
            loss = nn.functional.binary_cross_entropy_with_logits(net(x[idx]),y[idx])
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        schedule.step()
    def values(t):
        return [round(v,6) for v in t.detach().flatten().tolist()]
    layers = [[values(l.weight),values(l.bias)] for l in net if isinstance(l,nn.Linear)]
    data = dict(mean=values(mu),scale=values(sd),layers=layers)
    notice = '// Package-Seg (CC BY 4.0) and puheliang file-001 (Apache 2.0). See README.\n'
    output.write_text(notice+'const parcelQualityModel='+json.dumps(data,separators=(',',':'))+';\n')
    print('training proposals',len(rows),'positive',int(y.sum()))


if __name__ == '__main__':
    fit(Path(sys.argv[1]), Path(sys.argv[2]))
