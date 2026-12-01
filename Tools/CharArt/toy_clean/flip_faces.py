# flip_faces.py -- cls outjson apply(0/1) : faces wound against EVERY edge neighbour (Unity culls them: a black slit
# with the outline behind) are turned round; 2 passes so pairs of flipped faces are caught too. Rims of thin sheets
# (hat brims, glasses) always have a neighbour on their own side and are left alone. Front of the head skipped.
import bpy, bmesh, sys, json, numpy as np
argv = sys.argv[sys.argv.index('--') + 1:]
cls, outj, apply = argv[0], argv[1], argv[2] == "1"
M = json.load(open("E:/UnityProjects/Brawl Fortress/Tools/CharArt/export/ToyN%sRig.M.json" % cls))
neck = M["neck_h"] * M["height"]
rep = {}
for on in ("RBody", "RBodyLod"):
    ob = bpy.data.objects[on]
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.faces.ensure_lookup_table()
    hz = [f.calc_center_median().z > neck for f in bm.faces]
    ys = [f.calc_center_median().y for f in bm.faces if f.calc_center_median().z > neck]
    yc = float(np.median(ys)) if ys else 0
    done = []
    from mathutils.bvhtree import BVHTree
    Hh = M["height"]
    for it in range(3):
        bvh = BVHTree.FromBMesh(bm)
        flip = []
        for f in bm.faces:
            c = f.calc_center_median()
            if c.z > neck and c.y < yc:
                continue
            nbs = [g for e in f.edges for g in e.link_faces if g is not f]
            if len(nbs) < 2 or any(len(e.link_faces) != 2 for e in f.edges):
                continue
            # a twin face on the same vertices (double-sided sheet) is fine
            if any(set(g.verts) == set(f.verts) for v in f.verts for g in v.link_faces if g is not f):
                continue
            if all(f.normal.dot(g.normal) < -0.2 for g in nbs) and f.calc_area() > 0.02:
                # only a real inversion: the face's normal points INTO the body (meets it close by) and the turned
                # normal points out into the open; else turning it shows an inner face (Soldier: black triangles
                # under the strap)
                n = f.normal
                hit = bvh.ray_cast(c + n * 0.002 * Hh, n, 0.4 * Hh)
                # the underside of a strap / sheet lying on the body meets it at once: that face is right as it is
                inward = hit[0] is not None and hit[3] > 0.03 * Hh
                outward_clear = bvh.ray_cast(c - n * 0.002 * Hh, -n, 0.1 * Hh)[0] is None
                if inward and outward_clear:
                    flip.append(f)
        for f in flip:
            f.normal_flip()
            done.append([round(x, 1) for x in f.calc_center_median()] + [round(f.calc_area(), 2)])
        bm.normal_update()
        if not flip:
            break
    if apply:
        bm.to_mesh(ob.data); ob.data.update()
    bm.free()
    rep[on] = done
    print("FLIP", cls, on, len(done))
with open(outj, "w") as fh:
    json.dump(rep, fh)
if apply:
    bpy.ops.wm.save_mainfile()
