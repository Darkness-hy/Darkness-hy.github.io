"""SH3 Gaussian scene. All camera matrices are OpenCV world-to-camera in the Blender frame."""
from pathlib import Path
import sys,json,math,time,cv2
import numpy as np,torch
from torch.nn import functional as F
from plyfile import PlyData,PlyElement
from gsplat import rasterization as pinhole
from metrics import score
torch.set_num_threads(4)
cv2.setNumThreads(2)
torch.manual_seed(347)
def t(x):return torch.as_tensor(np.ascontiguousarray(x),dtype=torch.float32,device='cuda')
bg=t([.295,.29,.275])
def load(name):
    ply=PlyData.read(name)['vertex'].data
    dtype=ply.dtype
    a=t(ply.view('f').reshape(len(ply),62))
    p=dict(means=a[:,:3],scales=a[:,55:58],quats=F.normalize(a[:,58:],dim=1),opacities=a[:,54],dc=a[:,None,6:9],rest=a[:,9:54].reshape(-1,3,15).transpose(1,2))
    return {k:torch.nn.Parameter(x.contiguous()) for k,x in p.items()},dtype
@torch.no_grad()
def save(p,dtype,name):
    a=torch.cat([p['means'],torch.zeros_like(p['means']),p['dc'].flatten(1),p['rest'].transpose(1,2).flatten(1),p['opacities'][:,None],p['scales'],F.normalize(p['quats'],dim=-1)],1)
    assert a.isfinite().all()
    v=a.cpu().numpy().view(dtype).reshape(-1)
    PlyData([PlyElement.describe(v,'vertex')],byte_order='<').write(name+'.tmp')
    Path(name+'.tmp').rename(name)
def make(p):
    return dict(means=p['means'],scales=p['scales'].exp(),quats=F.normalize(p['quats'],dim=1),opacities=p['opacities'].sigmoid(),colors=torch.cat([p['dc'],p['rest']],1),sh_degree=3)
def erp(p,V,w,method,grad=False,depth=False):
    q=make(p)
    h=w//2
    c=-V[:3,:3].T@V[:3,3]
    if method=='od':
        from odgs_gaussian_rasterization import GaussianRasterizationSettings,GaussianRasterizer
        rs=GaussianRasterizationSettings(h,w,bg,1.,V.T.contiguous(),3,c,False,False)
        renderer=GaussianRasterizer(raster_settings=rs)
        screenspace=torch.zeros_like(q['means'],requires_grad=grad)
        rgb,D,A,r,*_=renderer(means3D=q['means'],means2D=screenspace,opacities=q['opacities'][:,None],shs=q['colors'],scales=q['scales'],rotations=q['quats'])
        return rgb.permute(1,2,0),D.squeeze(),A.squeeze(),dict(means2d=screenspace,radii=r)
    from gsplat360 import rasterization
    K=t([[[h,0,w/2],[0,h,h/2],[0,0,1]]])
    rgb,A,dist,info=rasterization(**q,viewmats=V[None].contiguous(),Ks=K,width=w,height=h,packed=False,backgrounds=bg[None],near_plane=.20,far_plane=110.,render_mode='RGB+ED',sparse_grad=False,absgrad=grad,distloss=False,eps2d=.082 if method=='classic' else .3,rasterize_mode='classic' if method=='classic' else 'antialiased',camera_model='equirectangular')
    return rgb[0,:,:,:3],rgb[0,:,:,3],A.squeeze(),info
@torch.no_grad()
def qa(p,n,tag,pilot=False):
    qs=make(p)
    meta=json.loads(Path('../input',n,'cameras.json').read_text())
    def view(R,C,w,h,f):
        v=np.eye(4);v[:3,:3]=R;v[:3,3]=-R@C
        K=t([[[2*f,0,w],[0,2*f,h],[0,0,1]]])
        rgb,a,_=pinhole(**qs,viewmats=t([v]),Ks=K,width=2*w,height=2*h,packed=True,eps2d=.20,near_plane=.20,far_plane=110.)
        pred=F.avg_pool2d((rgb+(1-a)*bg)[0].permute(2,0,1),2)
        return pred.permute(1,2,0).mul(255).round().clip(0,255).byte().cpu().numpy()[:,:,::-1]
    rows=[]
    out=Path(n+'-'+tag)
    for c in meta['cameras']:
        if not c['holdout']:continue
        if pilot and c['src'] not in ((117,149) if n=='lab' else (68,96)):continue
        key=Path(c['file']).stem
        gt=cv2.imread(n+'-hold/'+key+'.png')
        pred=view(np.array(c['rot']),np.array(c['cam']),*meta['models'][c['model']])
        rows.append([key,*score(gt,pred)])
    print('QA',n,tag,len(rows),np.round(np.mean([r[1:] for r in rows],axis=0),5),flush=True)
    Path(str(out)+'-hold.json').write_text(json.dumps(rows))
    if not pilot:
        out.mkdir(exist_ok=True)
        for i,v in enumerate(json.loads(Path('../v2/'+n+'.json').read_text())['views']):
            a,b=np.deg2rad([v['yaw'],v['tilt']])
            z=np.array([np.sin(a)*np.cos(b),np.cos(a)*np.cos(b),np.sin(b)])
            x=np.array([np.cos(a),-np.sin(a),0])
            cv2.imwrite(str(out/f'{i}.png'),view(np.stack([x,np.cross(z,x),z]),np.array(v['eye']),1280,720,1280*.51))
    return rows
if __name__=='__main__':
    n,tag=sys.argv[1:3]
    p,dtype=load(n+'-'+tag+'.ply')
    qa(p,n,tag,tag.startswith("pilot-"))
