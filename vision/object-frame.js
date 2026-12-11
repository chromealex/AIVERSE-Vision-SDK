// Geometry is in pixels of the input frame. Other fields belong to the model.
function objectFrame(width, height, objects) {
  if (![width, height].every(n => Number.isInteger(n) && n > 0)) {
    throw new RangeError('Expected positive integer frame dimensions');
  }
  if (!Array.isArray(objects)) throw new TypeError('Expected an array of detections');
  for (const {x, y, w, h} of objects) {
    if (![x, y, w, h].every(Number.isFinite) || w <= 0 || h <= 0) {
      throw new RangeError('Invalid object bounds');
    }
  }
  return {width, height, objects};
}

function detectFrame(detector, pixels, width, height) {
  return objectFrame(width, height, detector(pixels, width, height));
}

function cornerDetections(rows) {
  return rows.map(([x, y, right, bottom, score]) => ({
    x, y, w: right - x, h: bottom - y,
    ...(score === undefined ? {} : {score})
  }));
}

if (typeof module !== 'undefined') module.exports = {objectFrame, detectFrame, cornerDetections};
