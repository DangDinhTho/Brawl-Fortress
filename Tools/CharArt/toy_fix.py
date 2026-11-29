"""Refinement of a night-run toy character (after Tho's review, 29 Nov 2026: stretched / dented mesh, open mesh,
smeared colours, one foot higher than the other). Run inside Blender, toy_auto loaded as driver_namespace['ta']:

    tf = ns.setdefault('tf', {}); exec(compile(open(PATH).read(), 'toy_fix.py', 'exec'), tf)
    tf['repair'](drop=(6, 7))          # PA: shredded islands out, faces turned right, holes, fins, folds smoothed
    ta['rig'](cls, overrides=M_saved)  # same joints as before (the clips stay valid), fresh position weights
    tf['refine_weights']()             # joints cut ON the colour borders (guide 3.2), blend inside one colour
    tf['stand_post'](...)              # bake hook for the clips that stand in place: feet level, less stagger

Rules behind it (TOY_CHARACTER_GUIDE.md step 1.3 and step 3): no open edges, a weight transition never straddles a
colour border, worn accessories rigid on the torso, both soles on the floor."""
import bpy, bmesh, numpy as np, heapq, json, os, math
from collections import deque
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree


def TA():
    return bpy.app.driver_namespace["ta"]


def vertex_colours(ob):
    """Mean texture colour per vertex (over its loops)."""
    me = ob.data
    mat = me.materials[0]
    imgs = [n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and not any(k in n.image.name.lower() for k in ("metal", "normal", "rough"))]
    im = imgs[0]; S = im.size[0]
    px = np.array(im.pixels[:], dtype=np.float32).reshape(S, S, 4)[..., :3]
    n = len(me.vertices)
    uv = np.zeros(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    lv = np.zeros(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv)
    xi = np.clip((uv[:, 0] * S).astype(int), 0, S - 1); yi = np.clip((uv[:, 1] * S).astype(int), 0, S - 1)
    col = np.zeros((n, 3)); cnt = np.zeros(n)
    np.add.at(col, lv, px[yi, xi]); np.add.at(cnt, lv, 1)
    return col / np.maximum(cnt, 1)[:, None]


# ------------------------------------------------------------------------------------------------------------ mesh
def boundary_loops(bm):
    op = [e for e in bm.edges if len(e.link_faces) == 1]
    at = {}
    for e in op:
        for v in e.verts:
            at.setdefault(v.index, []).append(e)
    seen, loops = set(), []
    for e in op:
        if e.index in seen:
            continue
        st = [e]; seen.add(e.index); comp = []
        while st:
            a = st.pop(); comp.append(a)
            for v in a.verts:
                for b in at[v.index]:
                    if b.index not in seen:
                        seen.add(b.index); st.append(b)
        loops.append(comp)
    return loops


def repair(drop=(), fold_deg=100.0, col_tol=0.12, iters=8, max_move=0.012, fill_sides=16, smooth=True):
    """PA in place. drop: islands removed whole (a shredded eyeball shell over a painted eye)."""
    pa = bpy.data.objects["PA"]; src = bpy.data.objects["P_src"]
    rep = {}
    bm = bmesh.new(); bm.from_mesh(pa.data); lay = bm.verts.layers.int["island"]; uvl = bm.loops.layers.uv.active
    if drop:
        kill = [v for v in bm.verts if v[lay] in drop]
        rep["dropped_verts"] = len(kill)
        bmesh.ops.delete(bm, geom=kill, context="VERTS")
    # faces turned like the source's (per island: recalc can turn an open sheet inside out)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    sme = src.data
    kd = KDTree(len(sme.polygons))
    for p in sme.polygons:
        kd.insert(p.center, p.index)
    kd.balance()
    acc = {}
    for f in bm.faces:
        _, i, _ = kd.find(f.calc_center_median())
        d = f.normal.dot(sme.polygons[i].normal)
        k = f.verts[0][lay]
        a = acc.setdefault(k, [0, 0]); a[0 if d >= 0 else 1] += 1
    flip = [k for k, (g, b) in acc.items() if b > g]
    if flip:
        bmesh.ops.reverse_faces(bm, faces=[f for f in bm.faces if f.verts[0][lay] in flip])
    rep["islands_flipped"] = flip
    rep["faces_against_source"] = int(sum(min(g, b) for g, b in acc.values()))
    # fins: a face hanging on an edge that already has two faces
    fins = 0
    for _ in range(6):
        bm.edges.ensure_lookup_table()
        bad = [f for f in bm.faces if sorted(len(e.link_faces) for e in f.edges) in ([1, 3, 3], [1, 1, 3], [1, 3, 4], [1, 4, 4])]
        if not bad:
            break
        fins += len(bad); bmesh.ops.delete(bm, geom=bad, context="FACES")
    rep["fins_removed"] = fins
    # holes
    loops = boundary_loops(bm)
    rep["open_before"] = sum(len(l) for l in loops)
    oldf = set(bm.faces)
    for l in loops:                      # simple small loops: one face over the ordered ring (holes_fill skips some)
        if len(l) > fill_sides:
            continue
        nxt = {}
        for e in l:
            nxt.setdefault(e.verts[0], []).append(e.verts[1]); nxt.setdefault(e.verts[1], []).append(e.verts[0])
        if any(len(v) != 2 for v in nxt.values()):
            continue
        ring = [l[0].verts[0]]; prev = None
        while True:
            a_, b_ = nxt[ring[-1]]
            n_ = a_ if a_ is not prev else b_
            prev = ring[-1]
            if n_ is ring[0]:
                break
            ring.append(n_)
            if len(ring) > len(l):
                break
        if len(ring) != len(l) or len(ring) < 3:
            continue
        try:
            bm.faces.new(ring)
        except ValueError:
            pass
    new = [f for f in bm.faces if f not in oldf]
    for f in new:
        ref = None
        for l in f.loops:
            s = [x for x in l.vert.link_loops if x.face in oldf]
            if s:
                ref = s[0][uvl].uv.copy(); break
        for l in f.loops:           # one texel of the rim: no UV stretched across two charts
            if ref is not None:
                l[uvl].uv = ref
        f.smooth = True
    if new:
        bmesh.ops.triangulate(bm, faces=new)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ng = [f for f in bm.faces if len(f.verts) > 3]
    if ng:
        bmesh.ops.triangulate(bm, faces=ng)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-7)
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    loops = boundary_loops(bm)
    rep["open_after"] = sum(len(l) for l in loops)
    rep["open_loops_left"] = sorted(((len(l), int(l[0].verts[0][lay]), [round(x, 3) for x in l[0].verts[0].co]) for l in loops), reverse=True)[:8]
    rep["multi_after"] = len([e for e in bm.edges if len(e.link_faces) > 2])
    bm.to_mesh(pa.data); pa.data.update()
    # folds inside one colour on the main island: light smoothing, clamped
    col = vertex_colours(pa)
    sizes = {}
    for v in bm.verts:
        sizes[v[lay]] = sizes.get(v[lay], 0) + 1
    main = max(sizes, key=sizes.get)
    H = max(v.co.z for v in bm.verts) - min(v.co.z for v in bm.verts)
    flagged = set()
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.verts[0][lay] == main and e.calc_face_angle() > math.radians(fold_deg):
            flagged.update((e.verts[0].index, e.verts[1].index))
    def uniform(v):
        return max(np.linalg.norm(col[v.index] - col[e.other_vert(v).index]) for e in v.link_edges) < col_tol
    core = [bm.verts[i] for i in flagged if uniform(bm.verts[i])]
    sel = set(core)
    for v in core:
        for e in v.link_edges:
            o = e.other_vert(v)
            if o[lay] == main and uniform(o):
                sel.add(o)
    sel = [v for v in sel if not v.is_boundary] if smooth else []
    orig = {v: v.co.copy() for v in sel}
    lim = max_move * H
    for _ in range(iters):
        new_co = {}
        for v in sel:
            nb = [e.other_vert(v).co for e in v.link_edges]
            new_co[v] = v.co.lerp(sum(nb, Vector()) / len(nb), 0.5)
        for v, c in new_co.items():
            d = c - orig[v]
            if d.length > lim:
                d *= lim / d.length
            v.co = orig[v] + d
    rep["fold_verts"] = len(core); rep["smoothed"] = len(sel)
    rep["max_move_pct"] = round(max(((v.co - orig[v]).length for v in sel), default=0.0) / H * 100, 2)
    bm.normal_update()
    rep["folds_left"] = len([e for e in bm.edges if len(e.link_faces) == 2 and e.verts[0][lay] == main and e.calc_face_angle() > math.radians(fold_deg)])
    ng = [f for f in bm.faces if len(f.verts) != 3]
    if ng:
        bmesh.ops.triangulate(bm, faces=ng)
    rep["verts"] = len(bm.verts); rep["tris"] = len(bm.faces)
    bm.to_mesh(pa.data); bm.free(); pa.data.update()
    bpy.ops.wm.save_mainfile()
    return rep


# --------------------------------------------------------------------------------------------------------- weights
def _subtree(rig, name):
    out = [name]
    for c in rig.data.bones[name].children:
        out += _subtree(rig, c.name)
    return out


def _maxflow(nv, edges, src_set, snk_set):
    """Min cut of an undirected graph (edges: [(a, b, cap)]) between two vertex sets. Returns the source side (bool)."""
    S, T = nv, nv + 1
    head = [[] for _ in range(nv + 2)]; to = []; cap = []

    def add(a, b, c1, c2):
        head[a].append(len(to)); to.append(b); cap.append(c1)
        head[b].append(len(to)); to.append(a); cap.append(c2)
    for a, b, c in edges:
        add(a, b, c, c)
    INF = 1e18
    for v in src_set:
        add(S, v, INF, 0.0)
    for v in snk_set:
        add(v, T, INF, 0.0)
    while True:                                   # Dinic
        level = [-1] * (nv + 2); level[S] = 0; q = deque([S])
        while q:
            a = q.popleft()
            for i in head[a]:
                if cap[i] > 1e-12 and level[to[i]] < 0:
                    level[to[i]] = level[a] + 1; q.append(to[i])
        if level[T] < 0:
            break
        it = [0] * (nv + 2)
        while True:
            # iterative blocking-flow path search
            path = []; a = S; ok = False
            while True:
                if a == T:
                    ok = True; break
                adv = False
                while it[a] < len(head[a]):
                    i = head[a][it[a]]
                    if cap[i] > 1e-12 and level[to[i]] == level[a] + 1:
                        path.append(i); a = to[i]; adv = True; break
                    it[a] += 1
                if not adv:
                    if not path:
                        break
                    level[a] = -1
                    i = path.pop(); a = to[i ^ 1]
            if not ok:
                break
            fl = min(cap[i] for i in path)
            for i in path:
                cap[i] -= fl; cap[i ^ 1] += fl
    side = np.zeros(nv, bool)
    seen = [False] * (nv + 2); seen[S] = True; q = deque([S])
    while q:
        a = q.popleft()
        for i in head[a]:
            if cap[i] > 1e-12 and not seen[to[i]]:
                seen[to[i]] = True; q.append(to[i])
    side[:] = seen[:nv]
    return side


class Skin:
    """RBody's weights as arrays + the surface graph, for the joint cuts."""

    def __init__(self, ob):
        self.ob = ob; me = ob.data
        self.n = n = len(me.vertices)
        self.names = [g.name for g in ob.vertex_groups]
        self.W = [dict() for _ in range(n)]
        for v in me.vertices:
            for g in v.groups:
                if g.weight > 1e-5:
                    self.W[v.index][self.names[g.group]] = g.weight
        self.co = np.array([v.co[:] for v in me.vertices])
        self.col = vertex_colours(ob)
        self.iid = np.zeros(n, np.int32); me.attributes["island"].data.foreach_get("value", self.iid)
        self.adj = [[] for _ in range(n)]
        for e in me.edges:
            a, b = e.vertices
            d = float(np.linalg.norm(self.co[a] - self.co[b]))
            self.adj[a].append((b, d)); self.adj[b].append((a, d))
        # concavity: how far a vertex lies under the mean of its neighbours, along its normal
        nrm = np.array([v.normal[:] for v in me.vertices]); self.nrm = nrm
        self.conc = np.zeros(n)
        for i in range(n):
            if self.adj[i]:
                nb = [j for j, _ in self.adj[i]]
                m = self.co[nb].mean(0); ln = np.mean([d for _, d in self.adj[i]])
                self.conc[i] = max(0.0, float((m - self.co[i]) @ nrm[i])) / max(ln, 1e-6)
        sizes = np.bincount(self.iid); self.main = int(np.argmax(sizes))
        # rigid accessories (one bone, a separate island) stay out of every cut
        self.rigid = np.zeros(n, bool)
        for k in np.unique(self.iid):
            if k == self.main:
                continue
            idx = np.where(self.iid == k)[0]
            w0 = self.W[idx[0]]
            if len(w0) == 1 and all(self.W[i] == w0 for i in idx):
                self.rigid[idx] = True

    def mass(self, bones):
        bs = set(bones)
        return np.array([sum(v for k, v in w.items() if k in bs) for w in self.W])

    def geo(self, seeds, limit=1e9, allowed=None, colour_cost=0.0):
        dist = np.full(self.n, 1e9); h = []
        for s in seeds:
            dist[s] = 0.0; h.append((0.0, int(s)))
        heapq.heapify(h)
        near = np.full(self.n, -1, np.int64)
        for s in seeds:
            near[s] = s
        while h:
            d, a = heapq.heappop(h)
            if d > dist[a] or d > limit:
                continue
            for b, w in self.adj[a]:
                if allowed is not None and not allowed[b]:
                    continue
                nd = d + w + (colour_cost * float(np.linalg.norm(self.col[a] - self.col[b])) if colour_cost else 0.0)
                if nd < dist[b]:
                    dist[b] = nd; near[b] = near[a]; heapq.heappush(h, (nd, b))
        return dist, near

    def write(self):
        ob = self.ob
        ob.vertex_groups.clear()
        groups = {}
        for i in range(self.n):
            top = sorted(self.W[i].items(), key=lambda kv: -kv[1])[:4]
            tot = sum(v for _, v in top)
            if tot <= 0:
                top = [("bip_pelvis", 1.0)]; tot = 1.0
            for name, v in top:
                g = groups.get(name)
                if g is None:
                    g = groups[name] = ob.vertex_groups.new(name=name)
                g.add([i], v / tot, "REPLACE")


