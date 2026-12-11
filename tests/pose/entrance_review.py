"""Build a local, synchronized review of the two blurred TwoEnterShop1 exports."""
import argparse
import json
from pathlib import Path
import subprocess


def verify(path):
    out = subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-count_frames',
        '-show_entries','stream=width,height,avg_frame_rate,nb_read_frames','-of','json',str(path)])
    stream, = json.loads(out)['streams']
    if (stream['width'],stream['height'],stream['avg_frame_rate'],int(stream['nb_read_frames'])) != (1152,864,'25/2',100):
        raise ValueError(f'Unexpected demo format: {path.name}')


def review(folder):
    reports = json.loads((folder/'detail-entrance.json').read_text())
    summary = {}
    for view in ('cor','front'):
        for prefix in ('','detail-'):
            verify(folder/(prefix+view+'.mp4'))
        clip = reports['TwoEnterShop1'+view]
        if list(map(int,clip['frames'])) != list(range(12,1645,25)):
            raise ValueError('Expected every scored frame in order')
        summary[view] = {}
        for mode in ('combined','detail'):
            row = clip['totals'][mode]
            if any(type(n) is not int or n<0 or n != sum(f[mode][k] for f in clip['frames'].values())
                   for k,n in row.items()):
                raise ValueError('Invalid reported totals')
            summary[view][mode] = {k:row[k] for k in ('matched','reference','unmatched','complete','groups','hits','shoulders')}
    page = Path(__file__).with_name('entrance.tpl').read_text()
    (folder/'index.html').write_text(page.replace('REPORT_DATA',json.dumps(summary)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    review(parser.parse_args().folder)
