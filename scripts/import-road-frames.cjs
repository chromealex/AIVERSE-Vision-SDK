// Convert civil traffic demo exports to the same per-frame records used by Studio.
const {readFileSync} = require('node:fs');
const {objectFrame, cornerDetections} = require('../vision/object-frame');

function roadFrames(frames, width, height) {
  // The source boxes have no individual class labels.
  return frames.map(rows => objectFrame(width, height, cornerDetections('vehicle', rows)));
}

if (require.main === module) {
  const [file, width, height] = process.argv.slice(2);
  const {frames} = JSON.parse(readFileSync(file, 'utf8'));
  process.stdout.write(JSON.stringify(roadFrames(frames, Number(width), Number(height))));
}
module.exports = {roadFrames};
