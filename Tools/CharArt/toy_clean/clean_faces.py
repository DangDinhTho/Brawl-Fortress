# clean_faces.py -- cls tex outjson apply(0/1) [objs]
# (1) small holes (<= 8 boundary verts, < 4 units) filled; (2) faces whose colour differs from the surface around them
# (same mesh island, 3D radius) or whose UVs are collapsed onto a junk texel get the UV centre of the best sound
# neighbour face. Front of the head is left alone (eyes, teeth). Saves the blend when apply = 1.
import bpy, bmesh, sys, json, numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree
argv = sys.argv[sys.argv.index('--') + 1:]
cls, tex, outj, apply = argv[0], argv[1], argv[2], argv[3] == "1"
objs = argv[4].split(",") if len(argv) > 4 else ["RBody", "RBodyLod", "PA"]
D = "E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo/"
M = json.load(open("E:/UnityProjects/Brawl Fortress/Tools/CharArt/export/ToyN%sRig.M.json" % cls))
T, RF, MAXCL = 48.0, 0.014, 8
IM = []
for team in ("red", "blue"):
    im = bpy.data.images.load(D + "%s_%s.png" % (tex, team)); W = im.size[0]
    IM.append(np.array(im.pixels[:], np.float32).reshape(W, W, 4)[..., :3] * 255)


def samp(k, u, v):
    a = IM[k]
    return a[min(W - 1, max(0, int(v % 1 * W))), min(W - 1, max(0, int(u % 1 * W)))]


def dirn(face, e):
    for l in face.loops:
        if l.edge is e:
            return (l.vert, l.link_loop_next.vert)


