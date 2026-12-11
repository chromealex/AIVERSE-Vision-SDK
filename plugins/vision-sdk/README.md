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
