// Each track owns its side and done fields for the lifetime of one counting line.
function observeLineCrossing(track, box, vertical, line) {
  const length = vertical ? box.w : box.h;
  const offset = (vertical ? box.x : box.y) + length / 2 - line;
  const margin = Math.max(2, Math.min(length, Math.sqrt(box.w * box.h)) * 0.1);
  if (!(Math.abs(offset) > margin) || track.done) return false;

  const side = Math.sign(offset);
  if (!track.side) {
    track.side = side;
    return false;
  }
  if (track.side === side) return false;
  track.done = true;
  return true;
}

if (typeof module !== 'undefined') module.exports = {observeLineCrossing};
