"""Angular appearance refinement. Refine static SH3 Gaussian models. Source imagery is only used during optimization."""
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
o=PlyData.read(n+'-detail.ply')['vertex'].data
dtype=o.dtype
a=o.view(np.float32).reshape(-1,62)
print('Refining',len(a),flush=True)
a=t(a)
p=dict(means=a[:,:3],scales=a[:,55:58],quats=F.normalize(a[:,58:],dim=-1),opacities=a[:,54],
 dc=a[:,6:9].unsqueeze(1),rest=a[:,9:54].reshape(-1,3,15).transpose(1,2))
p={k:torch.nn.Parameter(x.contiguous()) for k,x in p.items()};del a,o
lr=dict(means=.000028,scales=.00135,opacities=.016,quats=.00040,dc=.0020,rest=.00165)
opt={k:torch.optim.Adam([x],lr=lr[k],eps=1e-15,fused=True) for k,x in p.items()}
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
gt=torch.from_numpy(img)
del img
gain=torch.nn.Parameter(torch.zeros(len(frames),3,device=dev))
gainopt=torch.optim.Adam([gain],lr=.00085,fused=True)
# Subpixel grid stored per training camera, with limited displacement and bandwidth.
flowbank=torch.empty((N,2,35,39),device=dev)
with torch.no_grad():
 for i in range(N):
    rgb,alpha,_=render(i)
    target=gt[i:i+1].to(device=dev,dtype=torch.float,non_blocking=True)/255
    flow=register(target,rgb+(1-alpha)*bg)
    flowbank[i]=F.interpolate(flow,(35,39),mode='bilinear',align_corners=False)[0]
    if i%500==0: print('ALIGN',i,time.time()-start,flush=True)
 print('shift px',torch.quantile(4*flowbank.abs().flatten(),t([.5,.9,.99])).tolist(),time.time()-start,flush=True)
losses=[]
for ep in range(epochs):
 order=list(range(N));random.shuffle(order)
 densify=False
 for j,i in enumerate(order):
    k=ep*N+j+1; frac=k/(N*epochs)
    target=gt[i:i+1].to(device=dev,dtype=torch.float,non_blocking=True)/255.
    shift=F.interpolate(flowbank[i:i+1],(H,W),mode='bilinear',align_corners=False).permute(0,2,3,1)*norm
    target=F.grid_sample(target.permute(0,3,1,2),gfull+shift*(.52-.26*frac),mode='bicubic',padding_mode='border',align_corners=False).permute(0,2,3,1)
    target=(target+.08*high(target)).clamp(0,1)
    rgb,alpha,inf=render(i,densify)
    offset=gain[ix[i]]
    pred=(rgb+(1-alpha)*bg)*(1+offset)
    err=pred-target
    # Give large, coherent errors in reflective regions enough influence to update the SH lobes.
    loss=.36*err.abs().mean()+.24*structure(pred,target)+.044*high(err).abs().mean()+.32*offset.square().sum()
    loss+=.90*F.smooth_l1_loss(pred,target,beta=.195)
    loss.backward()
    with torch.no_grad():
        for key,op in opt.items():
            op.param_groups[0]['lr']=lr[key]*(.18 if key=='means' else .17)**frac
            op.step();op.zero_grad(set_to_none=True)
        gainopt.step();gainopt.zero_grad(set_to_none=True);gain.clamp_(-.11,.11)
        losses.append(loss.detach())
        if k in [1,10,50] or k%250==0 or j==N-1:
            l=torch.stack(losses).mean().item();assert math.isfinite(l);losses=[]
            print('TRAIN',k,round(l,6),len(p['means']),round(time.time()-start,2),flush=True)
save('finish')
