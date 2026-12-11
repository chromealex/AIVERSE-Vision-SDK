---
name: aiverse-vision-poses
description: Prepare a local anonymous pose review for the AIVERSE Studio panel and distinguish offline processing from the engine camera registry.
---

For video input use the Vision SDK checkout. Follow `tests/pose/README.txt` for the Python environment, FFmpeg and the pinned model archives. From the checkout run:

```sh
python3 tests/pose/process_video.py input.mp4 /path/to/Runtime output.pose.json
```

Open the resulting review in Studio's pose review panel to inspect the rendered video. For an existing review skip inference. The review's frames are in presentation order. Divide the zero-based frame index by the review FPS for elapsed seconds. Single-value rows contain a count. Annotated triples contain count, matched and reference. Report matched/reference only for annotated rows.

In an engine integration use the Vision plugin's C++ or client UI Lua `cameras.list`, `cameras.setSource` and `cameras.add` calls to manage video references. Pose review generation is currently an offline operation.
