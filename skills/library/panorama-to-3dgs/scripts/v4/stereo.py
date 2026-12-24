"""Find fine detail that also matches in neighbouring captures. No test views are read."""
from refit import *
@torch.no_grad()
def proposal(n,tag):
    start=time.time()
    data=np.load(n+'-cal-vits.npz')
    depth=np.load(n+'-depth-vits.npy',mmap_mode='c')
    imgs=np.load(n+'-rgb.npy',mmap_mode='c')
    p,dtype=load(n+'-'+tag+'.ply')
    V=t(data['V']);C=t(data['C']);W=3840;H=1920;F0=W/(2*math.pi)
    out=[];N=len(V)
    div=4
    cache={}
    def frame(i):
        if i not in cache:
            cache[i]=torch.from_numpy(imgs[i]).cuda().float()/255.
        return cache[i]
    for i in range(3,N-3,div):
        cache={j:x for j,x in cache.items() if j>=i-3}
        rgb,D,A,_=erp(p,V[i],W,'pf')
        gt=frame(i)
        diff=(gt-rgb)
        contrast=hp(gt).abs().mean(2)
        err=diff.abs().mean(2)
        rank=(contrast+.016).clamp_max(.19)*err.clamp_max(.25)
        good=(A>.92)&(D>.7)&(D<14.)&(err>.043)&(contrast>.016)
        good[:340]=False;good[1350:]=False
        rank*=good
        # local peaks, maximum one candidate per small image region
        peaks,locations=F.max_pool2d(rank[None],8,8,return_indices=True)
        sel=locations.flatten()[peaks.flatten().topk(6500).indices]
        u=sel%W;v=sel//W
        ray=rays(torch.stack(((u+.5)*2/W-1,(v+.5)*2/H-1),-1))[0]@V[i,:3,:3]
        z=D[v,u]
        prior=torch.from_numpy(depth[i]).cuda().float()[v*512//H,u*1024//W]*float(data['ratio'][i])
        col=gt[v,u]
        # Match on both sides of the reference pose. Restrict search to the existing surface.
        factors=torch.linspace(.885,1.032,25,device='cuda')
        xyz=C[i]+ray[:,None]*z[:,None,None]*factors[None,:,None]
        errors=[]
        for j in (i-1,i+1,i-2,i+2,i-3,i+3):
            a,b,c=((xyz-C[j])@V[j,:3,:3].T).unbind(2)
            g=torch.stack([torch.atan2(a,c)/math.pi,torch.atan2(b,torch.sqrt(a*a+c*c))*(2/math.pi)],-1)
            sample=F.grid_sample(frame(j).permute(2,0,1)[None],g[None],align_corners=False,padding_mode='border')[0].permute(1,2,0)
            errors.append((sample-col[:,None]).abs().mean(-1))
        cost=torch.stack(errors,2)
        match=cost.clamp_max(.13).sort(2).values[:,:,:5].mean(-1)
        val,k=(match+.052*(factors-.975).abs()[None]).min(-1)
        ids=torch.arange(len(k),device='cuda')
        err6=cost[ids,k]
        support=err6<.065
        ok=(support.sum(-1)>=4)&support[:,::2].any(-1)&support[:,1::2].any(-1)&(val<.044)&(k>0)&(k<24)
        ok&=(rank[v,u]>0)&(z>.68*prior)&(z<1.35*prior)&(match.mean(-1)>val+.004)
        scores=(rank[v,u]/(.024+val)).masked_fill(~ok,-1)
        j=scores.topk(1900).indices
        j=j[ok[j]]
        # Keep seeds just above the reference surface, smaller than a few source pixels.
        dist=z[j]*factors[k[j]].clamp_max(.993)
        center=C[i]+ray[j]*dist[:,None]
        color=(col[j]+.48*diff[v[j],u[j]]).clamp(.002,.998)
        scale=(dist/F0*1.14).clamp(.0016,.026)
        out.append(torch.cat([center,color,scale[:,None]],1))
        if i%100==3:print('seed',i,len(j),time.time()-start,flush=True)
    a=torch.cat(out)
    # Avoid multiple highly correlated new carriers in a single voxel.
    b=a.cpu().numpy()
    _,keep=np.unique(np.round(b[:,:3]*240).astype('i'),axis=0,return_index=True)
    np.save(n+'-stereo.npy',b[keep])
    print('DONE',n,len(b),len(keep),time.time()-start,flush=True)
if __name__=='__main__':proposal(*sys.argv[1:3])
