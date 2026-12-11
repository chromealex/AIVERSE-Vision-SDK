# Frozen carton mask refinement experiment

Run the shipped Studio multi-size detector and its mask head on each 304 × 304 RGB frame. Keep the original boxes, mask order and every owned pixel. With an optional native replay file, preserve the native plugin's boxes and pixel ownership instead.

Process D-FINE proposals with confidence ≥ 0.50 in descending score order on every split. Reuse the shipped restoreCartonPatches rule unchanged. It rejects a box that extends too close to the frame edge for the 1.25× crop, overlaps an accepted box above 0.25 IoU, fails the existing carton patch classifier across mirrored views, or fails the 0.80 mask-IoU stability test at crop scales 0.8 and 1.25. For an accepted box, render the existing parcel mask model on the RGB pixels. Require ≥80% of that mask to be unowned, then append only those free pixels. Never use rectangle fill as an instance mask.

Generate predictions without reading annotation files. Score with one-to-one pixel mask IoU at 0.50 and 0.75 only after inference. Count gains, losses and added false instances on the complete Package-Seg and Parcel2D test splits, the fixed 40 LSCD sample, and the 174 negative control frames.

```sh
python tests/belts/remia_carton_proposals.py "$MODEL" "$SPLIT" proposals.jsonl
node tests/belts/remia-mask-refinement.cjs "$SPLIT" proposals.jsonl "$OUT"
node tests/belts/fastsam-carton-delta.cjs "$SPLIT" "$OUT" "$OUT/score.json"
```

For the engine-native baseline, append an optional fourth argument to remia-mask-refinement.cjs containing output from `parcel_rasters < "$SPLIT/test.rgb"`. The added mask classifier and refiner are evaluated offline from the shipped model sources.

## Measured changes

| Baseline | Split | Baseline matches | Combined matches | New matches | New false masks | Lost matches |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Studio | Package-Seg test | 406 | 422 | 16 | 3 | 0 |
| Studio | Parcel2D Real test | 272 | 275 | 3 | 1 | 0 |
| Studio | LSCD validation sample | 1 | 1 | 0 | 1 | 0 |
| Studio | Negative controls | 0 | 0 | 0 | 0 | 0 |
| Engine C++ | Package-Seg test | 338 | 365 | 27 | 3 | 0 |
| Engine C++ | Parcel2D Real test | 21 | 34 | 13 | 2 | 0 |
| Engine C++ | LSCD validation sample | 1 | 1 | 0 | 1 | 0 |
| Engine C++ | Negative controls | 0 | 0 | 0 | 0 | 0 |

Every original mask retained its pixels and index on both baselines. The candidate added false instances on all three positive datasets, and found no additional instance in the dense LSCD sample. The default engine and Studio inference paths therefore retain their existing behavior.
