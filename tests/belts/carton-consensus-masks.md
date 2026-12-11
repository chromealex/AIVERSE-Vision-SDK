# Frozen specialist and D-FINE carton mask experiment

Use the local LSCD transfer checkpoint with SHA-256 a9a20a02503d30dbfd76c57282f35f0e5bf5cea3eb28a2ffc8b6d25ff868c8ee and the pinned Remia D-FINE checkpoint. Run both on identical 640 × 640 RGB images. For the 40 LSCD frames, resize the original oriented image directly. For Package-Seg, Parcel2D Real and negative controls, upscale the same 304 × 304 SDK RGB input that produced the Studio baseline. D-FINE keeps its weights and normalization; set its processor input and padding to 640 for this experiment.

Preserve each Studio mask, its order, and its pixels. Consider specialist predictions in descending confidence (minimum 0.85). Require an independent D-FINE box with confidence ≥0.50 and detector-box IoU ≥0.50. Reduce the specialist's foreground mask to 304 × 304 using area interpolation and cutoff 0.5. Reject a mask if more than 20% of its pixels already belong to an accepted instance. Append the remaining unowned pixels as a new instance. These thresholds apply to every recording. Evaluation uses one-to-one instance mask IoU ≥0.50; report changes at 0.75 as a secondary check.

For each split, use the unmodified Studio baseline.jsonl from the remia-mask-refinement replay. Run:

```sh
python tests/belts/carton_consensus_masks.py "$LOCAL_TRANSFER" "$REMIA" "$SPLIT" "$BASELINE" "$OUT"
node tests/belts/fastsam-carton-delta.cjs "$SPLIT" "$OUT" "$OUT/score.json"
```

Append `--image-root "$LSCD_IMAGES"` for the LSCD run. Run the independent sorting video check only if no newly added false mask occurs on any of the four primary splits.

## Measured changes

| Split | Frames | Instances | Baseline matches | Combined matches | New matches | New false masks | Lost matches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Package-Seg test | 292 | 2389 | 406 | 412 | 6 | 0 | 0 |
| Parcel2D Real test | 294 | 408 | 272 | 272 | 0 | 0 | 0 |
| LSCD validation sample | 40 | 541 | 1 | 1 | 0 | 0 | 0 |
| Negative controls | 174 | 0 | 0 | 0 | 0 | 0 | 0 |
| Sorting outlines | 16 | 70 | 35 | 35 | 0 | 0 | 0 |
| Sorting replay | 8 | 31 | 14 | 14 | 0 | 0 | 0 |
| Sorting groups | 6 | 22 | 12 | 12 | 0 | 0 | 0 |

The primary splits contain 800 frames. All six added masks matched Package-Seg instances; the number of its missed instances fell from 1,983 to 1,977. On LSCD, only two specialist detections in 40 images reached 0.85. Neither had a qualifying D-FINE box. The two sorting videos (file-004.mp4 and file-005.mp4) contributed 30 distinct sampled frames with 123 labelled parcels and no added instances. Scoring checked all original masks as a byte-for-byte identical prefix of each output row’s run lists.

To regenerate the three sorting samples, run `python tests/belts/sorting-split.py "$VIDEOS" "$SPLIT" --outlines`, then repeat with `--replay` and `--groups` in separate directories. To create each Studio baseline, run the following using `--sorting` for outlines, `--replay` for replay or `--groups` for groups.

```sh
node tests/belts/mask-audit.cjs "$SPLIT" - studio.json --multi-size "$MODE"
node -e 'for (const {image,runs} of require(process.argv[1]).frames) console.log(JSON.stringify({image,runs}))' "$PWD/studio.json" > baseline.jsonl
```

A second run reproduced all four primary outputs byte for byte. Of 14 Package-Seg specialist proposals above 0.85, D-FINE confirmed 10 and six added new instances. All four confirmed Parcel2D proposals overlapped existing masks. The negative recordings produced zero specialist proposals above threshold.
