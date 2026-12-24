import fs from 'node:fs'
import {transcodeSpz} from '@sparkjsdev/spark'
import {gunzipSync} from 'node:zlib'
const [input,out]=process.argv.slice(2)
const src=fs.readFileSync(input)
const n=Number(src.subarray(0,512).toString().match(/element vertex (\d+)/)[1])
const {fileBytes}=await transcodeSpz({inputs:[{fileBytes:new Uint8Array(src.buffer,src.byteOffset,src.byteLength),pathOrUrl:'scene.ply'}],fractionalBits:12,maxSh:3,version:3})
const buf=gunzipSync(fileBytes)
console.log(n,buf.subarray(0,16),fileBytes.length)
if(buf.readUInt32LE(8)!==n||buf[12]!==3)throw Error('Unexpected count or SH degree')
fs.writeFileSync(out,fileBytes)