def joint_cut(sk, child, blend, side="child", lo=0.08, hi=0.92, margin=None, sigma=0.10, conc_k=0.25, prior=None,
              min_contrast=0.10, label="", c_override=None, colour=True, link_r=0.0, adopt_r=0.0, adopt_y=None, blend_scale=None):
    """One joint. child = bones of the child subtree; their summed weight c(v) is the joint's blend today. The cut
    between {c > hi} and {c < lo} is moved onto the cheapest closed line: where the colour changes and the surface
    folds in (a sleeve's armhole, a collar, a cuff). The new blend runs on ONE side of the cut over `blend` units of
    surface distance (side 'child': the rim stays with the parent and the child's colour stretches inside itself;
    'parent' the other way), so no transition straddles the colour border.
    prior: optional per-vertex cost factor (>= 1) to keep the cut near where it is expected."""
    c = sk.mass(child) if c_override is None else c_override
    free = ~sk.rigid
    margin = blend if margin is None else margin
    # the band where the cut may lie: today's transition, grown by `margin` over the surface into both sides
    band0 = np.where(free & (c > lo) & (c < hi))[0]
    if len(band0) < 6:
        return {"label": label, "skipped": "no transition"}
    d_band, _ = sk.geo(band0, limit=margin, allowed=free)
    inb = free & (d_band <= margin)
    idx = np.where(inb)[0]; loc = -np.ones(sk.n, np.int64); loc[idx] = np.arange(len(idx))
    edges = []; contrast_all = []
    for a in idx:
        for b, d in sk.adj[a]:
            if b > a and inb[b]:
                dc = float(np.linalg.norm(sk.col[a] - sk.col[b]))
                w = 1.0 / (1.0 + (dc / sigma) ** 2) if colour else 1.0
                w *= 1.0 / (1.0 + ((sk.conc[a] + sk.conc[b]) * 0.5 / conc_k) ** 2)
                if prior is not None:
                    w *= 0.5 * (prior[a] + prior[b])
                edges.append((int(loc[a]), int(loc[b]), max(w, 0.004) * d))
    if link_r > 0:
        # parts that only TOUCH (a beard strap modelled as its own tube, fused to the collar below but merely lying
        # on the face): linked to what they lie on, so the cut can go through the small fusion instead
        kd = KDTree(len(idx))
        for q, a in enumerate(idx):
            kd.insert(Vector(sk.co[a]), q)
        kd.balance()
        n_link = 0
        for q, a in enumerate(idx):
            close = [(j, d) for _, j, d in kd.find_range(Vector(sk.co[a]), link_r) if j > q]
            if not close:
                continue
            near_set = {a: 0.0}; fr = [a]                 # what the surface itself reaches within 3 link_r
            while fr:
                x = fr.pop()
                for b, d in sk.adj[x]:
                    nd = near_set[x] + d
                    if nd < 3 * link_r and nd < near_set.get(b, 1e9):
                        near_set[b] = nd; fr.append(b)
            for j, d in close:
                if idx[j] not in near_set:
                    edges.append((q, j, link_r)); n_link += 1
    # terminals: the band's own rim (vertices of the band next to vertices outside it) by their side
    src, snk = [], []
    for a in idx:
        if d_band[a] > margin * 0.8 or any((not inb[b]) and free[b] for b, _ in sk.adj[a]):
            if c[a] >= hi:
                src.append(int(loc[a]))
            elif c[a] <= lo:
                snk.append(int(loc[a]))
    if not src or not snk:
        return {"label": label, "skipped": "no terminals", "src": len(src), "snk": len(snk)}
    side_src = _maxflow(len(idx), edges, src, snk)
    child_side = np.zeros(sk.n, bool)
    child_side[idx] = side_src
    child_side |= free & ~inb & (c > 0.5)
    # the cut's rim on the child side, its contrast
    rim = []; contrast = []
    for a in np.where(child_side & inb)[0]:
        for b, d in sk.adj[a]:
            if free[b] and not child_side[b]:
                rim.append(a); contrast.append(float(np.linalg.norm(sk.col[a] - sk.col[b])))
    rim = sorted(set(rim))
    adopted = 0; take = set()
    if adopt_r > 0:
        # A part modelled as its own shell that LIES ON the child (a beard strap on the face, fused to the collar
        # below) is on the parent's side of the cut by the surface. It is taken over where it lies on the child's
        # surface facing the same way; a collar's inside faces the other way and stays.
        ch = np.where(child_side & free)[0]
        kd = KDTree(len(ch))
        for q, a in enumerate(ch):
            kd.insert(Vector(sk.co[a]), q)
        kd.balance()
        cand = np.where(inb & ~child_side)[0]
        dist = {}; seeds = []
        for a in cand:
            _, q, d = kd.find(Vector(sk.co[a]))
            dist[a] = d
            if d < adopt_r and float(sk.nrm[a] @ sk.nrm[ch[q]]) > 0.4 and (adopt_y is None or sk.co[a, 1] < adopt_y):
                seeds.append(a)
        take = set(seeds)
        if seeds:
            # the whole part, up to its narrowest join with the parent: a second cut between what lies on the child
            # and what is clearly away from it
            cl = {a: q for q, a in enumerate(cand)}
            e2 = []
            for a in cand:
                for b, d in sk.adj[a]:
                    if b > a and b in cl:
                        e2.append((cl[a], cl[b], d))
            far = [cl[a] for a in cand if dist[a] > 3.0 * adopt_r or any(free[b] and not inb[b] for b, _ in sk.adj[a])]
            far = [q for q in far if cand[q] not in take]
            if far:
                s2 = _maxflow(len(cand), e2, [cl[a] for a in seeds], far)
                take = {int(a) for a in cand[s2]}
        adopted = len(take)
    bpy.app.driver_namespace.setdefault("cut_rims", {})[label] = [int(a) for a in rim]
    info = {"label": label, "band": int(len(idx)), "rim": len(rim), "adopted": adopted, "contrast": round(float(np.median(contrast)) if contrast else 0.0, 3)}
    if not rim or (colour and info["contrast"] < min_contrast):
        info["kept_old"] = True          # no colour border here: the smooth blend by position stays
        return info
    par_side = free & ~child_side
    if side == "child":
        bl = blend if blend_scale is None else blend * blend_scale          # per vertex: longer where asked
        d_in, _ = sk.geo(rim, limit=blend * 1.5 * (1.0 if blend_scale is None else float(np.max(blend_scale))), allowed=child_side)
        new_c = np.where(child_side, np.clip(d_in / bl, 0, 1), 0.0)
    else:
        rim_p = sorted({b for a in rim for b, _ in sk.adj[a] if par_side[b]})
        d_in, _ = sk.geo(rim_p, limit=blend * 1.5, allowed=par_side)
        new_c = np.where(par_side, 1.0 - np.clip(d_in / blend, 0, 1), 1.0)
        new_c = np.where(child_side, 1.0, new_c)
    new_c = new_c * new_c * (3 - 2 * new_c)
    # the blend relaxed over the surface (a ragged rim gives ragged distance lines, they crumple a sleeve)
    mid = np.where(free & (new_c > 1e-3) & (new_c < 1 - 1e-3))[0]
    for _ in range(8):
        upd = {}
        for i in mid:
            nb = [b for b, _ in sk.adj[i] if free[b]]
            if nb:
                upd[i] = 0.5 * new_c[i] + 0.5 * float(np.mean(new_c[nb]))
        for i, v in upd.items():
            new_c[i] = v
    if take:                                  # what lies on the child is rigid with it: no blend over a face
        new_c[list(take)] = 1.0
    # the weights each side hands to the vertices that had none of it: from the nearest vertex that has
    cs = set(child)
    m_now = sk.mass(child)
    has_c = np.where(free & (m_now > 0.5))[0]; has_p = np.where(free & (m_now < 0.5))[0]
    _, near_c = sk.geo(has_c, limit=blend * 6, allowed=free)
    _, near_p = sk.geo(has_p, limit=blend * 6, allowed=free)
    kd_c = KDTree(len(has_c)); kd_p = KDTree(len(has_p))
    for q, a in enumerate(has_c):
        kd_c.insert(Vector(sk.co[a]), q)
    for q, a in enumerate(has_p):
        kd_p.insert(Vector(sk.co[a]), q)
    kd_c.balance(); kd_p.balance()
    changed = 0
    W0 = [dict(w) for w in sk.W]            # read from the weights as they were: the loop rewrites them
    for i in np.where(free & ((np.abs(new_c - m_now) > 1e-3)))[0]:
        w = W0[i]
        wc = {k: v for k, v in w.items() if k in cs}; wp = {k: v for k, v in w.items() if k not in cs}
        if new_c[i] > 0 and sum(wc.values()) < 0.3:
            j = near_c[i]
            if j < 0:                       # not reachable over the surface (a part that only lies on the child)
                j = has_c[kd_c.find(Vector(sk.co[i]))[1]]
            wc = {k: v for k, v in W0[j].items() if k in cs}
        if new_c[i] < 1 and sum(wp.values()) < 0.3:
            j = near_p[i]
            if j < 0:
                j = has_p[kd_p.find(Vector(sk.co[i]))[1]]
            wp = {k: v for k, v in W0[j].items() if k not in cs}
        tc = sum(wc.values()) or 1.0; tp = sum(wp.values()) or 1.0
        out = {}
        for k, v in wc.items():
            if new_c[i] > 0:
                out[k] = new_c[i] * v / tc
        for k, v in wp.items():
            if new_c[i] < 1:
                out[k] = out.get(k, 0.0) + (1 - new_c[i]) * v / tp
        sk.W[i] = out; changed += 1
    info["changed"] = changed
    info["rim_z"] = [round(float(sk.co[rim, 2].min()), 1), round(float(sk.co[rim, 2].max()), 1)]
    info["rim_x"] = [round(float(sk.co[rim, 0].min()), 1), round(float(sk.co[rim, 0].max()), 1)]
    return info


