"""Fit aggregate texture rejection on train and alternate negative timestamps."""
import sys,json
import numpy as np
from pathlib import Path
from scipy.optimize import minimize
raw,out=map(Path,sys.argv[1:])
def read(root,name):
    return np.array(json.loads((root/(name+'-features.json')).read_text()))
pos,neg=read(raw,'train'),read(out,'neg')
x=np.vstack([pos,neg])
mu=x.mean(0)
scale=x.std(0).clip(.0001)
z=np.c_[(x-mu)/scale,np.ones(len(x))]
z[len(pos):]*=-1
def objective(b):
    u=z@b
    return np.logaddexp(0,-u).sum()+b@b/2,b-(1/(1+np.exp(u)))@z
b=minimize(objective,np.zeros(z.shape[1]),jac=True).x
coef=b[:-1]/scale
bias=b[-1]-mu@coef
for name,data in [('train',pos),('neg',neg),('val',read(raw,'val'))]:
    print(name,np.percentile(data@coef+bias,[0,5,50,95,100]))
(out/'gate.js').write_text('const clusterGate=['+','.join(format(n,'.6g') for n in [bias,*coef])+'];\n')
