"""Ray distances to the actual Blender-exported envelope at V4 training poses."""
from pathlib import Path
import numpy as np,sys,time,trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
import argparse
def run(path,cal,out):
    if out.exists():raise FileExistsError(out)
    out.parent.mkdir(parents=True,exist_ok=True)
    ts=time.time()
    n=path.stem
    mesh=trimesh.load_scene(path,process=False,skip_materials=True).to_geometry()
    mesh.apply_transform([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]])
    print(n,mesh.bounds,len(mesh.faces),flush=True)
    inter=RayMeshIntersector(mesh)
    d=np.load(cal,allow_pickle=False)
    h,w=128,256
    v,u=np.mgrid[:h,:w]
    x=((u+.5)/w-.5)*2*np.pi;y=((v+.5)/h-.5)*np.pi
    r=np.stack([np.cos(y)*np.sin(x),np.sin(y),np.cos(y)*np.cos(x)],2).reshape(-1,3)
    ds=[]
    for i,(C,V) in enumerate(zip(d['C'],d['V'])):
        rays=r@V[:3,:3]
        hit,idx,_=inter.intersects_location(np.broadcast_to(C,rays.shape).copy(),rays,multiple_hits=False)
        depth=np.zeros(h*w,dtype='f')
        depth[idx]=np.linalg.norm(hit-C,axis=1)
        ds.append(depth.reshape(h,w))
        if i%150==0:print(n,i,round(time.time()-ts,2),flush=True)
    np.savez_compressed(out,depth=np.array(ds,dtype='f2'),t=d['t'])
    print('READY',n,round(time.time()-ts,2),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['glb','cal','out']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    run(args.glb,args.cal,args.out)
