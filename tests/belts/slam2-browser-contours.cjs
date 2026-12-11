// Recall only: SLAM-2 reference polygons cover the near conveyor.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {execFileSync}=require('node:child_process');
const {createHash}=require('node:crypto');
const {launchBrowser,openPanel}=require('./parcel-panel-playback.cjs');
const {capture}=require('./sorting-panel-contours.cjs');
const {installNV12Control}=require('./sorting-nv12-control.cjs');
const {raster,evaluate}=require('./mask-metrics.cjs');
const {frames}=require('./slam2-visible-reference.json');

async function main(){
  const [video,panel]=process.argv.slice(2);
  assert.equal(createHash('sha256').update(fs.readFileSync(video)).digest('hex'),
    '688d4ad4f24240153d1b75089f1fbf5480135347472e827ff40b0289e25bf948');
  const media=JSON.parse(execFileSync('ffprobe',['-v','error','-select_streams','v:0',
    '-read_intervals','%+#120','-show_entries','stream=color_space,color_range:frame=best_effort_timestamp_time',
    '-of','json',video]));
  assert.deepEqual(media.streams,[{color_range:'tv',color_space:'bt709'}]);
  const browser=await launchBrowser();
  try{
    const page=await openPanel(await browser.newPage(),panel);
    await page.locator('#beltFile').setInputFiles(video);
    await page.locator('#beltPlay:enabled').waitFor();
    await page.check('#beltMultiSize'); await page.check('#beltMasks'); await page.uncheck('#beltVolume');
    for(const mode of ['canvas','bt709-limited']){
      if(mode==='bt709-limited')await installNV12Control(page,false,'bt709');
      for(const {index,polygons} of frames){
        const pts=i=>Number(media.frames[i].best_effort_timestamp_time);
        const {masks}=await capture(page,(pts(index)+pts(index+1))/2);
        const hits=polygons.map(()=>false);
        evaluate(polygons.map(raster),masks.map(p=>new Set(p)),hits);
        console.log(JSON.stringify({mode,index,contours:masks.length,hits}));
      }
    }
  }finally{await browser.close();}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
