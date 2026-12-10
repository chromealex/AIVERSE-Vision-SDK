import {crc32,deflateSync} from 'node:zlib';
import {WIDTH,HEIGHT,colors,floorIndices} from './markings.mjs';
function u32(n){const data=Buffer.alloc(4);data.writeUInt32BE(n);return data}
function chunk(type,payload){
  const bytes=Buffer.concat([Buffer.from(type),payload]);
  return Buffer.concat([u32(payload.length),bytes,u32(crc32(bytes))]);
}
// Indexed albedo, row order follows glTF's UV convention.
export function floorPng(){
  const data=floorIndices(),rows=Buffer.alloc((WIDTH+1)*HEIGHT);
  for(let y=0;y<HEIGHT;y++)rows.set(data.subarray(y*WIDTH,(y+1)*WIDTH),y*(WIDTH+1)+1);
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),
    chunk('IHDR',Buffer.concat([u32(WIDTH),u32(HEIGHT),Buffer.from([8,3,0,0,0])])),
    chunk('PLTE',Buffer.from(colors.flat())),chunk('IDAT',deflateSync(rows)),chunk('IEND',Buffer.alloc(0))]);
}
