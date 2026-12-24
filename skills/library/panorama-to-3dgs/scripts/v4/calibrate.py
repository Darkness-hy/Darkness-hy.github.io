"""Small robust camera corrections from full-sphere image residuals, train exposures only."""
import os
os.environ["XZ_CENTER"]="1"
from model import *
from scipy.spatial.transform import Rotation
def avg(x,k):return F.avg_pool2d(x,k,1,k//2,count_include_pad=False)
def angles(h,w):
    v,u=torch.meshgrid(torch.arange(h,device='cuda'),torch.arange(w,device='cuda'),indexing='ij')
    return torch.stack(((u+.5)*2/w-1,(v+.5)*2/h-1),-1)
def rays(g):
    u,v=(g*t([math.pi,math.pi/2])).unbind(-1)
    a,b,c,d=u.sin(),u.cos(),v.sin(),v.cos()
    return torch.stack((a*d,c,b*d),-1),torch.stack((b,c*0,-a),-1),torch.stack((-a*c,d,-b*c),-1)
@torch.no_grad()
def register(x,y,D,A):
    # Use luminance at quarter resolution of capture and a robust two-stage fit.
    w,h=960,480
    g=angles(h,w); inv=t([2/w,2/h])
    def luma(z):
        u=F.interpolate((z@t([.299,.587,.114]))[None,None],(h,w),mode='area')
        return u-avg(u,13)
    src,ref=luma(x),luma(y)
    flow=torch.zeros_like(g)
    for it in range(6):
        cur=F.grid_sample(src,(g+flow*inv)[None],padding_mode='border',align_corners=False)
        err=(ref-cur).clamp(-.13,.13)
        z=(cur+ref)*.5
        dx=(z.roll(-1,3)-z.roll(1,3))*.5
        dy=(z.roll(-1,2)-z.roll(1,2))*.5
        aa,ab,bb,ax,by=avg(torch.cat([dx*dx,dx*dy,dy*dy,dx*err,dy*err],1),17 if it<3 else 11).chunk(5,1)
        aa=aa+1.5e-5;bb=bb+1.5e-5
        det=aa*bb-ab*ab
        step=torch.cat([(bb*ax-ab*by)/det,(aa*by-ab*ax)/det],1)
        flow=(flow+.84*avg(step.clamp(-.85,.85),7)[0].permute(1,2,0)).clamp(-2.7,2.7)
    dist=F.avg_pool2d(D[None,None],2)[0,0].clamp(.5,30.)
    mask=(A[1::2,1::2]>.92)&(g[...,1]>-.62)&(g[...,1]<.42)
    conf=(1.-1.5e-5*(aa+bb)[0,0]/(2*det[0,0])).clamp(0,1).square()*mask
    u,e,f=rays(g)
    target=flow*(2*math.pi/w)*torch.stack(((g[...,1]*(math.pi/2)).cos(),torch.ones_like(dist)),-1)
    def jac(v):return torch.cat([v/dist[...,None],torch.linalg.cross(u,v)],-1)
    J=torch.stack((jac(e),jac(f)),2)
    sub=lambda z:z[4::8,4::8].contiguous()
    M=sub(J).reshape(-1,6)
    b=sub(target).reshape(-1)
    wt=sub(conf).reshape(-1,1)
    delta=torch.zeros(6,device='cuda')
    for _ in range(4):
        r=(b-M@delta).reshape(-1,2)
        weight=(wt/(1+(r/.003).square().sum(-1,keepdim=True))).expand(-1,2).reshape(-1,1)
        R=(M*weight).T
        delta=torch.linalg.solve(R@M+torch.diag(t([2,2,2,28,28,28])),R@b)
    limits=t([.028]*3+[.005]*3)
    delta=.86*delta.clamp(-limits,limits)
    residual=target-J@delta
    residual[...,0]/=(g[...,1]*(math.pi/2)).cos().clamp_min(.35)
    shift=avg((residual*(w/(2*math.pi))).permute(2,0,1)[None],13)
    return delta,F.interpolate(shift,(48,96),mode='area')[0].clamp(-1.6,1.6)
@torch.no_grad()
def run(n,arch):
    start=time.time()
    d=np.load(n+'-cams.npz')
    V=t(d['V'])
    imgs=np.load(n+'-rgb.npy',mmap_mode='c')
    dep=np.load(n+'-depth-'+arch+'.npy',mmap_mode='c')
    p,_=load('../v3/'+n+'-finish.ply')
    delta=[];flows=[];ratios=[]
    for i in range(len(V)):
        gt=torch.from_numpy(imgs[i]).cuda().float()/255
        rgb,D,A,_=erp(p,V[i],1920,'pf')
        dv,flow=register(gt,rgb,D,A)
        y=F.interpolate(torch.from_numpy(dep[i]).cuda().float()[None,None],(240,480),mode='area')[0,0]
        a=A[2::4,2::4]
        r=D[2::4,2::4]/y.clamp_min(.1)
        valid=(a>.93)&(r>.2)&(r<5)
        valid[:36]=False;valid[170:]=False
        ratios.append(r.masked_fill(~valid,torch.nan).nanmedian().nan_to_num(1.))
        flows.append(flow);delta.append(dv)
        if i%100==0:print(n,i,dv.tolist(),time.time()-start,flush=True)
    delta=torch.stack(delta).cpu().numpy()
    flow=torch.stack(flows).half().cpu().numpy()
    ratios=torch.stack(ratios).cpu().numpy()
    ext=np.repeat(np.eye(4)[None],len(V),axis=0)
    ext[:,:3,:3]=Rotation.from_rotvec(delta[:,3:]).as_matrix()
    ext[:,:3,3]=delta[:,:3]
    new=ext@d['V']
    assert np.isfinite(new).all() and np.isfinite(flow).all()
    np.savez(n+'-cal-'+arch+'.npz',V=new,C=np.linalg.inv(new)[:,:3,3],t=d['t'],delta=delta,flow=flow,ratio=ratios)
    print('percentiles .50 .90 .99', *(np.percentile(v,[50,90,99]) for v in [np.linalg.norm(delta[:,:3],axis=1),np.rad2deg(np.linalg.norm(delta[:,3:],axis=1)),np.abs(flow.astype('f'))*4,ratios]),flush=True)
    print('DONE',n,time.time()-start,flush=True)
if __name__=='__main__':
    for n in sys.argv[2:]:run(n,sys.argv[1])
