import bpy, bmesh, sys, json, numpy as np
argv = sys.argv[sys.argv.index('--')+1:]
cls, outdir = argv[0], argv[1]
res = {}
for on in ('RBody', 'RBodyLod'):
    ob = bpy.data.objects[on]
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    uvl = bm.loops.layers.uv.active
    tris = bm.calc_loop_triangles()
    uv = np.array([[l[uvl].uv[:] for l in t] for t in tris], np.float32)
    fid = np.array([t[0].face.index for t in tris], np.int32)
    co = np.array([v.co[:] for v in bm.verts], np.float32)
    fc = np.array([f.calc_center_median()[:] for f in bm.faces], np.float32)
    fn = np.array([f.normal[:] for f in bm.faces], np.float32)
    fa = np.array([f.calc_area() for f in bm.faces], np.float32)
    # boundary loops
    bed = [e for e in bm.edges if len(e.link_faces) == 1]
    adj = {}
    for e in bed:
        a, b = e.verts[0].index, e.verts[1].index
        adj.setdefault(a, []).append(b); adj.setdefault(b, []).append(a)
    seen = set(); loops = []
    for s in adj:
        if s in seen: continue
        comp = []; st = [s]
        while st:
            x = st.pop()
            if x in seen: continue
            seen.add(x); comp.append(x); st += adj[x]
        p = co[comp]
        loops.append(dict(n=len(comp), c=p.mean(0).round(1).tolist(), ext=(p.max(0) - p.min(0)).round(1).tolist()))
    loops.sort(key=lambda d: -d['n'])
    # flipped: normal against mean of neighbours
    flips = []
    for f in bm.faces:
        nb = set()
        for e in f.edges:
            for g in e.link_faces:
                if g is not f: nb.add(g.index)
        if not nb: continue
        m = fn[list(nb)].mean(0)
        if np.dot(m, fn[f.index]) < -0.3 and np.linalg.norm(m) > 0.5:
            flips.append([f.index, round(float(fa[f.index]), 2)] + fc[f.index].round(1).tolist())
    # face adjacency
    fadj = []
    for e in bm.edges:
        if len(e.link_faces) == 2: fadj.append((e.link_faces[0].index, e.link_faces[1].index))
    np.savez(f"{outdir}/{cls}_{on}.npz", uv=uv, fid=fid, fc=fc, fn=fn, fa=fa, fadj=np.array(fadj, np.int32))
    z = co[:, 2]
    res[on] = dict(verts=len(bm.verts), faces=len(bm.faces), zmin=float(z.min()), zmax=float(z.max()),
                   open_edges=len(bed), loops=loops[:15], nloops=len(loops), flips=len(flips), flips_list=sorted(flips, key=lambda r: -r[1])[:25])
    bm.free()
json.dump(res, open(f"{outdir}/{cls}_geo.json", "w"), indent=1)
print("DONE")
