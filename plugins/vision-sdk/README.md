# Vision SDK for AIVERSE

Copy this directory into your game project as `plugins/vision-sdk/`, add `"vision-sdk": {}` to the `plugins` object in `game.json`, and rebuild the game with aiversebuild. The native source compiles into the game. The same registry serves game C++ and the client UI Lua state.

A new game process starts with one entry, `{"id":"camera-1","source":""}`. The registry stores source identifiers in memory. The caller supplies and opens its video sources. The runtime registry and the Studio review panel currently have separate session state.

| Method | Arguments | Reply |
| --- | --- | --- |
| `cameras.list` | none | Array of entries in creation order |
| `cameras.add` | optional string `source` | New entry with a stable generated ID |
| `cameras.setSource` | string `id`, string `source` | Updated entry |

In C++, replies arrive on the game thread on a later pump. Check `result.ok` before using the JSON reply.

```cpp
#include "engine/platform/Plugins.h"

void connectConveyorCamera(aiverse::plugins::Callback done) {
    aiverse::plugins::call("vision-sdk", "cameras.setSource",
        R"({"id":"camera-1","source":"conveyor.mp4"})", done);
}
```

In UI Lua, query the existing entry before adding another source. A failed call passes an error string to the callback.

```lua
assert(plugins.available("vision-sdk"))
plugins.call("vision-sdk", "cameras.list", nil, function(ok, cameras)
    assert(ok, cameras)
    print(cameras[1].id)
end)
plugins.call("vision-sdk", "cameras.add", {source = "loading-bay.mp4"}, function(ok, camera)
    assert(ok, camera)
    print(camera.id)
end)
```

From a Vision SDK source checkout, run `python3 scripts/native_package.py` to build the runtime ZIP. Extract that ZIP into your game's `plugins/` directory.

## Experimental conveyor parcel masks

Resize a complete RGB or RGBA video frame to 304 × 304 and retain the transform for drawing masks on the source frame. With C++ frame buffers, include `ParcelSegmentation.h` from the plugin's `src/` directory and call `aiverse::vision::segmentParcels(pixels, byteCount, channels)`. This synchronous function returns `boxes` in raster pixels and a row-major `owners` raster with a zero background and one-based box indices.

The engine bridge method `parcels.segment` takes integer `channels` (3 or 4) and `pixelsBase64` (standard padded base64 of the raw interleaved pixels). The bridge copies the request (maximum 1 MiB) and runs decoding and inference on a background worker. It accepts one frame at a time. While that frame is running, further calls return the error `Parcel inference busy` through their callbacks. For live video, submit the latest frame after the preceding callback. Camera registry methods remain available. Accepted frames complete even if the plugin is unregistered, provided the engine continues pumping callbacks. A WebAssembly build needs thread support for this bridge method. The engine delivers callbacks on the game thread during a later pump. The result contains `width`, `height`, `objects` and `maskRuns`. Each object has pixel coordinates `x,y,w,h`. Each run is `[start,length,owner]` with a zero-based linear pixel offset and one-based object index. Runs can cross rows. Unlisted pixels are background. IDs are local to the current frame.

```lua
plugins.call("vision-sdk", "parcels.segment", {
    channels = 3,
    pixelsBase64 = frameRGBBase64
}, function(ok, frame)
    if ok then print(#frame.objects, #frame.maskRuns) else print(frame) end
end)
```

For conveyors with light cartons carrying blue printed graphics, enable the optional supplementary detector by passing `true` as a fourth argument to `segmentParcels`, or include `printedCartons = true` in the Lua request table. The supplement checks additional pixel masks against the original instances and validates each disjoint crop with four reflected views. Both models run locally within the plugin. The default is the original single pass.

On 34 manually reviewed frames from two fixed sorting recordings, the optional mode matched 37 of 148 visible cartons versus 8 in the default mode. Each mode returned one unmatched mask. The optional mode still undercounts dense piles and did not fully separate any annotated touching pair on these two recordings.

The default path uses the dense detector's single 224-pixel pass, its texture gate, foreground-core filtering and the 24-pixel mask model. It uses bilinear mask interpolation with exclusive foreground assignment. Studio's multi-scale proposal recovery and boundary refinements are separate processing steps.

| Regression sample | Frames | Reference parcels | Predicted | Masks matched at IoU ≥ 0.50 |
| --- | ---: | ---: | ---: | ---: |
| Package-Seg test | 292 | 2,389 | 423 | 338 |
| Two overhead sorting clips (file-004 and file-005) | 6 | 22 | 2 | 2 |
| Empty control frames | 174 | 0 | 0 | 0 |

On the Package-Seg replay, mask precision was 79.9% and recall was 14.1%. Crowded scenes remain undercounted.
