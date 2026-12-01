# hat_folds.py -- tex apply(0/1) : what hat_fix / hat_uv leave on the Engineer hard hat.
#  * folds: hat faces tilted far from the surface around them (dot < 0.55 with the 2-ring area-weighted normal) shade as
#    small dark triangles in the toon shader. Only THEIR vertices are relaxed (towards the mean of their neighbours),
#    until no hat face is that far off or 12 passes; the rest of the shell (ridge, brim) does not move.
#  * holes: open edges inside the hat (boundary loops of <= 8 edges above z 100) are filled (a slit showing the
#    background through the hat).
import bpy, bmesh, sys, json, numpy as np
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:]
tex, apply = argv[0], argv[1] == "1"
D = "E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo/"
im = bpy.data.images.load(D + tex + "_red.png"); W = im.size[0]
px = np.array(im.pixels[:], np.float32).reshape(W, W, 4)[..., :3] * 255
LIM = 0.55
rep = {}
for on in ("RBody", "RBodyLod"):
    me = bpy.data.objects[on].data
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
    uvl = bm.loops.layers.uv.active
    def is_hat(f):
        if f.calc_center_median().z < 100: return False
        u = sum((l[uvl].uv for l in f.loops), Vector((0, 0))) / len(f.loops)
        r, g, b = px[min(W - 1, int(u.y % 1 * W)), min(W - 1, int(u.x % 1 * W))]
        return r > 90 and g > 0.5 * r and b < 0.6 * g
    hat = set(f for f in bm.faces if is_hat(f))
    hv = set(v for f in hat for v in f.verts)
    # hat vertices whose faces are (nearly) all hat: the brim edge against the head stays put
    inner = set(v for v in hv if sum(f in hat for f in v.link_faces) >= len(v.link_faces) - 1)
    def smooth_normal(f, rings=2):
        seen = {f}; front = [f]
        for _ in range(rings):
            nxt = []
            for g in front:
                for e in g.edges:
                    for h in e.link_faces:
                        if h not in seen: seen.add(h); nxt.append(h)
            front = nxt
        seen.discard(f)
        n = Vector()
        for h in seen: n += h.normal * h.calc_area()
        return n.normalized() if n.length > 0 else n
    def folds():
        return [f for f in hat if f.normal.dot(smooth_normal(f)) < LIM]
    # faces turned clean round (a pleat left by hat_fix's relax): culled in Unity = a hole showing the background
    turned = [f for f in hat if f.normal.dot(smooth_normal(f)) < -0.5]
    for f in turned: f.normal_flip()
    bm.normal_update()
    first = folds()
    where = [[round(x, 1) for x in f.calc_center_median()] + [round(f.normal.dot(smooth_normal(f)), 2)] for f in first[:12]]
    passes = 0; moved = 0.0
    cur = first
    while cur and passes < 12:
        vs = set(v for f in cur for v in f.verts if v in inner)
        if not vs: break
        new = {}
        for v in vs:
            nb = [e.other_vert(v).co for e in v.link_edges]
            new[v] = v.co * 0.4 + sum(nb, Vector()) / len(nb) * 0.6
        for v, co in new.items():
            moved = max(moved, (v.co - co).length); v.co = co
        bm.normal_update(); passes += 1
        cur = folds()
    # holes inside the hat
    bedges = [e for e in bm.edges if e.is_boundary and all(v in hv for v in e.verts)]
    loops = []; seen = set()
    for e in bedges:
        if e in seen: continue
        loop = [e]; seen.add(e); grow = True
        while grow:
            grow = False
            for v in (loop[0].verts[0], loop[-1].verts[1]) if False else [w for x in loop for w in x.verts]:
                for g in v.link_edges:
                    if g.is_boundary and g not in seen and g in set(bedges): seen.add(g); loop.append(g); grow = True
        loops.append(loop)
    filled = 0
    for loop in loops:
        if len(loop) <= 8:
            res = bmesh.ops.holes_fill(bm, edges=loop, sides=0)
            filled += len(res["faces"])
    bm.normal_update()
    rep[on] = dict(hat=len(hat), turned=len(turned), folds_before=len(first), passes=passes, folds_after=len(cur), max_step=round(moved, 2),
                   hat_open_edges=len(bedges), hole_loops=[len(l) for l in loops], filled_faces=filled, where=where)
    if apply:
        bm.to_mesh(me); me.update()
    bm.free()
print("HATFOLDS", json.dumps(rep))
if apply:
    bpy.ops.wm.save_mainfile()
