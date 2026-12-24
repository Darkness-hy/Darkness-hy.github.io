"""Conservative multi-view free-space test. Retain supported thin and reflective surfaces."""
from calibrate import *
from scipy.spatial import cKDTree
@torch.no_grad()
def evidence(n,arch):
    start=time.time()
    data=np.load(n+'-cal-'+arch+'.npz')
    prior=np.load(n+'-depth-'+arch+'.npy',mmap_mode='c')
    p,_=load('../v3/'+n+'-finish.ply')
    pts=p['means']
    V=t(data['V'])
    stats=pts.new_zeros((len(pts),4))
    size=p['scales'].amax(-1).exp()
    alpha=p['opacities'].sigmoid()
    for i in range(0,len(V),4):
        _,D,A,info=erp(p,V[i],1024,'pf')
        pred=torch.from_numpy(prior[i]).cuda().float()*float(data['ratio'][i])
        xy=info['means2d'][0].long()
        u,v=xy[:,0].remainder(1024),xy[:,1].clamp(0,511)
        r=info['depths'][0]
        z=D[v,u]
        q=pred[v,u]
        valid=(r>.35)&(r<10.)&(v>60)&(v<373)&(info['radii'][0]>0)&(A[v,u]>.85)
        front=(r+2*size<.77*z)&(r+2*size<.71*q)&valid
        supported=(r>=.87*z-2*size)&(r<=z*1.13+2*size)&valid
        stats[:,0]+=valid
        stats[:,1]+=front
        stats[:,2]+=supported
        stats[:,3]+=valid&(r<z*1.16)&(q*.82<r)&(r<q*1.18)
    seen,bad,agree,depth=stats.unbind(-1)
    suspect=(bad>=4)&(bad>.67*seen)&(agree<=1)&(depth<=1)
    ids=suspect.nonzero().flatten()
    xyz=pts.cpu().numpy()
    # Local spacing check, measured in model units rather than pixels.
    tree=cKDTree(xyz)
    knn=tree.query(xyz[ids.cpu().numpy()],k=5,workers=4)[0][:,-1]
    isolated=alpha.bool().fill_(False)
    isolated[ids]=t(knn)>size[ids]*1.7+.009
    remove=(suspect&(((alpha<.10)&(agree==0))|((alpha<.30)&isolated)))|(alpha<.005)
    fade=suspect&~remove&(alpha<.44)&(bad>.8*seen)
    print(n,'suspects',len(ids),'isolated',int(isolated.sum()),'prune',int(remove.sum()),'fade',int(fade.sum()),'confirmed',int((depth>=3).sum()),time.time()-start,flush=True)
    np.savez(n+'-evidence-'+arch+'.npz',remove=remove.cpu().numpy(),fade=fade.cpu().numpy(),stats=stats.half().cpu().numpy())
if __name__=='__main__':
    for n in sys.argv[2:]:evidence(n,sys.argv[1])
