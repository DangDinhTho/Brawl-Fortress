import numpy as np
from PIL import Image
im=Image.open("src2.webp").convert("RGB"); a=np.asarray(im).astype(np.float32)
mx=a.max(2); mn=a.min(2)
col=(mx>120)&((mx-mn)>60)
cs=col.mean(0); rs=col.mean(1)
xs=np.flatnonzero(cs>0.3); ys=np.flatnonzero(rs>0.3)
x0,x1,y0,y1=xs[0],xs[-1]+1,ys[0],ys[-1]+1
print("colour box",x0,x1,y0,y1)
# include a thin black rim, like the other item tiles
side=max(x1-x0,y1-y0); rim=int(side*0.025)
cx,cy=(x0+x1)/2,(y0+y1)/2; half=side/2+rim
box=(int(round(cx-half)),int(round(cy-half)),int(round(cx+half)),int(round(cy+half)))
t=im.crop(box).resize((512,512),Image.LANCZOS).convert("RGBA")
o=np.asarray(t).copy()
# rounded-rect alpha (radius 0.13 of the tile, anti-aliased), as cut_tiles does
w=512; rad=0.13*w
yy,xx=np.mgrid[0:w,0:w].astype(np.float32)
px,py=np.abs(xx+0.5-w/2),np.abs(yy+0.5-w/2)
qx,qy=px-(w/2-rad),py-(w/2-rad)
dist=np.hypot(np.maximum(qx,0),np.maximum(qy,0))+np.minimum(np.maximum(qx,qy),0)-rad
o[:,:,3]=(np.clip(0.5-dist,0,1)*255).astype(np.uint8)
Image.fromarray(o,"RGBA").save("item_crate_box2.png")
old=Image.open("old_tile.png").convert("RGBA")
c=Image.new("RGBA",(1024,512),(60,60,60,255)); c.alpha_composite(old); c.alpha_composite(Image.fromarray(o,"RGBA"),(512,0)); c.convert("RGB").save("compare2.png")
