// Reference masks share a pixel, an edge or a corner on the native raster.
const WIDTH = 304;
function touchingPairs(references) {
  const occupants = new Map(), neighbors = references.map(() => new Set());
  for (const [index, pixels] of references.entries()) {
    for (const pixel of pixels) {
      const row = Math.floor(pixel / WIDTH), column = pixel % WIDTH;
      for (let y = Math.max(0, row - 1); y <= Math.min(WIDTH - 1, row + 1); y++) {
        for (let x = Math.max(0, column - 1); x <= Math.min(WIDTH - 1, column + 1); x++) {
          const earlier = occupants.get(y * WIDTH + x);
          if (earlier) for (const other of earlier) neighbors[index].add(other);
        }
      }
    }
    for (const pixel of pixels) {
      if (!occupants.has(pixel)) occupants.set(pixel, []);
      occupants.get(pixel).push(index);
    }
  }
  return neighbors.flatMap((indices, index) => Array.from(indices, other => [other, index]));
}
function countTouchingPairs(reference, detected, counts) {
  for (const [a, b] of touchingPairs(reference)) {
    if (detected[a] && detected[b]) counts.both++;
    else if (detected[a] || detected[b]) counts.one++;
    else counts.neither++;
  }
}
module.exports = {touchingPairs, countTouchingPairs};
