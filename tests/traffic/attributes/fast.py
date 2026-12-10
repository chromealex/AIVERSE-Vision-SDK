"""Batched passenger vehicle classification. No history or reuse across frames."""
from pathlib import Path
import json
import numpy as np
from PIL import Image,ImageOps
import torch
from torchvision.ops import box_iou
from torchvision.models.detection import ssdlite320_mobilenet_v3_large, SSDLite320_MobileNet_V3_Large_Weights
from car_net import CarNet
from mobile import model

class FastAttributes:
    def __init__(self,weights):
        root=Path(weights)
        self.car=CarNet(root/'car.onnx')
        self.device=self.car.device
        self.names=json.loads((root/'car-names.json').read_text())
        self.gate=ssdlite320_mobilenet_v3_large(weights=SSDLite320_MobileNet_V3_Large_Weights.DEFAULT,progress=False).eval().to(self.device)
        self.paint_info=json.loads((root/'mobile-metrics.json').read_text())
        self.paint=model(len(self.paint_info['classes']))
        self.paint.load_state_dict(torch.load(root/'mobile.pt',map_location='cpu',weights_only=True))
        self.paint.eval().to(self.device)

    @torch.inference_mode()
    def screen(self,patches,refs):
        # The input is already cropped. Only car / motorcycle / bus / truck
        # scores and matching anchors are needed, not NMS over 90 classes.
        padded=patches+[patches[-1]]*((-len(patches))%4)
        a=torch.from_numpy(np.stack(padded)).permute(0,3,1,2).float().div_(127.5).sub_(1).to(self.device)
        features=list(self.gate.backbone(a).values())
        outputs=self.gate.head(features)
        scores=outputs['cls_logits'].softmax(-1)[:,:,[3,4,6,8]].cpu()
        deltas=outputs['bbox_regression'].cpu()
        from torchvision.models.detection.image_list import ImageList
        anchors=self.gate.anchor_generator(ImageList(a,[(320,320)]*len(a)),features)[0].cpu()
        verdicts=[]
        for i,row in enumerate(scores[:len(refs)]):
            keep=row.amax(1)>=.5
            if not keep.any():
                verdicts.append(False);continue
            boxes=self.gate.box_coder.decode_single(deltas[i,keep],anchors[keep]).clamp(0,320)
            overlap=box_iou(torch.tensor([refs[i]],dtype=torch.float32),boxes)[0]>=.35
            valid=row[keep][overlap]
            verdicts.append(bool((valid[:,0]>=.5).any() and not (valid[:,1:]>=.5).any()))
        return verdicts

    @torch.inference_mode()
    def predict(self,frame,boxes):
        results=[dict(index=i,model=dict(label='Unknown',score=None),color=dict(label='Unknown',score=None)) for i in range(len(boxes))]
        ids=[];patches=[];refs=[];tight=[]
        for i,box in enumerate(boxes):
            x,y,r,b=map(round,box[:4])
            if min(r-x,b-y)<48 or x<0 or y<0 or r>frame.width or b>frame.height:continue
            px,py=(r-x)//4,(b-y)//4
            left,top=max(x-px,0),max(y-py,0)
            crop=frame.crop((left,top,min(r+px,frame.width),min(b+py,frame.height))).convert('RGB')
            patches.append(np.asarray(crop.resize((320,320),Image.Resampling.BILINEAR)))
            refs.append([(x-left)*320/crop.width,(y-top)*320/crop.height,(r-left)*320/crop.width,(b-top)*320/crop.height])
            ids.append(i);tight.append((x,y,r,b))
        for start in range(0,len(ids),16):
            keep=self.screen(patches[start:start+16],refs[start:start+16])
            indices=[start+j for j,k in enumerate(keep) if k]
            if not indices:continue
            imgs=[frame.crop(tight[i]).convert('RGB').resize((224,224),Image.Resampling.BILINEAR) for i in indices]
            imgs.extend([imgs[-1]]*((-len(imgs))%2))
            rgb=np.stack([np.asarray(im.resize((160,160),Image.Resampling.BILINEAR)) for im in imgs])
            color=self.paint(torch.from_numpy(rgb).permute(0,3,1,2).float().div_(127.5).sub_(1).to(self.device)).cpu()
            logits=self.car.logits([np.asarray(im) for im in imgs])
            for key,output,classes,temp,limit in [('color',color,self.paint_info['classes'],self.paint_info['temperature'],self.paint_info['threshold']),('model',torch.from_numpy(logits),self.names,1.,.77)]:
                values,pred=(output/temp).softmax(1).max(1)
                for k,v,c in zip(indices,values.tolist(),pred.tolist()):
                    results[ids[k]][key]=dict(label=classes[c] if v>=limit else 'Unknown',score=round(v,5))
        return results

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image')
    parser.add_argument('--weights',type=Path,required=True)
    parser.add_argument('--boxes',type=Path,help='JSON array of pixel [left,top,right,bottom] boxes')
    args=parser.parse_args()
    with Image.open(args.image) as f:
        image=ImageOps.exif_transpose(f)
        boxes=json.loads(args.boxes.read_text()) if args.boxes else [[0,0,image.width,image.height]]
        print(json.dumps(FastAttributes(args.weights).predict(image,boxes),indent=2))
