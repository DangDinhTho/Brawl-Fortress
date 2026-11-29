# Run from the project folder: python Tools/CharArt/engineer_tex/blue.py, then lhand.py (inputs: the Meshy texture and the UV triangles exported from ToyEngineer.blend)
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
im=Image.open('Tools/CharArt/engineer_tex/meshy_tex.png').convert('RGB'); a=np.asarray(im).astype(np.float32)/255
N=im.size[0]
def mask(path,grow):
    m=Image.new('L',(N,N),0); d=ImageDraw.Draw(m)
    for t in np.load(path): d.polygon([(t[0]*N,(1-t[1])*N),(t[2]*N,(1-t[3])*N),(t[4]*N,(1-t[5])*N)],fill=255,outline=255)
    return np.asarray(m.filter(ImageFilter.MaxFilter(grow))).astype(np.float32)/255
region=mask('Tools/CharArt/engineer_tex/worn_tris.npy',7)*(1-mask('Tools/CharArt/engineer_tex/notworn_tris.npy',5))
r,g,b=a[...,0],a[...,1],a[...,2]
mx=a.max(-1); mn=a.min(-1); d=mx-mn
s=np.where(mx>0,d/np.maximum(mx,1e-6),0)
rc=(mx-r)/np.maximum(d,1e-6); gc=(mx-g)/np.maximum(d,1e-6); bc=(mx-b)/np.maximum(d,1e-6)
h=np.where(mx==r,bc-gc,np.where(mx==g,2+rc-bc,4+gc-rc)); h=(h/6)%1; h=np.where(d>1e-6,h,0)*360
hd=np.minimum(h,360-h)
def ss(x,a,b): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
bright=(1-ss(hd,16,24))*ss(s,0.55,0.68)*ss(mx,0.06,0.14)                       # the shirt
cool=np.where(h>180,1.0,1-ss(h,4,9))                                           # magenta side of red .. 6 deg: maroon leather, not skin shadow
dark=cool*(1-ss(hd,22,30))*ss(s,0.26,0.38)*(1-ss(mx,0.40,0.48))*ss(mx,0.05,0.10)   # braces, bib, trousers
m=region*np.maximum(bright,dark)
H=np.full_like(h,214/360.); S=np.clip(s*0.88,0,1); V=np.clip(mx*1.05,0,1)
i=np.floor(H*6).astype(int)%6; f=H*6-np.floor(H*6)
p=V*(1-S); q=V*(1-f*S); t=V*(1-(1-f)*S)
R=np.choose(i,[V,q,p,p,t,V]); G=np.choose(i,[t,V,V,q,p,p]); B=np.choose(i,[p,p,t,V,V,q])
out=a*(1-m[...,None])+np.stack([R,G,B],-1)*m[...,None]
dst='E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo/'
im.save(dst+'ToyEngineer_red.png')
Image.fromarray((np.clip(out,0,1)*255+0.5).astype(np.uint8)).save(dst+'ToyEngineer_blue.png')
# what is still reddish inside the worn region
left=region*(1-m)*((hd<20)&(s>0.3)&(mx>0.1))
print('changed',float(m.mean()),'still reddish in worn region',float(left.mean()))
