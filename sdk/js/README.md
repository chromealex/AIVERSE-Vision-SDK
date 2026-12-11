# AIVERSE Vision API

Install a downloaded distribution with `npm install ./aiverse-vision-sdk-0.1.0.tgz`. To build it from the Vision SDK checkout, run `python3 scripts/pack_vision_api.py dist`. The package includes ESM, CommonJS, TypeScript declarations and the built-in parcel model. The ESM entry also runs directly as a browser module.

```js
import {segmentParcels, objectFrame, cornerDetections, poseCounts} from '@aiverse/vision-sdk';

const input = new Uint8Array(304 * 304 * 3);
const {objects, owners} = segmentParcels(input, 3);
console.log(objects.length, owners[100 * 304 + 80]);

const frame = objectFrame(1280, 720, cornerDetections([[25, 30, 95, 120, 0.9]]));
console.log(frame.objects[0].w); // 70 pixels
```

| Call | Contract |
| --- | --- |
| `segmentParcels(pixels, channels = 4)` | Synchronous full-frame parcel inference. Supply exactly 304 × 304 interleaved RGB or RGBA bytes in row-major order. The returned rectangles are in that raster. Pixel owner 0 is background and owner n refers to objects[n − 1] in this frame. |
| `objectFrame(width, height, objects)` | Check frame dimensions and object rectangles. Model-defined fields are preserved. Coordinates and extents are in pixels. |
| `detectFrame(detector, pixels, width, height)` | Run a synchronous caller-supplied detector and validate its object array using objectFrame. |
| `cornerDetections(rows)` | Convert [left, top, right, bottom, optionalScore] into x, y, w, h rectangles. Pass the result through objectFrame for validation. |
| `poseCounts(review)` | Read per-frame counts and timestamps in seconds from a parsed aiverse-pose-review/1 payload. Annotated rows also return matched and reference. This reads count metadata only. Open the full review in Studio for video integrity checks and playback. |

Decode video upstream. If resizing or padding a frame, apply the inverse transform when drawing the returned rectangles or mask on the source. Detector scores are model outputs and can fall outside [0,1]. Validate parcel counts on representative footage, especially adjacent boxes and conveyor equipment.

The bundled Codex skills are in `node_modules/@aiverse/vision-sdk/skills/`. Copy each skill directory into your project's `.agents/skills/` to make it available to collaborators.
