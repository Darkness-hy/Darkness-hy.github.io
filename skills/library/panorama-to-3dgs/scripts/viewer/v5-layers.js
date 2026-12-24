import * as T from 'three'
function bytes(id){
    const el=document.getElementById(id)
    const s=atob(el.textContent),a=new Uint8Array(s.length)
    el.remove()
    for(let i=0;i<s.length;i++)a[i]=s.charCodeAt(i)
    return a
}
// Two compact, sparse deltas to DC colours. They contain no camera images.
export function lighting(mesh){
    const ext=mesh.extSplats
    const b=ext.extArrays[1], {fromHalfFloat:decode,toHalfFloat:encode}=T.DataUtils
    function compile(name){
        const a=bytes(name),ix=new Uint32Array(a.buffer),s=new Int8Array(a.buffer)
        const before=new Uint32Array(ix.length),after=new Uint32Array(ix.length)
        for(let i=0;i<ix.length;i+=2){
            const j=4*ix[i],k=4*i+4
            if(j>=b.length)throw Error('Invalid light state')
            const rg=before[i]=b[j],bs=before[i+1]=b[j+1]
            after[i]=encode(decode(rg&65535)+s[k]/128)|(encode(decode(rg>>>16)+s[k+1]/128)<<16)
            after[i+1]=(bs&0xffff0000)|encode(decode(bs&65535)+s[k+2]/128)
        }
        return on=>{
            const arr=on?after:before
            for(let i=0;i<ix.length;i+=2){
                const j=4*ix[i]
                b[j]=arr[i];b[j+1]=arr[i+1]
            }
        }
    }
    const state={dim:compile('dim'),hall:compile('hall')}
    let current='base'
    return name=>{
        if(current===name)return
        if(state[current])state[current](false)
        if(state[name])state[name](true)
        current=name
        if(ext.textures[1]?.image?.data)ext.textures[1].needsUpdate=true
        mesh.updateVersion()
    }
}
// Additive radiance from reflected, isotropic 3D Gaussians. Same ray/plane tests as mirror.py.
export function reflection(){
    const a=new Float32Array(bytes('mirror').buffer)
    const geo=new T.InstancedBufferGeometry()
    const plane=new T.PlaneGeometry(2,2)
    geo.setAttribute('position',plane.getAttribute('position'))
    geo.setIndex(plane.getIndex())
    const buf=new T.InstancedInterleavedBuffer(a,8,1)
    geo.setAttribute('posR',new T.InterleavedBufferAttribute(buf,4,0))
    geo.setAttribute('kindRGB',new T.InterleavedBufferAttribute(buf,4,4))
    geo.instanceCount=a.length/8
    const mat=new T.ShaderMaterial({
        transparent:true,blending:T.AdditiveBlending,depthTest:false,depthWrite:false,
        uniforms:{sz:{value:new T.Vector2(1,1)}},
        vertexShader:`
        uniform vec2 sz;
        attribute vec4 posR,kindRGB;
        varying vec3 lightRGB;
        varying vec2 localXY;
        float gate(float x,float l,float r,float m){return smoothstep(l,l+m,x)*(1.-smoothstep(r-m,r,x));}
        void main(){
           vec3 C=cameraPosition;
           vec3 ray=posR.xyz-C;
           vec3 d=normalize(ray);
           vec3 gd=C+ray*((19.47-C.y)/max(.001,ray.y));
           vec3 gf=C+ray*((-.02-C.z)/min(-.001,ray.z));
           float door=(gate(gd.x,-.45,1.26,.085)+gate(gd.x,3.025,4.76,.085))*gate(gd.z,.15,2.58,.09);
           door*=gate(C.y,9.,19.37,.42)*smoothstep(9.,14.,C.y)*smoothstep(.25,.66,d.y)*(.62+.38*pow(max(0.,1.-d.y),2.));
           float floorGain=gate(gf.x,-1.9,5.1,.85)*gate(gf.y,7.6,18.65,1.25)*gate(C.y,6.8,19.45,1.5)*gate(C.x,-3.2,6.2,1.25)*smoothstep(.12,.25,-d.z);
           floorGain*=.28+.72*pow(clamp(1.+d.z,0.,1.),3.);
           float weight=kindRGB.x<.5?door:floorGain;
           vec4 p=projectionMatrix*viewMatrix*vec4(posR.xyz,1.);
           if(p.w<.5||weight<.003||any(greaterThan(abs(p.xy),vec2(p.w)))){gl_Position=vec4(2.,2.,2.,1.);return;}
           float f=projectionMatrix[1][1]*sz.y*.5;
           float s=clamp(f*posR.w/p.w,.001,.009*f);
           localXY=position.xy*2.75;
           p.xy+=localXY*sqrt(s*s+.18)*p.w*2./sz;
           gl_Position=p;
           lightRGB=kindRGB.yzw*weight;
        }`,
        fragmentShader:`varying vec3 lightRGB; varying vec2 localXY;
          void main(){float r=dot(localXY,localXY);if(r>7.5625)discard;gl_FragColor=vec4(lightRGB*exp(-.5*r),1.);}`
    })
    const scene=new T.Scene(),m=new T.Mesh(geo,mat);m.frustumCulled=false;scene.add(m)
    return (renderer,camera,target)=>{
        if(camera.position.y<6.8||camera.position.y>19.5)return
        if(target)mat.uniforms.sz.value.set(target.width,target.height)
        else renderer.getDrawingBufferSize(mat.uniforms.sz.value)
        renderer.render(scene,camera)
    }
}
