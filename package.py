"""Produce one offline, script-only panel without external dependencies."""
from pathlib import Path
import json
root = Path(__file__).resolve().parent
def read(name):
    return (root/name).read_text(encoding="utf-8")
def build():
    media = read('index.html').replace('<link rel="stylesheet" href="style.css">','<style>'+read('style.css')+'</style>')
    for name in ['media.js','desk.js']:
        media = media.replace(f'<script defer src="{name}"></script>', '')
        media = media.replace('</body>', '<script>'+read(name)+'</script></body>')
    media = media.replace('<button class="camera">Webcam</button>', '<button hidden class="camera">Webcam</button>')
    view = read('warehouse/view.js').replace('/*media*/', json.dumps(media).replace('<',r'\u003c'))
    view = read('warehouse/import.js')+'\n'+view.replace('/*samplecsv*/',json.dumps(read('warehouse/aisle_load.csv')))
    page = read('warehouse/page.html').replace('</style>', read('warehouse/space.css')+'</style>')
    page = page.replace('<button id="switch">','<button id="space">3D layout</button><button id="switch">')
    page = page.replace('<div id="demo">',read('warehouse/space.html')+'<div id="demo">')
    view += '\n'+read('warehouse/space.js')
    return page.replace('/*forecast*/', read('warehouse/forecast.js')).replace('/*view*/',view)
if __name__ == '__main__':
    (root/'warehouse.html').write_bytes(build().encode())
