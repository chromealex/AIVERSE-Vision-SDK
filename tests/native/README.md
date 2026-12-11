# Native Vision integration and parcel replay

Configure this directory with CMake, pointing `AIVERSE_ROOT` at an engine checkout and `AIVERSE_BUILD` at a matching engine build containing `aiverse_lua` and `aiverse_engine`. Build both test executables and run CTest. The integration test attaches the engine's client UI Lua services to a real Lua VM and checks the asynchronous replies. To exercise a positive RGB frame, set `VISION_POSITIVE_RGB_BASE64` to a file containing its standard base64 payload without newlines.

To replay Package-Seg, unpack the test raster and polygons using `tests/belts/package-seg.py` and `tests/belts/mask-data.py` with the same archive and output directory. Set `D` to that directory.

```sh
build/parcel_rasters < "$D/test.rgb" > parcel-instances.jsonl
node tests/native/score_parcels.cjs "$D" parcel-instances.jsonl
```

Add `--coverage` to score_parcels.cjs to distinguish annotations with no
raster pixels, parcels untouched by predictions, partial overlaps below
IoU 0.5, and parcels with an eligible match. The report computes the maximum
possible number of one-to-one matches at IoU 0.5 independently of the usual
greedy assignment. This diagnosis uses only the completed detector outputs.

With printed cartons enabled, the 292 Package-Seg test images contained
2,389 annotations. One polygon had no raster pixels, 1,892 had no predicted
pixel, 153 had overlap below threshold and 343 had an eligible prediction.
The maximum one-to-one assignment and the existing scorer both matched 338.
On 147 validation images both matched 168 of 1,538. In a separate validation
ablation, bypassing the full-frame texture gate yielded the same 168 matches
and 35 unmatched detections, while raising false detections on the 174 empty
control frames from zero to 147. The deployed frame gate was retained.

Use the same commands for a control or sorting dataset containing 304 × 304 concatenated RGB frames and aligned polygons. Each model update should regenerate the native model constants with `python3 tests/native/generate_parcel_weights.py` before replay.

To open exact native masks in Studio, export the analysis next to a local video. This uses FFmpeg, FFprobe, Python 3.11+ and the native executable above. The exporter checks the frame count and binds the output to the source file digest and presentation timestamps.

```sh
python3 tests/native/export_parcel_video.py sorting.mp4 build/parcel_rasters sorting.mp4.parcels.json
```

Pass `--workers 4` to the Python exporter to process up to four frames concurrently. The default is one. The native replay executable accepts one through eight workers and serializes results in input order. This option applies to offline exports. The live engine bridge retains its existing scheduling.

Two 10-second, 300-frame excerpts starting five seconds into sorting recordings file-004 and file-005 were exported on macOS arm64. Median wall time for the complete Python command (three alternating runs per setting) fell from 1.884 s to 0.955 s and from 1.385 s to 0.730 s respectively with four workers. Each clip produced byte-identical JSON across all six runs. These times include probing, hashing, decoding, native analysis and writing JSON.

For an independent check, decode the same source with FFmpeg to a 304-square RGB24 stream using `-fps_mode passthrough`, and pipe it into a reference parcel_rasters executable with default settings. Save the JSONL on stdout. Run:

```sh
node tests/native/verify_parcel_export.cjs sorting.mp4 sorting.mp4.parcels.json reference.jsonl
```

The check uses Studio's analysis reader, the source SHA-256, frame timestamps in stream time-base units and pixel owners from the independent replay. It also verifies the exact display rectangle for every instance against the union of its native proposal and refined mask. On sorting-3s.mp4 this covered 90 frames and 319 instance masks. Enlarging one box while preserving every mask pixel failed on the altered frame. Three alternating full exports per worker setting with printed-carton detection (macOS arm64, C++ -O3) yielded median rates of 23.49 FPS with one worker and 76.33 FPS with four. All six review files were byte-identical. These rates include the Python process, decoding and serialization. Both excerpts passed (156 and 68 instance masks). An additional 33-frame variable-rate MP4 started at 400 ms and passed with eight workers, including the final partial batch.

Open the source video and its JSON in the parcel section of Vision SDK and enable the mask overlay. To render a shareable review of a constant-rate 4:3 recording, use the existing Playwright exporter. The following example assumes a 30 FPS clip.

```sh
node tests/belts/sorting-video.cjs sorting.mp4 sorting-review.mp4 30
```

MP4 imports retain a delayed first video timestamp, including video-only files with an initial empty edit. For these clips use the updated exporter and panel together. Regenerate older JSON exports of delayed-start MP4 files because their normalized timestamps discard the offset. Existing exports with a zero video start keep their timeline. The reader handles variable frame spacing and replays crossed analysis frames when playback starts before the first video sample.

For the checked-in model, the 292 Package-Seg test frames produce 423 masks, of which 338 match at IoU ≥ 0.50. The SHA-256 of the LF-terminated `parcel_rasters` JSONL is `49acdb897e929efd4d2dddd2220c5da3f471f0a648c9f084547ce4b35919873d`. Use the same prepared RGB file when comparing compilers. A divergence on the 24 × 24 crop boundary can change the mask without changing its box.

The integration test pauses its worker before the real inference call to exercise overload deterministically. It checks that 15 concurrent requests fail with the busy error, camera metadata remains accessible during that frame, the accepted frame returns once via the game-thread pump, and a subsequent frame is accepted. It also unregisters the plugin with a frame in flight. A separate process-exit check verifies worker teardown without requiring another pump. These tests use no timing threshold to simulate a target frame rate.

For a performance comparison, compile parcel_rasters from both revisions with the same compiler, optimization level and architecture. The replay includes reading the prepared RGB frames, inference and serializing every result. It checks the complete output digest on all six runs and reports the median for each binary.

```sh
python3 tests/native/compare_replay_speed.py before/parcel_rasters after/parcel_rasters "$D/test.rgb"
```

On an Apple M3 Ultra with native arm64 Clang -O3, grouping four output channels in each convolution reduced the median for 292 Package-Seg frames from 7.209 to 4.296 seconds. Boxes and mask runs retained the replay digest above. On the separate 174 parcel-free control frames, both builds returned identical output.

The texture gate now reuses sums from aligned 4 × 4 cells across its overlapping 8-, 16- and 32-pixel blocks. On the same arm64 replay path, the following median times include reading prepared RGB and emitting instance masks. They exclude video decode and Studio rendering.

| Replay | Frames | Before | With shared block sums |
| --- | ---: | ---: | ---: |
| Package-Seg test | 292 | 4.308 s | 4.118 s |
| Parcel2D | 294 | 1.590 s | 1.405 s |
| Parcel-free controls | 174 | 0.275 s | 0.173 s |

The serialized results matched byte-for-byte in all six timed runs of each replay. A separate comparison of all 192 block histogram counts and the gate decision matched on 913 recorded RGB frames across five sets and on 12 generated RGB/RGBA frames, including near-uniform input.

The native texture filter also computes its logarithmic histogram bin boundaries once per frame. A pixel's four-neighbour intensity difference is an exact multiple of 0.25, so the 4,081 possible magnitudes can use an indexed table. The texture_change_bins CTest compares every index with the direct logarithm at sampled scale boundaries and their adjacent representable values.

| arm64 Clang -O3 replay | Frames | Direct logarithm | Indexed bins |
| --- | ---: | ---: | ---: |
| Package-Seg development | 147 | 2.183 s | 2.177 s |
| Package-Seg test | 292 | 4.059 s | 4.057 s |
| Parcel2D Real | 294 | 1.392 s | 1.337 s |
| Sorting sample | 6 | 0.025 s | 0.021 s |
| Parcel-free controls | 174 | 0.174 s | 0.119 s |

The six interleaved runs per set produced byte-identical boxes and mask runs. A gate-only replay on Package-Seg test took 0.231 s before and 0.141 s after, with identical frame decisions. The full Package-Seg test replay was effectively unchanged in speed. These are native RGB replay times; Studio video decoding and drawing are outside the measurement.

## Locate missed instances

Build the optional parcel_proposal_trace diagnostic. It runs the unchanged dense detector on each full frame, including frames that the texture filter would skip. No annotations enter inference. Compare the trace with the normal plugin replay on the same RGB stream:

```sh
cmake --build build --target parcel_rasters parcel_proposal_trace
build/parcel_proposal_trace < "$D/test.rgb" > stages.jsonl
build/parcel_rasters < "$D/test.rgb" > output.jsonl
node tests/native/proposal_losses.cjs "$D" stages.jsonl output.jsonl
```

The audit first records the actual one-to-one mask matches at IoU ≥ 0.50. For each remaining reference it compares the bounding box of its rasterized polygon to the scored candidates both before and after suppression, using box IoU ≥ 0.50. A box can cover more than one reference in this diagnostic. The groups locate likely bottlenecks; they do not estimate how many correct masks a relaxed filter would recover.

| Reference outcome | Package-Seg test | Development sample |
| --- | ---: | ---: |
| Labelled instances | 2,389 | 1,538 |
| Mask matched | 338 | 168 |
| No reference pixels at 304 square | 1 | 0 |
| No aligned scored candidate before suppression | 1,767 | 1,204 |
| Last aligned candidate lost during suppression | 9 | 2 |
| Aligned proposal on a rejected frame | 16 | 0 |
| Aligned proposal but no aligned box survived foreground filtering | 241 | 160 |
| Aligned final box but no mask match | 17 | 4 |

In a separate experiment the dense input size was changed from 224 to 288, keeping the 304-square source, weights and all thresholds fixed. Test matches increased from 338 to 414, while unmatched predictions increased from 85 to 241. Development matches fell from 168 to 162 and unmatched predictions increased from 35 to 82. The 174 parcel-free controls remained clear at both sizes. The plugin continues to use the 224-pixel input.

Relaxing overlap suppression from 0.40 to 0.65 recovered one additional test match and added four unmatched predictions. The development result was unchanged. Lowering the dense score cutoff from −0.25 to −1.5 with default suppression produced the following results. Each cell gives matched / unmatched predictions at mask IoU ≥ 0.50.

| Evaluation set | Default | Lower score cutoff |
| --- | ---: | ---: |
| Package-Seg test (292 frames) | 338 / 85 | 401 / 96 |
| Package-Seg development (147 frames) | 168 / 35 | 183 / 40 |
| Parcel2D (294 frames) | 21 / 17 | 21 / 19 |
| Sorting sample (6 frames) | 2 / 0 | 2 / 0 |
| Parcel-free controls (174 frames) | 0 / 0 | 0 / 0 |

Neither threshold change was adopted. The lower cutoff recovered additional Package-Seg instances but increased unmatched predictions on Parcel2D without recovering a parcel there. The pre-suppression alignment counts point to the scored box candidates as the first stage to improve.

### Where touching pairs disappear

Append `--pairs` to the proposal_losses.cjs command above. Each contacting pair is counted once per frame. First credit pairs with two one-to-one mask matches. For each remaining pair, check if **two distinct** proposal indices can cover its two reference boxes at box IoU ≥ 0.50. Sharing the same single candidate fails this test. Each pair is classified at its first failing stage. In a group of three, a parcel can belong to multiple pairs. Candidate availability is a local box diagnostic and does not guarantee two good masks.

| Pair outcome | Package-Seg test | Development | Parcel2D Real | Sorting groups |
| --- | ---: | ---: | ---: | ---: |
| Touching pairs | 1,039 | 396 | 19 | 5 |
| Both masks matched | 27 | 6 | 0 | 0 |
| Neither parcel had an aligned raw candidate | 733 | 332 | 10 | 1 |
| Only one parcel had an aligned raw candidate | 220 | 47 | 7 | 2 |
| Both parcels shared the only aligned candidate | 6 | 0 | 0 | 0 |
| Two distinct candidates lost during overlap suppression | 4 | 0 | 0 | 0 |
| Frame rejected after two distinct proposals survived suppression | 3 | 0 | 0 | 2 |
| Selection failed to retain two distinct aligned boxes | 46 | 11 | 2 | 0 |
| Two distinct final boxes without two matched masks | 0 | 0 | 0 | 0 |

On the 292 test frames, 959 of 1,012 unsuccessful pairs lacked two distinct aligned candidates before overlap suppression. On development, the corresponding figure was 379 of 390. Changing suppression or mask boundaries alone cannot supply the missing box proposals at that stage.

### Frozen-backbone training experiment

Run `python3 tests/belts/fit_dense_head.py package-seg.zip candidate.js` in the PyTorch training environment to refit the final scoring and box regression layer. This uses the 1,758 named training images selected by the original trainer, a fixed seed, four passes and the same soft centre targets. In a separate checkout, replace warehouse/dense-parcel-weights.js with candidate.js, regenerate ParcelWeights.inc, then rebuild parcel_rasters. All comparison runs used the default inference thresholds and downstream mask model.

| Native mask evaluation (matched / unmatched) | Shipped weights | Refitted head |
| --- | ---: | ---: |
| Package-Seg development | 168 / 35 | 143 / 18 |
| Package-Seg test | 338 / 85 | 280 / 54 |
| Parcel2D | 21 / 17 | 14 / 10 |
| Sorting sample | 2 / 0 | 1 / 0 |
| Parcel-free controls | 0 / 0 | 0 / 0 |

Fitting only the last layer with the original objective reduced both false positives and recall. The candidate is excluded from distribution.

### Separation of touching parcels

Pass `--pairs` after the replay JSONL in score_parcels.cjs. A reference pair counts once per frame if its raster masks overlap or have horizontally, vertically or diagonally adjacent pixels at 304 × 304. Larger groups contribute one entry per contacting pair. Both parcels must match separate predictions at mask IoU ≥ 0.50 under the standard full-frame assignment.

| Both members matched | Shipped weights | Head only | Final spatial convolution and head |
| --- | ---: | ---: | ---: |
| Package-Seg development, 396 touching pairs | 6 | 4 | 5 |
| Package-Seg test, 1,039 touching pairs | 27 | 15 | 15 |

The last candidate uses the same training command with `--adapt-features`. Its native replay produced 271 matched / 48 unmatched predictions on Package-Seg test, 137 / 19 on development, 20 / 12 on Parcel2D, 1 / 0 on the sorting sample and 0 / 0 on parcel-free controls. With the shipped weights, 130 test pairs had one member detected and 882 had neither detected. A count of missed pairs alone does not distinguish merging from missing detections. Neither refit was adopted.

### Supplementary offline parcel masks

The offline benchmark accepts `--image-size 640 --confidence .75` in parcel_instance_masks.py. All five replays below used those settings with the same dense169 checkpoint (SHA-256 7cbcd9c697ac3d9a427eec126cfe538377c593ca9f23c5315ad19595039149cf). The source is always the 304 × 304 RGB replay. These settings apply to the offline benchmark only.

For the combined experiment, produce native JSONL and offline JSONL on exactly the same RGB sequence and in the same order. Native rows carry no image identifier. The evaluator checks row counts and the offline image names against the reference order.

```sh
node tests/native/confirmed_frame_masks.cjs native.jsonl offline.jsonl > combined.jsonl
node tests/belts/full-frame-mask-score.cjs "$D" combined.jsonl summary.json --pairs
```

Combination preserves native masks, accepts extra masks only on a frame with a native detection, and rejects every extra mask sharing a pixel with a native mask. Each cell below shows matched / unmatched predictions.

| Set | Native | Offline alone | Combined |
| --- | ---: | ---: | ---: |
| Package-Seg test | 338 / 85 | 448 / 85 | 498 / 132 |
| Package-Seg development | 168 / 35 | 243 / 55 | 263 / 70 |
| Parcel2D | 21 / 17 | 220 / 23 | 34 / 17 |
| Sorting sample | 2 / 0 | 1 / 3 | 2 / 0 |
| Parcel-free controls | 0 / 0 | 0 / 81 | 0 / 0 |

On the 1,039 contacting test pairs, both instances matched in 27 native, 53 offline and 47 combined cases. On the 396 development pairs the corresponding counts were 6, 14 and 15. The frame condition cleared all 64 affected parcel-free frames but excluded many true Parcel2D predictions. The combined experiment also increased false positives on populated Package-Seg frames, so it remains outside the runtime.

Pass the dataset folder after the two replay paths to check each non-overlapping supplementary mask with the existing Studio carton crop classifier. This can add a parcel even if the native frame has no detections. Add `--stable` to also require agreement of the independent Studio refinement masks at three crop sizes. The RGB frames are matched to the offline prediction names; the native input must come from the same sequence. Inference reads no annotation polygons.

| Set | Checked crop, matched / unmatched | Checked crop plus mask stability, matched / unmatched |
| --- | ---: | ---: |
| Package-Seg test | 383 / 91 | 366 / 88 |
| Package-Seg development | 195 / 43 | 185 / 40 |
| Parcel2D | 91 / 24 | 36 / 18 |
| Sorting sample | 2 / 0 | 2 / 0 |
| Parcel-free controls | 0 / 5 | 0 / 1 |

On Package-Seg test, both members matched in 30 contacting pairs with the crop check and 28 with stability (27 native). The 174 controls contain zero labelled parcels but may show other objects on a moving belt. All five crop-only control errors occurred on the Heathrow baggage carousel. The surviving stability error at 21.5 seconds covers a tan piece of luggage. Stability reduced false positives but also removed 55 correct Parcel2D masks compared with the crop check alone. Both configurations remain experimental.

### Independent suitcase training set

The offline parcel_baggage_check.py experiment fits a linear classifier on frozen YOLO11n features using 227 annotated suitcase crops from 94 COCO 2017 validation photographs and 227 parcel crops from distinct Package-Seg training filename groups. COCO validation is a training source for this experiment. Heathrow and the four positive evaluation sets are excluded from fitting. Source pixels from the conveyor replays are square-resized to 304 before cropping; training crops are drawn from original photographs. The veto threshold of 0.90 was set before the replay.

Use the official COCO annotations_trainval2017.zip and a directory containing the corresponding val2017 JPEGs (12-digit image IDs). The suitcase_boxes function identifies the required images by category, crowd flag and minimum box size. The YOLO11n segmentation backbone used here had SHA-256 55ed65c56c91713d23e8402371c6c49a6fd84f257f7dce452e8d70e41dcbe152. Use local trusted weights in the same Ultralytics environment as parcel_instance_masks.py.

```sh
python3 tests/belts/parcel_baggage_check.py yolo11n-seg.pt baggage-head.pt fit package-seg.zip annotations_trainval2017.zip val2017
python3 tests/belts/parcel_baggage_check.py yolo11n-seg.pt baggage-head.pt apply "$D" offline.jsonl filtered.jsonl
node tests/native/confirmed_frame_masks.cjs native.jsonl filtered.jsonl "$D" > checked.jsonl
```

The veto reduced offline-only false detections on the 174 parcel-free frames from 81 to 67. After the SDK crop check it removed one Heathrow detection (29.5 s), leaving four. With the additional stability check, the error at 21.5 s persisted. All Package-Seg test and sorting-sample output masks were identical before and after the veto. On development, matches / unmatched declined from 195 / 43 to 193 / 42. On Parcel2D, matches / unmatched declined from 91 / 24 to 90 / 24. This configuration is excluded from distribution.

### Reflected-input replay

Run `python3 tests/native/reflected_parcels.py /path/to/parcel_rasters "$D/test.rgb" new-output-dir` with NumPy installed. Score two.jsonl and three.jsonl with score_parcels.cjs and --pairs. Both preserve the original output instances. The two-pass experiment adds disjoint horizontal-reflection masks after mapping them back to source coordinates. The three-pass variant also requires mask IoU ≥ 0.65 with one individual vertical-reflection result. The final column additionally applies the Studio crop and mask stability checks described above to the disjoint additions. Cells give matched / unmatched masks.

| Replay | Native | Two passes | Three passes | Three plus crop checks |
| --- | ---: | ---: | ---: | ---: |
| Package-Seg development | 168 / 35 | 214 / 53 | 182 / 37 | 170 / 36 |
| Package-Seg test | 338 / 85 | 438 / 125 | 366 / 91 | 345 / 85 |
| Parcel2D | 21 / 17 | 27 / 22 | 21 / 18 | 21 / 17 |
| Sorting sample | 2 / 0 | 2 / 1 | 2 / 1 | 2 / 0 |
| Parcel-free controls | 0 / 0 | 0 / 1 | 0 / 0 | 0 / 0 |

Both members of a contacting test pair matched in 27, 42, 30 and 27 cases respectively, out of 1,039. The two-pass gain in group coverage came with additional errors on every evaluation set. The strictest variant recovered seven test masks at the original unmatched count but added one development error and did not improve pair coverage. These are offline experiments.

### Independent box and RGB contour check for supplementary parcel masks

Replay the high-confidence dense169 masks described above and the pinned Remia carton boxes on the same ordered RGB frames. Keep native instances first. For disjoint supplementary masks that own no native pixels, require a D-FINE box score of at least 0.80 and bounding-box IoU of at least 0.65. For the contour check, run GrabCut from that box and require mask IoU of at least 0.75. The optional native frame check admits supplementary masks only when the native texture test accepts the frame. All recordings use the same thresholds.

```sh
python tests/belts/carton_contour_agreement.py "$SPLIT" "$BASELINE_MASKS" "$DENSE_MASKS" "$REMIA_BOXES" "$OUT" --trace "$NATIVE_TRACE"
node tests/belts/full-frame-mask-score.cjs "$SPLIT" "$OUT/texture.jsonl" "$OUT/texture-score.json" --pairs
```

Generate the native trace with parcel_proposal_trace on the same test.rgb in the same frame order. The baseline uses the native instance masks in Studio row-run format. The experiment also writes supported.jsonl (box check) and verified.jsonl (box and contour checks). These outputs can be scored with the same command. OpenCV and NumPy are required for offline contour extraction.

Counts show **matched / false instances**, with one-to-one mask IoU ≥ 0.50.

| Split | Frames | Labelled instances | Native | Box check | Box + contour | Box + contour + native frame check |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Package-Seg validation | 147 | 1,538 | 168 / 35 | 191 / 38 | 181 / 38 | 181 / 38 |
| Package-Seg test | 292 | 2,389 | 338 / 85 | 369 / 92 | 350 / 87 | 346 / 87 |
| Parcel2D Real test | 294 | 408 | 21 / 17 | 168 / 17 | 148 / 17 | 43 / 17 |
| Sorting groups | 6 | 22 | 2 / 0 | 2 / 0 | 2 / 0 | 2 / 0 |
| Negative controls | 174 | 0 | 0 / 0 | 0 / 30 | 0 / 26 | 0 / 0 |

The frame check eliminated all 26 false instances from contour verification on negative controls. It retained two additional fully detected touching pairs on Package-Seg test (29 versus 27), along with two additional false instances. Applying the existing crop stability check to this output restored baseline counts on both test splits and retained only four additional validation matches. These results rule out shipping either combination. The largest measured loss from frame-wide rejection was on Parcel2D, where 105 contour-verified matches disappeared. The surviving false instances on positive Package-Seg frames require instance-level verification.

