"""Bundle the five locally licensed sample videos for an offline review."""
from pathlib import Path
import base64, json, sys
root=Path(__file__).resolve().parent
def read(name): return (root/'warehouse'/name).read_text()
def build(folder,fanuc):
    media={}
    for camera in ['SLAM','SICK','Fanuc','SLAM-2','Fanuc-2']:
        path=fanuc if camera=='Fanuc' else (folder/'Extra' if camera.endswith('-2') else folder)/(camera+'.webm')
        media[camera]='data:video/'+path.suffix[1:]+';base64,'+base64.b64encode(path.read_bytes()).decode()
    preview=folder/'Independent'/'preview.mp4'
    if preview.exists():
        media['Printed']='data:video/mp4;base64,'+base64.b64encode(preview.read_bytes()).decode()
    script=(root/'vision/line-crossing.js').read_text()+'\n'+(root/'vision/object-frame.js').read_text()+'\n'+read('parcels.js')+'\n'+read('cluster-weights.js')+'\n'+read('cluster-boxes.js')+'\n'+read('dense-parcel-weights.js')+'\n'+read('parcel-quality-weights.js')+'\n'+read('carton-patch-weights.js')+'\n'+read('parcel-quality.js')+'\n'+read('dense-parcels.js')+'\n'+read('mask-weights.js')+'\n'+read('parcel-masks.js')+'\n'+read('parcel-count.js')+'\n'+read('dense-count.js')+'\n'+read('count-calibration.js')+'\n'+read('parcel-numbers.js')+'\n'+read('parcel-callouts.js')+'\n'+read('parcel-analysis.js')+'\n'+read('parcel-panel.js').replace('/*parcelMedia*/{}',json.dumps(media))
    return '<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AIVERSE · Посылки на конвейере</title><body style="background:#07101b">'+read('parcel-panel.html')+'<script>'+script+'</script></body></html>'
if __name__=='__main__':
    folder=Path(sys.argv[1])
    (folder/'Parcel-Demo.html').write_text(build(folder,Path(sys.argv[2])))
