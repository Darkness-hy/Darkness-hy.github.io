"""Constrain local updates to physical regions. Keep all distant and occluded surfaces from the full-scene fit."""
from scene import *
@torch.no_grad()
def run(n):
 a,dtype=load(n+'-clean.ply')
 b,_=load(n+'-focus.ply')
 x,y,z=a['means'].T
 def box(x0,x1,y0,y1,z0,z1,w):
    v=torch.stack([x-x0,x1-x,y-y0,y1-y,z-z0,z1-z]).amin(0)
    r=(.5+v/w).clamp(0,1)
    return r*r*(3-2*r)
 if n=='lab':
    robot=box(.2,9.9,.45,6.4,.55,3.12,.72)
    hall=box(9.1,19.0,-7.7,-3.65,-.05,3.72,.65)
    mask=torch.maximum(robot*.84,hall*.85)
 else:
    mask=box(-2.1,6.3,15.8,21.1,-.09,5.95,1.)*.84
 # Preserve large sheets and quaternions of peripheral Gaussians.
 radius=a['scales'].amax(1).exp()
 mask*=((.22-radius)/.11).clamp(0,1)
 print(n,int((mask>0).sum()),flush=True)
 for k in a:
    alpha=mask.reshape(-1,*([1]*(a[k].ndim-1)))
    a[k].lerp_(b[k],alpha)
 save(a,dtype,n+'-zones.ply')
 qa(a,n,'zones')
if __name__=='__main__':run(sys.argv[1])
