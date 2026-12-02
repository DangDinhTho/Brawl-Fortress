# cloth_normals.py -- tex apply(0/1) rad_home rad_lod tol seeds : smooth shading on one garment of a toy character.
# Tho (2 Dec 2026): "quần medic, quần scout, áo quần engineer, quần soldier, áo quần spy vẫn đang có một số vết màu lạc,
# lem". The textures are clean there (flat render = one colour); the jagged dark blotches are the toon shader's narrow
# terminator over Meshy's lumpy surface: every small dent turns into a hard shadow patch (same cause as the Engineer hat,
# hat_normals.py). The geometry stays; the garment's corner normals become the area-weighted mean of the garment's face
# normals within the radius (faces turned the same way only, dot > 0.5) and are written as custom normals (exported).
#  seeds: "x,y,z;x,y,z" points on the garment. The garment = faces reached from the seed faces over shared edges whose
#  colour (mean of 10 texture samples over the face) stays within `tol` (RGB distance) of the seed area's median colour.
#  Pass "-" as apply to only print the region (count, area, z range, colour).
#  Optional after the seeds: zmax, speck (max faces of a speck group to fill, 0 = off), texel (RGB distance: garment faces
#  whose UV triangle reaches texels that far from the garment colour take a clean neighbour's UV, 0 = off).
import bpy, sys, json, numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree
argv = sys.argv[sys.argv.index('--') + 1:]
tex, apply = argv[0], argv[1] == "1"
RADS = {"RBody": float(argv[2]), "RBodyLod": float(argv[3])}
TOL = float(argv[4])
# a seed "x,y,z@r,g,b" gives the garment colour itself (else the median colour of the 12 faces nearest the point)
SEEDS = [(Vector([float(x) for x in s.split('@')[0].split(',')]), [float(x) for x in s.split('@')[1].split(',')] if '@' in s else None)
         for s in argv[5].split(';')]
