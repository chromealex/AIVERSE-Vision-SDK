"""Measure full-frame parcel proposals against a decoded test split."""
import argparse
import time
from pathlib import Path
from dual import DualDetector
from head import np, torch
from score import measure

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--backbone', type=Path, default=Path('dino.safetensors'))
    parser.add_argument('--no-refine', action='store_true', help='Use the 0.5.18 two-scale baseline')
    parser.add_argument('--no-neighbours', action='store_true', help='Use the 0.5.19 refinement without neighbour recovery')
    parser.add_argument('--no-consensus', action='store_true',
                        help='Use the original 0.5.20 neighbour recovery')
    parser.add_argument('--retry-zoom', action='store_true',
                        help='Recheck small neighbouring proposals in selected enlarged crops')
    parser.add_argument('--retry-gaps', action='store_true',
                        help='Check crowded frames for missing neighbours at two orientations')
    parser.add_argument('--retry-reduced', action='store_true',
                        help='Recheck empty frames for large parcels at two reduced scales')
    parser.add_argument('--retry-empty', action='store_true',
                        help='Check empty results at two additional orientations')
    parser.add_argument('--no-appearance', action='store_true',
                        help='Disable recovery based on parcel appearance at both scales')
    parser.add_argument('--no-equipment', action='store_true',
                        help='Replay the previous model without sorting equipment rejection')
    args = parser.parse_args()
    if args.retry_zoom and args.no_refine:
        parser.error('--retry-zoom requires refinement')
    torch.set_num_threads(5)
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    model = DualDetector(args.backbone, device, refine=not args.no_refine, neighbours=not args.no_neighbours,
                         geometry=not args.no_consensus, equipment=not args.no_equipment, appearance=not args.no_appearance,
                         gaps=args.retry_gaps, zoom=args.retry_zoom, reduced=args.retry_reduced, retry=args.retry_empty)
    raw = np.memmap(args.folder/'test.rgb', mode='c', dtype=np.uint8).reshape(-1,304,304,3)
    boxes = []
    start = time.perf_counter()
    for i in range(0,len(raw),8):
        batch = torch.from_numpy(raw[i:i+8]).permute(0,3,1,2).contiguous().to(device)
        boxes.extend(model(batch))
    print(device, len(boxes), 'frames in', round(time.perf_counter()-start,2), 'seconds')
    measure(boxes, args.folder, .52, args.output, decoder=lambda row, _: row)
