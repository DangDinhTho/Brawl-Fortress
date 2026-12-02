# body_normals.py -- tex apply(0/1/-) rad_home rad_lod tol minfaces : smooth shading on the WHOLE toy body, one colour
# region at a time (Tho, 2 Dec 2026: "làm kiểu mịn như thế này cho tất cả material của tất cả nhân vật"). Same smoothing as
# cloth_normals.py (one custom normal per vertex = area-weighted mean of the region's face normals within the radius, faces
# turned the same way only, dot > 0.5), but the regions are found automatically: faces joined by edges whose colour (mean
# of 10 texture samples) stays within `tol` of the region's first (largest) face. Smoothing never crosses a colour border,
# so collars, cuffs, belts, eyes and teeth keep a crisp edge; regions under `minfaces` faces (buttons, specks) are left.
# tol 0 = the whole mesh as one region (no normal break at colour borders: a border between two close colours, the
# Pyro's red shirt / dark red trousers, showed as dark spikes on the match mesh). Run it FIRST; the tuned garment passes of cloth_normals.py (bigger radius, slivers) go on top (guide 16.19 / 16.20).
import bpy, sys, json, numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree
argv = sys.argv[sys.argv.index('--') + 1:]
tex, mode = argv[0], argv[1]
RADS = {"RBody": float(argv[2]), "RBodyLod": float(argv[3])}
TOL, MINF = float(argv[4]), int(argv[5])
D = "E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo/"
im = bpy.data.images.load(D + tex + "_red.png"); W = im.size[0]
px = np.array(im.pixels[:], np.float32).reshape(W, W, 4)[..., :3] * 255
BC = [(.6, .2, .2), (.2, .6, .2), (.2, .2, .6), (1/3, 1/3, 1/3), (.8, .1, .1), (.1, .8, .1), (.1, .1, .8), (.45, .45, .1), (.1, .45, .45), (.45, .1, .45)]
rep = {"tex_name": bpy.context.scene.get("tex_name")}
for on in ("RBody", "RBodyLod"):
    me = bpy.data.objects[on].data; RAD = RADS[on]
    uv = me.uv_layers.active.data
    P = me.polygons
    col = np.zeros((len(P), 3), np.float32)
    for p in P:
        U = [uv[i].uv for i in p.loop_indices][:3]
        col[p.index] = np.mean([px[min(W - 1, int(u.y % 1 * W)), min(W - 1, int(u.x % 1 * W))] for u in (U[0] * a + U[1] * b + U[2] * c for a, b, c in BC)], 0)
    e2f = {}
    for p in P:
        for k in p.edge_keys: e2f.setdefault(k, []).append(p.index)
    reg = np.full(len(P), -1, np.int32); regions = []
    if TOL <= 0: reg[:] = 0; regions.append(list(range(len(P))))      # tol 0: the whole mesh is one region
    for s in sorted(range(len(P)), key=lambda i: -P[i].area):
        if reg[s] >= 0: continue
        ref = col[s]; rid = len(regions); reg[s] = rid; members = [s]; front = [s]
        while front:
            nxt = []
            for i in front:
                for k in P[i].edge_keys:
                    for j in e2f[k]:
                        if reg[j] < 0 and np.linalg.norm(col[j] - ref) < TOL:
                            reg[j] = rid; members.append(j); nxt.append(j)
            front = nxt
        regions.append(members)
    big = [m for m in regions if len(m) >= MINF]
    info = dict(radius=RAD, regions=len(regions), smoothed=len(big), faces=int(sum(len(m) for m in big)), of=len(P))
    if mode != "-":
        cn = [Vector(c.vector) for c in me.corner_normals]
        lp = {li: p for p in P for li in p.loop_indices}
        turn = []
        for members in big:
            kd = KDTree(len(members))
            for n_, i in enumerate(members): kd.insert(P[i].center, n_)
            kd.balance()
            vl = {}
            for i in members:
                for li in P[i].loop_indices: vl.setdefault(me.loops[li].vertex_index, []).append(li)
            for vi, lis in vl.items():
                rf = sum((cn[li] for li in lis), Vector())
                rf = rf.normalized() if rf.length > 1e-8 else lp[lis[0]].normal     # a degenerate corner: its face's normal
                n = Vector()
                for co, k_, d in kd.find_range(me.vertices[vi].co, RAD):
                    q = P[members[k_]]
                    if q.normal.dot(rf) > 0.5: n += q.normal * q.area * (1 - d / RAD * 0.5)
                if n.length == 0: continue
                n.normalize()
                for li in lis:
                    if cn[li].length > 1e-8: turn.append(cn[li].angle(n))
                    cn[li] = n
        t = np.degrees(np.array(turn)) if turn else np.zeros(1)
        info.update(loops=len(turn), turn_mean=round(float(t.mean()), 1), turn_p95=round(float(np.percentile(t, 95)), 1))
        if mode == "1":
            me.normals_split_custom_set([tuple(v) for v in cn]); me.update()
    rep[on] = info
print("BODYNORMALS", json.dumps(rep))
if mode == "1":
    bpy.ops.wm.save_mainfile()
