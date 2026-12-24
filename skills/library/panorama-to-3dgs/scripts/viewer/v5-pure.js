import {lighting,reflection} from './v5-layers.js'
import * as T from 'three'
import {SparkRenderer,SplatMesh,SplatFileType} from '@sparkjsdev/spark'
const $=id=>document.getElementById(id), V=T.Vector3, deg=Math.PI/180, clamp=T.MathUtils.clamp
const c=$('c'), rail=$('rail'), panel=$('panel')
const {views,path}=JSON.parse($('shots').textContent)
let id=0, yaw=0, pitch=0, quality=1, zoom=1, dirty=true, free=false
const eye=new V(), ahead=new V(), keys=new Set()
const camera=new T.PerspectiveCamera(60,1,.20,110)
camera.up.set(0,0,1)
const scene=new T.Scene()
let renderer, timer, target, screen, screenCam

// Composite in the same (encoded) RGB space as training. Accumulate in half
// float to preserve sub-byte contributions, resolve to the display once.
function setupFloat(){
    if(!renderer.extensions.has('EXT_color_buffer_float')&&!renderer.extensions.has('EXT_color_buffer_half_float'))return
    target=new T.WebGLRenderTarget(2,2,{type:T.HalfFloatType,depthBuffer:false,stencilBuffer:false,magFilter:T.LinearFilter,minFilter:T.LinearFilter})
    screen=new T.Scene()
    screenCam=new T.OrthographicCamera(-1,1,1,-1,0,2)
    screenCam.position.z=1
    const material=new T.ShaderMaterial({
        uniforms:{tex:{value:target.texture}},depthWrite:false,depthTest:false,
        vertexShader:'varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}',
        fragmentShader:'varying vec2 v;uniform sampler2D tex;void main(){gl_FragColor=vec4(texture2D(tex,v).rgb,1.);}'
    })
    screen.add(new T.Mesh(new T.PlaneGeometry(2,2),material))
}
const lab=!!$('dim'), cuts=__CUTS_JSON__
let patch=null, highlights=null, reflected=true, state='base'
function setState(name){
    if(!lab)return
    if(patch)patch(name)
    state=name
    $('variant').textContent='光照 · '+({base:'基础',dim:'暗场',hall:'走廊'})[state]
    document.body.dataset.lighting=name
    dirty=true
}
function changeMirror(){
    $('variant').textContent=reflected?'反射 · 开':'反射 · 关'
    $('variant').classList.toggle('on',reflected)
    document.body.dataset.mirror=String(reflected)
    dirty=true
}
$('variant').onclick=()=>{
    if(lab){
        if(playing){playing=false;playState()}
        setState(({base:'dim',dim:'hall',hall:'base'})[state])
        message(({base:'基础光照',dim:'会议室暗场 · 适用于约 107 秒位置',hall:'走廊亮场 · 适用于约 174.5 秒位置'})[state])
    }else{reflected=!reflected;changeMirror()}
}
function render(){
    if(target&&quality){
        renderer.setRenderTarget(target)
        renderer.setClearColor(new T.Color(.295,.29,.275))
        renderer.clear()
        renderer.render(scene,camera)
        if(reflected&&highlights)highlights(renderer,camera,target)
        renderer.setRenderTarget(null)
        renderer.render(screen,screenCam)
        return
    }
    renderer.setClearColor(0x4b4a46)
    renderer.clear()
    renderer.render(scene,camera)
    if(reflected&&highlights)highlights(renderer,camera,null)
}
const mark=()=>{dirty=true}
function message(t){clearTimeout(timer);$('notice').textContent=t;$('notice').style.opacity=1;timer=setTimeout(()=>$('notice').style.opacity=0,3600)}
const releaseRail=()=>Array.from(rail.children).forEach(b=>b.classList.remove('on'))
let guided=false, playing=false, tick=0, offset=0
const track=$('track')
track.max=path.length-1;track.step=1/12
function playState(){
    $('play').textContent=guided?(playing?'Ⅱ　暂停':'▶　继续'):'▶　沿路线漫游'
    track.hidden=$('counter').hidden=$('back').hidden=!guided
}
function seek(t){
    tick=clamp(t,0,path.length-1)
    const i=Math.min(path.length-2,Math.floor(tick)), u=tick-i
    const a=path[i],b=path[i+1],v=j=>a[j]+(b[j]-a[j])*u
    eye.set(v(0),v(1),v(2));yaw=v(3)+offset
    if(lab)setState(tick>=210.5&&tick<=219.25?'dim':tick>=337&&tick<=354.75?'hall':'base')
    track.value=tick
    const pad=n=>String(Math.floor(n)).padStart(2,'0')
    $('counter').textContent=pad(tick/120)+':'+pad(tick/2%60)
    mark()
}
$('play').onclick=()=>{
    if(!guided){
        guided=true;pitch=-9;zoom=1;offset=0
        for(const b of rail.children)b.classList.remove('on')
        seek(0)
    }
    if(tick>=path.length-1)seek(0)
    playing=!playing;playState()
}
track.oninput=()=>{playing=false;playState();seek(+track.value)}
$('back').onclick=()=>choose(id)
function choose(i){
    guided=playing=false;playState()
    id=i
    if(lab)setState("base")
    const v=views[i]
    yaw=v.yaw;pitch=v.tilt;zoom=1
    free=false;eye.fromArray(v.eye)
    Array.from(rail.children).forEach((b,j)=>b.classList.toggle('on',j===i))
    rail.children[i].scrollIntoView({block:'nearest',inline:'nearest',behavior:'smooth'})
    mark()
}
views.forEach((v,i)=>{
    const b=document.createElement('button'),pad=n=>String(Math.floor(n)).padStart(2,'0')
    b.innerHTML='<small>'+pad(v.idx/120)+':'+pad(v.idx/2%60)+'</small>'+v.title
    b.onclick=()=>choose(i)
    rail.append(b)
})

