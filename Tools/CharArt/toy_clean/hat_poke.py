# hat_poke.py -- tex apply(0/1) : Engineer hard hat. Vertices of the head (not hat-coloured) that poke OUT through the
# hat shell (mostly on the decimated match mesh) show as dark slits on top of the hat. Each such vertex goes back
# under the hat surface (nearest hat point minus 1 % of the height along the hat normal).
import bpy, bmesh, sys, json, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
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
    H = max(v.co.z for v in bm.verts) - min(v.co.z for v in bm.verts)
    def colour(f):
        u = sum((l[uvl].uv for l in f.loops), Vector((0, 0))) / len(f.loops)
        return px[min(W - 1, int(u.y % 1 * W)), min(W - 1, int(u.x % 1 * W))]
    hat = set()
    for f in bm.faces:
        if f.calc_center_median().z < 100: continue
        r, g, b = colour(f)
        if r > 90 and g > 0.5 * r and b < 0.6 * g: hat.add(f)
    hv = set(v for f in hat for v in f.verts)
    zmin = min(v.co.z for v in hv)
    sub = bmesh.new()
    vm = {}
    for f in hat:
        vs = []
        for v in f.verts:
            if v not in vm: vm[v] = sub.verts.new(v.co)
            vs.append(vm[v])
        try: sub.faces.new(vs)
        except ValueError: pass
    sub.normal_update()
    bvh = BVHTree.FromBMesh(sub)
    moved = []; cols = []
    ztop = max(v.co.z for v in hv) + 0.1 * H
    for v in bm.verts:
        if v in hv or v.co.z < zmin + 0.02 * H: continue
        # the hat's top surface straight above / at this point: cast down from above the hat
        loc, nrm, idx, dist = bvh.ray_cast(Vector((v.co.x, v.co.y, ztop)), Vector((0, 0, -1)), 2 * H)
        if loc is None or nrm.z < 0.2: continue         # outside the hat's footprint (ears, face) or a steep side
        if v.co.z > loc.z - 0.003 * H:                    # at or above the hat surface: pokes through
            fs = [f for f in v.link_faces]
            c = np.mean([colour(f) for f in fs], 0) if fs else np.zeros(3)
            cols.append(c.round().tolist() + [round(v.co.z - loc.z, 2)])
            moved.append(v)
            if apply: v.co = Vector((v.co.x, v.co.y, loc.z - 0.012 * H))
    rep[on] = dict(hat_faces=len(hat), poking=len(moved), sample_colours=cols[:12])
    if apply:
        bm.normal_update(); bm.to_mesh(me); me.update()
    sub.free(); bm.free()
print("POKE", json.dumps(rep))
if apply:
    bpy.ops.wm.save_mainfile()
