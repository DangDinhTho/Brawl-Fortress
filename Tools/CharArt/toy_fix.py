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


def collar_weights(r0=0.22, r1=0.8, k_max=1.0, back_plate=None, mid_lo=0.4, mid_w=0.35):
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
    # back_plate = fade depth (x height): a flat plate cut across the back (Pyro, cut_back) is a fan of long triangles;
    # with a collar's share on its rim it swings out of the back as one sheet. The collar's share fades to nothing
    # towards the plate's plane (the rearmost torso vertices between the shoulders).
    yp = None
    if back_plate:
        Hh = TA()["P"]("M")["height"]
        zj = float(N["bip_upperArm_L"][2]); xj = abs(float(N["bip_upperArm_L"][0]))
        tm = (np.abs(sk.co[:, 0]) < 0.8 * xj) & (sk.co[:, 2] < zj + 0.02 * Hh) & (sk.co[:, 2] > zj - 0.22 * Hh) & (sk.iid == sk.main)
        if tm.any():
            yp = float(sk.co[tm, 1].max()); fade = back_plate * Hh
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
            # ... and nothing on the neck ring (Scout: neck vertices at 0.37 of the shoulder's x took 85% collar and
            # were drawn out into a spike from the nape when the shoulder shrugged): none up to 0.4 of the joint's x
            # above the joint's height, full from 0.75; lower down the old rule (0 .. 0.25).
            # (Pyro: with the old rule below the joint - full from 0.25 of the joint's x - the middle of the back was
            # 33% collar: it caved in towards the arms and left the air tank hanging in the air. Same rule at every
            # height now; `mid_lo` / `mid_w` keep the old numbers available.)
            mid = min(max((p[0] * sgn / abs(J[0]) - mid_lo) / mid_w, 0.0), 1.0)
            bp = 1.0
            if yp is not None:
                u = min(max((yp - p[1]) / fade, 0.0), 1.0); bp = u * u * (3 - 2 * u)
            return k_max * (1 - t * t * (3 - 2 * t)) * mid * bp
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


def reweigh(cls, M0, joints=None, tube=False, drop_islands=None, torso_ids=None, knee_band=0.045, neck_band=None, skip=(), neck_colour=False, mirror_arm=None, shoulder_blend=0.30, elbow_band=None, shoulder_top=1.0, collar=True, back_plate=None):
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
        out["collar"] = collar_weights(back_plate=back_plate)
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


def face_shapes(insert, eye_box=None, brow_islands=(), close=1.0, chin=0.05, blink_squash=0.96, write=True, lip_over=0.018, eye_islands=(), blink_reach=1.6, jaw_rise=None, teeth_back=0.012, mouth_box=None, blink_main=False, blink=True, blink_only=(), blink_fixed_colour=None, blink_line="mid"):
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
    # insert None = a PAINTED mouth (Medic, ...): the teeth are white paint on the face itself. The whites of the face
    # are split by height at the widest empty band: eyes above, teeth below.
    front_face = head & (sk.iid == sk.main) & whiteish & (Y < hy)
    # the white patches painted on the face, as connected groups of white vertices: teeth = the widest low one, eyes =
    # the groups above it. (Splitting the whites by height alone put Medic's eyes and teeth in one box: the blink
    # squashed the whole face.)
    comps = []
    seen = set()
    for i0 in np.where(front_face)[0]:
        if i0 in seen:
            continue
        st_ = [int(i0)]; seen.add(int(i0)); grp = []
        while st_:
            a_ = st_.pop(); grp.append(a_)
            for b_, _d in sk.adj[a_]:
                if front_face[b_] and b_ not in seen:
                    seen.add(b_); st_.append(b_)
        if len(grp) >= 3:
            g_ = np.array(grp)
            comps.append((g_, float(X[g_].min()), float(X[g_].max()), float(Z[g_].min()), float(Z[g_].max())))
    painted_eyes = []
    if insert is None:
        ins = np.zeros(n, bool)
        painted = np.zeros(n, bool)
        if mouth_box is not None:
            painted = front_face & (X > mouth_box[0]) & (X < mouth_box[1]) & (Z > mouth_box[2]) & (Z < mouth_box[3])
        elif comps:
            zmid = float(np.median([0.5 * (c_[3] + c_[4]) for c_ in comps]))
            low = [c_ for c_ in comps if 0.5 * (c_[3] + c_[4]) <= zmid + 1e-6] or comps
            mc = max(low, key=lambda c_: c_[2] - c_[1])
            painted[mc[0]] = True
            for c_ in comps:                                  # more white at the mouth's height: the same teeth
                if c_ is not mc and c_[3] < mc[4] and c_[4] > mc[3]:
                    painted[c_[0]] = True
        mouth_top = float(Z[painted].max()) if painted.any() else float(Z[head].min())
        painted_eyes = [(c_[1], c_[2], c_[3], c_[4]) for c_ in comps if c_[3] > mouth_top + 0.01 * Hh]
    else:
        inserts = tuple(insert) if isinstance(insert, (tuple, list)) else (insert,)
        ins = np.isin(sk.iid, inserts)
        mouth_top = float(Z[ins].max())
        painted = None
    boxes = []
    for k in eye_islands:                       # eyes modelled as their own islands (Heavy's black ovals)
        e = sk.iid == k
        if e.any():
            boxes.append((float(X[e].min()), float(X[e].max()), float(Z[e].min()), float(Z[e].max())))
    if eye_box is not None:
        boxes += list(eye_box) if isinstance(eye_box[0], (tuple, list)) else [tuple(eye_box)]
    if not boxes:
        cand = painted_eyes if insert is None else [(c_[1], c_[2], c_[3], c_[4]) for c_ in comps if c_[3] > mouth_top + 0.02 * Hh]
        for sg in (1.0, -1.0):                    # one box per side of the nose
            e = [c_ for c_ in cand if 0.5 * (c_[0] + c_[1]) * sg > 0]
            if e:
                boxes.append((min(c_[0] for c_ in e), max(c_[1] for c_ in e), min(c_[2] for c_ in e), max(c_[3] for c_ in e)))
    if not blink:                                # eyes painted on spectacle lenses (Medic: a fan whose rim is the frame): no blink
        boxes = []
    d = np.zeros((n, 3))
    brow = np.isin(sk.iid, tuple(brow_islands)) if brow_islands else np.zeros(n, bool)
    for x0, x1, z0, z1 in boxes:
        xc, zc = (x0 + x1) / 2, (z0 + z1) / 2
        rx, rz = (x1 - x0) / 2 + 0.004 * Hh, (z1 - z0) / 2 + 0.004 * Hh
        rho = np.sqrt(((X - xc) / rx) ** 2 + ((Z - zc) / rz) ** 2)
        m = head & ~brow & ~ins & (Y < hy) & (rho < blink_reach)
        if blink_only:                           # only these islands close (Spy: eyeballs in a mask's opening; the mask's rim must not move)
            m &= np.isin(sk.iid, tuple(blink_only))
        if blink_main:                           # glasses / goggles before the eye stay where they are (Medic)
            m &= sk.iid == sk.main
        if blink_fixed_colour == "mask":         # Spy: the knitted mask round the eye opening must not move (its rim was
            # pulled up into a ragged edge across the bridge of the nose). Mask = saturated dark red in the texture.
            m &= ~((col[:, 0] > 0.15) & (col[:, 1] < 0.5 * col[:, 0]) & (col[:, 2] < 0.6 * col[:, 0]) & (col.max(1) < 0.55))
        if blink_line == "bottom":               # the upper lid comes down to the eye's lower edge; nothing below it moves
            # (Spy: the mask's rim sits just under the painted eyes; squashing onto the middle line pulled the rim up into
            # a ragged edge, and holding the rim still stretched the skin between into streaks)
            zt = z0 + 0.12 * (z1 - z0)
            m &= Z > zt
            d[m, 2] = ((zt - Z) * blink_squash * (1 - _ss((rho - 1.0) / (blink_reach - 1.0))))[m]
            continue
        d[m, 2] = ((zc - Z) * blink_squash * (1 - _ss((rho - 1.0) / (blink_reach - 1.0))))[m]
    if boxes and brow.any():
        d[brow, 2] = -0.008 * Hh
    info["eye_boxes"] = [[round(v, 1) for v in b] for b in boxes]; info["blink_verts"] = int((np.abs(d[:, 2]) > 1e-4).sum())
    shapes["Blink"] = d
    # ---- MouthClose
    wt = (ins & whiteish) if painted is None else painted
    if wt.sum() < 4:
        shapes["MouthClose"] = np.zeros((n, 3)); info["mouth"] = "no white found"
        out = {}
        for name, dd in shapes.items():
            idx = np.where(np.abs(dd).max(1) > 1e-5)[0]
            out[name] = {int(i): [round(float(v), 4) for v in dd[i]] for i in idx}
        bpy.app.driver_namespace["shapes"] = out
        if write:
            ta["write_json"](os.path.join(ta["EXPORT"], "ToyN%sRig.shapes.json" % ta["P"]("cls")),
                             {"verts": n, "shapes": {k: {str(i): v for i, v in s_.items()} for k, s_ in out.items()}})
        return info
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
    if painted is None:
        wi = float(X[ins].max() - X[ins].min())
        xl, xr = float(X[ins].min()) + 0.12 * wi, float(X[ins].max()) - 0.12 * wi    # (the white seen at the vertices is narrower than the teeth)
    else:
        xl, xr = float(X[wt].min()), float(X[wt].max())
    T = lambda x: np.interp(x, xs, top); B = lambda x: np.interp(x, xs, bot)
    line = lambda x: T(x) - 0.12 * (T(x) - B(x))
    wd = 0.02 * Hh
    lat = lambda x: _ss((x - (xl - wd)) / (wd * 0.7)) * _ss(((xr + wd) - x) / (wd * 0.7))
    front = Y < (float(Y[ins].max()) if painted is None else float(Y[wt].max())) + 0.03 * Hh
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
        if painted is not None:
            # painted teeth are part of the same skin: nothing can slide over them. The band of the teeth is SQUASHED
            # instead: full rise at the teeth's bottom edge, none at their top, so the mouth narrows without a fold.
            band = head & front & (X > xl - wide) & (X < xr + wide) & (Z >= B(X) - 0.004 * Hh) & (Z < T(X))
            wz = np.clip((T(X) - Z) / np.maximum(T(X) - B(X), 1e-6), 0, 1)
            d[band, 2] = (jaw_rise * Hh * lat_j * wz)[band]
            below_b = head & front & (X > xl - wide) & (X < xr + wide) & (Z < B(X) - 0.004 * Hh)
            d[below_b, 2] = (jaw_rise * Hh * g * lat_j)[below_b]
        # ... and the teeth step back a little behind the lips while the jaw is up: the flattened teeth sheet lies
        # almost flush with the lower lip, and the risen lip (it curves back at the corners) let the sheet's lower
        # corners poke through - the specks were still there after the soft edges alone
        if painted is None:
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