report = {}
for on in objs:
    if on not in bpy.data.objects:
        continue
    ob = bpy.data.objects[on]; me = ob.data
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    uvl = bm.loops.layers.uv.active
    rep = {}
    # ---- (1) small holes
    bed = [e for e in bm.edges if len(e.link_faces) == 1]
    adj = {}
    for e in bed:
        for v in e.verts:
            adj.setdefault(v, []).append(e)
    seen = set(); loops = []
    for e0 in bed:
        if e0 in seen:
            continue
        comp = []; st = [e0]
        while st:
            e = st.pop()
            if e in seen:
                continue
            seen.add(e); comp.append(e)
            for v in e.verts:
                st += adj[v]
        loops.append(comp)
    filled = []
    for comp in loops:
        vs = {v for e in comp for v in e.verts}
        P = np.array([v.co[:] for v in vs])
        if len(vs) > 8 or (P.max(0) - P.min(0)).max() > 4.0:
            continue
        if P.mean(0)[2] > M["neck_h"] * M["height"] and P.mean(0)[1] < 0:
            continue   # mouth / eyes: openings there are the teeth's business
        res = bmesh.ops.holes_fill(bm, edges=comp, sides=8)
        nf = list(res["faces"])
        if not nf:
            continue
        if any(len(f.verts) > 3 for f in nf):
            r2 = bmesh.ops.triangulate(bm, faces=nf)
            nf = list(r2["faces"])
        for f in nf:
            nb = None
            for e in f.edges:
                for g in e.link_faces:
                    if g is not f and g not in nf:
                        nb = (g, e); break
                if nb:
                    break
            if nb is None:
                continue
            g, e = nb
            if dirn(f, e) == dirn(g, e):
                f.normal_flip()
            c = sum((l[uvl].uv for l in g.loops), Vector((0, 0))) / len(g.loops)
            for l in f.loops:
                l[uvl].uv = c
        filled.append(dict(n=len(vs), c=P.mean(0).round(1).tolist()))
    bm.verts.index_update(); bm.faces.index_update(); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    rep["holes_filled"] = filled
    # ---- (2) odd faces
    nf_ = len(bm.faces)
    isl = np.full(len(bm.verts), -1, np.int32); k = 0
    for v0 in bm.verts:
        if isl[v0.index] >= 0:
            continue
        st = [v0]; isl[v0.index] = k
        while st:
            v = st.pop()
            for e in v.link_edges:
                o = e.other_vert(v)
                if isl[o.index] < 0:
                    isl[o.index] = k; st.append(o)
        k += 1
    fc = np.array([f.calc_center_median()[:] for f in bm.faces])
    fi = np.array([isl[f.verts[0].index] for f in bm.faces])
    BC = [(1 / 3, 1 / 3, 1 / 3), (.6, .2, .2), (.2, .6, .2), (.2, .2, .6)]
    fcol = np.zeros((2, nf_, 3)); farea = np.zeros(nf_)
    for f in bm.faces:
        U = [l[uvl].uv for l in f.loops][:3]
        farea[f.index] = abs((U[1] - U[0]).cross(U[2] - U[0])) / 2 * W * W
        for kk in range(2):
            fcol[kk, f.index] = np.mean([samp(kk, *(U[0] * b[0] + U[1] * b[1] + U[2] * b[2])) for b in BC], 0)
    H = fc[:, 2].max() - fc[:, 2].min(); R = RF * H
    neck = M["neck_h"] * M["height"]; hz = fc[:, 2] > neck
    yc = np.median(fc[hz, 1]) if hz.any() else 0
    prot = hz & (fc[:, 1] < yc)
    # inner faces (coat lining, the inside of a sleeve or collar) are painted dark on purpose: a ray along their
    # normal meets the body close by -> left alone (Medic's coat hem turned white without this)
    from mathutils.bvhtree import BVHTree
    bvh = BVHTree.FromBMesh(bm)
    for f in bm.faces:
        if prot[f.index]:
            continue
        c = f.calc_center_median(); n = f.normal
        hit = bvh.ray_cast(c + n * 0.002 * H, n, 0.08 * H)
        if hit[0] is not None:
            prot[f.index] = True
    # team cloth (red on the red texture AND blue on the blue one) is the uniform itself, never a speck: a strip of
    # coat wedged into a strap end or a glove cuff by a white sleeve must keep its colour
    r0, g0, b0 = fcol[0, :, 0], fcol[0, :, 1], fcol[0, :, 2]
    r1, g1, b1 = fcol[1, :, 0], fcol[1, :, 1], fcol[1, :, 2]
    cloth = (r0 > 60) & (g0 < 0.5 * r0) & (b0 < 0.6 * r0) & (b1 > 60) & (r1 < 0.6 * b1)
    prot |= cloth
    kd = KDTree(nf_)
    for i in range(nf_):
        kd.insert(fc[i], i)
    kd.balance()
    flag = np.zeros(nf_, bool); med = np.zeros((2, nf_, 3))
    for i in range(nf_):
        if prot[i]:
            continue
        alln = [j for (_, j, _) in kd.find_range(fc[i], R) if j != i]
        nb = [j for j in alln if fi[j] == fi[i]]
        other = [j for j in alln if fi[j] != fi[i]]
        if len(nb) < 8:
            continue
        for kk in range(2):
            c = fcol[kk, nb]; m = np.median(c, 0); dv = np.abs(c - m).max(1); mad = np.median(dv)
            d = np.abs(fcol[kk, i] - m).max()
            # a face of an accessory painted like the body under it (chain webbing on the shirt) is not a speck
            blends = len(other) > 0 and (np.abs(fcol[kk, other] - fcol[kk, i]).max(1) < 25).sum() >= 3
            if d > max(T, 4 * mad) and mad < 16 and (dv > T).mean() < 0.35 and not blends:
                flag[i] = True
            med[kk, i] = m
        if farea[i] < 1.0 and not flag[i]:
            m = np.median(fcol[0, nb], 0)
            if np.abs(fcol[0, i] - m).max() > 30:
                flag[i] = True
    fadj = [[] for _ in range(nf_)]
    for e in bm.edges:
        if len(e.link_faces) == 2:
            a, b = e.link_faces[0].index, e.link_faces[1].index; fadj[a].append(b); fadj[b].append(a)
    seen = np.zeros(nf_, bool); clusters = []; big = []
    for i in np.where(flag)[0]:
        if seen[i]:
            continue
        st = [i]; comp = []
        while st:
            x = st.pop()
            if seen[x] or not flag[x]:
                continue
            seen[x] = True; comp.append(x); st += fadj[x]
        cm = fcol[0, comp].mean(0)
        redc = cm[0] > 110 and cm[0] > 2.2 * max(cm[1], cm[2])        # team red (cloth) on something that is not red
        nbm = np.median(fcol[0, [j for x in comp for j in fadj[x] if not flag[j]] or comp], 0)
        notred = not (nbm[0] > 100 and nbm[0] > 2 * max(nbm[1], nbm[2]))
        # a speck is an island of colour: (almost) nothing around it on the mesh has its colour
        ring = set()
        for x in comp:
            for v in bm.faces[x].verts:
                for g in v.link_faces:
                    if g.index not in comp: ring.add(g.index)
        ring = list(ring)
        cc = fcol[:, comp].mean(1)
        simf = np.mean([(np.abs(fcol[0, g] - cc[0]).max() < 30) and (np.abs(fcol[1, g] - cc[1]).max() < 30) for g in ring]) if ring else 1.0
        # ...and its colour is rare on the surface around it (any mesh island): a strip of coat wedged into the end of
        # a strap is coat, not a speck (Soldier: coat faces turned strap-black)
        cen = fc[comp].mean(0)
        wide = [j for (_, j, _) in kd.find_range(cen, 2 * R) if j not in comp]
        if wide:
            simw = np.mean([(np.abs(fcol[0, g] - cc[0]).max() < 30) and (np.abs(fcol[1, g] - cc[1]).max() < 30) for g in wide])
        else:
            simw = 0.0
        if simf >= 0.15 or simw >= 0.12:
            for x in comp: flag[x] = False
            continue
        (clusters if len(comp) <= MAXCL else big).append(comp)
    todo = set(int(x) for c in clusters for x in c)
    fixed = []
    for it in range(6):
        for i in sorted(todo):
            f = bm.faces[i]
            cands = set()
            for v in f.verts:
                for g in v.link_faces:
                    if g.index not in todo and g.index != i and fi[g.index] == fi[i] and not flag[g.index]:
                        cands.add(g.index)
            if not cands:
                continue
            cands = list(cands)
            score = lambda j: max(np.abs(fcol[0, j] - med[0, i]).max(), np.abs(fcol[1, j] - med[1, i]).max())
            best = min(cands, key=score)
            if score(best) > 30:
                continue
            g = bm.faces[best]
            c = sum((l[uvl].uv for l in g.loops), Vector((0, 0))) / len(g.loops)
            was = fcol[0, i].round().tolist()
            for l in f.loops:
                l[uvl].uv = c
            fcol[:, i] = fcol[:, best]; flag[i] = False
            fixed.append(dict(f=i, c=fc[i].round(1).tolist(), was=was, now=fcol[0, i].round().tolist()))
        todo = set(i for i in todo if flag[i])
        if not todo:
            break
    rep["odd_fixed"] = len(fixed); rep["odd_left"] = len(todo)
    rep["odd_list"] = fixed[:600]
    rep["big_clusters"] = [dict(n=len(c), c=fc[c].mean(0).round(1).tolist(), col=fcol[0, c].mean(0).round().tolist()) for c in big][:80]
    if apply:
        bm.to_mesh(me); me.update()
    bm.free()
    report[on] = rep
    print("OBJ", on, "holes", len(filled), "odd fixed", len(fixed), "left", len(todo), "big", len(big))
json.dump(report, open(outj, "w"), indent=0)
if apply:
    bpy.ops.wm.save_mainfile()
print("DONE")
