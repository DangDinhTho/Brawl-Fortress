import sys, numpy as np
from PIL import Image, ImageFilter, ImageDraw
src = sys.argv[1]
im = np.asarray(Image.open(src).convert('RGB')).astype(np.float32)
H, W, _ = im.shape
lum = im.mean(2); sat = im.max(2) - im.min(2)
dark = lum < 95
dm = Image.fromarray((dark*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
dark = np.asarray(dm) > 127
m = Image.fromarray(np.where(dark, 0, 255).astype(np.uint8)).copy()
for (x,y) in [(x,0) for x in range(0,W,7)]+[(x,H-1) for x in range(0,W,7)]+[(0,y) for y in range(0,H,7)]+[(W-1,y) for y in range(0,H,7)]:
    if m.getpixel((x,y))==255: ImageDraw.floodfill(m,(x,y),128)
outside = np.asarray(m)==128
solid = ~outside
# antialias the solid edge: 1px feather
sa = Image.fromarray((solid*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
sa = np.asarray(sa).astype(np.float32)/255
sa = np.where(solid, 1.0, sa)
# saturated decoration outside (flames, sparkles)
fa = np.clip((sat - 70) / 70, 0, 1)
fa = np.where(outside, fa, 0)
fa = np.asarray(Image.fromarray((fa*255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3))).astype(np.float32)/255
a = np.maximum(sa, fa)
art = np.dstack([im, a*255]).astype(np.uint8)
for name, x0, x1, col in [('red', 0, 1000, (255, 110, 30)), ('blue', 1000, 2000, (50, 165, 255))]:
    part = Image.fromarray(art[:, x0:x1], 'RGBA')
    al = part.getchannel('A')
    glow_a = np.asarray(al.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(22))).astype(np.float32) * 0.55
    glow = Image.fromarray(np.dstack([np.full(glow_a.shape+(3,), col, np.float32), glow_a]).astype(np.uint8), 'RGBA')
    glow.alpha_composite(part)
    bb = glow.getchannel('A').point(lambda v: 255 if v > 6 else 0).getbbox()
    g = glow.crop(bb)
    s = max(g.size) + 16
    sq = Image.new('RGBA', (s, s), (0,0,0,0)); sq.paste(g, ((s-g.size[0])//2, (s-g.size[1])//2))
    sq = sq.resize((1024, 1024), Image.LANCZOS)
    sq.save(f'team_{name}.png')
    print(name, bb, s)
