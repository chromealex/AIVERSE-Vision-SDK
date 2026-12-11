---
name: aiverse-vision-frames
description: Integrate AIVERSE Vision SDK frame adapters or parcel instance segmentation into a JavaScript, TypeScript or browser application.
---

Use the public package `@aiverse/vision-sdk`. From a Vision checkout build it with `python3 scripts/pack_vision_api.py dist`, then install the resulting tarball in the consuming project. In an installed package read its README for signatures.

For arbitrary model detections use `objectFrame(width, height, objects)`. Preserve user-defined model fields. For corner-coordinate exports convert with `cornerDetections(rows)` first. Use `detectFrame` for a synchronous detector callback.

For built-in parcel inference decode and resize the complete image into interleaved 304 × 304 RGB or RGBA bytes. Call `segmentParcels(pixels, 3)` for RGB or pass 4 for RGBA. Count objects per frame. Use the returned owners raster to render each mask, where zero is background and positive values are one-based indexes into the current frame. Carry the resize transform into any source-video overlay. Validate against a known positive frame and a parcel-negative scene.
