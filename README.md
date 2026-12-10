# AIVERSE Vision SDK · Warehouse and Media Desk

Open **warehouse.html** for the warehouse demo or **index.html** for the standalone Media Desk in desktop Chrome. The standalone preview requires no build, analytics service or account. The Studio integration branch packages the same warehouse panel for Plugin Manager.

## Warehouse demo

**Simulation SDK sample** loads the bundled synthetic series from `warehouse/aisle_load.csv`. **Import CSV** accepts up to 32 KiB of plain CSV with header `minute,A,B,C,D` and 8–60 data rows. Minutes start at zero and increase by one. Each aisle holds 0–10 occupied robot spaces. **Default series** restores the original example.

The dashboard extrapolates the last three minutes of change two minutes forward. Amber indicates projected occupancy of 80% or higher. Compare the earlier forecast with the current count to see where this simple estimate misses.

In **3D layout**, select a local overhead video, pause and choose **Use paused frame**. Click opposite corners to mark each rack or aisle. Draw aisles in A–D order. The schematic uses illustrative heights and has no perspective correction or metric scale. The video is only a tracing reference. Occupancy comes from the selected series. The page does not infer positions or counts from video. Reloading discards edits.

Run `python3 package.py` after changing the source files to rebuild the self-contained warehouse page. Open **Media desk** there to use its embedded player, or open **index.html** for webcam support.

## Work with video

1. Open a local video in each pane. Native controls work independently. **Play both** aligns the second file to the first file's position and playback rate. **Pause both** and **Rewind both** affect both local files.
2. With sync enabled, the desk checks the playback clocks every 250 ms and seeks B when drift exceeds 150 ms. This is approximate playback alignment, not frame-accurate synchronization. Live inputs and network URLs do not support shared controls.
3. **Webcam** requests video only. Use **Clear** to release the device. If a browser disallows camera access from a file, serve the repository on localhost using the command below.
4. **Open URL** accepts a direct browser-playable HTTPS media resource or a localhost HTTP resource. A request goes to the supplied host. No proxy, RTSP conversion or separate adaptive streaming client is included. Only open trusted URLs. Browser codec support and operating system settings determine hardware acceleration.
5. While a local video or webcam is playing, press **Record**, then **Stop recording** and **Save clip**. Save before closing the page. Video-only clips are kept in memory, with automatic stop at 60 seconds or approximately 100 MiB per clip. Browsers must support MediaRecorder and, for files, captureStream. Remote URL recording is disabled.

## Diagnostics

**Save diagnostics** downloads the latest snapshot as JSON without filenames or URLs. Resolution is the native video size. FPS is the change in total minus dropped frames per second over the last sampling interval. Dropped frames are cumulative browser counters. Buffer measures remaining playable seconds within the current buffered range. It does not measure transport latency. Missing metrics show a dash. Background tabs can throttle sampling.

This preview concerns playback and media quality only. It does not analyze image content or predict motion.

## Local server and checks

Run these commands from the repository root. The optional server binds to loopback only.

```sh
python3 -m http.server 8090 --bind 127.0.0.1
```

Open http://127.0.0.1:8090/ in Chrome. To test, use Node.js 22, Chrome, Playwright and FFmpeg. The browser test uses a fake camera, synthetic color bars and an intercepted media URL. No real device or third-party media server is required.

```sh
node --test tests/*.test.js
npm install --no-save --package-lock=false playwright
ffmpeg -f lavfi -i testsrc2=size=480x270:rate=25 -t 9 -c:v libx264 -pix_fmt yuv420p demo.mp4
node tests/browser.cjs demo.mp4
node tests/warehouse-browser.cjs demo.mp4
```

## Warehouse 3D (0.4)

Open Warehouse-3D.html directly in a WebGL 2 browser. In the Plugin Manager panel use Warehouse 3D. Orbit, zoom, pan or switch between the reference, overhead, aisle, interior, pallet and floor cameras. Back to data returns to the occupancy dashboard. The four rack rows and seven robots are a hand-authored interpretation of the warehouse concept, not a reconstruction or a live feed. Robot placement is illustrative. The manual floor tracing tool and synthetic occupancy counts stay independent.

