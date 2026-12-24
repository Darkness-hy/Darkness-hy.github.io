import fs from 'node:fs'
import {build} from 'esbuild'
import {gunzipSync} from 'node:zlib'
const [floor,src,dst]=process.argv.slice(2)
const data=JSON.parse(fs.readFileSync(floor+'.json'))
const spz=fs.readFileSync(src)
const n=gunzipSync(spz).readUInt32LE(8)
data.views=data.views.map(({idx,title,eye,yaw,tilt})=>({idx,title,eye,yaw,tilt}))
const code=(await build({entryPoints:['v5-pure.js'],write:false,bundle:true,platform:'browser',format:'iife',target:'es2022',minify:true,charset:'utf8',legalComments:'inline'})).outputFiles[0].text
const lic=['@sparkjsdev/spark','three','fflate'].map(x=>x+'\n'+fs.readFileSync('node_modules/'+x+'/LICENSE','utf8')).join('\n')
const bins=floor==='lab'?['dim','hall']:['mirror']
const extra=bins.map(name=>'<script type="application/octet-stream" id="'+name+'">'+fs.readFileSync('../v5/cache/'+name+'.bin').toString('base64')+'</script>').join('')
const config={LAYERS:extra,FLOOR:floor==='lab'?'14F 实验室':'1F 大堂',COUNT:n.toLocaleString('en-US'),OTHER:floor==='lab'?'1F':'14F',APP:('/*\n'+lic+'*/\n'+code).replace(/<\/script/gi,'<\\/script'),SHOTS:JSON.stringify(data),SPLATS:spz.toString('base64')}
fs.writeFileSync(dst,fs.readFileSync('v5-pure.html','utf8').replace(/__([A-Z]+)__/g,(_,key)=>config[key]))
console.log('Wrote',dst,fs.statSync(dst).size)