### Per-instance checks after contour verification

Two offline checks operate on supplementary instances from verified.jsonl. The outline check accepts one exterior contour with solidity ≥ 0.96 whose convex four- to six-corner approximation retains ≥ 94% of its area (Douglas–Peucker tolerance of 2% of perimeter). The appearance check uses the frozen suitcase/parcel classifier described above, requiring suitcase score ≤ 0.10. Both preserve native masks and use the same criteria on all frames.

```sh
python tests/belts/carton_shape_check.py "$BASELINE_MASKS" "$OUT/verified.jsonl" "$OUT/shape.jsonl"
python tests/belts/parcel_baggage_check.py yolo11n-seg.pt baggage-head.pt apply "$SPLIT" "$OUT/verified.jsonl" "$OUT/appearance.jsonl" --baseline "$BASELINE_MASKS" --require-parcel
node tests/belts/full-frame-mask-score.cjs "$SPLIT" "$OUT/appearance.jsonl" "$OUT/appearance-score.json" --pairs
```

For the combined check, substitute shape.jsonl for verified.jsonl in the second command. Cells give matched / false instances at mask IoU ≥ 0.50.

| Split | Native | Outline | Appearance | Both |
| --- | ---: | ---: | ---: | ---: |
| Package-Seg validation | 168 / 35 | 170 / 35 | 172 / 35 | 170 / 35 |
| Package-Seg test | 338 / 85 | 338 / 85 | 347 / 87 | 338 / 85 |
| Parcel2D Real | 21 / 17 | 79 / 17 | 23 / 17 | 21 / 17 |
| Sorting groups | 2 / 0 | 2 / 0 | 2 / 0 | 2 / 0 |
| Negative controls | 0 / 0 | 0 / 7 | 0 / 0 | 0 / 0 |

All seven false outline detections occurred on the Heathrow baggage carousel. The appearance check removed all control errors but retained only two of the contour check's 127 additional Parcel2D matches. Requiring both checks recovered zero additional test instances in either positive test set. This experiment provides no basis for enabling these filters by default.

### Extra native passes on enlarged crops

Run the same C++ segmenter on the complete 304 × 304 image and four corner crops at each of two sizes (208 and 240). Enlarge crops to model input size with bilinear interpolation; project integer owners back using nearest-neighbour sampling. Reject masks within two pixels of an artificial crop edge and masks that intersect any accepted instance. Preserve the full-frame boxes and original owned pixels first. All five splits use identical parameters.

```sh
python tests/native/tiled_parcels.py build/parcel_rasters "$D/test.rgb" "$OUT"
node tests/native/score_parcels.cjs "$D" "$OUT/confirmed.jsonl" --pairs
```

The tiles output accepts disjoint 208-crop masks. The confirmed output also requires mask IoU ≥ 0.65 with an independent 240-crop result from the same model. The neighbors output additionally requires contact with an original mask within one horizontal, vertical or diagonal pixel. The table shows matches / unmatched predictions / fully detected touching pairs, using the existing one-to-one mask evaluation.

| Split | Full frame | Enlarged crops | Both crop sizes agree | Agreement and contact |
| --- | ---: | ---: | ---: | ---: |
| Package-Seg development | 168 / 35 / 6 | 192 / 153 / 7 | 182 / 58 / 7 | 168 / 35 / 6 |
| Package-Seg test | 338 / 85 / 27 | 418 / 273 / 34 | 388 / 153 / 31 | 338 / 86 / 27 |
| Parcel2D Real | 21 / 17 / 0 | 25 / 22 / 0 | 25 / 18 / 0 | 21 / 17 / 0 |
| Sorting groups | 2 / 0 / 0 | 2 / 2 / 0 | 2 / 0 / 0 | 2 / 0 / 0 |
| Negative control frames | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

All 913 frames were replayed twice. The single-size and cross-size outputs were byte-identical across repeats. On Package-Seg test the cross-size rule retained all previously matched reference indices and added 50 matches. Of the 68 added unmatched masks, 36 covered no annotated parcel pixels and 32 intersected an annotation below mask IoU 0.50. None qualified as a second mask at IoU ≥ 0.50 on an already matched parcel. Requiring D-FINE box support (0.80 score and 0.65 box IoU) plus the existing RGB contour check on these additions yielded 340 matches, 86 unmatched and 27 fully detected pairs. The enlarged-crop passes remain offline because of the regressions on positive scenes.

### Training a verifier on native crop proposals

Prepare one augmentation per training source, excluding source stems shared with validation or test. Generate native proposals on those images before fitting the verifier. On 678 Package-Seg training images the one-to-one scorer assigned 992 positive and 204 negative mask targets at IoU ≥ 0.50. The verifier combines frozen YOLO11n-seg features from the original crop and a copy with the background masked out. At inference it checks the baseline mask prefix and filters only the additional masks.

```sh
python tests/native/prepare_tile_training.py "$ZIP" "$TRAIN"
python tests/native/tiled_parcels.py "$BINARY" "$TRAIN/test.rgb" "$TRAIN_PRED"
python tests/native/tile_mask_verifier.py "$BACKBONE" "$HEAD" "$TRAIN" "$TRAIN_PRED/tiles.jsonl" fit
python tests/native/tile_mask_verifier.py "$BACKBONE" "$HEAD" "$D" "$OUT/tiles.jsonl" apply "$OUT/baseline.jsonl" "$OUT/filtered.jsonl" --threshold .9
node tests/belts/full-frame-mask-score.cjs "$D" "$OUT/filtered.jsonl" "$OUT/filtered-score.json" --pairs
```

Here baseline.jsonl uses the Studio evaluator's image/runs representation for the original full-frame masks. Substitute confirmed.jsonl to check two-size agreement. Counts are matched instances / unmatched predictions / fully detected touching pairs.

| Split | Tiles, 0.50 | Tiles, 0.90 | Confirmed, 0.50 | Confirmed, 0.90 |
| --- | ---: | ---: | ---: | ---: |
| Package-Seg development | 183 / 100 / 7 | 170 / 36 / 6 | 178 / 47 / 7 | 169 / 35 / 6 |
| Package-Seg test | 405 / 149 / 34 | 352 / 92 / 29 | 381 / 109 / 31 | 344 / 87 / 27 |
| Parcel2D Real | 25 / 22 / 0 | 25 / 17 / 0 | 25 / 18 / 0 | 25 / 17 / 0 |
| Sorting groups | 2 / 1 / 0 | 2 / 0 / 0 | 2 / 0 / 0 | 2 / 0 / 0 |
| Negative control frames | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

At 0.90 the single-size verifier retained every baseline reference match on Package-Seg test and added 14. It introduced seven unmatched masks and recovered only two more complete pairs. At the same threshold two-size agreement recovered no additional complete pairs. The verifier remains an offline experiment. The observed proposal coverage and false positives do not support release.

### Proposal coverage by parcel size and agreement across views

Run `node tests/native/proposal_size_audit.cjs "$D" stages.jsonl` using the trace command above. For each nonempty reference raster this counts whether any dense candidate before suppression covers its box at IoU ≥ 0.50. Candidates may support more than one reference. Sizes below are the shorter side of the reference bounding box in 304-square source pixels. The two counts per split use identical input and weights with dense score cutoffs of −0.25 and −1.5 respectively.

| Short side | Development, aligned / aligned at lower cutoff / total | Test, aligned / aligned at lower cutoff / total |
| --- | ---: | ---: |
| <16 | 30 / 77 / 331 | 19 / 92 / 345 |
| 16–31 | 98 / 195 / 779 | 283 / 603 / 1112 |
| 32–63 | 187 / 335 / 366 | 290 / 649 / 817 |
| 64+ | 15 / 44 / 62 | 15 / 63 / 114 |

One test annotation has no rasterized pixels. Below 32 pixels, 838 of 1,110 development references and 762 of 1,457 test references still lack an aligned candidate at the lower cutoff. Among the remaining development references, only 49 of 428 lack one. This points to small-instance proposal training as a priority.

For an end-to-end replay, run parcel_rasters with each cutoff, then append only disjoint low-cutoff masks supported by a horizontal reflection, enlarged crops, or either. The supporting mask must reach mask IoU 0.65 individually. Provide the streams from the same RGB sequence in the same order.

```sh
python tests/native/corroborate_parcels.py native.jsonl weak.jsonl two.jsonl > corroborated.jsonl
node tests/native/score_parcels.cjs "$D" corroborated.jsonl --pairs
```

Replace two.jsonl with tiles.jsonl for the crop check or pass both witness files. The reflection check yielded 175 matched / 36 unmatched / 6 complete touching pairs on development and 351 / 88 / 28 on test. Crops yielded 169 / 36 / 6 and 341 / 89 / 27. Either witness yielded 175 / 37 / 6 and 352 / 91 / 28. All three kept the baseline counts on Parcel2D, sorting and the empty controls. The additional false positives on populated scenes exclude these checks from the default runtime.

### Fine-tuning the native detector for small parcels

Use the train-hard directory from prepare_tile_training.py. The experiment freezes the quantized feature extractor, refits its final convolution for 12 epochs, and requantizes only that layer. It uses the original soft-center and box targets. Training includes 678 distinct training images with 2,601 parcel annotations. A total of 1,482 have a short side below 32 pixels using polygon extents at 304 square. Only 151 training images have at least four such annotations, compared with 145 of 147 development images and 192 of 292 test images.

In an isolated SDK checkout, generate a fresh dense-parcel-weights.js outside the warehouse directory, then copy it to warehouse/dense-parcel-weights.js in that checkout. Run generate_parcel_weights.py and rebuild parcel_rasters and parcel_proposal_trace. Replay the same ordered RGB streams with the default native thresholds. The training code reads only the training directory and the original shipped model.

```sh
python tests/native/train_small_parcel_head.py "$TRAIN" /tmp/small-head.js --small-weight 3
```

For the matched training control, start again with the shipped model and use --small-weight 1. Weight 3 increases the classification and regression loss on positive cells associated with a narrow parcel, leaving background cells at weight 1. The table gives matched masks / unmatched masks / fully matched touching pairs.

| Dataset | Shipped | Refit, weight 1 | Refit, weight 3 |
| --- | ---: | ---: | ---: |
| Package-Seg development | 168 / 35 / 6 | 131 / 13 / 3 | 160 / 25 / 7 |
| Package-Seg test | 338 / 85 / 27 | 248 / 43 / 14 | 301 / 69 / 24 |
| Parcel2D Real | 21 / 17 / 0 | 14 / 7 / 0 | 16 / 11 / 0 |
| Sorting groups | 2 / 0 / 0 | 0 / 0 / 0 | 1 / 0 / 0 |
| Negative controls | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

At the raw box stage on test, weight 3 covered 305 of 1,457 references below 32 pixels (shipped 302, equal-weight refit 252). On development it covered 104 of 1,110 (shipped 128, equal-weight refit 87). Agreement between the weighted model and the low-cutoff native masks, using corroborate_parcels.py as above, recovered two test matches but added two false positives, with zero extra complete test pairs. These results rule out replacing the shipped layer with either refit.

### Oversampling dense training frames and adapting spatial features

Use the same training command with `--dense-repeat 5` to present each of the 151 training frames with four or more small parcels five times per epoch. This yields 755 dense entries out of 1,282 per epoch, drawn from the same 678 source images. Both runs use small-weight 3. Add `--tune-features` to train the last two 3×3 convolution layers at 0.0001 alongside the output layer at 0.001. Without this flag only the output layer is trained. Each run starts from the original shipped model.

Requantize and build each experimental C++ executable as described above. For the last column, use corroborate_parcels.py with the shipped output first, the adapted-features output second and the output-only refit as the witness. The existing pixel-disjointness and 0.65 mask-IoU agreement rules apply on every frame. Results below are matched masks / unmatched masks / fully matched touching pairs.

| Dataset | Shipped | Dense frames, output layer | Dense frames, spatial features and output | Shipped with agreed additions |
| --- | ---: | ---: | ---: | ---: |
| Package-Seg development | 168 / 35 / 6 | 179 / 32 / 5 | 170 / 32 / 6 | 181 / 38 / 7 |
| Package-Seg test | 338 / 85 / 27 | 348 / 80 / 31 | 349 / 93 / 30 | 358 / 90 / 29 |
| Parcel2D Real | 21 / 17 / 0 | 18 / 15 / 0 | 19 / 15 / 1 | 21 / 17 / 0 |
| Sorting groups | 2 / 0 / 0 | 2 / 0 / 0 | 1 / 0 / 0 | 2 / 0 / 0 |
| Negative controls | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

Frame-local reference assignment on Package-Seg test reveals regressions hidden by the net counts. The output-only refit gained 30 references and lost 20 previously matched references. The spatial-feature refit gained 54 and lost 43. The agreed additions preserved all 338 original matches but introduced five unmatched masks. Before suppression the spatial-feature refit supplied aligned boxes for 346 of the 1,457 references under 32 pixels versus 302 for the shipped model. It still missed 1,111 small references at the proposal stage. Neither refit nor their combination is enabled in the distributed plugin.

### Early sorting sequence with gripper occlusions

The early sample uses source frames 180 and 390 from each of file-004 and file-005 (6 and 13 seconds). Visible carton polygons were traced before scoring these frames, then overlaid on the source pixels for a visual check. The four frames contain 9, 7, 5 and 4 visible carton instances respectively. Counts include repeat appearances across frames. Grippers are excluded from the approximate polygons. The timestamps are disjoint from the other polygon samples, but the recordings and camera views are shared.

```sh
python3 tests/belts/sorting-split.py "$RECORDINGS" "$D" --early
build/parcel_rasters < "$D/test.rgb" > native.jsonl
node tests/native/score_parcels.cjs "$D" native.jsonl --pairs
node tests/belts/mask-audit.cjs "$D" - single.json --early --single
node tests/belts/mask-audit.cjs "$D" - multi.json --early --multi-size
```

| Path | Matched / 25 | Missed | Unmatched masks | Both members of a touching pair / 21 |
| --- | ---: | ---: | ---: | ---: |
| Native C++ | 1 | 24 | 1 | 0 |
| Studio single pass | 2 | 23 | 0 | 0 |
| Studio multi-size | 13 | 12 | 1 | 3 |

At IoU 0.50, the first recording yielded 4 of 9 and 1 of 7 matched masks in the multi-size path. On the second recording it yielded 5 of 5 and 3 of 4. In the native trace, 17 missed instances lacked an aligned dense candidate before suppression, five had a candidate on a rejected frame, and two lost aligned candidates during final selection. The four-frame sample is a regression case for cluttered printed cartons; it cannot establish general video accuracy.

### Whole-frame scale agreement

Build the isolated offline executables with `python3 tests/native/build_scale_replays.py "$NEW_DIR"` on a C++17 host. Each takes the same 304-square RGB stream as parcel_rasters. Dense variants resize internally to 160, 112 or 192 pixels and retain the original filters. Sorting variants use the printed-carton weights from sortingLayers at 224 and 256 pixels, replace the frame texture gate with per-candidate evidence, and require at least 90 foreground-core logits above 2, over 10% blue ink pixels and over 40% white pixels in the box. These tests use no per-camera configuration or annotations during inference.

Run corroborate_parcels.py as above with the original 224 output first. For dense agreement pass the 160 output as additions and 112 as witness; for the third scale use the combined result as additions with 192 as witness. For printed-carton agreement use sorting-224 and sorting-256. Cells show matched / unmatched masks / fully matched touching pairs.

| Dataset | Original 224 | Dense 160+112 additions | With third scale 192 | Printed 224+256 additions |
| --- | ---: | ---: | ---: | ---: |
| Early sorting sample | 1 / 1 / 0 | 1 / 1 / 0 | 1 / 1 / 0 | 6 / 1 / 0 |
| Sorting groups | 2 / 0 / 0 | 2 / 0 / 0 | 2 / 0 / 0 | 7 / 0 / 0 |
| Package-Seg development | 168 / 35 / 6 | 171 / 35 / 6 | 169 / 35 / 6 | 168 / 35 / 6 |
| Package-Seg test | 338 / 85 / 27 | 358 / 86 / 29 | 351 / 86 / 29 | 338 / 87 / 27 |
| Parcel2D Real | 21 / 17 / 0 | 24 / 17 / 0 | 21 / 17 / 0 | 21 / 17 / 0 |
| Empty controls | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 1 / 0 |

All 338 previously matched Package-Seg test references remained matched after the two-scale dense additions. The extra 192 pass discarded seven correct test additions without reducing the unmatched count. The printed model contributed five additional matches in each sorting sample, but added two unmatched masks on Package-Seg and one false detection on a parcel-free control. Both paths remain offline.

### Checking native additions with the Studio crop classifiers

Use the whole-frame scale binaries above. For each disjoint supplementary instance, derive a bounding box from its owned pixels and run the existing Studio crop classifier. The printed classifier checks the original crop and three reflections; each score must reach 3 and their sum must reach 20. The generic dense path uses consistentCartonPatch on the scale-agreed 160/112 masks. Both keep every original mask. The verifier is an offline benchmark. The runtime package does not call Node.

```sh
node tests/native/confirmed_frame_masks.cjs native.jsonl sorting-224.jsonl "$D" --native-candidates --printed > printed.jsonl
node tests/native/confirmed_frame_masks.cjs native.jsonl dense-combined.jsonl "$D" --native-candidates > dense-checked.jsonl
node tests/belts/full-frame-mask-score.cjs "$D" printed.jsonl printed-score.json --pairs
```

Generate each native stream from the same ordered test.rgb. The native JSONL format contains no source names. The verifier checks frame counts and raster length. Counts below are matches / unmatched predictions / complete touching pairs.

| Sample | Baseline | Printed 224 + printed crop | Dense 160/112 + generic crop |
| --- | ---: | ---: | ---: |
| Early sorting | 1 / 1 / 0 | 7 / 1 / 0 | 1 / 1 / 0 |
| Sorting groups | 2 / 0 / 0 | 6 / 0 / 0 | 2 / 0 / 0 |
| Sorting outlines | 2 / 0 / 0 | 15 / 0 / 0 | 2 / 0 / 0 |
| Sorting replay | 3 / 0 / 0 | 9 / 0 / 0 | 3 / 0 / 0 |
| Package-Seg development | 168 / 35 / 6 | 168 / 35 / 6 | 169 / 35 / 6 |
| Package-Seg test | 338 / 85 / 27 | 338 / 85 / 27 | 348 / 85 / 28 |
| Parcel2D Real | 21 / 17 / 0 | 21 / 17 / 0 | 22 / 17 / 0 |
| Negative control frames | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

Across 34 sampled frames from the two printed-carton recordings, 37 of 148 labelled instances matched after printed crop verification versus 8 previously. There was one unmatched mask in each result, inherited from the baseline. Requiring a 256-scale witness before printed crop verification reduced those 37 matches to 32. The generic crop check retained all 338 prior Package-Seg test reference matches while recovering 10 others. Neither experiment demonstrates adequate recall in dense groups.

### Printed-carton check in the native plugin

The optional printedCartons mode executes the same 224-pixel sorting proposal pass and four-view printed crop check in C++. The normal three-argument function and the default parcels.segment request still use the baseline detector. No JavaScript inference is needed. Use `--printed-cartons` with parcel_rasters or export_parcel_video.py to replay the optional mode. The comparison above now applies directly to the plugin: every ordered instance mask agreed with the offline printed-crop verifier on all eight samples (941 frames). Default JSONL outputs were byte-identical to their pre-change baselines on the same frames.

To exercise the C++ and Lua bridge on a printed-positive fixture, set VISION_PRINTED_RGB_BASE64 to a file containing standard base64 of the first frame from the early sorting sample (file-004, frame 180). The integration test checks an empty default result, four optional proposals with owned pixels, matching C++ and Lua proposal and run counts, and rejection of a numeric printedCartons flag. On this frame three of the four current masks match distinct annotated cartons at IoU 0.50; the fourth scores 0.31. Six of nine annotated cartons are missed. RGB and RGBA with variable alpha produced identical optional boxes and owners on the four early frames.

On the 300-frame file-004 excerpt, complete four-worker export took 1.668 s with printed cartons and 0.958 s at baseline (median of three runs per mode, arm64 Clang -O3). The Studio reader returned all 368 optional masks at the correct timestamps against a separate serial replay. This checks export fidelity; the clip has sparse manual labels.

### Shared output masks on adjacent parcels

Replay the default native segmenter on each ordered Package-Seg RGB stream and run
`node tests/native/score_parcels.cjs DATASET native.jsonl --merges`.
For a touching pair missing at least one separate match, a shared output mask must
cover at least half the exclusive raster pixels of each reference parcel, and at
least half the prediction must lie inside their union. Both references need
nonempty exclusive regions. A single mask may contribute to several pairs.
This geometry check can miss partial merges and does not establish their cause.

| Package-Seg split | Frames | Only one matched, with shared mask / pairs | Neither matched, with shared mask / pairs |
| --- | ---: | ---: | ---: |
| Development | 147 | 0 / 30 | 0 / 360 |
| Test | 292 | 11 / 130 | 5 / 882 |

A postprocessor that only splits these shared output masks could address at
most 16 of the 1,012 unsuccessful test pairs under this definition. The 996
remaining pairs require examination of absent or poorly localized instances.

### Split a native instance using a second parcel model

Replay the native baseline and the detail256 segmentation output from the same
304-square source frames (640-pixel model input). Both JSONL files contain
ordered image names and disjoint, row-bounded runs. Run:

```sh
node tests/native/split_parcel_replay.cjs baseline.jsonl detail256.jsonl > split.jsonl
node tests/belts/full-frame-mask-score.cjs "$D" split.jsonl score.json --pairs
```

Replace a native mask only when exactly two candidate masks qualify. Each
candidate must intersect that parent alone and have at least half its pixels
inside it. Together the candidates must cover at least 60% of the parent.
The experiment uses predictions alone. It never consults reference positions.

On 292 Package-Seg test frames the rule split 12 masks. Fully matched touching
pairs increased from 27 to 28 out of 1,039. One previously missed reference
was recovered and one previously matched reference was lost. Unmatched
predictions increased from 85 to 97. On 147 development frames two splits
increased unmatched predictions from 35 to 37 with no change in matched
references or complete pairs. All counts held on the 294 Parcel2D frames,
six sorting frames and 174 parcel-free controls. The split rule remains an
offline experiment because it failed the false-positive and retention checks.

### Confirm supplementary model masks on enlarged native crops

Start with the same ordered detail256 predictions as in the split experiment.
Compare each candidate against the native two-crop-size replay described above.
Keep it if it occupies no original mask pixels and has mask IoU of at least
0.65 with one individual witness. The optional final step checks the candidate's
RGB crop and mask stability at three sizes. Inference uses no annotations.

