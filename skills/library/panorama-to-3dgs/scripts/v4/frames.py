"""Decode all V3 train timestamps as 4K ERP, plus separated, read-only holdouts for quality control."""
import numpy as np,cv2,sys,subprocess,json,time,os
from pathlib import Path
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation
def expr(l):
 if len(l)==1:return 'eq(n\\,'+str(l[0])+')'
 h=len(l)//2
 return '('+expr(l[:h])+'+'+expr(l[h:])+')'
def run(n):
 d=json.loads(Path(f'../v2/{n}.json').read_text())
 tr={c[-1] for c in json.loads(Path(f'../v3/{n}-cams.json').read_text())}
 hold={d['frame'][i] for i in d['hold']}
 assert not hold&tr
 t=sorted(tr)
 poses=CubicSpline(d['frame'],np.array(d['eye']))(t)
 rot=Rotation.from_matrix(CubicSpline(d['frame'],np.array(d['R']).reshape(-1,3,3))(t)).as_matrix()
 cams=np.repeat(np.eye(4)[None],len(t),0)
 cams[:,:3,:3]=rot;cams[:,:3,3]=-np.einsum('bij,bj->bi',rot,poses)
 dst=np.lib.format.open_memmap(n+'-rgb.tmp',mode='w+',dtype='u1',shape=(len(t),1920,3840,3))
 cmd=['ffmpeg','-nostdin','-threads','6','-loglevel','error','-i',n+'.mp4','-an','-vf','select='+expr(t),*(['-fps_mode','passthrough'] if b'-fps_mode' in subprocess.check_output(['ffmpeg','-hide_banner','-h','full'],stderr=subprocess.STDOUT) else ['-vsync','0']),'-pix_fmt','rgb24','-f','rawvideo','-']
 p=subprocess.Popen(cmd,stdout=subprocess.PIPE)
 for i,no in enumerate(t):
    b=p.stdout.read(1920*3840*3)
    assert len(b)==1920*3840*3,(i,len(b))
    dst[i]=np.frombuffer(b,'u1').reshape(1920,3840,3)
    if i%100==0:print(n,i,round(time.time()-start,1),flush=True)
 assert not p.stdout.read(1) and p.wait()==0
 dst.flush()
 np.savez(n+'-cams.npz',V=cams,C=poses,t=t)
 os.replace(n+'-rgb.tmp',n+'-rgb.npy')
 print('READY',n,len(t),round(time.time()-start,2),flush=True)
start=time.time()
for n in sys.argv[1:]:
 if not Path(n+'.mp4').is_file():raise FileNotFoundError(n+'.mp4')
 run(n)