def refine_weights(joints=None, write=True, neck_band=None, shoulder_reach=0.55, neck_colour=False, shoulder_blend=0.30, shoulder_top=1.0):
    """Runs the joint cuts on RBody. joints: list of dicts overriding / replacing the defaults
    {name, child_root, blend, side, margin, sigma, min_contrast}."""
    ta = TA(); M = ta["P"]("M")
    ob = bpy.data.objects["RBody"]; rig = bpy.data.objects["ToyRig"]
    sk = Skin(ob)
    rest = bpy.app.driver_namespace["rest"]
    N = {k: np.array(v.translation) for k, v in rest.items()}
    L_arm = float(np.linalg.norm(N["bip_lowerArm_L"] - N["bip_upperArm_L"]) + np.linalg.norm(N["bip_hand_L"] - N["bip_lowerArm_L"]))
    Hh = M["height"]
    default = []
    for s in "LR":
        default += [{"name": "shoulder_" + s, "child_root": "bip_upperArm_" + s, "blend": shoulder_blend * L_arm, "side": "child", "margin": 0.22 * L_arm},
                    {"name": "wrist_" + s, "child_root": "bip_hand_" + s, "blend": 0.07 * L_arm, "side": "child", "margin": 0.10 * L_arm},
                    ]
        # NO cut at the elbow: on a short-sleeved arm (Heavy) it snapped to the sleeve's hem, the whole bare upper
        # arm went with the forearm and the arm "bent" at the hem - the dent Tho saw under the right sleeve.
    # the neck: a chibi chin hangs below the collar's top, so height cannot tell head from collar, and a dark beard
    # on a dark vest fools the colour. The narrowest closed line between "above the collar" and "below the chin" does.
    zn = float(N["bip_neck"][2])
    # neck_colour: a bare thick neck in a collar (Heavy): the narrowest line lies BELOW the collar, so its flaps went
    # with the head; skin against vest / shirt is a strong colour border there, the cut follows it instead
    default += [{"name": "neck", "child_root": "bip_head", "blend": 0.02 * Hh, "side": "child", "margin": 0.012 * Hh, "colour": bool(neck_colour), "min_contrast": 0.0,
                 "conc_k": 50.0, "adopt_r": 0.0 if neck_colour else 0.012 * Hh,
                 "adopt_y": float(N["bip_head"][1]) + 0.02 * Hh,     # only on the face side: a collar hugs the back of the head
                 "z_band": neck_band or (zn - 0.07 * Hh, zn + 0.10 * Hh)}]
    # neck_band (rig units): below it everything is torso, above it head. The default suits a head that stands clear
    # of the neck joint (Demoman); a head sunk between the shoulders (Heavy: head bone 6 above the neck joint) needs
    # the top just above the mouth, or only the skull's cap is "head" and the cut runs round the forehead.
    for s in "LR":
        default += [{"name": "ankle_" + s, "child_root": "bip_foot_" + s, "blend": 0.03 * Hh, "side": "parent", "margin": 0.05 * Hh, "min_contrast": 0.2}]
    out = []
    for j in (joints if joints is not None else default):
        if j.get("skip"):
            continue
        child = _subtree(rig, j["child_root"])
        prior = None; bscale = None
        if j["name"].startswith("shoulder_") and shoulder_reach:
            # the armhole lies round the shoulder joint: cuts far from it cost more (a bandolier's edge across the
            # chest was a cheaper "closed line" than the Heavy's left armhole)
            dj = np.linalg.norm(sk.co - N[j["child_root"]], axis=1)
            r0 = shoulder_reach * L_arm
            prior = 1.0 + 6.0 * np.clip((dj - r0) / r0, 0, None) ** 2
            # ... and not down the arm: a short sleeve's hem (red on skin) is as good a colour border as the armhole
            # (red on vest); twice the cut took the hem and the sleeve stayed on the torso like a flap. Position along
            # the upper arm, 0 at the shoulder joint, 1 at the elbow: beyond 0.3 the cost rises steeply.
            side_ = j["name"][-1]
            ua_ = N["bip_lowerArm_" + side_] - N["bip_upperArm_" + side_]
            t_ = ((sk.co - N["bip_upperArm_" + side_]) @ ua_) / float(ua_ @ ua_)
            prior = prior * (1.0 + 60.0 * np.clip(t_ - 0.3, 0, None) ** 2)
        bscale = None
        if j["name"].startswith("shoulder_") and shoulder_top != 1.0:
            # The shoulder's cap (what lies ABOVE the joint) blends over a longer stretch than the underside. The
            # joint sits deep inside a broad toy shoulder; with one short blend the whole sleeve turns about it, and
            # when the arm comes down the cap's top swings up and in: a red lump over a notch at the vest's edge
            # (Tho: "vai vẫn đang bị móp nặng"). With one LONG blend the sleeve's underside stays behind like a flap.
            zj = float(N[j["child_root"]][2])
            up = np.clip((sk.co[:, 2] - (zj - 0.04 * L_arm)) / (0.22 * L_arm), 0, 1)
            up = up * up * (3 - 2 * up)
            bscale = 1.0 + (shoulder_top - 1.0) * up
        cov = None
        if j.get("z_band"):
            z0, z1 = j["z_band"]
            cov = np.clip((sk.co[:, 2] - z0) / (z1 - z0), 0, 1)
            cov = np.where(sk.iid == sk.main, cov, np.where(sk.mass(child) > 0.5, 1.0, 0.0))
        out.append(joint_cut(sk, child, j["blend"], side=j.get("side", "child"), margin=j.get("margin"), sigma=j.get("sigma", 0.10),
                             min_contrast=j.get("min_contrast", 0.10), label=j["name"], lo=j.get("lo", 0.08), hi=j.get("hi", 0.92),
                             c_override=cov, colour=j.get("colour", True), conc_k=j.get("conc_k", 0.25), link_r=j.get("link_r", 0.0), adopt_r=j.get("adopt_r", 0.0), adopt_y=j.get("adopt_y"),
                             prior=prior, blend_scale=bscale))
    if write:
        sk.write()
        for md in list(ob.modifiers):
            ob.modifiers.remove(md)
        md = ob.modifiers.new("Armature", "ARMATURE"); md.object = rig
    bpy.app.driver_namespace["skin"] = sk
    return out


def torso_islands(ids=None, write=True):
    """Worn accessories that the position weights took for a limb (a grenade on the chest lying against the sleeve):
    one torso bone for the whole island (guide 3.4). ids None = every loose island that is not rigid yet and whose
    centre lies inside the shoulders between pelvis and neck."""
    ob = bpy.data.objects["RBody"]; sk = Skin(ob)
    rest = bpy.app.driver_namespace["rest"]
    N = {k: np.array(v.translation) for k, v in rest.items()}
    sp = ["bip_pelvis", "bip_spine_0", "bip_spine_1", "bip_spine_2", "bip_spine_3"]
    out = []
    for k in np.unique(sk.iid):
        idx = np.where(sk.iid == k)[0]
        if k == sk.main or sk.rigid[idx[0]]:
            continue
        cen = sk.co[idx].mean(0)
        auto = abs(cen[0]) < abs(N["bip_upperArm_L"][0]) * 1.1 and N["bip_pelvis"][2] < cen[2] < N["bip_neck"][2]
        if (ids is None and auto) or (ids is not None and int(k) in ids):
            bone = min(sp, key=lambda b: abs(N[b][2] - cen[2]))
            for i in idx:
                sk.W[i] = {bone: 1.0}
            out.append((int(k), len(idx), bone, [round(float(x), 1) for x in cen]))
        else:
            out.append((int(k), len(idx), "left", [round(float(x), 1) for x in cen]))
    if write and out:
        sk.write()
        md = ob.modifiers.get("Armature") or ob.modifiers.new("Armature", "ARMATURE"); md.object = bpy.data.objects["ToyRig"]
    return out


def mirror_shoulder(src_side="R", reach=1.1, tol=0.02):
    """The shoulder weights of one side copied to the other (bone names swapped), vertex by mirrored vertex. For a
    body that is symmetric but wears something across one shoulder only (Heavy's bandolier over the left): the cut
    on that side found no clean line and the arm's weight spread over the chest and the shoulder blade."""
    ta = TA(); M = ta["P"]("M"); Hh = M["height"]
    ob = bpy.data.objects["RBody"]; sk = Skin(ob)
    rest = bpy.app.driver_namespace["rest"]
    dst_side = "L" if src_side == "R" else "R"
    sgn = 1.0 if dst_side == "L" else -1.0
    J = np.array(rest["bip_upperArm_" + dst_side].translation)
    L_arm = float(np.linalg.norm(np.array(rest["bip_lowerArm_L"].translation) - np.array(rest["bip_upperArm_L"].translation)) +
                  np.linalg.norm(np.array(rest["bip_hand_L"].translation) - np.array(rest["bip_lowerArm_L"].translation)))
    free = ~sk.rigid
    srcv = np.where(free & (sk.co[:, 0] * sgn < 0.01 * Hh))[0]
    kd = KDTree(len(srcv))
    for q, i in enumerate(srcv):
        kd.insert(Vector(sk.co[i]), q)
    kd.balance()

    def swap(name):
        if name.endswith("_" + src_side):
            return name[:-1] + dst_side
        if name.endswith("_" + dst_side):
            return name[:-1] + src_side
        return name
    n = 0; far = []; done = []
    for i in np.where(free & (sk.co[:, 0] * sgn > 0) & (np.linalg.norm(sk.co - J, axis=1) < reach * L_arm))[0]:
        p = sk.co[i]
        _, q, d = kd.find(Vector((-p[0], p[1], p[2])))
        if d > tol * Hh:
            far.append(i); continue
        sk.W[i] = {swap(k): v for k, v in sk.W[srcv[q]].items()}
        n += 1; done.append(i)
    if far and done:                    # no mirror twin (the mesh differs there): as the nearest copied neighbour
        kd2 = KDTree(len(done))
        for q, i in enumerate(done):
            kd2.insert(Vector(sk.co[i]), q)
        kd2.balance()
        for i in far:
            sk.W[i] = dict(sk.W[done[kd2.find(Vector(sk.co[i]))[1]]])
    far = len(far)
    sk.write()
    md = ob.modifiers.get("Armature") or ob.modifiers.new("Armature", "ARMATURE"); md.object = bpy.data.objects["ToyRig"]
    return {"copied": n, "no_mirror_vertex": far}


def soften_elbow(band=(-0.06, 0.34)):
    """The elbow's blend between upper arm and forearm, by position along the arm, as a fraction of the arm's length
    measured from the elbow joint (negative = towards the shoulder). toy_auto uses +-0.11: a hinge. Where the joint
    (placed by the old skeleton's ratio) falls right at a short sleeve's hem (Heavy), that hinge folds the arm AT
    the hem and reads as a dent under the sleeve; a band that starts just above the joint and runs a third of the
    arm down the forearm bends the thick bare arm as a curve and leaves the sleeve with the upper arm."""
    ob = bpy.data.objects["RBody"]; sk = Skin(ob)
    rest = bpy.app.driver_namespace["rest"]
    n_ch = 0
    for side in "LR":
        S_ = np.array(rest["bip_upperArm_" + side].translation); E = np.array(rest["bip_lowerArm_" + side].translation)
        Hd = np.array(rest["bip_hand_" + side].translation)
        axis = (Hd - S_) / np.linalg.norm(Hd - S_)
        L = float(np.linalg.norm(E - S_) + np.linalg.norm(Hd - E))
        ua, la = "bip_upperArm_" + side, "bip_lowerArm_" + side
        for i in range(sk.n):
            w = sk.W[i]
            if sk.rigid[i] or (ua not in w and la not in w):
                continue
            tot = w.get(ua, 0.0) + w.get(la, 0.0)
            if tot < 1e-4:
                continue
            u = float((sk.co[i] - E) @ axis) / L
            k = float(np.clip((u - band[0]) / (band[1] - band[0]), 0, 1)); k = k * k * (3 - 2 * k)
            w[ua] = tot * (1 - k); w[la] = tot * k; n_ch += 1
    sk.write()
    md = ob.modifiers.get("Armature") or ob.modifiers.new("Armature", "ARMATURE"); md.object = bpy.data.objects["ToyRig"]
    return n_ch


def collar_weights(r0=0.22, r1=0.8, k_max=1.0):
    """The collar bones. toy_auto weighs the torso to the spine only, the arm to the arm's bones - nothing follows
    bip_collar_L/R. But the old clips shrug: on the Heavy's menu pose the right collar carries the shoulder joint
    6 units up and 5.6 forward against the chest. The sleeve went with it, the vest's shoulder did not, and the
    sleeve stood off the body as a lump over a notch ("vai vẫn đang bị móp nặng"); no blend of arm against spine
    can mend that. The torso's share of every vertex near a shoulder joint goes to that side's collar bone: all of
    it within r0 x arm length of the joint, none beyond r1. A rigid accessory there (bandolier) gets ONE mix for the
    whole island, from its centre, so it stays rigid."""
    ob = bpy.data.objects["RBody"]; sk = Skin(ob)
    rest = bpy.app.driver_namespace["rest"]
    N = {k: np.array(v.translation) for k, v in rest.items()}
    L_arm = float(np.linalg.norm(N["bip_lowerArm_L"] - N["bip_upperArm_L"]) + np.linalg.norm(N["bip_hand_L"] - N["bip_lowerArm_L"]))
    spine = ("bip_spine_1", "bip_spine_2", "bip_spine_3")
    out = {}
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        col = "bip_collar_" + side
        if col not in N:
            continue
        J = N["bip_upperArm_" + side]

        def k_at(p):
            if p[0] * sgn < 0:
                return 0.0
            t = (float(np.linalg.norm(p - J)) - r0 * L_arm) / ((r1 - r0) * L_arm)
            t = min(max(t, 0.0), 1.0)
            # nothing across the middle: the two collars must not fight over the chest's centre
            mid = min(max(p[0] * sgn / (0.25 * abs(J[0])), 0.0), 1.0)
            return k_max * (1 - t * t * (3 - 2 * t)) * mid
        n = 0
        for isl in np.unique(sk.iid):
            idx = np.where(sk.iid == isl)[0]
            if isl != sk.main and sk.rigid[idx[0]]:
                k = k_at(sk.co[idx].mean(0))
                if k < 0.02 or not any(b in sk.W[idx[0]] for b in spine):
                    continue
                for i in idx:
                    w = sk.W[i]; sh = sum(w.get(b, 0.0) for b in spine)
                    for b in spine:
                        if b in w:
                            w[b] *= (1 - k)
                    w[col] = w.get(col, 0.0) + sh * k
                n += len(idx)
            else:
                for i in idx:
                    w = sk.W[i]; sh = sum(w.get(b, 0.0) for b in spine)
                    if sh < 1e-4:
                        continue
                    k = k_at(sk.co[i])
                    if k < 0.01:
                        continue
                    for b in spine:
                        if b in w:
                            w[b] *= (1 - k)
                    w[col] = w.get(col, 0.0) + sh * k; n += 1
        out[side] = n
    sk.write()
    md = ob.modifiers.get("Armature") or ob.modifiers.new("Armature", "ARMATURE"); md.object = bpy.data.objects["ToyRig"]
    return out