def team_textures(cls, tex_name, cloth_value=0.28, sat=0.5, hue=(0.93, 0.04), keep_bones=("bip_head",), keep_rigid=False, keep_above=None,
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
    if keep_above is not None:                   # (Engineer: the shirt's collar hangs on the head bone; the head is kept from this height up only)
        vkeep &= (sk.co[:, 2] > keep_above) | (sk.rigid & keep_rigid)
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


# ---------------------------------------------------------------------------------------------------------- clips
def _quat(m):
    t = m[0, 0] + m[1, 1] + m[2, 2]
    if t > 0:
        r = math.sqrt(1 + t) * 2; return np.array([0.25 * r, (m[2, 1] - m[1, 2]) / r, (m[0, 2] - m[2, 0]) / r, (m[1, 0] - m[0, 1]) / r])
    i = int(np.argmax([m[0, 0], m[1, 1], m[2, 2]])); j, k = (i + 1) % 3, (i + 2) % 3
    r = math.sqrt(max(1 + m[i, i] - m[j, j] - m[k, k], 1e-12)) * 2
    q = np.zeros(4); q[0] = (m[k, j] - m[j, k]) / r; q[1 + i] = 0.25 * r; q[1 + j] = (m[j, i] + m[i, j]) / r; q[1 + k] = (m[k, i] + m[i, k]) / r
    return q


def _qmat(q):
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def damp_additive(cls, takes):
    """takes: {clip name: k}. An ADDITIVE clip (fire, reload, land) plays as its difference from its own first frame;
    this scales that difference by k, bone by bone in the parent's space (rotation by slerp, offset linearly), and
    rewrites the clip in ToyN<Class>Rig.clips.bin. On a toy the same recoil angles swing a gun twice the size on
    arms two thirds the length: Tho, Heavy, "anim bắn súng bị giật mạnh quá, giảm giật một chút". The clip as baked is
    kept in <rig>.clips.additive0.npz the first time, so k always applies to the original."""
    ta = TA()
    BASE = os.path.join(ta["EXPORT"], "ToyN%sRig" % cls)
    with open(BASE + ".clips.json") as f:
        idx = json.load(f)
    nb = len(idx["bones"])
    with open(BASE + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4").copy()
    keep = BASE + ".clips.additive0.npz"
    orig = dict(np.load(keep)) if os.path.exists(keep) else {}
    rig = bpy.data.objects["ToyRig"]
    bi = {b: i for i, b in enumerate(idx["bones"])}
    par = []
    for b in idx["bones"]:
        pb = rig.data.bones[b].parent
        while pb is not None and pb.name not in bi:
            pb = pb.parent
        par.append(bi[pb.name] if pb is not None else -1)
    order = sorted(range(nb), key=lambda i: len(rig.data.bones[idx["bones"][i]].parent_recursive))
    out = {}
    for c in idx["clips"]:
        if c["name"] not in takes:
            continue
        k = float(takes[c["name"]])
        sl = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
        if c["name"] not in orig:
            orig[c["name"]] = raw[sl].copy()
        fr = orig[c["name"]].reshape(c["frames"], nb, 3, 4).astype(float)
        W = np.zeros((c["frames"], nb, 4, 4)); W[:, :, :3, :] = fr; W[:, :, 3, 3] = 1
        L = np.zeros_like(W)
        for i in range(nb):
            L[:, i] = W[:, i] if par[i] < 0 else np.einsum("fij,fjk->fik", np.linalg.inv(W[:, par[i]]), W[:, i])
        L2 = L.copy(); amp = 0.0
        for i in range(nb):
            s0 = np.linalg.norm(L[0, i, :3, :3], axis=0)
            q0 = _quat(L[0, i, :3, :3] / s0)
            for f in range(c["frames"]):
                sf = np.linalg.norm(L[f, i, :3, :3], axis=0)
                qf = _quat(L[f, i, :3, :3] / sf)
                if q0 @ qf < 0:
                    qf = -qf
                d = float(np.clip(q0 @ qf, -1, 1)); th = math.acos(d)
                amp = max(amp, math.degrees(2 * th))
                if th < 1e-6:
                    q = q0
                else:
                    q = (math.sin((1 - k) * th) * q0 + math.sin(k * th) * qf) / math.sin(th)
                L2[f, i, :3, :3] = _qmat(q) * (s0 + (sf - s0) * k)
                L2[f, i, :3, 3] = L[0, i, :3, 3] + (L[f, i, :3, 3] - L[0, i, :3, 3]) * k
        W2 = np.zeros_like(W)
        for i in order:
            W2[:, i] = L2[:, i] if par[i] < 0 else np.einsum("fij,fjk->fik", W2[:, par[i]], L2[:, i])
        raw[sl] = W2[:, :, :3, :].astype("<f4").ravel()
        out[c["name"]] = {"k": k, "max_local_turn_deg_before": round(amp, 1), "frames": c["frames"]}
    np.savez(keep, **orig)
    tmp = BASE + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(12):
        try:
            os.replace(tmp, BASE + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    idx["damped"] = {**idx.get("damped", {}), **{n: float(v) for n, v in takes.items()}}
    ta["write_json"](BASE + ".clips.json", idx)
    return out


def attach_left_hand(cls, take, ref_take, ref_frame=0, source_suffix=None, side="L"):
    """Rewrites one baked clip so that the left hand RIDES THE GUN: on every frame the hand (with its fingers) sits
    where it sits on the gun on frame ref_frame of ref_take (a clip where it holds the grip properly, e.g. the menu
    idle), and upper arm / forearm are solved again by two-bone IK from the frame's own shoulder, elbow towards
    where the clip had it. Nothing else of the clip changes, so it is exactly as smooth as the gun's own motion.
    For a clip where the old hand re-grips while holding (Heavy selectionMenu_Anim01): baked one-handed the free
    hand goes through the bigger gun; baked two-handed the gun is pulled about and jumps (23 units in one frame).
    source_suffix: read the take from <rig>.clips.bin<suffix> (an earlier bake) instead of the current file."""
    ta = TA()
    BASE = os.path.join(ta["EXPORT"], "ToyN%sRig" % cls)
    with open(BASE + ".clips.json") as f:
        idx = json.load(f)
    nb = len(idx["bones"]); bi = {b: i for i, b in enumerate(idx["bones"])}
    with open(BASE + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4").copy()

    def frames_of(name, arr, index):
        c = next(x for x in index["clips"] if x["name"] == name)
        return c, arr[c["offset"]:c["offset"] + c["frames"] * nb * 12].reshape(c["frames"], nb, 3, 4).astype(float)
    if source_suffix:
        with open(BASE + ".clips.json" + source_suffix) as f:
            idx_s = json.load(f)
        with open(BASE + ".clips.bin" + source_suffix, "rb") as f:
            raw_s = np.frombuffer(f.read(), dtype="<f4")
        _, fr = frames_of(take, raw_s, idx_s)
    else:
        _, fr = frames_of(take, raw, idx)
    c, _cur = frames_of(take, raw, idx)
    _, ref = frames_of(ref_take, raw, idx)

    def M4(a):
        m = np.eye(4); m[:3, :] = a; return m
    rig = bpy.data.objects["ToyRig"]
    ua, la, hd = "bip_upperArm_" + side, "bip_lowerArm_" + side, "bip_hand_" + side
    kids = [n for n in _subtree(rig, hd) if n in bi and n != hd]
    grip = np.linalg.inv(M4(ref[ref_frame, bi["weapon_bone"]])) @ M4(ref[ref_frame, bi[hd]])     # hand in the gun's frame
    a_len = float(np.linalg.norm(ref[ref_frame, bi[la], :, 3] - ref[ref_frame, bi[ua], :, 3]))
    b_len = float(np.linalg.norm(ref[ref_frame, bi[hd], :, 3] - ref[ref_frame, bi[la], :, 3]))
    from_to = ta["from_to"]
    out = fr.copy(); miss = 0.0; moved = 0.0
    for f in range(len(fr)):
        Wh_old = M4(fr[f, bi[hd]])
        Wh = M4(fr[f, bi["weapon_bone"]]) @ grip
        S_ = fr[f, bi[ua], :, 3]; E_old = fr[f, bi[la], :, 3]; H_old = fr[f, bi[hd], :, 3]
        T_ = Wh[:3, 3]
        pole = (E_old - S_) + (E_old - H_old)
        k, t = _ik2(S_, T_, a_len, b_len, pole)
        miss = max(miss, float(np.linalg.norm(t - T_))); moved = max(moved, float(np.linalg.norm(T_ - H_old)))
        Ru = from_to(E_old - S_, k - S_) @ fr[f, bi[ua], :, :3]
        Rl = from_to(H_old - E_old, t - k) @ fr[f, bi[la], :, :3]
        out[f, bi[ua], :, :3] = Ru
        out[f, bi[la], :, :3] = Rl; out[f, bi[la], :, 3] = k
        Wh[:3, 3] = t
        dl = Wh @ np.linalg.inv(Wh_old)
        out[f, bi[hd]] = Wh[:3, :]
        for n in kids:
            out[f, bi[n]] = (dl @ M4(fr[f, bi[n]]))[:3, :]
    acc = lambda a_, b_: round(float(np.linalg.norm(np.diff(a_[:, bi[b_], :, 3], 2, axis=0), axis=1).max()), 2)
    raw[c["offset"]:c["offset"] + c["frames"] * nb * 12] = out.astype("<f4").ravel()
    tmp = BASE + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(12):
        try:
            os.replace(tmp, BASE + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    return {"frames": len(fr), "hand_moved_max": round(moved, 1), "reach_miss_max": round(miss, 2),
            "acc_hand_before": acc(fr, hd), "acc_hand_after": acc(out, hd), "acc_gun": acc(fr, "weapon_bone"), "acc_elbow_after": acc(out, la)}


# ------------------------------------------------------------------------------------------- one character, staged
def pose_clip(cls, take, frame=None, suffix=""):
    """ToyRig posed from a baked clip (middle frame by default). Take names are matched without case."""
    ta = TA()
    BASE = os.path.join(ta["EXPORT"], "ToyN%sRig" % cls)
    with open(BASE + ".clips.json") as f:
        idx = json.load(f)
    nb = len(idx["bones"])
    c = next((x for x in idx["clips"] if x["name"].lower() == take.lower()), None)
    if c is None:
        return None, None
    fr = c["frames"] // 2 if frame is None else min(frame, c["frames"] - 1)
    with open(BASE + ".clips.bin" + suffix, "rb") as f:      # suffix: an earlier version of the clips (".shoulder0", ".night")
        f.seek((c["offset"] + fr * nb * 12) * 4)
        raw = np.frombuffer(f.read(nb * 12 * 4), dtype="<f4").reshape(nb, 3, 4).astype(float)
    W = np.eye(4)
    for o in bpy.data.objects:
        if o.type == "ARMATURE" and o.get("clip_file") and any(a.name.startswith(o.name + "|") and a.name.split("|")[-1].lower() == take.lower() for a in bpy.data.actions):
            W = np.array(o.matrix_world); break
    Mw = {}
    for i, b in enumerate(idx["bones"]):
        m = np.eye(4); m[:3, :] = raw[i]; Mw[b] = W @ m
    ta["pose_world"](bpy.data.objects["ToyRig"], Mw)
    return c["frames"], Mw


def _tile(paths, out, cols):
    """Tiles PNG files (same size) into one, with Blender's image API (no PIL inside Blender)."""
    ims = [bpy.data.images.load(p) for p in paths]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    sheet = np.ones((rows * h, cols * w, 4), np.float32)
    for i, im in enumerate(ims):
        a = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
        r = rows - 1 - i // cols; c = i % cols
        sheet[r * h:(r + 1) * h, c * w:(c + 1) * w] = a
        bpy.data.images.remove(im)
    o = bpy.data.images.new("tile", cols * w, rows * h); o.pixels.foreach_set(sheet.ravel())
    o.filepath_raw = out; o.file_format = "PNG"
    try:
        o.save()
    except RuntimeError:                              # the old picture is open in a viewer (Windows locks it): a new name
        import time
        out = out[:-4] + "_%d.png" % int(time.time() % 100000)
        o.filepath_raw = out; o.save()
    bpy.data.images.remove(o)
    for p in paths:
        try:
            os.remove(p)
        except OSError:
            pass
    return out


def prep(cls):
    """After opening blend/ToyN<Class>.blend: backups, modules' state, the measure M0, an overview of the islands and
    one picture (rest front / back, face)."""
    import shutil
    ta = TA(); ns = bpy.app.driver_namespace
    CH = ta["CHAR"]
    b = os.path.join(CH, "blend", "ToyN%s.blend" % cls); bk = os.path.join(CH, "blend", "ToyN%s_night.blend" % cls)
    if not os.path.exists(bk):
        shutil.copy2(b, bk)
    B = os.path.join(ta["EXPORT"], "ToyN%sRig" % cls)
    for ext in (".clips.bin", ".clips.json", ".bake_stats.json"):
        if not os.path.exists(B + ext + ".night"):
            shutil.copy2(B + ext, B + ext + ".night")
    for k in ("rest", "shapes", "cut_rims", "skin", "M0", "bake_state"):
        ns.pop(k, None)
    mj = B + ".M.json"
    if os.path.exists(mj):
        with open(mj) as f:
            M0 = json.load(f)
    else:
        M0 = ta["P"]("M"); ta["write_json"](mj, M0)
    ns["M0"] = M0
    rest = ta["build_rest"](bpy.data.objects["ToyArm"], M0); ns["rest"] = rest
    ta["rest_pose"]()
    ob = bpy.data.objects["RBody"]; pa = bpy.data.objects["PA"]
    sk = Skin(ob)
    ipa = np.zeros(len(pa.data.vertices), np.int32); pa.data.attributes["island"].data.foreach_get("value", ipa)
    dropped = sorted(set(np.unique(ipa).tolist()) - set(np.unique(sk.iid).tolist()))
    ns["dropped"] = dropped
    bm = bmesh.new(); bm.from_mesh(ob.data); lay = bm.verts.layers.int["island"]
    op = {}
    for e in bm.edges:
        if len(e.link_faces) == 1:
            op[e.verts[0][lay]] = op.get(e.verts[0][lay], 0) + 1
    bm.free()
    N = {k: np.array(rest[k].translation) for k in ("bip_head", "bip_neck")}
    Hh = M0["height"]
    head_isl = []; other = []
    sizes = np.bincount(sk.iid)
    for k in np.argsort(-sizes):
        if sizes[k] == 0 or k == sk.main:
            continue
        m = sk.iid == k
        cen = sk.co[m].mean(0)
        row = (int(k), int(sizes[k]), [round(float(x), 1) for x in sk.co[m].min(0)], [round(float(x), 1) for x in sk.co[m].max(0)],
               [round(float(x), 2) for x in np.median(sk.col[m], axis=0)], op.get(int(k), 0))
        if cen[2] > N["bip_neck"][2] - 0.08 * Hh and cen[1] < N["bip_head"][1] + 0.02 * Hh:
            head_isl.append(row)
        elif op.get(int(k), 0) > 40 or sizes[k] > 400:
            other.append(row)
    hz = float(N["bip_head"][2])
    t = (0, 0, Hh * 0.5)
    p1 = ta["shot_sheet"]("_pp1", [(t, 0, 5, Hh * 1.1), (t, 180, 5, Hh * 1.1)], ["RBody"], res=360, cols=2)
    p2 = ta["shot_sheet"]("_pp2", [((0, -10, hz + 0.03 * Hh), 0, 0, 0.3 * Hh), ((0, -10, hz - 0.02 * Hh), 0, 12, 0.16 * Hh)], ["RBody"], res=360, cols=2)
    img = _tile([p1, p2], os.path.join(ta["SHOTS"], "%s_prep.png" % cls.lower()), 2)
    with open(B + ".build.json") as f:
        build = json.load(f)
    with open(B + ".clips.json") as f:
        names = [c["name"] for c in json.load(f)["clips"]]
    return {"M": {k: round(M0[k], 2) for k in ("K", "height", "f", "spine", "neck_h")}, "head": [round(float(x), 1) for x in N["bip_head"]], "neck": [round(float(x), 1) for x in N["bip_neck"]],
            "main_open": op.get(sk.main, 0), "dropped_in_rig": dropped, "front_head_islands": head_isl[:14], "big_or_open_islands": other[:8], "n_islands": int((sizes > 0).sum()),
            "build": build, "extra_parts": ta["P"]("extra_parts"), "menu_stand": [n for n in names if n.lower().startswith(("stand_", "selectionmenu"))], "image": img}


def stage_weights(cls, repair_kw=None, do_repair=True, clean=None, poses=("selectionmenu_idle", "stand_primary", "a_runn_primary"), **kw):
    """repair + fix_stretched_uv (+ clean_mouth) + reweigh, and ONE picture: weight map front / back, then each pose
    from the front and from behind."""
    ta = TA(); ns = bpy.app.driver_namespace
    M0 = ns["M0"]
    ta["rest_pose"]()
    out = {}
    if do_repair:
        r = repair(**(repair_kw or {})); out["repair"] = {k: r[k] for k in ("open_before", "open_after", "open_loops_left", "islands_flipped", "verts")}
        out["uv"] = fix_stretched_uv()["fixed"]
        if clean is not None:
            out["mouth"] = clean_mouth(clean)
    kw.setdefault("drop_islands", ns.get("dropped") or None)
    r = reweigh(cls, M0, **kw)
    out["joints"] = [(j["label"], j.get("rim"), j.get("rim_x"), j.get("contrast"), j.get("kept_old"), j.get("adopted")) for j in r["joints"]]
    out["collar"] = r.get("collar"); out["mirror"] = r.get("mirror"); out["neck_sunk"] = r.get("neck_sunk")
    out["torso_islands"] = [t for t in r["torso_islands"] if t[2] != "left"][:6]
    ob = bpy.data.objects["RBody"]; rig = bpy.data.objects["ToyRig"]; me = ob.data
    sk = Skin(ob)
    arm = sk.mass(_subtree(rig, "bip_upperArm_L")) + sk.mass(_subtree(rig, "bip_upperArm_R"))
    head = sk.mass(["bip_head"]); col = sk.mass(["bip_collar_L", "bip_collar_R"])
    leg = sk.mass(_subtree(rig, "bip_hip_L")) + sk.mass(_subtree(rig, "bip_hip_R"))
    a = me.color_attributes.get("dbg") or me.color_attributes.new("dbg", "FLOAT_COLOR", "POINT")
    c = np.ones((sk.n, 4)); c[:, 0] = 0.15 + 0.85 * arm; c[:, 1] = 0.15 + 0.85 * np.maximum(head, leg); c[:, 2] = 0.15 + 0.85 * col
    a.data.foreach_set("color", c.ravel()); me.color_attributes.active_color = a; me.update()
    Hh = M0["height"]; t = (0, 0, Hh * 0.62)
    paths = [ta["shot_sheet"]("_sw0", [(t, 0, 5, Hh * 0.95), (t, 180, 5, Hh * 0.95)], ["RBody"], res=340, cols=2, color="VERTEX")]
    show = ["RBody"] + [v["object"] for v in (ta["P"]("extra_parts", {}) or {}).values()]
    for i, take in enumerate(poses):
        n, Mw = pose_clip(cls, take, 8 if "run" in take else None)
        if n is None:
            continue
        p = Mw["bip_spine_2"][:3, 3]; tt = (float(p[0]), float(p[1]), float(p[2]) - 0.06 * Hh)
        paths.append(ta["shot_sheet"]("_sw%d" % (i + 1), [(tt, 0, 6, Hh * 0.95), (tt, 180, 10, Hh * 0.95)], show, res=340, cols=2))
    ta["rest_pose"]()
    try:
        out["image"] = _tile(paths, os.path.join(ta["SHOTS"], "%s_weights.png" % cls.lower()), 2)
    except RuntimeError as e:                          # the picture is open somewhere: the weights are done all the same
        out["image"] = "not written: %s" % e
    return out


def stage_finish(cls, tex_name, shapes_kw=None, tex_kw=None, pre=None):
    """face_shapes (+ a picture: rest / MouthClose / Blink), LOD, team textures, export (body elements as in the
    night run's build.json), blue picture front / back."""
    ta = TA(); ns = bpy.app.driver_namespace
    ta["rest_pose"]()
    out = {}
    B = os.path.join(ta["EXPORT"], "ToyN%sRig" % cls)
    with open(B + ".build.json") as f:
        build = json.load(f)
    paths = []
    if shapes_kw is not None:
        out["shapes"] = face_shapes(**shapes_kw)
        hz = float(ns["rest"]["bip_head"].translation.z); Hh = ns["M0"]["height"]
        V = [((0, -10, hz), 0, 0, 0.28 * Hh)]
        paths.append(shape_preview("_sf0", None, V, res=340, cols=1))
        paths.append(shape_preview("_sf1", "MouthClose", V, res=340, cols=1))
        paths.append(shape_preview("_sf2", "Blink", V, res=340, cols=1))
    else:
        sj = B + ".shapes.json"
        if os.path.exists(sj):
            os.remove(sj)
    if pre:
        out["pre"] = pre()
    out["lod"] = make_lod()["tris"]
    # decimation leaves faces whose UV corners lie in different texture islands (Scout's match mesh: a skin streak on
    # the shirt's back, a red dot on the dog tag)
    out["lod_uv"] = fix_stretched_uv(obj="RBodyLod")["fixed"]
    tx = team_textures(cls, tex_name, **(tex_kw or {})); out["tex"] = {k: tx[k] for k in ("blue_px", "faces", "junk_px", "skin_hue")}
    n, Mw = pose_clip(cls, "stand_primary" if cls != "Spy" else "stand_secondary")
    Hh = ns["M0"]["height"]
    if n is not None:
        p = Mw["bip_spine_1"][:3, 3]; t = (float(p[0]), float(p[1]), float(p[2]))
        show = ("RBody",)
        paths.append(tex_preview("_sf3", [(t, 0, 5, Hh * 1.1)], tex_name + "_blue", objs=show, res=340, cols=1))
        paths.append(tex_preview("_sf4", [(t, 180, 8, Hh * 1.1)], tex_name + "_blue", objs=show, res=340, cols=1))
    ta["rest_pose"]()
    e = ta["export"](cls, build.get("bodyElementParts") or None); out["export"] = e
    bpy.ops.wm.save_mainfile()
    if paths:
        out["image"] = _tile(paths, os.path.join(ta["SHOTS"], "%s_finish.png" % cls.lower()), len(paths))
    return out


def menu_grip(cls):
    """Which menu / stand clips were baked one-handed although the old left hand stays near the grip (spread 1.5-4,
    mean < 45): candidates for attach_left_hand."""
    ta = TA(); g = ta["rt"]()
    B = os.path.join(ta["EXPORT"], "ToyN%sRig" % cls)
    with open(B + ".bake_stats.json") as f:
        st = json.load(f)
    out = {}
    for o in bpy.data.objects:
        if o.type != "ARMATURE" or not o.get("clip_file"):
            continue
        for a in bpy.data.actions:
            nm = a.name.split("|")[-1]
            if a.name.startswith(o.name + "|") and nm.lower().startswith("selectionmenu") and nm not in out:
                mean, spread = ta["hand_on_gun"](o, a)
                out[nm] = {"mean": round(mean, 1), "spread": round(spread, 2), "two": st.get(nm, {}).get("two")}
    return out


def sync_shell(z=(0.12, 0.45), gap=0.02, write=True, obj="RBody"):
    """A thin sheet (Medic's coat skirt) is two layers a few millimetres apart; weights found layer by layer differ a
    little, and in a pose the dark inner layer comes through the outer one as black slivers. Every vertex in the
    height band `z` (x height) that has a vertex right behind it (within `gap` x height, facing the other way) that is
    the INNER one of the two (normal towards the body's axis) takes the outer one's weights, so both layers move as one."""
    from mathutils import kdtree
    ta = TA(); Hh = ta["P"]("M")["height"]
    ob = bpy.data.objects[obj]; sk = Skin(ob)
    co, nrm = sk.co, sk.nrm
    band = np.where((co[:, 2] > z[0] * Hh) & (co[:, 2] < z[1] * Hh) & ~sk.rigid)[0]
    kd = kdtree.KDTree(len(band))
    for k, i in enumerate(band):
        kd.insert(co[i], k)
    kd.balance()
    pair = {}
    for i in band:
        best = None
        for _c, k, dist in kd.find_range(co[i], gap * Hh):
            j = int(band[k])
            if j == i or float(nrm[i] @ nrm[j]) > -0.5 or float((co[j] - co[i]) @ nrm[i]) > 0:
                continue
            if best is None or dist < best[1]:
                best = (j, dist)
        if best:
            pair[int(i)] = best[0]
    W0 = [dict(w) for w in sk.W]
    diff = 0.0; n = 0
    cx, cy = float(co[band, 0].mean()), float(co[band, 1].mean())
    for i, j in pair.items():
        keys = set(W0[i]) | set(W0[j])
        dd = sum(abs(W0[i].get(k, 0) - W0[j].get(k, 0)) for k in keys) / 2
        diff = max(diff, dd); n += dd > 0.05
        out_i = float(nrm[i][0] * (co[i][0] - cx) + nrm[i][1] * (co[i][1] - cy))
        if out_i < 0:                               # i is the inner layer: it follows the outer one
            sk.W[i] = dict(W0[j])
    if write:
        sk.write()
    return {"pairs": len(pair), "differed": int(n), "max_diff": round(diff, 3)}


def tuck_under(z=(0.12, 0.47), want=0.035, depth=0.016, objs=("RBody",), smooth=2):
    """Legs / seat under a coat skirt (Medic): in a pose the trousers come through the coat as dark slivers, because
    the two surfaces are only a few millimetres apart. Every vertex in the height band that has another surface right
    in front of it along its normal (closer than `want` x height) is drawn back along its normal until the gap is
    `want`, by `depth` x height at most; the move is smoothed over the neighbours. Only positions change (vertex
    order kept: weights and face shapes stay valid)."""
    from mathutils.bvhtree import BVHTree
    ta = TA(); Hh = ta["P"]("M")["height"]
    out = {}
    for name in objs:
        ob = bpy.data.objects[name]; me = ob.data
        s = Hh if name != "PA" else float(max(v.co.z for v in me.vertices))
        bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
        bvh = BVHTree.FromBMesh(bm)
        mv = np.zeros(len(bm.verts))
        for v in bm.verts:
            if not (z[0] * s < v.co.z < z[1] * s):
                continue
            hit = bvh.ray_cast(v.co + v.normal * (0.002 * s), v.normal, want * s)
            if hit[0] is None:
                continue
            if hit[1].dot(v.normal) > 0:              # leaving a closed shape from inside: not a cover
                continue
            back = bvh.ray_cast(v.co - v.normal * (0.002 * s), -v.normal, 0.025 * s)
            if back[0] is not None:                  # a thin sheet itself (the coat's inner layer): leave it
                continue
            mv[v.index] = min(depth * s, want * s - hit[3])
        for _ in range(smooth):
            nv = mv.copy()
            for v in bm.verts:
                if mv[v.index] == 0:
                    nb = [mv[e.other_vert(v).index] for e in v.link_edges]
                    if nb and max(nb) > 0 and z[0] * s < v.co.z < z[1] * s:
                        nv[v.index] = 0.5 * float(np.mean(nb))
            mv = nv
        for v in bm.verts:
            if mv[v.index] > 0:
                v.co -= v.normal * float(mv[v.index])
        bm.to_mesh(me); bm.free(); me.update()
        out[name] = {"moved": int((mv > 0).sum()), "max": round(float(mv.max()), 2)}
    return out


def smooth_skirt(z=(0.12, 0.45), gap=0.02, iters=20, rings=2, write=True, obj="RBody"):
    """A coat skirt (Medic) hangs over both legs; the weights jump from the left thigh to the right one / the pelvis
    along one line down the back, and in any pose with the legs apart the sheet FOLDS over itself there (in Unity the
    fold is black: the outline hull shows through). The weights of the thin sheet (vertices with another layer right
    behind them, see sync_shell, + `rings` rings) are relaxed (`iters` x mean with the neighbours) inside the height
    band, then the inner layer takes the outer layer's weights. Returns the largest weight step along an edge before
    and after."""
    from mathutils import kdtree
    ta = TA(); Hh = ta["P"]("M")["height"]
    ob = bpy.data.objects[obj]; sk = Skin(ob)
    co, nrm = sk.co, sk.nrm
    inband = (co[:, 2] > z[0] * Hh) & (co[:, 2] < z[1] * Hh) & ~sk.rigid
    band = np.where(inband)[0]
    kd = kdtree.KDTree(len(band))
    for k, i in enumerate(band):
        kd.insert(co[i], k)
    kd.balance()
    shell = np.zeros(sk.n, bool)
    for i in band:
        for _c, k, dist in kd.find_range(co[i], gap * Hh):
            j = int(band[k])
            if j != i and float(nrm[i] @ nrm[j]) < -0.5 and float((co[j] - co[i]) @ nrm[i]) < 0:
                shell[i] = True; shell[j] = True; break
    for _ in range(rings):
        add = [b for i in np.where(shell)[0] for b, _d in sk.adj[i] if inband[b]]
        shell[add] = True
    idx = np.where(shell)[0]

    def step():
        m = 0.0
        for i in idx:
            for b, _d in sk.adj[i]:
                if shell[b]:
                    keys = set(sk.W[i]) | set(sk.W[b])
                    m = max(m, sum(abs(sk.W[i].get(k, 0) - sk.W[b].get(k, 0)) for k in keys) / 2)
        return round(m, 3)
    before = step()
    for _ in range(iters):
        new = {}
        for i in idx:
            acc = {}
            nb = sk.adj[i]
            for b, _d in nb:
                for k, v in sk.W[b].items():
                    acc[k] = acc.get(k, 0) + v / len(nb)
            keys = set(acc) | set(sk.W[i])
            w = {k: 0.5 * sk.W[i].get(k, 0) + 0.5 * acc.get(k, 0) for k in keys}
            tot = sum(w.values()) or 1.0
            new[i] = {k: v / tot for k, v in w.items() if v / tot > 1e-3}
        for i, w in new.items():
            sk.W[i] = w
    after = step()
    if write:
        sk.write()
    r = sync_shell(z=z, gap=gap, write=write, obj=obj) if write else None
    return {"shell_verts": int(shell.sum()), "step_before": before, "step_after": after, "sync": r}


def relax_plate(depth=0.03, iters=60, obj="RBody"):
    """Pyro's back is a flat plate (cut_back): a fan of long triangles whose vertices took the weights of whatever bone
    was nearest (spine_1), while the back round it follows spine_2/3 and the collars: in a pose the plate stays behind
    and stands off the back as a sheet. The plate's vertices (within `depth` x height of the rearmost plane, between
    the shoulders) take the mean weights of their neighbours, repeated until the plate hangs on its rim."""
    ta = TA(); Hh = ta["P"]("M")["height"]
    ob = bpy.data.objects[obj]; sk = Skin(ob)
    N = {k: np.array(v.translation) for k, v in bpy.app.driver_namespace["rest"].items()}
    zj = float(N["bip_upperArm_L"][2]); xj = abs(float(N["bip_upperArm_L"][0]))
    zone = (np.abs(sk.co[:, 0]) < 0.85 * xj) & (sk.co[:, 2] < zj + 0.03 * Hh) & (sk.co[:, 2] > zj - 0.25 * Hh)
    tm = zone & (sk.iid == sk.main)
    yp = float(sk.co[tm, 1].max())
    plate = zone & (sk.co[:, 1] > yp - depth * Hh) & ~sk.rigid
    idx = np.where(plate)[0]
    for _ in range(iters):
        new = {}
        for i in idx:
            nb = sk.adj[i]
            if not nb:
                continue
            acc = {}
            for b, _d in nb:
                for k, v in sk.W[b].items():
                    acc[k] = acc.get(k, 0) + v / len(nb)
            new[i] = {k: v for k, v in acc.items() if v > 1e-3}
        for i, w in new.items():
            sk.W[i] = w
    sk.write()
    md = ob.modifiers.get("Armature") or ob.modifiers.new("Armature", "ARMATURE"); md.object = bpy.data.objects["ToyRig"]
    return {"plate_verts": int(len(idx)), "y_plane": round(yp, 1)}


def stick_plate(depth=0.03, obj="RBody"):
    """Pyro's back plate (cut_back) is NOT joined to the body: its rim is an open edge lying on the back. Whatever
    weights it has of its own, the back bends away under it. Every connected piece of mesh that lies wholly in the
    back plane's slab takes, vertex by vertex, the weights of the nearest vertex OUTSIDE that piece (the back under /
    round it), so the plate moves exactly with the surface it lies on."""
    from mathutils import kdtree
    ta = TA(); Hh = ta["P"]("M")["height"]
    ob = bpy.data.objects[obj]; sk = Skin(ob)
    N = {k: np.array(v.translation) for k, v in bpy.app.driver_namespace["rest"].items()}
    zj = float(N["bip_upperArm_L"][2]); xj = abs(float(N["bip_upperArm_L"][0]))
    zone = (np.abs(sk.co[:, 0]) < 0.85 * xj) & (sk.co[:, 2] < zj + 0.03 * Hh) & (sk.co[:, 2] > zj - 0.25 * Hh)
    yp = float(sk.co[zone & (sk.iid == sk.main), 1].max())
    comp = -np.ones(sk.n, np.int32); nc = 0
    for i0 in range(sk.n):
        if comp[i0] >= 0:
            continue
        st = [i0]; comp[i0] = nc
        while st:
            a = st.pop()
            for b, _d in sk.adj[a]:
                if comp[b] < 0:
                    comp[b] = nc; st.append(b)
        nc += 1
    out = []
    for c in range(nc):
        idx = np.where(comp == c)[0]
        if len(idx) < 3 or len(idx) > 0.5 * sk.n:
            continue
        if not (zone[idx].all() and sk.co[idx, 1].min() > yp - depth * Hh):
            continue
        others = np.where((comp != c) & ~sk.rigid)[0]
        kd = kdtree.KDTree(len(others))
        for k, j in enumerate(others):
            kd.insert(sk.co[j], k)
        kd.balance()
        for i in idx:
            near = kd.find_n(sk.co[i], 3)
            acc = {}; tot = 0.0
            for _c, k, dist in near:
                w = 1.0 / (dist + 1e-3); tot += w
                for b, v in sk.W[int(others[k])].items():
                    acc[b] = acc.get(b, 0) + v * w
            sk.W[i] = {b: v / tot for b, v in acc.items()}
        out.append((int(c), int(len(idx))))
    sk.write()
    md = ob.modifiers.get("Armature") or ob.modifiers.new("Armature", "ARMATURE"); md.object = bpy.data.objects["ToyRig"]
    return {"pieces": out, "components": nc, "y_plane": round(yp, 1)}


def subdivide_long(max_len=0.03, passes=5, obj="PA", box=None):
    """Splits every edge longer than `max_len` x height (hole fills and Pyro's cut back plate are fans of triangles as
    long as the whole back: with no vertex inside, such a face cannot bend with the spine and stands off the body as a
    stiff sheet, and a fold opens along it). Run on PA BEFORE the weights (the vertex count changes). `box` =
    (x0, x1, y0, y1, z0, z1) in the object's units limits it. UVs are interpolated; new vertices take an end's island."""
    ob = bpy.data.objects[obj]; me = ob.data
    bm = bmesh.new(); bm.from_mesh(me)
    lay = bm.verts.layers.int.get("island")
    zs = [v.co.z for v in bm.verts]; ys = [v.co.y for v in bm.verts]
    Hh = max(max(zs) - min(zs), max(ys) - min(ys))
    n0 = len(bm.verts); total = 0
    for _ in range(passes):
        bm.edges.ensure_lookup_table()
        def inside(v):
            return box is None or (box[0] <= v.co.x <= box[1] and box[2] <= v.co.y <= box[3] and box[4] <= v.co.z <= box[5])
        long_e = [e for e in bm.edges if e.calc_length() > max_len * Hh and inside(e.verts[0]) and inside(e.verts[1])]
        if not long_e:
            break
        old = set(bm.verts)
        bmesh.ops.subdivide_edges(bm, edges=long_e, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        if lay is not None:
            for v in bm.verts:
                if v not in old:
                    ids = [e.other_vert(v)[lay] for e in v.link_edges if e.other_vert(v) in old]
                    if ids:
                        v[lay] = max(set(ids), key=ids.count)
        total += len(long_e)
    bm.normal_update()
    bm.to_mesh(me); bm.free(); me.update()
    return {"edges_split": total, "verts": [n0, len(me.vertices)], "height": round(Hh, 3)}


def fix_back_plate(objs=("PA",), slab=0.008, half_width=0.09, z=(0.40, 0.62)):
    """Pyro's cut back plate: a quarter of its faces were wound the wrong way (dark patches in Blender, HOLES in Unity,
    which culls back faces). Faces lying in the rearmost plane of the back (within `slab` x height of it, |x| <
    half_width x height, height band z) whose normal points into the body are flipped."""
    out = {}
    for name in objs:
        ob = bpy.data.objects[name]; me = ob.data
        bm = bmesh.new(); bm.from_mesh(me)
        zs = [v.co.z for v in bm.verts]; z0 = min(zs); Hh = max(zs) - z0
        xs = [v.co.x for v in bm.verts]; xc = 0.5 * (min(xs) + max(xs))
        cand = [f for f in bm.faces if abs(f.calc_center_median().x - xc) < half_width * Hh
                and z[0] * Hh < f.calc_center_median().z - z0 < z[1] * Hh]
        yp = max(f.calc_center_median().y for f in cand)
        plate = [f for f in cand if f.calc_center_median().y > yp - slab * Hh and abs(f.normal.y) > 0.7]
        bad = [f for f in plate if f.normal.y < 0]
        if bad:
            bmesh.ops.reverse_faces(bm, faces=bad)
        bm.normal_update(); bm.to_mesh(me); bm.free(); me.update()
        out[name] = {"plate": len(plate), "flipped": len(bad)}
    return out


def dome_plate(depth=0.028, soft=0.45, objs=("RBody",)):
    """Pyro's cut back is a stump: a flat plate standing `depth` x height proud of the back on upright side walls; lit
    flat, it reads as a square board on the back. The plate is turned into a low cushion: every vertex of the stump
    is drawn towards the stump's base plane, fully at the plate's outline, not at all in its middle (smooth over
    `soft` x the plate's half size). Positions only."""
    ta = TA(); Hh = ta["P"]("M")["height"]
    N = {k: np.array(v.translation) for k, v in bpy.app.driver_namespace["rest"].items()}
    zj = float(N["bip_upperArm_L"][2]); xj = abs(float(N["bip_upperArm_L"][0]))
    out = {}
    for name in objs:
        ob = bpy.data.objects[name]; me = ob.data
        co = np.array([v.co[:] for v in me.vertices])
        zone = (np.abs(co[:, 0]) < 0.9 * xj) & (co[:, 2] < zj + 0.04 * Hh) & (co[:, 2] > zj - 0.26 * Hh)
        yp = float(co[zone, 1].max()); yb = yp - depth * Hh
        top = zone & (co[:, 1] > yp - 0.004 * Hh)
        x0, x1 = float(co[top, 0].min()), float(co[top, 0].max()); z0, z1 = float(co[top, 2].min()), float(co[top, 2].max())
        m = zone & (co[:, 1] > yb)
        d = np.minimum(np.minimum(co[:, 0] - x0, x1 - co[:, 0]) / (0.5 * (x1 - x0)), np.minimum(co[:, 2] - z0, z1 - co[:, 2]) / (0.5 * (z1 - z0)))
        t = _ss(np.clip(d, 0, None) / soft)
        ynew = yb + (co[:, 1] - yb) * t
        for i in np.where(m)[0]:
            me.vertices[i].co.y = float(ynew[i])
        me.update()
        out[name] = {"moved": int(m.sum()), "plate": [round(x0, 1), round(x1, 1), round(z0, 1), round(z1, 1)], "yp": round(yp, 1)}
    return out


def islands_to_bone(ids, bone="bip_head", obj="RBody"):
    """Whole islands rigidly on one bone (Scout's headset and microphone boom: the boom's tip lies below the head
    bone's reach and stayed behind when the head turned, drawn out into a spike)."""
    ob = bpy.data.objects[obj]; sk = Skin(ob)
    m = np.isin(sk.iid, tuple(ids)); before = {}
    for i in np.where(m)[0]:
        b = max(sk.W[i].items(), key=lambda kv: kv[1])[0]; before[b] = before.get(b, 0) + 1
        sk.W[i] = {bone: 1.0}
    sk.write()
    md = ob.modifiers.get("Armature") or ob.modifiers.new("Armature", "ARMATURE"); md.object = bpy.data.objects["ToyRig"]
    return {"verts": int(m.sum()), "were": before}


def soften_seams(bone="bip_head", rings=3, iters=8, min_step=0.6, obj="RBody", skip_islands=()):
    """Where the mesh of two parts is FUSED (Scout: the back of the big head touches the bag strap and the shoulder),
    a vertex wholly on `bone` sits a fraction of a millimetre from one wholly on the spine / an arm: the edge between
    them is drawn out 20-40 units in a pose - a spike or a tear. The vertices within `rings` rings of every such edge
    (weight step > min_step, not rigid islands) are relaxed `iters` times, so the step is spread over a few rings."""
    ob = bpy.data.objects[obj]; sk = Skin(ob)
    seed = set()
    for i in range(sk.n):
        if sk.rigid[i] or int(sk.iid[i]) in skip_islands:
            continue
        wi = sk.W[i].get(bone, 0.0)
        for b, _d in sk.adj[i]:
            if not sk.rigid[b] and abs(wi - sk.W[b].get(bone, 0.0)) > min_step:
                seed.add(i); seed.add(b)
    zone = set(seed); front = set(seed)
    for _ in range(rings):
        nxt = set()
        for i in front:
            for b, _d in sk.adj[i]:
                if b not in zone and not sk.rigid[b] and int(sk.iid[b]) not in skip_islands:
                    nxt.add(b)
        zone |= nxt; front = nxt
    idx = sorted(zone)
    for _ in range(iters):
        new = {}
        for i in idx:
            nb = sk.adj[i]; acc = {}
            for b, _d in nb:
                for k, v in sk.W[b].items():
                    acc[k] = acc.get(k, 0) + v / len(nb)
            keys = set(acc) | set(sk.W[i])
            w = {k: 0.5 * sk.W[i].get(k, 0) + 0.5 * acc.get(k, 0) for k in keys}
            new[i] = {k: v for k, v in w.items() if v > 1e-3}
        for i, w in new.items():
            sk.W[i] = w
    sk.write()
    md = ob.modifiers.get("Armature") or ob.modifiers.new("Armature", "ARMATURE"); md.object = bpy.data.objects["ToyRig"]
    return {"seam_verts": len(seed), "relaxed": len(idx)}


def clamp_arm(inner=0.55, width=0.3, obj="RBody"):
    """An arm's bones may not hold anything near the body's middle. (Scout: the bag strap runs from the left shoulder
    across the back; the shoulder cut took the strap for a part of the arm, and a strap vertex at x = 4 on the spine
    was 100% upper arm: it flew off with the arm and tore the strap.) The arm chain's share of a vertex fades to
    nothing between (inner + width) and inner x the shoulder joint's x; what is taken goes to spine_2 / spine_3 by
    height."""
    ob = bpy.data.objects[obj]; sk = Skin(ob); rig = bpy.data.objects["ToyRig"]
    N = {k: np.array(v.translation) for k, v in bpy.app.driver_namespace["rest"].items()}
    out = {}
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        J = N["bip_upperArm_" + side]; chain = set(_subtree(rig, "bip_upperArm_" + side))
        n = 0
        for i in range(sk.n):
            w = sk.W[i]; a = sum(v for k, v in w.items() if k in chain)
            if a < 1e-3:
                continue
            t = (sk.co[i][0] * sgn / abs(J[0]) - inner) / width
            f = float(_ss(t))
            if f > 0.999:
                continue
            give = a * (1 - f)
            for k in list(w):
                if k in chain:
                    w[k] *= f
            tgt = "bip_spine_3" if sk.co[i][2] > J[2] else "bip_spine_2"
            w[tgt] = w.get(tgt, 0.0) + give; n += 1
        out[side] = n
    sk.write()
    md = ob.modifiers.get("Armature") or ob.modifiers.new("Armature", "ARMATURE"); md.object = rig
    return out


def whiten_dark_faces(insert, objs=("PA",), white=0.6, shrink=0.06):
    """After whiten_teeth the Scout still had black bars between the teeth in Unity: front faces of the insert whose
    own texels are dark (painted gaps between the teeth), inside the white block. Every front face of the insert whose
    centre texel is not white and whose centre lies inside the box of the white vertices (shrunk by `shrink` at the
    sides, so the mouth's dark corners stay) takes the texel of the nearest white vertex. UVs only."""
    out = {}
    for name in objs:
        ob = bpy.data.objects[name]; me = ob.data
        img = bpy.data.images.get(bpy.context.scene.get("tex_node_image", "Image_0"))   # the base colour (not the last image node: that is the normal map)
        W, H = img.size; px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)
        bm = bmesh.new(); bm.from_mesh(me); lay = bm.verts.layers.int["island"]; uvl = bm.loops.layers.uv.active
        def texel(uv):
            return px[min(H - 1, max(0, int(uv[1] % 1.0 * H))), min(W - 1, max(0, int(uv[0] % 1.0 * W))), :3]
        wv = []                                   # (co, uv) of white corners
        for f in bm.faces:
            if f.verts[0][lay] != insert:
                continue
            for l in f.loops:
                c = texel(l[uvl].uv)
                if c.min() > white and c.max() - c.min() < 0.25:
                    wv.append((np.array(l.vert.co[:]), l[uvl].uv.copy()))
        if not wv:
            bm.free(); out[name] = "no white"; continue
        P = np.array([w[0] for w in wv])
        x0, x1 = P[:, 0].min(), P[:, 0].max(); z0, z1 = P[:, 2].min(), P[:, 2].max()
        dx = shrink * (x1 - x0)
        n = 0
        for f in bm.faces:
            if f.verts[0][lay] != insert or f.normal.y > -0.15:
                continue
            c = f.calc_center_median()
            if not (x0 + dx < c.x < x1 - dx and z0 < c.z < z1):
                continue
            uvc = sum((l[uvl].uv for l in f.loops), Vector((0, 0))) / len(f.loops)
            t = texel(uvc)
            if t.min() > white and t.max() - t.min() < 0.25:
                continue
            k = int(np.argmin(((P - np.array(c[:])) ** 2).sum(1)))
            for l in f.loops:
                l[uvl].uv = wv[k][1]
            n += 1
        bm.to_mesh(me); bm.free(); me.update()
        out[name] = {"faces": n, "white_corners": len(wv)}
    return out


def drop_insert_back(insert, objs=("PA",), min_ny=0.3):
    """The teeth insert is a closed lump: after flatten_teeth its BACK faces lie on (or just behind) the white sheet.
    Nobody sees them, but the outline pass draws the back faces of the hull: theirs come out as black bars across the
    teeth in Unity (Scout). The insert's faces that look backwards (normal.y > min_ny) are deleted."""
    out = {}
    for name in objs:
        ob = bpy.data.objects[name]; me = ob.data
        bm = bmesh.new(); bm.from_mesh(me); lay = bm.verts.layers.int["island"]
        bm.normal_update()
        dead = [f for f in bm.faces if f.verts[0][lay] == insert and f.normal.y > min_ny]
        n = len(dead)
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
        bm.to_mesh(me); bm.free(); me.update()
        out[name] = {"faces": n, "verts": len(loose)}
    return out


def head_profile():
    """Front profile of the head at x = 0: [z, y, colour, head weight, island] every 2 units from 18 below the head
    bone. The skin of the chin must be 1.0 head (Engineer: the whole lower face hung on the spine)."""
    ob = bpy.data.objects["RBody"]; sk = Skin(ob); co, col = sk.co, sk.col; head = sk.mass(["bip_head"])
    hz = float(bpy.app.driver_namespace["rest"]["bip_head"].translation.z); rows = []
    for z in np.arange(hz - 18, hz + 8, 2):
        m = (np.abs(co[:, 0]) < 3) & (co[:, 2] >= z) & (co[:, 2] < z + 2) & (co[:, 1] < 0)
        if m.any():
            i = np.where(m)[0][np.argmin(co[m, 1])]
            rows.append([round(float(z), 1), round(float(co[i, 1]), 1), [round(float(v), 2) for v in col[i]], round(float(head[i]), 2), int(sk.iid[i])])
    return rows


def stretch_check(cls, takes=("stand_primary", "stand_melee", "a_runn_primary", "selectionmenu_idle"), top=4):
    """Edges drawn out more than 3x (+1.5) in a pose: spikes and tears (fused parts, a strap on the arm's bones...).
    {take: (count, [(length, rest position, weights a, weights b)])}."""
    ta = TA(); ob = bpy.data.objects["RBody"]; sk = Skin(ob); co = sk.co
    out = {}
    for take in takes:
        n, _M = pose_clip(cls, take)
        if n is None:
            continue
        dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); me = ev.to_mesh()
        P = np.array([v.co[:] for v in me.vertices]); ev.to_mesh_clear()
        bad = []
        for i in range(sk.n):
            for b, _d in sk.adj[i]:
                if b > i:
                    l0 = np.linalg.norm(co[i] - co[b]); l1 = np.linalg.norm(P[i] - P[b])
                    if l1 > 3 * l0 + 1.5:
                        bad.append((round(float(l1), 1), co[i].round(1).tolist(), {k: round(w, 2) for k, w in sk.W[i].items()}, {k: round(w, 2) for k, w in sk.W[b].items()}))
        out[take] = (len(bad), sorted(bad, key=lambda t: -t[0])[:top])
    ta["rest_pose"]()
    return out


def spatial_weights(R=0.035, iters=2, keep_chains=("bip_lowerArm_L", "bip_lowerArm_R", "bip_knee_L", "bip_knee_R"),
                    rigid_islands=True, obj="RBody", facing=-0.2):
    """Straps, harness, pads, grenades LIE ON the body but are weighed along their own surface: a shoulder strap takes
    the arm's bones a little further than the suit under it, and in any pose it is torn off the body into fins and
    rags (Pyro in the select screen, 'rất sơ sài'). Here the weights of everything on the trunk become a function of
    PLACE: each vertex takes the Gaussian mean (radius R x height) of the weights of all vertices round it that face
    the same way (normal dot > `facing`: the inside of a hanging arm does not mix with the flank), `iters` times. Two
    surfaces a few millimetres apart then move as one. Left alone: the head's vertices (bip_head > 0.5) and whatever
    hangs mostly on the forearm / hand / shin / foot chains. Then every separate island that is not the head's
    (grenades, buckles, pouch) takes ONE mix, the mean of its vertices: it stays rigid and sits on the body."""
    from mathutils import kdtree
    ta = TA(); Hh = ta["P"]("M")["height"]; rig = bpy.data.objects["ToyRig"]
    ob = bpy.data.objects[obj]; sk = Skin(ob)
    far = set()
    for c in keep_chains:
        far |= set(_subtree(rig, c))
    head = sk.mass(["bip_head"]) > 0.5
    farm = sk.mass(far) > 0.5
    reg = ~head & ~farm
    idx = np.where(reg)[0]
    kd = kdtree.KDTree(len(idx))
    for k, i in enumerate(idx):
        kd.insert(sk.co[i], k)
    kd.balance()
    rad = R * Hh; s2 = (0.5 * rad) ** 2
    nb = []
    for i in idx:
        lst = []
        for _c, k, d in kd.find_range(sk.co[i], rad):
            j = int(idx[k])
            if float(sk.nrm[i] @ sk.nrm[j]) > facing:
                lst.append((j, float(np.exp(-d * d / (2 * s2)))))
        nb.append(lst)
    moved = 0.0
    for _ in range(iters):
        new = []
        for i, lst in zip(idx, nb):
            acc = {}; tot = 0.0
            for j, g in lst:
                tot += g
                for b, v in sk.W[j].items():
                    acc[b] = acc.get(b, 0.0) + g * v
            w = {b: v / tot for b, v in acc.items() if v / tot > 2e-3} if tot > 0 else dict(sk.W[i])
            new.append(w)
        for i, w in zip(idx, new):
            keys = set(w) | set(sk.W[i])
            moved = max(moved, sum(abs(w.get(b, 0) - sk.W[i].get(b, 0)) for b in keys) / 2)
            sk.W[i] = w
    isl = {}
    if rigid_islands:
        for k in np.unique(sk.iid):
            if k == sk.main:
                continue
            ii = np.where((sk.iid == k) & reg)[0]
            if len(ii) < 3 or len(ii) < 0.9 * int((sk.iid == k).sum()):
                continue
            acc = {}
            for i in ii:
                for b, v in sk.W[i].items():
                    acc[b] = acc.get(b, 0.0) + v / len(ii)
            top = dict(sorted(acc.items(), key=lambda kv: -kv[1])[:4]); t = sum(top.values())
            mix = {b: v / t for b, v in top.items()}
            for i in np.where(sk.iid == k)[0]:
                sk.W[i] = dict(mix)
            isl[int(k)] = {b: round(v, 2) for b, v in mix.items()}
    sk.write()
    md = ob.modifiers.get("Armature") or ob.modifiers.new("Armature", "ARMATURE"); md.object = rig
    return {"verts": int(len(idx)), "largest_change": round(moved, 2), "islands": isl}


def flatten_stump(obj="PA", keep=0.10, margin=0.05, grow=0.012, z=(0.40, 0.64), half_width=0.11):
    """Pyro's back after cut_back is a STUMP: a flat plate 3-4 units proud of the back on ragged side walls, with an
    overhanging torn edge - a board on the back in every view. The true back is rebuilt from what surrounds it: a
    quadratic surface y = f(x, z) is fitted to the back-facing vertices in a ring round the plate, and every vertex
    inside the plate's outline that stands above that surface is brought down to it, keeping `keep` of its height
    (so what lay on the plate still lies on it). Object's own units; run on PA before the weights."""
    ob = bpy.data.objects[obj]; me = ob.data
    bm = bmesh.new(); bm.from_mesh(me); bm.normal_update()
    zs = [v.co.z for v in bm.verts]; zb = min(zs); Hh = max(zs) - zb
    xs = [v.co.x for v in bm.verts]; xc = 0.5 * (min(xs) + max(xs))
    cand = [f for f in bm.faces if abs(f.calc_center_median().x - xc) < half_width * Hh
            and z[0] * Hh < f.calc_center_median().z - zb < z[1] * Hh and f.normal.y > 0.9]
    yp = max(f.calc_center_median().y for f in cand)
    plate = [f for f in cand if f.calc_center_median().y > yp - 0.006 * Hh]
    pv = {v for f in plate for v in f.verts}
    x0 = min(v.co.x for v in pv); x1 = max(v.co.x for v in pv); z0 = min(v.co.z for v in pv); z1 = max(v.co.z for v in pv)
    g = grow * Hh; m = margin * Hh
    def inside(v, e):
        return x0 - e <= v.co.x <= x1 + e and z0 - e <= v.co.z <= z1 + e
    ring = [v for v in bm.verts if inside(v, m) and not inside(v, g) and v.normal.y > 0.3 and v.co.y > yp - 0.12 * Hh]
    A = np.array([[1, v.co.x, v.co.z, v.co.x ** 2, v.co.z ** 2, v.co.x * v.co.z] for v in ring])
    b = np.array([v.co.y for v in ring])
    coef, *_ = np.linalg.lstsq(A, b, rcond=None)
    res = float(np.sqrt(np.mean((A @ coef - b) ** 2)))
    n = 0; top = 0.0
    for v in bm.verts:
        if not inside(v, g):
            continue
        f = float(coef @ np.array([1, v.co.x, v.co.z, v.co.x ** 2, v.co.z ** 2, v.co.x * v.co.z]))
        e = v.co.y - f
        if e > 0:
            # fade the pull out over the outer `grow` so the outline joins the back without a step
            d = min(v.co.x - (x0 - g), (x1 + g) - v.co.x, v.co.z - (z0 - g), (z1 + g) - v.co.z) / g
            k = keep + (1 - keep) * (1 - min(max(d, 0.0), 1.0)) ** 2
            v.co.y = f + e * k; n += 1; top = max(top, e)
    bm.normal_update(); bm.to_mesh(me); bm.free(); me.update()
    return {"moved": n, "plate_verts": len(pv), "ring": len(ring), "fit_rms": round(res / Hh, 4), "highest": round(top / Hh, 4),
            "box": [round(x0 / Hh, 3), round(x1 / Hh, 3), round((z0 - zb) / Hh, 3), round((z1 - zb) / Hh, 3)]}


def recap_back(obj="PA", cut=0.022, grow=0.015, z=(0.40, 0.66), half_width=0.13, smooth=12, max_len=0.02):
    """Pyro's back, done properly (flatten_stump and dome_plate only crumpled the old faces): the stump left by
    cut_back - the flat plate, its ragged overhanging edge and the top of its side walls - is CUT OFF `cut` x height
    below the plate's plane, and the opening is closed with a new cap: filled, split to edges of `max_len` x height,
    relaxed (rim fixed) so it spans the walls' rim as a smooth, slightly curved sheet. The cap's UVs all point at
    the texel of one suit-coloured rim corner (a flat suit colour, as the old plate had). Run on PA before the
    weights. Object's own units."""
    ob = bpy.data.objects[obj]; me = ob.data
    bm = bmesh.new(); bm.from_mesh(me); bm.normal_update()
    lay = bm.verts.layers.int.get("island"); uvl = bm.loops.layers.uv.active
    zs = [v.co.z for v in bm.verts]; zb = min(zs); Hh = max(zs) - zb
    xs = [v.co.x for v in bm.verts]; xc = 0.5 * (min(xs) + max(xs))
    cand = [f for f in bm.faces if abs(f.calc_center_median().x - xc) < half_width * Hh
            and z[0] * Hh < f.calc_center_median().z - zb < z[1] * Hh and f.normal.y > 0.9]
    yp = max(f.calc_center_median().y for f in cand)
    pv = {v for f in cand if f.calc_center_median().y > yp - 0.006 * Hh for v in f.verts}
    g = grow * Hh
    x0 = min(v.co.x for v in pv) - g; x1 = max(v.co.x for v in pv) + g
    z0 = min(v.co.z for v in pv) - g; z1 = max(v.co.z for v in pv) + g
    ycut = yp - cut * Hh
    main = None
    if lay is not None:
        ids = [v[lay] for v in pv]; main = max(set(ids), key=ids.count)
    dead = [f for f in bm.faces if any(v.co.y > ycut and x0 <= v.co.x <= x1 and z0 <= v.co.z <= z1 and (main is None or v[lay] == main) for v in f.verts)]
    # the texel the cap takes: a rim corner's uv (of a face that stays)
    deadset = set(dead)
    rim_uv = None
    for f in dead:
        for e in f.edges:
            for f2 in e.link_faces:
                if f2 not in deadset and rim_uv is None and f2.normal.y > 0.2:
                    rim_uv = f2.loops[0][uvl].uv.copy()
    nd = len(dead)
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    rim = [e for e in bm.edges if len(e.link_faces) == 1 and all(x0 - g <= v.co.x <= x1 + g and z0 - g <= v.co.z <= z1 + g and v.co.y > ycut - 0.05 * Hh for v in e.verts)]
    before = set(bm.faces)
    r = bmesh.ops.holes_fill(bm, edges=rim, sides=0)
    cap = [f for f in bm.faces if f not in before]
    bmesh.ops.triangulate(bm, faces=[f for f in cap if len(f.verts) > 3])
    cap = [f for f in bm.faces if f not in before]
    rimv = {v for e in rim for v in e.verts if v.is_valid}
    for _ in range(6):
        capset = set(cap)
        long_e = [e for e in {e for f in cap for e in f.edges} if e.calc_length() > max_len * Hh and all(lf in capset for lf in e.link_faces)]
        if not long_e:
            break
        bmesh.ops.subdivide_edges(bm, edges=long_e, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if f not in before and len(f.verts) > 3])
        cap = [f for f in bm.faces if f not in before]
    inner = [v for v in {v for f in cap for v in f.verts} if v not in rimv]
    for _ in range(smooth):
        bmesh.ops.smooth_vert(bm, verts=inner, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for f in cap:
        if f.normal.y < 0:
            f.normal_flip()
        for l in f.loops:
            if rim_uv is not None:
                l[uvl].uv = rim_uv
    if lay is not None:
        for v in inner:
            v[lay] = main
    bm.normal_update(); bm.to_mesh(me); bm.free(); me.update()
    return {"cut_faces": nd, "rim_edges": len(rim), "cap_faces": len(cap), "cap_inner_verts": len(inner), "verts": len(me.vertices)}


def smooth_patch(box, obj="PA", iters=20, min_ny=0.2, dark=0.33):
    """Relaxes the suit's surface inside `box` = (x0, x1, z0, z1) as fractions of the height (x from the middle, z from
    the feet), back-facing vertices only (normal.y > min_ny), leaving dark vertices (belts, straps) alone. For the
    lumps left at the foot of Pyro's old back stump, above the belt."""
    ob = bpy.data.objects[obj]; me = ob.data
    col = vertex_colours(ob)
    bm = bmesh.new(); bm.from_mesh(me); bm.normal_update(); bm.verts.ensure_lookup_table()
    zs = [v.co.z for v in bm.verts]; zb = min(zs); Hh = max(zs) - zb
    xs = [v.co.x for v in bm.verts]; xc = 0.5 * (min(xs) + max(xs))
    vs = [v for v in bm.verts if box[0] * Hh <= v.co.x - xc <= box[1] * Hh and box[2] * Hh <= v.co.z - zb <= box[3] * Hh
          and v.normal.y > min_ny and col[v.index].max() > dark]
    for _ in range(iters):
        bmesh.ops.smooth_vert(bm, verts=vs, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    ids = {v.index for v in vs}
    bm.normal_update(); bm.to_mesh(me); bm.free(); me.update()
    # the corners keep Meshy's custom normals: the lumps stay in the SHADING although the surface is now smooth.
    # The patch's corners take the smooth vertex normal of the new surface.
    cur = [c.vector.copy() for c in me.corner_normals]
    vn = [v.normal.copy() for v in me.vertices]
    k = 0
    for l in me.loops:
        if l.vertex_index in ids:
            cur[l.index] = vn[l.vertex_index]; k += 1
    me.normals_split_custom_set([tuple(c) for c in cur])
    me.update()
    return {"verts": len(vs), "corners": k}


def flat_patch(box, src, obj="PA", min_ny=0.2, dark=0.33):
    """Texture, not shape: the pale blotches above Pyro's belt at the back are the old stump's baked highlights. Every
    back-facing, not-dark face inside `box` (x0, x1, z0, z1 as fractions of the height) takes the texel of the
    back-facing face nearest to `src` (x, z fractions) - the flat suit colour of the new back. UVs only."""
    ob = bpy.data.objects[obj]; me = ob.data
    col = vertex_colours(ob)
    bm = bmesh.new(); bm.from_mesh(me); bm.normal_update(); uvl = bm.loops.layers.uv.active
    zs = [v.co.z for v in bm.verts]; zb = min(zs); Hh = max(zs) - zb
    xs = [v.co.x for v in bm.verts]; xc = 0.5 * (min(xs) + max(xs))
    best = None
    for f in bm.faces:
        if f.normal.y < 0.8:
            continue
        c = f.calc_center_median()
        d = (c.x - xc - src[0] * Hh) ** 2 + (c.z - zb - src[1] * Hh) ** 2 - 1e-3 * c.y
        if best is None or d < best[0]:
            best = (d, f)
    uv = best[1].loops[0][uvl].uv.copy()
    n = 0
    for f in bm.faces:
        if f.normal.y < min_ny:
            continue
        c = f.calc_center_median()
        if not (box[0] * Hh <= c.x - xc <= box[1] * Hh and box[2] * Hh <= c.z - zb <= box[3] * Hh):
            continue
        if min(col[v.index].max() for v in f.verts) < dark:
            continue
        for l in f.loops:
            l[uvl].uv = uv
        n += 1
    bm.to_mesh(me); bm.free(); me.update()
    return {"faces": n, "uv": [round(uv.x, 4), round(uv.y, 4)]}


def shoulder_rise(cls, side="R"):
    """{clip: largest rise of the shoulder joint above its rest place, in the chest's (spine_3) frame, rig units}.
    A shrug the old body carried easily lifts a toy's shoulder into its big head (Pyro's menu pose: 12.7)."""
    ta = TA(); BASE = os.path.join(ta["EXPORT"], "ToyN%sRig" % cls)
    with open(BASE + ".clips.json") as f:
        idx = json.load(f)
    nb = len(idx["bones"]); bi = {b: i for i, b in enumerate(idx["bones"])}
    raw = np.fromfile(BASE + ".clips.bin", dtype="<f4")
    rest = bpy.app.driver_namespace["rest"]
    S0 = np.array(rest["bip_spine_3"]); U0 = np.array(rest["bip_upperArm_" + side])
    p0 = (np.linalg.inv(S0) @ U0)[:3, 3]
    out = {}
    for c in idx["clips"]:
        fr = raw[c["offset"]:c["offset"] + c["frames"] * nb * 12].reshape(c["frames"], nb, 3, 4).astype(float)
        S = fr[:, bi["bip_spine_3"]]; U = fr[:, bi["bip_upperArm_" + side], :, 3]
        loc = np.einsum("fji,fj->fi", S[:, :, :3], U - S[:, :, 3])          # shoulder in the chest's frame
        sc = float(np.linalg.norm(S[0, :, 0]))                               # the clip space's scale
        d = (S0[:3, :3] @ (loc / (sc * sc) - p0).T).T
        out[c["name"]] = round(float(d[:, 2].max()), 1)
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def lower_shoulder(cls, takes, side="R", other_hand=True):
    """takes: {clip name: k}. Keeps only k of the collar bone's turn away from its rest attitude on the chest (the
    shrug), frame by frame, so the shoulder joint comes down. The ARM IS NOT RE-SOLVED: the first version held the
    hand in place and solved the arm again, but the old arm hangs STRAIGHT in these clips, so a shoulder 10 units
    lower forced a sharp elbow (twisted upper arm, 'tay bị lỗi'). Instead the whole arm, the hand and the gun in it
    come down by the shoulder's own shift (a pure translation, 5% of the height at most), and when `other_hand` the
    other hand goes with the gun, its arm - which is bent, so well conditioned - solved again by two-bone IK from
    its own shoulder with the elbow towards where it was. Nothing is remembered between frames: as smooth as the
    clip. The clip's first version is kept in <rig>.clips.bin.shoulder0 (always read from there)."""
    import shutil
    from mathutils import Matrix
    ta = TA(); BASE = os.path.join(ta["EXPORT"], "ToyN%sRig" % cls)
    if not os.path.exists(BASE + ".clips.bin.shoulder0"):
        shutil.copy2(BASE + ".clips.bin", BASE + ".clips.bin.shoulder0")
    with open(BASE + ".clips.json") as f:
        idx = json.load(f)
    nb = len(idx["bones"]); bi = {b: i for i, b in enumerate(idx["bones"])}
    raw = np.fromfile(BASE + ".clips.bin", dtype="<f4").copy()
    src = np.fromfile(BASE + ".clips.bin.shoulder0", dtype="<f4")
    rig = bpy.data.objects["ToyRig"]; rest = bpy.app.driver_namespace["rest"]
    o_side = "L" if side == "R" else "R"
    col, ua = "bip_collar_" + side, "bip_upperArm_" + side
    ua2, la2, hd2 = "bip_upperArm_" + o_side, "bip_lowerArm_" + o_side, "bip_hand_" + o_side
    par = rig.data.bones[col].parent.name
    L0 = np.linalg.inv(np.array(rest[par])) @ np.array(rest[col])
    arm = [n for n in _subtree(rig, ua) if n in bi]
    col_tree = [n for n in _subtree(rig, col) if n in bi and n != col and n not in arm]
    gun = [n for n in (_subtree(rig, "weapon_bone") if "weapon_bone" in rig.data.bones else []) if n in bi and n not in arm]
    hand2 = [n for n in _subtree(rig, hd2) if n in bi]
    la2_tree = [n for n in _subtree(rig, la2) if n in bi and n != la2 and n not in hand2]
    ua2_tree = [n for n in _subtree(rig, ua2) if n in bi and n != ua2 and n != la2 and n not in hand2 and n not in la2_tree]
    gun = [n for n in gun if n not in hand2 and n not in la2_tree and n not in ua2_tree and n not in (ua2, la2)]
    from_to = ta["from_to"]

    def M4(a):
        m = np.eye(4); m[:3, :] = a; return m
    out = {}
    for c in idx["clips"]:
        k = next((v for n, v in takes.items() if n.lower() == c["name"].lower()), None)
        if k is None:
            continue
        sl = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
        fr = src[sl].reshape(c["frames"], nb, 3, 4).astype(float); o = fr.copy()
        drop = 0.0; miss = 0.0; turn = 0.0
        for f in range(len(fr)):
            C = M4(fr[f, bi[col]]); P = M4(fr[f, bi[par]])
            Nn = P @ L0
            sc = float(np.linalg.norm(C[:3, 0]))
            qn = Matrix((Nn[:3, :3] / np.linalg.norm(Nn[:3, 0])).tolist()).to_quaternion()
            qc = Matrix((C[:3, :3] / sc).tolist()).to_quaternion()
            C2 = C.copy(); C2[:3, :3] = np.array(qn.slerp(qc, k).to_matrix()) * sc
            dC = C2 @ np.linalg.inv(C)
            S_old = fr[f, bi[ua], :, 3]
            D = (dC @ np.append(S_old, 1.0))[:3] - S_old
            drop = max(drop, float(np.linalg.norm(D)))
            o[f, bi[col]] = C2[:3, :]
            for n in col_tree:
                o[f, bi[n]] = (dC @ M4(fr[f, bi[n]]))[:3, :]
            TR = np.eye(4); TR[:3, 3] = D                      # the arm + gun: down with the shoulder ...
            if other_hand and hd2 in bi:
                # ... and, where the other arm (already nearly straight) could no longer reach its grip, turned a
                # few degrees about the lowered shoulder towards the other shoulder, until that arm is no straighter
                # than the clip had it. (Without this the other hand came 5 units off the gun.)
                S2 = fr[f, bi[ua2], :, 3]; E2 = fr[f, bi[la2], :, 3]; H2 = fr[f, bi[hd2], :, 3]
                a_len = float(np.linalg.norm(E2 - S2)); b_len = float(np.linalg.norm(H2 - E2))
                lim = float(np.linalg.norm(H2 - S2))
                S_new = S_old + D; G = H2 + D
                if float(np.linalg.norm(G - S2)) > lim:
                    ax = np.cross(G - S_new, S2 - G); ax /= max(np.linalg.norm(ax), 1e-9)
                    lo, hi = 0.0, math.radians(25.0)
                    for _ in range(18):
                        mid_ = 0.5 * (lo + hi)
                        Rq = np.array(Matrix.Rotation(mid_, 3, ax.tolist()))
                        if float(np.linalg.norm(S_new + Rq @ (G - S_new) - S2)) > lim:
                            lo = mid_
                        else:
                            hi = mid_
                    Rq = np.array(Matrix.Rotation(hi, 3, ax.tolist()))
                    RT = np.eye(4); RT[:3, :3] = Rq; RT[:3, 3] = S_new - Rq @ S_new
                    TR = RT @ TR
                    turn = max(turn, math.degrees(hi))
            for n in arm + gun:
                o[f, bi[n]] = (TR @ M4(fr[f, bi[n]]))[:3, :]
            if other_hand and hd2 in bi:
                pole = (E2 - S2) + (E2 - H2)
                Hn = (TR @ np.append(H2, 1.0))[:3]
                kn, t = _ik2(S2, Hn, a_len, b_len, pole)
                miss = max(miss, float(np.linalg.norm(t - Hn)))
                Du = np.eye(4); Du[:3, :3] = from_to(E2 - S2, kn - S2); Du[:3, 3] = S2 - Du[:3, :3] @ S2
                Dl = np.eye(4); Dl[:3, :3] = from_to(H2 - E2, t - kn); Dl[:3, 3] = kn - Dl[:3, :3] @ E2
                o[f, bi[ua2]] = (Du @ M4(fr[f, bi[ua2]]))[:3, :]
                o[f, bi[la2]] = (Dl @ M4(fr[f, bi[la2]]))[:3, :]
                for n in ua2_tree:
                    o[f, bi[n]] = (Du @ M4(fr[f, bi[n]]))[:3, :]
                for n in la2_tree:
                    o[f, bi[n]] = (Dl @ M4(fr[f, bi[n]]))[:3, :]
                for n in hand2:                           # the hand rides the gun rigidly
                    o[f, bi[n]] = (TR @ M4(fr[f, bi[n]]))[:3, :]
        raw[sl] = o.astype("<f4").ravel()
        acc = lambda a_, b_: round(float(np.linalg.norm(np.diff(a_[:, bi[b_], :, 3], 2, axis=0), axis=1).max()), 2) if len(a_) > 2 else 0.0
        out[c["name"]] = {"frames": len(fr), "shoulder_moved_max": round(drop, 1), "other_reach_miss_max": round(miss, 2), "arm_turn_max_deg": round(turn, 1),
                          "acc_hand": (acc(fr, "bip_hand_" + side), acc(o, "bip_hand_" + side)),
                          "acc_other_elbow": (acc(fr, la2), acc(o, la2)), "gun_bones": len(gun)}
    tmp = BASE + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(12):
        try:
            os.replace(tmp, BASE + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    return out


def paint_back(straps, rim_uv, square, obj="PA", width=0.036, margin=6, edge=0.55):
    """Pyro's new back (recap_back + flat_patch) has every UV on one texel: nothing can be drawn on it. Its faces
    (all corners on `rim_uv`) get a planar map (x, z) into `square` = (px_x, px_y, size), an empty square of the
    texture; the square is filled with the suit's colour (the rim texel's) and the harness is painted on it:
    `straps` = [((x0, z0), (x1, z1)), ...] in fractions of the height (x from the middle, z from the feet), bands of
    `width` x height, near-black, soft-edged, with a paler line off-centre (`edge`) like the model's own straps.
    Writes the base image (packed in the .blend)."""
    ob = bpy.data.objects[obj]; me = ob.data
    img = bpy.data.images[bpy.context.scene.get("tex_node_image", "Image_0")]
    W, H = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)
    bm = bmesh.new(); bm.from_mesh(me); uvl = bm.loops.layers.uv.active
    zs = [v.co.z for v in bm.verts]; zb = min(zs); Hh = max(zs) - zb
    xs_ = [v.co.x for v in bm.verts]; xc = 0.5 * (min(xs_) + max(xs_))
    cap = [f for f in bm.faces if all(abs(l[uvl].uv.x - rim_uv[0]) < 2e-4 and abs(l[uvl].uv.y - rim_uv[1]) < 2e-4 for l in f.loops)]
    cv = {v for f in cap for v in f.verts}
    x0 = min(v.co.x for v in cv); x1 = max(v.co.x for v in cv); z0 = min(v.co.z for v in cv); z1 = max(v.co.z for v in cv)
    sx, sy, S = square
    suit = px[min(H - 1, int(rim_uv[1] * H)), min(W - 1, int(rim_uv[0] * W))].copy()
    inner = S - 2 * margin

    def to_px(x, z):
        return sx + margin + (x - x0) / (x1 - x0) * inner, sy + margin + (z - z0) / (z1 - z0) * inner
    for f in cap:
        for l in f.loops:
            u, v = to_px(l.vert.co.x, l.vert.co.z)
            l[uvl].uv = ((u + 0.5) / W, (v + 0.5) / H)
    bm.to_mesh(me); bm.free(); me.update()
    px[sy:sy + S, sx:sx + S] = suit
    dark = np.array([0.06, 0.055, 0.06, 1.0], np.float32)
    lite = dark + (np.array([0.5, 0.5, 0.5, 1.0], np.float32) - dark) * 0.22 * edge
    yy, xx = np.mgrid[sy:sy + S, sx:sx + S].astype(np.float32)
    for (a, b) in straps:
        ax, ay = to_px(xc + a[0] * Hh, zb + a[1] * Hh); bx, by = to_px(xc + b[0] * Hh, zb + b[1] * Hh)
        wpx = width * Hh * 0.5 * (inner / (x1 - x0) + inner / (z1 - z0))
        dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
        t = np.clip(((xx - ax) * dx + (yy - ay) * dy) / L2, -0.2, 1.2)
        d = np.hypot(xx - (ax + t * dx), yy - (ay + t * dy))
        sub = px[sy:sy + S, sx:sx + S]
        al = np.clip(wpx / 2 - d + 0.5, 0.0, 1.0)[..., None]           # soft edge: no stair-steps at 200 px
        sub[:] = sub * (1 - al) + dark * al
        hl = np.clip(wpx * 0.10 - np.abs(d - wpx * 0.22) + 0.5, 0.0, 1.0)[..., None] * 0.9
        sub[:] = sub * (1 - hl) + lite * hl
    img.pixels.foreach_set(px.ravel()); img.update()
    try:
        img.pack()
    except Exception:
        pass
    return {"cap_faces": len(cap), "box": [round(x0 / Hh, 3), round(x1 / Hh, 3), round((z0 - zb) / Hh, 3), round((z1 - zb) / Hh, 3)], "suit": [round(float(v), 2) for v in suit[:3]]}


def plant_additive(cls, take, unity_cm_per_unit=2.2, gain=1.0, reset=False):
    """A melee swing is an ADDITIVE clip over the stand pose. On the toy its hip / knee turns no longer cancel the
    pelvis' own travel (other leg proportions): measured in Unity, both feet slid 31 cm forward and 12 cm into the
    floor while the hips stood still ('tâm ở hông'). The feet must stand and the hips carry the move: every frame
    the whole skeleton of the clip is shifted by minus the feet's mean displacement, which lands in the pelvis'
    local position (all other locals are untouched) - and additive translations simply add up.
    The displacement is MEASURED in Unity (base stand state + the additive state, frame by frame) and read from
    export/ToyN<Class>Rig.melee_slide.json: {"frames": N, "d": [[x, y, z, ...] in metres]}; Unity (x, y, z) is the
    clip's (-x, z, -y) x unity_cm_per_unit. The clip's first version stays in <rig>.clips.bin.melee0 and is always
    the source, with `gain` x the summed corrections (run: measure, plant, build, measure again, plant again)."""
    import shutil
    ta = TA(); BASE = os.path.join(ta["EXPORT"], "ToyN%sRig" % cls)
    if not os.path.exists(BASE + ".clips.bin.melee0"):
        shutil.copy2(BASE + ".clips.bin", BASE + ".clips.bin.melee0")
    with open(BASE + ".clips.json") as f:
        idx = json.load(f)
    with open(BASE + ".melee_slide.json") as f:
        sl = json.load(f)
    nb = len(idx["bones"])
    c = next(x for x in idx["clips"] if x["name"].lower() == take.lower())
    raw = np.fromfile(BASE + ".clips.bin", dtype="<f4").copy()
    s_ = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
    cur = raw[s_].reshape(c["frames"], nb, 3, 4).astype(float)
    d = np.array(sl["d"], float)[:, :3]
    assert len(d) == c["frames"], (len(d), c["frames"])
    if reset:                                         # start again from the clip's first version
        raw0 = np.fromfile(BASE + ".clips.bin.melee0", dtype="<f4")
        cur = raw0[s_].reshape(c["frames"], nb, 3, 4).astype(float)
    if "cal" in sl:
        # the clip space differs from one character to the next (Pyro: turned Rx-90, 2.2 cm per unit; Medic: not
        # turned, another origin): the map is FITTED - the same bones' places in Unity (metres, sampled from
        # cal_clip's first frame) against their places in that clip's first frame here, least squares, affine.
        bi_ = {b: i for i, b in enumerate(idx["bones"])}
        cc = next(x for x in idx["clips"] if x["name"].lower() == sl["cal_clip"].lower())
        f0 = raw[cc["offset"]:cc["offset"] + nb * 12].reshape(nb, 3, 4).astype(float)
        names = [b for b in sl["cal"] if b in bi_]
        C = np.array([f0[bi_[b], :, 3] for b in names]); U = np.array([sl["cal"][b] for b in names])
        A_ = np.hstack([C, np.ones((len(C), 1))])
        sol, res_, *_ = np.linalg.lstsq(A_, U, rcond=None)          # U = [C 1] @ sol
        Mx = sol[:3].T                                              # unity = Mx @ clip + t
        fit = float(np.abs(A_ @ sol - U).max())
        corr = -gain * (np.linalg.inv(Mx) @ d.T).T
    else:
        fit = None
        k = 100.0 / unity_cm_per_unit
        corr = -gain * np.stack([-d[:, 0] * k, -d[:, 2] * k, d[:, 1] * k], axis=1)      # clip space, per frame
    cur[:, :, :, 3] += corr[:, None, :]
    raw[s_] = cur.astype("<f4").ravel()
    tmp = BASE + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(12):
        try:
            os.replace(tmp, BASE + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    acc = lambda a_: round(float(np.linalg.norm(np.diff(a_, 2, axis=0), axis=1).max()), 2)
    return {"frames": c["frames"], "shift_max_units": round(float(np.linalg.norm(corr, axis=1).max()), 1), "shift_acc": acc(corr),
            "calibration_error_m": fit}


def tidy_thumb(side="L", r0=3.0, r1=5.5, back=0.25, obj="RBody"):
    """A thumb's bones may hold the thumb only. (Heavy, select screen: bip_thumb_0_L's weights ran up the edge of the
    glove to the wrist; when the thumb closed on the gun's handle it dragged the glove's side with it and the thumb
    read as a flat lobe.) The thumb bones' share of a vertex fades out with its distance from the thumb's own line
    (thumb_0 -> thumb_1 -> thumb_2 -> tip): all within r0, none beyond r1 (rig units), and none further than `back`
    x the first bone's length behind the thumb's root; what is taken goes to the hand bone."""
    ob = bpy.data.objects[obj]; sk = Skin(ob)
    rest = bpy.app.driver_namespace["rest"]
    N = {k: np.array(v)[:3, 3] for k, v in rest.items()}
    names = ["bip_thumb_0_" + side, "bip_thumb_1_" + side, "bip_thumb_2_" + side]
    pts = [N[n] for n in names]
    tip = N.get("bip_thumb_2_%s_end" % side)
    pts.append(tip if tip is not None else pts[-1] + (pts[-1] - pts[-2]))
    hand = "bip_hand_" + side
    L0 = float(np.linalg.norm(pts[1] - pts[0]))
    n = 0; far = 0.0
    for i in range(sk.n):
        w = sk.W[i]; s = sum(w.get(k, 0.0) for k in names)
        if s < 1e-3:
            continue
        p = sk.co[i]; best = 1e9
        for a, b in zip(pts[:-1], pts[1:]):
            ab = b - a; t = float(np.clip((p - a) @ ab / (ab @ ab), 0.0, 1.0))
            best = min(best, float(np.linalg.norm(p - (a + t * ab))))
        ab = pts[1] - pts[0]; t0 = float((p - pts[0]) @ ab / (ab @ ab))
        f = 1.0 - float(_ss((best - r0) / (r1 - r0)))
        if t0 < 0:
            f *= 1.0 - float(_ss(-t0 / back))
        if f > 0.999:
            continue
        give = s * (1 - f)
        for k in names:
            if k in w:
                w[k] *= f
        w[hand] = w.get(hand, 0.0) + give; n += 1; far = max(far, best)
    sk.write()
    md = ob.modifiers.get("Armature") or ob.modifiers.new("Armature", "ARMATURE"); md.object = bpy.data.objects["ToyRig"]
    return {"changed": n, "farthest": round(far, 1)}


def skin_patch(bones, objs=("RBody", "PA"), image=None, hue=(0.03, 0.13), sat_min=0.62, val_min=0.3, skin_sat=0.56):
    """Meshy painted the tip of Heavy's left thumb in the glove badge's orange. Faces with at least one vertex mostly
    on `bones` whose own texel is ORANGE (hue inside `hue`, saturation above sat_min, value above val_min) take the
    texel of the nearest face of the same set that is skin (same hue range, saturation below skin_sat, value above
    val_min). Decided on RBody (it has the weights) with the image its material really shows (`image`, default: the
    base-colour image node of RBody's material - Heavy's file holds Image_0 AND Image_0.001); the same face indices
    are written on every object in `objs` (PA has RBody's topology). UVs only."""
    ob = bpy.data.objects["RBody"]; me = ob.data; sk = Skin(ob)
    img = bpy.data.images[image] if image else None
    if img is None:
        for mt in me.materials:
            if mt and mt.use_nodes:
                for nd in mt.node_tree.nodes:
                    if nd.type == "BSDF_PRINCIPLED" and nd.inputs["Base Color"].links:
                        src = nd.inputs["Base Color"].links[0].from_node
                        if src.type == "TEX_IMAGE" and src.image:
                            img = src.image
    W, H = img.size; px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)
    m = sk.mass(list(bones)) > 0.5
    uvd = me.uv_layers.active.data
    good = []; bad = []
    for p in me.polygons:
        if not any(m[v] for v in p.vertices):
            continue
        uv = np.mean([uvd[l].uv[:] for l in p.loop_indices], 0)
        c = px[min(H - 1, int(uv[1] % 1.0 * H)), min(W - 1, int(uv[0] % 1.0 * W)), :3]
        h_, s_, v_ = _hsv(c[None, None, :])
        h_, s_, v_ = float(h_[0, 0]), float(s_[0, 0]), float(v_[0, 0])
        rec = (p.index, np.array(p.center[:]), uv, [round(float(x), 2) for x in c])
        if v_ > val_min and (h_ < hue[1] + 0.03 or h_ > 0.97) and s_ < skin_sat:
            good.append(rec)
        elif v_ > val_min and hue[0] <= h_ <= hue[1] and s_ > sat_min:
            bad.append(rec)
    if not good or not bad:
        return {"image": img.name, "bad": len(bad), "good": len(good)}
    G = np.array([g[1] for g in good])
    plan = {}
    for f in bad:
        k = int(np.argmin(((G - f[1]) ** 2).sum(1))); plan[f[0]] = good[k][2]
    for name in objs:
        o = bpy.data.objects[name]; d = o.data.uv_layers.active.data
        for pi, uv in plan.items():
            for l in o.data.polygons[pi].loop_indices:
                d[l].uv = uv
        o.data.update()
    return {"image": img.name, "bad": len(bad), "good": len(good), "bad_colour": bad[0][3], "skin_colour": good[0][3]}


def orange_to_skin(bones, objs=("RBody", "PA"), image=None, is_stain=None, max_faces=None, is_base=None):
    """Heavy's left thumb tip is painted in the glove badge's orange. Works on CLUSTERS, not single faces: the faces
    of the limb (any vertex on `bones` or their children) are classed by texel colour (centre + corners) as SKIN,
    ORANGE, DARK or other; connected orange faces form a cluster; a cluster bordered by more skin faces than dark
    ones is a stain on skin (the badge on the glove is bordered by black and is left alone) and all its faces take
    the texel of the nearest skin face. Returns the clusters. UVs only, same face indices on every object.
    is_stain(r, g, b) -> bool replaces the orange test (Scout: Meshy painted a RED blush on the elbow and the wrist;
    team_textures takes it for cloth and the blue team gets a blue blotch on the skin); max_faces leaves bigger
    clusters alone (a sleeve's hem also borders skin). is_base(r, g, b) replaces the SKIN test: what the stain lies on
    and is repainted as (Engineer: the glove's yellow, for the dark grey finger pads that read as ragged spikes)."""
    ob = bpy.data.objects["RBody"]; me = ob.data; sk = Skin(ob); rig = bpy.data.objects["ToyRig"]
    img = bpy.data.images[image] if image else None
    if img is None:
        for mt in me.materials:
            if mt and mt.use_nodes:
                for nd in mt.node_tree.nodes:
                    if nd.type == "BSDF_PRINCIPLED" and nd.inputs["Base Color"].links:
                        src = nd.inputs["Base Color"].links[0].from_node
                        if src.type == "TEX_IMAGE" and src.image:
                            img = src.image
    W, H = img.size; px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)
    names = []
    for b in bones:
        names += _subtree(rig, b)
    m = sk.mass(names) > 0.3
    uvd = me.uv_layers.active.data

    def cls_of(c):
        r, g, b = float(c[0]), float(c[1]), float(c[2])
        if is_stain is not None and is_stain(r, g, b):       # first: a stain may be dark itself (grey finger tips)
            return "orange"
        if max(r, g, b) < 0.22:
            return "dark"
        if is_stain is None and r > 0.45 and b / r < 0.40 and 0.35 < g / r < 0.75:
            return "orange"
        if is_base is not None:
            return "skin" if is_base(r, g, b) else "other"
        if r > 0.45 and 0.40 <= b / r < 0.75 and g / r < 0.8:
            return "skin"
        return "other"
    kind = {}; cen = {}; fuv = {}
    for p in me.polygons:
        if not any(m[v] for v in p.vertices):
            continue
        uvs = [np.array(uvd[l].uv[:]) for l in p.loop_indices]; uc = np.mean(uvs, 0)
        votes = [cls_of(px[min(H - 1, int(u[1] % 1.0 * H)), min(W - 1, int(u[0] % 1.0 * W)), :3]) for u in [uc] + [0.5 * (u + uc) for u in uvs]]
        kind[p.index] = max(set(votes), key=votes.count); cen[p.index] = np.array(p.center[:]); fuv[p.index] = uc
    edge = {}
    for p in me.polygons:
        if p.index in kind:
            for ek in p.edge_keys:
                edge.setdefault(ek, []).append(p.index)
    nbr = {i: set() for i in kind}
    for fs in edge.values():
        for a in fs:
            for b in fs:
                if a != b:
                    nbr[a].add(b)
    seen = set(); clusters = []
    for i, k in kind.items():
        if k != "orange" or i in seen:
            continue
        st = [i]; seen.add(i); cl = []
        while st:
            a = st.pop(); cl.append(a)
            for b in nbr[a]:
                if kind[b] == "orange" and b not in seen:
                    seen.add(b); st.append(b)
        border = [kind[b] for a in cl for b in nbr[a] if kind[b] != "orange"]
        clusters.append((cl, border.count("skin"), border.count("dark")))
    skin = [i for i, k in kind.items() if k == "skin"]
    S = np.array([cen[i] for i in skin]) if skin else None
    out = []; plan = {}
    for cl, ns_, nd_ in clusters:
        fix = S is not None and ns_ > nd_ and (max_faces is None or len(cl) <= max_faces)
        out.append({"faces": len(cl), "skin_border": ns_, "dark_border": nd_, "fixed": bool(fix), "at": [round(float(v), 1) for v in np.mean([cen[i] for i in cl], 0)]})
        if fix:
            for i in cl:
                plan[i] = fuv[skin[int(np.argmin(((S - cen[i]) ** 2).sum(1)))]]
    for name in objs:
        o = bpy.data.objects[name]; d = o.data.uv_layers.active.data
        for pi, uv in plan.items():
            for l in o.data.polygons[pi].loop_indices:
                d[l].uv = uv
        o.data.update()
    return {"image": img.name, "clusters": out}


def fold_report(obj="RBody", r=6.0):
    """Where the mesh is folded back on itself: faces whose normal opposes their neighbours' and edges whose two faces
    fold shut. In Unity (back faces culled, outline pass) each such spot is a black ragged speck (Scout: palm of the
    left hand, behind the left ear, round the strap's buckle). Returns counts and clusters (centre, count)."""
    ob = bpy.data.objects[obj]
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.normal_update()
    flip = []
    for f in bm.faces:
        ns_ = [g.normal for e in f.edges for g in e.link_faces if g is not f]
        if ns_:
            avg = sum(ns_, f.normal * 0)
            if avg.length > 1e-6 and f.normal.dot(avg.normalized()) < -0.3:
                flip.append(f.calc_center_median())
    fold = [(e.verts[0].co + e.verts[1].co) / 2 for e in bm.edges if len(e.link_faces) == 2 and e.link_faces[0].normal.dot(e.link_faces[1].normal) < -0.6]
    wind = 0
    for e in bm.edges:
        if len(e.link_faces) == 2:
            l0, l1 = e.link_loops[0], e.link_loops[1]
            if l0.vert == l1.vert:
                wind += 1
    bm.free()

    def clus(pts):
        out = []
        for p in pts:
            p = np.array(p)
            for c in out:
                if np.linalg.norm(c[0] / c[1] - p) < r:
                    c[0] += p; c[1] += 1; break
            else:
                out.append([p.copy(), 1])
        return sorted([[[round(float(x), 1) for x in c[0] / c[1]], c[1]] for c in out], key=lambda t: -t[1])[:16]
    return {"flipped": len(flip), "folds": len(fold), "winding_breaks": wind, "flip_clusters": clus(flip), "fold_clusters": clus(fold)}


def unfold(boxes=None, rings=2, iters=14, factor=0.5, passes=3, objs=("RBody", "PA"), skip_islands=()):
    """Irons out the folds fold_report finds, by position only (topology, UVs and weights stay, so no reweigh): the
    vertices of every folded edge / opposed face, grown by `rings`, are relaxed (Laplacian, `iters` x `factor`) while
    the ring around them stays put; repeated `passes` times on what is still folded. boxes: list of (x0, x1, y0, y1,
    z0, z1) in RBody's units to limit it (None = everywhere). The first object is worked on; the others take the same
    vertices through the affine map between them (PA is RBody / 172.475 with an offset: the same indices)."""
    ob = bpy.data.objects[objs[0]]; me = ob.data
    before = np.array([v.co[:] for v in me.vertices])
    iid = np.zeros(len(me.vertices), np.int32)
    if "island" in me.attributes:
        me.attributes["island"].data.foreach_get("value", iid)
    hist = []
    for _ in range(passes):
        bm = bmesh.new(); bm.from_mesh(me); bm.normal_update(); bm.verts.ensure_lookup_table()
        bad = set()
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.link_faces[0].normal.dot(e.link_faces[1].normal) < -0.6:
                bad.update(v.index for v in e.verts)
        for f in bm.faces:
            ns_ = [g.normal for e in f.edges for g in e.link_faces if g is not f]
            if ns_:
                avg = sum(ns_, f.normal * 0)
                if avg.length > 1e-6 and f.normal.dot(avg.normalized()) < -0.3:
                    bad.update(v.index for v in f.verts)
        if boxes:
            bad = {i for i in bad if any(b[0] <= bm.verts[i].co.x <= b[1] and b[2] <= bm.verts[i].co.y <= b[3] and b[4] <= bm.verts[i].co.z <= b[5] for b in boxes)}
        bad = {i for i in bad if iid[i] not in skip_islands}
        hist.append(len(bad))
        if not bad:
            bm.free(); break
        sel = set(bad)
        for _r in range(rings):
            sel |= {o.index for i in list(sel) for e in bm.verts[i].link_edges for o in e.verts}
        vs = [bm.verts[i] for i in sel if not bm.verts[i].is_boundary]
        for _i in range(iters):
            bmesh.ops.smooth_vert(bm, verts=vs, factor=factor, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm.normal_update(); bm.to_mesh(me); bm.free(); me.update()
    after = np.array([v.co[:] for v in me.vertices])
    moved = np.linalg.norm(after - before, axis=1)
    for name in objs[1:]:
        o2 = bpy.data.objects[name]; c2 = np.array([v.co[:] for v in o2.data.vertices])
        if len(c2) != len(before):
            raise RuntimeError("%s does not have %s's vertices" % (name, objs[0]))
        A1 = np.hstack([before, np.ones((len(before), 1))]); X = np.linalg.lstsq(A1, c2, rcond=None)[0]
        if np.abs(A1 @ X - c2).max() > 1e-3 * np.ptp(c2):
            raise RuntimeError("%s is not an affine copy of %s" % (name, objs[0]))
        o2.data.vertices.foreach_set("co", (np.hstack([after, np.ones((len(after), 1))]) @ X).ravel()); o2.data.update()
    return {"bad_verts_per_pass": hist, "moved_verts": int((moved > 1e-4).sum()), "moved_max": round(float(moved.max()), 2)}


def flip_folded(objs=("RBodyLod", "RBody"), z_min=None, centre=None, min_area=0.0):
    """Single faces folded over on a convex shell (Engineer's hard hat on the match mesh: decimation left a face at
    the very top pointing DOWN and two more at the back / front): Unity culls them and the hat shows black triangular
    holes - right where the top-down camera looks. Every face above z_min whose normal opposes its neighbours' AND
    points towards `centre` (the middle of the head) is turned round. Winding only; positions, UVs, weights stay."""
    from mathutils import Vector
    rest = bpy.app.driver_namespace["rest"]
    zh = float(rest["bip_head"].translation.z)
    z_min = zh + 12.0 if z_min is None else z_min
    out = {}
    for name in objs:
        ob = bpy.data.objects[name]; me = ob.data
        bm = bmesh.new(); bm.from_mesh(me); bm.normal_update()
        c0 = Vector(centre) if centre else Vector((0.0, 0.0, z_min))
        bad = []
        for f in bm.faces:
            c = f.calc_center_median()
            if c.z < z_min or f.calc_area() < min_area:
                continue
            ns_ = [g.normal for e in f.edges for g in e.link_faces if g is not f]
            if not ns_:
                continue
            avg = sum(ns_, f.normal * 0)
            if avg.length > 1e-6 and f.normal.dot(avg.normalized()) < -0.3 and f.normal.dot(c - c0) < 0:
                bad.append(f)
        if bad:
            bmesh.ops.reverse_faces(bm, faces=bad)
        out[name] = {"flipped": len(bad), "at": [[round(x, 1) for x in f.calc_center_median()] for f in bad[:8]]}
        bm.normal_update(); bm.to_mesh(me); bm.free(); me.update()
    return out
