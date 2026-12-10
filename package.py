"""Produce one offline, script-only panel without external dependencies."""
from pathlib import Path
import base64, json, subprocess
root = Path(__file__).resolve().parent
def read(name):
    return (root/name).read_text(encoding="utf-8")
def build():
    media = read('index.html').replace('<link rel="stylesheet" href="style.css">','<style>'+read('style.css')+'</style>')
    for name in ['media.js','desk.js']:
        media = media.replace(f'<script defer src="{name}"></script>', '')
        script = subprocess.check_output([str(root/'node_modules/.bin/esbuild'), '--minify',
                                          '--charset=utf8', '--legal-comments=none'],
                                         input=read(name), cwd=root, text=True)
        media = media.replace('</body>', '<script>'+script.replace('</script',r'<\/script')+'</script></body>')
    media = media.replace('<button class="camera">Webcam</button>', '<button hidden class="camera">Webcam</button>')
    view = read('warehouse/view.js').replace('/*media*/', json.dumps(media).replace('<',r'\u003c'))
    view = read('warehouse/import.js')+'\n'+view.replace('/*samplecsv*/',json.dumps(read('warehouse/aisle_load.csv')))
    page = read('warehouse/page.html').replace('</style>', read('warehouse/space.css')+'</style>')
    page = page.replace('<button id="switch">','<button id="space">3D layout</button><button id="switch">')
    page = page.replace('<div id="demo">',read('warehouse/space.html')+'<div id="demo">')
    page=page.replace('<div id="demo">','<div id="demo"><details><summary>Parcel counter · Подсчёт посылок</summary>'+read('warehouse/parcel-panel.html')+'</details>')
    parcel='\n'.join(read('warehouse/'+name+'.js') for name in
                     ['parcels','cluster-weights','cluster-boxes','mask-weights','parcel-masks','parcel-count','dense-count','count-calibration','parcel-numbers','parcel-callouts','parcel-analysis','parcel-panel'])
    # Lossless signed varints leave room for the second model in Studio.
    tree_line=next(line for line in parcel.splitlines() if line.startswith('const parcelTrees='))
    packed=bytearray()
    for tree in json.loads(tree_line.split('=',1)[1].rstrip(';')):
        for value in [len(tree),*tree]:
            n=2*value if value>=0 else -2*value-1
            while n>=128:
                packed.append(128+(n&127))
                n>>=7
            packed.append(n)
    decoder='''const parcelTrees=(()=>{
      const bytes=atob('%s'),trees=[];
      let i=0;
      function read(){
        let n=0,s=0,b;
        do{b=bytes.charCodeAt(i++);n|=(b&127)<<s;s+=7}while(b&128);
        return (n>>>1)^-(n&1);
      }
      while(i<bytes.length)trees.push(Array.from({length:read()},read));
      return trees;
    })();'''%base64.b64encode(packed).decode()
    parcel=parcel.replace(tree_line,decoder)
    # Keep the isolated Studio panel within its 1 MiB package limit.
    parcel=subprocess.check_output([str(root/'node_modules/.bin/esbuild'),'--minify','--charset=utf8',
                                    '--legal-comments=none'],input=parcel,cwd=root,text=True)
    view=subprocess.check_output([str(root/'node_modules/.bin/esbuild'),'--minify','--charset=utf8',
                                  '--legal-comments=none'],input=view+'\n'+read('warehouse/space.js'),cwd=root,text=True)
    view=view.replace('</script',r'<\/script')+'\n'+parcel
    js=subprocess.check_output([str(root/'node_modules/.bin/esbuild'),'warehouse/viewer.mjs','--bundle','--minify','--format=iife','--legal-comments=none'],cwd=root,text=True)
    for name in ('diff','nor_gl','rough'):
        data = (root/'warehouse/textures'/f'{name}.webp').read_bytes()
        js = js.replace(f'__floor_{name}__', 'data:image/webp;base64,'+base64.b64encode(data).decode())
    js='\n'.join(line.rstrip(' \t') for line in js.split('\n'))
    js=js.replace('</script',r'<\/script')
    license_text=read('node_modules/three/LICENSE')
    extra='<style>#showroom{aspect-ratio:1.6;width:100%;overflow:hidden;background:#142133}#physical nav{flex-wrap:wrap}main:has(#physical:not([hidden])){width:min(1480px,98%);margin:8px auto}#physical button{font-size:14px}#physical p{font-size:13px}</style>'
    scene=read('warehouse/physical.html')
    launcher='<button id="tour3">Warehouse 3D</button>'
    runtime='<script>/*'+license_text+'*/\n'+js+'</script>'
    page=page.replace('</head>',extra+'</head>').replace('<button id="space">',launcher+'<button id="space">').replace('</header>','</header>'+scene).replace('</body>',runtime+'</body>')
    return page.replace('/*forecast*/', read('warehouse/forecast.js')).replace('/*view*/',view)
if __name__ == '__main__':
    viewer = build()
    tour = viewer.replace('</body>', '<script>if(document.getElementById("physical").hidden)document.getElementById("tour3").click()</script></body>')
    panels = {'warehouse.html': viewer.encode(), 'Warehouse-3D.html': tour.encode()}
    for name, data in panels.items():
        if len(data) > 1024*1024:
            raise ValueError(f'{name} exceeds the 1 MiB Studio panel limit')
    for name, data in panels.items():
        (root/name).write_bytes(data)
