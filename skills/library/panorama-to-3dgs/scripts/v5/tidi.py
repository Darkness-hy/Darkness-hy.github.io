"""TIDI-style evidence and capped pruning. Geometry agreement is additional positive evidence."""
from scene import *
from scipy.spatial import cKDTree
@torch.no_grad()
def visibility(p,D):
 n=D.n;shape=len(p['means'])
 votes=torch.zeros((shape,4),device='cuda')
 zref=torch.from_numpy(np.load('../v4/'+n+'-depth-vits.npy',mmap_mode='c')).cuda()
 ratio=t(np.load('../v4/'+n+'-cal-vits.npz')['ratio'])
 size=p['scales'].amax(1).exp()
 for i in np.where(D.d['original'])[0][::6]:
    j=D.ix[i]
    a,b,c=((p['means']-D.C[i])@D.V[i,:3,:3].T).T
    z=torch.sqrt(a*a+b*b+c*c)
    u=((torch.atan2(a,c)/(2*math.pi)+.5)*1024).long().remainder(1024)
    v=((torch.atan2(b,torch.sqrt(a*a+c*c))/math.pi+.5)*512).long().clamp(0,511)
    dist=zref[j,v,u].float()*ratio[j]
    wall=D.geo[j,v//4,u//4]
    good=(z>.4)&(z<11)&(v>47)&(v<375)&(wall>.45)
    votes[:,0]+=good
    votes[:,1]+=good&(z+2*size<wall*.75)&(z+2*size<dist*.70)
    votes[:,2]+=good&((z-wall).abs()<(.07*wall+size*1.6+.14))
    votes[:,3]+=good&((z-dist).abs()<(.16*dist+.1+size*1.6))
 del zref
 return votes
def run(n):
 start=time.time()
 D=Images(n)
 p,dtype=load('../v4/'+n+'-real.ply')
 for a in p.values():a.requires_grad_(False)
 votes=visibility(p,D)
 print('geometry',n,time.time()-start,flush=True)
 orig=p['opacities'];w=torch.nn.Parameter(torch.zeros_like(orig))
 opt=torch.optim.Adam([w],lr=.043,fused=True,eps=1e-12)
 evidence=torch.zeros((len(w),3),device='cuda')
 N=0
 order=[i for i in np.where(D.d['original'])[0][::3] if n!='lab' or not 210<D.F[i]<220]
 random.Random(700).shuffle(order)
 q=make(p)
 for j,i in enumerate(order):
    im=D.frame(i)
    for yaw in range(0,360,90):
        V,K,g=D.cam(i,yaw,-1,768,656,370.)
        gt=D.sample(im,g)
        q['opacities']=torch.sigmoid(orig+w)
        rgb,A,info=pinhole(**q,viewmats=V,Ks=K,width=768,height=656,near_plane=.20,far_plane=110.,packed=True,eps2d=.11)
        rgb=(rgb+(1-A)*bg)[0]
        err=rgb-gt
        loss=.32*err.abs().mean()+1.1*F.smooth_l1_loss(rgb,gt,beta=.17)+.05*band(err).abs().mean()+.00018*w.square().mean()
        loss.backward()
        with torch.no_grad():
            mag=w.grad.abs()
            evidence[:,0]+=(mag>2.e-10)
            evidence[:,1]+=mag
            evidence[:,2]=torch.maximum(evidence[:,2],mag)
            opt.step();opt.zero_grad(set_to_none=True);w.clamp_(-2.6,1.4)
        N+=1
    if j%60==0:print('importance',j,N,round(time.time()-start,2),flush=True)
 with torch.no_grad():
    seen,free,near,consistent=votes.T
    vis,grad,peak=evidence.T
    alpha=orig.sigmoid()
    size,axis=p['scales'].exp().max(1)
    energy=p['rest'].square().mean((1,2)).sqrt()
    importance=w.sigmoid()
    base=(alpha<.26)&(importance<.508)&(vis<18)&(peak<1.7e-6)&(grad<4e-6)
    guarded=(energy>.32)|(alpha>.19)|((near>=4)&(consistent>=4))|((consistent>=10)&(near>=1))|(peak>7e-7)
    pool=base&~guarded
    ids=pool.nonzero().flatten()
    xyz=p['means'].cpu().numpy()
    tree=cKDTree(xyz)
    dist=tree.query(xyz[ids.cpu().numpy()],k=17,workers=5)[0][:,1:].mean(1)
    isolation=t(dist).clamp_max(.36)/.36
    bad=free/seen.clamp_min(1)
    scores=(.44*isolation+.24*(1-alpha[ids])+.2*(1-importance[ids])+.12*bad[ids])
    ranked=ids[scores.argsort(descending=True)].cpu().numpy()
    cells=np.floor(xyz/.65).astype('i8')
    codes=cells[:,0]*1048576+cells[:,1]*1024+cells[:,2]
    _,cell,count=np.unique(codes,return_counts=True,return_inverse=True)
    cell=cell.flatten()
    cap=np.floor(count*.01).astype(int);rem=[]
    for k in ranked:
        c=cell[k]
        if cap[c]>0:rem.append(k);cap[c]-=1
        if len(rem)>=int(len(w)*.002):break
    keep=torch.ones_like(orig,dtype=torch.bool);keep[rem]=False
    # Attenuate samples repeatedly contradicted by free space and photometry, never amplify.
    mod=(w<-.22)&~guarded&((bad>.46)|(alpha<.075))&(vis>=2)
    p['opacities'][mod]+=.65*w[mod]
    print('stats',len(w),N,'candidate',int(base.sum()),'unguarded',len(ids),'cull',len(rem),'fade',int(mod.sum()),'elapsed',time.time()-start,flush=True)
    np.savez(n+'-cull.npz',removed=np.array(rem),attenuate=mod.nonzero().flatten().cpu().numpy(),importance=w.half().cpu().numpy())
    p={k:x[keep] for k,x in p.items()}
    save(p,dtype,n+'-clean.ply')
    qa(p,n,'clean')
if __name__=='__main__':run(sys.argv[1])
