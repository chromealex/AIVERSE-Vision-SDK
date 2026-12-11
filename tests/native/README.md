# Native Vision integration and parcel replay

Configure this directory with CMake, pointing `AIVERSE_ROOT` at an engine checkout and `AIVERSE_BUILD` at a matching engine build containing `aiverse_lua` and `aiverse_engine`. Build both test executables and run CTest. The integration test attaches the engine's client UI Lua services to a real Lua VM and checks the asynchronous replies. To exercise a positive RGB frame, set `VISION_POSITIVE_RGB_BASE64` to a file containing its standard base64 payload without newlines.

To replay Package-Seg, unpack the test raster and polygons using `tests/belts/package-seg.py` and `tests/belts/mask-data.py` with the same archive and output directory. Set `D` to that directory.

```sh
build/parcel_rasters < "$D/test.rgb" > parcel-instances.jsonl
node tests/native/score_parcels.cjs "$D" parcel-instances.jsonl
```

Use the same commands for a control or sorting dataset containing 304 × 304 concatenated RGB frames and aligned polygons. Each model update should regenerate the native model constants with `python3 tests/native/generate_parcel_weights.py` before replay.
