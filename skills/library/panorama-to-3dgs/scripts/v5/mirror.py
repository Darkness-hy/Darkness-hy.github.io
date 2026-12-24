"""Learn view-gated additive 3D Gaussian radiance from virtual lights mirrored across two planes."""
from scene import *
def ramp(x,a,b):
 t0=((x-a)/(b-a)).clamp(0,1)
 return t0*t0*(3-2*t0)
def window(x,a,b,m):
 return ramp(x,a,a+m)*(1-ramp(x,b-m,b))
@torch.no_grad()
def sources(p):
    xyz=p['means'];x,y,z=xyz.T
    lum=(.5+.28209479*p['dc'][:,0]).mean(1)
    keep=(x>-8)&(x<10)&(y>-3)&(y<18.65)&(z>.22)&(z<6.22)&(lum>.57)&(p['opacities']>-2.2)
    ids=keep.nonzero().flatten()
    ids=ids[torch.argsort(lum[ids],descending=True)]
    _,j=np.unique(np.floor(xyz[ids].cpu().numpy()/.070).astype('i'),axis=0,return_index=True)
    ids=ids[torch.as_tensor(np.sort(j),device='cuda')][:65000]
    z0=xyz[ids];rad=p['scales'][ids].exp().amax(1).clamp(.029,.1)
    data=[]
    for k in (0,1):
        mask=(z0[:,2]>(.55 if k==0 else 2.50))
        pos=z0[mask].clone()
        if k==0:pos[:,1]=2*19.47-pos[:,1]
        else:pos[:,2]=-.04-pos[:,2]
        data.append(torch.cat([pos,rad[mask,None],torch.full_like(pos[:,:1],k)],1))
    return torch.cat(data)
def field(pts,V,K,w,h):
    C=-(V[0,:3,:3].T@V[0,:3,3])
    xyz=pts[:,:3]
    vec=xyz-C
    d=vec/vec.norm(dim=1,keepdim=True).clamp_min(.01)
    X,Y,Z=((xyz@V[0,:3,:3].T)+V[0,:3,3]).T
    f=K[0,0,0]
    u=X/Z*f+K[0,0,2];v=Y/Z*f+K[0,1,2]
    ray=vec
    gd=C+ray*((19.47-C[1])/ray[:,1].clamp_min(.001))[:,None]
    gf=C+ray*((-.02-C[2])/ray[:,2].clamp_max(-.001))[:,None]
    door=(window(gd[:,0],-.45,1.26,.085)+window(gd[:,0],3.025,4.76,.085))*window(gd[:,2],.15,2.58,.09)
    door*=ramp(C[1],9.,14.)*(1-ramp(C[1],18.95,19.37))*ramp(d[:,1],.25,.66)*(.62+.38*(1-d[:,1])**2)
    floor=window(gf[:,0],-1.9,5.1,.85)*window(gf[:,1],7.6,18.65,1.25)*window(C[1],6.8,19.45,1.5)*window(C[0],-3.2,6.2,1.25)*ramp(-d[:,2],.12,.25)
    floor*=.28+.72*(1+d[:,2]).clamp(0,1)**3
    weight=torch.where(pts[:,4]<.5,door,floor)
    active=(weight>.003)&(Z>.5)&(u>0)&(v>0)&(u<w)&(v<h)
    ix=active.nonzero().flatten()
    # Isotropic world-space splats. Same first-order perspective projection in the viewer.
    sigma=(f*pts[ix,3]/Z[ix]).clamp(.001, .009*f)
    return ix,u[ix],v[ix],(sigma.square()+.18).sqrt(),weight[ix]
@torch.no_grad()
def lut(pts,V,K,w,h):
    ix,u,v,s,a=field(pts,V,K,w,h)
    # Support to 2.75 standard deviations, split by scale to bound memory.
    addr=[];point=[];gains=[]
    for lo,hi in [(0,1.3),(1.3,2.7),(2.7,5.5),(5.5,11),(11,28)]:
        mask=(s>lo)&(s<=hi)
        if not mask.any():continue
        radius=math.ceil(hi*2.75)
        off=torch.arange(-radius,radius+1,device='cuda')
        for m in mask.nonzero().flatten().split(3000):
            x=off[None,None,:]+u[m,None,None].long()
            y=off[None,:,None]+v[m,None,None].long()
            r=((x+.5-u[m,None,None]).square()+(y+.5-v[m,None,None]).square())/s[m,None,None].square()
            ok=(x>=0)&(x<w)&(y>=0)&(y<h)&(r<7.5625)
            addr.append((y*w+x)[ok])
            point.append(ix[m,None,None].expand_as(r)[ok])
            gains.append((a[m,None,None]*torch.exp(-.5*r))[ok])
    if not addr:return None
    return torch.cat(addr),torch.cat(point),torch.cat(gains)
def render(table,colors,h,w):
    out=colors.new_zeros((w*h,3))
    if table is not None:
        addr,ix,weights=table
        out.index_add_(0,addr,weights[:,None]*colors[ix])
    return out.view(h,w,3)
def fit(tag):
    st=time.time();D=Images('lobby')
    p,dtype=load('lobby-'+tag+'.ply')
    pts=sources(p)
    print('mirrors',len(pts),int(pts[:,4].sum()),flush=True)
    # Fit a plane-conditioned positive radiance correction. No real frames are used at display.
    colors=torch.nn.Parameter(torch.zeros((len(pts),3),device='cuda'))
    opt=torch.optim.Adam([colors],lr=.004,fused=True,eps=1e-12)
    w,h=864,736
    ids=[i for i,u in enumerate(D.F) if (49<=u<=107 or 154<=u<=176) and i%3==0]
    views=[]
    for i in ids:
        x,y,z=D.d['C'][i]
        front=np.degrees(np.arctan2(2.1-x,max(.4,19.47-y)))
        for yaw,pitch in [(int(np.round(front/15)*15),8),(180,19)]:
            views.append((i,yaw,pitch))
    D.cache(ids)
    for ep in range(4):
        random.Random(141+ep).shuffle(views)
        losses=[]
        for j,(i,yaw,pitch) in enumerate(views):
            with torch.no_grad():
                V,K,g=D.cam(i,yaw,pitch,w,h,414.,.22)
                gt=D.sample(D.frame(i),g)
                base,_=render_base(p,V,K,w,h)
                table=lut(pts,V,K,w,h)
                if table is None:continue
                resid=gt-base
            extra=render(table,colors,h,w)
            err=extra-resid
            loss=err.square().mean()+.042*err.abs().mean()+.004*colors.square().mean()+.000044*colors.mean()
            loss.backward()
            opt.param_groups[0]['lr']=.004*(.12**((ep+j/len(views))/4))
            opt.step();opt.zero_grad(set_to_none=True)
            with torch.no_grad():
                colors.clamp_(0,.27)
                losses.append(torch.stack((resid.square().mean(),err.square().mean())))
        print(ep,torch.stack(losses).mean(0).tolist(),time.time()-st,flush=True)
    data=torch.cat((pts,colors),1).detach()
    data=data[colors.amax(1)>.002]
    data.cpu().numpy().astype('<f4').tofile('mirror.bin')
    print('DONE',len(data),int(data[:,4].sum()),flush=True)
from scene import render as render_base
if __name__=='__main__':fit(sys.argv[1])
