const {test} = require('node:test');
const assert = require('node:assert/strict');
const {allowedURL,metrics} = require('../media.js');
test('URLs must be direct HTTPS or local and have no login',()=>{
  for (const u of ['https://example.org/a','http://localhost:9000/x','http://127.0.0.1/x']) assert.ok(allowedURL(u));
  for (const u of ['file:///x','http://example.org','https://user:pass@example.org','javascript:alert(1)','x']) assert.ok(!allowedURL(u));
});
test('rates exclude dropped frames and do not bridge counter resets',()=>{
  const video = {currentTime:5,videoWidth:480,videoHeight:270,buffered:{length:2,start:i=>[0,4][i],end:i=>[2,8][i]},
    getVideoPlaybackQuality:()=>({totalVideoFrames:50,droppedVideoFrames:2})};
  const m = metrics(video,{shown:24},1000);
  assert.equal(m.fps,null);
  assert.equal(metrics(video,{shown:24,now:0},1000).fps,24);
  assert.equal(metrics(video,{shown:80,now:0},1000).fps,null);
  assert.equal(m.buffer,3);
  assert.equal(m.resolution,'480×270');
  video.currentTime = 3;
  assert.equal(metrics(video,null,0).buffer,null);
});
test('unsupported metrics are unavailable',()=>{
  const v = {buffered:{length:0}};
  assert.equal(metrics(v,null,0).dropped,null);
  assert.equal(metrics(v,null,0).fps,null);
});
