"""Warm-started spherical optimization. Only SH3 and Gaussian geometry are exported."""
from calibrate import *
from pilot import structure
from gsplat.utils import normalized_quat_to_rotmat
import random
def split(p,stats,support,budget):
    # Split carriers with repeated, large, unsigned position gradients on fine structure.
    val,seen,hit=stats.unbind(1)
    size,axis=p['scales'].max(1)
    a=p['opacities'].sigmoid()
    ok=(seen>=6)&(hit>=4)&(a>.05)&(size.exp()>.002)&(size.exp()<.105)&(support>=2)
    rank=val/seen.clamp_min(2).pow(.78)*size.exp().clamp(.003,.025).pow(.23)
    l=min(int(ok.sum()),budget)
    ix=rank.masked_fill(~ok,-1).topk(l).indices
    R=normalized_quat_to_rotmat(F.normalize(p['quats'][ix],dim=1))
    axis=axis[ix]
    shift=R[torch.arange(l,device='cuda'),:,axis]*(.68*size[ix].exp())[:,None]
    for k in p:p[k]=torch.nn.Parameter(torch.cat([p[k],p[k][ix]]))
    jx=torch.arange(len(a),len(a)+l,device='cuda')
    p['means'][ix]-=shift;p['means'][jx]+=shift
    for ids in (ix,jx):
        p['scales'][ids,axis]+=math.log(.71)
        p['opacities'][ids]=torch.logit((a[ix]*.777).clamp(1e-5,.999))
    print('split',l,'candidates',int(ok.sum()),'new',len(p['means']),flush=True)
def hp(x):
    y=x.permute(2,0,1)[None]
    return x-F.avg_pool2d(y,5,1,2,count_include_pad=False)[0].permute(1,2,0)
def fit(n,arch,tag,epochs):
    start=time.time()
    d=np.load(n+'-cal-'+arch+'.npz')
    src=np.load(n+'-rgb.npy',mmap_mode='c')
    N,H,W,_=src.shape
    V=t(d['V']);flow=t(d['flow']);ratios=t(d['ratio'])
    depth=torch.from_numpy(np.load(n+'-depth-'+arch+'.npy',mmap_mode='c')).cuda()
    p,dtype=load('../v3/'+n+'-finish.ply')
    evidence=np.load(n+'-evidence-'+arch+'.npz')
    keep=torch.from_numpy(~evidence['remove']).cuda()
    support=t(evidence['stats'])[keep,2]
    with torch.no_grad():
        p['opacities'][torch.from_numpy(evidence['fade']).cuda()]-=.55
        p={k:torch.nn.Parameter(x[keep].contiguous()) for k,x in p.items()}
    imgs=torch.from_numpy(src).cuda()
    print('loaded',n,N,len(p['means']),time.time()-start,flush=True)
    roi=slice(112,1432)
    g=angles(H,W)[roi]
    norm=t([8/W,8/H])
    gain=torch.nn.Parameter(torch.zeros((N,3),device='cuda'))
    exposure=torch.optim.Adam([gain],lr=.00057,fused=True)
    rng=random.Random(912)
    lr=dict(means=.000020,scales=.0010,opacities=.011,quats=.00031,dc=.00154,rest=.00102)
    stats=torch.zeros(len(p['means']),3,device='cuda')
    losses=[]
    for ep in range(epochs):
        if ep in (0,1):
            opt=torch.optim.Adam([dict(params=[p[k]],lr=v,base=v,key=k) for k,v in lr.items()],fused=True,eps=1.e-15)
        order=list(range(N));rng.shuffle(order)
        for j,i in enumerate(order):
            k=ep*N+j;frac=k/(epochs*N)
            target=imgs[i].float()/255.
            shift=F.interpolate(flow[i:i+1],(H,W),mode='bilinear',align_corners=False)[0].permute(1,2,0)[roi]
            # Keep only smooth training-time residuals from the initial flow solve.
            g2=g+shift*norm*(.73-.23*frac)
            gt=F.grid_sample(target.permute(2,0,1)[None],g2[None],mode='bicubic',padding_mode='border',align_corners=False)[0].permute(1,2,0)
            gt=(gt+.105*hp(gt)).clamp(0,1)
            rgb,D,A,info=erp(p,V[i],W,'pf',ep==0)
            pred=rgb[roi]*(1+gain[i])
            diff=pred-gt
            loss=.41*diff.abs().mean()+.23*structure(pred,gt)+.085*hp(diff).abs().mean()+.97*F.smooth_l1_loss(pred,gt,beta=.185)+.29*gain[i].square().sum()
            # Gated depth at reduced angular resolution. Exclude unobserved and inconsistent returns.
            zz=D[4::8,4::8][14:179]
            prior=F.interpolate(depth[i].float()[None,None],(240,480),mode='bilinear',align_corners=False)[0,0,14:179]*ratios[i]
            residual=zz.clamp_min(.2).log()-prior.clamp_min(.2).log()
            valid=(A[4::8,4::8][14:179]>.92)&(residual.detach().abs()<.18)
            loss=loss+(.006*(1-frac))*(residual.abs()*valid).mean()
            loss.backward()
            with torch.no_grad():
                if ep==0:
                    grad=info['means2d'].absgrad[0].sum(-1)
                    mask=grad>2.e-11
                    stats[:,0]+=grad
                    stats[:,1]+=mask
                    stats[:,2]+=(grad>2.e-8)
                for group in opt.param_groups:
                    group['lr']=group['base']*(.57 if ep==0 else .13**((k-N)/max(1,(epochs-1)*N)))
                opt.step();opt.zero_grad(set_to_none=True)
                exposure.step();exposure.zero_grad(set_to_none=True);gain.clamp_(-.06,.06)
                losses.append(loss.detach())
                if k in (0,9,49) or j==N-1 or k%200==199:
                    l=float(torch.stack(losses).mean());losses=[]
                    print('STEP',k+1,round(l,6),round(time.time()-start,1),'GB',round(torch.cuda.max_memory_allocated()/1e9,2),flush=True)
                    assert math.isfinite(l)
            del rgb,A,D,info,loss,pred,diff,residual,zz,gt,target
        if ep==0 and epochs>1:
            del opt
            with torch.no_grad():split(p,stats,support,255000 if n=='lobby' else 325000)
            torch.cuda.empty_cache()
    save(p,dtype,n+'-'+tag+'.ply')
    print('DONE',n,tag,len(p['means']),time.time()-start,flush=True)
if __name__=='__main__':fit(*sys.argv[1:4],int(sys.argv[4]))
