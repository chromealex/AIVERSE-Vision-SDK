// Convert xyxy detection exports to the same per-frame records used by Studio.
const {readFileSync} = require('node:fs');
const {objectFrame, cornerDetections} = require('../vision/object-frame');

function importFrames(frames, width, height) {
  return frames.map(frame => {
    if (Array.isArray(frame)) return objectFrame(width, height, cornerDetections(frame));
    return objectFrame(frame.width ?? width, frame.height ?? height, frame.objects);
  });
}

if (require.main === module) {
  const [file, width, height] = process.argv.slice(2);
  const {frames} = JSON.parse(readFileSync(file, 'utf8'));
  process.stdout.write(JSON.stringify(importFrames(frames, Number(width), Number(height))));
}
module.exports = {importFrames};
