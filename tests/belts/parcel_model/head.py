import torch, numpy as np
from torch import nn
import torch.nn.functional as F

def conv(a,b,s=1,k=3):
    return nn.Sequential(nn.Conv2d(a,b,k,s,k//2,bias=False),nn.BatchNorm2d(b),nn.SiLU())

class Residual(nn.Module):
    def __init__(self,n):
        super().__init__()
        self.branch=nn.Sequential(conv(n,n//2,1,1),conv(n//2,n))
    def forward(self,x):
        return x+self.branch(x)


def parcel_head():
    return nn.Sequential(nn.BatchNorm2d(768),nn.Dropout2d(.15),conv(768,128,1,1),
                         conv(128,96),Residual(96),conv(96,64),Residual(64),nn.Conv2d(64,5,1))
