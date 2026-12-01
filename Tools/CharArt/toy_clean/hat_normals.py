# hat_normals.py -- tex apply(0/1) [radius] : the Engineer hard hat of the match mesh (and the Home mesh) is a faceted
# dome; with the toon ramp (narrow terminator) every facet whose vertex normal leans a little away from the light turns
# into a hard dark triangle on top of the hat. The geometry stays as it is: the hat's corner normals become the
# area-weighted mean of the hat face normals within `radius` (only faces facing the same way, > 0.5, so the brim's top
# and underside are not mixed) and are written as custom normals (toy_pipeline.export_toy exports corner_normals).
import bpy, bmesh, sys, json, numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree
argv = sys.argv[sys.argv.index('--') + 1:]
tex, apply = argv[0], argv[1] == "1"
RAD0 = float(argv[2]) if len(argv) > 2 else 4.0
RADS = {"RBody": RAD0, "RBodyLod": float(argv[3]) if len(argv) > 3 else RAD0}   # [radius] [radius of the match mesh]
D = "E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo/"
im = bpy.data.images.load(D + tex + "_red.png"); W = im.size[0]
px = np.array(im.pixels[:], np.float32).reshape(W, W, 4)[..., :3] * 255
rep = {}
for on in ("RBody", "RBodyLod"):
    ob = bpy.data.objects[on]; me = ob.data; RAD = RADS[on]
    had_custom = me.has_custom_normals
    cn = [Vector(c.vector) for c in me.corner_normals]
    uv = me.uv_layers.active.data
    hat = []
    for p in me.polygons:
        if p.center.z < 100: continue
        u = sum((uv[i].uv for i in p.loop_indices), Vector((0, 0))) / p.loop_total
        r, g, b = px[min(W - 1, int(u.y % 1 * W)), min(W - 1, int(u.x % 1 * W))]
        if r > 90 and g > 0.5 * r and b < 0.6 * g: hat.append(p)
    kd = KDTree(len(hat))
    for i, p in enumerate(hat): kd.insert(p.center, i)
    kd.balance()
    changed = 0; turn = 0.0
    for p in hat:
        for li in p.loop_indices:
            vco = me.vertices[me.loops[li].vertex_index].co
            n = Vector()
            for co, i, d in kd.find_range(vco, RAD):
                q = hat[i]
                if q.normal.dot(p.normal) > 0.5:
                    n += q.normal * q.area * (1 - d / RAD * 0.5)
            if n.length == 0: continue
            n.normalize()
            turn = max(turn, cn[li].angle(n)); cn[li] = n; changed += 1
    rep[on] = dict(radius=RAD, hat_faces=len(hat), loops=changed, max_turn_deg=round(np.degrees(turn), 1), had_custom=had_custom)
    if apply:
        me.normals_split_custom_set([tuple(v) for v in cn]); me.update()
print("HATNORMALS", json.dumps(rep))
if apply:
    bpy.ops.wm.save_mainfile()
