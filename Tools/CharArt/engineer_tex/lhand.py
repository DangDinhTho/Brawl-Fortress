# Run from the project folder: python Tools/CharArt/engineer_tex/blue.py, then lhand.py (inputs: the Meshy texture and the UV triangles exported from ToyEngineer.blend)
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
dst='E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo/'
tris=np.load('Tools/CharArt/engineer_tex/lhand_tris.npy')
for name in ('ToyEngineer_red.png','ToyEngineer_blue.png'):
    im=Image.open(dst+name).convert('RGB'); N=im.size[0]; a=np.asarray(im).astype(np.float32)/255
    reg=Image.new('L',(N,N),0); dr=ImageDraw.Draw(reg)
    for t in tris: dr.polygon([(t[0]*N,(1-t[1])*N),(t[2]*N,(1-t[3])*N),(t[4]*N,(1-t[5])*N)],fill=255,outline=255)
    region=np.asarray(reg.filter(ImageFilter.MaxFilter(5))).astype(np.float32)/255
    r,g,b=a[...,0],a[...,1],a[...,2]; mx=a.max(-1); mn=a.min(-1); s=np.where(mx>0,(mx-mn)/np.maximum(mx,1e-6),0)
    skin=(r>g*1.12)&(g>b*0.85)&(b>0.2)&(r>0.4)
    m=region*(~skin)
    m=np.asarray(Image.fromarray((m*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32)/255
    # skin tone of the hand: median of the skin texels in the region
    sk=a[(region>0.5)&skin]
    tone=np.median(sk,axis=0) if len(sk) else np.array([0.78,0.52,0.47])
    lum=(0.3*r+0.59*g+0.11*b); lt=0.3*tone[0]+0.59*tone[1]+0.11*tone[2]
    k=np.clip(0.75+0.5*(lum/np.maximum(lum[(region>0.5)].mean(),1e-3)-1)*0.6+0.25,0.75,1.12)
    rep=np.clip(tone[None,None,:]*k[...,None],0,1)
    out=a*(1-m[...,None])+rep*m[...,None]
    Image.fromarray((out*255+0.5).astype(np.uint8)).save(dst+name)
    print(name,'changed share',float(m.mean()),'tone',tone)