```sh
node tests/native/confirmed_model_masks.cjs baseline.jsonl detail256.jsonl confirmed.jsonl > agreed.jsonl
node tests/native/confirmed_frame_masks.cjs native.jsonl agreed.jsonl "$D" --stable > stable.jsonl
node tests/belts/full-frame-mask-score.cjs "$D" stable.jsonl summary.json --pairs
```

| Set | Baseline matches / false positives | Model agreement | Agreement plus crop stability |
| --- | ---: | ---: | ---: |
| Package-Seg test | 338 / 85 | 374 / 95 | 345 / 85 |
| Package-Seg development | 168 / 35 | 175 / 41 | 170 / 35 |
| Parcel2D | 21 / 17 | 25 / 17 | 21 / 17 |
| Sorting groups | 2 / 0 | 2 / 0 | 2 / 0 |
| Parcel-free controls | 0 / 0 | 0 / 0 | 0 / 0 |

All baseline masks were retained pixel-for-pixel and all previously matched
reference indices remained matched on both Package-Seg splits. Crop stability
recovered seven additional test appearances and two development appearances
with no additional unmatched predictions in these replays. Complete test pairs
were 27, 28 and 27 respectively, and development stayed at six. End-to-end
inference speed and transfer to new conveyor recordings remain unverified.

### Timed experimental video export

Use a short local clip, the native parcel_rasters executable and trusted single-class
detail256 segmentation weights. The replay needs FFmpeg, Node.js and the Python
environment for parcel_instance_masks.py. It uses temporary disk space for
304-square RGB frames and intermediate masks and loads the short review into memory.

```sh
python tests/native/benchmark_confirmed_video.py clip.mp4 build/parcel_rasters best.pt clip.mp4.parcels.json
```

On the 90-frame, three-second sorting excerpt (video SHA-256
9862b05d4f654ef670267e2e12983df4b88ad70867f2f8ec3d3c560ec066ed44),
the full CPU experiment took 16.28 s (5.53 frames/s), including decoding,
native crop passes, CPU model startup and inference, verification and review export.
The detail256 checkpoint SHA-256 was
1b754468b2b5ed53b43c3b366cabf197700a7dc4e6c54a0e347eaf11cd956d8d.
The single-worker native exporter alone took 1.95 s wall time. This is one
local run of each path. The experiment produced zero additions on this excerpt.
Both review files were byte-identical. The packaged 0.7.39 panel in Chrome
loaded the video and the experimental sidecar, displayed three objects on the
first frame and changed the rendered overlay when masks were toggled.

The video benchmark now feeds the full frame and eight crops to the native
executable together, with four workers, and reuses the full-frame result for
the baseline. It computes only the two-size witness needed for this export.
On the same 90-frame excerpt the timed path took 8.89 s (10.13 frames/s),
compared with 16.28 s for the earlier run. The exported review matched the
previous file byte-for-byte. A separate replay of all 292 Package-Seg test
frames compared the ordered boxes and every owner run for the native baseline
and crop witnesses against the single-worker reference. All matched,
including the 118 supplementary crop masks before model verification.

### Counting actual conveyor crossings in Studio reviews

Export the original 16.157-second SLAM conveyor video with export_parcel_video.py.
Run `node tests/native/slam_review_count.cjs clip.webm.parcels.json` on each
sidecar. This uses the Studio reader, parcel numbering and vertical midpoint line.
The original clip hash is required. Only the first ten seconds have reference
windows. Each window can receive one event, and each event can match once.
The test repeats playback with a callback every fifth frame and checks that
catch-up visits every frame and produces the same event times.

On the first 299 presentation frames the default native export counted one event
at 7.978 seconds, 78 ms after the sixth reference window ended. It matched
zero of seven windows. Four windows had no boxes anywhere in any frame.
Of the 145 frames inside all seven windows, only one had a box covering the
line. The optional printed-carton export was byte-identical over all 482 frames.
The Studio live belt detector, audited separately at 25 fps using
`node tests/belts/slam-crossings.cjs clip.webm`, counted seven events.
Six matched their reference windows and the seventh occurred at 8.04 seconds,
140 ms after the sixth window ended. These timings do not establish whether
an out-of-window event corresponds to a late detection or another object.

The experimental two-model export processed the full 482 frames in 63.27 s
(7.62 frames/s), adding one mask across the video. Its ten-second crossing
events and per-window coverage matched the default native export exactly.

### Localizing the crossing cartons

Run `python3 tests/native/slam_localization.py clip.webm parcel_proposal_trace parcel_rasters`.
The seven approximate visible boxes were marked on the source pixels, using
one fixed 25-fps frame in each annotated interval (18, 49, 80, 125, 156,
190 and 221). They are scoring references only. The diagnostic sends identical
RGB frames to the native proposal trace and the default segmenter.

All seven frames passed the texture gate. On six frames, no dense proposal
even intersected the marked carton. On frame 190 the strongest proposal had
box IoU 0.694 and survived overlap suppression, then failed the mask-core
selection step. No final output box overlapped a marked carton.
Repeating with `--letterbox` retains the 16:9 aspect ratio with black padding.
Only frames 80 and 190 had intersecting raw proposals (best IoU 0.364 and
0.045 respectively), and no final box intersected the target in that run
either. These sparse boxes diagnose this conveyor viewpoint and do not
measure accuracy on the rest of the recording.

### Whole-frame motion as an alternative conveyor proposal source

