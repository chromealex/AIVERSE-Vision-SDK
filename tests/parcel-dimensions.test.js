const test = require('node:test');
const assert = require('node:assert/strict');
const {calibrateParcelDimensions:calibrate, measureParcelDimensions:measure} =
  require('../warehouse/parcel-dimensions.js');

// Synthetic pinhole camera. No recorded depth or physical reference was supplied.
const view = {width:1600,height:1000,cameraId:'synthetic-belt',origin:'synthetic',
  rectifiedOverhead:true,depthResolutionMm:1};
const board = {...view,id:'board',rectPx:[100,100,500,300],xMm:400,yMm:250,
  beltDepthMm:[1000,999,1000,1001,1000]};
const check = {...view,id:'check',lengthMm:200,widthMm:100,heightMm:200,
  topCornersPx:[[400,300],[650,300],[650,400],[400,400]],topDepthMm:[800,801,799,800,800]};
const result = calibrate(view,board,check);
const c = result.calibration;
const reject = (r,reason) => assert.deepEqual(r,{ok:false,reason});

test('synthetic board and independent check recover different pixel scales', () => {
  assert.equal(result.ok,true);
  assert.deepEqual(result.referenceErrorMm,{lengthMm:0,widthMm:0,heightMm:0});
  assert.equal(c.scaleX,1);
  assert.equal(c.scaleY,1.25);
  assert.ok(Object.isFrozen(c));
});

test('synthetic third carton compensates top-face perspective, rotation and winding', () => {
  // 300 x 150 mm, z=750, rotated with cos=0.8 and sin=0.6. fx=1000, fy=800.
  const corners = [[700,250],[1020,442],[900,570],[580,378]];
  for (const topCornersPx of [corners,[...corners].reverse(),[...corners.slice(1),corners[0]]]) {
    const sample = {...view,topCornersPx,topDepthMm:[751,750,749,750,751,749]};
    assert.deepEqual(measure(c,sample),{ok:true,origin:'synthetic',lengthMm:300,
      widthMm:150,heightMm:250,topDepthMm:750});
  }
});

test('calibration requires a separate known reference and rejects wrong scales', () => {
  for (const x of [undefined,{...check,id:board.id},{...check,widthMm:NaN}]) {
    reject(calibrate(view,board,x),'independent-check-required');
  }
  for (const field of ['lengthMm','widthMm','heightMm']) {
    reject(calibrate(view,board,{...check,[field]:check[field]*1.05}),'reference-out-of-tolerance');
  }
  reject(calibrate(view,{...board,xMm:450},check),'reference-out-of-tolerance');
  reject(calibrate(view,{...board,rectPx:[0,1,400,200]},check),'invalid-board');
  reject(calibrate({...view,rectifiedOverhead:false},board,check),'invalid-view');
});

test('a detector rectangle, absent depth, outliers or unresolved height yield no numbers', () => {
  reject(measure(c,{...view,x:5,y:5,w:60,h:80}),'incomplete-top-face');
  for (const samples of [undefined,[],[800,800,800,800],[0,800,800,800,800],
    [800,800,800,800,1000],[NaN,800,800,800,800],new Array(5)]) {
    reject(measure(c,{...check,topDepthMm:samples}),'missing-or-unstable-top-depth');
    reject(calibrate(view,{...board,beltDepthMm:samples},check),'missing-or-unstable-belt-depth');
  }
  for (const z of [999,1000,1050]) {
    reject(measure(c,{...check,topDepthMm:Array(5).fill(z)}),'unresolved-height');
  }
});

test('no reuse across provenance, camera, crop resolution or unverified copies', () => {
  for (const key of [null,undefined,{},structuredClone(c)]) reject(measure(key,check),'calibration-required');
  for (const change of [{cameraId:'other'},{width:800},{height:500},{origin:'measured'},{rectifiedOverhead:false},{depthResolutionMm:2}]) {
    reject(measure(c,{...check,...change}),'view-mismatch');
    reject(calibrate(view,board,{...check,...change}),'view-mismatch');
  }
});

test('clipped, self-intersecting, degenerate and nonrectangular faces are refused', () => {
  const [a,b,d,e] = check.topCornersPx;
  for (const topCornersPx of [[a,b,d],[a,b,d,[0,400]],[a,b,d,[400,NaN]],new Array(4)]) {
    reject(measure(c,{...check,topCornersPx}),'incomplete-top-face');
  }
  for (const topCornersPx of [[a,b,b,e],[a,d,b,e],[a,b,d,[470,390]]]) {
    reject(measure(c,{...check,topCornersPx}),'invalid-top-geometry');
  }
});

test('synthetic sensor data preserves nonzero held-out residuals in mm', () => {
  const noisy = {...check,topDepthMm:new Uint16Array([801,802,803,802,802])};
  const verified = calibrate(view,board,noisy);
  assert.equal(verified.ok,true);
  assert.deepEqual(verified.referenceErrorMm,{lengthMm:.5,widthMm:.25,heightMm:2});
  assert.equal(measure(verified.calibration,noisy).topDepthMm,802);
  reject(measure(c,{...noisy,topDepthMm:new DataView(new ArrayBuffer(16))}),
    'missing-or-unstable-top-depth');
});