def widen_knee(band=0.045):
    """The knee's blend by height, wider (puffed trouser hems shear into points on a narrow one)."""
    ta = TA(); M = ta["P"]("M"); ob = bpy.data.objects["RBody"]
    sk = Skin(ob)
    rest = bpy.app.driver_namespace["rest"]; Hh = M["height"]
    n_changed = 0
    for s in "LR":
        knee = float(rest["bip_knee_" + s].translation.z)
        hip, kn = "bip_hip_" + s, "bip_knee_" + s
        for i in range(sk.n):
            w = sk.W[i]
            if sk.rigid[i] or (hip not in w and kn not in w):
                continue
            tot = w.get(hip, 0.0) + w.get(kn, 0.0)
            if tot < 1e-4:
                continue
            z = sk.co[i, 2]
            if abs(z - knee) > band * Hh * 1.5 and (w.get(hip, 0) < 1e-4 or w.get(kn, 0) < 1e-4):
                continue
            t = float(np.clip((z - (knee - band * Hh)) / (2 * band * Hh), 0, 1)); t = t * t * (3 - 2 * t)
            w[hip] = tot * t; w[kn] = tot * (1 - t); n_changed += 1
    sk.write()
    md = ob.modifiers.get("Armature") or ob.modifiers.new("Armature", "ARMATURE"); md.object = bpy.data.objects["ToyRig"]
    return n_changed


# ---------------------------------------------------------------------------------------------- stand clips: legs
def _ik2(S, T, a, b, pole):
    """Knee position for hip S, ankle T, bone lengths a, b; the knee bends towards `pole`."""
    d = T - S; L = float(np.linalg.norm(d))
    L = min(max(L, abs(a - b) + 1e-3), a + b - 1e-3)
    u = d / max(np.linalg.norm(d), 1e-9)
    x = (a * a - b * b + L * L) / (2 * L)
    h = math.sqrt(max(a * a - x * x, 0.0))
    p = pole - u * (pole @ u)
    pn = np.linalg.norm(p)
    p = p / pn if pn > 1e-6 else np.array([0, -1.0, 0])
    return S + u * x + p * h, S + u * L


def stand_post(rest, keep_stagger=0.35, toe_in=0.7, lift=0.0, raise_k=1.0, axis="forward"):
    """bake_clip(post=...) for the clips that stand in place (stand_*, selectionmenu*). The old stand clips put one
    foot well in front of the other on tilted feet: on legs a quarter of the body's height that reads as one leg
    shorter. Per frame, with nothing remembered between frames (so as smooth as the clip is):
      - each ankle keeps its sideways place but only `keep_stagger` of its fore-aft distance from the feet's middle
        (axis 'forward': fore-aft as the character faces, -y in the clip's space, which is how he is looked at; the
        old aiming stance turns the hips ~35 degrees, so 'feet' = along the feet's own heading leaves most of it)
      - the feet lie flat (rest 'up' = world up), turned `toe_in` of the way to the feet's common heading, ankles
        at their rest height + lift: both soles on the floor
      - the body is raised (raise_k) so the legs keep the stretch the clip gave them instead of squatting deeper
      - hip-knee-ankle by two-bone IK, the knee towards where the clip had it.
    Works in the clip's upright space (what O / pos are in)."""
    Nr = {n: np.array(rest[n]) for n in rest.keys()}
    up = np.array([0, 0, 1.0])
    rig = bpy.data.objects["ToyRig"]
    rest_fwd = np.array([0, -1.0, 0])                 # the model faces -y at rest
    from_to = TA()["from_to"]
    legs = {}
    leg_bones = set()
    for s in "LR":
        hip, knee, foot = "bip_hip_" + s, "bip_knee_" + s, "bip_foot_" + s
        anchor = {}
        for n in _subtree(rig, hip):
            if n in (hip, knee, foot):
                continue
            a = rig.data.bones[n].parent.name
            while a not in (hip, knee, foot):
                a = rig.data.bones[a].parent.name
            anchor[n] = a
        legs[s] = (float(np.linalg.norm(Nr[knee][:3, 3] - Nr[hip][:3, 3])), float(np.linalg.norm(Nr[foot][:3, 3] - Nr[knee][:3, 3])),
                   float(Nr[foot][2, 3]), anchor)
        leg_bones.update(_subtree(rig, hip))

    def post(O, R, pos):
        hd = {}
        for s in "LR":
            D = R["bip_foot_" + s] @ Nr["bip_foot_" + s][:3, :3].T
            f = D @ rest_fwd; f = f - up * (f @ up); f /= max(np.linalg.norm(f), 1e-6); hd[s] = f
        common = hd["L"] + hd["R"]; common /= max(np.linalg.norm(common), 1e-6)
        mid = (pos["bip_foot_L"] + pos["bip_foot_R"]) * 0.5
        tgt, d0 = {}, {}
        for s in "LR":
            hip, foot = "bip_hip_" + s, "bip_foot_" + s
            ax = rest_fwd if axis == "forward" else common
            fa = float((pos[foot] - mid) @ ax)
            t = pos[foot] - ax * fa * (1 - keep_stagger)
            tgt[s] = t - up * (t @ up) + up * (legs[s][2] + lift)
            d0[s] = float(np.linalg.norm(pos[foot] - pos[hip]))
        # raise the body so that no leg is shorter (more bent) than the clip had it
        dz = 1e9
        for s in "LR":
            h = pos["bip_hip_" + s]; v = tgt[s] - h
            hor2 = float(v @ v - (v @ up) ** 2)
            want = math.sqrt(max(d0[s] ** 2 - hor2, 0.0))          # hip height above the ankle for the clip's stretch
            dz = min(dz, want - float(-(v @ up)))
        dz = max(dz, 0.0) * raise_k
        if dz > 1e-4:
            for n in pos:
                if n not in leg_bones:
                    pos[n] = pos[n] + up * dz
            for s in "LR":
                pos["bip_hip_" + s] = pos["bip_hip_" + s] + up * dz
        for s in "LR":
            hip, knee, foot = "bip_hip_" + s, "bip_knee_" + s, "bip_foot_" + s
            a, b, _, anchor = legs[s]
            ang = math.atan2(float(np.cross(hd[s], common) @ up), float(hd[s] @ common)) * toe_in
            ca, sa = math.cos(ang), math.sin(ang)
            h2 = np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1.0]]) @ hd[s]
            yaw = math.atan2(float(np.cross(rest_fwd, h2) @ up), float(rest_fwd @ h2))
            cy, sy = math.cos(yaw), math.sin(yaw)
            Rf = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1.0]]) @ Nr[foot][:3, :3]
            pole = (pos[knee] - pos[hip]) + (pos[knee] - pos[foot])
            k, t = _ik2(pos[hip], tgt[s], a, b, pole)
            Rh = from_to(R[hip] @ (Nr[hip][:3, :3].T @ (Nr[knee][:3, 3] - Nr[hip][:3, 3])), k - pos[hip]) @ R[hip]
            Rk = from_to(R[knee] @ (Nr[knee][:3, :3].T @ (Nr[foot][:3, 3] - Nr[knee][:3, 3])), t - k) @ R[knee]
            oldR = {hip: R[hip], knee: R[knee], foot: R[foot]}; oldP = {hip: pos[hip].copy(), knee: pos[knee].copy(), foot: pos[foot].copy()}
            newR = {hip: Rh, knee: Rk, foot: Rf}; newP = {hip: pos[hip], knee: k, foot: t}
            for n, anc in anchor.items():
                if n in pos:
                    dl = newR[anc] @ oldR[anc].T
                    pos[n] = newP[anc] + dl @ (pos[n] - oldP[anc]); R[n] = dl @ R[n]
            R[hip] = Rh; R[knee] = Rk; R[foot] = Rf
            pos[knee] = k; pos[foot] = t
    return post


def reweigh(cls, M0, joints=None, tube=False, drop_islands=None, torso_ids=None, knee_band=0.045, neck_band=None, skip=(), neck_colour=False, mirror_arm=None, shoulder_blend=0.30, elbow_band=None, shoulder_top=1.0, collar=True):
    """Position weights again on the same joints (M0 = the saved measure: the baked clips stay valid), then the fixes."""
    ta = TA()
    out = {"rig": ta["rig"](cls, overrides=M0, render=False, tube=tube, drop_islands=drop_islands)["weights"]["islands"]}
    out["torso_islands"] = torso_islands(torso_ids)
    out["knee"] = widen_knee(knee_band)
    out["joints"] = refine_weights(joints, neck_band=neck_band, neck_colour=neck_colour, shoulder_blend=shoulder_blend, shoulder_top=shoulder_top)
    if elbow_band:
        out["elbow"] = soften_elbow(elbow_band)
    if mirror_arm:
        out["mirror"] = mirror_shoulder(mirror_arm)
    if collar:
        out["collar"] = collar_weights()
    out["neck_sunk"] = sink_neck()
    out["chin"] = None      # clear_chin() tore the collar and did not remove the specks: not used
    bpy.ops.wm.save_mainfile()
    return out


# ------------------------------------------------------------------------------------------------------------- LOD
def make_lod(tris=7000, face_w=0.15, border_w=0.0, factor=1.0, border_dc=0.25):
    """RBodyLod: collapse decimation that spares the face and the vertices on colour borders (a plain collapse
    smeared the mouth, the eye and the sleeve badge: collapses across a border drag one colour into the other).
    Decimate's vertex group, inverted: a weighted vertex is collapsed less. Keep the weights LOW: at face 0.45 /
    border 0.6 / factor 2 the rest of the body paid for it and the sleeves' red ran onto the vest; the match camera
    looks down on the shoulders, hardly on the face."""
    src = bpy.data.objects["RBody"]
    old = bpy.data.objects.get("RBodyLod")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    sk = Skin(src)
    rest = bpy.app.driver_namespace["rest"]
    hy = float(rest["bip_head"].translation.y); hz = float(rest["bip_neck"].translation.z)
    Hh = float(sk.co[:, 2].max())
    head = sk.mass(["bip_head"])
    face = (head > 0.5) & (sk.co[:, 1] < hy - 0.015 * Hh) & (sk.co[:, 2] < hz + 0.16 * Hh)
    border = np.zeros(sk.n)
    for i in range(sk.n):
        if sk.adj[i]:
            border[i] = max(float(np.linalg.norm(sk.col[i] - sk.col[j])) for j, _ in sk.adj[i])
    w = np.maximum(face * face_w, (border > border_dc) * border_w)
    lod = src.copy(); lod.data = src.data.copy(); lod.name = "RBodyLod"; lod.data.name = "RBodyLod"
    bpy.context.scene.collection.objects.link(lod)
    vg = lod.vertex_groups.new(name="_keep")
    for i in np.where(w > 0)[0]:
        vg.add([int(i)], float(w[i]), "REPLACE")
    md = lod.modifiers.new("Dec", "DECIMATE"); md.decimate_type = "COLLAPSE"; md.ratio = float(tris) / len(src.data.polygons)
    md.use_collapse_triangulate = True; md.vertex_group = "_keep"; md.vertex_group_factor = factor; md.invert_vertex_group = True
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = lod; lod.select_set(True)
    bpy.ops.object.modifier_move_to_index(modifier="Dec", index=0); bpy.ops.object.modifier_apply(modifier="Dec")
    lod.vertex_groups.remove(lod.vertex_groups["_keep"])
    return {"tris": len(lod.data.polygons), "face_src": int(face.sum()), "border_src": int((border > border_dc).sum())}


def finish(cls, body_elements=None, tex_kw=None, lod_kw=None):
    """toy_auto.finish with this file's LOD."""
    ta = TA()
    ta["rest_pose"]()
    out = {"smooth": ta["smoothness"](cls)["median"], "lod": make_lod(**(lod_kw or {}))}
    out["tex"] = team_textures(cls, **(tex_kw or {"tex_name": ta["P"]("tex_name", "ToyN%s" % cls)}))
    out["export"] = ta["export"](cls, body_elements)
    bpy.ops.wm.save_mainfile()
    return out


