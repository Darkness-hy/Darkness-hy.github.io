"""V4 training poses + extra temporal samples for hands, glass, lighting and the corridor. Never use held photographs."""
import numpy as np,sys,json,time,subprocess,os
from pathlib import Path
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation
def expr(ll):
    if len(ll)==1:return f'eq(n\\,{ll[0]})'
    j=len(ll)//2
    return '('+expr(ll[:j])+'+'+expr(ll[j:])+')'
def run(n):
    d=json.load(open('../v2/'+n+'.json'))
    f=np.asarray(d['frame'])
    hold=set(f[d['hold']])
    old=np.load('../v4/'+n+'-cal-vits.npz')
    base=old['t']
    geom=np.load(n+'-geo.npz')
    assert (geom['t']==base).all()
    tr=set(base.tolist())
    ranges=[(0,41),(208,224),(323,359)] if n=='lab' else [(51,108),(155,175)]
    for l,r in ranges:
        for j in range(l,r):
            for q in range(4):tr.add(int(f[j]+(f[j+1]-f[j])*q/4))
    tr-=hold
    t=np.array(sorted(tr));assert not hold.intersection(t)
    idx=np.interp(t,base,np.arange(len(base))).round().astype(int)
    anchors=np.interp(t,f,np.arange(len(f)))
    C=CubicSpline(f,d['eye'])(t)
    R=Rotation.from_matrix(CubicSpline(f,np.array(d['R']).reshape(-1,3,3))(t)).as_matrix()
    V=np.repeat(np.eye(4)[None],len(t),axis=0)
    V[:,:3,:3]=R;V[:,:3,3]=-np.einsum('bij,bj->bi',R,C)
    delta=np.stack([np.interp(t,base,x) for x in old['delta'].T],1)
    A=np.repeat(np.eye(4)[None],len(t),axis=0)
    A[:,:3,:3]=Rotation.from_rotvec(delta[:,3:]).as_matrix();A[:,:3,3]=delta[:,:3]
    cal=A@V
    np.savez(n+'-data.npz',t=t,idx=idx,anchor=anchors,original=np.isin(t,base),V=cal,base=V,C=np.linalg.inv(cal)[:,:3,3])
    print(n,len(t),len(base),flush=True)
    if not Path(n+'.mp4').is_file():raise FileNotFoundError(n+'.mp4')
    start=time.time()
    path=Path(n+'-rgb.npy')
    out=np.lib.format.open_memmap(str(path)+'.tmp',mode='w+',dtype='u1',shape=(len(t),1920,3840,3))
    cmd=['ffmpeg','-nostdin','-threads','6','-loglevel','error','-i',n+'.mp4','-an','-vf','select='+expr(t),*(['-fps_mode','passthrough'] if b'-fps_mode' in subprocess.check_output(['ffmpeg','-hide_banner','-h','full'],stderr=subprocess.STDOUT) else ['-vsync','0']),'-pix_fmt','rgb24','-f','rawvideo','-']
    pr=subprocess.Popen(cmd,stdout=subprocess.PIPE)
    for j in range(len(t)):
        x=pr.stdout.read(1920*3840*3);assert len(x)==1920*3840*3
        out[j]=np.frombuffer(x,'u1').reshape(1920,3840,3)
        if j%100==0: print('decode',j,time.time()-start,flush=True)
    assert pr.wait()==0
    out.flush()
    Path(str(path)+'.tmp').rename(path)
    print('DONE',n,time.time()-start,flush=True)
run(sys.argv[1])
