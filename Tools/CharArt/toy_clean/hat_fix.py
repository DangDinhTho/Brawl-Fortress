# hat_fix.py -- tex apply(0/1) : Engineer hard hat (Tho 1 Dec 2026: "vài chấm trên mũ ... bị hở mesh"). The hat faces
# (yellow texture, above z 100) form a dome: a face whose normal points into the dome is a fold left by Meshy / the LOD
# decimation (culled in Unity: a dark slit into the head). Those faces are turned round, then the vertices of the folded
# faces are relaxed towards their neighbours a few times so the fold flattens out (dome only, nothing else moves).
import bpy, bmesh, sys, json, numpy as np
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:]
tex, apply = argv[0], argv[1] == "1"
D = "E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo/"
im = bpy.data.images.load(D + tex + "_red.png"); W = im.size[0]
px = np.array(im.pixels[:], np.float32).reshape(W, W, 4)[..., :3] * 255
rep = {}
for on in ("RBody", "RBodyLod"):
    me = bpy.data.objects[on].data
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
    uvl = bm.loops.layers.uv.active
    hat = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.z < 100: continue
        u = sum((l[uvl].uv for l in f.loops), Vector((0, 0))) / len(f.loops)
        r, g, b = px[min(W - 1, int(u.y % 1 * W)), min(W - 1, int(u.x % 1 * W))]
        if r > 90 and g > 0.5 * r and b < 0.6 * g: hat.append(f)
    hs = set(hat)
    # grow by one ring: folded faces sample odd colours too
    ring = set()
    for f in hat:
        for v in f.verts:
            for g in v.link_faces:
                if g not in hs and g.calc_center_median().z > 100: ring.add(g)
    hat_all = list(hs | ring)
    # a fold disagrees with the surface around it: area-weighted normal of the faces within 3 rings (the brim's underside
    # agrees with its own neighbours, so it is left alone)
    def smooth_normal(f):
        seen = {f}; front = [f]
        for _ in range(3):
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
    inward = [f for f in hat_all if f.normal.dot(smooth_normal(f)) < -0.3]
    for f in inward: f.normal_flip()
    # relax the folded faces' vertices (and one ring) a few times
    vs = set(v for f in inward for v in f.verts)
    for it in range(6):
        new = {}
        for v in vs:
            nb = [e.other_vert(v).co for e in v.link_edges]
            if nb: new[v] = v.co * 0.5 + sum(nb, Vector()) / len(nb) * 0.5
        for v, co in new.items(): v.co = co
    bm.normal_update()
    left = [f for f in hat_all if f.normal.dot(smooth_normal(f)) < -0.3]
    rep[on] = dict(hat=len(hat), checked=len(hat_all), turned=len(inward), relaxed_verts=len(vs), still_inward=len(left))
    if apply:
        bm.to_mesh(me); me.update()
    bm.free()
print("HATFIX", json.dumps(rep))
if apply:
    bpy.ops.wm.save_mainfile()
