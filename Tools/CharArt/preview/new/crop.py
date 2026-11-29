import sys
from PIL import Image, ImageChops
# crop.py out name1 name2 ... : autocrop each to its content (bg = corner colour), tile in a row at height 900
out=sys.argv[1]; ims=[]
for n in sys.argv[2:]:
    a=Image.open(n).convert('RGB'); bg=Image.new('RGB',a.size,a.getpixel((2,2)))
    bb=ImageChops.difference(a,bg).getbbox()
    a=a.crop(bb); h=900; a=a.resize((max(1,int(a.width*h/a.height)),h)); ims.append(a)
s=Image.new('RGB',(sum(i.width for i in ims)+10*len(ims),900),(40,40,40)); x=0
for i in ims: s.paste(i,(x,0)); x+=i.width+10
s.save(out)
