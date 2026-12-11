# Native Vision integration and parcel replay

Configure this directory with CMake, pointing `AIVERSE_ROOT` at an engine checkout and `AIVERSE_BUILD` at a matching engine build containing `aiverse_lua` and `aiverse_engine`. Build both test executables and run CTest. The integration test attaches the engine's client UI Lua services to a real Lua VM and checks the asynchronous replies. To exercise a positive RGB frame, set `VISION_POSITIVE_RGB_BASE64` to a file containing its standard base64 payload without newlines.

To replay Package-Seg, unpack the test raster and polygons using `tests/belts/package-seg.py` and `tests/belts/mask-data.py` with the same archive and output directory. Set `D` to that directory.

```sh
build/parcel_rasters < "$D/test.rgb" > parcel-instances.jsonl
node tests/native/score_parcels.cjs "$D" parcel-instances.jsonl
```

Use the same commands for a control or sorting dataset containing 304 × 304 concatenated RGB frames and aligned polygons. Each model update should regenerate the native model constants with `python3 tests/native/generate_parcel_weights.py` before replay.

To open exact native masks in Studio, export the analysis next to a local video. This uses FFmpeg, FFprobe, Python 3.11+ and the native executable above. The exporter checks the frame count and binds the output to the source file digest and presentation timestamps.

```sh
python3 tests/native/export_parcel_video.py sorting.mp4 build/parcel_rasters sorting.mp4.parcels.json
```

Open the source video and its JSON in the parcel section of Vision SDK and enable the mask overlay. To render a shareable review of a constant-rate 4:3 recording, use the existing Playwright exporter. The following example assumes a 30 FPS clip.

```sh
node tests/belts/sorting-video.cjs sorting.mp4 sorting-review.mp4 30
```

For the checked-in model, the 292 Package-Seg test frames produce 423 masks, of which 338 match at IoU ≥ 0.50. The SHA-256 of the LF-terminated `parcel_rasters` JSONL is `49acdb897e929efd4d2dddd2220c5da3f471f0a648c9f084547ce4b35919873d`. Use the same prepared RGB file when comparing compilers. A divergence on the 24 × 24 crop boundary can change the mask without changing its box.

The integration test pauses its worker before the real inference call to exercise overload deterministically. It checks that 15 concurrent requests fail with the busy error, camera metadata remains accessible during that frame, the accepted frame returns once via the game-thread pump, and a subsequent frame is accepted. It also unregisters the plugin with a frame in flight. A separate process-exit check verifies worker teardown without requiring another pump. These tests use no timing threshold to simulate a target frame rate.

For a performance comparison, compile parcel_rasters from both revisions with the same compiler, optimization level and architecture. The replay includes reading the prepared RGB frames, inference and serializing every result. It checks the complete output digest on all six runs and reports the median for each binary.

```sh
python3 tests/native/compare_replay_speed.py before/parcel_rasters after/parcel_rasters "$D/test.rgb"
```

On an Apple M3 Ultra with native arm64 Clang -O3, grouping four output channels in each convolution reduced the median for 292 Package-Seg frames from 7.209 to 4.296 seconds. Boxes and mask runs retained the replay digest above. On the separate 174 empty control frames, both builds returned identical output.
