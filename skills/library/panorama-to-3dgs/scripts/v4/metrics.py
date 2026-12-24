import cv2, numpy as np
def score(raw,pred):
 a,b=(cv2.cvtColor(x,cv2.COLOR_BGR2GRAY).astype('f') for x in (raw,pred))
 alpha=cv2.PSNR(raw,pred)
 G=lambda x:cv2.GaussianBlur(x,(11,11),1.5)
 u,v=G(a),G(b)
 ssim=(((2*u*v+6.5025)*(2*(G(a*b)-u*v)+58.5225))/((u*u+v*v+6.5025)*(G(a*a)+G(b*b)-u*u-v*v+58.5225)))[5:-5,5:-5].mean()
 # Energy of contrast 1-3 px wide; compare with the same camera and pixel sampling.
 def hp(im):return cv2.GaussianBlur(im,(3,3),.64)-cv2.GaussianBlur(im,(13,13),2.)
 g=hp(a);h=hp(b)
 corr=(g*h).sum()/np.sqrt((g*g).sum()*(h*h).sum())
 energy=np.linalg.norm(h)/np.linalg.norm(g)
 ratio=(g*h).sum()/(g*g).sum()
 return [float(t) for t in [alpha,ssim,corr,energy,ratio]]
