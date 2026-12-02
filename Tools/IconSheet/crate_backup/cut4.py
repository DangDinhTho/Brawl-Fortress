GAP=9
import numpy as np
from PIL import Image, ImageFilter
from collections import deque
im=Image.open("src2.webp").convert("RGB"); a=np.asarray(im).astype(np.float32); H,W=a.shape[:2]
mx=a.max(2); mn=a.min(2)
# inner edge of the tile's black frame: rounded rect x 139..1860, y 168..1825, corner radius 207
X0,X1,Y0,Y1,R=139,1860,168,1825,207
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
cx,cy=(X0+X1)/2,(Y0+Y1)/2; hw,hh=(X1-X0)/2,(Y1-Y0)/2
qx,qy=np.abs(xx-cx)-(hw-R),np.abs(yy-cy)-(hh-R)
sdf=np.hypot(np.maximum(qx,0),np.maximum(qy,0))+np.minimum(np.maximum(qx,qy),0)-R
inside=sdf<-2
light=(mx>105)&inside
dark=Image.fromarray(((mx<=105)|(sdf>=-2)).astype(np.uint8)*255)
barrier=np.asarray(dark.filter(ImageFilter.MaxFilter(GAP)))>0
open_=light&~barrier
def flood(seeds,pas):
    pf=pas.ravel(); lab=np.zeros(H*W,bool); q=deque()
    for s in seeds:
        if pf[s] and not lab[s]: lab[s]=True; q.append(s)
    while q:
        p=q.popleft(); y,x=divmod(p,W)
        for r,ok in ((p-W,y>0),(p+W,y<H-1),(p-1,x>0),(p+1,x<W-1)):
            if ok and pf[r] and not lab[r]: lab[r]=True; q.append(r)
    return lab.reshape(H,W)
pts=[(1000,200),(1000,1800),(300,300),(1700,300),(300,1700),(1700,1700),(600,200),(1400,1800)]
bg=flood([y*W+x for x,y in pts],open_)
for _ in range(GAP//2+1):
    bg=(np.asarray(Image.fromarray(bg.astype(np.uint8)*255).filter(ImageFilter.MaxFilter(3)))>0)&light
pocket=(mx>200)&((mx-mn)>90)&inside&~bg
bg|=flood(np.flatnonzero(pocket.ravel()),open_&~bg&(mx>150))
crate=(sdf<-8)&~bg
near=np.asarray(Image.fromarray(crate.astype(np.uint8)*255).filter(ImageFilter.MaxFilter(13)))>0
keep=crate|((sdf<6)&~inside&near)          # a few px of the frame where the crate is cut by it = its outline
alpha=keep.astype(np.float32)
ring=(np.asarray(Image.fromarray(bg.astype(np.uint8)*255).filter(ImageFilter.MaxFilter(3)))>0)&keep
alpha[ring]=np.clip((150-mx[ring])/80,0,1)
rgb=a.copy(); rgb[ring]=np.minimum(rgb[ring],40)
main=flood([1100*W+1000],alpha>0.05)
print("dropped px",int(((alpha>0.05)&~main).sum()))
alpha[~main]=0
o=Image.fromarray(np.dstack([rgb,alpha*255]).astype(np.uint8),"RGBA")
bb=o.getbbox(); print(bb)
x0,y0,x1,y1=bb; cx,cy=(x0+x1)/2,(y0+y1)/2; s=max(x1-x0,y1-y0)/0.92
c=o.crop((int(cx-s/2),int(cy-s/2),int(cx+s/2),int(cy+s/2))).resize((512,512),Image.LANCZOS)
c.save("backpack_crate_box2.png")
v=Image.new("RGBA",(1024,512),(60,60,60,255)); v.alpha_composite(c); w=Image.new("RGBA",(512,512),(240,240,240,255)); w.alpha_composite(c); v.alpha_composite(w,(512,0)); v.convert("RGB").save("compare3.png")
z=Image.new("RGBA",o.size,(0,255,0,255)); z.alpha_composite(o); z.crop((100,350,600,1200)).save("z4.png")
