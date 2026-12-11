"""Produce one offline, script-only panel without external dependencies."""
from pathlib import Path
import base64, gzip, json, subprocess, heapq
from collections import Counter
root = Path(__file__).resolve().parent
def read(name):
    return (root/name).read_text(encoding="utf-8")
def prefix_pack(data):
    """Huffman code the byte stream. Internal nodes follow the 256 byte leaves."""
    queue = [(count, value) for value, count in Counter(data).items()]
    heapq.heapify(queue)
    nodes = []
    paths = {}
    while len(queue)>1:
        a, left = heapq.heappop(queue)
        b, right = heapq.heappop(queue)
        heapq.heappush(queue, (a+b, 256+len(nodes)))
        nodes.append((left,right))
    def visit(i, code):
        if i<256:
            paths[i] = code
        else:
            for bit, child in enumerate(nodes[i-256]):
                visit(child, code+str(bit))
    visit(queue[0][1], '')
    bits = ''.join(paths[v] for v in data)
    bits += '0' * (-len(bits)%8)
    return [v for pair in nodes for v in pair], base64.b64encode(
        bytes(int(bits[i:i+8],2) for i in range(0,len(bits),8))).decode()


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
    page=page.replace('<div id="demo">','<div id="demo"><details><summary>Parcel counter · Подсчёт посылок</summary>'+read('warehouse/parcel-panel.html')+'</details>'+read('warehouse/datasets.html'))
    parcel=read('vision/line-crossing.js')+'\n'+read('vision/object-frame.js')+'\n'+'\n'.join(read('warehouse/'+name+'.js') for name in
                     ['parcels','cluster-weights','cluster-boxes','dense-parcel-weights','parcel-quality-weights','carton-patch-weights','parcel-quality','dense-parcels','mask-weights','parcel-masks','parcel-count','dense-count','count-calibration','parcel-numbers','parcel-callouts','parcel-analysis','parcel-panel','datasets'])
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
    nodes, payload = prefix_pack(packed)
    # Each Huffman child fits in nine bits. Store the low byte and the
    # internal-node flag separately to avoid a long decimal array in Studio.
    tree_bytes=bytes(v&255 for v in nodes)+bytes(
        sum((v>>8)<<j for j,v in enumerate(nodes[i:i+8])) for i in range(0,len(nodes),8))
    decoder='''const parcelTrees=(()=>{
      const encoded=atob('%s'),table=atob('%s'),nodes=Array.from({length:%d},(_,i)=>table.charCodeAt(i)+256*((table.charCodeAt(%d+(i>>3))>>(i&7))&1)),trees=[],bytes=new Uint8Array(%d);
      let bit=0;
      for(let j=0;j<bytes.length;j++){
        let n=255+nodes.length/2;
        while(n>=256){
          const side=(encoded.charCodeAt(bit>>3)>>(7-(bit&7)))&1;
          n=nodes[(n-256)*2+side]; bit++;
        }
        bytes[j]=n;
      }
      let i=0;
      function read(){
        let n=0,s=0,b;
        do{b=bytes[i++];n|=(b&127)<<s;s+=7}while(b&128);
        return (n>>>1)^-(n&1);
      }
      while(i<bytes.length)trees.push(Array.from({length:read()},read));
      return trees;
    })();'''%(payload,base64.b64encode(tree_bytes).decode(),len(nodes),len(nodes),len(packed))
    # Retain the standalone tree decoder. Scope panel internals together
    # so the minifier can shorten private identifiers without changing exports.
    parcel=parcel.replace(tree_line,'')
    parcel=decoder+'\n(()=>{\n'+parcel+'\n})();'
    # Keep the isolated Studio panel within its 1 MiB package limit.
    parcel=subprocess.check_output([str(root/'node_modules/.bin/esbuild'),'--minify','--charset=utf8',
                                    '--legal-comments=none'],input=parcel,cwd=root,text=True)
    view=subprocess.check_output([str(root/'node_modules/.bin/esbuild'),'--minify','--charset=utf8',
                                  '--legal-comments=none'],input='(()=>{\n'+view+'\n'+read('warehouse/space.js')+'\nwindow.stopClock=stopClock;\n})();',cwd=root,text=True)
    view=view.replace('</script',r'<\/script')+'\n'+parcel
    js=subprocess.check_output([str(root/'node_modules/.bin/esbuild'),'warehouse/viewer.mjs','--bundle','--minify','--format=iife','--legal-comments=none'],cwd=root,text=True)
    # Compress the large viewer source separately from the already packed WebP files.
    # Only the bundled code is decompressed. User input never enters this script.
    packed_js=base64.b64encode(gzip.compress(js.encode(),mtime=0)).decode()
    textures={name:base64.b64encode((root/'warehouse/textures'/f'{name}.webp').read_bytes()).decode()
              for name in ('diff','nor_gl','rough')}
    js="""(()=>{
      const button=document.getElementById('tour3');
      button.onclick=()=>{button.dataset.pending='1'};
      const load=async()=>{
        const bytes=Uint8Array.from(atob('%s'),c=>c.charCodeAt(0));
        const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
        let source=await new Response(stream).text();
        for(const [name,value] of Object.entries(%s))
          source=source.replace('__floor_'+name+'__','data:image/webp;base64,'+value);
        const script=document.createElement('script');
        script.textContent=source;
        document.body.append(script);
        if(button.dataset.pending)button.click();
      };
      load().catch(()=>{button.disabled=true;button.textContent='3D preview unavailable'});
    })();"""%(packed_js,json.dumps(textures))
    license_text=read('node_modules/three/LICENSE')
    extra='<style>#showroom{aspect-ratio:1.6;width:100%;overflow:hidden;background:#142133}#physical nav{flex-wrap:wrap}main:has(#physical:not([hidden])){width:min(1480px,98%);margin:8px auto}#physical button{font-size:14px}#physical p{font-size:13px}</style>'
    scene=read('warehouse/physical.html')
    launcher='<button id="tour3">Warehouse 3D</button>'
    runtime='<script>/*'+license_text+'*/\n'+js+'</script>'
    page=page.replace('</head>',extra+'</head>').replace('<button id="space">',launcher+'<button id="space">').replace('</header>','</header>'+scene).replace('</body>',runtime+'</body>')
    forecast=subprocess.check_output([str(root/'node_modules/.bin/esbuild'),'--minify','--charset=utf8',
                                      '--legal-comments=none'],input=read('warehouse/forecast.js'),cwd=root,text=True)
    return page.replace('/*forecast*/', forecast).replace('/*view*/',view)
def camera_panel():
    page = read('multi-camera.html')
    for path in ('vision/line-crossing.js', 'warehouse/parcels.js', 'warehouse/parcel-numbers.js',
                 'warehouse/multi-camera.js', 'warehouse/multi-view.js'):
        tag = f'<script src="{path}"></script>'
        if page.count(tag) != 1:
            raise ValueError(f'Missing camera panel script: {path}')
        code = read(path).replace('</script', r'<\/script')
        page = page.replace(tag, '<script>'+code+'</script>')
    return page


if __name__ == '__main__':
    viewer = build()
    body, end, rest = viewer.rpartition('</body>')
    tour = body + '<script>if(document.getElementById("physical").hidden)document.getElementById("tour3").click()</script>' + end + rest
    panels = {'warehouse.html': viewer.encode(), 'Warehouse-3D.html': tour.encode(), 'Multi-Camera-Desk.html': camera_panel().encode()}
    for name, data in panels.items():
        if len(data) > 1024*1024:
            raise ValueError(f'{name} exceeds the 1 MiB Studio panel limit')
    for name, data in panels.items():
        (root/name).write_bytes(data)