def fix_stretched_uv(max_px=110, obj="PA"):
    """Triangles whose three UV corners lie in different texture islands (faces that filled a hole, Meshy's or ours)
    are drawn with everything that lies between those islands: stripes and specks of other parts' colours (on the
    Demoman: across the chin and under the beard; they turned blue with the team colour). Guide step 1.3.8: all
    three corners go to ONE texel, that of a sound neighbour face, the one nearest to the middle colour of the
    candidates (so a patch on skin takes skin)."""
    ob = bpy.data.objects[obj]; me = ob.data
    mat = me.materials[0]
    imgs = [n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and not any(k in n.image.name.lower() for k in ("metal", "normal", "rough"))]
    im = imgs[0]; S = im.size[0]
    px = np.array(im.pixels[:], dtype=np.float32).reshape(S, S, 4)[..., :3]
    bm = bmesh.new(); bm.from_mesh(me); uvl = bm.loops.layers.uv.active

    def ext(f):
        us = [l[uvl].uv for l in f.loops]
        return max(max(u.x for u in us) - min(u.x for u in us), max(u.y for u in us) - min(u.y for u in us)) * S
    bad = {f for f in bm.faces if ext(f) > max_px}
    fixed = 0; left = 0
    for f in bad:
        cands = []
        for v in f.verts:
            for l in v.link_loops:
                if l.face not in bad:
                    u = l[uvl].uv
                    c = px[min(max(int(u.y * S), 0), S - 1), min(max(int(u.x * S), 0), S - 1)]
                    cands.append((u.copy(), c)); break
        if not cands:
            left += 1; continue
        cols = np.array([c for _, c in cands]); mid = np.median(cols, axis=0)
        u = cands[int(np.argmin(np.abs(cols - mid).sum(1)))][0]
        for l in f.loops:
            l[uvl].uv = u
        fixed += 1
    bm.to_mesh(me); bm.free(); me.update()
    return {"stretched": len(bad), "fixed": fixed, "no_sound_neighbour": left}


