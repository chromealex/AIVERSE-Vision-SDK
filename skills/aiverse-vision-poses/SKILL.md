---
name: aiverse-vision-poses
description: Produce local anonymous pose reviews from shop or warehouse videos with AIVERSE Vision SDK and read the review counts in JavaScript.
---

For video input use the Vision SDK source checkout. Read `tests/pose/README.txt` for the supported Python environment, FFmpeg and the pinned RTMO and RTM model archives. From the checkout run:

```sh
python3 tests/pose/process_video.py input.mp4 /path/to/Runtime output.pose.json
```

The exporter returns a Studio-compatible review containing a rendered skeleton video and counts in presentation order. Open it in Studio's pose review panel to check the video. For an existing review skip inference. Parse the JSON and call `poseCounts(review)` from `@aiverse/vision-sdk`. Use the timestamps returned from the review's own FPS. Each count describes one frame. Matched and reference counts exist only in annotated rows. When reporting accuracy, use matched/reference from annotated frames and count false detections separately.
