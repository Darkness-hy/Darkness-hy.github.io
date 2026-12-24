"""Common pinhole supervision from training panoramas. All model parameters use Blender axes."""
from model import *
from scipy.spatial.transform import Rotation
import random
class Images:
 def __init__(self,n):
    self.n=n;self.d=np.load(n+'-data.npz')
    self.F=self.d['anchor'];self.N=len(self.F)
    self.V=t(self.d['V']);self.C=t(self.d['C'])
    self.src=np.load(n+'-rgb.npy',mmap_mode='c')
    self.lens=t(np.load(n+'-lens.npz')['field']);self.flow=t(np.load('../v4/'+n+'-cal-vits.npz')['flow'])*4
    self.ix=self.d['idx'].tolist()
    self.geo=t(np.load(n+'-geo.npz')['depth'])
    self.grids={}
 def cache(self,ids):
    self.bank={}
    for i in sorted(set(ids)):
        self.bank[i]=torch.from_numpy(self.src[i]).cuda()
 def frame(self,i):
    x=self.bank[i] if hasattr(self,'bank') and i in self.bank else torch.from_numpy(self.src[i]).cuda()
    return x.permute(2,0,1)[None].float()/255.
 def cam(self,i,yaw,pitch,w=1024,h=880,f=496.,corr=.36):
    key=(yaw,pitch,w,h,f)
    if key not in self.grids:
        r=t(Rotation.from_euler('YX',[yaw,pitch],degrees=True).as_matrix())
        v,u=torch.meshgrid(torch.arange(h,device='cuda'),torch.arange(w,device='cuda'),indexing='ij')
        a,b,c=(torch.stack([(u+.5-w/2)/f,(v+.5-h/2)/f,torch.ones_like(v)],-1)@r.T).unbind(-1)
        g=torch.stack((torch.atan2(a,c)/math.pi,torch.atan2(b,torch.sqrt(a*a+c*c))*(2/math.pi)),-1)[None]
        R=torch.eye(4,device='cuda');R[:3,:3]=r.T
        K=t([[[f,0,w/2],[0,f,h/2],[0,0,1]]])
        self.grids[key]=g,R,K
    g,R,K=self.grids[key]
    j=self.ix[i]
    if corr:
        xy=corr*self.flow[j]+(.70-corr)*self.lens[j]
        g=g+F.grid_sample(xy[None],g,align_corners=False,padding_mode='border').permute(0,2,3,1)*t([1/1920,1/960])
    return (R@self.V[i])[None],K,g
 def sample(self,img,g):
    return F.grid_sample(img,g,mode='bicubic',padding_mode='border',align_corners=False)[0].permute(1,2,0).clamp(0,1)
def render(p,V,K,w,h,grad=False):
    col,A,info=pinhole(**make(p),viewmats=V,Ks=K,width=w,height=h,near_plane=.20,far_plane=110.,packed=True,eps2d=.115,absgrad=grad)
    return (col+(1-A)*bg)[0],info
def band(x):
    return x-F.avg_pool2d(x.permute(2,0,1)[None],5,1,2,count_include_pad=False)[0].permute(1,2,0)
def lossfn(a,b):
    l1=(a-b).abs().mean()
    u,v,aa,bb,ab=F.avg_pool2d(torch.stack((a,b,a*a,b*b,a*b)).permute(0,3,1,2),5,3).unbind()
    ssim=((2*u*v+.0001)*(2*(ab-u*v)+.0009)/((u*u+v*v+.0001)*(aa+bb-u*u-v*v+.0009))).mean()
    return .34*l1+.20*(1-ssim)+1.07*F.smooth_l1_loss(a,b,beta=.165)+.08*band(a-b).abs().mean()
