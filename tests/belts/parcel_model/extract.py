from head import torch, np, F
import hashlib
import json,sys,time
from pathlib import Path
class Frozen:
    def __init__(self,path,device,grid=32):
        self.grid=grid
        expected='ae1e99fcefd534ed978cdeb8326f08030c96e28b7a81ffcbc98a857c84d14be1'
        if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=expected:
            raise ValueError('Expected the documented DINOv2 Small checkpoint')
        with open(path,'rb') as f:
            n=int.from_bytes(f.read(8),'little')
            assert n<1000000
            h=json.loads(f.read(n))
            b=f.read()
        self.w={}
        for k,r in h.items():
            if k=='__metadata__':continue
            i,j=r['data_offsets']
            assert r['dtype']=='F32' and 0<=i<=j<=len(b)
            self.w[k]=torch.from_numpy(np.frombuffer(b[i:j],dtype='<f4').copy().reshape(r['shape'])).to(device)
        self.mean=torch.tensor([.485,.456,.406],device=device)[None,:,None,None]
        self.std=torch.tensor([.229,.224,.225],device=device)[None,:,None,None]
        self.patch=F.interpolate(self.w['embeddings.position_embeddings'][:,1:].cpu().transpose(1,2).reshape(1,384,37,37).contiguous(),size=(grid,grid),mode='bicubic',align_corners=False).to(device)
    def __call__(self,rgb):
        w=self.w
        x=F.interpolate(rgb.float()/255,size=(14*self.grid,14*self.grid),mode='bilinear',align_corners=False)
        x=F.conv2d((x-self.mean)/self.std,w['embeddings.patch_embeddings.projection.weight'],w['embeddings.patch_embeddings.projection.bias'],stride=14)
        n=x.shape[0]
        pos=w['embeddings.position_embeddings']
        patch=self.patch
        x=torch.cat([(w['embeddings.cls_token']+pos[:,:1]).expand(n,-1,-1),(x+patch).flatten(2).transpose(1,2)],1)
        features=[]
        for i in range(12):
            base='encoder.layer.'+str(i)+'.'
            def linear(a,name):
                return F.linear(a,w[base+name+'.weight'],w[base+name+'.bias'])
            def norm(a,name):
                return F.layer_norm(a,(384,),w[base+name+'.weight'],w[base+name+'.bias'],1e-6)
            a=norm(x,'norm1')
            q,k,v=[linear(a,'attention.attention.'+z).reshape(n,-1,6,64).transpose(1,2).contiguous() for z in ('query','key','value')]
            att=F.scaled_dot_product_attention(q,k,v).transpose(1,2).reshape(n,-1,384)
            x=x+linear(att,'attention.output.dense')*w[base+'layer_scale1.lambda1']
            x=x+linear(F.gelu(linear(norm(x,'norm2'),'mlp.fc1')),'mlp.fc2')*w[base+'layer_scale2.lambda1']
            if i in (7,11):
                features.append(F.layer_norm(x[:,1:],(384,),eps=1e-6).transpose(1,2).reshape(n,384,self.grid,self.grid))
        return torch.cat(features,1)
if __name__=='__main__':
    device='mps' if torch.backends.mps.is_available() else 'cpu'
    grid=48 if '--fine' in sys.argv else 32
    if grid==48:sys.argv.remove('--fine')
    model=Frozen('dino.safetensors',device,grid)
    for name in sys.argv[1:]:
        data=np.memmap(name,dtype=np.uint8,mode='r').reshape(-1,304,304,3)
        dest=('fine-' if grid==48 else '')+Path(name).parent.name+'-'+Path(name).stem+'.f16'
        out=np.memmap(dest,dtype=np.float16,mode='w+',shape=(len(data),768,grid,grid))
        start=time.time()
        for i in range(0,len(data),8):
            x=torch.from_numpy(data[i:i+8].copy()).permute(0,3,1,2).contiguous().to(device)
            out[i:i+8]=model(x).half().cpu().numpy()
            if i%160==0:print(name,i,len(data),round(time.time()-start,2))
        out.flush()
        print(name,'done',round(time.time()-start,2))
