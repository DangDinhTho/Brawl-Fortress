# dz.py cls out: changed areas (blue 160 / blue 20 / red 160), before|after crops around clusters of changed pixels
import sys, numpy as np
from PIL import Image
c, out = sys.argv[1:3]
D = r"E:/UnityProjects/Brawl Fortress/Tools/CharArt/preview/check1201/"
tiles = []
for team, yaw in (("blue", "160"), ("blue", "20"), ("red", "160"), ("red", "20")):
    a = np.asarray(Image.open(D + "before_%s_%s_%s.png" % (c, team, yaw)).convert("RGB")).astype(int)
    b = np.asarray(Image.open(D + "after_%s_%s_%s.png" % (c, team, yaw)).convert("RGB")).astype(int)
    d = np.abs(a - b).max(2) > 25
    G = 150; H = a.shape[0] // G
    cells = d[:H * G, :H * G].reshape(H, G, H, G).sum((1, 3))
    for (i, j) in sorted(zip(*np.nonzero(cells > 15)), key=lambda t: -cells[t])[:3]:
        y0, x0 = max(0, i * G - 75), max(0, j * G - 75)
        A = Image.fromarray(a[y0:y0 + 300, x0:x0 + 300].astype(np.uint8)); B = Image.fromarray(b[y0:y0 + 300, x0:x0 + 300].astype(np.uint8))
        t = Image.new("RGB", (610, 300), (255, 255, 255)); t.paste(A, (0, 0)); t.paste(B, (310, 0)); tiles.append(t)
if not tiles:
    print(c, "no change"); sys.exit()
cols = 2; rows = (len(tiles) + 1) // 2
s = Image.new("RGB", (cols * 620, rows * 310), (60, 60, 60))
for k, t in enumerate(tiles): s.paste(t, ((k % cols) * 620, (k // cols) * 310))
s.save(out); print(c, len(tiles), "tiles")