# optional "zmax" or "zmin:zmax": nothing above / below these heights (a collar, boots of nearly the same colour)
ZMIN, ZMAX = (([float(x) for x in argv[6].split(':')]) if ':' in argv[6] else (-1e9, float(argv[6]))) if len(argv) > 6 else (-1e9, 1e9)
D = "E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo/"
im = bpy.data.images.load(D + tex + "_red.png"); W = im.size[0]
px = np.array(im.pixels[:], np.float32).reshape(W, W, 4)[..., :3] * 255
BC = [(.6, .2, .2), (.2, .6, .2), (.2, .2, .6), (1/3, 1/3, 1/3), (.8, .1, .1), (.1, .8, .1), (.1, .1, .8), (.45, .45, .1), (.1, .45, .45), (.45, .1, .45)]
rep = {"tex_name": bpy.context.scene.get("tex_name")}
for on in ("RBody", "RBodyLod"):
    me = bpy.data.objects[on].data; RAD = RADS[on]
    uv = me.uv_layers.active.data
    col = np.zeros((len(me.polygons), 3), np.float32)
    for p in me.polygons:
        U = [uv[i].uv for i in p.loop_indices][:3]
        s = [px[min(W - 1, int(u.y % 1 * W)), min(W - 1, int(u.x % 1 * W))] for u in (U[0] * a + U[1] * b + U[2] * c for a, b, c in BC)]
        col[p.index] = np.mean(s, 0)
    # face adjacency over edges
    e2f = {}
    for p in me.polygons:
        for k in p.edge_keys: e2f.setdefault(k, []).append(p.index)
    region = {}; refs = []
    centers = [p.center for p in me.polygons]
    for sp, given in SEEDS:
        near = sorted(range(len(centers)), key=lambda i: (centers[i] - sp).length)[:12 if given is None else 200]
        ref = np.median(col[near], 0) if given is None else np.array(given, np.float32)
        start = [i for i in near if np.linalg.norm(col[i] - ref) < TOL]
        front = list(start)
        for i in start: region[i] = 1
        while front:
            nxt = []
            for i in front:
                for k in me.polygons[i].edge_keys:
                    for j in e2f[k]:
                        if j not in region and ZMIN <= centers[j].z <= ZMAX and np.linalg.norm(col[j] - ref) < TOL:
                            region[j] = 1; nxt.append(j)
            front = nxt
        rep.setdefault(on + "_ref", []).append([int(x) for x in ref]); refs.append(ref)
    # specks: small groups of faces of another colour lying INSIDE the garment (joined to it by edges, >= 80 % of their
    # border on the garment): they take the UV centre of the garment face next to them, and join the garment. Fingers
    # poking through the cloth are not joined by edges, so they are never touched. Buttons etc. are bigger than SPECK.
    SPECK = int(argv[7]) if len(argv) > 7 else 0
    specks = []
    if SPECK:
        seen = set()
        for i in list(region):
            for k in me.polygons[i].edge_keys:
                for j in e2f[k]:
                    if j in region or j in seen: continue
                    comp = [j]; seen.add(j); front = [j]
                    while front and len(comp) <= SPECK:
                        nxt = []
                        for a in front:
                            for kk in me.polygons[a].edge_keys:
                                for b in e2f[kk]:
                                    if b not in region and b not in seen: seen.add(b); comp.append(b); nxt.append(b)
                        front = nxt
                    if len(comp) > SPECK: continue
                    border = [b for a in comp for kk in me.polygons[a].edge_keys for b in e2f[kk] if b not in comp]
                    inr = [b for b in border if b in region]
                    if not border or len(inr) < 0.8 * len(border): continue
                    specks.append((comp, inr[0]))
        for comp, host in specks:
            c = sum((uv[li].uv for li in me.polygons[host].loop_indices), Vector((0, 0))) / me.polygons[host].loop_total
            for a in comp:
                if argv[1] == "1":
                    for li in me.polygons[a].loop_indices: uv[li].uv = c
                region[a] = 1
    # slivers: a garment face whose UV triangle reaches texels of another colour (an island edge, mostly on the decimated
    # match mesh: a red / brown streak on the trousers) takes the UV centre of a clean garment neighbour (as hat_texel.py)
    TEXEL = float(argv[8]) if len(argv) > 8 else 0
    slivers = []
    if TEXEL:
        N = 11
        DB = [((i + .5) / N * (1 - (j + .5) / N), (j + .5) / N) for i in range(N) for j in range(N)]
        DB = [(1 - a - b, a, b) for a, b in DB if a + b <= 1] + [(.94, .03, .03), (.03, .94, .03), (.03, .03, .94)]
        R = np.array(refs)
        # texels of another colour, grown by 2 texels: a UV edge lying right on another island's border picks that colour
        # up through bilinear filtering / mipmaps (a thin red line on the Soldier's trousers)
        far = np.ones((W, W), bool)
        for rr in R: far &= np.linalg.norm(px - rr[None, None, :], axis=2) > TEXEL
        grown = far.copy()
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                grown |= np.roll(np.roll(far, dy, 0), dx, 1)
        def bad_share(p):
            U = [uv[i].uv for i in p.loop_indices][:3]
            return float(np.mean([grown[min(W - 1, int(u.y % 1 * W)), min(W - 1, int(u.x % 1 * W))] for u in (U[0] * a + U[1] * b + U[2] * c for a, b, c in DB)]))
        share = {i: bad_share(me.polygons[i]) for i in region}
        v2f = {}
        for i in region:
            for vi in me.polygons[i].vertices: v2f.setdefault(vi, []).append(i)
        for i, sh in share.items():
            inner = all(j in region for k in me.polygons[i].edge_keys for j in e2f[k])
            # at the garment's border one corner sample is just the anti-aliased colour edge; inside it any is a sliver
            if sh == 0 or sh > 0.6 or (not inner and sh < 0.15): continue
            host = next((j for vi in me.polygons[i].vertices for j in v2f[vi] if j != i and share[j] == 0), None)
            if host is None: continue
            c = sum((uv[li].uv for li in me.polygons[host].loop_indices), Vector((0, 0))) / me.polygons[host].loop_total
            if argv[1] == "1":
                for li in me.polygons[i].loop_indices: uv[li].uv = c
            slivers.append([round(v, 1) for v in me.polygons[i].center] + [round(sh, 2)])
    faces = [me.polygons[i] for i in region]
    zs = [p.center.z for p in faces]
    info = dict(radius=RAD, faces=len(faces), area=round(sum(p.area for p in faces)), z=[round(min(zs), 1), round(max(zs), 1)] if zs else None,
                x=[round(min(p.center.x for p in faces), 1), round(max(p.center.x for p in faces), 1)] if faces else None,
                specks=[[len(cp)] + [round(v, 1) for v in me.polygons[cp[0]].center] + [int(x) for x in col[cp[0]]] for cp, h in specks][:40],
                slivers=len(slivers), sliver_at=slivers[:15])
    if argv[1] != "-" and faces:
        kd = KDTree(len(faces))
        for i, p in enumerate(faces): kd.insert(p.center, i)
        kd.balance()
        cn = [Vector(c.vector) for c in me.corner_normals]
        # ONE normal per vertex (all its garment corners): a per-corner mean (filtered by each face's own normal, as
        # hat_normals does) differs between the faces around a vertex and the decimated match mesh then shades faceted
        vl = {}
        for p in faces:
            for li in p.loop_indices: vl.setdefault(me.loops[li].vertex_index, []).append(li)
        changed = 0; turn = []
        for vi, lis in vl.items():
            ref = sum((cn[li] for li in lis), Vector()).normalized()
            n = Vector()
            for co, i, d in kd.find_range(me.vertices[vi].co, RAD):
                q = faces[i]
                if q.normal.dot(ref) > 0.5:
                    n += q.normal * q.area * (1 - d / RAD * 0.5)
            if n.length == 0: continue
            n.normalize()
            for li in lis:
                turn.append(cn[li].angle(n)); cn[li] = n; changed += 1
        t = np.degrees(np.array(turn)) if turn else np.zeros(1)
        info.update(loops=changed, turn_mean=round(float(t.mean()), 1), turn_p95=round(float(np.percentile(t, 95)), 1), turn_max=round(float(t.max()), 1))
        if apply:
            me.normals_split_custom_set([tuple(v) for v in cn]); me.update()
    rep[on] = info
print("CLOTHNORMALS", json.dumps(rep))
if apply:
    bpy.ops.wm.save_mainfile()
