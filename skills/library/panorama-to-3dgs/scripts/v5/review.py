"""V5 independent PLY validation, and same-camera validation with runtime state and reflection layers."""
from scene import *
import light,mirror
def state(n,ix):
    if n=='lab' and 210.5<=ix<=219.25:return 'dim'
    if n=='lab' and 337<=ix<=354.75:return 'hall'
    return 'base'
class Engine:
 def __init__(self,n,tag,use=True):
    self.n=n
    p,_=load(n+'-'+tag+'.ply')
    self.p=make(p);self.colors={'base':self.p['colors']}
    self.refs=None
    if n=='lab' and use:
        for k in ['dim','hall']:
            self.colors[k]=make(light.apply(p,k))['colors']
    if n=='lobby' and use:
        self.refs=t(np.fromfile('mirror.bin','<f4').reshape(-1,8))
 def render(self,V,K,w,h,ix,active=True):
    v=state(self.n,ix) if active else 'base'
    self.p['colors']=self.colors.get(v,self.colors['base'])
    rgb,alpha,_=pinhole(**self.p,viewmats=V,Ks=K,width=w,height=h,near_plane=.20,far_plane=110.,packed=True,eps2d=.20)
    rgb=(rgb+(1-alpha)*bg)[0]
    if self.refs is not None and active:
        table=mirror.lut(self.refs,V,K,w,h)
        rgb+=mirror.render(table,self.refs[:,5:8],h,w)
    return rgb
@torch.no_grad()
def run(n,tag,use):
    net=Engine(n,tag,use)
    dest=Path(n+'-heldout');dest.mkdir(exist_ok=True)
    preset=Path(n+'-crisp');preset.mkdir(exist_ok=True)
    meta=json.load(open('../input/'+n+'/cameras.json'))
    def render(R,C,w,h,f,ix,active):
        v=np.eye(4);v[:3,:3]=R;v[:3,3]=-R@C
        K=t([[[2*f,0,w],[0,2*f,h],[0,0,1]]])
        x=net.render(t([v]),K,2*w,2*h,ix,active)
        return F.avg_pool2d(x.permute(2,0,1),2).permute(1,2,0).mul(255).round().clip(0,255).byte().cpu().numpy()[:,:,::-1].copy()
    rows=[];base=[];px={}
    for c in meta['cameras']:
        if not c['holdout']:continue
        key=Path(c['file']).stem
        gt=cv2.imread(n+'-hold/'+key+'.png')
        args=(np.array(c['rot']),np.array(c['cam']),*meta['models'][c['model']],c['src'])
        a=render(*args,False)
        b=render(*args,True) if n=='lobby' or state(n,c['src'])!='base' else a
        rows.append([key,*score(gt,b)]);base.append([key,*score(gt,a)])
        diff=cv2.absdiff(gt,b);m=diff.max(2)
        heat=cv2.applyColorMap(np.minimum(m.astype('u2')*4,255).astype('u1'),cv2.COLORMAP_INFERNO)
        px[key]=[float(diff.mean()),float((m==0).mean()),float((m>25).mean())]
        for suffix,r in [('',b),('-err',heat),('-base',a)]:
            cv2.imwrite(str(dest/(key+suffix+'.jpg')),np.hstack([gt,r]),[1,94])
    for name,table in [('static',base),('crisp',rows)]:
        print(n,name,len(table),np.mean([r[1:] for r in table],0),flush=True)
        Path(n+'-'+name+'-hold.json').write_text(json.dumps(table))
    Path(n+'-pixels.json').write_text(json.dumps(px))
    for i,v in enumerate(json.load(open('../v2/'+n+'.json'))['views']):
        a,b=np.deg2rad([v['yaw'],v['tilt']])
        z=np.array([np.sin(a)*np.cos(b),np.cos(a)*np.cos(b),np.sin(b)])
        x=np.array([np.cos(a),-np.sin(a),0])
        R=np.stack([x,np.cross(z,x),z])
        for active in (False,True):
            im=render(R,np.array(v['eye']),1280,720,1280*.51,v['idx'],active)
            cv2.imwrite(str(preset/(str(i)+('' if active else '-base')+'.png')),im)
    print('COMPLETE',flush=True)
if __name__=='__main__':run(sys.argv[1],sys.argv[2],len(sys.argv)==3)