# ------------------------------------------------------------------------------------------------------------ face
def clean_mouth(insert, grow=3, white=0.45):
    """PA. Meshy models the teeth as a clean insert (its own island) but leaves the main mesh's mouth cavity behind /
    across it: glossy red junk and flaps that cut over the teeth. Every main-mesh face that lies behind the insert's
    front, and the faces next to those that cover the white of the teeth, are removed; the lips' inner rim stays
    open against the insert."""
    from mathutils.bvhtree import BVHTree
    pa = bpy.data.objects["PA"]
    col = vertex_colours(pa)
    bm = bmesh.new(); bm.from_mesh(pa.data); lay = bm.verts.layers.int["island"]
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    sizes = {}
    for v in bm.verts:
        sizes[v[lay]] = sizes.get(v[lay], 0) + 1
    main = max(sizes, key=sizes.get)
    ins_f = [f for f in bm.faces if f.verts[0][lay] == insert]
    vs = sorted({v for f in ins_f for v in f.verts}, key=lambda v: v.index)
    vi = {v: i for i, v in enumerate(vs)}
    tree = BVHTree.FromPolygons([v.co.copy() for v in vs], [[vi[v] for v in f.verts] for f in ins_f])
    f_white = [min(min(col[v.index]) for v in f.verts) > white for f in ins_f]
    lo = Vector((min(v.co.x for v in vs), min(v.co.y for v in vs), min(v.co.z for v in vs)))
    hi = Vector((max(v.co.x for v in vs), max(v.co.y for v in vs), max(v.co.z for v in vs)))
    H = max(v.co.z for v in bm.verts) - min(v.co.z for v in bm.verts)
    eps = 0.0015 * H

    def front(p):
        return tree.ray_cast(Vector((p.x, lo.y - 0.2 * H, p.z)), Vector((0, 1, 0)))
    behind = set()
    for v in bm.verts:
        if v[lay] != main or not (lo.x < v.co.x < hi.x and lo.z < v.co.z < hi.z):
            continue
        h = front(v.co)
        # ... and not further back than the insert itself: the ray goes on through the head, and without this limit
        # the back of the collar at the mouth's height was "behind the teeth" too and got deleted (a hole in the nape)
        if h[0] is not None and h[0].y - eps < v.co.y < hi.y + 0.03 * H:
            behind.add(v)
    marked = {f for f in bm.faces if f.verts[0][lay] == main and sum(v in behind for v in f.verts) >= 2}
    n0 = len(marked)
    for _ in range(grow):
        add = set()
        for f in marked:
            for e in f.edges:
                for g in e.link_faces:
                    if g in marked or g in add or g.verts[0][lay] != main:
                        continue
                    cc = g.calc_center_median()
                    h = front(cc)
                    if h[0] is not None and f_white[h[2]] and cc.y < hi.y + 0.03 * H:
                        add.add(g)
        if not add:
            break
        marked |= add
    bmesh.ops.delete(bm, geom=list(marked), context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    n_loose = len(loose)
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(pa.data); bm.free(); pa.data.update()
    TA()["setP"]("teeth_island", int(insert))
    return {"behind_verts": len(behind), "cavity_faces": n0, "with_flaps": len(marked), "loose_verts": n_loose}


def sink_neck(depth=0.08, pull=0.5, rings=0):
    """RBody, after refine_weights. Meshy leaves junk inside the collar; a flap of it reaches up INTO THE MOUTH and
    cuts across the teeth (it is torso mesh, so clean_mouth's "behind the insert" does not see it). Torso vertices
    that stand in the mouth (inside the teeth insert's box as seen from the front), and `rings` rings of torso
    vertices round them, are sunk into the chest. rings 0: the flap is a long triangle from the BACK of the collar,
    two rings tore the collar's back rim down with it.
    Tried and dropped: sinking everything near the neck's cut, or everything "inside the head" by ray parity: both
    dragged the beard's foot (joined to the collar) down into a black bib."""
    ta = TA(); M = ta["P"]("M"); Hh = M["height"]
    insert = ta["P"]("teeth_island")
    if insert is None:
        return {"moved": 0, "note": "no teeth island"}
    ob = bpy.data.objects["RBody"]; sk = Skin(ob); me = ob.data
    rest = bpy.app.driver_namespace["rest"]
    axis = np.array(rest["bip_neck"].translation)
    head = sk.mass(["bip_head"])
    hv = head > 0.5
    ins = sk.iid == int(insert)
    lo = sk.co[ins].min(0); hi = sk.co[ins].max(0)
    torso = ~hv & ~sk.rigid
    # torso mesh has no business in front of the face at the mouth's height or above it (a collar's front tips
    # stand further out to the sides than the mouth is wide)
    mg = 0.015 * Hh
    seed = torso & (sk.co[:, 0] > lo[0] - mg) & (sk.co[:, 0] < hi[0] + mg) & (sk.co[:, 2] > lo[2] - mg) & (sk.co[:, 2] < hi[2] + 0.1 * Hh) & (sk.co[:, 1] < hi[1] + mg)
    sel = set(np.where(seed)[0].tolist())
    for _ in range(rings):
        for i in list(sel):
            for b, _d in sk.adj[i]:
                if torso[b]:
                    sel.add(b)
    for i in sel:
        p = sk.co[i].copy()
        p[2] -= depth * Hh
        p[0] = axis[0] + (p[0] - axis[0]) * (1 - pull); p[1] = axis[1] + (p[1] - axis[1]) * (1 - pull)
        me.vertices[int(i)].co = p
    me.update()
    return {"in_mouth": int(seed.sum()), "moved": len(sel)}


def clear_chin(d0=0.045, write=True):
    """RBody, after refine_weights. The shirt's neckline lies right under a chibi chin; the head is rigid, so a nod
    in the aim pose dips the chin THROUGH it and bits of shirt show on the chin as coloured specks (red, or blue on
    the other team: they looked like smeared texture). Torso vertices closer than d0 x height to the underside of
    the head are pushed down to that clearance. Vertices joined to the head by an edge (the neck's cut, a beard's
    foot on the collar) and their neighbours stay."""
    ta = TA(); M = ta["P"]("M"); Hh = M["height"]
    ob = bpy.data.objects["RBody"]; sk = Skin(ob); me = ob.data
    head = sk.mass(["bip_head"])
    hv = head > 0.5
    torso = ~hv & ~sk.rigid
    joined = np.zeros(sk.n, bool)
    for i in np.where(hv)[0]:
        for b, _ in sk.adj[i]:
            if torso[b]:
                joined[b] = True
    for i in np.where(joined)[0].tolist():
        for b, _ in sk.adj[i]:
            if torso[b]:
                joined[b] = True
    hidx = np.where(hv)[0]
    kd = KDTree(len(hidx))
    for q, i in enumerate(hidx):
        kd.insert(Vector(sk.co[i]), q)
    kd.balance()
    lo = sk.co[hv].min(0); hi = sk.co[hv].max(0)
    d = d0 * Hh
    cand = np.where(torso & ~joined & (sk.co[:, 2] > lo[2] - d) & (sk.co[:, 0] > lo[0]) & (sk.co[:, 0] < hi[0]) & (sk.co[:, 1] > lo[1]) & (sk.co[:, 1] < hi[1]))[0]
    moved = 0; deepest = 0.0
    for i in cand:
        _, q, dist = kd.find(Vector(sk.co[i]))
        j = hidx[q]
        if dist < d and sk.nrm[j][2] < -0.15 and sk.co[i, 2] < sk.co[j, 2] + 0.01 * Hh:
            push = d - dist
            me.vertices[int(i)].co.z -= push
            moved += 1; deepest = max(deepest, push)
    me.update()
    return {"moved": moved, "max_push": round(float(deepest), 1), "tested": int(len(cand))}


def _ss(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


def face_shapes(insert, eye_box=None, brow_islands=(), close=1.0, chin=0.05, blink_squash=0.96, write=True, lip_over=0.018, eye_islands=(), blink_reach=1.6, jaw_rise=None, teeth_back=0.012):
    """Blink and MouthClose for ToyBody (RBody's vertex order), as {shape: {vertex: delta}} in RBody's space; kept in
    driver_namespace['shapes'] and export/ToyN<Class>Rig.shapes.json for toy_auto.export.
    Blink: the eye is PAINTED on the face: the face's vertices round it are squashed onto the eye's middle line so
    the white closes to a slit; brow islands come down a little.
    MouthClose: the teeth insert goes onto the closing line and back behind the lips; lower lip, chin and what hangs
    on them come up, fading out over `chin` x height; the upper lip comes down the little that is left."""
    ta = TA(); M = ta["P"]("M"); Hh = M["height"]
    ob = bpy.data.objects["RBody"]; sk = Skin(ob)
    co, col = sk.co, sk.col
    X, Y, Z = co[:, 0], co[:, 1], co[:, 2]
    head = sk.mass(["bip_head"]) > 0.5
    n = sk.n
    rest = bpy.app.driver_namespace["rest"]
    hy = float(rest["bip_head"].translation.y)
    whiteish = (col.min(1) > 0.5) & ((col.max(1) - col.min(1)) < 0.3)
    shapes = {}
    info = {}
    # ---- Blink
    inserts = tuple(insert) if isinstance(insert, (tuple, list)) else (insert,)
    ins = np.isin(sk.iid, inserts)
    mouth_top = float(Z[ins].max())
    boxes = []
    for k in eye_islands:                       # eyes modelled as their own islands (Heavy's black ovals)
        e = sk.iid == k
        if e.any():
            boxes.append((float(X[e].min()), float(X[e].max()), float(Z[e].min()), float(Z[e].max())))
    if eye_box is not None:
        boxes += list(eye_box) if isinstance(eye_box[0], (tuple, list)) else [tuple(eye_box)]
    if not boxes:
        m = head & whiteish & (sk.iid == sk.main) & (Z > mouth_top + 0.02 * Hh) & (Y < hy)
        if m.sum() >= 3:
            boxes.append((float(X[m].min()), float(X[m].max()), float(Z[m].min()), float(Z[m].max())))
    d = np.zeros((n, 3))
    brow = np.isin(sk.iid, tuple(brow_islands)) if brow_islands else np.zeros(n, bool)
    for x0, x1, z0, z1 in boxes:
        xc, zc = (x0 + x1) / 2, (z0 + z1) / 2
        rx, rz = (x1 - x0) / 2 + 0.004 * Hh, (z1 - z0) / 2 + 0.004 * Hh
        rho = np.sqrt(((X - xc) / rx) ** 2 + ((Z - zc) / rz) ** 2)
        m = head & ~brow & ~ins & (Y < hy) & (rho < blink_reach)
        d[m, 2] = ((zc - Z) * blink_squash * (1 - _ss((rho - 1.0) / (blink_reach - 1.0))))[m]
    if boxes and brow.any():
        d[brow, 2] = -0.008 * Hh
    info["eye_boxes"] = [[round(v, 1) for v in b] for b in boxes]; info["blink_verts"] = int((np.abs(d[:, 2]) > 1e-4).sum())
    shapes["Blink"] = d
    # ---- MouthClose
    wt = ins & whiteish
    xs = np.arange(np.floor(X[wt].min()), np.ceil(X[wt].max()) + 1e-6, 1.0)
    top = np.full(len(xs), np.nan); bot = np.full(len(xs), np.nan)
    for i, x in enumerate(xs):
        m = wt & (np.abs(X - x) < 1.2)
        if m.sum() >= 2:
            top[i] = Z[m].max(); bot[i] = Z[m].min()
    ok = ~np.isnan(top); top = np.interp(xs, xs[ok], top[ok]); bot = np.interp(xs, xs[ok], bot[ok])
    kern = np.array([1, 2, 3, 2, 1.]) / 9
    sm = lambda a: np.convolve(np.pad(a, 2, mode="edge"), kern, mode="valid")
    top, bot = sm(top), sm(bot)
    wi = float(X[ins].max() - X[ins].min())
    xl, xr = float(X[ins].min()) + 0.12 * wi, float(X[ins].max()) - 0.12 * wi    # (the white seen at the vertices is narrower than the teeth)
    T = lambda x: np.interp(x, xs, top); B = lambda x: np.interp(x, xs, bot)
    line = lambda x: T(x) - 0.12 * (T(x) - B(x))
    wd = 0.02 * Hh
    lat = lambda x: _ss((x - (xl - wd)) / (wd * 0.7)) * _ss(((xr + wd) - x) / (wd * 0.7))
    front = Y < float(Y[ins].max()) + 0.03 * Hh
    region = head & front & (X > xl - wd * 1.2) & (X < xr + wd * 1.2)
    d = np.zeros((n, 3))
    d[ins, 2] = ((line(X) - Z) * lat(X))[ins]; d[ins, 1] = (0.07 * Hh * lat(X))[ins]
    gap = line(X) - B(X)
    below = region & ~ins & (Z < B(X) + 0.004 * Hh)
    g = 1 - _ss((B(X) - Z) / (chin * Hh))
    d[below, 2] = ((gap + lip_over * Hh) * g * lat(X))[below]
    above = region & ~ins & (Z > T(X) - 0.004 * Hh) & (Z < T(X) + 0.02 * Hh)
    d[above, 2] = (-(T(X) - line(X)) * (1 - _ss((Z - T(X)) / (0.02 * Hh))) * lat(X))[above]
    if jaw_rise is not None:
        # "miệng chỉ cần mấp máy đóng hờ thôi, không cần đóng hết": only the jaw comes up a little (lower lip, chin,
        # a tongue: everything of the head below the upper teeth), fading out down the chin; teeth and upper lip stay
        # SOFT edges: with the hard mask (below the teeth's bottom line, cut off 2% of the height beside the mouth)
        # the lip's inner rim was sheared at the corners of the mouth, its faces turned their backs and the white
        # teeth sheet behind showed as two white specks outside the mouth (Demoman). The rise now fades out sideways
        # over 6% of the height and upwards over 1.5%, and reaches a little past the mouth's corners.
        d = np.zeros((n, 3))
        wide = 0.06 * Hh
        lat_j = _ss((X - (xl - wide)) / wide) * _ss(((xr + wide) - X) / wide)
        up_j = 1 - _ss((Z - (B(X) - 0.004 * Hh)) / (0.015 * Hh))
        jaw = head & front & ~ins & (X > xl - wide) & (X < xr + wide) & (Z < B(X) + 0.012 * Hh)
        d[jaw, 2] = (jaw_rise * Hh * g * lat_j * up_j)[jaw]
        # ... and the teeth step back a little behind the lips while the jaw is up: the flattened teeth sheet lies
        # almost flush with the lower lip, and the risen lip (it curves back at the corners) let the sheet's lower
        # corners poke through - the specks were still there after the soft edges alone
        d[ins, 1] = teeth_back * Hh
        below = jaw
    shapes["MouthClose"] = d * close
    info.update({"mouth_x": [round(xl, 1), round(xr, 1)], "gap_mid": round(float(T(0) - B(0)), 1), "insert": int(ins.sum()),
                 "lower": int((below & (np.abs(d[:, 2]) > 0.05)).sum()), "upper": int((above & (np.abs(d[:, 2]) > 0.02)).sum())})
    out = {}
    for name, dd in shapes.items():
        idx = np.where(np.abs(dd).max(1) > 1e-5)[0]
        out[name] = {int(i): [round(float(v), 4) for v in dd[i]] for i in idx}
    bpy.app.driver_namespace["shapes"] = out
    if write:
        ta["write_json"](os.path.join(ta["EXPORT"], "ToyN%sRig.shapes.json" % ta["P"]("cls")),
                         {"verts": n, "shapes": {k: {str(i): v for i, v in s.items()} for k, s in out.items()}})
    return info


def shape_preview(name, shape, views, amount=1.0, res=520, cols=None):
    """Renders RBody with one face shape applied (the vertices are moved and put back)."""
    ta = TA()
    ob = bpy.data.objects["RBody"]; me = ob.data
    sh = bpy.app.driver_namespace["shapes"][shape] if shape else {}
    keep = {i: me.vertices[i].co.copy() for i in sh}
    for i, dl in sh.items():
        me.vertices[i].co = keep[i] + Vector(dl) * amount
    me.update()
    try:
        return ta["shot_sheet"](name, views, ["RBody"], res=res, cols=cols)
    finally:
        for i, c in keep.items():
            me.vertices[i].co = c
        me.update()


# -------------------------------------------------------------------------------------------------------- textures
def _hsv(px):
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    mx = px[..., :3].max(-1); mn = px[..., :3].min(-1); d = mx - mn
    sa = np.where(mx > 1e-5, d / np.maximum(mx, 1e-5), 0); dd = np.maximum(d, 1e-6)
    h = np.where(mx == r, ((g - b) / dd) % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) / 6.0
    return h, sa, mx


def team_textures(cls, tex_name, cloth_value=0.28, sat=0.5, hue=(0.93, 0.04), keep_bones=("bip_head",), keep_rigid=False,
                  gutter=12, junk=True, min_patch=0.004):
    """<tex_name>_red.png / _blue.png from RBody's texture, decided FACE BY FACE (toy_auto.textures decided texel by
    texel from the colour alone and smeared: leather and dark skin share the reds' hue, and the texels between two
    UV islands belonged to nobody, so every seam - seat, joints, cuffs - kept a red or a blue fringe).
      1. every texel gets an owner: the face drawn over it; the gutter texels take the nearest owner (`gutter` px),
         because bilinear filtering and mip maps read them along every UV seam
      2. faces: KEEP (head, rigid accessories), CLOTH (bright red at all three corners), BORDER (one or two), OTHER;
         cloth + border patches smaller than `min_patch` of the cloth are OTHER (Meshy's stray specks)
      3. blue = the reds of CLOTH texels (any brightness: their shadows too); on BORDER texels only bright or deep
         crimson reds; nothing else
      4. junk: a saturated red / orange texel on a face that is not cloth and whose corners are another colour (specks
         on the chin, inside a collar) is painted with the face's own colour, in BOTH textures."""
    ta = TA()
    ob = bpy.data.objects["RBody"]; me = ob.data
    mat = me.materials[0]
    imgs = [n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and not any(k in n.image.name.lower() for k in ("metal", "normal", "rough"))]
    im = imgs[0]; S = im.size[0]
    px = np.array(im.pixels[:], dtype=np.float32).reshape(S, S, 4).copy()
    n = len(me.vertices)
    nf = len(me.polygons)
    uv = np.zeros(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    lv = np.zeros(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv)
    sk = Skin(ob)
    names = set(keep_bones)
    hw = sk.mass(list(names))
    vkeep = (hw > 0.5) | (sk.rigid & keep_rigid)
    # 1. owners
    own = np.full((S, S), -1, np.int32)
    for p in me.polygons:
        li = list(p.loop_indices)[:3]
        t = uv[li] * S
        if np.ptp(t, axis=0).max() > 160:
            continue
        x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 2, S)
        if x1 <= x0 or y1 <= y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5); a, b, c = t
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9:
            continue
        l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / den; l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / den; l3 = 1 - l1 - l2
        m = (l1 >= -0.02) & (l2 >= -0.02) & (l3 >= -0.02)
        sub = own[y0:y1, x0:x1]; sub[m] = p.index
    covered = own >= 0
    for _ in range(gutter):
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            src = np.roll(own, (dy, dx), axis=(0, 1))
            m = (own < 0) & (src >= 0)
            own[m] = src[m]
    # 2. classes
    h, sa, mx = _hsv(px)
    xi = np.clip((uv[:, 0] * S).astype(int), 0, S - 1); yi = np.clip((uv[:, 1] * S).astype(int), 0, S - 1)
    lc = px[yi, xi, :3]
    lh, lsa, lmx = _hsv(lc)
    hs = np.where(h > 0.5, h - 1, h)
    lred = ((lh > hue[0]) | (lh < hue[1])) & (lsa > sat) & (lmx > cloth_value)
    # the cloth in deep shadow (under a belt, along a pouch): dark but crimson and strongly saturated; leather is
    # greyer, dark skin browner. Without it a dark red hairline stayed along every pouch on the blue team.
    lred |= ((lh > 0.945) | (lh < 0.008)) & (lsa > 0.72) & (lmx > 0.08)
    KEEP, CLOTH, BORDER, OTHER = 1, 2, 3, 0
    fcls = np.zeros(nf, np.int8)
    fcol = np.zeros((nf, 3), np.float32)
    for p in me.polygons:
        li = list(p.loop_indices)[:3]
        fcol[p.index] = np.median(lc[li], axis=0)
        if vkeep[list(p.vertices)].any():
            fcls[p.index] = KEEP
        else:
            k = int(lred[li].sum())
            fcls[p.index] = CLOTH if k == 3 else BORDER if k > 0 else OTHER
    par = {}

    def find(x):
        while par.setdefault(x, x) != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    cb = [p for p in me.polygons if fcls[p.index] in (CLOTH, BORDER)]
    for p in cb:
        vs = list(p.vertices)
        for v in vs[1:]:
            par[find(v)] = find(vs[0])
    area = {}
    for p in cb:
        r_ = find(p.vertices[0]); area[r_] = area.get(r_, 0.0) + p.area
    tot = sum(area.values()) or 1.0
    small = 0
    for p in cb:
        if area[find(p.vertices[0])] < min_patch * tot:
            fcls[p.index] = OTHER; small += 1
    tcls = np.where(own >= 0, fcls[np.clip(own, 0, nf - 1)], OTHER)
    # 4. junk first (so that both textures get it)
    n_junk = 0
    if junk:
        tface = fcol[np.clip(own, 0, nf - 1)]
        diff = np.abs(px[..., :3] - tface).max(-1)
        fh, fsa, fmx = _hsv(tface)
        face_red = ((fh > 0.9) | (fh < 0.11)) & (fsa > 0.6) & (fmx > 0.3)
        jm = (own >= 0) & ((tcls == KEEP) | (tcls == OTHER)) & ((h > 0.9) | (h < 0.11)) & (sa > 0.6) & (mx > 0.3) & (diff > 0.2) & ~face_red
        # only specks: a real red feature (a tongue, a painted stripe) covers whole faces and so their corners
        px[..., :3][jm] = tface[jm]
        n_junk = int(jm.sum())
        h, sa, mx = _hsv(px); hs = np.where(h > 0.5, h - 1, h)
    # 3. the reds
    skinm = (tcls == KEEP) & (mx > 0.2) & (sa > 0.22) & (hs > 0.0) & (hs < 0.10)
    hue_hi = hue[1]; skin_h = None
    if skinm.sum() > 3000:
        skin_h = float(np.median(hs[skinm])); hue_hi = min(hue_hi, skin_h - 0.02)
    reddish = (h > hue[0] - 0.03) | (h < hue_hi)
    deep = ((h > 0.945) | (h < 0.008)) & (sa > 0.72)
    red_cloth = (tcls == CLOTH) & reddish & (sa > 0.35) & (mx > 0.04)
    red_border = (tcls == BORDER) & reddish & (((sa > sat) & (mx > cloth_value)) | deep)
    red = red_cloth | red_border
    h2 = 0.6 + hs * 0.5

    def hsv2rgb(h_, s_, v_):
        i = np.floor(h_ * 6).astype(int) % 6; f = h_ * 6 - np.floor(h_ * 6); p_ = v_ * (1 - s_); q = v_ * (1 - f * s_); t_ = v_ * (1 - (1 - f) * s_)
        return np.choose(i, [v_, q, p_, p_, t_, v_]), np.choose(i, [t_, v_, v_, q, p_, p_]), np.choose(i, [p_, p_, t_, v_, v_, q])
    R, G_, B = hsv2rgb(h2, sa * 0.9, mx)
    out = px.copy(); out[..., 0] = np.where(red, R, px[..., 0]); out[..., 1] = np.where(red, G_, px[..., 1]); out[..., 2] = np.where(red, B, px[..., 2])
    ta["setP"]("tex_name", tex_name)
    for nm, arr in ((tex_name + "_red", px), (tex_name + "_blue", out)):
        if nm in bpy.data.images:
            bpy.data.images.remove(bpy.data.images[nm])
        a = arr.copy(); a[..., 3] = 1
        o = bpy.data.images.new(nm, S, S, alpha=False); o.pixels.foreach_set(a.ravel()); o.filepath_raw = os.path.join(ta["TEX_DIR"], nm + ".png"); o.file_format = "PNG"; o.save()
    ta["setP"]("tex_node_image", im.name)
    return {"size": S, "covered": round(float(covered.mean()), 3), "with_gutter": round(float((own >= 0).mean()), 3), "blue_px": int(red.sum()),
            "faces": {"keep": int((fcls == KEEP).sum()), "cloth": int((fcls == CLOTH).sum()), "border": int((fcls == BORDER).sum())},
            "small_patches_dropped": small, "junk_px": n_junk, "skin_hue": skin_h}


def tex_preview(name, views, image, objs=("RBody",), res=560, cols=None):
    """shot_sheet with another image in the body material's texture node (e.g. '<tex>_blue')."""
    ta = TA()
    nodes = []
    for o in objs:
        mat = bpy.data.objects[o].data.materials[0]
        for nd in mat.node_tree.nodes:
            if nd.type == "TEX_IMAGE" and nd.image and nd.image.name == ta["P"]("tex_node_image"):
                nodes.append((nd, nd.image)); nd.image = bpy.data.images[image]
    try:
        return ta["shot_sheet"](name, views, list(objs), res=res, cols=cols)
    finally:
        for nd, im in nodes:
            nd.image = im


def clean_teeth_texture(insert, radius=9, white=0.5):
    """The teeth insert's own texture: Meshy smears black across the white (a wedge between the two rows, blots on
    a tooth); under the toon shader that reads as a gap in the teeth. On the insert's front faces the white is
    CLOSED in texture space (dilate then erode by `radius` texels) and what the closing adds - the black inside and
    between the teeth - takes the colour of the white next to it. Changes the body material's image in the .blend
    (run before team_textures); the rows still part by the step in the mesh."""
    ta = TA()
    ob = bpy.data.objects["RBody"]; me = ob.data
    mat = me.materials[0]
    imgs = [n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and not any(k in n.image.name.lower() for k in ("metal", "normal", "rough"))]
    im = imgs[0]; S = im.size[0]
    px = np.array(im.pixels[:], dtype=np.float32).reshape(S, S, 4)
    uv = np.zeros(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    iid = np.zeros(len(me.vertices), np.int32); me.attributes["island"].data.foreach_get("value", iid)
    front = np.zeros((S, S), bool)
    for p in me.polygons:
        if iid[p.vertices[0]] != insert or p.normal.y > -0.2:
            continue
        t = uv[list(p.loop_indices)[:3]] * S
        x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 2, S)
        xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5); a, b, c = t
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9:
            continue
        l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / den; l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / den; l3 = 1 - l1 - l2
        front[y0:y1, x0:x1] |= (l1 >= -0.05) & (l2 >= -0.05) & (l3 >= -0.05)
    ys, xs = np.where(front)
    if len(ys) == 0:
        return {"front_px": 0}
    y0, y1, x0, x1 = ys.min() - radius - 2, ys.max() + radius + 3, xs.min() - radius - 2, xs.max() + radius + 3
    sub = px[y0:y1, x0:x1, :3]; fr = front[y0:y1, x0:x1]
    mn = sub.min(-1); mx = sub.max(-1)
    W = fr & (mn > white) & ((mx - mn) < 0.3)

    def grow(m):
        g = m.copy()
        g[1:, :] |= m[:-1, :]; g[:-1, :] |= m[1:, :]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]
        return g
    C = W.copy()
    for _ in range(radius):
        C = grow(C)
    for _ in range(radius):
        C = ~grow(~C)
    fill = C & fr & ~W
    done = W.copy(); col = sub.copy()
    for _ in range(4 * radius):
        todo = fill & ~done
        if not todo.any():
            break
        acc = np.zeros_like(col); cnt = np.zeros(done.shape)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            d2 = np.roll(done, (dy, dx), axis=(0, 1)); c2 = np.roll(col, (dy, dx), axis=(0, 1))
            acc += c2 * d2[..., None]; cnt += d2
        hit = todo & (cnt > 0)
        col[hit] = acc[hit] / cnt[hit][:, None]
        done |= hit
    sub[fill & done] = col[fill & done]
    px[y0:y1, x0:x1, :3] = sub
    im.pixels.foreach_set(px.ravel()); im.update()
    try:
        im.pack()
    except Exception:
        pass
    return {"front_px": int(front.sum()), "white_px": int(W.sum()), "filled_px": int((fill & done).sum())}


