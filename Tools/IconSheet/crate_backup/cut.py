import numpy as np
from PIL import Image, ImageFilter
from collections import deque
im=Image.open("src.webp").convert("RGB"); a=np.asarray(im).astype(np.float32)
H,W=a.shape[:2]
mn=a.min(2); mx=a.max(2)
white=(mn>228)&(mx-mn<18)
lab=np.zeros((H,W),np.int32); wf=white.ravel(); lf=lab.ravel()
sizes=[0]; touch=[False]; cur=0
for start in np.flatnonzero(wf):
    if lf[start]: continue
    cur+=1; q=deque([start]); lf[start]=cur; cnt=0; t=False
    while q:
        p=q.popleft(); cnt+=1; y,x=divmod(p,W)
        if y==0 or x==0 or y==H-1 or x==W-1: t=True
        for d in ((-W) if y>0 else None,(W) if y<H-1 else None,(-1) if x>0 else None,(1) if x<W-1 else None):
            if d is None: continue
            r=p+d
            if wf[r] and not lf[r]: lf[r]=cur; q.append(r)
    sizes.append(cnt); touch.append(t)
sizes=np.array(sizes); touch=np.array(touch)
keep=touch|(sizes>150); keep[0]=False
bg=keep[lab]
bgimg=Image.fromarray((bg*255).astype(np.uint8))
near=(np.asarray(bgimg.filter(ImageFilter.MaxFilter(9)))>0)&~bg
alpha=np.ones((H,W),np.float32); alpha[bg]=0
ca=np.clip((255-a).max(2)/255*1.6,0,1)
alpha[near]=ca[near]
rgb=a.copy(); m=near&(alpha>0.01)
rgb[m]=np.clip((a[m]-255*(1-alpha[m,None]))/alpha[m,None],0,255)
o=Image.fromarray(np.dstack([rgb,alpha*255]).astype(np.uint8),"RGBA")
print(o.getbbox(),cur,int(keep.sum()))
o.save("cut_full.png")
prev=Image.new("RGBA",o.size,(255,0,255,255)); prev.alpha_composite(o); prev.convert("RGB").resize((800,800)).save("prev_magenta.png")
