import sys, numpy as np
from PIL import Image
from collections import deque
src, out = sys.argv[1], sys.argv[2]
im=np.array(Image.open(src).convert('RGB')).astype(np.float32)
rows=[(66,359),(412,714),(767,1074)]
cols=[[(6,351),(359,643),(664,949),(1023,1369),(1377,1662),(1684,1970)],
      [(32,326),(347,641),(658,952),(1051,1345),(1367,1662),(1678,1972)],
      [(29,326),(345,642),(657,954),(1049,1346),(1366,1663),(1678,1975)]]
names=[['scout','soldier','pyro'],['demoman','heavy','engineer'],['medic','sniper','spy']]
S=360; OUT=256; P=8
for r,(y0,y1) in enumerate(rows):
  for c,(x0,x1) in enumerate(cols[r]):
    cx=(x0+x1)/2; cy=(y0+y1)/2
    X0=int(round(cx-S/2)); Y0=int(round(cy-S/2))
    crop=np.full((S,S,3),255,np.float32)
    sx0=max(X0,0); sy0=max(Y0,0); sx1=min(X0+S,im.shape[1]); sy1=min(Y0+S,im.shape[0])
    crop[sy0-Y0:sy1-Y0, sx0-X0:sx1-X0]=im[sy0:sy1,sx0:sx1]
    # keep only this icon's columns (neighbours may enter the square)
    lx0=x0-X0-P; lx1=x1-X0+P
    crop[:, :max(lx0,0)]=255; crop[:, min(lx1,S):]=255
    mn=crop.min(axis=2)
    # background = near-white region connected to the border
    light=mn>200
    bg=np.zeros((S,S),bool); q=deque()
    for i in range(S):
      for j in (0,S-1):
        for (a,b) in ((i,j),(j,i)):
          if light[a,b] and not bg[a,b]: bg[a,b]=True; q.append((a,b))
    while q:
      a,b=q.popleft()
      for da,db in ((1,0),(-1,0),(0,1),(0,-1)):
        u,v=a+da,b+db
        if 0<=u<S and 0<=v<S and light[u,v] and not bg[u,v]: bg[u,v]=True; q.append((u,v))
    # grow by 2 px to cover the anti-aliased rim, those pixels become black with alpha
    rim=bg.copy()
    for _ in range(2):
      g=rim.copy(); g[1:]|=rim[:-1]; g[:-1]|=rim[1:]; g[:,1:]|=rim[:,:-1]; g[:,:-1]|=rim[:,1:]; rim=g
    lum=crop.mean(axis=2)
    alpha=np.ones((S,S),np.float32)
    edge=rim & ~bg
    alpha[bg]=0
    a_edge=np.clip((255-lum)/235,0,1)
    alpha[edge]=a_edge[edge]
    rgb=crop.copy()
    # edge pixels: un-blend from white (outline is near black)
    for k in range(3):
      ch=rgb[:,:,k]; aa=np.maximum(alpha,1e-3)
      ch[edge]=np.clip((ch[edge]-255*(1-aa[edge]))/aa[edge],0,255)
    rgba=np.dstack([rgb,alpha*255]).clip(0,255).astype(np.uint8)
    img=Image.fromarray(rgba,'RGBA').resize((OUT,OUT),Image.LANCZOS)
    for half,team in ((0,'red'),(1,'blue')):
      if (c>=3)==bool(half):
        img.save(f'{out}/class_emblem_{names[r][c%3]}_{team}.png')
print('ok')
