'use strict';
// Derived from browser playback counters. No decoded pixels are read.
function metrics(v, before, now) {
  const q = v.getVideoPlaybackQuality?.();
  const shown = q ? q.totalVideoFrames - q.droppedVideoFrames : null;
  const elapsed = before ? now - before.now : 0;
  const fps = shown !== null && before?.shown != null && elapsed > 0 && shown >= before.shown
    ? Math.round((shown - before.shown) * 10000 / elapsed) / 10 : null;
  let buffer = null;
  const ranges = v.buffered;
  for (let i = 0; i < ranges.length; ++i) {
    if (ranges.start(i) <= v.currentTime && ranges.end(i) >= v.currentTime)
      buffer = Math.round((ranges.end(i) - v.currentTime) * 100) / 100;
  }
  return {now, shown, fps, dropped:q?.droppedVideoFrames ?? null, buffer,
    resolution:v.videoWidth ? v.videoWidth+'×'+v.videoHeight : null};
}
function allowedURL(value) {
  try {
    const u = new URL(value);
    return !u.username && !u.password && (u.protocol === 'https:' ||
      (u.protocol === 'http:' && ['localhost','127.0.0.1','[::1]'].includes(u.hostname)));
  } catch { return false; }
}
if (typeof module !== 'undefined') module.exports = {metrics, allowedURL};
