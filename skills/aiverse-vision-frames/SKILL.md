---
name: aiverse-vision-frames
description: Configure video source entries in the AIVERSE Vision engine plugin from C++ game code or UI Lua.
---

Install the Vision checkout's `plugins/vision-sdk` directory under the game's `plugins/`, enable `"vision-sdk": {}` in the game.json plugins block, and rebuild. See the installed plugin README for tested calls and reply types.

Use `cameras.list` on startup. A new process already has one empty source with ID `camera-1`. Set its source with `cameras.setSource` and add further entries with `cameras.add`. Use the returned IDs. Source strings are application-owned video references and are held in memory.

From C++ use `aiverse::plugins::call` and check `Result.ok` in the asynchronous callback. From client UI Lua use `plugins.call("vision-sdk", method, args, function(ok, value) ... end)`. Pass nil when calling a method without arguments.

The current native methods manage source metadata. Run parcel segmentation in the Studio review workflow when a task requires pixel inference.
