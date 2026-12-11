---
name: aiverse-vision-frames
description: Configure AIVERSE Vision camera sources and run experimental native conveyor parcel segmentation from game C++ or client UI Lua.
---

Install the Vision checkout's `plugins/vision-sdk` directory under the game's `plugins/`, enable `"vision-sdk": {}` in the game.json plugins block, and rebuild. See the installed plugin README for tested calls and reply types.

Use `cameras.list` on startup. A new process already has one empty source with ID `camera-1`. Set its source with `cameras.setSource` and add further entries with `cameras.add`. Use the returned IDs. Source strings are application-owned video references and are held in memory.

From C++ use `aiverse::plugins::call` and check `Result.ok` in the asynchronous callback. From client UI Lua use `plugins.call("vision-sdk", method, args, function(ok, value) ... end)`. Pass nil when calling a method without arguments.

For parcel inference, decode one complete source frame, resize it to 304 × 304, and retain the resize transform. Supply contiguous RGB or RGBA bytes without row padding. In C++ include `ParcelSegmentation.h` from the plugin's `src/` directory and call `aiverse::vision::segmentParcels(pixels, byteCount, channels)`. Read `boxes` and the row-major `owners` mask. Zero is background, and each positive owner is a one-based index into that frame's boxes.

From UI Lua call `parcels.segment` with integer `channels` (3 or 4) and `pixelsBase64` holding the standard padded base64 encoding of the raw raster. Feature-detect this method by handling a failed callback in older builds. Read `objects` and `maskRuns` from the result. A run contains the zero-based linear start offset, pixel count and one-based object index. Runs can cross rows. Apply the saved resize transform when drawing the result on the original frame.

For light cartons with blue printed graphics, the optional supplementary detector accepts a fourth C++ argument of `true` or the UI Lua request field `printedCartons = true`. Use the default mode when benchmarking the original single pass. Both modes return the same frame-local ownership format.

The direct C++ function is synchronous. The engine bridge runs inference on a worker and accepts one frame at a time. Submit the latest video frame after the preceding callback. Handle the busy error if another caller already submitted a frame. WebAssembly needs thread support for bridge inference. Camera registration alone does not decode video. The single-pass native detector is experimental and undercounts crowded conveyor scenes. Use the benchmark and known limitations in the installed plugin README when reporting results.
