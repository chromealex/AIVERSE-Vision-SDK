# Experimental FastSAM carton proposals

Frozen rules for this comparison, before running the evaluation:

- The baseline is the local single-category pilot detector at 640 × 640, confidence ≥0.25, on the full frame. Retain all of its detections, in confidence order, with exactly the original pixel ownership.
- Additional candidates come from FastSAM-s on the whole image at 640 × 640, confidence ≥0.40, suppressed at IoU 0.9. Reduce masks to the evaluation raster of 304 × 304 with area interpolation and a 0.5 threshold.
- A candidate needs independent parcel evidence. Accept a full-frame pilot mask with confidence ≥0.08 or a pilot mask from one of four 60%-wide overlapping corner crops with confidence ≥0.25. Crop inference runs at 320 × 320. Require mask IoU ≥0.50 between the candidate and a supporting pilot mask. Candidate area must be at least 100 pixels and at most 50% of the frame.
- Consider candidates in descending agreement, breaking ties by FastSAM confidence and then output order. Accept only if ≥80% of the candidate is still unowned. Add only its unowned pixels. Each supporting observation can confirm one addition.
- Read image names and pixels during inference. Read annotations only in the separate scoring step. Evaluate baseline and combined masks at one-to-one mask IoU ≥0.50, reporting retention of matched reference instances, newly matched instances, and changes in false positives.
- Use original RGB images for LSCD and Package-Seg, and the prepared RGB rasters for the control recordings. This evaluates individual frames, without temporal smoothing.