def whiten_teeth(insert, objs=("PA", "RBody"), white=0.5, bins=12, margin=0.06):
    """The teeth insert is two white rows with a step between them; Meshy paints the step's faces (and blots on the
    rows' ends) black, which the toon shader shows as gaps in the teeth ("răng không liền mạch"). Every face of the
    insert that lies between the top of the upper row and the bottom of the lower one, across the width the white
    covers, and does not face backwards, takes the texel of the nearest white vertex: one unbroken white block, the
    rows still parted by the step's shading. (Closing the white in texture space found nothing: the black is on
    other faces, not inside the white ones.) UVs only, on PA (kept by every later reweigh) and on RBody."""
    out = {}
    for name in objs:
        ob = bpy.data.objects[name]; me = ob.data
        col = vertex_colours(ob)
        bm = bmesh.new(); bm.from_mesh(me); lay = bm.verts.layers.int["island"]; uvl = bm.loops.layers.uv.active
        vs = [v for v in bm.verts if v[lay] == insert]
        if not vs:
            bm.free(); continue
        isw = {v: (col[v.index].min() > white and col[v.index].max() - col[v.index].min() < 0.3) for v in vs}
        wv = [v for v in vs if isw[v]]
        xs = np.array([v.co.x for v in wv]); zs = np.array([v.co.z for v in wv])
        x0, x1 = xs.min(), xs.max()
        zh = max(v.co.z for v in vs) - min(v.co.z for v in vs)
        edges = np.linspace(x0, x1, bins + 1); cen = (edges[:-1] + edges[1:]) / 2
        top = np.full(bins, np.nan); bot = np.full(bins, np.nan)
        for i in range(bins):
            m = (xs >= edges[i] - (x1 - x0) / bins) & (xs <= edges[i + 1] + (x1 - x0) / bins)
            if m.sum() >= 2:
                top[i] = zs[m].max(); bot[i] = zs[m].min()
        ok = ~np.isnan(top)
        T = lambda x: float(np.interp(x, cen[ok], top[ok])); B = lambda x: float(np.interp(x, cen[ok], bot[ok]))
        kd = KDTree(len(wv))
        for i, v in enumerate(wv):
            kd.insert(v.co, i)
        kd.balance()
        n = 0
        for f in bm.faces:
            if f.verts[0][lay] != insert or all(isw[v] for v in f.verts):
                continue
            c = f.calc_center_median()
            if not (x0 - 0.15 * (x1 - x0) <= c.x <= x1 + 0.15 * (x1 - x0)) or f.normal.y > 0.3:
                continue
            if B(c.x) - margin * zh <= c.z <= T(c.x) + margin * zh:
                v = wv[kd.find(c)[1]]
                u = None
                for l in v.link_loops:
                    if all(isw[q] for q in l.face.verts):
                        u = l[uvl].uv.copy(); break
                if u is None:
                    u = v.link_loops[0][uvl].uv.copy()
                for l in f.loops:
                    l[uvl].uv = u
                n += 1
        bm.to_mesh(me); bm.free(); me.update()
        out[name] = {"whitened_faces": n, "white_verts": len(wv), "insert_verts": len(vs)}
    return out


def flatten_teeth(insert, objs=("PA", "RBody"), white=0.5, bins=10, margin=0.08, depth=0.6, recess=0.5):
    """The game's toon shader draws its outline as a black hull (FlatKit 'With Outline', _OutlineWidth 1.2, no
    per-vertex width). On the teeth insert the upper row stands in front of the lower one: the step's underside
    faces away from the camera, its hull hangs black over the whole lower row, and a tooth's side makes a black bar
    across the upper one - Blender's previews never show this. So the insert's front is made ONE smooth sheet: every
    vertex of the insert in the teeth's zone (between the rows' top and bottom, the front `depth` of the insert) goes
    to the sheet y = front(x), the smoothed front-most depth across the mouth. No step, nothing for the hull to
    hang on. Run whiten_teeth first (the step's faces must be white) and face_shapes after."""
    out = {}
    for name in objs:
        ob = bpy.data.objects[name]; me = ob.data
        col = vertex_colours(ob)
        iid = np.zeros(len(me.vertices), np.int32); me.attributes["island"].data.foreach_get("value", iid)
        co = np.array([v.co[:] for v in me.vertices])
        ins = np.where(iid == insert)[0]
        if len(ins) == 0:
            continue
        c = co[ins]
        isw = (col[ins].min(1) > white) & ((col[ins].max(1) - col[ins].min(1)) < 0.3)
        x0, x1 = c[isw, 0].min(), c[isw, 0].max()
        zt, zb = c[isw, 2].max(), c[isw, 2].min()
        zh = c[:, 2].max() - c[:, 2].min(); dy = c[:, 1].max() - c[:, 1].min()
        w = x1 - x0
        edges = np.linspace(x0 - 0.15 * w, x1 + 0.15 * w, bins + 1); cen = (edges[:-1] + edges[1:]) / 2
        fr = np.full(bins, np.nan)
        zone = (c[:, 2] >= zb - margin * zh) & (c[:, 2] <= zt + margin * zh)
        for i in range(bins):
            m = zone & (c[:, 0] >= edges[i] - w / bins) & (c[:, 0] <= edges[i + 1] + w / bins)
            if m.sum() >= 2:
                fr[i] = c[m, 1].min()
        ok = ~np.isnan(fr)
        f = np.interp(cen, cen[ok], fr[ok])
        f = np.convolve(np.pad(f, 2, mode="edge"), np.array([1, 2, 3, 2, 1.]) / 9, mode="valid")
        front = np.interp(c[:, 0], cen, f)
        sel = zone & (c[:, 0] >= edges[0]) & (c[:, 0] <= edges[-1]) & (c[:, 1] < front + depth * dy)
        moved = np.abs(c[sel, 1] - front[sel])
        for k in np.where(sel)[0]:
            me.vertices[int(ins[k])].co.y = float(front[k])
        # the rest of the insert (its gum-coloured ends and top: dark faces whose hull showed as a black wedge in the
        # corner of the mouth) stands back behind the sheet by `recess` x the insert's depth, under the lips
        n_back = 0
        for k in np.where(~sel)[0]:
            y_min = float(front[k] + recess * dy)
            if c[k, 1] < y_min:
                me.vertices[int(ins[k])].co.y = y_min; n_back += 1
        me.update()
        out[name] = {"recessed": n_back, "moved": int(sel.sum()), "max_move": round(float(moved.max()) if sel.any() else 0.0, 4), "depth": round(float(dy), 4)}
    return out


def teeth_normals(insert, obj="RBody", normal=(0.0, -0.94, 0.34)):
    """RBody (after flatten_teeth, before make_lod / export). The flattened teeth are one sheet, but its faces towards
    the recessed rim slope, and the cel shader turns every slope into a hard grey band (grey triangles on the white).
    All corners of the insert's forward faces get ONE normal, forward and a little up: the teeth shade as a single
    flat tone. Custom split normals; a later reweigh rebuilds RBody, so run it again then."""
    ob = bpy.data.objects[obj]; me = ob.data
    iid = np.zeros(len(me.vertices), np.int32); me.attributes["island"].data.foreach_get("value", iid)
    nl = len(me.loops)
    cur = np.array([c.vector[:] for c in me.corner_normals], dtype=np.float32)
    n = np.array(normal, dtype=np.float32); n /= np.linalg.norm(n)
    k = 0
    for p in me.polygons:
        if iid[p.vertices[0]] == insert and p.normal.y < 0.3:
            for li in p.loop_indices:
                cur[li] = n; k += 1
    me.normals_split_custom_set([tuple(float(x) for x in v) for v in cur])
    me.update()
    return {"corners": k, "of": nl}


# ------------------------------------------------------------------------------------------------- Heavy's details
def _body_image(ob):
    mat = ob.data.materials[0]
    imgs = [n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and not any(k in n.image.name.lower() for k in ("metal", "normal", "rough"))]
    return imgs[0]


