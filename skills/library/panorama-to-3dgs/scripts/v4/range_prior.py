"""Infer spherical ray distance on training exposures in RGB byte range."""
import os,sys,torch,numpy as np,time
os.environ['HF_HUB_OFFLINE']='1'
from nerfstudio360.thirdparty.monocular_depth_unik3d import UniK3D,Spherical
from torch.nn import functional as F
from pathlib import Path
@torch.inference_mode()
def run(n,net,arch):
    start=time.time()
    x=np.load(n+'-rgb.npy',mmap_mode='c')
    H,W=512,1024
    file=n+'-depth-'+arch+'.npy'
    out=np.lib.format.open_memmap(file+'.tmp',mode='w+',dtype='f2',shape=(len(x),H,W))
    for i in range(len(x)):
        rgb=F.interpolate(torch.from_numpy(x[i]).cuda().float().permute(2,0,1)[None],(H,W),mode='area')
        cam=Spherical(params=torch.tensor([1.,1.,1.,1.,float(H),float(W),torch.pi,torch.pi/2]))
        y=net.infer(rgb=rgb,camera=cam,normalize=True)['distance'][0,0].clip(.1,150.)
        out[i]=y.cpu().numpy()
        if i%100==0:
            print(n,i,np.percentile(out[i],[2,50,98]),time.time()-start,flush=True)
    out.flush()
    Path(file+'.tmp').rename(file)
    print('DONE',n,len(x),time.time()-start,flush=True)
arch=sys.argv[1]
net=UniK3D(model='unik3d-'+arch,device='cuda').unik3d_model.eval()
for n in sys.argv[2:]:run(n,net,arch)
