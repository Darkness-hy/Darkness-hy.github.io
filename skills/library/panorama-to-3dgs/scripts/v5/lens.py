"""Estimate a two-centre projection residual from independent time blocks of train-only flow."""
import numpy as np,sys,cv2,json
cv2.setNumThreads(2)
def solve(n):
 d=np.load('../v4/'+n+'-cal-vits.npz')
 flow=d['flow'].astype('f').transpose(0,2,3,1)*4
 depth=np.load('../v4/'+n+'-depth-vits.npy',mmap_mode='r')
 z=np.stack([cv2.resize(x.astype('f'),(96,48),interpolation=cv2.INTER_AREA) for x in depth])*d['ratio'][:,None,None]
 N=len(z)
 v,u=np.mgrid[:48,:96]
 theta=((u+.5)/96-.5)*np.pi*2;phi=((v+.5)/48-.5)*np.pi
 ray=np.stack([np.sin(theta)*np.cos(phi),np.sin(phi),np.cos(theta)*np.cos(phi)],-1)
 e=np.stack([np.cos(theta),theta*0,-np.sin(theta)],-1)/np.cos(phi)[...,None]
 f=np.stack([-np.sin(theta)*np.sin(phi),np.cos(phi),-np.cos(theta)*np.sin(phi)],-1)
 xy=np.stack([e,f],-2)
 valid=(abs(phi)<.76)&(v<34)
 def field(a):
    axis=np.array([np.sin(a),0,np.cos(a)])
    dot=ray@axis
    proj=(xy@axis)*np.tanh(dot[...,None]*20)
    return proj.astype('f')*(3840/(2*np.pi)),abs(dot).astype('f')
 train=np.where(np.arange(N)%6!=0)[0][::3]
 test=np.where(np.arange(N)%6==0)[0]
 def make(a,ids):
    b,c=field(a)
    B=b[valid]
    m=np.broadcast_to(B,(len(ids),*B.shape))
    return np.stack([-m/z[ids][:,valid,None].clip(.6,20),m,m*(1-c[valid])[None,:,None]],-1).reshape(-1,3)
 y=flow[train][:,valid].reshape(-1)
 best=None
 for yaw in np.arange(0,180,5):
    X=make(np.deg2rad(yaw),train)
    w=np.ones_like(y)
    for _ in range(3):
        M=X.T*w[None]
        param=np.linalg.solve(M@X+np.diag([1e6,1e5,1e5]),M@y)
        param=np.clip(param,[-.027,-.006,-.009],[.027,.006,.009])
        w=1/(1+((y-X@param)/2)**2)
    value=np.abs(y-X@param).mean()
    if best is None or value<best[0]:best=value,yaw,param
 value,yaw,param=best
 yt=flow[test][:,valid].reshape(-1);b,c=field(np.deg2rad(yaw))
 pred=make(np.deg2rad(yaw),test)@param
 print(n,'deg',yaw,'half-spacing and angular terms',param,'mean absolute displacement before/after',np.abs(yt).mean(),np.abs(yt-pred).mean(),flush=True)
 correction=b[None]*(-param[0]/z.clip(.6,20)+param[1]+param[2]*(1-c[None]))[...,None]
 if np.abs(yt-pred).mean()>=np.abs(yt).mean():correction*=0
 np.savez(n+'-lens.npz',field=np.clip(correction,-3,3).transpose(0,3,1,2).astype('f2'),param=param,yaw=yaw,mae=[np.abs(yt).mean(),np.abs(yt-pred).mean()])
for n in sys.argv[1:]:solve(n)
