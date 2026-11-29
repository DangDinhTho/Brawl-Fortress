import sys
from PIL import Image, ImageChops
# big.py out height name1 name2 ... [--box x0,y0,x1,y1 as fractions of the autocropped figure]
out=sys.argv[1]; H=int(sys.argv[2]); box=None; names=[]
for a in sys.argv[3:]:
    if a.startswith('--box='): box=[float(v) for v in a[6:].split(',')]
    else: names.append(a)
ims=[]
for n in names:
    a=Image.open(n if n.endswith('.png') else n+'.png').convert('RGB'); bg=Image.new('RGB',a.size,a.getpixel((2,2)))
    bb=ImageChops.difference(a,bg).getbbox(); a=a.crop(bb)
    if box: a=a.crop((int(a.width*box[0]),int(a.height*box[1]),int(a.width*box[2]),int(a.height*box[3])))
    a=a.resize((max(1,int(a.width*H/a.height)),H)); ims.append(a)
s=Image.new('RGB',(sum(i.width for i in ims)+8*len(ims),H),(40,40,40)); x=0
for i in ims: s.paste(i,(x,0)); x+=i.width+8
s.save(out); print(s.size)
