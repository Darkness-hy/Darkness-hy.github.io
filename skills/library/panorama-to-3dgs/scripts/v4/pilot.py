"""Equal-budget ERP comparison at V3 initialization. Do not fit the test views."""
from model import *
import random
def structure(x,y):
    a,b,aa,bb,ab=F.avg_pool2d(torch.stack((x,y,x*x,y*y,x*y)).permute(0,3,1,2),5,stride=3).unbind()
    return 1-(((2*a*b+.0001)*(2*(ab-a*b)+.0009))/((a*a+b*b+.0001)*(aa+bb-a*a-b*b+.0009))).mean()
def split(n,d):
    bounds=(1622,2371) if n=='lab' else (902,1562)
    cap=json.loads(Path('../v2/'+n+'.json').read_text())['frame']
    l,r=(108,158) if n=='lab' else (60,104)
    return np.flatnonzero((d['t']>=cap[l])&(d['t']<=cap[r])).tolist()
def run(n,mode):
    start=time.time()
    rng=random.Random(105)
    d=np.load(n+'-cams.npz');imgs=np.load(n+'-rgb.npy',mmap_mode='c')
    p,dtype=load('../v3/'+n+'-finish.ply')
    ids=split(n,d)
    W=2560
    V=t(d['V'])
    lr={'means':.000019,'scales':.00088,'opacities':.009,'quats':.00026,'dc':.0012,'rest':.00038}
    opt=torch.optim.Adam([dict(params=[p[k]],lr=x,base=x) for k,x in lr.items()],fused=True,eps=1e-15)
    gt={}
    for i in sorted(ids):gt[i]=F.interpolate(torch.from_numpy(imgs[i]).cuda().float().permute(2,0,1)[None],(W//2,W),mode='area')[0].permute(1,2,0).byte()
    print('start',n,mode,len(ids),len(p['means']),flush=True)
    losses=[]
    for e in range(3):
        rng.shuffle(ids)
        for j,i in enumerate(ids):
            k=e*len(ids)+j
            target=gt[i].float()/255.
            rgb,depth,a,info=erp(p,V[i],W,mode)
            h=W//2
            pred=rgb[h//16:3*h//4];truth=target[h//16:3*h//4]
            loss=.64*(pred-truth).abs().mean()+.24*structure(pred,truth)+.67*F.smooth_l1_loss(pred,truth,beta=.20)
            if k==0:print('first',float(loss),float(a.mean()),float(rgb.mean()),flush=True)
            loss.backward()
            for g in opt.param_groups:g['lr']=g['base']*(.24**(k/(3*len(ids))))
            opt.step();opt.zero_grad(set_to_none=True)
            losses.append(loss.detach())
            if j==len(ids)-1 or k==9:
                l=float(torch.stack(losses).mean());losses=[]
                print('step',k+1,l,time.time()-start,flush=True)
                assert np.isfinite(l)
    if mode=='pf':
        import subprocess
        f=n+'-pilot-pf.ply'
        save(p,dtype,f)
        subprocess.run([sys.executable,'model.py',n,'pilot-pf'],check=True)
        Path(f).unlink()
    else:qa(p,n,'pilot-'+mode,True)
    print('COMPLETE',flush=True)
if __name__=='__main__':run(*sys.argv[1:3])
