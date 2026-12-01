# bluefix.py S cls tex_in out_blue [skip_head_front=1]
# Blue team: patches still in the RED team colour (Meshy's blush on skin, red bits on straps / tags that the team
# conversion left) take the colour of the surface around them, keeping each texel's shading.
import sys, json, numpy as np
from PIL import Image, ImageDraw
S, cls, tex, outb = sys.argv[1:5]
skip_head = (sys.argv[5] != "0") if len(sys.argv) > 5 else True
D = "E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo/"
M = json.load(open("E:/UnityProjects/Brawl Fortress/Tools/CharArt/export/ToyN%sRig.M.json" % cls))
img = Image.open(D + "%s_blue.png" % tex).convert("RGB"); W = img.size[0]
a = np.asarray(img).astype(np.float32); out = a.copy()
z = np.load("%s/d/%s_RBody.npz" % (S, cls))
uv, fid, fc, fadj = z["uv"], z["fid"], z["fc"], z["fadj"]
nf = len(fc)
BC = np.array([[1/3, 1/3, 1/3], [.6, .2, .2], [.2, .6, .2], [.2, .2, .6]], np.float32)
p = np.einsum("kj,tjc->tkc", BC, uv)
px = np.clip((p[..., 0] % 1) * W, 0, W - 1).astype(int); py = np.clip((1 - p[..., 1] % 1) * W, 0, W - 1).astype(int)
tc = a[py, px].mean(1)
fs = np.zeros((nf, 3)); fn_ = np.zeros(nf)
np.add.at(fs, fid, tc); np.add.at(fn_, fid, 1)
fcol = fs / np.maximum(fn_, 1)[:, None]


def is_red(c):
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    return (r > 80) & (g < 0.38 * r) & (b < 0.45 * r) & (b >= 0.85 * g)   # crimson team red, not brown hair / orange


H = M["height"]; neck = M["neck_h"] * H
hz = fc[:, 2] > neck; yc = np.median(fc[hz, 1]) if hz.any() else 0
prot = hz & (fc[:, 1] < yc) if skip_head else np.zeros(nf, bool)
tr_ = is_red(a[py, px]).mean(1)
rs = np.zeros(nf); np.add.at(rs, fid, tr_); rs /= np.maximum(fn_, 1)
red = ((rs >= 0.25) | is_red(fcol)) & ~prot
# kept as they are on purpose: the Medic's tie (stays red on the blue team, guide 16.10)
KEEP = {"Medic": [(-7, 7, -30, 0, 78, 95)]}
for x0, x1, y0, y1, z0, z1 in KEEP.get(cls, []):
    red &= ~((fc[:, 0] > x0) & (fc[:, 0] < x1) & (fc[:, 1] > y0) & (fc[:, 1] < y1) & (fc[:, 2] > z0) & (fc[:, 2] < z1))
nb = [[] for _ in range(nf)]
for x, y in fadj:
    nb[x].append(y); nb[y].append(x)
seen = np.zeros(nf, bool); fixed = []
tris_of = [[] for _ in range(nf)]
for t, f in enumerate(fid):
    tris_of[f].append(t)
for f0 in np.where(red)[0]:
    if seen[f0]:
        continue
    comp = []; st = [f0]
    while st:
        x = st.pop()
        if seen[x] or not red[x]:
            continue
        seen[x] = True; comp.append(x); st += nb[x]
    if len(comp) > 400:
        continue
    cs = set(comp); ring = set()
    for x in comp:
        for y in nb[x]:
            if y not in cs:
                ring.add(y)
    # grow the ring one more step for a steadier reference
    ring2 = set(ring)
    for x in ring:
        for y in nb[x]:
            if y not in cs:
                ring2.add(y)
    ring = [y for y in ring2 if not red[y]]
    if len(ring) < 3:
        continue
    rc = fcol[ring]; rm = np.median(rc, 0)
    if is_red(rm):
        continue
    rl = rm.mean() + 1e-3
    for f in comp:
        for t in tris_of[f]:
            q = [(float(u * W % W), float((1 - v) * W % W)) for u, v in uv[t]]
            xs = [c[0] for c in q]; ys = [c[1] for c in q]
            if max(xs) - min(xs) > W / 2 or max(ys) - min(ys) > W / 2:
                continue
            x0, y0 = max(0, int(min(xs)) - 2), max(0, int(min(ys)) - 2)
            x1, y1 = min(W, int(max(xs)) + 3), min(W, int(max(ys)) + 3)
            m = Image.new("L", (x1 - x0, y1 - y0), 0)
            ImageDraw.Draw(m).polygon([(c[0] - x0, c[1] - y0) for c in q], fill=255, outline=255)
            m = np.asarray(m) > 0
            blk = out[y0:y1, x0:x1]
            sel = m & is_red(blk)
            if not sel.any():
                continue
            lum = blk[sel].max(1)            # the red channel carries the shading of a red texel
            k = np.clip(lum / max(1.0, np.median(lum)), 0.75, 1.2)
            blk[sel] = np.clip(rm[None, :] * k[:, None], 0, 255)
    fixed.append(dict(n=len(comp), c=fc[comp].mean(0).round(1).tolist(), was=fcol[comp].mean(0).round().tolist(), now=rm.round().tolist()))
Image.fromarray(out.astype(np.uint8)).save(outb)
json.dump(fixed, open(outb + ".json", "w"))
print(cls, "red patches on blue fixed:", len(fixed), "faces", sum(f["n"] for f in fixed))
for f in sorted(fixed, key=lambda f: -f["n"])[:12]:
    print("  ", f)
