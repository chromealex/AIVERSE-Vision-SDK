// Canonical detection coordinates are pixels in the detector's input frame.
function objectFrame(width, height, detections) {
  if (![width, height].every(n => Number.isInteger(n) && n > 0)) {
    throw new RangeError('Expected positive integer frame dimensions');
  }
  const counts = new Map();
  const objects = detections.map(detection => {
    const {label, x, y, w, h} = detection;
    if (typeof label !== 'string' || !label.trim()) throw new TypeError('Missing object label');
    if (![x, y, w, h].every(Number.isFinite) || w <= 0 || h <= 0) {
      throw new RangeError('Invalid object bounds');
    }
    counts.set(label, (counts.get(label) || 0) + 1);
    return {...detection};
  });
  return {width, height, objects, counts: Object.fromEntries(counts)};
}

function labeledBoxes(label, boxes) {
  return boxes.map(box => ({...box, label}));
}

function cornerDetections(label, rows) {
  return rows.map(([x, y, right, bottom, score]) => ({
    label, x, y, w: right - x, h: bottom - y,
    ...(score === undefined ? {} : {score})
  }));
}

if (typeof module !== 'undefined') module.exports = {objectFrame, labeledBoxes, cornerDetections};
