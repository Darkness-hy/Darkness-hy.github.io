"""Prepare a separate ERP scene for the tangent-view SH3 path. No network calls."""
from pathlib import Path
import json, argparse, shutil, subprocess
import numpy as np
import cv2
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree
from plyfile import PlyData, PlyElement
from run import require,ROOT

FIELDS=['x','y','z','nx','ny','nz']+['f_dc_'+str(i) for i in range(3)]+['f_rest_'+str(i) for i in range(45)]+['opacity']+['scale_'+str(i) for i in range(3)]+['rot_'+str(i) for i in range(4)]

def seed(d,out):
    xyz,rgb=d['P'],d['RGB']
    require(xyz.shape==rgb.shape and xyz.shape[1]==3 and rgb.min()>=0 and rgb.max()>1 and rgb.max()<=255,'need RGB in [0,255]')
    good=np.isfinite(xyz).all(1)&np.isfinite(rgb).all(1)
    if 'N' in d:good &= (d['N'].ravel()>=2)
    if 'E' in d:good &= (d['E'].ravel()<4)
    xyz,rgb=xyz[good],rgb[good]
    require(len(xyz)>=16,'too few points')
    nearest=cKDTree(xyz).query(xyz,k=4)[0][:,1:]
    a=np.zeros((len(xyz),62),dtype='<f4')
    a[:,:3]=xyz
    a[:,6:9]=(rgb.astype('f')/255-.5)/.28209479177387814
    a[:,54]=np.log(.1/.9)
    a[:,55:58]=np.log(nearest.mean(1).clip(.003,.14))[:,None]
    a[:,58]=1.
    pts=a.view(np.dtype([(k,'<f4') for k in FIELDS])).ravel()
    PlyData([PlyElement.describe(pts,'vertex')],byte_order='<').write(str(out))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ['video','poses','frames','out']:ap.add_argument('--'+k,required=True,type=Path)
    ap.add_argument('--initial',type=Path,help='aligned, static SH3 PLY')
    ap.add_argument('--hold',required=True,nargs='+',type=int,help='zero-based registered pose indices')
    a=ap.parse_args()
    src=a.video.resolve()
    d=np.load(a.poses,allow_pickle=False)
    c,r=d['C'],d['R']
    frames=json.loads(a.frames.read_text())
    n=len(c)
    require(n>=4 and c.shape==(n,3) and r.shape==(n,3,3) and np.isfinite(c).all(),'bad extrinsics')
    require(np.allclose(r@r.transpose(0,2,1),np.eye(3),atol=2e-4) and np.allclose(np.linalg.det(r),1,atol=2e-4),'R must be proper OpenCV world-to-camera')
    require(len(frames)==n and all(type(x)==int and x>=0 for x in frames) and min(np.diff(frames))>=2,'need increasing source frame IDs at least 2 apart')
    hold=sorted(set(a.hold))
    require(min(hold)>=0 and max(hold)<n and len(hold)<n,'bad hold indices')
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,nb_frames','-of','json',src]))['streams'][0]
    require((info['width'],info['height'])==(3840,1920),'use a stitched 3840 x 1920 ERP stream')
    if str(info.get('nb_frames','')).isdigit():require(frames[-1]<int(info['nb_frames']),'video too short')
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    for k in ['v3','v4']:shutil.copytree(ROOT/k,out/k,ignore=shutil.ignore_patterns('__pycache__'))
    (out/'v2').mkdir()
    (out/'input/room').mkdir(parents=True)
    (out/'v4/room-hold').mkdir()
    for k in ('v3','v4'):(out/k/'room.mp4').symlink_to(src)
    ply=out/'v2/room-clean.ply'
    if a.initial:
        v=PlyData.read(str(a.initial),mmap='c')['vertex'].data
        require(list(v.dtype.names)==FIELDS and v.itemsize==248 and all(v.dtype[k]==np.dtype('<f4') for k in FIELDS),'PLY layout')
        require(np.isfinite(v.view('<f4')).all() and len(v)>=16,'bad model')
        shutil.copyfile(a.initial,ply)
    else:seed(d,ply)
    views=[]
    for i in hold:
        x,y,z=r[i,2]
        views.append(dict(idx=i,eye=c[i].tolist(),yaw=float(np.degrees(np.arctan2(x,y))),tilt=float(np.degrees(np.arcsin(np.clip(z,-1.,1.)))),title='view '+str(i)))
    (out/'v2/room.json').write_text(json.dumps(dict(frame=frames,R=r.reshape(n,9).tolist(),eye=c.tolist(),hold=hold,views=views)))
    w,h,f=896,800,430.
    y,x=np.mgrid[:h,:w].astype('f')
    ray=np.stack([(x+.5-w/2)/f,(y+.5-h/2)/f,np.ones_like(x)],-1)
    cams=[]
    expr='+'.join('eq(n\\,'+str(frames[i])+')' for i in hold)
    with subprocess.Popen(['ffmpeg','-nostdin','-loglevel','error','-i',src,'-vf','select='+expr,*(['-fps_mode','passthrough'] if b'-fps_mode' in subprocess.check_output(['ffmpeg','-hide_banner','-h','full'],stderr=subprocess.STDOUT) else ['-vsync','0']),'-pix_fmt','bgr24','-f','rawvideo','-'],stdout=subprocess.PIPE) as p:
        for i in hold:
            raw=p.stdout.read(3840*1920*3)
            require(len(raw)==3840*1920*3,'missing video frame')
            im=np.frombuffer(raw,'u1').reshape(1920,3840,3)
            for k in range(4):
                rot=Rotation.from_euler('YX',[90*k,1.25],degrees=True).as_matrix()
                X,Y,Z=(ray@rot.T).transpose(2,0,1)
                u=(np.arctan2(X,Z)*1920/np.pi+1919.5).astype('f')
                v=(np.arctan2(Y,np.hypot(X,Z))*1920/np.pi+959.5).clip(1,1918).astype('f')
                ref=cv2.remap(im,u,v,cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)
                key=f'{i:03d}_{k}'
                require(cv2.imwrite(str(out/'v4/room-hold'/(key+'.png')),ref),'PNG export')
                cams.append(dict(src=i,face=k,model=0,rot=(rot.T@r[i]).tolist(),cam=c[i].tolist(),file=key+'.rgb',holdout=True))
        require(p.wait()==0,'decode error')
    (out/'input/room/cameras.json').write_text(json.dumps(dict(models=[[w,h,f]],cameras=cams)))
    print('poses',n,'hold views',len(cams),'initial',ply)
if __name__=='__main__':main()
