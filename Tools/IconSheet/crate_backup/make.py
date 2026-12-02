import numpy as np
from PIL import Image, ImageFilter
c=Image.open("cut_full.png"); ca=np.asarray(c).copy()
ca[1195:1245,1870:1970,3]=0           # stray yellow specks right of the lock
c=Image.fromarray(ca,"RGBA")
x0,y0,x1,y1=c.getbbox(); cx,cy=(x0+x1)/2,(y0+y1)/2; side=max(x1-x0,y1-y0)
def fit(size,frac):
    s=side/frac; box=(int(cx-s/2),int(cy-s/2),int(cx+s/2),int(cy+s/2))
    return c.crop(box).resize((size,size),Image.LANCZOS)
# 1) backpack icon: transparent, like the old one (content ~80% wide)
fit(512,0.86).save("backpack_crate_box.png")
# 2) item tile: old tile shape + rim, fresh blue radial background, crate with a soft drop shadow
old=Image.open("old_tile.png").convert("RGBA"); oa=np.asarray(old).astype(np.float32)
mask=Image.fromarray((oa[:,:,3]>128).astype(np.uint8)*255)
inner=np.asarray(mask.filter(ImageFilter.MinFilter(13)))>0     # >6 px inside the tile edge
yy,xx=np.mgrid[0:512,0:512].astype(np.float32)
r=np.clip(np.hypot(xx-256,(yy-300)*1.1)/380,0,1)
edge=np.array([55,128,224],np.float32); mid=np.array([80,212,238],np.float32)
g=mid+(edge-mid)*(r**0.8)[...,None]
bg=oa.copy(); bg[inner,:3]=g[inner]
# blend the 6 px band so the rim joins softly
soft=np.asarray(Image.fromarray(inner.astype(np.uint8)*255).filter(ImageFilter.GaussianBlur(2))).astype(np.float32)/255
bg[:,:,:3]=oa[:,:,:3]*(1-soft[...,None])+bg[:,:,:3]*soft[...,None]
tile=Image.fromarray(bg.clip(0,255).astype(np.uint8),"RGBA")
art=fit(512,0.87)
sh=np.asarray(art)[:,:,3].astype(np.float32)
sh=Image.fromarray((sh*0.45).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))
shadow=Image.new("RGBA",(512,512),(10,30,80,0)); shadow.putalpha(sh)
lay=Image.new("RGBA",(512,512)); lay.alpha_composite(shadow,(0,8)); lay.alpha_composite(art)
# keep the art inside the tile
la=np.asarray(lay).copy(); la[:,:,3]=(la[:,:,3].astype(np.float32)*np.asarray(mask.filter(ImageFilter.MinFilter(9)).filter(ImageFilter.GaussianBlur(1))).astype(np.float32)/255).astype(np.uint8)
tile.alpha_composite(Image.fromarray(la,"RGBA"))
tile.save("item_crate_box.png")
side_by=Image.new("RGBA",(1536,512),(40,40,40,255))
side_by.alpha_composite(old,(0,0)); side_by.alpha_composite(tile,(512,0)); side_by.alpha_composite(Image.open("backpack_crate_box.png"),(1024,0))
side_by.convert("RGB").save("compare.png")
