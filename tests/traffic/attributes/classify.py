"""Offline vehicle attributes from a single vehicle crop or xyxy detections."""
from pathlib import Path
import argparse
import json
import numpy as np
from PIL import Image,ImageOps
from vehicle_features import Encoder, color_features

class Head:
    def __init__(self,path):
        with np.load(path,allow_pickle=False) as d:
            self.data=dict(d)

    def predict(self,x):
        d=self.data
        z=np.clip((x-d['mean'])/d['std'],-5,5)
        z[1280:]*=3
        z/=max(np.linalg.norm(z),1e-12)
        logits=(d['weight']@z+d['bias'])/float(d['temperature'])
        p=np.exp(logits-logits.max())
        p/=p.sum()
        i=int(p.argmax())
        return {'label':str(d['names'][i]) if p[i]>=float(d['threshold']) else 'Unknown',
                'score':round(float(p[i]),5)}

class CarGate:
    """COCO class 3 is a passenger car. Require spatial agreement with the input."""
    def __init__(self):
        from torchvision.models.detection import ssdlite320_mobilenet_v3_large, SSDLite320_MobileNet_V3_Large_Weights
        self.model=ssdlite320_mobilenet_v3_large(weights=SSDLite320_MobileNet_V3_Large_Weights.DEFAULT,progress=False).eval()

    def screen(self,frame,boxes):
        import torch
        from torchvision.transforms.functional import to_tensor
        from torchvision.ops import box_iou
        if not boxes:return []
        result=[False]*len(boxes)
        crops=[]
        ids=[]
        refs=[]
        for i,box in enumerate(boxes):
            x,y,r,b=map(round,box[:4])
            if min(r-x,b-y)<48 or x<0 or y<0 or r>frame.width or b>frame.height:continue
            px,py=(r-x)//4,(b-y)//4
            left,top=max(x-px,0),max(y-py,0)
            crop=frame.crop((left,top,min(r+px,frame.width),min(b+py,frame.height)))
            crops.append(to_tensor(crop.convert('RGB')))
            ids.append(i)
            refs.append([x-left,y-top,r-left,b-top])
        for offset in range(0,len(ids),16):
            with torch.inference_mode():
                outputs=self.model(crops[offset:offset+16])
            for j,output in enumerate(outputs,offset):
                ref=torch.tensor([refs[j]],dtype=torch.float32)
                row=box_iou(ref,output['boxes'])[0].nan_to_num()
                hits=(row>=.35)&(output['scores']>=.5)
                classes=output['labels'][hits].tolist()
                result[ids[j]]=3 in classes and not any(k in classes for k in (4,6,7,8))
        return result

class VehicleAttributes:
    def __init__(self,weights):
        self.encoder=Encoder()
        self.gate=CarGate()
        self.heads={k:Head(Path(weights)/(k+'-head.npz')) for k in ('model','color')}

    def predict(self,frame,boxes):
        results=[]
        cars=self.gate.screen(frame,boxes)
        samples=[]
        selected=[]
        for i,box in enumerate(boxes):
            x,y,r,b=map(round,box[:4])
            unknown={'label':'Unknown','score':None}
            results.append({'index':i,'model':unknown,'color':unknown})
            if not cars[i] or min(r-x,b-y)<48 or x<0 or y<0 or r>frame.width or b>frame.height:
                continue
            patch=frame.crop((x,y,r,b)).convert('RGB').resize((224,224),Image.Resampling.BILINEAR)
            samples.append(np.asarray(patch))
            selected.append(i)
        for start in range(0,len(samples),32):
            batch=samples[start:start+32]
            for i,image,features in zip(selected[start:start+32],batch,self.encoder.encode(batch)):
                results[i]['model']=self.heads['model'].predict(features)
                results[i]['color']=self.heads['color'].predict(np.r_[features,color_features(image)])
        return results

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('image',type=Path)
    ap.add_argument('--weights',type=Path,required=True)
    ap.add_argument('--boxes',type=Path,help='JSON array of pixel [left,top,right,bottom] boxes')
    args=ap.parse_args()
    with Image.open(args.image) as f:
        image=ImageOps.exif_transpose(f)
        boxes=json.loads(args.boxes.read_text()) if args.boxes else [[0,0,image.width,image.height]]
        print(json.dumps(VehicleAttributes(args.weights).predict(image,boxes),indent=2))
