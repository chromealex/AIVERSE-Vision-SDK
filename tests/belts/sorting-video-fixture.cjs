// Diagnostic color metadata variants of the checksum-pinned sorting clip.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const reference = require('./sorting-demo-reference.json');

function sortingVideo(video, color) {
  const bytes = fs.readFileSync(video);
  assert.equal(createHash('sha256').update(bytes).digest('hex'), reference.sha256);
  if (!color) return video;
  const tags = {bt709:1, smpte170m:6};
  assert.ok(Object.hasOwn(tags,color), 'Expected bt709 or smpte170m');
  const tag = tags[color];
  const folder = fs.mkdtempSync(path.join(os.tmpdir(),'parcel-color-'));
  const output = path.join(folder,color+'.mp4');
  const ffmpeg = args => execFileSync('ffmpeg',['-nostdin','-v','error',...args]);
  try {
    ffmpeg(['-i',video,'-map','0:v:0','-c:v','copy','-bsf:v',
      'h264_metadata=video_full_range_flag=0:colour_primaries='+tag+
      ':transfer_characteristics='+tag+':matrix_coefficients='+tag,
      '-color_range','tv','-colorspace',color,'-color_primaries',color,'-color_trc',color,
      '-movflags','+write_colr',output]);
    const frames = file => ffmpeg(['-i',file,'-map','0:v:0','-fps_mode','passthrough',
      '-pix_fmt','yuv420p','-f','framemd5','-']).toString();
    assert.equal(frames(output),frames(video),'Decoded YUV frames or timestamps changed');
    const info = JSON.parse(execFileSync('ffprobe',['-v','error','-select_streams','v:0',
      '-show_entries','stream=color_range,color_space,color_transfer,color_primaries','-of','json',output]));
    assert.deepEqual(info.streams,[{color_range:'tv',color_space:color,color_transfer:color,color_primaries:color}]);
    return {name:path.basename(output),mimeType:'video/mp4',buffer:fs.readFileSync(output)};
  } finally { fs.rmSync(folder,{recursive:true,force:true}); }
}
module.exports = {sortingVideo};
