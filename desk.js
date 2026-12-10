'use strict';
const byId = id => document.getElementById(id);
const message = text => byId('message').textContent = text;
let together = false;
function createChannel(name) {
  const box = byId('channel').content.firstElementChild.cloneNode(true);
  byId('players').append(box);
  const el = selector => box.querySelector(selector);
  el('.name').textContent = 'Source '+name;
  const video = el('video'), record = el('.record');
  const status = text => el('.status').textContent = text;
  let kind = '', fileURL, generation = 0, stats, recorder;
  function reset() {
    generation++;
    together = false;
    if (recorder?.state === 'recording') recorder.stop();
    kind = '';
    video.pause();
    video.srcObject?.getTracks().forEach(t => t.stop());
    video.srcObject = null;
    video.removeAttribute('src');
    video.load();
    if (fileURL) URL.revokeObjectURL(fileURL);
    fileURL = null;
    stats = null;
    el('.empty').hidden = false;
    record.disabled = true;
    el('input[type=file]').value = '';
    el('input[type=url]').value = '';
    status('No source');
    box.querySelectorAll('dd').forEach(cell => cell.textContent = '—');
  }
  function playable() {
    record.disabled = !kind || kind === 'url' || !window.MediaRecorder ||
      (!recorder && (video.paused || (!video.srcObject && !video.captureStream)));
  }
  video.onplaying = () => {
    status(kind === 'url' ? 'Remote playback · recording unavailable' : 'Playing · '+kind);
    playable();
  };
  video.onpause = () => { if (kind) status('Paused'); playable(); };
  video.onerror = () => {
    if (kind) status('Unable to play this source. Check the URL, access and browser codec support.');
    record.disabled = !recorder;
  };
  video.onended = () => {
    if (recorder?.state === 'recording') recorder.stop();
    status('Playback finished');
    if (together) pauseBoth();
  };
  el('.clear').onclick = reset;
  el('input[type=file]').onchange = e => {
    const file = e.target.files[0];
    if (!file) return;
    reset();
    kind = 'file';
    fileURL = URL.createObjectURL(file);
    video.src = fileURL;
    el('.empty').hidden = true;
    status('Local video · press play');
  };
  el('form').onsubmit = e => {
    e.preventDefault();
    const url = el('input[type=url]').value;
    if (!allowedURL(url)) return status('Use HTTPS or a localhost URL without embedded credentials.');
    reset();
    kind = 'url';
    video.src = url;
    el('.empty').hidden = true;
    status('Loading remote media…');
    video.play().catch(() => { if (kind === 'url') status('Check the URL and format, or press play.'); });
  };
  el('.camera').onclick = async () => {
    reset();
    const id = generation;
    status('Waiting for camera permission…');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({video:true,audio:false});
      if (id !== generation) return stream.getTracks().forEach(t => t.stop());
      kind = 'webcam';
      video.srcObject = stream;
      stream.getVideoTracks()[0].onended = () => { if (id === generation) reset(); };
      el('.empty').hidden = true;
      await video.play();
    } catch {
      if (id === generation) { reset(); status('Camera unavailable. Check permissions and secure context.'); }
    }
  };
  record.onclick = () => {
    if (recorder) { if (recorder.state === 'recording') recorder.stop(); return; }
    try {
      const source = video.srcObject || video.captureStream();
      const stream = new MediaStream(source.getVideoTracks());
      const rec = new MediaRecorder(stream);
      const chunks = [];
      let bytes = 0;
      rec.ondataavailable = e => {
        if (e.data.size) { chunks.push(e.data); bytes += e.data.size; }
        if (bytes >= 100*1024*1024 && rec.state === 'recording') rec.stop();
      };
      rec.onerror = () => status('Recording interrupted. Verify the saved clip.');
      rec.onstop = () => {
        clearTimeout(limit);
        if (bytes) {
          const link = document.createElement('a');
          link.href = URL.createObjectURL(new Blob(chunks,{type:rec.mimeType}));
          link.download = 'vision-'+name+'-'+Date.now()+(rec.mimeType.includes('mp4')?'.mp4':'.webm');
          link.textContent = 'Save clip · '+(bytes/1048576).toFixed(2)+' MB · video only';
          el('.saved').append(link);
        } else status('No video data recorded.');
        recorder = null;
        record.textContent = 'Record';
        record.classList.remove('active');
        playable();
      };
      rec.start(1000);
      const limit = setTimeout(() => { if (rec.state === 'recording') rec.stop(); },60000);
      recorder = rec;
      record.classList.add('active');
      record.textContent = 'Stop recording';
    } catch { status('Recording unavailable for this source or browser.'); }
  };
  function sample() {
    if (!kind) return;
    stats = metrics(video,stats,performance.now());
    const values = [stats.resolution,stats.fps,stats.dropped,stats.buffer == null ? null : stats.buffer+' s'];
    box.querySelectorAll('dd').forEach((cell,i) => cell.textContent = values[i] ?? '—');
  }
  return {video, reset, sample, isFile:()=>kind==='file' && video.readyState>=1,
    report:()=>({source:name,kind:kind || 'empty',time:video.currentTime,metrics:stats ?? null})};
}
const channels = ['A','B'].map(createChannel);
const [a,b] = channels.map(c=>c.video);
const ready = () => channels.every(c=>c.isFile());
function pauseBoth() {
  together = false;
  a.pause(); b.pause();
}
byId('play').onclick = async () => {
  if (!ready()) return;
  if (a.ended || b.ended || a.currentTime >= b.duration) a.currentTime = 0;
  b.currentTime = a.currentTime;
  b.playbackRate = a.playbackRate;
  together = true;
  try { await Promise.all([a.play(),b.play()]); }
  catch { pauseBoth(); message('Could not start both files. Verify codec support.'); }
};
byId('pause').onclick = pauseBoth;
byId('reset').onclick = () => { pauseBoth(); a.currentTime = b.currentTime = 0; };
function refresh() {
  const files = ready();
  for (const id of ['play','pause','reset','linked']) byId(id).disabled = !files;
  if (files && together && (a.paused || b.paused)) pauseBoth();
  const delta = b.currentTime - a.currentTime;
  byId('drift').textContent = files ? 'B − A  '+Math.round(delta*1000)+' ms' : '';
  if (files && together && byId('linked').checked && !a.seeking && !b.seeking) {
    b.playbackRate = a.playbackRate;
    if (Math.abs(delta) > .15) b.currentTime = Math.min(a.currentTime,b.duration);
  }
  if (files !== refresh.last) {
    message(files ? 'Play both uses A as the reference clock. Save clips before closing the page.' :
      'Load two local videos to enable shared playback. Save clips before closing the page.');
    refresh.last = files;
  }
}
refresh();
setInterval(refresh,250);
setInterval(()=>channels.forEach(c=>c.sample()),1000);
byId('report').onclick = () => {
  const data = {version:1,created:new Date().toISOString(),channels:channels.map(c=>c.report())};
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
  link.download = 'vision-diagnostics.json';
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),30000);
};
window.addEventListener('pagehide',()=>channels.forEach(c=>c.reset()));
