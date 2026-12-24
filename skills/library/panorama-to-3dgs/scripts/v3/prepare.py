from pathlib import Path
import numpy as np,cv2,sys,json,subprocess,time
from scipy.spatial.transform import Rotation
from scipy.interpolate import CubicSpline
from concurrent.futures import ThreadPoolExecutor
from collections import deque
cv2.setNumThreads(1)
name=sys.argv[1];root=Path(name)
meta=json.loads(Path('../v2/'+name+'.json').read_text())
frames=np.array(meta['frame'])
R=np.array(meta['R']).reshape(-1,3,3)
C=np.array(meta['eye'])
rr=CubicSpline(frames,R,axis=0)
cc=CubicSpline(frames,C,axis=0)
# New images midway between original capture poses. No held-out frame is used.
W,H=1232,1100
camlist=[]; groups={};extra=0
for i,j in enumerate(frames):
 for h in (0,1):
    if i==len(frames)-1 and h:continue
    if not h and i in meta['hold']:continue
    if name=='lab' and 211.9<=i+h*.5<=219.7: continue
    no=int((j+frames[i+1])//2 if h else j)
    phase=(((i+h*.5)*.61803398874989)%1-.5)*87
    ori=Rotation.from_matrix(rr(no)).as_matrix()
    pos=cc(no)
    for k in range(4+int(not h and i%2==0)):
        yaw=phase+90*(k%4)
        pitch=1.25 if k<4 else 90
        f=(430 if k<4 else 353)*W/896
        rot=Rotation.from_euler('YX',[yaw,pitch],degrees=True).as_matrix().T @ ori
        v=np.eye(4);v[:3,:3]=rot;v[:3,3]=-rot@pos
        groups.setdefault(no,[]).append((len(camlist),int(k==4),yaw))
        camlist.append([v.tolist(),f,int(h),no])
        extra+=h
maps=[]
for k in range(2):
    y,x=np.mgrid[0:H,0:W].astype('f')
    f=(430,353)[k]*W/896
    dirs=np.stack([(x+.5-W/2)/f,(y+.5-H/2)/f,np.ones_like(x)],-1)@Rotation.from_euler('X',(1.25,90)[k],degrees=True).as_matrix().astype('f').T
    a,b,c=dirs.transpose(2,0,1)
    maps.append((np.arctan2(a,c)*(3840/(2*np.pi))+1919.5,np.clip(np.arctan2(b,np.hypot(a,c))*(1920/np.pi)+959.5,1,1918)))
dst=np.lib.format.open_memmap('xz3-'+name+'.npy',mode='w+',dtype='u1',shape=(len(camlist),H,W,3))
def proc(data,items):
 im=np.frombuffer(data,'u1').reshape(1920,3840,3)
 for j,k,yaw in items:
    u,v=maps[k]
    dst[j]=cv2.remap(im,u+np.float32(yaw*3840/360),v,cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)
cmd=['ffmpeg','-loglevel','error','-threads','6','-i',name+'.mp4','-vf',"select="+'+'.join(f'eq(n\\,{i})' for i in groups),*(['-fps_mode','passthrough'] if b'-fps_mode' in subprocess.check_output(['ffmpeg','-hide_banner','-h','full'],stderr=subprocess.STDOUT) else ['-vsync','0']),'-pix_fmt','rgb24','-f','rawvideo','-']
proc1=subprocess.Popen(cmd,stdout=subprocess.PIPE)
q=deque()
print('begin',name,len(groups),len(camlist),'extra',extra,flush=True)
with ThreadPoolExecutor(4) as pool:
 for j,no in enumerate(groups):
    buf=proc1.stdout.read(3840*1920*3)
    assert len(buf)==3840*1920*3
    q.append(pool.submit(proc,buf,groups[no]))
    if len(q)>6:q.popleft().result()
    if j%150==0:print(j,flush=True)
 for item in q:item.result()
assert not proc1.stdout.read()
assert proc1.wait()==0
dst.flush()
Path(name+'-cams.json').write_text(json.dumps(camlist))
print('COMPLETE',name,len(camlist))
