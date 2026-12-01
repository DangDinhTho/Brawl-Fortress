# hat_smooth.py -- tex apply(0/1) : light Laplacian smoothing of the hard hat's vertices (only vertices whose faces are
# ALL hat-yellow, so the brim edge and the head are not touched): the folds left on the shell (dark slivers in the toon
# shading) flatten out. Match mesh 4 passes, Home mesh 2 (it is finer and had fewer folds).
import bpy, bmesh, sys, json, numpy as np
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:]
tex, apply = argv[0], argv[1] == "1"
D = "E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo/"
im = bpy.data.images.load(D + tex + "_red.png"); W = im.size[0]
px = np.array(im.pixels[:], np.float32).reshape(W, W, 4)[..., :3] * 255
rep = {}
for on, passes in (("RBody", 2), ("RBodyLod", 4)):
    me = bpy.data.objects[on].data
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    uvl = bm.loops.layers.uv.active
    def hat_face(f):
        if f.calc_center_median().z < 100: return False
        u = sum((l[uvl].uv for l in f.loops), Vector((0, 0))) / len(f.loops)
        r, g, b = px[min(W - 1, int(u.y % 1 * W)), min(W - 1, int(u.x % 1 * W))]
        return r > 90 and g > 0.5 * r and b < 0.6 * g
    hf = {f: hat_face(f) for f in bm.faces}
    vs = [v for v in bm.verts if v.link_faces and all(hf[f] for f in v.link_faces) and not v.is_boundary]
    moved = 0.0
    for it in range(passes):
        new = {}
        for v in vs:
            nb = [e.other_vert(v).co for e in v.link_edges]
            new[v] = v.co * 0.65 + sum(nb, Vector()) / len(nb) * 0.35
        for v, co in new.items():
            moved = max(moved, (v.co - co).length); v.co = co
    bm.normal_update()
    rep[on] = dict(verts=len(vs), max_step=round(moved, 3))
    if apply:
        bm.to_mesh(me); me.update()
    bm.free()
print("HATSMOOTH", json.dumps(rep))
if apply:
    bpy.ops.wm.save_mainfile()