Run `python tests/native/conveyor_motion_audit.py SOURCE --verify` with OpenCV,
FFmpeg and Node.js. Repeat on the original SLAM clip and the empty
[stepping conveyor](https://commons.wikimedia.org/wiki/File:Convoyeur-pas-de-pelerin.ogv).
The fixed-camera experiment initializes MOG2 on the first frame and keeps
connected foreground regions across the entire image. It uses the same
parameters for both cameras. The seven source boxes supply scoring targets only.

On 250 SLAM frames, motion produced 6,214 proposals. On the seven fixed
crossing frames, one of the marked cartons reached box IoU 0.50 (0.712 on
frame 80). Applying the trained carton crop verifier to the 183 candidates
on those seven frames retained one candidate, which missed the marked carton.
On the empty conveyor 150 of the 192 post-initialization frames had motion
proposals (806 total). The classifier rejected all 31 proposals on seven
evenly spaced control frames. FFmpeg reported a demux warning on the original
OGV and returned the expected 193 frames at 25 fps. This experiment provides
no basis for promoting frame-wide motion to the shipping parcel detector.

### Source resolution and carton localization

Run `python tests/native/conveyor_resolution.py VIDEO DETAIL256_BEST_PT` on
the pinned SLAM and empty-conveyor videos above. The same seven frames per
video and the same weights and confidence cutoff (0.25) are used throughout.
The marked box covers one crossing carton per SLAM frame. Other boxes on that
recording are unscored. All detections on the empty conveyor are false positives.

| Decoded input | Model image size | Marked cartons at box IoU ≥ 0.50 / 7 | All predicted boxes on SLAM | False boxes on empty conveyor |
| --- | ---: | ---: | ---: | ---: |
| 304 square | 640 | 2 | 24 | 1 |
| Width 304, aspect preserved | 640 | 0 | 1 | 0 |
| 640 square | 640 | 2 | 14 | 2 |
| Original aspect and resolution | 640 | 0 | 0 | 0 |
| Original aspect and resolution | 1280 | 0 | 10 | 3 |

The square 304 input recovered frames 190 and 221, while square 640 recovered
49 and 156. The combined four distinct hits indicate scale sensitivity, but
pooling these observations alone does not demonstrate accurate counting.
The larger original-aspect input supplied no aligned box on this small sample.

### Continuous two-scale parcel count

Run `python tests/native/conveyor_scale_count.py VIDEO DETAIL256_BEST_PT` on
the same two pinned clips. Decode square 304 and 640 source frames at 25 fps,
run the same weights at image size 640 and confidence 0.25, and map boxes
to Studio's 304-square coordinates. The combined replay retains each
304-input box and appends 640-input boxes with IoU below 0.50 to every
304-input box. Each sequence uses a fresh Studio parcel counter.

| Input | SLAM events in 10 s | Matched / 7 | Outside reference windows | Empty conveyor false boxes / frames with boxes |
| --- | --- | ---: | --- | ---: |
| 304 | 8.04, 9.08 s | 1 | 8.04 s | 31 / 31 |
| 640 | 9.16 s | 1 | none | 20 / 14 |
| Combined | 2.28, 8.04, 9.08 s | 1 | 2.28, 8.04 s | 48 / 42 |

All three runs had zero counted events on the 193-frame empty control despite
false detections. FFmpeg reported a demux warning and returned the expected
frame count. On the 250 SLAM frames the combined rule recovered no additional
in-window events. Its two out-of-window events occurred 30 and 140 ms after
their nearest windows. Only one crossing carton per time window is annotated,
so this audit cannot assign object identity to those events or measure
precision for every predicted box on the populated recording.

### Which cartons triggered the reported crossings?

A post-run visual audit of the event frames resolves the two out-of-window
events above. On the original 25 fps frames, mark the visible extent of the
crossing carton before comparing the emitted track rectangle. The four
approximate boxes are stored in score_scale_count.cjs. Run the same
conveyor_scale_count.py command to see event frame, local track ID and box IoU.
Consecutive source frames 50–57, 194–201 and 222–229 show each of the three
cartons traveling across the midpoint from right to left.

| Combined event | Original frame | Visible carton | Event box IoU | Fixed time window |
| --- | ---: | --- | ---: | --- |
| 2.28 s | 57 | Blue parcel | 0.818 | 30 ms after window 2 |
| 8.04 s | 201 | Brown carton | 0.927 | 140 ms after window 6 |
| 9.08 s | 227 | Smaller brown carton | 0.881 | Inside window 7 |

The combined counter fired on three distinct physical parcels among seven.
Four passages produced no event. All three triggers are accounted for.
The 304-only run counted two distinct parcels and the 640-only run counted
one. The previously published strict temporal scores still apply; the 30 and
140 ms offsets are relative to the annotated window ends rather than measured
latencies from exact physical crossing times. This additional check concerns
the observed events on one recording, with targets annotated after the run.

### Timing of observed parcel-centre crossings

The Studio conveyor counter accepts `parcelNumbers({crossingTimes:true})`.
For a confirmed parcel its returned box includes `confirmedAtMs` and
`crossedBetweenMs`. The latter contains adjacent video timestamps bracketing
the detected box centre reaching or passing the line. A return to the
starting side invalidates a tentative interval. A missed observation can
leave the interval null. Both times refer to detector geometry on the
recording; camera exposure and physical latency are unmeasured.

On the 25 fps SLAM live belt replay six of seven confirmed events had a
40 ms observed interval. The event at 8.04 s had a centre crossing bracket
of 7.92–7.96 s. The event at 3.44 s had no continuous bracket. In the
two-scale model replay all three combined events lacked such a bracket.

### RGB refinement around an existing mask

Run the following on the paired native output and the exact RGB replay used to produce it.
The experiment uses OpenCV GrabCut with two iterations and a three-pixel band
on either side of the predicted boundary. The eroded core is fixed foreground.
Pixels belonging to another original mask are excluded. The process can
change a mask's shape, but cannot propose a missing parcel.

```sh
python tests/native/refine_parcel_edges.py "$D/test.rgb" parcel-instances.jsonl edges.jsonl
node tests/native/score_parcels.cjs "$D" edges.jsonl --pairs
```

| Replay | Reference parcels | Original matches / unmatched | Refined matches / unmatched |
| --- | ---: | ---: | ---: |
| Package-Seg development | 1,538 | 168 / 35 | 168 / 35 |
| Package-Seg test | 2,389 | 338 / 85 | 329 / 94 |
| Parcel2D | 408 | 21 / 17 | 19 / 19 |
| Sorting groups (six frames) | 22 | 2 / 0 | 2 / 0 |
| Empty controls (174 frames) | 0 | 0 / 0 | 0 / 0 |

All 423 original Package-Seg test proposals retained a nonempty mask.
Both touching neighbors matched in 27 of 1,039 pairs with either method.
Even perfect mask boundaries for these 423 proposals could cover at most
17.7% of the 2,389 reference instances under one-to-one assignment.
Improving recall beyond that bound requires more distinct parcel proposals.
The runtime keeps its original masks.

### Additional confirmation from a second learned parcel checkpoint

The fourth optional input to `confirmed_model_masks.cjs` is a scored proposal
replay from dense169. Generate it with the
[mirror proposal exporter](https://github.com/chromealex/AIVERSE-Vision-SDK/blob/47a998d8fb038c1bb2e999961d1c4f3c4e6dcc7d/tests/belts/mirror-proposals.py)
using its default full-frame settings. Each row has an image name and an
`extra` array of proposals with a confidence score and pixel runs.
The exporter requires agreement between the original and reflected views.
The additional check requires confidence of at least 0.75 and mask IoU of
at least 0.65 with the specific detail256 proposal already supported by
native crops. The first three arguments match the crop confirmation replay above.

```sh
node tests/native/confirmed_model_masks.cjs baseline.jsonl detail256.jsonl confirmed.jsonl dense169-mirror.jsonl > extra-confirmed.jsonl
node tests/belts/full-frame-mask-score.cjs "$D" extra-confirmed.jsonl summary.json --pairs
```

| Dataset | Original matches / unmatched | With supplementary masks | Complete touching pairs before / after |
| --- | ---: | ---: | ---: |
| Package-Seg development | 168 / 35 | 168 / 35 | 6 / 6 |
| Package-Seg test | 338 / 85 | 340 / 86 | 27 / 27 |
| Parcel2D | 21 / 17 | 21 / 17 | 0 / 0 |
| Sorting groups | 2 / 0 | 2 / 0 | 0 / 0 |
| Empty controls | 0 / 0 | 0 / 0 | 0 / 0 |

All three additions occurred on the Package-Seg test set. Requiring all
three sources of evidence recovered fewer true instances than the existing
crop-stability experiment and still introduced one unmatched prediction.

### Where adjacent parcel detections are lost

Compare physical reference instances and touching pairs before and after the
crop confirmation step. All rows use detail256 at model size 640 with a
304-square source. The raw row evaluates detail256 alone. Disjoint additions
retain all native instances and add every candidate with no native pixels.
Confirmed additions also require a matching native crop mask. A complete
pair requires two distinct predictions matched to the two annotations in
the same frame at mask IoU ≥ 0.50.

| Stage | Development: matched / unmatched / complete pairs | Test: matched / unmatched / complete pairs |
| --- | ---: | ---: |
| Native | 168 / 35 / 6 | 338 / 85 / 27 |
| Raw detail256 | 421 / 291 / 34 | 877 / 686 / 189 |
| Disjoint additions | 432 / 295 / 31 | 864 / 666 / 155 |
| Confirmed additions | 175 / 41 / 6 | 374 / 95 / 28 |

Relative to the native output, disjoint additions recovered 128 complete
test pairs and kept all 27 original pairs. Crop confirmation retained just
one of those 128 gains. It also removed 571 unmatched predictions. The
disjoint rule alone introduced 508 predictions on 174 parcel-free frames.
On Parcel2D it added 224 matches and 46 unmatched predictions. On six sorting
frames it added seven matches and 22 unmatched predictions.

Use the same evaluation for a 640-square source by supplying the corresponding
detail256 replay. Disjoint additions then yielded 116 complete test pairs
with 428 unmatched predictions and 21 development pairs with 232 unmatched.
Neither source resolution meets the release requirements.

```sh
node tests/native/parcel_pair_coverage.cjs "$D" baseline.jsonl detail256.jsonl agreed.jsonl
node tests/native/parcel_pair_coverage.cjs --disjoint "$D" baseline.jsonl detail256.jsonl
```

### Learned shape and appearance filter for detail256 additions

Use the 678 source-distinct Package-Seg training images from
`prepare_tile_training.py`. Generate source-304, model-640 proposals with
the detail256 checkpoint named above. Fit the filter on nonempty predictions
from the training split only. Positives match an annotation at mask IoU ≥ 0.50.
The training set supplied 2,111 positive and 700 negative proposals. Five
empty proposals had no appearance features and were omitted.

```sh
python tests/belts/parcel_instance_masks.py "$WEIGHTS" "$TRAIN" train.jsonl --image-size 640
node tests/belts/full-frame-mask-score.cjs "$TRAIN" train.jsonl train-score.json
python tests/native/parcel_shape_verifier.py "$TRAIN" train.jsonl head.pt fit train-score.json
python tests/native/parcel_shape_verifier.py "$D" detail256.jsonl head.pt apply baseline.jsonl filtered.jsonl
node tests/native/parcel_pair_coverage.cjs "$D" baseline.jsonl filtered.jsonl
```

The filter scores geometry, interior RGB statistics and contrast with a
two-pixel outer ring. One fixed 0.90 score threshold applies to disjoint
supplementary masks on all five replays. Original native masks are retained.
The table reports matched instances / unmatched predictions / complete pairs.

| Dataset | Native | Filtered additions and native |
| --- | ---: | ---: |
| Package-Seg development | 168 / 35 / 6 | 313 / 66 / 17 |
| Package-Seg test | 338 / 85 / 27 | 542 / 163 / 59 |
| Parcel2D | 21 / 17 / 0 | 215 / 48 / 0 |
| Sorting groups | 2 / 0 / 0 | 7 / 14 / 0 |
| Empty controls | 0 / 0 / 0 | 0 / 81 / 0 |

All baseline reference matches were retained in these replays. The shape
filter recovered 32 additional complete test pairs, while adding 78 unmatched
test predictions and 81 false masks on empty controls. These regressions
prevent enabling it in the runtime. These are replay measurements on known
evaluation sources, not validation on newly collected conveyor footage.

### Training the shape verifier on parcel-free recordings

Add `--negatives "$EMPTY_DATASET" "$EMPTY_PROPOSALS"` to the shape verifier's
fit command. It validates empty annotations and aligned source names. For a
held-out recording add `--exclude-source FILENAME`, fit a fresh head, run
apply, and score only the rows from that recording. The detector weights,
training images, feature set, seed and 0.90 decision threshold remain fixed.

| Held-out recording | Frames | False masks, original verifier | False masks, other three recordings used for training |
| --- | ---: | ---: | ---: |
| Heathrow.ogv | 57 | 39 | 24 |
| Krispy_Kreme.ogv | 93 | 37 | 21 |
| Conveyor.webm | 8 | 0 | 0 |
| Ramgoolam.webm | 16 | 5 | 5 |

Across four separate fits, 50 false masks remained on 45 of 174 held-out
frames, compared with 81 masks on 65 frames without negative mining. These
are known evaluation recordings. Each fit excludes every frame of the
recording on which its false masks are reported.

A separate head trained on all four recordings added 508 negative proposals
to the original 2,811 nonempty training examples. This head was subsequently
tested on the following sources (matched / unmatched / complete touching pairs).

| Replay | Native | Original shape verifier | With extra negative training |
| --- | ---: | ---: | ---: |
| Package-Seg development | 168 / 35 / 6 | 313 / 66 / 17 | 246 / 46 / 11 |
| Package-Seg test | 338 / 85 / 27 | 542 / 163 / 59 | 452 / 122 / 40 |
| Parcel2D | 21 / 17 / 0 | 215 / 48 / 0 | 72 / 35 / 0 |
| Sorting groups | 2 / 0 / 0 | 7 / 14 / 0 | 3 / 9 / 0 |
| Baggage handling equipment (22 frames) | 0 / 22 / 0 | 0 / 24 / 0 | 0 / 22 / 0 |
| Wrist camera (four frames, five cartons) | 0 / 0 / 0 | 0 / 4 / 0 | 0 / 0 / 0 |

Neither transfer recording contributed to training this head. Native matches
were preserved on all six replays. The verifier only appends masks: all 22
false native predictions on the baggage recording survived. A release-safe
solution must address the native detector's errors as well as additions.

### Checking native masks before accepting them

Use the hard-negative shape verifier with the native replay as input:
`python tests/native/parcel_shape_verifier.py "$D" baseline.jsonl head.pt filter-native kept.jsonl --threshold .1`.
Repeat with .5 and compare both outputs against baseline using parcel_pair_coverage.cjs.
This isolated evaluation does not add supplementary masks. At .1 the head retained
all 338 Package-Seg test matches and all 85 unmatched predictions. At .5 it kept
322 matches and 66 unmatched. The thresholds retained 20 and 12 of 21 Parcel2D
matches respectively. Neither removed any of the 22 baggage equipment errors.
These results do not support applying this veto in the native runtime.

### Transfer after training the verifier on native proposals

Repeat the previous fit with native mask runs and their one-to-one scores
from the same 678 training images. The 972 training proposals comprised 909
matches and 63 unmatched masks. Add the same 508 negative proposals from the
four parcel-free recordings. Run filter-native at both previous thresholds
using this new head. The equipment recording is excluded from fitting.

| Dataset | Native matches / unmatched | Threshold 0.1 | Threshold 0.5 |
| --- | ---: | ---: | ---: |
| Package-Seg development | 168 / 35 | 165 / 31 | 138 / 24 |
| Package-Seg test | 338 / 85 | 338 / 84 | 312 / 64 |
| Parcel2D | 21 / 17 | 9 / 16 | 4 / 14 |
| Sorting groups | 2 / 0 | 2 / 0 | 0 / 0 |
| Baggage handling equipment | 0 / 22 | 0 / 22 | 0 / 22 |
| Wrist camera | 0 / 0 | 0 / 0 | 0 / 0 |

A visual check of equipment samples at 0.5, 10.5 and 21.5 seconds shows the
native box around the same fixed machine component. Across the 22 source
frames, 20 of the 22 predictions have left edge x=148 on the 304-square
raster, widths 13–15 px and top edges y=161–168. Two other boxes occur
elsewhere. This recording tests repeated errors in a single scene, rather
than 22 independent equipment types. Training on native proposals still
failed to suppress these errors and discarded 12 of 21 real Parcel2D
matches even at the lower threshold. The filter remains experimental.

### Fixed-camera background veto on equipment and real cartons

Run `python tests/native/parcel_background_replay.py "$D" baseline.jsonl kept.jsonl`
on ordered samples. The offline experiment compares each pixel with the
median of the previous five RGB samples from that recording. It retains a mask
when at least 20% of its pixels differ by 16 or more on any RGB channel.
The first five samples pass through. The filter has no annotated regions or
camera-specific thresholds.

On 22 one-second samples of the baggage handling equipment, 6 of 22 native
false masks remained (5 during warmup). On the four other parcel-free clips
at the same cadence, all 81 false masks from the original shape-verifier
replay remained. The underlying proposal generators differ across these
two sets, so the reductions should be reported separately.

For the annotated 30 Hz sorting videos, supply
`--sorting-video-root "$VIDEO_DIR"` to decode the actual five frames before
each annotation. The decoded current RGB must equal the benchmark raster
byte-for-byte. Compare both outputs with parcel_pair_coverage.cjs. On the
six group samples both native matches were suppressed. On 16 additional
outline samples from the same two recordings both native matches were
also suppressed. Using sparse annotation samples as the history instead
retained all four; that result misrepresents full-rate processing.
The background veto remains offline because it suppresses real cartons
whose appearance persists across consecutive frames.

### Comparing background history over one frame and one second

Use the same sorting replay command with `--stride 30` to sample frames
30, 60, 90, 120 and 150 frames before the annotated instant. The default
stride of one uses the immediately preceding five frames. Both use identical
native or detail256 proposals; the source frame at the annotated instant
must exactly match the benchmark raster in both runs. The clips are 30 Hz.
The table reports matched / unmatched masks. The two sets comprise six and
16 distinct annotated instants from the same two recordings.

| Set / proposal generator | Unfiltered | One frame apart | One second apart |
| --- | ---: | ---: | ---: |
| sorting / native | 2 / 0 | 0 / 0 | 1 / 0 |
| sorting / model | 7 / 22 | 1 / 11 | 3 / 19 |
| outlines / native | 2 / 0 | 0 / 0 | 1 / 0 |
| outlines / model | 26 / 42 | 3 / 16 | 11 / 37 |

On the four parcel-free control recordings sampled once per second, the
same five-sample background retained 507 of the 508 raw detail256 false
masks. On the equipment recording sampled at the same cadence it retained
12 of 42. A longer history interval helps some slow cartons but does not
satisfy the retention or false-positive gates.

### Convex completion of visible carton masks

Run `python tests/native/convex_carton_replay.py baseline.jsonl convex.jsonl`
on named native replays, then run `node tests/native/parcel_pair_coverage.cjs
DATASET baseline.jsonl convex.jsonl`. Each instance keeps every original
pixel. An unowned pixel is added only when exactly one convex hull covers it.
The experiment uses no annotations or camera calibration during refinement.

| Set | Frames | Baseline matches | Refined matches | Newly matched / lost labels | Complete touching pairs before → after |
| --- | ---: | ---: | ---: | ---: | ---: |
| Package-Seg development | 147 | 168 | 169 | 1 / 0 | 6 → 6 of 396 |
| Package-Seg test | 292 | 338 | 339 | 3 / 2 | 27 → 28 of 1039 |
| Parcel2D | 294 | 21 | 23 | 2 / 0 | 0 → 0 of 19 |
| Sorting groups | 6 | 2 | 2 | 0 / 0 | 0 → 0 of 5 |

Two previously matched Package-Seg test parcels fell below the matching
criterion. The proposal count stays constant, so a missing second instance
cannot be recovered by this operation alone. The native runtime retains its
original contours.

### Recovering a separate instance beside a confirmed carton

Run `node tests/native/adjacent_carton_replay.cjs baseline.jsonl detail304.jsonl
[detail640.jsonl] > adjacent.jsonl`, then compare with parcel_pair_coverage.cjs.
Here detail304 and detail640 are detail256 model replays at the same model input
size (640) from 304- and 640-pixel source rasters. The native mask and one model
instance must agree at mask IoU ≥ 0.65. A second model instance may be added
when disjoint from all native instances and within two raster pixels of that
confirmed carton in both axes. With the optional third input, the added mask
also needs IoU ≥ 0.65 with an instance in the other resolution.

| Sample | Variant | Matched / unmatched | Fully matched touching pairs |
| --- | --- | ---: | ---: |
| Package-Seg development | Native | 168 / 35 | 6 / 396 |
| | Adjacent | 175 / 38 | 11 / 396 |
| | Adjacent, two resolutions | 173 / 36 | 10 / 396 |
| Package-Seg test | Native | 338 / 85 | 27 / 1039 |
| | Adjacent | 373 / 107 | 48 / 1039 |
| | Adjacent, two resolutions | 361 / 95 | 40 / 1039 |

The single-resolution run added zero instances on 294 Parcel2D frames, six
sorting-group frames and 174 parcel-free frames. Both Package-Seg variants
retained every previously matched reference. Requiring agreement at two
resolutions still introduced ten unmatched predictions on Package-Seg test.
This replay experiment has no runtime integration.

To audit the extra unmatched masks from the two-resolution variant, run
`node tests/native/adjacent_carton_errors.cjs DATASET baseline.jsonl adjacent.jsonl`.
The report checks that the original masks are present in order, applies the
same one-to-one matcher, and reports each unmatched addition's overlap with
the union of reference parcels and its best individual mask IoU.

Of the 33 test additions, 23 matched. Among the ten remaining:

- Five had no pixels in any published parcel polygon. Inspection of their
  source crops shows carton-like objects in several of these areas. The
  benchmark counts all five as unmatched. Their background/parcel status
  requires independent adjudication.
- Two mostly fell inside parcel annotations (85% and 93% of their own area)
  but covered only 14% and 12% of the respective best reference. One of
  those references already matched a native mask.
- Three overlapped their best reference at IoUs of 0.37, 0.43 and 0.49.
  None of these references already matched a native instance.

On development, the single unmatched addition had best IoU 0.49. Neither
split lost a previously successful native prediction in the combined matcher.

### Refining the contour between two resolution estimates

Use the confirmed two-resolution adjacent-carton replay above as the third
input to the following offline command:

```sh
python tests/native/adjacent_carton_contours.py "$D/test.rgb" baseline.jsonl adjacent.jsonl detail640.jsonl refined.jsonl
node tests/native/parcel_pair_coverage.cjs "$D" adjacent.jsonl refined.jsonl
```

For supplementary instances, the shared interior is fixed foreground and
pixels outside both estimates are fixed background. Two GrabCut iterations
on the source RGB crop decide the disputed pixels. Other instances keep
exclusive ownership of their original pixels. Neither image labels nor
reference locations enter the refinement.

| Split | New masks | Mean assigned IoU on new masks before → after | Improved / worse / unchanged | All matched / unmatched after |
| --- | ---: | ---: | ---: | ---: |
| Development | 6 | 0.779 → 0.805 | 6 / 0 / 0 | 174 / 35 |
| Test | 33 | 0.549 → 0.561 | 19 / 8 / 6 | 361 / 95 |

Assigned IoUs include zeros from the existing one-to-one matcher. One
additional development annotation crossed the 0.50 threshold; no previously
matched reference was lost. Test matches and complete touching pairs stayed
at 361 and 40. The improvement in mean contour overlap does not resolve the
ten unmatched additions on the test replay.

### Detecting touching pairs without a native anchor

Run the following on the same registered source-resolution replays and the
two-resolution adjacent result from above:

```sh
node tests/native/paired_carton_replay.cjs adjacent.jsonl detail304.jsonl detail640.jsonl > paired.jsonl
node tests/native/parcel_pair_coverage.cjs "$D" baseline.jsonl adjacent.jsonl paired.jsonl
```

Each added model mask must be disjoint from all existing instances, have
IoU ≥ 0.65 with an individual second-resolution prediction and touch at
least one other eligible mask in the first resolution (edge or corner).
This rule can propose both objects when neither has a native mask.

| Split | With native anchor only: matches / unmatched / complete pairs | Including model pairs: matches / unmatched / complete pairs | Complete pairs with neither member matched by native |
| --- | ---: | ---: | ---: |
| Development (147 frames, 396 touching pairs) | 173 / 36 / 10 | 211 / 52 / 16 | 6 |
| Test (292 frames, 1039 touching pairs) | 361 / 95 / 40 | 489 / 142 / 85 | 45 |

No previously matched reference was lost. All 45 additional complete test
pairs had both members missed by native inference. The 47 additional
unmatched test masks relative to the anchor-only variant prevent promotion.
These measurements use offline model replays.

For recordings with only a 304-square source, compare detail256 with the
dense169 original/reflected scored proposals described above. Run
`node tests/native/paired_carton_replay.cjs --scored-witness baseline.jsonl detail304.jsonl dense169-mirror.jsonl > paired.jsonl`.
Scored witnesses can overlap, so each mask is compared individually. Both
members need support at confidence ≥ 0.75 and IoU ≥ 0.65. This experiment
starts with native masks only on all five sets.

| Set | Frames | Additional matched / unmatched masks | Complete touching pairs before → after |
| --- | ---: | ---: | ---: |
| Package-Seg development | 147 | 0 / 0 | 6 → 6 of 396 |
| Package-Seg test | 292 | 1 / 1 | 27 → 28 of 1039 |
| Parcel2D | 294 | 0 / 0 | 0 → 0 of 19 |
| Sorting groups | 6 | 0 / 0 | 0 → 0 of 5 |
| Parcel-free controls | 174 | 0 / 0 | 0 → 0 of 0 |

Neither missed member of a wholly missed reference pair was recovered as
part of a complete pair on any set. The stricter checkpoint agreement
did not recover touching pairs on the transfer sets. Re-running the existing
two-resolution mode yielded byte-identical development and test outputs.

### Two source resolutions on original sorting video

Run `python tests/native/sorting_source_masks.py "$D" "$SORTING_VIDEOS" best.pt OUTPUT`
for both sorting sets from the 30 Hz file-004 and file-005 recordings. At each
indexed instant the 304-square RGB decode must match the benchmark bytes; the
640-square input is decoded separately from the same source instant. Both use
the pinned detail256 checkpoint and model size 640. Map masks back to the
reference raster using nearest-exact interpolation. Feed the two output files
to adjacent_carton_replay.cjs and paired_carton_replay.cjs as above.

| Set | Method | Matched / unmatched | Fully matched pairs |
| --- | --- | ---: | ---: |
| Six group frames | Native | 2 / 0 | 0 / 5 |
| | detail256, source 304 | 7 / 22 | 0 / 5 |
| | detail256, source 640 | 4 / 13 | 0 / 5 |
| | Native plus adjacent and paired additions | 4 / 2 | 0 / 5 |
| Sixteen additional frames | Native | 2 / 0 | 0 / 43 |
| | detail256, source 304 | 26 / 42 | 2 / 43 |
| | detail256, source 640 | 15 / 19 | 0 / 43 |
| | Native plus adjacent and paired additions | 2 / 0 | 0 / 43 |

The 304 group replay exactly reproduced the prior JSONL. The two-resolution
experiment on these recordings failed to recover any complete pair. As a
separate comparison, the existing Studio multi-size replay on the sixteen
frames matched 35 of 70 individual annotations and 10 of 43 touching pairs,
with zero unmatched masks. Applying the same additions to that Studio replay
left its matched and unmatched counts unchanged.

### Attribution of the Studio sorting masks

Run `node tests/native/studio_parcel_stages.cjs "$D" studio.jsonl native.jsonl`
with the named Studio multi-size and native mask replays. The tracer executes
the repository's Studio model functions and records the pass which appended
each box. It checks every final owner pixel against the saved Studio replay
before assigning credit. Stage matches use the same IoU threshold of 0.50.
The native comparator below enables `parcel_rasters --printed-cartons`.

| Studio stage | Six group frames: matched / missed by native | Sixteen outline frames: matched / missed by native |
| --- | ---: | ---: |
| Dense selection | 4 / 2 | 4 / 1 |
| Printed direct verification | 4 / 0 | 13 / 5 |
| Printed patch verification | 1 / 1 | 9 / 5 |
| Repeated-print group verification | 3 / 3 | 9 / 9 |

The native printed option matched 6 and 15 instances respectively, with zero
unmatched masks and zero complete pairs. Studio matched 12 and 35 instances,
with zero unmatched masks and 2 and 10 complete pairs. All native matches
were retained in the Studio results. Repeated-print group verification
accounts for 12 of the 26 Studio-only matches on these two recordings.
These figures apply to the observed printed cartons.

### Native repeated-print groups

The opt-in `printedCartons` path also verifies repeated print on two or more
candidate cartons. It shares the 224-pixel direct sorting pass with existing
printed inference, confirms members with reflected and 256-pixel views,
checks patch orientation, and compares visible mask pixels under two rounded
crop sizes. New masks must be disjoint from all existing native owners.
The detector uses the existing checkpoint and the same criteria on every frame.

Compare `parcel_rasters --printed-cartons` before and after the change,
using the named mask replay and parcel_pair_coverage.cjs on the same RGB files.

| Set | Frames | Matched before → after | Unmatched before → after | Complete touching pairs before → after |
| --- | ---: | ---: | ---: | ---: |
| Sorting groups | 6 | 6 → 14 | 0 → 0 | 0 → 4 of 5 |
| Sorting outlines | 16 | 15 → 34 | 0 → 0 | 0 → 6 of 43 |
| Package-Seg development | 147 | 168 → 168 | 35 → 35 | 6 → 6 of 396 |
| Package-Seg test | 292 | 338 → 338 | 85 → 85 | 27 → 27 of 1039 |
| Parcel2D | 294 | 21 → 21 | 17 → 17 | 0 → 0 of 19 |
| Parcel-free controls | 174 | 0 → 0 | 0 → 0 | — |
| Baggage equipment | 22 | 0 → 0 | 22 → 22 | — |
| Wrist camera | 4 | 0 → 0 | 0 → 0 | 0 → 0 of 2 |

Every previous mask remained a pixel-identical prefix in all eight replays.
With printed inference disabled, full native raster output was byte-identical
to the previous build. On the sixteen outline frames, single-worker printed
throughput fell from 69.3 to 27.6 frames/s (median of five local process runs
with RGB input and JSONL output, excluding video decode and Studio rendering).

### Native printed inference throughput

The convolution now loads interior three-pixel kernel rows with a single
bounds check. Group verification skips mirrored inference for fewer than two
color candidates, reuses the first mask crop, and compares sorted mask pixels
in one forward scan. Across the eight sets above (955 RGB frames), the entire
raster-runner JSONL output matched the preceding build byte for byte with
printed mode enabled and disabled, using four workers.

For single-worker timings, compile both revisions' parcel_rasters with
`c++ -O2 -std=c++17` and run each with `--printed-cartons` on identical
in-memory RGB inputs, capturing stdout. Alternate execution order; discard
one warmup and take the median of seven runs per binary. On local arm64,
the sixteen outline frames went from 24.41 to 27.24 frames/s and the six
group frames from 25.36 to 29.38. These process timings include JSONL output
and exclude video decode and Studio rendering.

### End-to-end printed-carton review on continuous sorting footage

Export the pinned 90-frame sorting-3s.mp4 with
`python tests/native/export_parcel_video.py sorting-3s.mp4 parcel_rasters sorting-3s.mp4.parcels.json --printed-cartons --workers 4`.
Use `node tests/belts/sorting-demo-score.cjs sorting-3s.mp4.parcels.json` to
score the three previously annotated frames (0, 45, 89), with four visible
parcel annotations each. Only these three frames have reference masks here.

The printed pass before repeated-group recovery matched 8/12 annotations
and gave the exact count on 0/3 frames. The updated pass matched 11/12
and gave the exact count on 2/3. Neither produced an unmatched mask on
the annotated frames. Across all 90 frames, updated detections ranged from
two to six per frame; these counts do not establish sequence-wide accuracy.

Median wall times over three exports per setting on local arm64 include
video decode, native processing, and writing the complete Studio review.
The earlier single-worker pass took 2.47 seconds. The updated binary at
81c108b took 3.98 seconds on one worker and 1.72 seconds on four workers.
The one- and four-worker updated sidecars were byte-identical.

### Sorting errors during gripper motion

The sorting-demo scorer also reports two diagnostic frames selected after observing
overcounts and undercounts. Their visible-area polygons were drawn on the source
images. They are reported separately from the original three frames and should
not be used as independent release evidence. With the printed-carton pass:

| Frame (zero-based) | Visible cartons | Predicted masks | Matched at IoU ≥ 0.5 |
|---|---:|---:|---:|
| 28 | 4 | 5 | 4 |
| 52 | 4 | 2 | 2 |

On frame 28 the extra mask is on the robot arm, below the parcels. On frame 52
the arm partly covers the two left-hand cartons. Both have visible surfaces,
and neither received a mask. The 24 consecutive undercounts on frames 41–64
include frame 52. Only that frame and frame 45 have mask annotations in this
interval, so attribution to occlusion across the entire interval is unverified.

Supply a second parcel sidecar from the same video to evaluate a two-model
agreement filter on all 90 frames:

```sh
node tests/belts/sorting-demo-score.cjs printed-cartons.parcels.json pilot-model.parcels.json
```

The scorer keeps primary masks with a one-to-one secondary match at mask IoU
of at least 0.5. It compares the resulting count with the clip inventory and
rescored masks with the diagnostic polygons. The printed-carton replay and
the local pilot-model export agree on the false robot-arm mask (IoU 0.820).
Filtering leaves one true carton and the false arm on frame 28, and one true
carton on frame 52. Exact-count frames drop from 33/90 to 3/90. Matches on the
three original reference frames fall from 11/12 to 7/12. Confidence from this
pair of models does not establish that a candidate is a parcel.

Two further checks used the same printed-carton binary. For the rotation check,
reverse both image axes after scaling to 304 square. Map each returned box to
`[304-x-w,304-y-h,w,h]` and reverse native runs, mapping start to
`304*304-start-length`, before scoring. The rotated pass alone yielded 17/90
exact counts. Requiring agreement with the original pass at mask IoU ≥ 0.5
gave 32/90. The false arm on frame 28 survived with IoU 0.938 between views;
both occluded cartons on frame 52 were still missing.

A shape-only diagnostic fitted an OpenCV ellipse to the largest external contour
of each predicted mask (`CHAIN_APPROX_SIMPLE`, at least five vertices). Rasterize
the filled ellipse on the 304-square grid and discard an instance when its mask
IoU with the ellipse reaches the specified threshold. Thresholds were explored
on the sorting diagnostic. Package-Seg rows use the printed native replay on
292 test rasters with 2,389 reference instances; no weights were updated.

| Ellipse cutoff | Sorting exact / 90 | False arm on frame 28 | Package-Seg matched | Package-Seg unmatched |
|---|---:|---|---:|---:|
| Unfiltered | 33 | Present | 338 | 85 |
| 0.92 | 26 | Present | 327 | 83 |
| 0.91 | 23 | Removed | 312 | 78 |

### Whole-clip inventory on the sorting excerpt

The source-frame review records four cartons physically present throughout
the 90-frame clip, including the carton moved by the gripper and cartons
temporarily obscured by it. The score command also reports frame counts
against this inventory. A correct count can coincide with a missed carton
and a spurious mask; only frames 0, 45, and 89 have outline annotations.

| Native printed mode | Exact / 90 | Undercount frames | Overcount frames | Mean absolute count error | Count changes over 89 transitions | Longest consecutive wrong count |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Before repeated-group recovery | 9 | 80 | 1 | 1.422 | 40 | 45 frames |
| Repeated-group recovery | 33 | 42 | 15 | 0.811 | 46 | 24 frames |

Use the old sidecar as the optional second argument to sorting-demo-score.cjs
to reproduce the comparison. The count review uses the same development
recording; it does not measure generalization to another conveyor.

### Causal count smoothing on constant and changing inventory

Run `node tests/belts/inventory-window.cjs sorting.parcels.json cartons.parcels.json`
on printed-mode exports of the pinned sorting and cartons clips. The offline
display experiment uses the lower median of counts observed in the last
200 ms, including the current frame. No mask or crossing event is altered.

On sorting, exact counts improved from 33/90 to 40/90 and count changes fell
from 46 to 10. Undercounts increased from 42 to 43 and overcounts fell from
15 to 7. On the separate 402-frame cartons conveyor recording, native
inference returned zero boxes throughout. Both methods undercounted all
eight previously labelled samples (1, 2, 2, 3, 2, 2, 1, 1 cartons).
The eight FFmpeg fps=1 samples correspond to source indices 24, 74, ...,
374, verified by matching decoded rasters.

On clean synthetic 50 Hz steps after warmup, the window delays an increase
by 100 ms and a decrease by 80 ms. These are filter delays; the conveyor
recording had no native count transition to time. No production count
behavior was changed.

### Why the native segmenter misses the large cartons on cartons.mp4

Build parcel_proposal_trace and parcel_rasters, then run
`python tests/native/cartons_localization.py cartons.mp4 parcel_proposal_trace parcel_rasters`.
The eight fps=1 samples have 14 manually boxed carton appearances. Compare
each reference box with its best dense candidate before the frame gate and
suppression, then compare with final printed-mode boxes. Coverage requires
box IoU ≥ 0.50; this is a proposal diagnostic, so a candidate can support
more than one reference. The weak trace uses score ≥ −1.5 (default −0.25).
All resizing and centered black padding occur before inference.

| Image content inside 304-square input | Accepted frames / 8 | Raw coverage / 14 | Best raw IoU | Weak coverage / 14 | Best weak IoU | Final predictions / matches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 304 × 304 | 0 | 0 | 0.114 | 0 | 0.227 | 0 / 0 |
| 304 × 171 | 0 | 0 | 0.028 | 0 | 0.271 | 0 / 0 |
| 160 × 90 | 8 | 0 | 0.348 | 2 | 0.715 | 1 / 0 |

For normal input, bypassing the frame gate alone cannot recover any
labelled carton from the dense proposals. Changing scale affects the gate
and candidate localization, but none of the final predictions matched.

### Large carton segmentation proposals on the moving conveyor

Run `python tests/native/moving_carton_masks.py FastSAM-s.pt cartons.mp4 motion-control.ogv`.
Use the checkpoint and empty conveyor already pinned above. Decode the first
375 frames at 50 Hz and score frames 24, 74, ..., 374 at 360 × 202. The eight
carton frames carry 14 manual boxes. Greedily match boxes one-to-one at IoU
≥ 0.50. These references measure localization, not pixel boundary accuracy.

| Method | Carton matches / unmatched | Unmatched on eight empty conveyor frames |
| --- | ---: | ---: |
| MOG2 foreground components | 0 / 142 | 31 |
| FastSAM-s masks, scored by their boxes | 13 / 180 | 221 |
| FastSAM-s, at least half the mask moving | 0 / 3 | 58 |
| FastSAM-s, Studio carton patch verifier | 0 / 0 | 3 |

MOG2 used a five-second history, threshold 16 and shadow exclusion. Both
recordings used the same parameters and whole-frame segmentation. FastSAM-s
found candidate regions for nearly all cartons, but the motion fraction
and existing appearance verifier each discarded every matching proposal.
FFmpeg reported a demux warning on the OGV; all required frames were read.

### Training an appearance filter on FastSAM proposals

Run the following using the pinned FastSAM-s weights above:

```sh
python tests/native/train_sam_cartons.py FastSAM-s.pt package-seg.zip BAGGAGE_DATASET sam-carton.pt
python tests/native/moving_carton_masks.py FastSAM-s.pt cartons.mp4 motion-control.ogv --classifier sam-carton.pt
```

The training set uses 96 deterministically sampled Package-Seg training
photos and 22 annotated parcel-free frames from the baggage equipment
recording. Each FastSAM proposal contributes shape and interior/exterior
RGB features. Box IoU ≥ 0.50 supplies positive labels, IoU ≤ 0.25 supplies
negative labels, and intermediate proposals are excluded. The resulting
312 positive and 2702 negative proposals train the existing 32-unit
classifier architecture. Neither evaluation video is used for fitting.

At probability ≥ 0.50 the filter retained two of 14 annotated appearances
and six unmatched masks on the eight cartons.mp4 samples. FastSAM alone
had 13 matches and 180 unmatched masks. All 221 proposals on the eight
empty conveyor samples were rejected. The filter loses eleven real matches
and remains an offline experiment.

### Adding stacked-carton training photos to the proposal verifier

Repeat the training command with a separate output checkpoint and
`--stacked PREPARED_LSCD_TRAIN`, using the 128 LSCD training images from
stacked-carton-train.py. The expanded fit saw 1598 positive and 6199 negative
proposals. Model architecture, features, seed, optimizer, 150 updates and
evaluation threshold 0.50 stayed fixed.

Run `python tests/native/stacked_sam_filter.py LSCD_VAL_SAMPLE FastSAM-s.pt original.pt expanded.pt`
on the first 40-image LSCD validation sample. It uses the same FastSAM masks
for both classifiers and evaluates boxes against the bounds of the published
polygons. Repeat the two-video evaluation above with the expanded checkpoint.

| Evaluation set | Reference appearances | Original filter matches / unmatched | Expanded filter matches / unmatched |
| --- | ---: | ---: | ---: |
| LSCD validation, 40 images | 541 | 46 / 39 | 305 / 131 |
| Moving cartons, eight frames | 14 | 2 / 6 | 3 / 14 |
| Empty conveyor, eight frames | 0 | 0 / 0 | 0 / 2 |

Raw FastSAM produced 428 matches and 1232 unmatched predictions on LSCD.
Adding stack photos improved within-dataset recall substantially but raised
unmatched counts on both conveyor recordings. This checkpoint is experimental.

### Spatial edge and occupancy features

Add `--spatial` to the stacked training command to append a 4×4 grid of
foreground occupancy and six unsigned gradient-orientation bins per cell.
The checkpoint records the feature selection. Compare the two checkpoints
using stacked_sam_filter.py on each of the two separate 40-image LSCD
samples, and moving_carton_masks.py on the same videos. Training proposals,
labels, stopping epoch and decision threshold remain identical.

| Evaluation set | Stacked baseline matches / unmatched | With spatial features |
| --- | ---: | ---: |
| LSCD first 40 (541 annotations) | 305 / 131 | 307 / 123 |
| LSCD next 40 (412 annotations) | 308 / 145 | 276 / 157 |
| Moving cartons (14 annotations) | 3 / 14 | 5 / 19 |
| Empty conveyor (eight frames) | 0 / 2 | 0 / 73 |

The two extra matches on the moving conveyor came with substantially more
false positives on empty machinery, and the gain on the first LSCD sample
did not repeat on the second. Spatial features remain an offline option.

### Mining false parcel masks from empty machinery

Train the spatial filter again with `--mine CONTROLS PREVIOUS_CHECKPOINT`
using the same training inputs and threshold. Mining kept 370 previously
accepted masks from 166 frames across Heathrow, Krispy Kreme and Ramgoolam.
The moving-carton and empty-conveyor evaluation recordings were excluded
from mining. For each LSCD sample, use `stacked_sam_filter.py --export`
with one checkpoint, then score the exported disjoint masks with
`stacked-carton-score.cjs`. Unlike the box scores above, the results below
compare instance masks.

| LSCD validation | Matched masks before → after | Extra masks before → after | Touching pairs with both boxes matched before → after |
| --- | ---: | ---: | ---: |
| First 40 images | 305 → 291 | 125 → 115 | 276 → 267 of 682 |
| Next 40 images | 275 → 269 | 158 → 138 | 241 → 236 of 514 |

On the moving-carton recording, box matches fell from 5 to 1 of 14 and
unmatched detections fell from 19 to 11. The empty conveyor still produced
70 detections in eight frames, down from 73. The mined checkpoint fails
the recall and empty-conveyor checks and remains experimental.

### Can a confidence threshold recover moving cartons?

Diagnostic on the same eight frames of each conveyor recording. Score
every candidate with each frozen classifier, enumerate the distinct scores,
and retain boxes at or above each score. For each classifier, the table
uses the highest threshold that still matches 11 of the 14 reference boxes.
The last column instead sets the threshold strictly above the maximum
score observed on the empty conveyor and reports the resulting carton hits.

| Classifier | Threshold for 11 hits (rounded) | Unmatched on carton video | Detections on empty video | Hits with zero empty detections |
| --- | ---: | ---: | ---: | ---: |
| Original appearance | 0.04973 | 27 | 31 | 5 |
| Stacked training | 0.13374 | 57 | 13 | 0 |
| Spatial features | 0.07838 | 51 | 92 | 0 |
| Spatial with mined negatives | 0.01623 | 65 | 100 | 0 |

Raw masks localize 13 of the 14 appearances before the classifier. These
retrospective operating points diagnose score overlap with equipment;
they use evaluation labels and must not be used as deployment thresholds.

### Motion coherence on parcel masks

The moving-carton audit also measures backward Farnebäck flow from each
scored frame to the frame 80 ms earlier. Subtract the frame-wide median
flow and check whether 60% of a mask's pixels agree with its median
translation (at least 1.5 pixels). A second variant checks only textured
pixels using the smaller eigenvalue of the local gradient matrix.

| Motion support | Matched of 14 | Unmatched on carton video | Detections on empty conveyor |
| --- | ---: | ---: | ---: |
| Entire mask | 0 | 6 | 51 |
| Textured pixels | 2 | 7 | 57 |

Both fixed criteria discard most correctly localized carton proposals and
retain moving equipment. They remain diagnostic options in the offline
audit. The empty OGV generated a demux warning, but all 375 requested frames
were decoded and all eight annotated sample positions were scored.

### Frozen FastSAM mask prototypes

Add `--prototype` to the stacked training command to append the mean of
each prototype channel under the proposal mask to the appearance vector.
The scorer captures the current frame's prototype planes during the usual
segmentation pass, removes letterbox padding and area-resamples the mask to
weight the planes. The classifier, 1,598 positive proposals, 6,199 negative
proposals and 0.5 decision threshold are the same as the stacked baseline.
A third run used the prototype classifier to mine 625 additional false
proposals from the three training control recordings.

| Evaluation | Stacked baseline | With prototypes | With prototypes and mining |
| --- | ---: | ---: | ---: |
| Moving cartons, box matches / extra | 3 / 14 | 10 / 11 | 2 / 7 |
| Empty conveyor, extra detections | 2 | 38 | 30 |
| First LSCD sample, mask matches / extra | 306 / 130 | 363 / 142 | 334 / 138 |
| Next LSCD sample, mask matches / extra | 306 / 147 | 309 / 167 | 291 / 153 |
| Both in touching pairs, first sample (682) | 302 | 392 | 354 |
| Both in touching pairs, next sample (514) | 308 | 320 | 294 |

Use `stacked_sam_filter.py DATASET WEIGHTS CLASSIFIER --package --export RUNS`
on a prepared Package-Seg validation or test split, followed by
`node tests/belts/full-frame-mask-score.cjs DATASET RUNS REPORT --pairs`.
This mode uses the existing 304-square reference polygons. Evaluation inputs
are excluded from fitting. The empty-conveyor regression precludes promotion.

| Package-Seg split | Classifier | Matched / labelled | Extra masks | Both in touching pairs |
| --- | --- | ---: | ---: | ---: |
| 147 validation | Baseline | 401 / 1538 | 461 | 31 / 396 |
| 147 validation | Prototypes | 365 / 1538 | 433 | 31 / 396 |
| 292 test | Baseline | 743 / 2389 | 560 | 85 / 1039 |
| 292 test | Prototypes | 774 / 2389 | 1029 | 124 / 1039 |

### Supervising proposals with instance contours

Add `--mask-labels` to the same prototype training command to assign positive
and negative proposals using their best IoU with a rasterized training
polygon. Keep the 0.5 positive and 0.25 negative cutoffs. The same images
now give 1,602 positives and 6,236 negatives. All inference settings remain
identical for this comparison.

| Split | Box supervision: matches / extras / complete touching pairs | Contour supervision: same metrics |
| --- | ---: | ---: |
| Package-Seg validation | 365 / 433 / 31 | 369 / 438 / 34 |
| Package-Seg test | 774 / 1029 / 124 | 785 / 1087 / 116 |
| First LSCD sample | 363 / 142 / 392 | 367 / 146 / 395 |
| Second LSCD sample | 309 / 167 / 320 | 310 / 163 / 321 |

Per-reference comparison on Package-Seg test found 743 retained matches,
42 newly recovered and 31 formerly matched parcels missed. Validation had
356 retained, 13 recovered and nine lost. On moving cartons both classifiers
matched 10 of 14 appearances, while extras rose from 11 to 13. On the empty
conveyor, extras fell from 38 to 36. These regressions rule out promotion.

### Coverage before carton classification

Run `python tests/native/parcel_proposal_coverage.py DATASET FastSAM-s.pt`
on the prepared Package-Seg split. A reference is covered when any raw
proposal has mask IoU at least 0.50. This diagnostic can credit one proposal
to multiple references and retains overlaps. It measures the opportunity
for a selector operating on unchanged masks. It does not measure precision
or the number of parcels that the plugin can separate simultaneously.
Pixel-centre rasterization matched the JavaScript scorer byte-for-byte on
all 3,927 validation and test reference instances.

| Validation input | Network size | Raw proposals | Covered of 1,538 | Covered small parcels of 1,064 |
| --- | ---: | ---: | ---: | ---: |
| 360 × 202 | 640 | 4,409 | 647 | 239 |
| Prepared 304 × 304 | 640 | 3,053 | 582 | 225 |
| 360 × 202 | 960 | 4,146 | 613 | 234 |
| Prepared 304 × 304 | 960 | 3,060 | 473 | 196 |

Use `--square` to retain the prepared raster and `--image-size 960` for the
larger network input. Small parcels occupy less than 1% of the scoring
image. All four comparisons used the same FastSAM confidence, NMS settings
and 40-pixel minimum proposal area in the input view. The square benchmark
raster was already resampled during dataset preparation.

At size 640, the frozen prototype classifier on the square validation
input produced 444 matched disjoint masks and 475 extras, compared with
365 and 433 on the rectangular input. On the separate test set it produced
802 matches and 1,453 extras, versus 774 and 1,029. Changing the raster can
improve final recall even when fewer unfiltered proposals cover references,
but the extra false detections prevent using the change as a release default.

The `--tiles` variant keeps the full 360 × 202 view and adds four 176-square
crops covering the full prepared image with 48 pixels of overlap. Each crop
goes through the same rectangular preprocessing. Count all five views before
classification and deduplication. Use `--archive package-seg.zip` separately
to run on the original JPEGs; all 439 source JPEGs in these splits are 640-square.

| Split and view, size 640 | Proposals | Covered references | Covered small parcels |
| --- | ---: | ---: | ---: |
| Validation, full rectangular | 4,409 | 647 / 1,538 | 239 / 1,064 |
| Validation, full plus tiles | 10,597 | 692 / 1,538 | 279 / 1,064 |
| Validation, original JPEG | 2,434 | 443 / 1,538 | 182 / 1,064 |
| Test, full rectangular | 7,584 | 1,456 / 2,389 | 694 / 1,415 |
| Test, full plus tiles | 20,199 | 1,520 / 2,389 | 737 / 1,415 |
| Test, original JPEG | 5,358 | 1,080 / 2,389 | 517 / 1,415 |

Even with five views, 869 test references have no individual raw mask at
IoU 0.50. Reaching the 90% recall gate requires changes to mask generation
or refinement beyond selecting the current candidate set.

### Coverage shared between FastSAM and the specialized carton model

Use the full rectangular 640-size proposal coverage command above for both
models, adding `--parcel` for the pinned dense169 last.pt checkpoint and
`--details OUTPUT.json` for per-reference IoUs. Compare by image name and
annotation index. Both use confidence 0.4, NMS IoU 0.9 and a 40-pixel minimum.
Counts are coverage before deduplication. The union is an optimistic
diagnostic; it uses ground truth to determine which proposals cover parcels.

| Split and footprint | References | FastSAM only | Dense169 only | Both | Neither |
| --- | ---: | ---: | ---: | ---: | ---: |
| pkg-val, all | 1538 | 285 | 83 | 362 | 808 |
| pkg-val, below 1% | 1064 | 167 | 66 | 72 | 759 |
| pkg, all | 2389 | 778 | 42 | 678 | 891 |
| pkg, below 1% | 1415 | 402 | 13 | 292 | 708 |

With `moving_carton_masks.py --parcel-weights DENSE169`, the specialized
model matched zero of 14 boxes on the moving conveyor and produced ten
unmatched detections. Requiring a FastSAM mask at IoU 0.5 reduced those ten
to one, with zero matches recovered. Both specialized variants returned
zero detections on the eight empty-conveyor frames. Requiring specialist
agreement would discard all true matches on this positive recording.

### Parcel contrast on the original evaluation raster

Use the frozen stacked prototype filter and add `--clahe` to
stacked_sam_filter.py or moving_carton_masks.py. CLAHE is applied to the
Lab lightness channel with an 8 × 8 grid and clip limit 2.0. Geometry,
model weights and thresholds are fixed. Score the exported masks normally.
Run `node tests/belts/parcel-luminance.cjs DATASET ORIGINAL.jsonl CLAHE.jsonl`
to compare each reference, including previously matched parcels that were lost.

Dark means mean original mask luma below 64 (0–255). Low contrast means
absolute mean luma difference at most 16 from nearby unannotated pixels
sampled at four-pixel horizontal and vertical offsets, with at least 20
distinct background samples. This is a local brightness measure, not a
material or belt colour annotation. Inference never sees these groups.

| Evaluation | Original matches / references | With CLAHE | Extra masks before → after |
| --- | ---: | ---: | ---: |
| Package-Seg validation | 365 / 1,538 | 384 | 433 → 502 |
| Validation, dark and low contrast | 6 / 144 | 7 | — |
| Package-Seg test | 774 / 2,389 | 841 | 1,029 → 1,127 |
| Test, dark | 46 / 354 | 52 | — |
| Test, dark and low contrast | 9 / 154 | 11 | — |

Of previously matched test parcels, 53 were lost while 120 new ones were
recovered. Complete touching pairs increased from 124 to 126 of 1,039.
The conveyor recording retained 10 matches and 11 extras across 14
reference appearances. Empty-conveyor detections fell from 38 to 36.
Local equalization alone fails the precision and empty-conveyor checks.

### Refinement on complete source photos

Run `python tests/native/train_parcel_contours.py PKG_YOLO DENSE169_LAST OUTPUT`
in the parcel segmentation environment. Repeat into a fresh output directory
with `--stacked PREPARED_LSCD_TRAIN` for the mixed training set. Start both
runs from the same dense169 last.pt checkpoint cited above. Within the
Package-Seg training split, keep one file per original source name and sample
96 to fit, with 24 others for internal monitoring. All 96 sources had been
seen in dense169 mosaic training; this refinement shows them as full photos.
The monitor is not an independent benchmark. No selected training source
name occurs in either scored Package-Seg split.

Train for two epochs at 384 pixels with the first ten model layers frozen,
mask ratio two, separate instance targets and mosaic augmentation disabled.
The mixed run also includes 128 LSCD training images and therefore takes more
optimizer steps. Evaluate final-epoch weights in both runs. For disjoint
mask metrics, use parcel_instance_masks.py on each prepared RGB dataset
with the same 640 model input and 0.4 confidence. Score with
full-frame-mask-score.cjs or stacked-carton-score.cjs as appropriate.

| Split | Dense169 | Full source photos | Full photos plus stacks |
| --- | ---: | ---: | ---: |
| Package-Seg validation | 502 / 392 / 37 | 498 / 378 / 40 | 458 / 496 / 41 |
| Package-Seg test | 1027 / 851 / 190 | 1033 / 812 / 184 | 1117 / 879 / 180 |
| First LSCD sample | 60 / 146 / 30 | 84 / 166 / 57 | 220 / 437 / 205 |
| Second LSCD sample | 58 / 128 / 37 | 51 / 148 / 28 | 158 / 382 / 143 |
| 174 control frames | 0 / 520 / 0 | 0 / 533 / 0 | 0 / 741 / 0 |
| 22 baggage frames | 0 / 127 / 0 | 0 / 113 / 0 | 0 / 193 / 0 |

Each entry is matched masks / extra masks / touching pairs with both parcels
matched. On the moving-carton recording the original, full-photo and mixed
models matched 0, 0 and 2 of 14 appearances, with 10, 15 and 74 extras.
FastSAM contour agreement preserved the two mixed-model matches and reduced
its extras to ten. All three produced zero detections on the separate
eight-frame empty conveyor. The 174-frame control benchmark contradicted
that isolated result: the mixed checkpoint produced false detections in
149 frames. Neither checkpoint meets the release conditions.

### Training on parcel cutouts and empty conveyor equipment

Add `--equipment BAGGAGE_DATASET` to the mixed full-photo training command.
The generator uses complete interior polygons from the same 96 training
photos. On each of the 22 baggage-equipment frames, it writes one empty
image and two composites containing one and two parcels respectively.
The two-parcel example places instances in separate half-frames.
The images reproduce byte-for-byte from seed 2612. Re-rasterizing every
output polygon verified that all modified pixels were inside the labels.
The hard-edged composites have approximate placement and lighting and do
not represent measured parcel positions or real belt trajectories.

Repeat with `--empty-only` for the equal-step control. It uses the identical
66 background exposures with empty annotations. Both runs fit on 290 images
for two epochs from dense169 last.pt; the 24 internal monitoring photos
are identical. The prior 224-image mixed run has fewer optimizer steps.
Exclude the baggage recording from evaluation of these two candidates.
The 174 annotated empty frames come from four other recordings.

| Split | Prior mixed run | With empty backgrounds | With parcel composites |
| --- | ---: | ---: | ---: |
| Package-Seg validation | 458 / 496 / 41 | 433 / 509 / 33 | 432 / 489 / 34 |
| Package-Seg test | 1117 / 879 / 180 | 994 / 855 / 113 | 997 / 830 / 113 |
| First LSCD sample | 220 / 437 / 205 | 240 / 505 / 220 | 238 / 517 / 219 |
| Second LSCD sample | 158 / 382 / 143 | 181 / 417 / 185 | 179 / 416 / 184 |
| 174 control frames | 0 / 741 / 0 | 0 / 920 / 0 | 0 / 889 / 0 |

Each entry is matched masks / extra masks / complete touching pairs. Against
the prior mixed run, composites recovered 41 test parcels and lost 161.
On the eight annotated moving-conveyor samples, the prior, empty-only and
composite variants all found two of the 14 reference appearances; extras
were 74, 102 and 98 respectively. The gain on stacked images was also seen
with empty backgrounds alone and cannot be attributed to pasted parcels.
None of these candidates meets the parcel release gates.

For the full-frame mask scorer, pass `--contact-profile` as the fourth argument
to split instance recall by reference area and number of touching references.
The area cutoff is 1,024 pixels on the 304 × 304 scoring raster. Each label is
counted once. With the mixed source-96 checkpoint, small isolated masks matched
100/590 on validation and 174/614 on test; small masks with one neighbor matched
18/342 and 135/589, respectively. Small masks with multiple neighbors varied
from 3/149 to 145/275. Report the two splits separately.

### Cross-recording mask selection on the sorting outlines

On the 16 annotated frames in `tests/belts/sorting-polygons.json`, fit a
candidate classifier on the eight frames from one recording and evaluate on
the eight from the other, then reverse the recordings. Both use the same
sorting setup. For the suitcase-negative checkpoint, propose masks at input
size 480, confidence 0.02 and NMS IoU 0.95 on the full frame and its four
192-pixel corner crops. Use candidates with at least 40 pixels on the
304-square reference raster. Use the existing parcel shape features and the
candidate confidence. A positive training candidate has mask IoU at least
0.5 with one reference. Standardize on the training recording. Fit a
32-unit ReLU classifier with class-balanced positive loss, AdamW at 0.004,
seed 2612 and 120 full-batch updates.

Rank by predicted probability plus 0.0001 times detector confidence. Reject
a candidate if previously selected masks occupy more than 10% of its area.
For the count threshold, minimize summed absolute count error on the training
recording, over 0.10 to 0.95 in increments of 0.05, breaking ties in favor
of the higher threshold. The held-out frames supply no count or threshold.
Thresholds were 0.80 when evaluating file-004 and 0.85 for file-005.

| Selection | Matches / 70 | Extras | Both in touching pair / 43 | Correct count / 16 | Complete masks / 16 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Limit per frame from full-frame detector | 42 | 14 | 12 | 3 | 1 |
| Threshold from other recording | 48 | 16 | 19 | 7 | 4 |

The average absolute frame-count error fell from 1.375 to 0.875. This
development comparison does not establish performance on unseen installations,
parcel-free video or continuous counting across frames.

### Sampled sorting mask review

Run the following command using the 304-pixel sorting replay that corresponds to
`tests/belts/sorting-polygons.json` and the mixed-training shared and crop heads.
The exporter checks the frame names and manual outlines before rendering.

```sh
python tests/belts/carton_masked_crops.py "$SAM" "$BACKBONE" "$SHARED_HEAD" \
  sorting "$SORTING_REPLAY" --small-head "$CROP_HEAD" --neighbors \
  --review-video "$OUT/sorting-review.mp4"
```

The review displays one annotated sample per second from the two recordings.
Each reference number is local to the displayed frame. A predicted mask takes
the same number when the one-to-one assignment meets pixel IoU 0.50. Amber
marks a missed reference and a red plus marks an unmatched prediction.

### Sequential C++ parcel inference timing

Pass predecoded 304 × 304 RGB24 frames to the release-optimized raster executable.
With one worker, `parcel_rasters --timing < frames.rgb > masks.jsonl 2> times-ms.txt`
writes one duration in milliseconds per complete input frame. The interval covers
the synchronous C++ call, including allocation of its returned mask. Input,
serialization, the Lua bridge and drawing are outside the interval. For warmed
measurements prepend a duplicate of the first frame and discard its timing and
output. Add `--printed-cartons` to time the optional printed-carton pass.

[Sequential timings and matched-mask counts](parcel-api-sequence-results.json)
include both consecutive-video throughput and separate annotated image checks.
The standard mode returned no objects in the moving-carton sequence. Its very
short runtime on that clip cannot establish throughput for successful detections.

### Isolating missed boxes from contour errors

Build the standalone `reference_box_masks` CMake target, or compile
`tests/native/reference_box_masks.cpp` directly with a C++17 compiler.
From the repository root run

```sh
python tests/native/reference_box_masks.py "$BINARY" "$MOVING_CARTONS_MP4" "$SORTING_REPLAY" "$PACKAGE_TEST_REPLAY"
```

This diagnostic takes the tight box of each annotated visible parcel, calls the
shipped 24-square mask network and measures IoU against that same parcel. The
rectangle column measures how much overlap the supplied box achieves on its own.
The protocol skips frame gating, proposal scoring, mask-core acceptance and
competition between instances. It cannot measure end-to-end recall or false
positives. Moving cartons use eight annotated frames with the foreground
occluders subtracted. Sorting and Package-Seg use the same polygon rasterization
and source grouping as the crop-classifier replay. See
[paired contour and detector results](reference-box-results.json).

### Large-carton proposal verification

Run the following offline comparison with the native diagnostics built from the
same checkout. The crop classifier is the frozen mixed-data context head. The
first view resizes the full frame to 112 pixels square, the second to 152.
Both use replicated border padding. All masks are reconstructed at the original
304-square input resolution. A candidate has second-view support when a mapped
box from that view has box IoU of at least 0.5. The combined output starts with
the standard plugin masks and adds candidates that pass both checks and retain
at least 80% of their pixels after removing previously owned pixels.

```sh
python tests/native/zoomed_carton_masks.py "$TRACE" "$REFERENCE_BOX_MASKS" "$PARCEL_RASTERS" \
  "$YOLO11N_SEG" "$CONTEXT_HEAD" "$MOVING_VIDEO" "$SORTING_REPLAY" "$PACKAGE_TEST_REPLAY" "$CONTROL_REPLAY"
```

All six outputs use the same test images. Mask scoring uses one-to-one
assignment at IoU of at least 0.5. The parcel-free controls are counted in
full and the moving-carton source hash is checked before decoding.

### Large-carton head refit

Prepare the training views in a new directory and run the existing native-head trainer:

```sh
python tests/native/prepare_large_carton_training.py "$PACKAGE_ARCHIVE" "$EMPTY_REPLAY" "$TRAIN" --negative-source Krispy_Kreme.ogv
python tests/native/train_small_parcel_head.py "$TRAIN" "$CANDIDATE_JS" --small-weight 1 --tune-features
```

The preparation retains full training photos, enlarges labeled crops and
recomputes visible boxes for all clipped instances. The named negative recording
is excluded from the control evaluation. To evaluate the quantized export,
generate ParcelWeights.inc in a separate candidate checkout using the generated
dense-parcel-weights.js. The candidate uses the shipped mask weights.
[Native mask and proposal results](large-carton-refit-results.json) cover both
the ordinary frame gate and a diagnostic run bypassing that gate.

For large-carton composites add `--lscd "$LSCD_TRAIN"` to the preparation
command. The directory must contain the LSCD training annotations and photos.
The generator samples four annotated cutouts per qualifying photo, skips edge
truncations, blends the resized mask into a training background and records the
visible bounding box. The fixed seed and input order determine all placements.
[Composite refit results](lscd-composite-refit-results.json) compare the same
native build and scoring options. The training probe scores one composite per
source photo before and after the frame gate. Its boxes measure fit on seen
examples. The real-video and validation-photo rows use separate source images.

### Packaged panel playback regression

Place the native analysis beside its video as `<video>.parcels.json`, then run:

```sh
node tests/parcel-analysis-browser.cjs sorting.mp4 packages/Vision-SDK-0.7.39.zip another-local-video.mp4
```

This Chrome test opens the parcel tool from the actual ZIP in the same nested
iframe configuration as Plugin Manager. It imports the video and its masks,
seeks forward and backward to known counts, exercises empty frames, and
verifies the exported review's method. A separate synthetic crossing on the
same video tests missed and duplicate frame callbacks, resetting on seek,
and replaying from the beginning with exactly one pass and parcel number 1.
Loading the second video clears the previous analysis. Use a first clip with
different visible counts and at least one group after frame zero.
The synthetic crossing checks playback accounting independently of detector quality.

### Additional low-confidence parcel proposals

Build the isolated experiment and use the same video exporter or native replay commands:

```sh
c++ -O3 -std=c++20 -DVISION_WEAK_PARCEL_REVIEW tests/native/weak_parcel_review.cpp tests/native/parcel_rasters.cpp -o /tmp/weak-parcel-review
/tmp/weak-parcel-review --printed-cartons < "$D/test.rgb" > weak.jsonl
node tests/native/score_parcels.cjs "$D" weak.jsonl --pairs
```

This replay keeps the existing native results. After the frame gate, additional
224-pixel proposals with scores from -1.5 to below -0.25 must pass the existing
mask core test and have no occupied mask pixels. The two-view experiment
required box IoU of 0.65 in a reflected 224-pixel view. The included three-view
experiment requires 0.75 in that view and 0.75 in a 256-pixel unreflected view
at the normal proposal threshold. All rows used printed-carton mode.

| Result | Existing | Two views | Three views |
|---|---:|---:|---:|
| Package-Seg validation, matched / unmatched | 168 / 35 | 183 / 40 | 172 / 37 |
| Package-Seg test, matched / unmatched | 338 / 85 | 394 / 93 | 346 / 88 |
| Predictions on 174 empty controls | 0 | 0 | 0 |
| Sorting frames with exact count out of 90 | 33 | 30 | 33 |

Three-view sorting output was byte-identical to the existing export. On the
test set, complete touching pairs stayed at 27 of 1,039. The extra matches did
not recover both members of any additional touching pair. The candidate is
limited to the replay tool because unmatched predictions still increased.

### Package-Seg results weighted by source photograph

Run `node tests/native/parcel_source_score.cjs "$D" baseline.jsonl candidate.jsonl`
on ordered native replays from the same prepared RGB file. The scorer groups
filenames by the stem before `.rf.`. Each variant contributes weight 1/k
when a stem has k images. Precision, recall and pair recall are ratios of
weighted totals. Improved/declined source counts compare total mask matches
on each stem, without counting its variants as separate sources.

The 292 test images have 124 stems (84 with three variants and 40 with one).
The 147 development images have 63 stems. The full archive has no shared
stems between train, validation and test; this is a filename check, not a
perceptual duplicate audit or proof of independence across cameras.

| Test replay | Mask recall | Mask precision | Both touching parcels found | Sources gaining matches |
|---|---:|---:|---:|---:|
| Existing printed-carton mode | 14.64% | 82.27% | 2.46% | — |
| Two-view weak proposals | 16.99% | 83.25% | 2.54% | 43/124 |
| Three-view weak proposals | 15.03% | 82.21% | 2.46% | 8/124 |

Neither candidate reduced the total number of matches on any test stem.
The two-view change also improved recall on development (12.71% to 13.85%)
but precision fell (86.78% to 86.38%). Reference variants and repeated
experiments with this dataset limit generalization to new conveyor videos.

### Cross-split photo overlap audit

Run `python tests/belts/package_image_overlap.py PACKAGE_ARCHIVE.zip` with
NumPy and OpenCV. Across 1,638 training, 267 validation and 292 test JPEGs,
no decoded color image shared its dimensions and SHA-256 pixel digest with
another split. The archive is treated as supplied, including augmentation.

The second check compares 32-square grayscale thumbnails using the 63 low
frequency DCT coefficients after dropping DC, across quarter turns and
reflections. At Hamming distance ≤ 8, five of 993,606 cross-split pairs
qualified for inspection. Viewed side by side, all five had different belt
layouts or equipment. The same threshold shortlisted only 1 of 1,443 known
same-stem training pairs, 0 of 231 validation pairs, and 0 of 252 test pairs.
The screen has insufficient sensitivity to rule out transformed copies. Only
the exact decoded duplicate check is exhaustive; this does not establish
independent camera sites, acquisition sessions, or unseen deployment footage.

### Near-belt parcels on SLAM-2

Run `python3 tests/native/slam2_visible_masks.py SLAM-2.webm parcel_rasters` with
the original 1920×1080 Wikimedia video listed in tests/belts/SOURCES.txt.
The script verifies the decoded pixels of frames 5, 35, 65 and 95 before
processing each full 304-square RGB frame. Six visible near-belt instances
were traced on the original frames before viewing native predictions. This
is a new partial mask annotation on a recording previously used for counting.

The current printed-carton replay, two-view weak-proposal experiment and
three-view experiment each produced one mask across the four frames. None
of the six traced instances had a single pixel covered. Since other belts
and partially visible parcels were left unlabelled, whole-scene precision
cannot be measured. With parcel_proposal_trace --weak all four frames passed
the texture gate. Before overlap suppression the main detector returned
54, 59, 59 and 42 candidate boxes respectively; none aligned with a traced
parcel at box IoU 0.5. Lowering the threshold to -1.5 did not localize these
cartons. The frame numbers are zero-based and repeated appearances across
frames are counted separately.

### Parcel checkpoint and resolution on SLAM-2

Run `python tests/native/slam2_resolution.py SLAM-2.webm PILOT.pt --confidence .25`
on the original recording. The input is decoded once, then reduced with area
resampling or retained at its original dimensions. Masks are reduced to the
reference raster by averaging and thresholding at 0.5. Higher-confidence
predictions own overlapping pixels; matches are one-to-one at mask IoU ≥ 0.5.
The four original frames and six partial annotations are the same as above.
The script also accepts the pinned empty conveyor motion control.

| Input / network | Pilot matches / predictions | Detail256 matches / predictions |
|---|---:|---:|
| 304 × 304 / 640 | 5 / 35 | 1 / 3 |
| 304 × 171 / 640 | 2 / 28 | 0 / 0 |
| 1920 × 1080 / 640 | 1 / 21 | 0 / 0 |
| 1920 × 1080 / 1280 | 2 / 68 | 0 / 0 |

Weights SHA-256: pilot `9e91f996dcb95007081056bf92360ba6079f7c8f1d1cf18d36b60f0a06767438`,
detail256 `1b754468b2b5ed53b43c3b366cabf197700a7dc4e6c54a0e347eaf11cd956d8d`.
The original-resolution rows still resize inside the network. These offline
models are separate from the native C++ detector.

With the pilot at square 304 input, raising confidence to 0.50 retained four
label matches (16 predictions); 0.75 retained two (four predictions). Four
frames of the empty conveyor gave 2, 0 and 0 predictions at the three thresholds.
The wider 174-frame parcel-free control set gave 537, 238 and 66 predictions
on 126, 109 and 54 frames respectively (CPU, square 304 input, network 640,
batches of eight, filter returned confidences from 0.25). The four empty
frames alone substantially understate the false-positive problem. Partial
SLAM-2 annotations cannot determine precision there.

### Parcel training with a held-out empty recording

Start from the pilot checkpoint named above. Use the extracted Package-Seg
YOLO training directory and the prepared 174-frame parcel-free replay:

```sh
python tests/belts/parcel_empty_clip_mix.py "$PACKAGE" "$EMPTY" "$MIX" Krispy_Kreme.ogv Conveyor.webm Ramgoolam.webm
yolo segment train data="$MIX/data.yaml" model="$PILOT" epochs=2 imgsz=320 batch=8 workers=0 device=cpu optimizer=AdamW lr0=0.0004 warmup_epochs=0 mosaic=0 seed=42 amp=False val=False plots=False project="$MIX" name=fit
python tests/native/slam2_resolution.py "$EMPTY" "$MIX/fit/weights/last.pt" --empty-replay --confidence .5
```

The mix contains 96 distinct Package-Seg training stems and 40 negative
frames (16, 8 and 16 by training clip). The 57 Heathrow frames and SLAM-2
are excluded from the mix. The trainer's internal final validation uses the
training images; the table below uses separate replays of the last epoch.
The new weights have SHA-256 `95d36d6bb6e232521edbe6376955cc880b0bfb037c69f26cd8ffbb4cd0eb803e`.
All comparisons use 304-square inputs, network size 640 and confidence 0.50.

| Evaluation | Original pilot | Pilot refit on the mix |
|---|---:|---:|
| Heathrow false detections / affected frames | 139 / 56 | 79 / 46 |
| SLAM-2 matched partial mask labels, of 6 | 4 | 0 |
| Package-Seg development matches / unmatched | 369 / 349 | 309 / 77 |
| Package-Seg test matches / unmatched | 696 / 449 | 495 / 144 |
| Both touching parcels found on test, of 1,039 pairs | 85 | 49 |

An earlier three-epoch checkpoint trained on the Package-Seg train split and
30 background crops (SHA-256 `069065755f19c251570ef4d3c34ea284f87f67ed0eaf8dcd3db4b9f04ef580e5`)
matched five SLAM-2 labels at the same cutoff but produced 278 detections on
all 57 Heathrow frames. At cutoff 0.25 the new two-epoch refit regained two
SLAM-2 matches and produced 236 detections across all 57 Heathrow frames.
This experiment does not isolate the effect of negatives from other refit
effects. Neither change meets the positive and negative checks together.

#### Selecting a threshold on Package-Seg development photos

Use the original pilot's development recall (369 of 1,538 labels) as a floor.
Among cutoffs meeting the floor, select the one with the highest precision.
An unattainable floor yields a null selection. The refit selected 0.35 on
147 development photos (58.79% precision and 26.53% recall).

```sh
python tests/belts/calibrate-parcel-masks.py "$MIX/fit/weights/last.pt" "$DEV" --size 640 --min-recall 0.2399219765929779 --single-pass
python tests/belts/parcel_instance_masks.py "$MIX/fit/weights/last.pt" "$TEST" calibrated.jsonl --image-size 640 --confidence .35
node tests/belts/full-frame-mask-score.cjs "$TEST" calibrated.jsonl calibrated.json --pairs
python tests/native/slam2_resolution.py "$EMPTY" "$MIX/fit/weights/last.pt" --empty-replay --confidence .35
python tests/native/slam2_resolution.py SLAM-2.webm "$MIX/fit/weights/last.pt" --confidence .35
```

With the selected cutoff fixed, the refit found 812 of 2,389 test parcels
with 491 unmatched masks (62.32% precision and 33.99% recall). It found
both parcels in 97 of 1,039 touching pairs. Counts agreed on 30 of 292
photos, each with a missed parcel offset by a false detection. On Heathrow
it produced 167 detections over all 57 empty frames. It matched zero of the
six partial SLAM-2 labels. Keep this threshold experimental.

The SLAM-2 replay also reports whether any predicted mask touches each
label, how many labels have a candidate at IoU >= 0.5 and how many could
match distinct predictions. With square 304 input at cutoff 0.35, five of
six labels had zero overlap with any prediction. One had overlap below
0.5 IoU. With native 1920x1080 input none had overlap at either network
size. For a diagnostic replay only, lowering the square-input cutoff to
0.05 recovered four distinct matches and overlapped both remaining labels.
This produced 160 predictions across four partially annotated frames.
These results point to low scores on visible parcels in this recording;
the partial reference does not measure precision across the whole frame.

To reproduce the single-frame CPU throughput comparison on the same refit,
run the following from the SDK checkout:

```sh
python tests/belts/parcel_cpu_benchmark.py "$MIX/fit/weights/last.pt" "$DEV" --frames 24 --threads 2 4 6 8
```

The test samples evenly across the 147 development photos. Each pass uses
the same 24 images, network size 640 and confidence 0.35. Timing includes
inference and conversion to pixel runs, excluding startup, decoding, drawing
and digest computation. The runs produced identical parcel masks. Eight
threads (the backend default here) delivered 17.42 FPS at the start and
9.40 FPS at the end. The intervening eight-thread passes gave 17.21 and
17.20 FPS. Four threads gave 17.02 and 16.12 FPS. Six gave 17.40 and
13.93 FPS. Two gave 13.50 and 8.70 FPS. The baseline drift limits timing
comparisons; none of these measurements reached 25 FPS.

#### CPU parcel segmentation at network size 512

The CPU benchmark also accepts `--image-size 512`. The two-epoch refit at
confidence 0.35 processed 48 evenly spaced development images one at a time
in 25.66 and 25.32 FPS at 512, bracketed by 14.50 and 19.48 FPS at 640.
These warmed runs exclude decoding, display and startup. They measure
throughput on prepared photos rather than live camera latency.

For quality, pass `--image-size 512 --confidence .35` to parcel_instance_masks.py
and score the output with full-frame-mask-score.cjs and `--pairs`.
Development matched 441 of 1,538 labels with 197 unmatched masks. On the
292 test photos, 512 matched 801 of 2,389 parcels with 504 unmatched masks,
versus 812 and 491 at 640. Both members were found in 106 of 1,039 touching
pairs at 512 versus 97 at 640. At 512 the 174 empty controls yielded 223
detections on 88 frames, including 177 across all 57 Heathrow frames.
This is an experimental throughput comparison; release quality is still unmet.

For a sequential video measurement on the pinned SLAM-2 recording, run
`python tests/belts/slam2_video_benchmark.py SLAM-2.webm "$MIX/fit/weights/last.pt" preview.mp4 --size 512`.
Use a fresh output path. This produces a constant-rate preview of the first
120 decoded frames with predicted parcel pixels tinted yellow. Timings
include OpenCV decoding and serial overlay/export after model warmup.
At size 512 this run averaged 16.45 FPS. Mean times were 15.59 ms for decode
and input resize, 38.61 ms for inference and run encoding, and 6.46 ms for
preview rendering and encoding submission. All 120 frames exceeded 40 ms,
with 95th percentile 64.36 ms. Of six partially labelled parcels in four
frames, one matched at IoU 0.5. The 120 masks across the clip include repeat
observations. The timing measures offline export outside Studio.

Pass `--prefetch` to decode at most one frame ahead during offline export.
In four runs (serial, prefetch, prefetch, serial), serial throughput was
16.82 and 16.39 FPS and prefetch throughput was 21.51 and 21.80 FPS.
FFmpeg framemd5 matched across all 120 decoded output frames in every run.
The report's frame time measures the consumer loop. With prefetch the
average interval from a frame's decode start to its encoder submission
increased to 90.5–91.8 ms from 59.4–61.0 ms. This includes time queued
behind the preceding frame. Parcel recall on the partial reference remained
one of six. Studio playback and camera-to-display latency are unmeasured.

#### Training with substituted belt backgrounds

Run `python tests/belts/parcel_background_swap.py "$MIX" "$SWAP"` on the
two-epoch mix prepared above. Use a fresh destination. This replaces the
background outside parcel polygons in 47 training photos with pixels from
the three training recordings. The remaining photos, negatives, label files
and held-out camera are unchanged. Repeating preparation reproduced all 136
images and labels byte for byte. Repeat the two-epoch command above with
SWAP as the data and project directory, starting from the same pilot weights.

At network size 640 and the fixed 0.35 cutoff, square 304 inputs matched
three of six partial SLAM-2 labels, versus zero for the original refit.
On Package-Seg test the new model matched 1,004 of 2,389 labels (42.03%
recall) with 841 unmatched masks (54.42% precision). The comparison refit
matched 812 with 491 unmatched. Both members were detected in 160 of 1,039
touching pairs versus 97. On the held-out empty Heathrow recording false
detections increased from 167 to 194; both models fired on all 57 frames.
Keep the substituted-background weights experimental.

For a precision-controlled comparison, calibrate the substituted-background
model with the former refit's development precision at 0.35 as the floor:

```sh
python tests/belts/calibrate-parcel-masks.py "$SWAP/fit/weights/last.pt" "$DEV" --size 640 --single-pass --min-precision 0.5878962536023055
```

Among six development candidates, 0.45 had the highest recall meeting the
floor (62.66% precision, 25.75% recall). At this fixed cutoff, the 292 test
photos yielded 873 matches, 465 unmatched masks and 123 complete touching
pairs. The original refit at 0.35 yielded 812, 491 and 97 respectively.
Correct counts decreased from 30 to 18 photos; zero photos had every mask
correct in either run. On square SLAM-2 inputs the candidate matched two
of six partial labels. Heathrow detections fell from 167 to 148 but all
57 empty frames still had false alarms. The package test and both recordings
have been inspected in earlier experiments; fresh recordings are needed for
a release decision.

#### Frozen comparison on Parcel2D Real

Use the prepared Parcel2D Real test directory as the dataset in
parcel_instance_masks.py and full-frame-mask-score.cjs. Run the original
two-epoch refit at 0.35 and the substituted-background refit at 0.45, both
at network size 640 with square 304 inputs. Both cutoffs were selected on
Package-Seg development before this comparison. The 294 photos contain 408
parcel instances; this benchmark has been used in earlier SDK experiments.

| Result | Original refit | Substituted background |
|---|---:|---:|
| Matched parcels / unmatched predictions | 120 / 59 | 269 / 83 |
| Precision / recall | 67.04% / 29.41% | 76.42% / 65.93% |
| Correct count / all masks correct (photos) | 69 / 48 | 155 / 140 |
| Both touching parcels detected, of 19 pairs | 3 | 10 |

Pairing by annotated instance, both models matched 119 parcels. The
substituted-background refit recovered 150 and lost one previously matched
parcel. Both missed 138. All photos contain parcels, so the empty-belt
check requires separate footage. The candidate still fails the test
precision, recall and count criteria.

#### Expanding the training set to 192 Package-Seg sources

The Parcel2D Real archive has validation and test annotation JSON files.
Keep those images for evaluation. For the larger training mix, pass
`--positive-limit 192` to parcel_empty_clip_mix.py, then run
parcel_background_swap.py and the same two-epoch fit starting at the pilot
checkpoint. This retains the previous 96 sources and 40 negative frames and
substitutes backgrounds in 95 of the 192 images. At a fixed epoch count
the larger run has more optimizer steps and a lower fraction of negatives.
The 192 training filename stems are disjoint from the 63 development and
124 test stems. The 292 test images include multiple variants per stem.

At the same 0.45 cutoff and 640 network size, the larger run matched
610 of 2,389 Package-Seg parcels with 583 unmatched masks (previously
873 and 465), and 139 of 408 Parcel2D parcels with 102 unmatched masks
(previously 269 and 83). On SLAM-2 square inputs it returned no proposals
over four frames, losing both earlier matches. Heathrow false detections
fell from 148 to 118, still affecting 53 of 57 frames. The increased
training set under this recipe failed to preserve parcel recall.

#### Frozen replay on two sorting recordings

Use the six-frame sorting group fixture as the dataset in the same full-frame
mask export and scorer. It contains three labelled frames from file-004.mp4
and three from file-005.mp4. At size 640, the original 96-source refit
(0.35), 96-source background swap (0.45), and 192-source swap (0.45)
matched 5, 7 and 6 of 22 parcel appearances, with 11, 20 and 16 unmatched
predictions respectively. None resolved both members of any of the five
touching pairs. For the 96-source swap:

| Frame | Reference parcels | Predicted masks | Matched |
|---|---:|---:|---:|
| file-004 #6140 | 4 | 4 | 0 |
| file-004 #15630 | 3 | 5 | 0 |
| file-004 #24003 | 2 | 5 | 1 |
| file-005 #2117 | 4 | 3 | 2 |
| file-005 #5390 | 4 | 4 | 1 |
| file-005 #8277 | 5 | 6 | 3 |

Of the 15 missed labels, 11 had no overlap with any predicted mask, and
four overlapped but had no candidate at mask IoU 0.5. The two exact counts
on this replay both include compensating errors. These annotated appearances
cannot establish the number of unique parcels traversing either full clip.

#### Frozen parcel refit at its training resolution

For the 96-source substituted-background checkpoint, hold confidence at 0.45
and compare network sizes 320 and 640 on the same square 304 inputs. Use
parcel_instance_masks.py and the full-frame scorer as above. No threshold
was refitted for either size.

| Result | 320 | 640 |
|---|---:|---:|
| Package-Seg development precision / recall | 83.82% / 22.24% | 62.66% / 25.75% |
| Package-Seg test matched / unmatched | 536 / 249 | 873 / 465 |
| Complete touching pairs on test, of 1,039 | 41 | 123 |
| Parcel2D Real matched / unmatched | 184 / 13 | 269 / 83 |
| Sorting groups matched / unmatched | 3 / 5 | 7 / 20 |
| Empty belt predictions / affected frames, of 174 | 111 / 73 | 221 / 105 |

Pass `--confidence .45 --prefetch` and either `--size 320` or `--size 640`
to slam2_video_benchmark.py with these weights and a fresh output MP4 for
each run. Across the first 120 frames, offline export reached 38.80 FPS at
320 but produced zero masks. At 640 it reached 16.38 FPS with 119 predicted
masks, two of six partial labels matched. Timing reflects one run per size.

#### Open an experimental trained parcel model replay in Studio

With the parcel training environment active, export a clip and its exact
per-frame instance masks using the substituted-background weights:

```sh
python tests/native/export_parcel_video.py sorting.mp4 "$SWAP/fit/weights/last.pt" sorting.mp4.parcels.json --trained-model
```

The offline adapter reads RGB24 frames at 304 square and runs single-frame
CPU segmentation at size 640 and confidence 0.45. In the parcel panel load
the MP4, import its JSON, and enable the mask overlay. The source digest
binds the JSON to that exact video. The panel only needs the exported files.
On a re-encoded 120-frame SLAM-2 excerpt the Studio reader verified all
timestamps, boxes and 128 masks against a second inference replay. The
packaged 0.7.39 panel passed its browser import, seek, CSV and reset tests.
The 128 masks are model predictions and include repeat observations.

For normal-speed playback, run the following with local Chrome, Playwright,
and the imported MP4/JSON pair in the same folder:

```sh
node tests/belts/parcel-panel-playback.cjs SLAM-2.mp4 before.html warehouse.html warehouse.html before.html
```

On the 120-frame, 29.83 FPS SLAM-2 excerpt both runs after the 2D
optimization processed all 119 timestamps after the initially paused frame.
Chrome reported zero dropped frames. Before the change both runs missed one
of those timestamps and Chrome reported one dropped frame. The 95th
percentile synchronous panel callback cost fell from 8.4–11.4 ms to
2.0–2.5 ms. This measures a short prepared-mask playback in Chrome.
Model inference, compositor completion and the desktop Studio host are
outside this measurement.

#### Changing the refit training resolution

Repeat the 96-source substituted-background training command using the same
data.yaml, pilot weights, two epochs and batch size eight. Change imgsz from
320 to 640 and use a fresh training output directory. Both model replays
use 304-square source frames, network size 640 and confidence 0.45.
The 96 training photos are 640-square and the 40 negative frames 304-square.
Of the 96 photo stems, five have at least eight labelled parcels, compared
with 180 of 292 test images (including augmented variants). The available
training directory contains 35 such stems out of 678.

| Evaluation at cutoff 0.45 | Train 320 | Train 640 |
|---|---:|---:|
| Package-Seg matched / unmatched | 873 / 465 | 549 / 365 |
| Both touching parcels found, of 1,039 | 123 | 37 |
| Parcel2D Real matched / unmatched | 269 / 83 | 308 / 77 |
| Sorting groups matched / unmatched | 7 / 20 | 7 / 13 |
| SLAM-2 matched partial labels, of six | 2 | 0 |
| Heathrow false detections / affected frames | 148 / 57 | 125 / 55 |

The higher-resolution fit recovered 70 Package-Seg annotations and lost
394 previously matched ones. Across six sorting frames the unchanged total
hides four gains and four losses. The last checkpoint has SHA-256
`c7ba87a8b7eef2e342ec40a80063015cc242d49dffbb2ad193b97671a66aa8c7`.
The improvement on Parcel2D Real did not carry over to dense Package-Seg
pairs or the SLAM-2 recording.

#### Holding the photo budget fixed while increasing dense scenes

Pass `--min-dense 35` to parcel_empty_clip_mix.py in the 96-photo recipe
before running parcel_background_swap.py. The selector replaces the
lowest-priority non-dense photos with distinct training photos containing
at least eight parcel labels. Replacing in place preserves the background
assignments for retained photos. This run replaced 30 sources and preserved
66 training images byte for byte. It used the same 40 empty examples,
47 composite photos, initial checkpoint, two epochs and training size 320.
The parcel label count increased from 357 to 551. No selected filename stem
occurred in the Package-Seg development or test input. Freeze inference at
size 640 and confidence 0.45 for all comparisons.

| Frozen evaluation | 5 dense training photos | 35 dense training photos |
|---|---:|---:|
| Test matches on frames with at least eight parcels, of 1,806 | 583 | 460 |
| Test matches on other frames, of 583 | 290 | 178 |
| Complete touching pairs on test, of 1,039 | 123 | 120 |
| Package-Seg unmatched masks | 465 | 329 |
| Parcel2D Real matches / unmatched | 269 / 83 | 142 / 51 |
| Two sorting clips, matches / unmatched | 7 / 20 | 5 / 20 |
| SLAM-2 partial labels matched, of six | 2 | 2 |
| Heathrow false detections / affected frames | 148 / 57 | 176 / 57 |

The dense mix gained 83 Package-Seg matches and lost 318 previously matched
instances. Selecting for the number of parcels per photo did not improve
dense-scene recall in this run.

Use `node tests/belts/parcel_training_contacts.cjs "$PACKAGE"` for per-stem
training geometry, and pass `"$TEST" --prepared predictions.jsonl` for a
prepared test replay. Both paths use the same 304-square pixel-centre raster
and eight-neighbor contact rule. A small pair has at least one member with
fewer than 1,024 raster pixels. Filter training rows by names in sources.json.

| Sample | Photos with contact / photos | Pairs | Small pairs |
|---|---:|---:|---:|
| Available unique training stems | 176 / 678 | 344 | 235 |
| Original 96-source mix | 29 / 96 | 50 | 41 |
| Dense 96-source mix | 50 / 96 | 166 | 127 |
| Development including image variants | 145 / 147 | 396 | 354 |
| Test including image variants | 240 / 292 | 1,039 | 843 |

At the frozen cutoff, complete small pairs on test increased from 67 to
83 of 843 with dense sampling. Complete pairs with two larger members
fell from 56 to 37 of 196. These totals reconcile with the full-frame
scorer's 123 and 120 complete pairs; contacts are measured per image.

#### Single-pass midpoint of the two density refits

Use the last checkpoints of the original and density-selected 96-source
background swap runs. Both started from the same pilot. This offline trial
uses one network at inference. To reproduce it from the SDK checkout:

```sh
PYTHONPATH=tests/belts python - "$ORIGINAL" "$DENSE" "$OUT/midpoint.pt" <<'PY'
import sys
import torch
from parcel_instance_masks import load_model
original, dense = (load_model(p) for p in sys.argv[1:3])
left, right = original.model.state_dict(), dense.model.state_dict()
assert left.keys() == right.keys()
with torch.no_grad():
    for key, tensor in left.items():
        other = right[key]
        assert tensor.shape == other.shape
        if tensor.is_floating_point():
            tensor.lerp_(other, 0.5)
        else:
            assert torch.equal(tensor, other)
original.save(sys.argv[3])
PY
```

All 561 reloaded state tensors matched the expected midpoint after checkpoint
rounding, including unchanged integer buffers. Use the same square 304
inputs, network size 640 and fixed 0.45 cutoff as for the two parents.

| Frozen evaluation | Original | Midpoint | Dense |
|---|---:|---:|---:|
| Complete small touching pairs, of 843 | 67 | 79 | 83 |
| Complete other touching pairs, of 196 | 56 | 47 | 37 |
| All Package-Seg matches / unmatched | 873 / 465 | 752 / 338 | 638 / 329 |
| Parcel2D Real matches / unmatched | 269 / 83 | 222 / 70 | 142 / 51 |
| Two sorting clips, matches / unmatched | 7 / 20 | 7 / 20 | 5 / 20 |
| Heathrow false detections in 57 frames | 148 | 152 | 176 |

The midpoint resolved 126 pairs overall versus 123 and 120, yet lost 177
previously matched Package-Seg instances and recovered only 56 relative to
the original. It matched two of six SLAM-2 labels and produced false masks
on every Heathrow frame. This checkpoint does not meet the release criteria.

To check whether unresolved neighbors have a common predicted mask, rerun
the saved full-frame predictions with the native merge diagnostic:

```sh
node tests/belts/full-frame-mask-score.cjs "$TEST" predictions.jsonl merges.json --merges
```

On the 292 Package-Seg test images the original refit left 916 touching pairs
unresolved. A predicted mask covered at least half the exclusive pixels of
each parcel, with at least half of its own pixels inside their union, for
54 of those pairs. The midpoint gave 38 of 913 and the dense refit 23 of
919. These counts describe the saved predictions at cutoff 0.45. They cannot
distinguish absent proposals from discarded proposals. Splitting only masks
that pass this geometry check would leave most unresolved pairs untouched.

#### Confidence diagnostic for unresolved contacts

The original 96-source background swap checkpoint was replayed on CPU at
size 640 on square 304 inputs. Call scored_batch with confidence_threshold=.05
and batches of eight, then keep the returned runs with score at or above each
cutoff. This tests lower-confidence masks after model postprocessing. It does
not measure raw pre-NMS proposals. Use the same one-to-one raster IoU ≥ 0.5
assignment for all three rows.

| Retained score | Matched parcels / 2,389 | Unmatched masks | Both members matched / 1,039 pairs | False masks on 174 empty frames | Empty frames with detections |
|---|---:|---:|---:|---:|---:|
| 0.45 | 872 | 466 | 123 | 223 | 105 |
| 0.25 | 1,079 | 1,482 | 180 | 479 | 133 |
| 0.05 | 1,352 | 8,405 | 229 | 2,582 | 171 |

All 123 pairs resolved in the earlier direct 0.45 replay were also resolved
at each cutoff here. The replay filtered back to 0.45 differed from the
direct run in encoded masks on 30 of 292 test images and matched one fewer
parcel. At 0.05 another 106 pairs were resolved, leaving 810 unresolved.
The lower thresholds were diagnostic; the development-selected cutoff remains
0.45. No model or runtime setting changed.

#### Suppression of overlapping parcel boxes

With the same original refit, use the direct export at network size 640
and confidence 0.45. Pass `--nms-iou 0.7` for standard suppression and
`--nms-iou 1.0` to retain overlapping boxes. Score each output with
full-frame-mask-score.cjs and `--pairs`. Confidence ordering and SDK
single-owner pixel assignment are identical in both modes.

| NMS IoU | Matched parcels / 2,389 | Unmatched predictions | Complete pairs / 1,039 | Predictions on 174 empty frames |
|---|---:|---:|---:|---:|
| 0.7 | 873 | 465 | 123 | 223 |
| 1.0 | 871 | 4,656 | 122 | 763 |

Both settings produced detections on the same number of empty frames (105).
Removing box suppression did not improve final mask recall. This comparison
is at the SDK-encoded mask output; it does not isolate errors in raw mask
shape or pixel ownership. The option is scoped to the offline benchmark.

#### Pixel ownership and touching parcel recall

For each of those same 292 test images, also encode each returned binary mask
on its own with encode_instances, in stable descending confidence order.
Decode the independent runs separately so overlapping pixels remain in each
mask. For every prediction we verified that subtracting pixels claimed by
earlier predictions reproduced the SDK mask pixel for pixel. Compare both sets
with the same greedy one-to-one assignment and IoU threshold 0.5.

| Box NMS IoU | Masks reduced / erased by ownership | Matched parcels before → after | Complete touching pairs before → after | Pairs lost / gained |
|---|---:|---:|---:|---:|
| 0.7 | 310 / 0 | 891 → 873 | 138 → 123 | 16 / 1 |
| 1.0 | 4,511 / 1,070 | 907 → 871 | 151 → 122 | 31 / 2 |

Erased masks are included in the reduced count. At standard suppression
20 previously matched labels fell below the assignment criterion and two
became matched. Of the 916 unresolved SDK pairs, only 16 already had both
members matched in the independent masks. Of all 1,039 pairs, 901 were
unresolved before pixel ownership at this cutoff. The independent-mask
result is a diagnostic comparison, not a theoretical upper bound for
alternative boundary refinements.

#### Original Package-Seg JPEG dimensions on development

All 147 selected development JPEGs are 640 × 640. With the original
96-source swap checkpoint, compare the prepared 304 RGB replay to decoding
those same JPEGs directly at 640 with FFmpeg mjpeg → rgb24. Supply BGR batches
of eight on CPU at network size 640, confidence 0.45 and NMS IoU 0.7 in both
runs. For original inputs, request retina masks, project each binary mask to
304 with OpenCV INTER_NEAREST_EXACT, then apply confidence-ordered ownership.
Use the same 304 polygons and one-to-one assignment for both runs.

| Input | Matched / 1,538 | Unmatched predictions | Complete touching pairs / 396 |
|---|---:|---:|---:|
| Prepared 304 | 396 | 236 | 32 |
| Original 640 | 332 | 196 | 21 |

The two runs shared 297 matched labels and 15 complete pairs. Original input
recovered 35 labels and six pairs while losing 99 labels and 17 pairs.
Precision was 62.66% and 62.88% respectively. The original-input path fell
short on development recall; it was not promoted or evaluated on test. This
comparison includes the binary-mask projection used for original inputs.

#### Refit using all 678 distinct Package-Seg training stems

Repeat the 96-source background swap recipe with `--positive-limit 678`
and the same pilot, two epochs and 320 training size. There are 648 annotated
training photos (2,601 instances), 30 empty photos, and 40 additional empty
video frames. Backgrounds were replaced in 331 photos. The 678 training stems
share no names with the 63 development or 124 test stems. The trainer's
internal validation uses the training mix; only separate replays are reported
below. Increasing the source count changes the number of updates and the
fraction of empty video frames per epoch. Last checkpoint SHA-256:
`16c2721c03d088d615a9b3e491a1d3eb89678aeae12c794f55c3b44be8badbc9`.

| At fixed confidence 0.45, network size 640 | 96 sources | 678 sources |
|---|---:|---:|
| Development mask matches / unmatched predictions | 396 / 236 | 395 / 263 |
| Complete development contacts, of 396 | 32 | 22 |
| Two sorting clips, mask matches / unmatched predictions | 7 / 20 | 12 / 17 |
| Heathrow false predictions / affected frames, of 57 | 148 / 57 | 109 / 55 |

On development, 85 individual matches were gained and 86 lost; five
previously unresolved contacts became complete and 15 regressed. Among
the six calibration thresholds, the best recall meeting the 96-source
development precision floor (62.66%) was 19.70% at 0.55, compared with
25.75% for the original. The sorting comparison covers six labeled frames
with 22 parcels. The gain on these frames does not justify replacing the
checkpoint. The Package-Seg test split was not used for this comparison.

#### Cross-checking the two refits on the same images

Export scored_batch for the 96-source and 678-source checkpoints with
network size 640, confidence 0.25, default NMS and batches of eight. For
each image, greedily pair their SDK masks by decreasing mask IoU, requiring
IoU ≥ 0.5 and using each mask once. Keep the 96-source mask if its score
averaged with the paired 678-source score is at least 0.45 (use zero for
a missing partner). The comparison models use their own scores ≥ 0.45
from those same low-cutoff runs. Test annotations never enter the pairing.

| Sample | 96 sources | 678 sources | Paired scores |
|---|---:|---:|---:|
| Development mask matches / extra masks | 396 / 236 | 395 / 263 | 351 / 159 |
| Complete development contacts / 396 | 32 | 22 | 21 |
| Sorting mask matches / extra masks | 7 / 20 | 12 / 17 | 9 / 17 |
| Empty-frame proposals / affected frames out of 174 | 223 / 105 | 143 / 80 | 120 / 76 |
| Held-out Heathrow proposals | 148 | 112 | 91 |

No development image had all its parcel masks correct in any mode. Checking
agreement reduced false positives but cost 45 development matches versus the
96-source baseline, required two model evaluations and still produced false
alarms on 76 empty frames. The paired mode was not promoted. Direct model
calls at confidence 0.45 can differ slightly from filtering a 0.25 replay.

#### Color check before printed-carton mask inference

The native printed-carton pass checks the existing color criterion before
running the mask network on a proposed box. The earlier order evaluated
the network even for regions that the color check would discard. Ordered
boxes and pixel ownership were byte-identical across the eight 941-frame
replays listed above. The four early sorting frames also gave identical
outputs for RGB and RGBA with variable alpha.

On the 90-frame sorting-3s clip decoded to 304-square RGB, three sequential
single-worker runs per version of parcel_rasters --printed-cartons --timing
gave median processing rates of 25.66 FPS before and 25.91 FPS after
(macOS arm64, Clang -O3). This times segmentation only. The optimization
does not change detection thresholds or mask quality.

#### Merged printed-carton mask on the early sorting sample

In file-004 frame 180 the fourth native printed proposal is (36,61,43,51).
Its mask contains 1,165 pixels and intersects four reference polygons with
363, 427, 33 and 469 shared pixels respectively. Reference polygons can
overlap. The best individual mask IoU is 0.310. The proposal rectangle
covers all 650 pixels of the first reference but achieves only 0.296 IoU
against it, its best match. Both localization and segmentation span neighbors.

In an offline boundary experiment the repeated-carton pass retained a pixel
when at least two of its three existing crop scales (0.8, 1.0, 1.25) voted
for it and the pixel was still unowned. The fourth mask's best IoU became
0.309. Match / unmatched totals remained 11 / 2 on the four early frames,
14 / 0 on the six group frames, 34 / 0 on the 16 outline frames, 15 / 0 on
the eight replay frames and 168 / 35 on the 147 development photos. These
results did not justify changing the runtime boundaries.

#### Availability of separate proposals for neighboring printed cartons

On each full frame collect all sortingModel proposals at score ≥ −1.2 in
the direct and mirrored 224 views and the direct 256 view, before overlap
suppression. Evaluate the individual maskCrop / visitMask output for each
box without pixel ownership or color filtering. Use maximum one-to-one
matching at IoU 0.50 separately for boxes and masks. This diagnostic uses
manual references to count available matches; it is not deployable inference.

| Sorting sample | Proposals | Labels | Available box matches | Available mask matches | Shipped printed-mode mask matches |
|---|---:|---:|---:|---:|---:|
| Four early frames | 143 | 25 | 23 | 21 | 11 |
| Six group frames | 129 | 22 | 17 | 17 | 14 |

On file-004 frame 180 the best independent mask IoUs for the first four
reference polygons were 0.481, 0.614, 0.727 and 0.727. Some individual
neighbors thus have usable masks in other proposals even when the emitted
mask covers several cartons.

In a full-frame trial supplement the shipped results with direct proposals
that pass printedColors and overlap a box in each other view by at least
0.55 box IoU. Reject boxes above 0.35 IoU with an existing result and require
at least 40 unowned mask pixels covering at least 85% of the candidate mask.
Append only unowned pixels. On the early and group frames this gave 16 and
17 matches, with three and zero unmatched masks respectively. The 174 empty
frames gained five false detections. Requiring the standard four-view
printedPatchAgrees check removed all five, but left only 12 and 15 matches
with three and zero unmatched. Neither rule was promoted. The early frames,
group frames and empty controls are previously inspected regression data.

#### Supplemental proposals near a detected printed carton

Build the offline replay from the SDK root:

```sh
c++ -O3 -std=c++17 -DVISION_PRINTED_PEER_REVIEW tests/native/parcel_rasters.cpp tests/native/printed_peer_replay.cpp -o printed-peer-replay
./printed-peer-replay --printed-cartons < "$DATASET/test.rgb" > peers.jsonl
node tests/native/score_parcels.cjs "$DATASET" peers.jsonl
```

Only printed-mode detections already accepted by the baseline can anchor
additional proposals. Each candidate must have similar width and height to
an anchor (smaller/larger ≥ 0.65 on each axis) and a center within three
box widths and heights. The color, view agreement and pixel ownership rules
are the same as the direct/mirror/fine recovery experiment above. Newly
added masks cannot act as anchors.

In the initial box-agreement replay (9f549c8), on 34 distinct labeled frames from the two sorting recordings, 74 of 148
parcels matched before and 89 after. All previous matches were retained.
Unmatched predictions increased from two to four: the added masks on
file-004 frames 390 and 837 had best single-label IoUs 0.293 and 0.312.
The 174 empty frames remained clear. On Package-Seg development, test and
Parcel2D Real, matched / unmatched counts were unchanged (168 / 35,
338 / 85 and 21 / 17). These familiar sources are regression evidence;
the extra false masks keep the candidate outside the runtime plugin.

The current offline replay additionally requires the proposed mask to agree
at IoU ≥ 0.75 with a mask from each alternative view. Mirror crops use
reflected RGB pixels; the resulting mask is reflected back before comparison.
Already-owned pixels are excluded on both sides. On the same 34 frames,
this removed both new unmatched predictions and five of the 15 new matches.
The resulting total was 84 / 148 with two unmatched, against 74 / 148 with
two unmatched for the runtime. No baseline matches were lost. The 174 empty
frames remained clear and Package-Seg and Parcel2D totals were unchanged.
This is a regression comparison on familiar footage; additional labeled
recordings are required to assess transfer.

#### Peer recovery on the wrist camera and a baggage line

Three additional wrist frames were outlined before scoring either mode.
The source is the left-wrist recording used for the earlier four-frame check;
its camera differs from the two sorting recordings. Frame 210 shows a close
crop with a partly visible neighbor. Frame 800 includes three visible parcels
at the image boundary, and frame 3100 includes two. These seven appearances
are not necessarily different physical parcels. The manual polygons, source
hash and frame indices are in tests/belts/wrist-transfer-reference.json.
To reproduce the RGB input, decode the verified MP4 with FFmpeg using
`select=eq(n\,210)+eq(n\,800)+eq(n\,3100),scale=304:304`,
`-fps_mode passthrough -pix_fmt rgb24 -f rawvideo` and use the polygon
arrays in frame order for score_parcels.cjs.

Both the native printed mode and the shape-confirmed peer replay missed
all seven appearances. Across the direct 224, mirrored 224 and direct 256
views the sorting proposal model returned zero boxes meeting its −1.2
cutoff and minimum size on each frame. There was no candidate to verify.
Both modes also missed all five labels on the earlier four wrist frames.
On a separate 22-frame baggage-line parcel-free control, both returned
22 false detections across 21 frames. This control is additional to the
174 frames that had no native false detections in the preceding experiment.

Two offline full-frame segmentation models were also scored on these
same RGB frames at input size 640 and confidence 0.45. "Half" centers
a 152-square INTER_AREA resize in a 304-square RGB canvas filled with
114. Crop the predicted pixel mask to the center 152 square, then restore
it to 304 using nearest-neighbor before measuring IoU. Each variant uses
one setting on both cameras. The seven wrist frames contain twelve labels.

| Training sources | Input | Wrist matches (IoU ≥ 0.50) | Unmatched wrist masks | False baggage masks | Affected baggage frames / 22 |
| --- | --- | ---: | ---: | ---: | ---: |
| 96 | Original | 0/12 | 8 | 24 | 22 |
| 678 | Original | 0/12 | 6 | 26 | 20 |
| 96 | Half | 0/12 | 7 | 0 | 0 |
| 678 | Half | 1/12 | 3 | 0 | 0 |

The only half-scale match was on the earlier four-frame wrist sample.
Both models still missed all seven appearances on the three additional
frames. The baggage result covers one recording. These measurements do
not establish recall on a new camera or support a runtime scale change.

For a returned-box diagnostic, use the unpadded RGB frames with
`python tests/belts/parcel_proposal_coverage.py WEIGHTS DATASET --confidence .01`.
For each reference polygon this reports the maximum box IoU across model
outputs after NMS and the backend detection cap, before mask encoding.
A returned box may contribute to several reference comparisons. Score
actual one-to-one masks separately using parcel_instance_masks.py at
size 640 and confidence .01 and full-frame-mask-score.cjs.

At this threshold the 96-source model had no returned box with IoU ≥ 0.50
on any of the twelve wrist labels. The 678-source model reached that box
threshold on one label in frame 800 (box IoU 0.899, matched mask IoU 0.869).
The one-to-one SDK mask scorer counted zero and one wrist matches,
respectively, with 2,098 and 80 unmatched predictions. The scorer includes
predictions with zero remaining owned pixels. Across the 22 baggage frames
the two models returned 1,793 and 1,231 false predictions. Thus threshold
reduction alone did not recover most wrist labels. This check does not
evaluate proposals suppressed by NMS.

#### Training on clipped parcel contours

Run `prepare_parcel_edge_crops.py SOURCE OUTPUT` from tests/belts with the
extracted Package-Seg YOLO tree. This selects 48 distinct training stems
and writes one cropped image per stem with at least one mask touching
a border. Regenerating the set reproduced every training JPEG and label
byte for byte. The training stems had no overlap with the validation stems.

Starting from the 678-source last checkpoint, use the generated images/train
for training and the original images/val for trainer validation. Fit three
epochs on CPU with AdamW, lr0=0.0002, warmup_epochs=0, batch=4, nbs=4,
imgsz=320, seed=411, workers=0, amp=False, mosaic=0, scale=0, translate=0,
plots=False, val=False. Score the final checkpoint at size 640, confidence
0.45. A preliminary one-epoch attempt with nbs=64 had only twelve batches
and accumulated sixteen before an optimizer step: every saved state tensor
was identical to the parent. The three-epoch run changed 468 of 561 state
tensors (checkpoint SHA-256 c608ac41e45fb995a144e743acf2b8693dd47f78cf0584f2e065f849b5dfeb6d).

| Measure | Parent | Edge-crop refit |
| --- | ---: | ---: |
| Wrist matches / unmatched predictions, 12 labels | 0 / 6 | 1 / 8 |
| False baggage masks / affected frames, 22 empty frames | 26 / 20 | 14 / 11 |
| Two sorting clips, matches / unmatched, 22 labels | 12 / 17 | 2 / 9 |
| Package-Seg development matches / unmatched, 1,538 labels | 395 / 263 | 227 / 134 |
| Complete touching development pairs, of 396 | 22 | 8 |

Edge-only updates recovered one wrist parcel and reduced empty-line alarms,
but lost coverage on the sorting videos and development photos. The model
remains experimental.

#### Mixing edge crops with full training images

Repeat from the 678-source parent with the 48 crops above, 80 labeled
images from its background-swap mix and 16 of that mix's empty video
frames. To reproduce the selection, traverse the mix images in filename
order, excluding stems before ".rf." used by any crop. Use Python
random.Random(411).sample on the nonempty-label pool for 80 entries,
then on the empty-label pool with filename prefix "empty-" for 16.
Prefix the crop filenames with "edge-" and the mix entries with "base-".
The 128 photo stems had zero overlap with the development photo stems.
Use the edge-crop training settings above for one epoch of 36 updates,
with training images as the trainer validation set. Measure on external
replays only. The mixed checkpoint SHA-256 was
d830fb04dc9f996d237c9c31fa82879cdca9b9e89a428b56e5b0fc033965ac4c.

The third column of model results below restores the parent running mean
and variance in every BatchNorm2d module of the mixed checkpoint. After
reload, the only differences from the mixed checkpoint were these 180
buffers. All three models use size 640 and confidence 0.45.

| Measure | Parent | Mixed | Mixed with parent statistics |
| --- | ---: | ---: | ---: |
| Wrist matches / unmatched, 12 labels | 0 / 6 | 1 / 7 | 1 / 6 |
| Baggage false masks / affected frames, 22 controls | 26 / 20 | 12 / 6 | 34 / 21 |
| Sorting matches / unmatched, 22 labels | 12 / 17 | 8 / 20 | 4 / 27 |
| Development matches / unmatched, 1,538 labels | 395 / 263 | 191 / 307 | 152 / 587 |
| Complete touching development pairs, of 396 | 22 | 5 | 4 |
| False masks / affected frames, separate 174 controls | 143 / 80 | 262 / 107 | 382 / 124 |

Of the parent's 395 individual development matches, mixed training kept
145 and lost 250, while gaining 46 others. Of 22 previously resolved pairs
it retained three and gained two. Lower false counts on the baggage recording
did not generalize to the other empty-line replays. Neither candidate was
promoted.

#### Camera aspect and source detail on the wrist sample

Run sorting_source_masks.py with `--original --confidence .45` for the
two wrist datasets. Supply the verified 30 Hz recording under the video
name from names.json. The 304-square FFmpeg decode is checked against
each archived RGB frame. The optional mode also runs a 640-square decode,
a 304×228 area downsample preserving aspect, and the original 640×480
decode preserving aspect. Model size stays 640. Each output mask is mapped
to the common 304-square reference with nearest-exact interpolation before
pixel ownership is assigned. Without the new flags, both default replays
were byte-identical to the previous script on the three additional frames.

| Input | 678-source parent, matches / unmatched | Mixed refit, matches / unmatched |
| --- | ---: | ---: |
| 304×304 | 0 / 6 | 1 / 7 |
| 640×640 | 0 / 4 | 2 / 7 |
| 304×228 | 0 / 4 | 1 / 6 |
| 640×480 | 0 / 4 | 2 / 5 |

The mixed refit's second match appeared at both higher resolutions on
these seven frames (twelve appearances). Preserving aspect at low
resolution alone did not increase the match count. Even the original
source missed ten appearances. This comparison covers a single camera.

#### Native convolution output grouping

The C++ segmenter packs eight independent output channels together. Input
taps accumulate in the original order in double precision; padding lanes
are excluded when writing output. On macOS arm64 with Apple Clang 17 at -O3,
single-worker parcel_rasters --printed-cartons --timing on the 90-frame
sorting-3s clip ran at 25.65 and 25.51 frames/s before, and 39.35 and
39.41 after (before, after, after, before).

The full single-worker export_parcel_video.py --printed-cartons replay
including FFmpeg decoding and Studio review serialization rose from 23.88
and 23.96 to 35.56 and 35.49 frames/s. The four review files had the same
SHA-256. These timings do not include rendering a Studio window.

Ordered boxes and mask runs were byte-identical across the 90-frame replay,
292 Package-Seg test and 147 development photos (default mode), 174 empty
controls, six sorting-group frames and 22 baggage-line frames (printed mode).
The native camera registry, exit-with-frame and texture-bin tests also passed.

#### Packaged parcel panel playback with labels

Run `node tests/belts/parcel-panel-playback.cjs [--volume] clip.mp4 panel.zip`
with Playwright and Chrome installed. Place the native export at
`clip.mp4.parcels.json`. The test opens the packaged panel in a sandboxed
iframe, enables masks and callouts, and checks the displayed parcel count
against the export at each observed media timestamp.

On sorting-3s (30 Hz, 90 frames, two to six exported boxes per frame),
three alternating runs per mode covered all 89 timestamps after the
initial frame with zero decoder drops. The 95th percentile of synchronous
video callback time was 2.5–2.7 ms with 2D contours and 10.5–11.5 ms
with volume enabled. These are Chrome playback measurements with a
precomputed segmentation report. Native Studio, live inference, GPU
presentation latency and detection accuracy are outside this measurement.

The volume fitter now reuses two Float64 residual buffers across candidate
shapes within one fit. On the same clip, six interleaved Chrome replays
(before, after, after, before, before, after) gave callback p95 of
10.5/11.2/11.3 ms before and 8.1/8.4/9.1 ms after. All observed counts
matched and all 89 post-initial timestamps were present in each run.
Comparing cartonFaces on the FFmpeg-decoded 304-square RGB frames with
native mask ownership returned identical results for 319 box appearances,
including all 37 accepted prisms and 282 rejected fits.

Add `--live-single` to run the in-panel 224 single-pass detector with box
quality checks. The adjacent native export supplies reference timestamps and
comparison counts only in this mode. The report stays outside the browser.
When the clip hash matches sorting-demo-reference.json the benchmark also
compares counts to the manually reviewed inventory of four cartons.

On sorting-3s, live 3D with masks and labels covered all 89 post-initial
frames in two Chrome runs (p95 22.8 and 22.4 ms). Both showed four cartons
on only 24/89 frames, with counts ranging from zero to five. Imported 3D
on the same clip covered 89/89 (p95 8.8 ms), with four on 32/89. Live 2D
covered 87/89 (two decoder drops, p95 21.3 ms), with four on 24/87.
Count agreement does not establish mask or instance correctness. These
short-clip browser timings do not establish native Studio performance.

For the live panel's visible contours, run
`node tests/belts/sorting-panel-contours.cjs sorting-3s.mp4 panel.zip [single|multi]`.
The check seeks the reviewed frames, rasterizes each drawn contour back into
the 304-square reference coordinates, then matches manual polygons at IoU
0.50. It measures paused frame output; it does not measure video cadence.

On fixed frames 0, 45 and 89 both modes matched 4/4, 2/4 and 4/4 cartons.
Every displayed contour matched one carton. On diagnostic frames 28 and 52,
single-pass matched 3/4 and 1/4; multi-scale matched 4/4 and 2/4 with no
extra contours. Both still missed the lower-left carton on frame 52.
These two frames were selected for count errors and are not an independent
quality estimate.

The same contour check also seeks every frame for count-only evaluation,
including frames skipped at playback speed. Single-pass gave 25 exact,
64 under and one over the reviewed inventory of four across 90 frames.
Multi-scale gave 38 exact, 48 under and four over. Only five frames have
polygon references.

For a real-time comparison pass `--live-multi --volume` to
parcel-panel-playback.cjs. In two runs of each mode (single, multi, multi,
single), single-pass covered all 89 post-initial timestamps with callback
p95 of 23.0–23.1 ms. Multi-scale covered 60/89 both times with p95 of
62.5–64.8 ms. This includes masks and labels in the packaged Chrome panel.

#### Live panel convolution padding

The panel's convolution copies each channel after a zero sentinel so its
spatial offset table can read padding directly. Both SIMD and scalar kernels
continue to accumulate taps in their original order. On macOS arm64,
interleaved before/after/after/before packaged Chrome runs in live multi-scale
3D on sorting-3s covered 61/68/69/61 of 89 post-initial timestamps, with
callback p95 of 62.3/57.4/54.6/61.5 ms. This still misses the 30 Hz budget.

Comparing ordered JS boxes (including scores) and the complete Uint16 mask
ownership rasters gave identical SHA-256 per set for all 90 sorting-3s
frames, 292 Package-Seg test photos and 22 baggage-line frames. Four scalar
fallback shapes also agreed exactly when WebAssembly was unavailable.

On sorting-3s, 259 of 1,001 mask crop inferences in the multi-scale detector
and final mask pass repeated the same crop on the same RGB frame. The panel
now reuses up to 64 crop outputs per immutable canvas snapshot, keyed by
image dimensions, channels and rectangle. A fresh snapshot starts empty.
Compared with cache disabled, the ordered boxes, scores and ownership masks
were identical on 90 sorting-3s frames, 292 Package-Seg test photos and 22
baggage-line frames. Interleaved live multi-scale 3D Chrome replays (before,
after, after, before) covered 67/69/69/66 post-initial timestamps of 89;
callback p95 was 58.0/55.0/53.7/59.7 ms.

The parcel playback controls display overlay updates per wall-clock second.
The meter counts completed video callbacks over successive intervals of at
least one second. Opening or seeking a video, starting playback or changing
its rate resets the measurement. Pause preserves the last completed interval.
This is the plugin's overlay cadence, independent of the Studio scene renderer.

Use PARCEL_BROWSER=webkit with parcel-panel-playback.cjs for Playwright WebKit.
The native macOS Studio host embeds WKWebView. On one sorting-3s live 3D
comparison, the last displayed single/multi-scale intervals were 29.6/24.2
FPS in Chrome and 28.8/21.2 in Playwright WebKit. Whole-clip post-initial
callback coverage was 87/67 and 83/58 out of 89 respectively. WebKit reported
zero decoder drops even when panel updates were missed. These runs exercise
the packaged panel outside the native Studio process.

On sorting-3s, the paused multi-scale panel gave four cartons on 13/90
frames in Playwright WebKit versus 38/90 in Chrome. To reproduce the
paused inventory and mask review, set PARCEL_BROWSER to webkit or chrome
for sorting-panel-contours.cjs. With the same arguments (video, panel.zip)
sorting-browser-raster.cjs intercepts the actual 304-square detector input
on the five annotated frames and reruns the model in Node. Every browser
count reproduced from its own pixels; all five RGBA hashes differed across
engines. This isolates an input difference without separating video decode,
color conversion and canvas resizing. Requesting high canvas smoothing in
a trial brought exact counts to 16/90 and 27/90 respectively. The shipped
sampling setting is unchanged.

Use sorting-resize-control.cjs clip.mp4 --all to start from the same
FFmpeg-decoded 640x480 RGBA bytes for every reviewed frame. In this control,
the two canvases fed a common Node detector and agreed on count on 80/90
frames; WebKit counted four on 42/90 and Chrome on 40/90. This control uses
canvas-to-canvas sampling; it need not use the same path as direct video
drawing. The native-size probe in sorting-browser-raster.cjs also compares
the browser's unscaled video pixels with the same and adjacent FFmpeg frames.
On all five annotated timestamps the intended frame was the closest. Mean
absolute channel error on the 0–255 RGB scale was 7.19–7.42 in WebKit versus
0.38–0.41 in Chrome. The clip has no reported stream color range or color
space in ffprobe. These results establish a difference before resizing;
they do not identify which decoder or color conversion is correct.

For a metadata-only trial, append bt709 or smpte170m after multi in the
sorting-panel-contours.cjs command. The fixture copies the pinned H.264
stream, sets the limited-range color description in both stream and container,
checks ffprobe metadata, and compares decoded YUV framemd5 including timings.
All 90 frames are identical before conversion to RGB. In the packaged panel
the exact-count totals for untagged / SMPTE 170M / BT.709 were 13/13/9 in
Playwright WebKit and 38/38/36 in Chrome. FFmpeg scale=304:304 RGB24 followed
by the same Node multiscale model yielded 32/32/29. The comparison does not
establish the source's intended colorimetry. Neither trial justifies retagging
untagged source videos in the product.

Set PARCEL_SAMPLE=native-canvas in the contour or playback probe to draw
decoded video at its natural resolution before drawing the detector raster.
The 90-frame exact inventory count moved from 38 to 43 in Chrome and stayed
13 in WebKit. With masks, volume and labels, one such playback covered 70
post-initial frames in Chrome and 64 in WebKit. Timing is descriptive only.

Use sorting-browser-raster.cjs clip.mp4 panel.zip --planes to inspect the
untagged sorting fixture before RGB conversion. On all five annotated frames,
both engines supplied NV12 with exactly the same packed Y and UV bytes as
FFmpeg, verified by SHA-256. Playwright WebKit reported fullRange=true and
matrix=bt470bg; Chrome reported fullRange=false and matrix=smpte170m.
Both reported the same primaries and transfer. This identifies conflicting
range metadata despite identical decoded samples. It does not by itself
establish which conversions the two canvas implementations applied.

For the paused sorting-panel-contours.cjs multi probe, PARCEL_SAMPLE=nv12-limited
or nv12-full forces the same BT.601 conversion and bilinear sampling of packed
NV12 planes before the panel detector runs. It resets the frame's box history
after seeking so mask rendering also consumes the converted frame. The control
is specific to the pinned 640x480 clip and does not change the live plugin.

Chrome and Playwright WebKit produced identical per-frame counts across all
90 frames within each range setting. Limited range counted four on 43/90
frames; full range counted four on 23/90. On diagnostic frame 28 both found
all four manually traced cartons, but full range added one unmatched outline.
Range choice matters on this fixture; agreement alone does not establish
recognition accuracy or the intended color range of another source.

For a separate conveyor recording with explicit color metadata, run
slam2-browser-contours.cjs SLAM-2.webm panel.zip with PARCEL_BROWSER set
to chrome or webkit. The test verifies the SHA-256, checks limited BT.709
tags and uses adjacent decoded presentation timestamps for each seek.
On frames 5, 35, 65 and 95 neither engine matched any of the six labelled
near-belt parcel polygons at IoU 0.50, with either browser canvas sampling
or explicit limited-range BT.709 conversion. Chrome drew zero outlines
in both modes; WebKit drew one with canvas sampling and zero with explicit
conversion. The partial references support recall only. This clip shows
that matching color handling across engines is insufficient for detection
on a wider conveyor view.

Run `node tests/belts/slam2-proposal-stages.cjs four-frames.rgb` on the RGB
sample pinned in slam2-visible-reference.json to isolate box localization
from mask generation. In frame order 5/35/65/95, the single-scale candidate
stage produced 58/64/70/51 boxes. Best candidate box IoU per labelled instance
was 0.499, 0.021, 0, 0.467, 0.305 and 0. Final multi-scale inference returned
zero boxes on every frame. Supplying the annotated bounding rectangles to
the same mask head yielded six one-to-one mask matches (IoU 0.771–0.869).
These are diagnostic results on a partially annotated scene. They prioritize
improving proposal localization on small cartons. The annotated-box scores
do not represent automatic detection performance.

A causal motion-proposal control can be reproduced with
`node tests/belts/slam2-motion-proposals.cjs clip.webm`. On the same four frames
it compares each sampled RGB pixel with three earlier frames, groups connected
changes, and sends each proposed box through the existing parcel mask head.
It yielded 1/26/11/6 proposals and zero mask matches at IoU 0.5 for the six
labelled appearances. These 44 proposals cannot all be scored as false
positives because only part of the scene was labelled. No motion-only fallback
was enabled in the plugin.

For the panel model, run `node tests/belts/slam2-aspect-proposals.cjs clip.webm`
to compare two overlapping square views covering the full 540 × 304 frame.
Each view keeps the source aspect ratio to rounding. On frames 5/35/65/95
there were 98/109/103/138 single-scale candidate rectangles across both views.
None reached 0.5 IoU against a labelled polygon. After multi-scale inference
and reprojection, zero of six labelled appearances matched the five returned
masks. Tiles may produce duplicates; outputs on unlabelled regions cannot be
classified as errors from these annotations. This experiment runs offline.

#### Small carton composites

Run `python tests/belts/small_carton_mix.py "$MIX" "$SMALL"` on the 136-image
training mix above. It adds 94 composites with a carton of long side 18–46
pixels on a training belt. Use the resulting data.yaml with one CPU epoch
at size 320, batch 8, AdamW lr0=0.00015, warmup_epochs=0, mosaic=0, scale=0,
translate=0 and seed 812. Parent checkpoint SHA-256:
690ae1caa16395650309b3bea1a337fb2ee428bcaf27716260441c81c5f466c0.
At confidence 0.50, square 304 input and network size 640, both parent and
refit matched 1/6 SLAM-2 labels. On 57 empty Heathrow frames detections went
from 177 to 179. Both recordings were excluded from the mix. On 147 Package-Seg
development photos matches went from 342 to 402 of 1,538, unmatched masks
from 139 to 270, and fully matched touching pairs from 25 to 33 of 396.
The comparison covers the whole refit, including the original training photos.

To compare the refit at a development precision floor, run
`calibrate-parcel-masks.py` with `--size 640 --single-pass --min-precision
0.7110187110187111 --thresholds {50..94..2}e-2` in Bash or Zsh. The 23
cutoffs were evaluated only on the 147 development photos. The selected
0.60 cutoff reproduced its precision (74.59%) and recall (20.61%) in a
separate direct inference run. The parent at 0.50 had 71.10% and 22.24%.
With both settings frozen, on 292 Package-Seg test photos (2,389 parcels)
parent/refit matched 783/647 with 271/536 false masks and detected both
members of 121/79 touching pairs out of 1,039. All 25 refit images with
a correct count still had mask errors. On the separate 57 empty Heathrow
frames detections fell from 177 to 88, but square-input SLAM-2 recall
remained 1/6. The development precision floor did not transfer to test.

Use `full-frame-mask-score.cjs DATASET PREDICTIONS OUTPUT --contact-misses`
to classify each touching label once. Matched labels are counted first,
then missed labels with shared-mask evidence, then remaining labels by
their best IoU with any output. On 292 Package-Seg test photos with 1,379
touching labels, the parent at 0.50 matched 391. Of 988 missed labels,
712 had no overlapping output and 39 had shared-mask evidence. The refit
at the frozen 0.60 cutoff matched 321, with 744 misses having no overlap
and 40 having shared-mask evidence. These figures describe output masks
and cannot by themselves locate the internal stage that lost a proposal.
