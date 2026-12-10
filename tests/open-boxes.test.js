const test=require('node:test');
const assert=require('node:assert/strict');
const {unpack}=require('./belts/open-boxes.cjs');
const rows=require('./belts/open-boxes.json');

test('Frozen Open Images box photos use distinct IDs and attributed masks',()=>{
  assert.equal(new Set(rows.map(r=>r.ImageID)).size,14);
  assert.equal(new Set(rows.map(r=>r.sha256)).size,14);
  assert.equal(rows.reduce((n,r)=>n+Object.keys(r.masks).length,0),50);
  for(const row of rows){
    assert.ok(['validation','test'].includes(row.Subset));
    assert.match(row.ImageID,/^[0-9a-f]{16}$/);
    assert.ok(row.Author && row.OriginalLandingURL.startsWith('https://www.flickr.com/'));
    assert.equal(row.License,'https://creativecommons.org/licenses/by/2.0/');
    for(const [name,digest] of Object.entries(row.masks)){
      assert.ok(name.startsWith(row.ImageID+'_m025dyy_'));
      assert.match(digest,/^[0-9a-f]{64}$/);
    }
  }
});

test('Masks preserve little-endian bit order across row boundaries',()=>{
  const data=Buffer.alloc(304*304/8);
  assert.throws(()=>unpack(data),/Empty/);
  assert.throws(()=>unpack(data.subarray(1)));
  data[0]=14;data[1]=2;data[38]=1;data[data.length-1]=128;
  assert.deepEqual(unpack(data),[1,2,3,9,304,304*304-1]);
});