Run npm ci, npm run build and npm run model to regenerate the offline HTML and the GLB with baked geometry and vertex colors. Run node tests/warehouse-model.mjs to reload the exported mesh. With Playwright and Chrome installed, node tests/model-browser.cjs checks the standalone viewer and the sandboxed panel.

### Lighting

The WebGL viewer uses a directional shadow map, environment lighting, Three.js SAOPass with bilateral blur, and a separate mirrored camera with roughness-dependent mip filtering for matte concrete. Both SAO and Floor reflections default to on. The viewer redraws on demand. These renderer effects are not baked into the portable GLB. The native AIVERSE renderer is unchanged.

### Warehouse materials and daylight

Floor detail brings the camera down to the concrete surface. World-space abrasion, fine cuts, wheel wear and aggregate vary the color, roughness and normal of the floor. The light source and the actual openings in the wall and door geometry determine daylight. Sun angle rotates the light and Close shutters turns the glazed openings opaque for comparison. No window pattern or fixed contact shadows are painted onto the floor. The GLB contains the detailed geometry and base materials. The procedural finishes, SAO, shadows and reflected camera run in the interactive viewer.


The closed roof and twelve ceiling lights remain in the shadow, reflection and room illumination captures even when Show roof is off. Ceiling lights switches the fixtures independently. Indirect light controls the prefiltered room probe. Floor stripes are baked into a 4096 × 3072 texture shared with the GLB.

The interactive concrete finish uses [Smooth Concrete Floor](https://polyhaven.com/a/smooth_concrete_floor) by Dimitrios Savva, Poly Haven (CC0). The 1K diffuse, OpenGL normal and roughness maps are stored as WebP in warehouse/textures and embedded in each offline HTML file. The shader blends two orientations and uses neutral gray tones. The GLB uses a simpler matte material with the same markings.

### Media checks

For local playback, pausing and tracing tests, download a clip from Wikimedia Commons and pass its path to `node tests/warehouse-browser.cjs`. These recordings by Marc Auledas Noguera (Auledas) are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

- [Fanuc sorting robot, original 1080p](https://commons.wikimedia.org/wiki/File:Fanuc_robot_sorting_in_BRS2_Amazon_fulfilment_centre_in_Swindon.webm)
- [SICK measuring gate, 480p](https://commons.wikimedia.org/wiki/File:SICK_measuring_gate_at_BRS2_Amazon_fulfilment_centre_in_Swindon.webm)
- [SLAM labeling machine, 480p](https://commons.wikimedia.org/wiki/File:SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_01.webm)

For forecast evaluation, import either `warehouse.csv` or `warehouse_staffed.csv` from the Simulation SDK examples. The history table compares the mean absolute error of completed two-minute forecasts against using the latest available count. Video playback and forecast evaluation use independent inputs.

## Conveyor demo (0.4.1)

Open **Parcel counter** in warehouse.html in current desktop Chrome. Select the matching BRS2 camera, then open a local clip. The names SLAM.webm, SICK.webm and Fanuc.webm select the corresponding profile automatically. Choose the profile before opening a file with a different name. The live overlay is computed from camera-specific belt regions and packaging colors on each displayed frame. Labels refer to the entry, work area and exit. They cannot establish a successful scan or a completed sort.

The counter reports visible parcels in the calibrated portion of the current frame. It does not accumulate unique items or supply the aisle occupancy forecast. Changing viewpoints, glare, overlapping mailers, red work lights and narrow parcels can cause incorrect counts. Use the three sources above with their original framing.

For an offline demonstration with the three clips embedded, place the original samples in a directory under the short names above. Create a smaller Fanuc playback copy and build the local demo with the following commands.

```sh
ffmpeg -i samples/Fanuc.webm -vf scale=960:540 -c:v libx264 -preset veryfast -crf 20 -an -movflags +faststart samples/Fanuc.mp4
python3 parcel_demo.py samples samples/Fanuc.mp4
node tests/parcels-browser.cjs samples
node tests/check-belts.cjs samples
```

The Chrome test exercises playback, seeking, toggling overlays and local imports. The FFmpeg comparison processes 3,079 original frames. Manual counts matched on 11 of 12 calibration frames and 7 of 12 additional frames from the same clips. Across these 24 frames, the mean absolute count error was 0.375 parcels. Matching counts do not verify box placement. The sample is too small to estimate production accuracy.