def flat_island_colour(island, obj="RBody", bright=0.62, lighten=1.0, facing=None):
    """An island of one material whose texture carries painted highlights (the Heavy's tongue: pink with large white
    glints; under the toon shader the whole piece read as white teeth, and Tho took it for a lower row of teeth I
    had painted). The island's texels brighter than `bright` in every channel take the island's median colour of
    the others. Changes the body image in the .blend: run before team_textures."""
    ob = bpy.data.objects[obj]; me = ob.data
    im = _body_image(ob); S = im.size[0]
    px = np.array(im.pixels[:], dtype=np.float32).reshape(S, S, 4)
    uv = np.zeros(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    iid = np.zeros(len(me.vertices), np.int32); me.attributes["island"].data.foreach_get("value", iid)
    mask = np.zeros((S, S), bool)
    # facing: (axis, min) keeps only the faces whose normal's component on that axis is above min, e.g. ("z", 0.35) =
    # the faces that look UP. The Heavy's lower piece is a row of lower TEETH (front, white - correct) with the
    # TONGUE lying behind it (top, pink with white glints): flattening the whole island painted the teeth red too.
    ai = {"x": 0, "y": 1, "z": 2}
    for p in me.polygons:
        if iid[p.vertices[0]] != island:
            continue
        if facing is not None and p.normal[ai[facing[0]]] < facing[1]:
            continue
        t = uv[list(p.loop_indices)[:3]] * S
        x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 2, S)
        xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5); a, b, c = t
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9:
            continue
        l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / den; l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / den; l3 = 1 - l1 - l2
        pad = 0.3 if facing is None else 0.02
        mask[y0:y1, x0:x1] |= (l1 >= -pad) & (l2 >= -pad) & (l3 >= -pad)
    sub = px[..., :3][mask]
    glint = sub.min(1) > bright
    if (~glint).sum() < 10:
        return {"texels": int(mask.sum()), "changed": 0}
    med = np.median(sub[~glint], axis=0) * lighten
    yy, xx = np.where(mask)
    sel = glint
    px[yy[sel], xx[sel], :3] = np.clip(med, 0, 1)
    im.pixels.foreach_set(px.ravel()); im.update()
    try:
        im.pack()
    except Exception:
        pass
    return {"texels": int(mask.sum()), "changed": int(sel.sum()), "colour": [round(float(x), 2) for x in med]}


def tidy_bandolier(objs=("PA", "RBody"), zr=(0.35, 0.86), casing_len=(0.06, 0.105), casing_r=0.017, snap=True, belt_min=0.17):
    """A belt of cartridges that Meshy makes as dozens of loose islands with ragged sides and a streaked texture.
    Per object (PA keeps it through every reweigh, RBody is what is exported), by shape and colour only:
      casing = a loose island on the torso, long and thin (length casing_len x height, radius < casing_r x height),
               not orange; tip = a loose island on the torso that is orange (copper)
      - every casing's vertices are snapped onto a clean cylinder round the island's own axis (median radius)
      - every casing face takes ONE texel (the calmest texel near the casings' median colour), every tip face one
        copper texel: no streaks, no blots.
    Larger mixed islands of the belt are coloured face by face (orange -> the copper texel, the rest -> the casing
    texel) and keep their shape."""
    out = {}
    for name in objs:
        ob = bpy.data.objects[name]; me = ob.data
        im = _body_image(ob); S = im.size[0]
        px = np.array(im.pixels[:], dtype=np.float32).reshape(S, S, 4)[..., :3]
        col = vertex_colours(ob)
        n = len(me.vertices)
        co = np.array([v.co[:] for v in me.vertices])
        iid = np.zeros(n, np.int32); me.attributes["island"].data.foreach_get("value", iid)
        zmin = co[:, 2].min(); H = co[:, 2].max() - zmin
        sizes = np.bincount(iid); main = int(np.argmax(sizes))
        xw = np.abs(co[iid == main][:, 0])
        is_orange = lambda c: (c[..., 0] > 0.45) & (c[..., 1] / np.maximum(c[..., 0], 1e-6) > 0.38) & (c[..., 1] / np.maximum(c[..., 0], 1e-6) < 0.78) & (c[..., 2] < 0.4 * c[..., 0] + 0.12)
        casings, tips, mixed = [], [], []
        for k in np.unique(iid):
            if k == main:
                continue
            idx = np.where(iid == k)[0]
            c = co[idx]; cen = c.mean(0)
            zr_ = (cen[2] - zmin) / H
            if not (zr[0] < zr_ < zr[1]) or len(idx) < 40:
                continue
            w, v = np.linalg.eigh(np.cov((c - cen).T))
            ax = v[:, 2]; L = float(np.ptp((c - cen) @ ax)); r = float(np.sqrt(max(w[0] + w[1], 0)))
            mc = col[idx].mean(0)
            if is_orange(mc):
                tips.append(k)
            elif casing_len[0] * H < L < casing_len[1] * H and r < casing_r * H and mc.max() < 0.5:
                casings.append((k, cen, ax))
            elif L < 0.16 * H and r < 0.03 * H and mc.max() < 0.5 and is_orange(col[idx]).mean() > 0.05:
                mixed.append(k)
        if not casings:
            out[name] = {"casings": 0}; continue
        uv = np.zeros(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
        lv = np.zeros(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv)
        xi = np.clip((uv[:, 0] * S).astype(int), 2, S - 3); yi = np.clip((uv[:, 1] * S).astype(int), 2, S - 3)

        def calm_texel(loop_mask, want=None):
            li = np.where(loop_mask)[0]
            cs = px[yi[li], xi[li]]
            med = np.median(cs, axis=0) if want is None else np.array(want)
            var = np.zeros(len(li))
            for dy, dx in ((2, 0), (-2, 0), (0, 2), (0, -2)):
                var = np.maximum(var, np.abs(px[yi[li] + dy, xi[li] + dx] - cs).max(1))
            score = np.abs(cs - med).sum(1) + 2.0 * var
            b = li[int(np.argmin(score))]
            return uv[b].copy(), px[yi[b], xi[b]]
        cas_ids = [k for k, _, _ in casings]
        u_cas, c_cas = calm_texel(np.isin(iid[lv], cas_ids))
        u_tip, c_tip = calm_texel(np.isin(iid[lv], tips) & is_orange(px[yi, xi])) if tips else (u_cas, c_cas)
        # shapes
        moved = 0.0
        if snap:
            for k, cen, ax in casings:
                idx = np.where(iid == k)[0]
                rel = co[idx] - cen
                t = rel @ ax
                rad = rel - np.outer(t, ax)
                rr = np.linalg.norm(rad, axis=1)
                r0 = float(np.median(rr[rr > 0.3 * np.median(rr)]))
                keep_end = np.abs(t) > 0.46 * np.ptp(t)          # the two end caps keep their centre vertices
                new = rad / np.maximum(rr, 1e-9)[:, None] * r0
                new[rr < 0.35 * r0] = rad[rr < 0.35 * r0]
                p_new = cen + np.outer(t, ax) + new
                moved = max(moved, float(np.linalg.norm(p_new - co[idx], axis=1).max()))
                for i, p in zip(idx, p_new):
                    me.vertices[int(i)].co = p
        # the stretch of the belt that is part of the main mesh: the belt lies in a plane (a sash), fitted through
        # the casings' centres; main-mesh vertices in that slab that are lighter than the vest under it are belt
        in_belt = None
        if len(casings) >= 6:
            cc = np.array([c for _, c, _ in casings]); c0 = cc.mean(0)
            w_, v_ = np.linalg.eigh(np.cov((cc - c0).T)); nrm_ = v_[:, 0]
            half = 0.5 * np.median([np.ptp((co[iid == k] - c) @ a) for k, c, a in casings]) + 0.02 * H
            in_belt = (iid == main) & (np.abs((co - c0) @ nrm_) < half) & (co[:, 2] > zmin + zr[0] * H) & (co[:, 2] < zmin + zr[1] * H)
        # colours
        uvd = me.uv_layers.active.data
        nf = {"casing": 0, "tip": 0}
        for p in me.polygons:
            k = iid[p.vertices[0]]
            if k in cas_ids:
                u = u_cas; nf["casing"] += 1
            elif k in tips or k in mixed:
                u = u_tip if is_orange(col[list(p.vertices)].mean(0)) else u_cas
                nf["tip" if u is u_tip else "casing"] += 1
            elif k == main and in_belt is not None and in_belt[list(p.vertices)].all():
                mc = col[list(p.vertices)].mean(0)
                if is_orange(mc):
                    u = u_tip
                elif mc.max() > belt_min:
                    u = u_cas
                else:
                    continue
                nf["main"] = nf.get("main", 0) + 1
            else:
                continue
            for li in p.loop_indices:
                uvd[li].uv = (float(u[0]), float(u[1]))
        me.update()
        out[name] = {"casings": len(casings), "tips": len(tips), "mixed": len(mixed), "max_move_pct": round(moved / H * 100, 2),
                     "casing_colour": [round(float(x), 2) for x in c_cas], "tip_colour": [round(float(x), 2) for x in c_tip], "faces": nf}
    return out


def restore_pa(cls):
    """PA back from blend/ToyN<Class>_night.blend (the welded Meshy mesh of the night run, before any repair)."""
    ta = TA()
    night = os.path.join(ta["CHAR"], "blend", "ToyN%s_night.blend" % cls)
    with bpy.data.libraries.load(night) as (src, dst):
        dst.meshes = [m for m in src.meshes if m == "PA"]
    new = dst.meshes[0]
    pa = bpy.data.objects["PA"]; old = pa.data
    pa.data = new; old.name = "PA_old"; new.name = "PA"
    bpy.data.meshes.remove(old)
    return {"verts": len(new.vertices)}


def restore_image(cls):
    """The body texture's pixels back from blend/ToyN<Class>_night.blend (undoes flat_island_colour and the like)."""
    ta = TA()
    ob = bpy.data.objects["RBody"]; im = _body_image(ob)
    night = os.path.join(ta["CHAR"], "blend", "ToyN%s_night.blend" % cls)
    before = set(bpy.data.images)
    with bpy.data.libraries.load(night) as (src, dst):
        dst.images = [n for n in src.images if n == im.name or n == im.name.split(".")[0]]     # 'Image_0.001' here is 'Image_0' there
    new = [i for i in bpy.data.images if i not in before]
    if not new:
        return {"restored": False}
    px = np.array(new[0].pixels[:], dtype=np.float32)
    if len(px) != len(im.pixels):
        return {"restored": False, "why": "size"}
    diff = float(np.abs(px - np.array(im.pixels[:], dtype=np.float32)).max())
    im.pixels.foreach_set(px); im.update()
    bpy.data.images.remove(new[0])
    return {"restored": True, "max_diff": round(diff, 3)}


def paint_tongue(island, rho_max=0.78, bright=0.62, obj="RBody"):
    """An island that is a row of lower teeth with the tongue inside it, BOTH painted white by Meshy (Heavy: under
    the toon shader one white lump; Tho: the white inside is the tongue, and the row round it is teeth that must stay
    white). The tongue is the middle of the island seen from above: faces whose centre lies within rho_max of the
    island's half-extents (an ellipse in x / y) have their bright texels painted the island's own red (the median
    of its texels that are not bright); the outer arc - the teeth - is not touched."""
    ob = bpy.data.objects[obj]; me = ob.data
    im = _body_image(ob); S = im.size[0]
    px = np.array(im.pixels[:], dtype=np.float32).reshape(S, S, 4)
    uv = np.zeros(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    iid = np.zeros(len(me.vertices), np.int32); me.attributes["island"].data.foreach_get("value", iid)
    co = np.array([v.co[:] for v in me.vertices])
    c = co[iid == island]
    cen = (c.min(0) + c.max(0)) / 2; half = (c.max(0) - c.min(0)) / 2

    def raster(p, pad):
        t = uv[list(p.loop_indices)[:3]] * S
        x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 2, S)
        xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5); a, b, cc = t
        den = (b[1] - cc[1]) * (a[0] - cc[0]) + (cc[0] - b[0]) * (a[1] - cc[1])
        if abs(den) < 1e-9:
            return None
        l1 = ((b[1] - cc[1]) * (xs - cc[0]) + (cc[0] - b[0]) * (ys - cc[1])) / den; l2 = ((cc[1] - a[1]) * (xs - cc[0]) + (a[0] - cc[0]) * (ys - cc[1])) / den; l3 = 1 - l1 - l2
        return x0, y0, x1, y1, (l1 >= -pad) & (l2 >= -pad) & (l3 >= -pad)
    allm = np.zeros((S, S), bool); tong = np.zeros((S, S), bool); teeth = np.zeros((S, S), bool)
    nt = 0
    for p in me.polygons:
        if iid[p.vertices[0]] != island:
            continue
        r = raster(p, 0.05)
        if r is None:
            continue
        x0, y0, x1, y1, m = r
        allm[y0:y1, x0:x1] |= m
        pc = np.array(p.center)
        rho = math.sqrt(((pc[0] - cen[0]) / half[0]) ** 2 + ((pc[1] - cen[1]) / half[1]) ** 2)
        if rho < rho_max:
            x0, y0, x1, y1, m2 = raster(p, 0.6)          # wide: the texels on the faces' edges too (white hairlines)
            tong[y0:y1, x0:x1] |= m2; nt += 1
        else:
            teeth[y0:y1, x0:x1] |= m
    tong &= ~teeth                       # a texel shared with a teeth face stays as it is
    sub = px[..., :3]
    dark = allm & (sub.min(-1) <= bright)
    if dark.sum() < 10:
        return {"tongue_faces": nt, "changed": 0}
    red = np.median(sub[dark], axis=0)
    sel = tong & (sub.min(-1) > bright * 0.8)
    sub[sel] = red
    im.pixels.foreach_set(px.ravel()); im.update()
    try:
        im.pack()
    except Exception:
        pass
    return {"tongue_faces": nt, "changed": int(sel.sum()), "colour": [round(float(x), 2) for x in red]}
