"""Novel camera frames from original PLY, CUDA rasterization and 1.33x supersampling."""
from pathlib import Path
import sys, torch, json, subprocess, numpy as np
from gsplat import rasterization
from plyfile import PlyData
from torch.nn.functional import interpolate
torch.set_num_threads(3)
torch.set_grad_enabled(False)
def t(a):return torch.tensor(np.array(a),dtype=torch.float,device='cuda')
src,path,dst=sys.argv[1:4]
from review import Engine
n,tag=src.split('-')
net=Engine(n,tag)
meta=json.loads(Path(path).read_text())
views=t(meta['views'])
W,H=3200,1800
K=t([[[W*meta['focalW'],0,W/2],[0,W*meta['focalW'],H/2],[0,0,1]]])
bg=t([.295,.29,.275])
pipe=subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-framerate',str(meta['fps']),'-pix_fmt','rgb24','-s','1920x1080','-i','-','-an','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-threads','6','-preset','fast','-crf','13','-movflags','+faststart',dst],stdin=subprocess.PIPE)
for i in range(len(views)):
    image=net.render(views[i:i+1],K,W,H,-1)[None]
    image=interpolate(image.permute(0,3,1,2),size=(1080,1920),mode='bicubic',antialias=True,align_corners=False)
    q=image[0].permute(1,2,0).mul(255).round().clip(0,255).byte().contiguous()
    pipe.stdin.write(q.cpu().numpy().tobytes())
    if i%96==0:print(i,flush=True)
pipe.stdin.close()
assert pipe.wait()==0
print('COMPLETE',len(views),flush=True)
