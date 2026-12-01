# hat_uv.py -- tex apply(0/1) : faces lying in the hard hat (most of the faces around them are hat yellow) whose own UVs
# sample another colour (dark slits / red specks on the hat, mostly on the decimated match mesh: UV corners across
# islands) get the UV centre of the nearest hat-yellow neighbour.
import bpy, bmesh, sys, json, numpy as np
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:]
tex, apply = argv[0], argv[1] == "1"
D = "E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo/"
im = bpy.data.images.load(D + tex + "_red.png"); W = im.size[0]
px = np.array(im.pixels[:], np.float32).reshape(W, W, 4)[..., :3] * 255
BC = [(1 / 3, 1 / 3, 1 / 3), (.7, .15, .15), (.15, .7, .15), (.15, .15, .7), (.96, .02, .02), (.02, .96, .02), (.02, .02, .96),
      (.5, .48, .02), (.02, .5, .48), (.48, .02, .5)]   # corners and edge middles too: a fold of the UVs shows there
rep = {}
for on in ("RBody", "RBodyLod"):
    me = bpy.data.objects[on].data
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    uvl = bm.loops.layers.uv.active
    def samples(f):
        U = [l[uvl].uv for l in f.loops][:3]
        out = []
        for b in BC:
            u = U[0] * b[0] + U[1] * b[1] + U[2] * b[2]
            out.append(px[min(W - 1, int(u.y % 1 * W)), min(W - 1, int(u.x % 1 * W))])
        return out
    def is_hat(c):
        r, g, b = c
        return r > 90 and g > 0.5 * r and b < 0.6 * g
    hatf = {}
    for f in bm.faces:
        if f.calc_center_median().z < 100: continue
        ss = samples(f)
        hatf[f] = sum(is_hat(c) for c in ss)          # 0..4 samples hat-coloured
    odd = []
    for f, k in hatf.items():
        if k == len(BC): continue
        nb = set()
        for v in f.verts:
            for g in v.link_faces:
                if g is not f: nb.add(g)
        if not nb: continue
        frac = np.mean([hatf.get(g, 0) >= len(BC) - 2 for g in nb])
        if frac >= 0.6 and k >= 1: odd.append(f)
    fixed = 0
    for f in odd:
        best = None
        for v in f.verts:
            for g in v.link_faces:
                if hatf.get(g, 0) == len(BC): best = g; break
            if best: break
        if best is None: continue
        c = sum((l[uvl].uv for l in best.loops), Vector((0, 0))) / len(best.loops)
        for l in f.loops: l[uvl].uv = c
        fixed += 1
    rep[on] = dict(odd=len(odd), fixed=fixed, where=[[round(x, 1) for x in f.calc_center_median()] for f in odd[:10]])
    if apply:
        bm.to_mesh(me); me.update()
    bm.free()
print("HATUV", json.dumps(rep))
if apply:
    bpy.ops.wm.save_mainfile()
