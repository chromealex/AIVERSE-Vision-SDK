// The distribution builder places this entry point after Studio's model functions.
function segmentParcels(pixels, channels = 4) {
  if (!(pixels instanceof Uint8Array || pixels instanceof Uint8ClampedArray)) {
    throw new TypeError('Expected interleaved RGB or RGBA bytes');
  }
  const width = 304, height = 304;
  const objects = multiSizeParcelBoxes(pixels, width, height, channels);
  const owners = parcelMasks(pixels, width, height, objects, channels);
  return {...objectFrame(width, height, objects), owners};
}

function poseCounts(review) {
  if (review?.format !== 'aiverse-pose-review/1' ||
      !Number.isFinite(review.fps) || review.fps <= 0 ||
      !Array.isArray(review.frames) || !review.frames.length) {
    throw new TypeError('Expected a Studio pose review with a frame rate and frame rows');
  }
  return review.frames.map((row, frame) => {
    if (!Array.isArray(row) || ![1, 3].includes(row.length) ||
        !row.every(n => Number.isSafeInteger(n) && n >= 0) ||
        (row.length === 3 && row[1] > Math.min(row[0], row[2]))) {
      throw new TypeError('Invalid pose counts at frame ' + frame);
    }
    const [count, matched, reference] = row;
    return {frame, seconds: frame / review.fps, count,
      ...(row.length === 3 ? {matched, reference} : {})};
  });
}
