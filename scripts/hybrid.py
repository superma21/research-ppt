"""CPU hybrid plate, registration and assessment helpers. RGB arrays throughout."""
from pathlib import Path
from PIL import Image
import numpy as np, cv2, json
def read(path):return np.array(Image.open(path).convert("RGB"))
def save(path,a):Image.fromarray(np.rint(a).clip(0,255).astype('uint8')).save(path)
def warp(a,src,dst,size):
    H=cv2.getPerspectiveTransform(np.float32(src),np.float32(dst))
    if not np.isfinite(H).all() or abs(np.linalg.det(H))<1e-8:raise ValueError("bad landmarks")
    return cv2.warpPerspective(a,H,size,flags=cv2.INTER_LINEAR)
def solve(I,B,support,prior=.48,noise=6):
    # sRGB appearance approximation, solve minimum opacity for in-gamut colors
    d=I.astype('float32')-B
    cap=np.where(d>0,255.-B,B)
    floor=(abs(d)/np.maximum(cap,1)).max(2)
    mag=abs(d).max(2)
    a=np.maximum(floor,prior+(1-prior)*np.clip(mag/125,0,1))
    a*=np.clip(support,0,1)
    F=B+d/np.maximum(a[:,:,None],1/255)
    return np.dstack([F,a*255]).clip(0,255).round().astype('uint8')
def alpha_check(im):
    if im.mode!='RGBA':raise ValueError("Expected RGBA")
    a=np.array(im)[:,:,3]
    if a.min()!=0 or a.max()<32:raise ValueError('no usable alpha')
    return dict(size=im.size,partial=int(((a>0)&(a<255)).sum()),opaque=int((a==255).sum()),clear=int((a==0).sum()),edge=int(sum((z>20).sum() for z in [a[0],a[-1],a[:,0],a[:,-1]])))
def masks(shape,plan):
    ids=np.zeros(shape[:2],np.uint8)
    def region(boxes):
        m=np.zeros_like(ids,bool)
        for x,y,r,b in boxes:
            if not 0<=x<r<=m.shape[1] or not 0<=y<b<=m.shape[0]:raise ValueError('bad mask')
            m[y:b,x:r]=1
        return m
    for i,k in enumerate('FECDB',1):ids[region(plan.get(k,[]))]=i
    out={k:ids==i for i,k in enumerate('AFECDB')}
    out.update({k:region(plan[k]) for k in ('text','art','background')})
    out.update(full=ids>=0,corrected=(ids!=5)&(ids!=4),foreground=~out['background'])
    return ids,out
def score(a,b,m=None):
    assert a.shape==b.shape
    x,y=[cv2.cvtColor(i,cv2.COLOR_RGB2GRAY) for i in (a,b)]
    e,f=[cv2.Canny(i,55,135)>0 for i in (x,y)]
    def cham(u,v):
        return float(cv2.distanceTransform((~u).astype('uint8'),cv2.DIST_L2,0)[v].mean()) if u.any() and v.any() else None
    ds=[cham(e,f),cham(f,e)]
    d=cv2.absdiff(a,b).astype('float32')
    x,y=x.astype('float32'),y.astype('float32')
    vals=[]
    for j,w in enumerate([.0448,.2856,.3001,.2363,.1333]):
        g=lambda a:cv2.GaussianBlur(a,(11,11),1.5)
        u,v=g(x),g(y)
        cs=(2*(g(x*y)-u*v)+58.5225)/(g(x*x)+g(y*y)-u*u-v*v+58.5225)
        s=cs*(2*u*v+6.5025)/(u*u+v*v+6.5025)
        if j==0:ss=s
        vals.append(max(0,float((s if j==4 else cs).mean()))**w)
        x,y=cv2.pyrDown(x),cv2.pyrDown(y)
    rmse=float(np.sqrt((d*d).mean()))
    out=dict(ssim=float(ss.mean()),ms_ssim=float(np.prod(vals)),mae=float(d.mean()),rmse=rmse,psnr=float(20*np.log10(255/rmse)) if rmse else None,chamfer_px=sum(ds)/2 if None not in ds else None)
    if m:
        out['regions']={k:dict(area=float(v.mean()),ssim=float(ss[v].mean()),mae=float(d[v].mean())) if v.any() else dict(area=0) for k,v in m.items()}
    return out
def diffs(a,b,base):
    d=cv2.absdiff(a,b)
    save(str(base)+'-abs.png',d)
    save(str(base)+'-overlay.png',cv2.addWeighted(a,.5,b,.5,0))
    save(str(base)+'-heat.png',cv2.applyColorMap(d.max(2),cv2.COLORMAP_INFERNO)[:,:,::-1])
def de00(x,y):
    # CIEDE2000, unit parametric factors
    L,a,b=np.moveaxis(x,-1,0);l,c,d=np.moveaxis(y,-1,0)
    g=lambda v:np.sqrt(v**7/(v**7+25.**7))
    f=1.5-.5*g((np.hypot(a,b)+np.hypot(c,d))/2)
    A,C=a*f,c*f
    r,s=np.hypot(A,b),np.hypot(C,d)
    h,k=np.degrees(np.arctan2(b,A))%360,np.degrees(np.arctan2(d,C))%360
    zero=r*s==0
    dh=np.where(zero,0,np.where(abs(k-h)<=180,k-h,k-h-360*np.sign(k-h)))
    H=np.where(zero,h+k,np.where(abs(k-h)<=180,(h+k)/2,(h+k+np.where(h+k<360,360,-360))/2))
    cos=lambda v:np.cos(np.radians(v))
    T=1-.17*cos(H-30)+.24*cos(2*H)+.32*cos(3*H+6)-.20*cos(4*H-63)
    V=(s+r)/2
    J=((L+l)/2-50)**2
    dl=(l-L)/(1+.015*J/np.sqrt(20+J));dc=(s-r)/(1+.045*V)
    dt=2*np.sqrt(s*r)*np.sin(np.radians(dh/2))/(1+.015*V*T)
    return np.sqrt(dl**2+dc**2+dt**2-2*g(V)*np.sin(np.radians(60*np.exp(-((H-275)/25)**2)))*dc*dt)
def color_error(a,b):
    lab=lambda t:cv2.cvtColor(t.astype('float32')/255,cv2.COLOR_RGB2LAB)
    return float(de00(lab(a),lab(b)).mean())
