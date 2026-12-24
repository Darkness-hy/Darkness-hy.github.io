"""Constrain the opacity of broad translucent layers from ordinary pinhole training views."""
from model import *
from scipy.spatial.transform import Rotation
import random
def run(n):
    start=time.time()
    src=np.load(n+'-rgb.npy',mmap_mode='c')
    data=np.load(n+'-cams.npz')
    p,dtype=load(n+'-polish.ply')
    V=t(data['V']);N=len(V)
    with torch.no_grad():
        q=make(p)
        minor,mid,major=q['scales'].sort(1).values.T
        mask=(major>.17)&(major*mid>.008)&(q['opacities']<.69)
        select=mask.nonzero().flatten()
        base=p['opacities'].detach()
        orig=base[select]
        print('selected',len(select),flush=True)
    h,w,f=600,672,322.5
    K=t([[[f,0,w/2],[0,f,h/2],[0,0,1]]])
    v,u=torch.meshgrid(torch.arange(h,device='cuda'),torch.arange(w,device='cuda'),indexing='ij')
    dirs=torch.stack(((u+.5-w/2)/f,(v+.5-h/2)/f,torch.ones_like(v)),-1)
    grids=[];cams=[]
    for yaw in np.arange(0,360,45):
        r=t(Rotation.from_euler('Y',float(yaw),degrees=True).as_matrix())
        a,b,c=(dirs@r.T).unbind(-1)
        # Wrapped ERP sampling with one extra column at either end.
        grids.append(torch.stack((torch.atan2(a,c)/math.pi*(3840/3842),torch.atan2(b,torch.sqrt(a*a+c*c))*(2/math.pi)),-1)[None])
        R=torch.eye(4,device='cuda');R[:3,:3]=r.T;cams.append(R)
    penalty=torch.nn.Parameter(torch.zeros_like(orig))
    opt=torch.optim.Adam([penalty],lr=.049,eps=1.e-10,fused=True)
    order=list(range(0,N,2))
    random.Random(275).shuffle(order)
    losses=[]
    for j,i in enumerate(order):
        im=torch.from_numpy(src[i]).cuda().permute(2,0,1).float()[None]/255
        im=torch.cat((im[:,:,:,-1:],im,im[:,:,:,:1]),3)
        for k in range(4):
            a=2*k+(j%2)
            gt=F.grid_sample(im,grids[a],mode='bilinear',padding_mode='border',align_corners=False)[0].permute(1,2,0)
            q['opacities']=base.index_copy(0,select,orig+penalty).sigmoid()
            rgb,A,_=pinhole(**q,viewmats=(cams[a]@V[i])[None],Ks=K,width=w,height=h,near_plane=.2,far_plane=110.,packed=True,eps2d=.20)
            diff=(rgb+(1-A)*bg)[0]-gt
            loss=diff.square().mean()+.047*diff.abs().mean()+.000073*penalty.square().mean()
            loss.backward()
            opt.param_groups[0]['lr']=.049*(.22**(j/len(order)))
            opt.step();opt.zero_grad(set_to_none=True)
            with torch.no_grad():penalty.clamp_(-3.5,0)
            losses.append(loss.detach())
        if j%100==0:print('step',j,float(torch.stack(losses).mean()),float(penalty.min()),time.time()-start,flush=True)
    with torch.no_grad():
        p['opacities'][select]+=penalty
        print('attenuated',int((penalty<-.05).sum()),int((penalty<-.5).sum()),float(penalty.min()),time.time()-start,flush=True)
        save(p,dtype,n+'-coverage.ply')
        qa(p,n,'coverage')
if __name__=='__main__':run(sys.argv[1])
