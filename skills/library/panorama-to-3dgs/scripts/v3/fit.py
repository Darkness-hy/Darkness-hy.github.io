"""Refine static SH3 Gaussian models. Source imagery is only used during optimization."""
import numpy as np,torch,random,time,sys,math,json,cv2
import torch.nn.functional as F
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree
from pathlib import Path
from plyfile import PlyData,PlyElement
from gsplat import rasterization
from gsplat.strategy.ops import remove,duplicate
from gsplat.utils import normalized_quat_to_rotmat
torch.manual_seed(398);random.seed(398);torch.set_num_threads(4)
torch.backends.cudnn.allow_tf32=True
dev='cuda'
def t(a):return torch.as_tensor(np.ascontiguousarray(a),device=dev,dtype=torch.float)
n=sys.argv[1]
lab=n=='lab'
epochs=int(sys.argv[2])
start=time.time()
cam=json.loads(Path(n+'-cams.json').read_text())
poses=json.loads(Path('../v2/'+n+'.json').read_text())
img=np.load('xz3-'+n+'.npy',mmap_mode='c')
N,H,W,_=img.shape
assert len(cam)==N
V=t([v[0] for v in cam]);K=torch.eye(3,device=dev).repeat(N,1,1)
K[:,0,0]=K[:,1,1]=t([v[1] for v in cam])
K[:,0,2]=W/2;K[:,1,2]=H/2
frames,ix=np.unique([v[-1] for v in cam],return_inverse=True)
ix=ix.tolist()
o=PlyData.read('../v2/'+n+'-clean.ply')['vertex'].data
dtype=o.dtype
a=o.view(np.float32).reshape(-1,62)
C=np.array(poses['eye'])
cc=CubicSpline(np.arange(len(C)),C)(np.arange(0,len(C)-1,.09))
dist,id0=cKDTree(cc).query(a[:,:3],workers=4)
rad=np.exp(a[:,55:58])
print('geometry',len(a),'sigma',np.percentile(rad.max(1),[5,50,90,99]),'alphaLogit',np.percentile(a[:,54],[5,50,90,99]),flush=True)
a=t(a)
p=dict(means=a[:,:3],scales=a[:,55:58],quats=F.normalize(a[:,58:],dim=-1),opacities=a[:,54],
 dc=a[:,6:9].unsqueeze(1),rest=a[:,9:54].reshape(-1,3,15).transpose(1,2))
p={k:torch.nn.Parameter(x.contiguous()) for k,x in p.items()};del a,o
lr=dict(means=.000065,scales=.00255,opacities=.025,quats=.0007,dc=.0027,rest=.000165)
opt={k:torch.optim.Adam([x],lr=lr[k],eps=1e-15,fused=True) for k,x in p.items()}
state={'range':t(dist)}
def new_stats():
 return torch.zeros((len(p['means']),4),device=dev)
stats=new_stats()
bg=t([.295,.29,.275])
@torch.no_grad()
def save(tag):
 v=torch.cat([p['means'],torch.zeros_like(p['means']),p['dc'].flatten(1),p['rest'].transpose(1,2).flatten(1),p['opacities'][:,None],p['scales'],F.normalize(p['quats'],dim=-1)],1)
 assert v.isfinite().all()
 pts=v.cpu().numpy().view(dtype).reshape(-1)
 fname=Path(n+'-'+tag+'.ply')
 tmp=Path(str(fname)+'.tmp')
 PlyData([PlyElement.describe(pts,'vertex')],byte_order='<').write(str(tmp))
 tmp.rename(fname)
 print('SAVE',tag,len(pts),time.time()-start,flush=True)
@torch.no_grad()
def grow(budget):
 # Split elongated detail carriers with strong, repeated image-plane gradients.
 # Preserve the longest-axis second moment and approximately conserve coverage.
 grads,seen,pixels,significant=stats.unbind(1)
 distance=state['range']
 radius,index=p['scales'].max(1)
 score=(grads/seen.clamp_min(2).pow(.70))*((radius.exp()/distance.clamp(.6,8.)).clamp(.001,.016)**.28)
 ok=(significant>=4)&(seen>5)&(radius>math.log(.0016))&(p['opacities']>-3.9)&(distance>.46)&(radius.exp()<distance*.137)
 score[~ok]=0
 ids=torch.topk(score,min(budget,int(ok.sum())),sorted=False).indices
 mask=torch.zeros_like(ok);mask[ids]=True
 ids=mask.nonzero().flatten()
 l=len(ids)
 if not l:return
 normal=normalized_quat_to_rotmat(F.normalize(p['quats'][ids],dim=-1))
 axis=index[ids]
 off=normal[torch.arange(l,device=dev),:,axis]*(.735*radius[ids].exp())[:,None]
 old=len(ok)
 duplicate(p,opt,state,mask)
 right=torch.arange(old,old+l,device=dev)
 p['means'][ids]-=off;p['means'][right]+=off
 for i in (ids,right):
    p['scales'][i,axis]+=math.log(.67)
    p['opacities'][i]=torch.logit((p['opacities'][i].sigmoid()*.82).clamp(1.e-5,.9999))
 print('SUBDIVIDE',l,'total',len(p['means']),flush=True)
 torch.cuda.empty_cache()
def render(i,grad=False):
 return rasterization(means=p['means'],quats=p['quats'],scales=p['scales'].exp(),opacities=p['opacities'].sigmoid(),colors=torch.cat([p['dc'],p['rest']],1),sh_degree=3,viewmats=V[i:i+1],Ks=K[i:i+1],width=W,height=H,near_plane=.2,far_plane=110.,packed=True,absgrad=grad,eps2d=.20)
