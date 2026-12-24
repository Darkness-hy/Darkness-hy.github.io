"""Refine fixed camera regions using native pinhole footprints and aligned exposures."""
from scene import *
def run(n):
    start=time.time()
    D=Images(n)
    p,dtype=load(n+'-clean.ply')
    lab=n=='lab'
    old={k:v.detach().clone() for k,v in p.items()}
    ids=[]
    for i,u in enumerate(D.F):
        if lab:
            if u<=43 or 318<=u<=360:ids.append(i)
        elif 45<=u<=109 or 154<=u<=178:ids.append(i)
    D.cache(ids)
    # Supervise the same walls and equipment from more than one direction.
    def order(ep):
        views=[]
        for i in ids:
            a=D.F[i]
            phase=[0,12,-12,0][ep]
            if lab:
                yaws=[0,90,180,270] if a>317 else [0,90,180,270]
                views.extend((i,u+phase,5) for u in yaws)
            else:
                views.extend((i,u+phase,-3) for u in [-57,0,57])
                if D.d['original'][i]:views.append((i,180+phase,14))
        random.Random(381+ep).shuffle(views)
        return views
    epochs=3
    lr=dict(means=.000014,scales=.00075,opacities=.0085,quats=.00026,dc=.0017,rest=.00125)
    opt=torch.optim.Adam([dict(params=[p[k]],lr=v,base=v) for k,v in lr.items()],fused=True,eps=1.e-15)
    gain=torch.nn.Parameter(torch.zeros(D.N,3,device='cuda'))
    exposure=torch.optim.Adam([gain],lr=.002,fused=True)
    print(n,'train',len(ids),len(order(0)),time.time()-start,flush=True)
    losses=[];w,h,f=1160,992,558
    v,u=torch.meshgrid(torch.arange(h,device='cuda'),torch.arange(w,device='cuda'),indexing='ij')
    raylength=torch.sqrt(1+((u+.5-w/2)/f)**2+((v+.5-h/2)/f)**2)
    for ep in range(epochs):
        views=order(ep)
        for j,(i,yaw,pitch) in enumerate(views):
            frac=(ep+j/len(views))/epochs
            V,K,g=D.cam(i,yaw,pitch,w,h,f,.52-.27*frac)
            gt=D.sample(D.frame(i),g)
            gt=(gt+.076*band(gt)).clamp(0,1)
            # Depth supervision is permitted only for consistent, observed surfaces.
            geo=D.geo[D.ix[i]]
            gd=F.grid_sample(geo[None,None],g[:,4::8,4::8],align_corners=False)[0,0]
            rgb,A,inf=pinhole(**make(p),viewmats=V,Ks=K,width=w,height=h,near_plane=.20,far_plane=110.,packed=True,eps2d=.083,render_mode='RGB+ED')
            model=rgb[0,:,:,:3]+(1-A[0])*bg
            dep=rgb[0,4::8,4::8,3]*raylength[4::8,4::8]
            err=(dep-gd)/gd.clamp_min(1)
            good=(A[0,4::8,4::8,0]>.9)&(gd>.7)&(gd<10.)&(err.detach().abs()<.06)
            pred=model*(1+gain[i])
            loss=lossfn(pred,gt)+.15*gain[i].square().sum()+.012*(err.abs()*good).mean()
            loss.backward()
            with torch.no_grad():
                for group in opt.param_groups:group['lr']=group['base']*(.108**frac)
                opt.step();opt.zero_grad(set_to_none=True)
                exposure.step();exposure.zero_grad(set_to_none=True);gain.clamp_(-.12,.12)
                losses.append(loss.detach())
                if j%400==0 or j==len(views)-1:
                    a=float(torch.stack(losses).mean());losses=[]
                    print('step',ep,j,round(a,5),round(time.time()-start,2),flush=True)
                    assert math.isfinite(a)
            del loss,rgb,A,inf,model,dep,err,pred
    with torch.no_grad():
        # Bound the correction of geometry inherited from the previous full-scene fit.
        for k,lim in dict(means=.008,scales=.30,quats=.14,opacities=1.35,rest=.22,dc=.31).items():
            p[k].copy_(old[k]+(p[k]-old[k]).clamp(-lim,lim))
        save(p,dtype,n+'-focus.ply')
        np.save(n+'-gains.npy',gain.cpu().numpy())
        qa(p,n,'focus')
if __name__=='__main__':run(sys.argv[1])
