import sys
from PIL import Image
cls=sys.argv[1]; names=sys.argv[2:]
s=Image.new('RGB',(700*len(names),700))
for k,n in enumerate(names):
    s.paste(Image.open('v_%s_%s.png'%(cls,n)).resize((700,700)),(700*k,0))
s.save('v_%s_sheet.png'%cls)