# Fit smooth residual shifts on image patches before optimizing. Lens stitching and small
# errors in interpolated poses affect sharpness. No corrections are applied at evaluation.
def grid(h,w):
 y,x=torch.meshgrid(torch.arange(h,device=dev),torch.arange(w,device=dev),indexing='ij')
 return torch.stack([(x+.5)*2/w-1,(y+.5)*2/h-1],-1).unsqueeze(0)
gh,gw=H//4,W//4
g=grid(gh,gw);gfull=grid(H,W)
norm=t([2/gw,2/gh])
gray=t([.299,.587,.114])
def blur(z,k):
 return F.avg_pool2d(z,k,stride=1,padding=k//2,count_include_pad=False)
@torch.no_grad()
def register(source,pred):
 def lum(a):
    z=F.avg_pool2d((a*gray).sum(-1).unsqueeze(1),4)
    return z-blur(z,13)
 a,b=lum(source),lum(pred)
 flow=torch.zeros_like(g)
 for it in range(5):
    cur=F.grid_sample(a,g+flow*norm,mode='bilinear',padding_mode='border',align_corners=False)
    err=(b-cur).clamp(-.16,.16)
    z=(cur+b)*.5
    dx=(z.roll(-1,3)-z.roll(1,3))*.5
    dy=(z.roll(-1,2)-z.roll(1,2))*.5
    aa,ab,bb,ax,by=blur(torch.cat([dx*dx,dx*dy,dy*dy,dx*err,dy*err],1),17 if it<2 else 11).chunk(5,1)
    aa=aa+2.e-5;bb=bb+2.e-5
    det=aa*bb-ab*ab
    step=torch.cat([(bb*ax-ab*by)/det,(aa*by-ab*ax)/det],1)
    flow=(flow+.78*blur(step.clamp(-.65,.65),7).permute(0,2,3,1)).clamp(-1.60,1.60)
 flow=blur(flow.permute(0,3,1,2),13)
 return flow
def structure(a,b):
 z=F.avg_pool2d(torch.cat([a,b,a*a,b*b,a*b],dim=0).permute(0,3,1,2),5,stride=2)
 u,v,xx,yy,xy=z.chunk(5,0)
 return 1.-(((2*u*v+.0001)*(2*(xy-u*v)+.0009))/((u*u+v*v+.0001)*(xx+yy-u*u-v*v+.0009))).mean()
def high(z):return z-blur(z.permute(0,3,1,2),5).permute(0,2,3,1)
print('LOAD',n,N,W,H,time.time()-start,flush=True)
gt=torch.from_numpy(img).cuda()
del img
gain=torch.nn.Parameter(torch.zeros(len(frames),3,device=dev))
gainopt=torch.optim.Adam([gain],lr=.00085,fused=True)
# Subpixel grid stored per training camera, with limited displacement and bandwidth.
flowbank=torch.empty((N,2,35,39),device=dev)
with torch.no_grad():
 for i in range(N):
    rgb,alpha,_=render(i)
    target=gt[i:i+1].float()/255
    flow=register(target,rgb+(1-alpha)*bg)
    flowbank[i]=F.interpolate(flow,(35,39),mode='bilinear',align_corners=False)[0]
    if i%500==0: print('ALIGN',i,time.time()-start,flush=True)
 print('shift px',torch.quantile(4*flowbank.abs().flatten(),t([.5,.9,.99])).tolist(),time.time()-start,flush=True)
losses=[]
for ep in range(epochs):
 order=list(range(N));random.shuffle(order)
 densify=ep<2
 for j,i in enumerate(order):
    k=ep*N+j+1; frac=k/(N*epochs)
    target=gt[i:i+1].float()/255.
    shift=F.interpolate(flowbank[i:i+1],(H,W),mode='bilinear',align_corners=False).permute(0,2,3,1)*norm
    target=F.grid_sample(target.permute(0,3,1,2),gfull+shift,mode='bicubic',padding_mode='border',align_corners=False).permute(0,2,3,1)
    target=(target+.30*high(target)).clamp(0,1)
    rgb,alpha,inf=render(i,densify)
    offset=gain[ix[i]]
    pred=(rgb+(1-alpha)*bg)*(1+offset)
    err=pred-target
    loss=.68*err.abs().mean()+.27*structure(pred,target)+.15*high(err).abs().mean()+.18*offset.square().sum()
    loss.backward()
    with torch.no_grad():
        if densify:
            z=inf['means2d'].absgrad.norm(dim=-1)
            ids=inf['gaussian_ids']
            r=inf['radii'].float().amax(dim=-1)
            stats.index_add_(0,ids,torch.stack([z,torch.ones_like(z),r,(z>1.4e-8).float()],1))
        for key,op in opt.items():
            op.param_groups[0]['lr']=lr[key]*(.18 if key=='means' else .27)**frac
            op.step();op.zero_grad(set_to_none=True)
        gainopt.step();gainopt.zero_grad(set_to_none=True);gain.clamp_(-.11,.11)
        losses.append(loss.detach())
        if k in [1,10,50] or k%250==0 or j==N-1:
            l=torch.stack(losses).mean().item();assert math.isfinite(l);losses=[]
            print('TRAIN',k,round(l,6),len(p['means']),round(time.time()-start,2),flush=True)
 if densify:
    grow((490000 if lab else 420000) if ep==0 else (390000 if lab else 320000))
    stats=new_stats()
 if ep==epochs-2:
    with torch.no_grad():
        bad=(p['opacities']<-5.85)|((p['opacities']<-3.8)&(state['range']<.6))
        print('REMOVE',int(bad.sum()),flush=True);remove(p,opt,state,bad)
        torch.cuda.empty_cache()
 if ep==3 and epochs>4:save('mid')
save('detail')
