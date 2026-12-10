// Metric dimensions for rigid, flat-topped cartons resting on a flat conveyor.
// Requires a fixed, rectified pinhole view normal to the belt. Depth samples
// are registered axial Z in mm from distinct interior pixels of the indicated
// surface. A whole-object detector rectangle is NOT a top-face measurement.
// The caller supplies acquisition provenance; this module cannot authenticate it.
const parcelDimensions = (() => {
  const calibrated = new WeakSet();
  const fail = reason => ({ok:false, reason});
  const positive = n => Number.isFinite(n) && n > 0;
  const id = s => typeof s === 'string' && s.trim().length > 0;
  const sameView = (a,b) => a && a.cameraId === b.cameraId && a.width === b.width &&
    a.height === b.height && a.origin === b.origin && a.rectifiedOverhead === true &&
    a.depthResolutionMm === b.depthResolutionMm;

  // Reject mixed surfaces and zero/saturated pixels rather than relying on
  // a mean that could put a parcel halfway between the belt and its top.
  function depth(samples) {
    if (!(Array.isArray(samples) || (ArrayBuffer.isView(samples) && Number.isInteger(samples.length))) ||
        samples.length < 5 || !Array.from(samples).every(positive)) return null;
    const z = [...samples].sort((a,b) => a-b);
    const mid = Math.floor(z.length/2);
    const mm = z.length%2 ? z[mid] : (z[mid-1]+z[mid])/2;
    const spread = z[z.length-1]-z[0];
    return spread <= mm*.01 ? {mm,spread} : null;
  }

  function visible(points, view) {
    return Array.isArray(points) && points.length === 4 && Array.from(points).every(p =>
      Array.isArray(p) && p.length === 2 && positive(p[0]) && positive(p[1]) &&
      p[0] < view.width-1 && p[1] < view.height-1);
  }

  // Corners must follow the perimeter, in either direction. A rectangular
  // top must stay rectangular after compensating for unequal x/y pixel scales.
  function sides(points, sx, sy) {
    const edges = points.map(([x,y],i) => {
      const [u,v] = points[(i+1)%4];
      return [(u-x)*sx,(v-y)*sy];
    });
    const lengths = edges.map(([x,y]) => Math.hypot(x,y));
    if (!lengths.every(positive)) return null;
    let sign;
    for (let i=0;i<4;i++) {
      const j = (i+1)%4, [x,y] = edges[i], [u,v] = edges[j];
      const turn = Math.sign(x*v-y*u);
      if (!turn || (i && turn !== sign) || Math.abs(x*u+y*v) > .035*lengths[i]*lengths[j]) return null;
      if (Math.abs(lengths[i]-lengths[(i+2)%4]) > .03*lengths[i]) return null;
      sign = turn;
    }
    const a = (lengths[0]+lengths[2])/2, b = (lengths[1]+lengths[3])/2;
    return {lengthMm:Math.max(a,b), widthMm:Math.min(a,b)};
  }

  function measure(c, sample) {
    if (!sameView(sample,c)) return fail('view-mismatch');
    if (!visible(sample.topCornersPx,c)) return fail('incomplete-top-face');
    const top = depth(sample.topDepthMm);
    if (!top) return fail('missing-or-unstable-top-depth');
    const heightMm = c.beltDepthMm-top.mm;
    if (heightMm <= Math.max(c.depthResolutionMm, c.beltSpreadMm+top.spread)) {
      return fail('unresolved-height');
    }
    // Project the belt-plane scale to the nearer top face before measuring.
    const ratio = top.mm/c.beltDepthMm;
    const dims = sides(sample.topCornersPx,c.scaleX*ratio,c.scaleY*ratio);
    if (!dims || !positive(dims.lengthMm) || !positive(dims.widthMm)) return fail('invalid-top-geometry');
    return {ok:true, origin:c.origin, ...dims, heightMm, topDepthMm:top.mm};
  }

  // board.rectPx is [left, top, right, bottom] of an axis-aligned board
  // on the belt. board.xMm/yMm are known extents along the image axes.
  // check is a separate known carton with the same fields as a sample plus
  // id, lengthMm (longest side), widthMm and heightMm. Do not fit on check.
  function calibrateParcelDimensions(view,board,check) {
    if (!view || !id(view.cameraId) || !['synthetic','measured'].includes(view.origin) ||
        view.rectifiedOverhead !== true || !positive(view.depthResolutionMm) ||
        ![view.width,view.height].every(n => Number.isSafeInteger(n) && n > 2)) {
      return fail('invalid-view');
    }
    if (!sameView(board,view) || !id(board.id) || !positive(board.xMm) || !positive(board.yMm) ||
        !Array.isArray(board.rectPx) || board.rectPx.length!==4) return fail('invalid-board');
    const [l,t,r,b] = board.rectPx;
    if (!visible([[l,t],[r,t],[r,b],[l,b]],view) || r<=l || b<=t) return fail('invalid-board');
    const belt = depth(board.beltDepthMm);
    if (!belt) return fail('missing-or-unstable-belt-depth');
    const keys = ['lengthMm','widthMm','heightMm'];
    if (!check || !id(check.id) || check.id===board.id || !keys.every(k => positive(check[k])) ||
        check.lengthMm<check.widthMm) return fail('independent-check-required');
    const c = {cameraId:view.cameraId, origin:view.origin, rectifiedOverhead:true, width:view.width, height:view.height,
      depthResolutionMm:view.depthResolutionMm, beltDepthMm:belt.mm, beltSpreadMm:belt.spread,
      scaleX:board.xMm/(r-l), scaleY:board.yMm/(b-t)};
    const test = measure(c,check);
    if (!test.ok) return test;
    const referenceErrorMm = Object.fromEntries(keys.map(k => [k,Math.abs(test[k]-check[k])]));
    if (keys.some(k => referenceErrorMm[k] > .03*check[k])) return fail('reference-out-of-tolerance');
    calibrated.add(c);
    return {ok:true, calibration:Object.freeze(c), referenceErrorMm};
  }

  function measureParcelDimensions(calibration,sample) {
    if (!calibrated.has(calibration)) return fail('calibration-required');
    return measure(calibration,sample);
  }
  return {calibrateParcelDimensions, measureParcelDimensions};
})();
if (typeof module !== 'undefined') module.exports = parcelDimensions;
