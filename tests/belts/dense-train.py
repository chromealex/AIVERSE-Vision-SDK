"""Fit an aggregate count regressor on Package-Seg train, evaluating val. Never load test here."""
import json
from pathlib import Path
import sys
import numpy as np

root = Path(sys.argv[1])

def read(split):
    return [np.array(json.loads((root / (split+s+'.json')).read_text()),dtype=float)
            for s in ('-features','')]

def fit(x,y):
    mean = x.mean(axis=0)
    scale = x.std(axis=0).clip(1e-5)
    z = (x-mean)/scale
    coef = np.linalg.solve(z.T@z + 100*np.eye(z.shape[1]), z.T@(y-y.mean())) / scale
    return np.r_[y.mean()-mean@coef,coef]

x,y = read('train')
v,t = read('val')
assert len(x)==len(y)==1638 and len(v)==len(t)==267
dev = fit(x,y)
print('Train-only validation MAE', np.mean(np.abs(np.clip(np.round(v@dev[1:]+dev[0]),0,24)-t)))
weights = dev
print('Development median',np.median(np.r_[y,t]))
print('const parcelWeights=['+','.join(format(n,'.8g') for n in weights)+'];')
