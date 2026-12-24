"""Fit sparse Gaussian-colour changes to separate lighting states. No per-pixel field is stored."""
from scene import *
def apply(p,name):
    a=np.fromfile(name+'.bin',dtype='i4').reshape(-1,2)
    ids=torch.from_numpy(a[:,0].copy()).cuda().long()
    change=t(a[:,1].copy().view('i1').reshape(-1,4)[:,:3])/128.
    q=dict(p);q['dc']=p['dc'].detach().clone()
    q['dc'][ids,0]+=change/.28209479177
    return q
def run(tag):
    D=Images('lab')
    p,dtype=load('lab-'+tag+'.ply')
    for x in p.values():x.requires_grad_(False)
    q=make(p)
    original=q.pop('colors')
    meta={}
    for name,lo,hi,sign in [('dim',210.5,219.25,-1),('hall',337.,354.75,1)]:
        start=time.time()
        ids=np.where((D.F>=lo)&(D.F<=hi))[0]
        D.cache(ids)
        # Bias toward the observed exposure, then learn only the changes supported by training views.
        delta=torch.nn.Parameter(torch.zeros_like(p['dc'][:,0]))
        opt=torch.optim.Adam([delta],lr=.016,eps=1.e-12,fused=True)
        w,h,f=864,748,415.
        N=len(ids)*4
        E=6 if name=='dim' else 4
        for ep in range(E):
            losses=[]
            views=[(i,90*k+[0,12,-16,-2,18,0][ep]) for i in ids for k in range(4)]
            random.Random(950+ep).shuffle(views)
            for j,(i,u) in enumerate(views):
                V,K,g=D.cam(i,u,2,w,h,f,.16)
                gt=D.sample(D.frame(i),g)
                colors=torch.cat([original[:,:1]+delta[:,None]/.28209479177,original[:,1:]],1)
                rgb,A,_=pinhole(**q,colors=colors,viewmats=V,Ks=K,width=w,height=h,near_plane=.20,far_plane=110.,packed=True,eps2d=.10)
                pred=(rgb+(1-A)*bg)[0]
                loss=lossfn(pred,gt)+.004*delta.square().mean()
                loss.backward()
                opt.param_groups[0]['lr']=.017*(.065**((ep+j/N)/E))
                opt.step();opt.zero_grad(set_to_none=True)
                with torch.no_grad():
                    delta.clamp_(-.94,.94)
                    losses.append(loss.detach())
                del colors,loss,rgb,A,pred
            print(name,ep,len(views),round(float(torch.stack(losses).mean()),5),time.time()-start,flush=True)
        with torch.no_grad():
            idx=(delta.abs().amax(1)>.009).nonzero().flatten()
            packed=np.zeros((len(idx),2),dtype='<i4')
            packed[:,0]=idx.cpu().numpy()
            packed.view('i1').reshape(-1,8)[:,4:7]=(delta[idx]*128).round().char().cpu().numpy()
            packed.tofile(name+'.bin')
            meta[name]=dict(frames=len(ids),n=len(idx),lo=lo,hi=hi,first=int(D.d['t'][ids[0]]),last=int(D.d['t'][ids[-1]]))
            print(meta[name],flush=True)
            del opt,delta
            qq=apply(p,name)
            rows=qa(qq,'lab',name)
            print('PROFILE',name,[round(r[1],2) for r in rows if r[0].startswith('214' if name=='dim' else '349')],flush=True)
            del qq
    Path('lights.json').write_text(json.dumps(meta,indent=2))
if __name__=='__main__':run(sys.argv[1])