$('help').onclick=()=>panel.hidden=!panel.hidden
$('fullscreen').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen?.()
$('reset').onclick=()=>choose(id)
const toggle=()=>document.body.classList.toggle('hidden')
c.ondblclick=toggle
window.addEventListener('keydown',e=>{
    const k=e.key.toLowerCase()
    if(/^\d$/.test(k))choose((+k+9)%10)
    if(k===' '){e.preventDefault();if(!e.repeat)$('play').click()}
    if(k==='arrowleft'||k==='arrowright'){
        e.preventDefault()
        if(!guided){guided=true;releaseRail();tick=views[id].idx;offset=yaw-path[tick][3]}
        playing=false;playState();seek(tick+(k==='arrowleft'?-1:1)/12)
    }
    if(k==='h'&&!e.repeat)toggle()
    if(k==='r')choose(id)
    if(k==='escape'){panel.hidden=true;document.body.classList.remove('hidden')}
    keys.add(k)
})
window.addEventListener('keyup',e=>keys.delete(e.key.toLowerCase()))
window.addEventListener('blur',()=>keys.clear())
function drag(el,move){
    let point=null
    el.onpointerdown=e=>{panel.hidden=true;el.setPointerCapture(e.pointerId);point=e}
    el.onpointermove=e=>{if(point&&point.pointerId===e.pointerId){move(e.clientX-point.clientX,e.clientY-point.clientY,e);point=e;mark()}}
    el.onlostpointercapture=()=>point=null
}
drag(c,(dx,dy)=>{const k=1.12*camera.fov/innerHeight;yaw-=dx*k;if(guided)offset-=dx*k;pitch=clamp(pitch+dy*k,-62,85)})
c.onwheel=e=>{e.preventDefault();zoom=clamp(zoom*Math.exp(-e.deltaY*.0012),.74,3.2);mark()}
rail.onwheel=e=>{if(Math.abs(e.deltaY)>Math.abs(e.deltaX))rail.scrollLeft+=e.deltaY}
function resize(){
    const w=innerWidth,h=innerHeight
    camera.aspect=w/h
    const limit=Math.sqrt((quality?6800000:2000000)/(w*h))
    const scale=quality?Math.min(Math.max(devicePixelRatio,2),limit):Math.min(1,limit)
    renderer.setPixelRatio(target?Math.min(devicePixelRatio,scale):scale)
    if(target)target.setSize(Math.floor(w*scale),Math.floor(h*scale))
    renderer.setSize(w,h,false)
    mark()
}
$('quality').onclick=()=>{
    quality=1-quality
    $('quality').textContent=quality?'精细':'流畅'
    $('quality').classList.toggle('on',!!quality)
    resize()
}
$('index').onclick=()=>{location.href='index.html'}
let last=0
function frame(t){
    const dt=clamp((t-last)*.001,0,.075)
    last=t
    const down=k=>+keys.has(k),f=down('w')-down('s'),r=down('d')-down('a'),v=down('e')-down('q')
    if(playing){
        seek(tick+2*dt)
        if(tick>=path.length-1){playing=false;playState()}
    }
    if(f||r||v){
        releaseRail()
        if(guided){guided=playing=false;playState()}
        free=true
        const speed=(down('shift')?2.3:.78)*dt
        eye.x+=speed*(Math.sin(yaw*deg)*f+Math.cos(yaw*deg)*r)
        eye.y+=speed*(Math.cos(yaw*deg)*f-Math.sin(yaw*deg)*r)
        eye.z+=speed*v
        mark()
    }
    if(dirty){
        dirty=false
        camera.fov=2*Math.atan(Math.min(.98,.98/camera.aspect)/zoom)/deg
        camera.updateProjectionMatrix()
        ahead.set(Math.sin(yaw*deg)*Math.cos(pitch*deg),Math.cos(yaw*deg)*Math.cos(pitch*deg),Math.sin(pitch*deg))
        camera.position.copy(eye)
        camera.lookAt(ahead.add(eye))
        camera.updateMatrixWorld()
        render()
    }
    requestAnimationFrame(frame)
}
async function start(){
    renderer=new T.WebGLRenderer({canvas:c,antialias:false,powerPreference:'high-performance'})
    renderer.autoClear=false
    setupFloat()
    renderer.setClearColor(0x4b4a46)
    window.addEventListener('resize',resize);resize()
    const startShot=()=>{
        const name=location.hash.slice(1)
        if(lab&&(name==='dim'||name==='hall')){
            guided=playing=false;playState();releaseRail()
            const v=cuts[name];eye.fromArray(v.eye);yaw=v.yaw;pitch=v.pitch;zoom=1
            tick=name==='dim'?214:349
            setState(name);mark();return
        }
        choose(location.hash==='#lift'?views.findIndex(v=>v.title==='电梯厅'):clamp(Number(location.hash.slice(1))||0,0,views.length-1))
    }
    window.addEventListener('hashchange',startShot)
    startShot()
    const spark=new SparkRenderer({renderer,onDirty:mark,preBlurAmount:.20,blurAmount:0,sortRadial:false,maxStdDev:3.33,minAlpha:1/255,maxPixelRadius:2048,clipXY:1.45, minSortIntervalMs:0,enableLod:false,accumExtSplats:true})
    // Lens clearance in world metres. Smooth attenuation avoids giant kernels popping into view.
    const mat=spark.material
    if(!mat.vertexShader.includes('if (viewCenter.z >= 0.0)'))throw Error('Unexpected rasterizer version')
    mat.vertexShader=mat.vertexShader.replace('if (viewCenter.z >= 0.0)', 'if (viewCenter.z >= -0.20)')
    mat.fragmentShader=mat.fragmentShader.replace('if (rgba.a < minAlpha)', 'rgba.a *= smoothstep(0.20, 0.35, 1.0/gl_FragCoord.w); if (rgba.a < minAlpha)')
    mat.fragmentShader=mat.fragmentShader.replace('if (encodeLinear)', 'if (false)')
    mat.needsUpdate=true
    scene.add(spark)
    const s=$('splats'),raw=atob(s.textContent),bytes=new Uint8Array(raw.length)
    s.remove()
    for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i)
    const mesh=new SplatMesh({fileBytes:bytes,fileType:SplatFileType.SPZ,raycastable:false,extSplats:true})
    await mesh.initialized
    scene.add(mesh)
    if(lab){patch=lighting(mesh);setState(state)}
    else{highlights=reflection();changeMirror()}
    frame(performance.now())
    setTimeout(()=>{
        mark();$('status').style.opacity=0
        document.body.dataset.ready='1'
        message('纯高斯漫游　·　拖动转向　·　WASD 移动　·　R 复位')
    },600)
}
start().catch(e=>{console.error(e);$('status').querySelector('small').textContent='载入失败。请使用已启用硬件加速的 Chrome 打开。'+e.message})
