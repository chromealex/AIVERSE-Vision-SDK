"""ZEDEDA Stanford Cars reference model, executed with PyTorch on Metal or CPU."""
import hashlib
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torchvision

class CarNet:
    def __init__(self,path='car.onnx'):
        import onnx
        data=Path(path).read_bytes()
        if hashlib.sha256(data).hexdigest()!='242ae51f5e3168d196df19808aa4feb9f47699f5cd0d7070a056af77f8680815':
            raise ValueError('Unexpected ResNet50 checkpoint')
        graph=onnx.load_model_from_string(data).graph
        w={i.name:torch.from_numpy(onnx.numpy_helper.to_array(i).copy()) for i in graph.initializer}
        net=torchvision.models.resnet50(weights=None)
        convs=[m for m in net.modules() if isinstance(m,nn.Conv2d)]
        nodes=[n for n in graph.node if n.op_type=='Conv']
        assert len(convs)==len(nodes)==53
        for layer,n in zip(convs,nodes):
            assert layer.weight.shape==w[n.input[1]].shape
            layer.weight=nn.Parameter(w[n.input[1]])
            layer.bias=nn.Parameter(w[n.input[2]])
        for module in list(net.modules()):
            for name,m in module.named_children():
                if isinstance(m,nn.BatchNorm2d):setattr(module,name,nn.Identity())
        net.fc=nn.Sequential(nn.Identity(),nn.LayerNorm(2048),nn.Identity(),nn.Linear(2048,512),nn.ReLU(),nn.Identity(),nn.Linear(512,196))
        net.fc.load_state_dict({k[3:]:v for k,v in w.items() if k.startswith('fc.')})
        self.device='mps' if torch.backends.mps.is_available() else 'cpu'
        torch.set_num_threads(4)
        self.model=net.eval().to(self.device)

    @torch.inference_mode()
    def logits(self,images):
        x=torch.from_numpy(np.stack(images)).permute(0,3,1,2).float().div_(255.)
        x=(x-torch.tensor([.485,.456,.406])[None,:,None,None])/torch.tensor([.229,.224,.225])[None,:,None,None]
        return self.model(x.to(self.device)).cpu().numpy()

if __name__=='__main__':
    import onnxruntime as rt
    from vehicle_features import cars,preprocess
    from itertools import islice
    m=CarNet()
    opts=rt.SessionOptions();opts.intra_op_num_threads=4
    ref=rt.InferenceSession('car.onnx',opts,providers=['CPUExecutionProvider'])
    z=np.random.default_rng(42).standard_normal((2,3,224,224),dtype=np.float32)
    y=ref.run(None,{'input':z})[0]
    with torch.inference_mode():pred=m.model(torch.from_numpy(z).to(m.device)).cpu().numpy()
    print('ONNX diff',np.abs(y-pred).max(),flush=True)
    np.testing.assert_allclose(y,pred,rtol=1e-3,atol=.001)
    for split in ['train','test']:
        items=list(islice(cars(split+'0.parquet'),96))
        a=m.logits([preprocess(raw)[0] for raw,_ in items])
        print(split,(a.argmax(1)==[k for _,k in items]).mean(),a.argmax(1)[:10],[k for _,k in items[:10]],flush=True)
