"""Fit multi-view stereo residuals and SH3 to the display filter. One PLY per floor."""
from refit import *
@torch.no_grad()
def add(p,n):
    a=t(np.load(n+'-stereo.npy'))
    q=a.new_zeros((len(a),4));q[:,0]=1
    b=dict(means=a[:,:3],dc=(a[:,None,3:6]-.5)/.28209479177,rest=a.new_zeros((len(a),15,3)),scales=a[:,6:].log().repeat(1,3),quats=q,opacities=a.new_full((len(a),),-1.26))
    for k,x in b.items():p[k]=torch.nn.Parameter(torch.cat([p[k],x]))
    print('stereo',len(a),'total',len(p['means']),flush=True)
def fit(n,epochs):
    start=time.time()
    d=np.load(n+'-cal-vits.npz')
    imgs=np.load(n+'-rgb.npy',mmap_mode='c')
    N,H,W,_=imgs.shape
    V=t(d['V']);flow=t(d['flow'])
    p,dtype=load(n+'-sphere.ply')
    add(p,n)
    # Half the original 4K exposures can share the GPU while another job is active.
    bank=torch.from_numpy(imgs[::2].copy()).cuda() if n!='lab' else torch.from_numpy(imgs).cuda()
    roi=slice(112,1432)
    g=angles(H,W)[roi]
    norm=t([8/W,8/H])
    rng=random.Random(1961)
    lr=dict(means=.000018,scales=.00105,opacities=.012,quats=.00029,dc=.00174,rest=.00151)
    losses=[]
    opt=torch.optim.Adam([dict(params=[p[k]],lr=v,base=v,key=k) for k,v in lr.items()],fused=True,eps=1.e-15)
    for ep in range(epochs):
        order=list(range(N));rng.shuffle(order)
        for j,i in enumerate(order):
            k=ep*N+j;frac=k/(epochs*N)
            if n=='lab':target=bank[i]
            elif i%2==0:target=bank[i//2]
            else:target=torch.from_numpy(imgs[i]).cuda()
            target=target.float()/255.
            shift=F.interpolate(flow[i:i+1],(H,W),mode='bilinear',align_corners=False)[0].permute(1,2,0)[roi]
            g2=g+shift*norm*(.58-.30*frac)
            gt=F.grid_sample(target.permute(2,0,1)[None],g2[None],mode='bicubic',padding_mode='border',align_corners=False)[0].permute(1,2,0)
            gt=(gt+.036*hp(gt)).clamp(0,1)
            rgb,D,A,info=erp(p,V[i],W,'classic')
            pred=rgb[roi]
            diff=pred-gt
            # Preserve bright view-dependent details and resist texture in flat regions.
            loss=.33*diff.abs().mean()+.21*structure(pred,gt)+.05*hp(diff).abs().mean()+1.14*F.smooth_l1_loss(pred,gt,beta=.20)
            loss.backward()
            with torch.no_grad():
                for group in opt.param_groups:
                    group['lr']=group['base']*(.088**frac)
                opt.step();opt.zero_grad(set_to_none=True)
                losses.append(loss.detach())
                if k in (0,9,49) or j==N-1 or k%200==199:
                    l=float(torch.stack(losses).mean());losses=[]
                    print('STEP',k+1,round(l,6),round(time.time()-start,1),'GB',round(torch.cuda.max_memory_allocated()/1e9,2),flush=True)
                    assert math.isfinite(l)
            del rgb,A,D,info,loss,pred,diff,gt,target
    save(p,dtype,n+'-polish.ply')
    print('DONE',n,len(p['means']),time.time()-start,flush=True)
if __name__=='__main__':fit(sys.argv[1],int(sys.argv[2]))
