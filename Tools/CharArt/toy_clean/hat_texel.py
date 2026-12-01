# hat_texel.py -- tex apply(0/1) : second pass after hat_uv on the Engineer hard hat. A hat face whose UV triangle,
# sampled densely (36 points), reaches a dark texel (luma < 0.75 x the median of the faces around it) or a texel that is
# not hat-coloured shows a small dark sliver on the shell, mostly on the big faces of the match mesh (its UV triangles
# span seams / dirty texels of the Meshy bake). Such a face takes the UV centre of a clean neighbour (all its samples
# fine), the same way as hat_uv. The brim's underside (normal pointing down) is left alone.
import bpy, bmesh, sys, json, numpy as np
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:]
tex, apply = argv[0], argv[1] == "1"
D = "E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo/"
im = bpy.data.images.load(D + tex + "_red.png"); W = im.size[0]
px = np.array(im.pixels[:], np.float32).reshape(W, W, 4)[..., :3] * 255
N = 7
BC = [((i + .5) / N * (1 - (j + .5) / N), (j + .5) / N) for i in range(N) for j in range(N)]
BC = [(1 - a - b, a, b) for a, b in BC if a + b <= 1]           # points spread over the triangle
BC += [(.96, .02, .02), (.02, .96, .02), (.02, .02, .96)]
LUMA = np.array([.3, .59, .11])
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
        return np.array(out)
    def is_hat(c):
        r, g, b = c
        return r > 90 and g > 0.5 * r and b < 0.6 * g
    hat = {}
    for f in bm.faces:
        if f.calc_center_median().z < 100: continue
        ss = samples(f)
        if is_hat(ss.mean(0)): hat[f] = ss
    lum = {f: float(np.median(ss @ LUMA)) for f, ss in hat.items()}
    dirty = []; clean = set()
    for f, ss in hat.items():
        nb = [lum[g] for v in f.verts for g in v.link_faces if g is not f and g in lum]
        ref = np.median(nb) if nb else lum[f]
        bad = [(c @ LUMA) < 0.75 * ref or not is_hat(c) for c in ss]
        if not any(bad): clean.add(f)
        elif f.normal.z > -0.2: dirty.append(f)
    # small faces that sample no hat colour at all but lie inside the hat (2/3 of the faces around them are hat): a dark
    # speck on the shell, missed above (and by hat_uv, which needs one hat sample)
    areas = sorted(f.calc_area() for f in hat)
    amax = 2 * areas[len(areas) // 2] if areas else 0
    for f in bm.faces:
        if f in hat or f.calc_center_median().z < 100 or f.normal.z <= -0.2 or f.calc_area() > amax: continue
        nb = set(g for v in f.verts for g in v.link_faces if g is not f)
        if nb and sum(g in hat for g in nb) >= 2 * len(nb) / 3: dirty.append(f)
    fixed = 0; where = []
    for f in dirty:
        best = None
        for v in f.verts:
            for g in v.link_faces:
                if g in clean: best = g; break
            if best: break
        if best is None: continue
        c = sum((l[uvl].uv for l in best.loops), Vector((0, 0))) / len(best.loops)
        for l in f.loops: l[uvl].uv = c
        fixed += 1
        if len(where) < 12: where.append([round(x, 1) for x in f.calc_center_median()] + [round(f.calc_area(), 1)])
    rep[on] = dict(hat=len(hat), clean=len(clean), dirty=len(dirty), fixed=fixed, where=where)
    if apply:
        bm.to_mesh(me); me.update()
    bm.free()
print("HATTEXEL", json.dumps(rep))
if apply:
    bpy.ops.wm.save_mainfile()
