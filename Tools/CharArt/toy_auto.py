"""Automated toy character pipeline (night run, 29 Nov 2026). Run inside Blender through the MCP:

    ns = bpy.app.driver_namespace
    exec(compile(open(PATH, encoding='utf-8').read(), 'toy_auto.py', 'exec'), ns.setdefault('ta', {}))
    ta = ns['ta']
    ta['setup']('Scout', 'Meshy_AI_Headset_Hero_20261128_texture.glb')    # new .blend, old skeleton, welded mesh
    ta['rig']('Scout')                  # measure, joints BY RATIO to the old skeleton (guide section 13), weights
    ta['bake']('Scout')                 # clips, standard bake on a timer (log: export/ToyN<Class>Rig.bake.log)
    ta['finish']('Scout')               # smoothness, LOD, textures, export json

Everything is rebuilt from the .blend (scene custom properties) so a later session can go on from any step.
The method is the Demoman's: every joint is placed by the ratio of the new model to the ORIGINAL skeleton, the
clips are baked with toy_retarget.bake_clip and the default POSTURE, with no per-character per-frame hooks."""
import bpy, bmesh, numpy as np, json, os, math, heapq, glob, time, traceback, gc
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

ROOT = r"E:\UnityProjects\Brawl Fortress"
CHAR = os.path.join(ROOT, "Tools", "CharArt")
GLB_DIR = r"E:\Brawl Fortress Art\Ref\Characters\Models Meshy"
EXPORT = os.path.join(CHAR, "export")
TEX_DIR = os.path.join(ROOT, "Assets", "Art", "Characters", "ToyDemo")
SHOTS = os.path.join(CHAR, "preview", "new")


def _np(m):
    return np.array(m, dtype=float)


def sstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def from_to(a, b):
    a = np.array(a, float) / np.linalg.norm(a); b = np.array(b, float) / np.linalg.norm(b)
    v = np.cross(a, b); c = float(a @ b); s = np.linalg.norm(v)
    if s < 1e-9:
        return np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k * ((1 - c) / (s * s))


def frame(d, n):
    d = np.array(d, float); d /= np.linalg.norm(d)
    n = np.array(n, float); n = n - d * (n @ d); n /= np.linalg.norm(n)
    return np.stack([d, n, np.cross(d, n)], axis=1)


def rt():
    """toy_retarget, loaded once per Blender session."""
    ns = bpy.app.driver_namespace
    if "rt" not in ns or "bake_clip" not in ns["rt"]:
        g = {"__name__": "toy_retarget_m"}
        exec(compile(open(os.path.join(CHAR, "toy_retarget.py"), encoding="utf-8").read(), "toy_retarget.py", "exec"), g)
        ns["rt"] = g
    return ns["rt"]


def write_json(path, obj):
    """Through a temp file + replace, with retries: writing straight over a file written a moment ago fails now and
    then on this PC ("[Errno 22] Invalid argument" = Win32 1224, the file is mapped by a scanner)."""
    tmp = "%s.%d.tmp" % (path, int(time.time() * 1000) % 100000)
    with open(tmp, "w") as f:
        json.dump(obj, f)
    for attempt in range(12):
        try:
            os.replace(tmp, path); return
        except OSError:
            gc.collect(); time.sleep(0.5)
    os.replace(tmp, path)


def props():
    return bpy.context.scene


def P(key, default=None):
    v = props().get(key)
    return default if v is None else (json.loads(v) if isinstance(v, str) and v[:1] in "[{" else v)


def setP(key, value):
    props()[key] = json.dumps(value) if isinstance(value, (dict, list)) else value


# ----------------------------------------------------------------------------------------------------------- setup
def upright_matrix(arm):
    """Rest space of the old armature -> upright (z up, facing -y)."""
    b = arm.data.bones
    best = None
    for name, m in (("I", Matrix.Identity(4)), ("Rx+90", Matrix.Rotation(math.pi / 2, 4, "X")), ("Rx-90", Matrix.Rotation(-math.pi / 2, 4, "X"))):
        up = (m @ b["bip_head"].head_local).z - (m @ b["bip_pelvis"].head_local).z
        if best is None or up > best[0]:
            best = (up, name, m)
    m = best[2]
    toe = (m @ b["bip_toe_L"].head_local).y - (m @ b["bip_foot_L"].head_local).y
    if toe > 0:  # toes point to +y: turn round
        m = Matrix.Rotation(math.pi, 4, "Z") @ m
        return m, best[1] + "+Rz180"
    return m, best[1]


def islands_of(bm):
    iid = [-1] * len(bm.verts); n = 0
    for v in bm.verts:
        if iid[v.index] >= 0:
            continue
        st = [v]; iid[v.index] = n
        while st:
            a = st.pop()
            for e in a.link_edges:
                b = e.other_vert(a)
                if iid[b.index] < 0:
                    iid[b.index] = n; st.append(b)
        n += 1
    return np.array(iid, dtype=np.int32), n


def new_file():
    """An empty file. Must be its own MCP call: the FBX importer needs the context of the new file."""
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)


def setup(cls, glb, fbx=None):
    """fbx: the old model to take the skeleton from (default the class's TPS model; the Hale boss: Models/Hale/Hight)."""
    fbx = fbx or os.path.join(ROOT, "Assets", "Models", "Classes", cls, "TPS", cls + ".fbx")
    bpy.ops.import_scene.fbx(filepath=fbx, use_anim=False, automatic_bone_orientation=False)
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    arm.name = "ToyArm"
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = True
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(GLB_DIR, glb))
    src = [o for o in bpy.data.objects if o not in before and o.type == "MESH"][0]
    src.name = "P_src"
    pa = src.copy(); pa.data = src.data.copy(); pa.name = "PA"; pa.data.name = "PA"
    bpy.context.scene.collection.objects.link(pa)
    bm = bmesh.new(); bm.from_mesh(pa.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table()
    iid, n_isl = islands_of(bm)
    open_e = [e for e in bm.edges if len(e.link_faces) == 1]
    n_open = len(open_e)
    uvl = bm.loops.layers.uv.active
    oldf = set(bm.faces)
    if open_e:
        bmesh.ops.holes_fill(bm, edges=open_e, sides=0)
    new = [f for f in bm.faces if f not in oldf]
    for f in new:
        for l in f.loops:
            s = [x for x in l.vert.link_loops if x.face in oldf]
            if s:
                l[uvl].uv = s[0][uvl].uv.copy()
        f.smooth = True
    if new:
        bmesh.ops.triangulate(bm, faces=new)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.edges.ensure_lookup_table()
    still = len([e for e in bm.edges if len(e.link_faces) == 1])
    multi = len([e for e in bm.edges if len(e.link_faces) > 2])
    bm.to_mesh(pa.data); bm.free()
    a = pa.data.attributes.new("island", "INT", "POINT")
    a.data.foreach_set("value", iid); pa.data.update()
    cam = bpy.data.cameras.new("MCam"); co = bpy.data.objects.new("MCam", cam); bpy.context.scene.collection.objects.link(co)
    G, gname = upright_matrix(arm)
    setP("cls", cls); setP("glb", glb); setP("G", [list(r) for r in G]); setP("G_name", gname)
    setP("mesh", {"open_before": n_open, "open_after": still, "multi": multi, "islands": int(n_isl),
                  "verts": len(pa.data.vertices), "tris": len(pa.data.polygons)})
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(CHAR, "blend", "ToyN%s.blend" % cls))
    sizes = np.bincount(iid)
    return {"G": gname, "mesh": P("mesh"), "island_sizes": sorted(sizes.tolist(), reverse=True)[:14],
            "dims": [round(x, 3) for x in pa.dimensions]}


def cut_back(y_cut, x0, x1, z0, z1, uv_at, drop=()):
    """Cuts a pack / tank that Meshy fused onto the back off the body (PA): everything of island 0 behind the plane
    y = y_cut inside the box x0..x1, z0..z1 goes, the hole is capped flat and the cap takes the texture colour of the
    vertex nearest to uv_at. All numbers in rig units (cm, feet on the floor: what measure / RBody use); `drop` =
    islands removed whole (loose bits of the pack). Run rig() again afterwards."""
    M = P("M"); K = M["K"]; pa = bpy.data.objects["PA"]
    def to_pa(x, y, z):
        return Vector((x / K + M["xc"], y / K, z / K + M["zmin"]))
    lo = to_pa(x0, y_cut, z0); hi = to_pa(x1, y_cut, z1); yc = y_cut / K
    bm = bmesh.new(); bm.from_mesh(pa.data)
    lay = bm.verts.layers.int["island"]; uvl = bm.loops.layers.uv.active
    if drop:
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v[lay] in drop], context="VERTS")
    def inbox(v):
        return lo.x <= v.co.x <= hi.x and lo.z <= v.co.z <= hi.z
    p = to_pa(*uv_at)
    ref = min((v for v in bm.verts if v[lay] == 0), key=lambda v: (v.co - p).length)
    ref_uv = ref.link_loops[0][uvl].uv.copy()
    faces = [f for f in bm.faces if all(v[lay] == 0 and inbox(v) for v in f.verts)]
    geom = set(faces)
    for f in faces:
        geom.update(f.verts); geom.update(f.edges)
    before = set(bm.verts)
    bmesh.ops.bisect_plane(bm, geom=list(geom), dist=1e-6, plane_co=Vector((0, yc, 0)), plane_no=Vector((0, 1, 0)))
    for v in bm.verts:
        if v not in before:
            v[lay] = 0
    kill = [v for v in bm.verts if v[lay] == 0 and inbox(v) and v.co.y > yc + 1e-5]
    n_kill = len(kill)
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bm.edges.ensure_lookup_table()
    open_e = [e for e in bm.edges if len(e.link_faces) == 1]
    oldf = set(bm.faces)
    if open_e:
        bmesh.ops.holes_fill(bm, edges=open_e, sides=0)
    new = [f for f in bm.faces if f not in oldf]
    if new:
        new = bmesh.ops.triangulate(bm, faces=new)["faces"]
    for f in new:
        for l in f.loops:
            l[uvl].uv = ref_uv
        f.smooth = False
    ngons = [f for f in bm.faces if len(f.verts) > 3]      # the bisect leaves quads; export_toy wants triangles only
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    still = len([e for e in bm.edges if len(e.link_faces) == 1])
    bm.to_mesh(pa.data); bm.free(); pa.data.update()
    bpy.ops.wm.save_mainfile()
    return {"removed": n_kill, "cap_faces": len(new), "open_after": still, "verts": len(pa.data.vertices)}


# ------------------------------------------------------------------------------------------------------- rendering
def shot_sheet(name, views, show, res=420, cols=None, color="TEXTURE"):
    """views: [(target, yaw, pitch, size)] rendered with workbench and tiled into one PNG (few images = little context)."""
    os.makedirs(SHOTS, exist_ok=True)
    sc = bpy.context.scene
    cam = bpy.data.objects["MCam"]
    for o in sc.objects:
        if o.type in ("MESH", "ARMATURE"):
            o.hide_render = o.name not in show
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = color; sh.show_backface_culling = True
    if sc.world is None:
        sc.world = bpy.data.worlds.new("World")
    sc.world.color = (0.72, 0.74, 0.78)       # an empty file renders on black otherwise
    sc.render.resolution_x = res; sc.render.resolution_y = res; sc.render.film_transparent = False
    tiles = []
    import tempfile
    for vi, (target, yaw, pitch, size) in enumerate(views):
        tmp = os.path.join(tempfile.gettempdir(), "toy_shot_%d_%d.png" % (os.getpid(), vi))
        cam.data.type = "ORTHO"; cam.data.ortho_scale = size; cam.data.clip_start = 1; cam.data.clip_end = 5000
        y = math.radians(yaw); p = math.radians(pitch)
        d = Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)))
        cam.location = Vector(target) + d * 900; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler(); sc.camera = cam
        sc.render.filepath = tmp
        for attempt in range(5):               # the preview folder is watched: a write now and then fails
            try:
                bpy.ops.render.render(write_still=True); break
            except RuntimeError:
                time.sleep(0.4)
        im = bpy.data.images.load(tmp)
        tiles.append(np.array(im.pixels[:], dtype=np.float32).reshape(res, res, 4).copy())
        bpy.data.images.remove(im)
    cols = cols or len(tiles)
    rows = (len(tiles) + cols - 1) // cols
    sheet = np.ones((rows * res, cols * res, 4), np.float32)
    for i, t in enumerate(tiles):
        r = rows - 1 - i // cols; c = i % cols
        sheet[r * res:(r + 1) * res, c * res:(c + 1) * res] = t
    out = os.path.join(SHOTS, name + ".png")
    o = bpy.data.images.new("sheet", cols * res, rows * res); o.pixels.foreach_set(sheet.ravel())
    o.filepath_raw = out; o.file_format = "PNG"; o.save(); bpy.data.images.remove(o)
    return out


# --------------------------------------------------------------------------------------------------------- measure
def old_points(arm, G):
    return {b.name: _np(G @ b.head_local) for b in arm.data.bones}


def measure(pelvis_h=None, neck_h=None):
    """Landmarks of the welded model (object PA) and the scale factors against the old skeleton.
    pelvis_h / neck_h: heights above the soles in MODEL units, to override the automatic ones."""
    pa = bpy.data.objects["PA"]; arm = bpy.data.objects["ToyArm"]
    G = Matrix(P("G")); O = old_points(arm, G)
    n = len(pa.data.vertices)
    co = np.zeros(n * 3); pa.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    zmin = co[:, 2].min(); H = co[:, 2].max() - zmin
    xc = (co[:, 0].min() + co[:, 0].max()) / 2
    c = co - np.array([xc, 0.0, zmin])
    low = c[c[:, 2] < 0.06 * H]
    leg_y = float(np.median(low[:, 1]))
    band = 0.075 * H
    crotch = None
    for z in np.arange(0.07 * H, 0.55 * H, 0.004 * H):
        # really on the middle line: trouser legs can be 0.02 H apart all the way down (Scout)
        m = (np.abs(c[:, 0]) < 0.005 * H) & (np.abs(c[:, 2] - z) < 0.006 * H) & (np.abs(c[:, 1] - leg_y) < band)
        if m.sum() >= 2:
            crotch = float(z); break
    auto_pelvis = (crotch or 0.22 * H) * 1.12
    ph = pelvis_h if pelvis_h else auto_pelvis
    # neck: the narrowest height between the shoulders and the head
    zs = np.arange(0.50 * H, 0.86 * H, 0.008 * H)
    width = []
    for z in zs:
        m = np.abs(c[:, 2] - z) < 0.006 * H
        width.append(float(np.abs(c[m, 0]).max()) if m.any() else 9.0)
    width = np.array(width)
    ws = np.convolve(np.pad(width, 2, mode="edge"), np.ones(5) / 5, mode="valid")
    auto_neck = float(zs[int(np.argmin(ws))])
    nh = neck_h if neck_h else auto_neck
    K = float(O["bip_pelvis"][2]) / ph
    s = c * K
    # arm (the +x side): tip and direction
    tipx = s[:, 0].max()
    tip = s[s[:, 0] > tipx - 0.02 * tipx].mean(0)
    spine = float((nh * K - O["bip_pelvis"][2]) / (O["bip_neck"][2] - O["bip_pelvis"][2]))
    s_o = float(O["bip_upperArm_L"][0])
    ua_o = float(np.linalg.norm(O["bip_lowerArm_L"] - O["bip_upperArm_L"]))
    la_o = float(np.linalg.norm(O["bip_hand_L"] - O["bip_lowerArm_L"]))
    tip_o = O.get("bip_middle_2_L_end")
    if tip_o is None:
        tip_o = O["bip_middle_2_L"] + (O["bip_middle_2_L"] - O["bip_middle_1_L"])
    h_o = float(np.linalg.norm(tip_o - O["bip_hand_L"]))
    # The arm by ratio: the shoulder's height comes from the spine factor (as the collar bones do), its distance from the
    # middle is f x the old one, and the finger tip of the model lies f x (old arm + hand) from it. One unknown, f:
    #   (tip.x - f s)^2 + (tip.z - z_sh)^2 = (f L)^2
    # (A line fitted through the arm's slices was tried first: on a steeply hanging arm it only saw the forearm.)
    z_sh = float(O["bip_pelvis"][2] + (O["bip_upperArm_L"][2] - O["bip_pelvis"][2]) * spine)
    Lo = ua_o + la_o + h_o
    dz = float(tip[2] - z_sh)
    qa = Lo * Lo - s_o * s_o
    f = float((-2 * tipx * s_o + math.sqrt(4 * tipx * tipx * s_o * s_o + 4 * qa * (tipx * tipx + dz * dz))) / (2 * qa))
    m = (s[:, 0] > 0.5 * tipx) & (s[:, 0] < 0.75 * tipx) & (s[:, 2] > ph * K * 0.9)
    arm_y = float(s[m, 1].mean()) if m.sum() > 5 else float(tip[1])
    shoulder = np.array([f * s_o, arm_y, z_sh])
    d = np.array([tip[0], arm_y, tip[2]]) - shoulder; d /= np.linalg.norm(d)
    elbow = shoulder + d * f * ua_o
    wrist = elbow + d * f * la_o
    # the body's middle (front-back) at the pelvis' height
    m = (np.abs(s[:, 2] - ph * K) < 0.03 * H * K) & (np.abs(s[:, 0]) < f * abs(float(O["bip_hip_L"][0])) * 1.6)
    body_y = float((s[m, 1].min() + s[m, 1].max()) / 2) if m.any() else 0.0
    M = {"H": float(H), "zmin": float(zmin), "xc": float(xc), "K": K, "height": float(H * K), "crotch": crotch, "auto_pelvis": auto_pelvis,
         "pelvis_h": float(ph), "auto_neck": auto_neck, "neck_h": float(nh), "spine": spine, "f": f, "leg_y": leg_y * K, "body_y": body_y,
         "tip": tip.tolist(), "d": d.tolist(), "shoulder": shoulder.tolist(), "elbow": elbow.tolist(), "wrist": wrist.tolist(),
         "old": {"shoulder_x": s_o, "upper": ua_o, "fore": la_o, "hand_tip": h_o, "height": float(max(v[2] for v in O.values()))}}
    return M


# ------------------------------------------------------------------------------------------------------------ rig
FINGER_CHAINS = ("index", "middle", "ring", "pinky", "thumb")


def build_rest(arm, M):
    """Rest matrices (upright) of every old bone on the new model, by ratio (guide section 13):
    spine by the factor 'spine', shoulders AND hips by the width factor 'f', the arm's joints on the model's arm
    line at the old proportions x f, the whole hand (fingers, weapon bones) the old hand x f, legs unscaled."""
    G = Matrix(M["G"]) if "G" in M else Matrix(P("G"))
    old = {b.name: _np(G @ b.matrix_local) for b in arm.data.bones}
    par = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
    op = lambda n: old[n][:3, 3]
    f, SP = M["f"], M["spine"]
    dy = M["body_y"] - float(op("bip_pelvis")[1])       # the model's middle against the old pelvis
    pos, Q = {}, {}
    pel = op("bip_pelvis") + np.array([0, dy, 0])
    pos["bip_pelvis"] = pel; Q["bip_pelvis"] = np.eye(3)
    for n in ("bip_spine_0", "bip_spine_1", "bip_spine_2", "bip_spine_3", "bip_neck", "bip_head"):
        pos[n] = pel + (op(n) - op("bip_pelvis")) * SP; Q[n] = np.eye(3)
    leg_dy = M["leg_y"] - float((op("bip_hip_L")[1] + op("bip_knee_L")[1]) / 2)
    for s, sx in (("L", 1.0), ("R", -1.0)):
        mir = np.array([sx, 1.0, 1.0])
        hip_x = f * abs(float(op("bip_hip_" + s)[0]))
        off = np.array([sx * hip_x - float(op("bip_hip_" + s)[0]), leg_dy, 0.0])
        for n in ("bip_hip_", "bip_knee_", "bip_foot_", "bip_toe_"):
            if n + s in old:
                pos[n + s] = op(n + s) + off; Q[n + s] = np.eye(3)
        if "bip_collar_" + s in old:
            pos["bip_collar_" + s] = pel + (op("bip_collar_" + s) - op("bip_pelvis")) * SP; Q["bip_collar_" + s] = np.eye(3)
        ua, la, hd = "bip_upperArm_" + s, "bip_lowerArm_" + s, "bip_hand_" + s
        pos[ua] = np.array(M["shoulder"]) * mir; pos[la] = np.array(M["elbow"]) * mir; pos[hd] = np.array(M["wrist"]) * mir
        Q[ua] = from_to(op(la) - op(ua), pos[la] - pos[ua])
        Q[la] = from_to(Q[ua] @ (op(hd) - op(la)), pos[hd] - pos[la]) @ Q[ua]
        # hand: the old hand as a whole, turned onto the model's hand and scaled by f
        a_new = (np.array(M["tip"]) - np.array(M["wrist"])) * mir
        n_new = np.array([0.0, 1.0, 0.0])
        wo = op("bip_pinky_0_" + s) - op("bip_index_0_" + s) if "bip_pinky_0_" + s in old else (op("bip_ring_0_" + s) - op("bip_index_0_" + s))
        Fo = frame(op("bip_middle_0_" + s) - op(hd), wo)
        Fn = frame(a_new, n_new)
        if s == "R":
            Fn[:, 2] = -Fn[:, 2]  # keep it a proper mirror image of the left hand's frame
            Fo_chk = np.linalg.det(Fo)
        Rh = Fn @ Fo.T
        if np.linalg.det(Rh) < 0:
            Fn[:, 2] = -Fn[:, 2]; Rh = Fn @ Fo.T
        Q[hd] = Rh

        def sub(n):
            out = [n]
            for c in [x for x in par if par[x] == n]:
                out += sub(c)
            return out
        for n in sub(hd):
            if n == hd:
                continue
            pos[n] = pos[hd] + Rh @ (op(n) - op(hd)) * f
            Q[n] = Rh
    rest = {}
    for b in arm.data.bones:          # parents come first
        n, p = b.name, par[b.name]
        if n not in Q:
            Q[n] = Q[p] if p else np.eye(3)
        if n not in pos:
            k = SP
            if p.startswith(("bip_hip", "bip_knee", "bip_foot", "bip_toe")):
                k = 1.0
            elif p.startswith(("bip_upperArm", "bip_lowerArm")):
                k = f
            pos[n] = pos[p] + Q[p] @ (op(n) - op(p)) * k if p else op(n)
        m = np.eye(4); m[:3, :3] = Q[n] @ old[n][:3, :3]; m[:3, 3] = pos[n]
        rest[n] = Matrix(m.tolist())
    return rest


def build_rig(arm, rest, name="ToyRig"):
    ob = bpy.data.objects.get(name)
    if ob:
        bpy.data.objects.remove(ob, do_unlink=True)
    rig = arm.copy(); rig.data = arm.data.copy(); rig.name = name; rig.data.name = name
    rig.animation_data_clear()
    bpy.context.scene.collection.objects.link(rig)
    rig.parent = None
    rig.matrix_world = Matrix.Identity(4)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = rig; rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for eb in rig.data.edit_bones:
        eb.use_connect = False
    for eb in rig.data.edit_bones:
        ln = eb.length; eb.matrix = rest[eb.name]; eb.length = ln
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    err = max((rig.data.bones[n].matrix_local.translation - rest[n].translation).length for n in rest)
    return rig, err


def ratio_table(arm, rest, M):
    G = Matrix(P("G")); O = old_points(arm, G)
    N = {k: _np(v.translation) for k, v in rest.items()}
    segs = [("spine", "bip_pelvis", "bip_neck"), ("upper_arm", "bip_upperArm_L", "bip_lowerArm_L"), ("forearm", "bip_lowerArm_L", "bip_hand_L"),
            ("hand_index0", "bip_hand_L", "bip_index_0_L"), ("thigh", "bip_hip_L", "bip_knee_L"), ("shin", "bip_knee_L", "bip_foot_L"),
            ("shoulders", "bip_upperArm_L", "bip_upperArm_R"), ("hips", "bip_hip_L", "bip_hip_R")]
    t = {}
    for name, a, b in segs:
        if a in O and b in O:
            o = np.linalg.norm(O[a] - O[b]); n = np.linalg.norm(N[a] - N[b])
            t[name] = round(float(n / o), 2)
    arm_o = np.linalg.norm(O["bip_lowerArm_L"] - O["bip_upperArm_L"]) + np.linalg.norm(O["bip_hand_L"] - O["bip_lowerArm_L"])
    arm_n = np.linalg.norm(N["bip_lowerArm_L"] - N["bip_upperArm_L"]) + np.linalg.norm(N["bip_hand_L"] - N["bip_lowerArm_L"])
    t["arm_per_half_shoulder_old"] = round(float(arm_o / abs(O["bip_upperArm_L"][0])), 2)
    t["arm_per_half_shoulder_new"] = round(float(arm_n / abs(N["bip_upperArm_L"][0])), 2)
    return t


# -------------------------------------------------------------------------------------------------------- weights
def polyline_param(p, pts):
    """Nearest point of a polyline: (distance, parameter in segments: 0..len(pts)-1)."""
    best = (1e9, 0.0)
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]; ab = b - a
        t = float(np.clip(((p - a) @ ab) / max(ab @ ab, 1e-9), 0, 1))
        dist = float(np.linalg.norm(p - (a + ab * t)))
        if dist < best[0]:
            best = (dist, i + t)
    return best


def weigh(M, rest, src="MA", dst="RBody", keep_islands=None, drop_islands=None, tube=False):
    """Weights by position on the scaled model. Rigid accessories: one set of torso weights per separate island
    (guide step 3.4). Fingers as on the Demoman: every hand vertex goes to the nearest finger chains (blended between
    the two nearest), the joints blended along the chain."""
    old = bpy.data.objects.get(dst)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    s = bpy.data.objects[src]
    ob = s.copy(); ob.data = s.data.copy(); ob.name = dst; ob.data.name = dst
    bpy.context.scene.collection.objects.link(ob)
    me = ob.data
    if drop_islands:
        bm = bmesh.new(); bm.from_mesh(me); lay = bm.verts.layers.int["island"]
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v[lay] in drop_islands], context="VERTS")
        bm.to_mesh(me); bm.free(); me.update()
    n = len(me.vertices)
    co = np.zeros(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    iid = np.zeros(n, np.int32); me.attributes["island"].data.foreach_get("value", iid)
    N = {k: _np(v.translation) for k, v in rest.items()}
    f = M["f"]
    # graph over all vertices; islands that touch are linked so the distance along the surface crosses them
    adj = [[] for _ in range(n)]
    for e in me.edges:
        a, b = e.vertices; d = float(np.linalg.norm(co[a] - co[b])); adj[a].append((b, d)); adj[b].append((a, d))
    kd = KDTree(n)
    for i in range(n):
        kd.insert(Vector(co[i]), i)
    kd.balance()
    link_r = 0.012 * M["height"]
    for i in range(n):
        for _, j, d in kd.find_range(Vector(co[i]), link_r):
            if j > i and iid[j] != iid[i]:
                adj[i].append((j, d + 0.5)); adj[j].append((i, d + 0.5))

    def geo(seeds, limit):
        dist = np.full(n, 1e9); h = []
        for sidx in seeds:
            dist[sidx] = 0.0; h.append((0.0, int(sidx)))
        heapq.heapify(h)
        while h:
            d, a = heapq.heappop(h)
            if d > dist[a] or d > limit:
                continue
            for b, w in adj[a]:
                nd = d + w
                if nd < dist[b]:
                    dist[b] = nd; heapq.heappush(h, (nd, b))
        return dist
    W = [dict() for _ in range(n)]

    def put(i, name, w):
        if w > 1e-4:
            W[i][name] = W[i].get(name, 0.0) + float(w)
    stats = {}
    armw = np.zeros(n)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        S, E, Hd = N["bip_upperArm_" + side], N["bip_lowerArm_" + side], N["bip_hand_" + side]
        axis = (Hd - S) / np.linalg.norm(Hd - S)
        L_arm = float(np.linalg.norm(E - S) + np.linalg.norm(Hd - E))
        tipx = np.max(co[:, 0] * sx)
        seeds = np.where(co[:, 0] * sx > tipx - 0.03 * tipx)[0]
        g = geo(seeds, 3.0 * L_arm)
        # where the arm leaves the body: the slab along the arm line whose vertices stop spreading wide
        rad = []
        ts = np.linspace(0.0, 1.0, 26)
        proj = (co - S) @ axis
        perp = np.linalg.norm((co - S) - np.outer(proj, axis), axis=1)
        near = (co[:, 0] * sx > 0) & (g < 1e8)
        for t in ts:
            m = near & (np.abs(proj - t * L_arm) < 0.03 * L_arm)
            rad.append(float(np.percentile(perp[m], 92)) if m.sum() > 6 else 0.0)
        rad = np.array(rad)
        arm_r = float(np.median(rad[(ts > 0.45) & (ts < 0.85)]))
        t_out = 0.0
        for t, r in zip(ts, rad):
            if r <= arm_r * 1.55 and r > 0:
                t_out = float(t); break
        m = near & (np.abs(proj - t_out * L_arm) < 0.04 * L_arm) & (perp < arm_r * 1.8)
        g1 = float(np.median(g[m])) + 0.10 * L_arm if m.sum() > 3 else float(np.linalg.norm(Hd - S)) * 1.4
        g0 = g1 - 0.30 * L_arm
        # A fat forearm lying against the body (Heavy: vest hem, hip) is a bridge: the surface distance from the
        # fingertips to the belly gets short and the belly would move with the arm. Below the upper arm the walk
        # stays inside a tube round the arm line (wider at the hand), and the weight fades towards the tube's wall.
        tt = proj / L_arm
        # the arm's own radius: half its thickness front to back, read on the vertices straight in front of / behind
        # the arm line (arm_r above also counts the body's vertices in the slab and comes out far too large)
        rel = co - S
        inpl = rel - np.outer(proj, axis); inpl_xz = np.sqrt(inpl[:, 0] ** 2 + inpl[:, 2] ** 2)
        ry = []
        for t in np.linspace(0.45, 0.8, 8):
            mm = near & (np.abs(proj - t * L_arm) < 0.04 * L_arm) & (inpl_xz < 0.09 * L_arm)
            if mm.sum() > 3:
                ry.append(float(rel[mm, 1].max() - rel[mm, 1].min()) * 0.5)
        arm_t = float(np.median(ry)) * 1.15 if ry else arm_r
        arm_r_old = arm_r
        if tube:
            arm_r = arm_t
        lim = np.where(tt < 0.3, 1e9, np.where(tt < 0.82, arm_r * 1.75, arm_r * 2.4))
        allowed = perp < lim
        g_free = g
        if tube:
            dist2 = np.full(n, 1e9); hq = [(0.0, int(i)) for i in seeds if allowed[i]]
            for _, i in hq:
                dist2[i] = 0.0
            heapq.heapify(hq)
            while hq:
                d, a = heapq.heappop(hq)
                if d > dist2[a] or d > 3.0 * L_arm:
                    continue
                for b, w in adj[a]:
                    if not allowed[b]:
                        continue
                    nd = d + w
                    if nd < dist2[b]:
                        dist2[b] = nd; heapq.heappush(hq, (nd, b))
            g = dist2
        fade = np.where((tt >= 0.3) & (tt < 0.82), 1.0 - np.clip((perp - arm_r * 1.4) / (arm_r * 0.35), 0, 1), 1.0) if tube else np.ones(n)
        stats["arm_" + side] = {"t_out": round(t_out, 2), "arm_r": round(arm_r, 1), "g0": round(g0, 1), "g1": round(g1, 1),
                                "leak": int(((g_free < g1) & (g >= g1)).sum()), "arm_tube_r": round(arm_t, 1)}
        arm_r = arm_r_old
        # finger chains
        chains = {}
        for c in FINGER_CHAINS:
            names = ["bip_%s_%d_%s" % (c, i, side) for i in range(3)]
            if names[0] not in N:
                continue
            end = N.get("bip_%s_2_%s_end" % (c, side))
            if end is None:
                end = N[names[2]] + (N[names[2]] - N[names[1]])
            chains[c] = (names, [N[x] for x in names] + [end])
        hand_dir = (np.array(M["tip"]) - np.array(M["wrist"])) * np.array([sx, 1, 1]); hand_len = float(np.linalg.norm(hand_dir)); hand_dir /= hand_len
        knuckle_t = min(float((ch[1][0] - Hd) @ hand_dir) for k, ch in chains.items() if k != "thumb") if chains else hand_len * 0.5
        for i in np.where((g < g1) & (co[:, 0] * sx > 2.0))[0]:
            wa = float(1.0 - sstep(g[i], g0, g1)) * float(fade[i])
            if wa <= 0:
                continue
            armw[i] = max(armw[i], wa)
            p = co[i]
            ue = float((p - E) @ axis)
            kl = float(sstep(ue, -0.11 * L_arm, 0.11 * L_arm))
            th = float((p - Hd) @ hand_dir)
            kh = float(sstep(th, -0.18 * hand_len, 0.18 * hand_len))
            hand_w = kl * kh
            fw = {}
            if hand_w > 0 and chains:
                dists = {}
                for c, (names, pts) in chains.items():
                    dists[c] = polyline_param(p, pts)
                order = sorted(dists, key=lambda c: dists[c][0])
                c0 = order[0]; c1 = order[1] if len(order) > 1 else order[0]
                d0, d1 = dists[c0][0], dists[c1][0]
                mix = {c0: 1.0}
                if c1 != c0 and c0 != "thumb" and c1 != "thumb" and d1 < d0 * 2.2 + 1e-6:
                    k = 0.5 * float(sstep(d0 / max(d1, 1e-6), 0.45, 1.0))
                    mix = {c0: 1 - k, c1: k}
                for c, wgt in mix.items():
                    names, pts = chains[c]
                    u = dists[c][1]                      # 0..3 along the chain
                    seg0 = float(np.linalg.norm(pts[1] - pts[0]))
                    along = float((p - pts[0]) @ ((pts[1] - pts[0]) / max(seg0, 1e-6)))
                    start = float(sstep(along, -0.55 * seg0, 0.25 * seg0))   # the hand keeps what lies before the knuckle
                    if c == "thumb":
                        start *= float(1 - sstep(dists[c][0], 0.35 * hand_len, 0.55 * hand_len))
                    k1 = float(sstep(u, 0.75, 1.25)); k2 = float(sstep(u, 1.75, 2.25))
                    fw[names[0]] = fw.get(names[0], 0) + wgt * start * (1 - k1)
                    fw[names[1]] = fw.get(names[1], 0) + wgt * start * k1 * (1 - k2)
                    fw[names[2]] = fw.get(names[2], 0) + wgt * start * k1 * k2
            tot = sum(fw.values())
            put(i, "bip_hand_" + side, wa * hand_w * max(1.0 - tot, 0.0))
            for k, v in fw.items():
                put(i, k, wa * hand_w * v)
            put(i, "bip_lowerArm_" + side, wa * kl * (1 - kh)); put(i, "bip_upperArm_" + side, wa * (1 - kl))
    # head, legs, torso for what is left
    zp, z0, z1, z2, z3 = (float(N[b][2]) for b in ("bip_pelvis", "bip_spine_0", "bip_spine_1", "bip_spine_2", "bip_spine_3"))
    zn = float(N["bip_neck"][2])
    SP = [("bip_pelvis", zp), ("bip_spine_0", z0), ("bip_spine_1", z1), ("bip_spine_2", z2), ("bip_spine_3", z3)]
    crotch = (M["crotch"] or M["pelvis_h"] / 1.12) * M["K"]
    knee = float(N["bip_knee_L"][2]); foot = float(N["bip_foot_L"][2])
    hw_band = 0.035 * M["height"]

    def torso_w(z):
        if z <= SP[0][1]:
            return {SP[0][0]: 1.0}
        if z >= SP[-1][1]:
            return {SP[-1][0]: 1.0}
        for (n0, a), (n1, b) in zip(SP, SP[1:]):
            if a <= z <= b:
                k = float(sstep(z, a, b)); return {n0: 1 - k, n1: k}

    def base_w(p):
        x, y, z = p
        out = {}
        hwt = float(sstep(z, zn - hw_band * 0.4, zn + hw_band))
        if hwt > 0:
            out["bip_head"] = hwt
        rem = 1.0 - hwt
        if rem > 1e-4:
            side = "L" if x > 0 else "R"
            kleg = float((1 - sstep(z, crotch * 0.92, crotch * 1.22)) * sstep(abs(x), 0.004 * M["height"], 0.02 * M["height"]))
            if kleg > 0:
                kk = float(1 - sstep(z, knee - 0.022 * M["height"], knee + 0.022 * M["height"]))
                kf = float(1 - sstep(z, foot + 0.012 * M["height"], foot + 0.04 * M["height"]))
                out["bip_hip_" + side] = rem * kleg * (1 - kk); out["bip_knee_" + side] = rem * kleg * kk * (1 - kf); out["bip_foot_" + side] = rem * kleg * kk * kf
            for k, v in torso_w(z).items():
                out[k] = out.get(k, 0) + rem * (1 - kleg) * v
        return out
    sizes = np.bincount(iid, minlength=iid.max() + 1)
    body = int(np.argmax(sizes))
    rigid = {}
    info = []
    for k in range(len(sizes)):
        if sizes[k] == 0 or k == body or (keep_islands and k in keep_islands):
            continue
        idx = np.where(iid == k)[0]
        cen = co[idx].mean(0)
        arm_share = float((armw[idx] > 0.5).mean())
        ext = co[idx].max(0) - co[idx].min(0)
        leg_like = cen[2] < crotch and abs(cen[0]) > 0.02 * M["height"]
        # trousers that are an island of their own (Sniper: both legs in one piece, centred): by position too
        leg_like = leg_like or (sizes[k] > 150 and float(co[idx, 2].min()) < crotch * 0.7 and float(co[idx, 2].max()) > knee)
        if (arm_share > 0.6 and not (tube and sizes[k] < 200 and abs(cen[0]) < abs(float(N["bip_lowerArm_L"][0])) * 0.8)) or leg_like:
            info.append((k, int(sizes[k]), "limb")); continue         # gloves, cuffs, boots: weights by position
        if cen[2] > zn:
            rigid[k] = {"bip_head": 1.0}; info.append((k, int(sizes[k]), "head")); continue
        w = torso_w(float(cen[2]))
        top = max(w, key=w.get)
        rigid[k] = {top: 1.0}; info.append((k, int(sizes[k]), top))
    stats["islands"] = info
    for i in range(n):
        k = int(iid[i])
        if k in rigid:
            W[i] = dict(rigid[k]); continue
        rem = 1.0 - armw[i]
        if rem > 1e-4:
            for name, v in base_w(co[i]).items():
                put(i, name, rem * v)
    ob.vertex_groups.clear()
    groups = {}
    for i in range(n):
        top = sorted(W[i].items(), key=lambda kv: -kv[1])[:4]
        tot = sum(v for _, v in top)
        if tot <= 0:
            top = [("bip_pelvis", 1.0)]; tot = 1.0
        for name, v in top:
            gv = groups.get(name)
            if gv is None:
                gv = groups[name] = ob.vertex_groups.new(name=name)
            gv.add([i], v / tot, "REPLACE")
    for md in list(ob.modifiers):
        ob.modifiers.remove(md)
    md = ob.modifiers.new("Armature", "ARMATURE"); md.object = bpy.data.objects["ToyRig"]
    stats["groups"] = len(groups)
    return stats


# -------------------------------------------------------------------------------------------------------- posing
def _kids(rig):
    ch = {b.name: [] for b in rig.data.bones}
    for b in rig.data.bones:
        if b.parent:
            ch[b.parent.name].append(b.name)
    return ch


def pose_world(rig, M):
    """Sets the pose from world matrices {bone: 4x4}; parents first."""
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()

    def go(pb):
        if pb.name in M:
            pb.matrix = Matrix(np.array(M[pb.name]).tolist()); bpy.context.view_layer.update()
        for c in pb.children:
            go(c)
    for pb in rig.pose.bones:
        if pb.parent is None:
            go(pb)


def rest_pose():
    rig = bpy.data.objects["ToyRig"]
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def test_pose(rest):
    """Arm forward and bent, fingers curled, head turned, a leg forward: to look at the weights."""
    rig = bpy.data.objects["ToyRig"]; ch = _kids(rig)
    Mw = {n: _np(rest[n]) for n in rest}

    def sub(n):
        out = [n]
        for c in ch[n]:
            out += sub(c)
        return out

    def turn(n, axis, deg):
        a = np.array(axis, float); a /= np.linalg.norm(a); t = math.radians(deg)
        K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
        R = np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K
        h = Mw[n][:3, 3].copy()
        for x in sub(n):
            Mw[x][:3, :3] = R @ Mw[x][:3, :3]; Mw[x][:3, 3] = h + R @ (Mw[x][:3, 3] - h)
    X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    turn("bip_upperArm_L", Z, -70); turn("bip_lowerArm_L", Z, -60); turn("bip_upperArm_R", Y, -35)
    for fn in ("index", "middle", "ring", "pinky"):
        for j in range(3):
            n = "bip_%s_%d_L" % (fn, j)
            if n in Mw:
                axis = Mw["bip_hand_L"][:3, :3] @ np.linalg.inv(_np(rest["bip_hand_L"])[:3, :3]) @ np.array([0, 1.0, 0])
                turn(n, axis, 45)
    turn("bip_head", Z, 30); turn("bip_head", X, -12); turn("bip_hip_L", X, -40); turn("bip_knee_L", X, 35); turn("bip_spine_1", X, 10)
    pose_world(rig, Mw)


# ------------------------------------------------------------------------------------------------------- rig step
def rig(cls, pelvis_h=None, neck_h=None, drop_islands=None, overrides=None, render=True, tube=False):
    arm = bpy.data.objects["ToyArm"]; pa = bpy.data.objects["PA"]
    M = measure(pelvis_h, neck_h)
    if overrides:
        M.update(overrides)
    setP("M", M)
    old = bpy.data.objects.get("MA")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    ma = pa.copy(); ma.data = pa.data.copy(); ma.name = "MA"; ma.data.name = "MA"
    bpy.context.scene.collection.objects.link(ma)
    n = len(ma.data.vertices)
    co = np.zeros(n * 3); ma.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    co = (co - np.array([M["xc"], 0.0, M["zmin"]])) * M["K"]
    ma.data.vertices.foreach_set("co", co.ravel()); ma.data.update()
    rest = build_rest(arm, M)
    rigob, err = build_rig(arm, rest)
    bpy.app.driver_namespace["rest"] = rest
    table = ratio_table(arm, rest, M)
    setP("ratios", table)
    st = weigh(M, rest, drop_islands=drop_islands, tube=tube)
    out = {"M": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in M.items() if k not in ("old",)}, "ratios": table, "rig_err": err, "weights": st}
    if render:
        Hh = M["height"]
        test_pose(rest)
        views = [((0, 0, Hh * 0.5), 0, 4, Hh * 1.15), ((0, 0, Hh * 0.5), -60, 12, Hh * 1.15), ((0, 0, Hh * 0.5), 160, 10, Hh * 1.15)]
        rest_pose_views = [((0, 0, Hh * 0.5), 0, 0, Hh * 1.15), ((0, 0, Hh * 0.5), 90, 0, Hh * 1.15), ((0, 0, Hh * 0.5), 180, 0, Hh * 1.15)]
        a = shot_sheet("%s_pose" % cls.lower(), views, ["RBody"], res=420)
        rest_pose()
        out["sheet_pose"] = a
        out["sheet_rest"] = joints_sheet(cls, rest, M)
    bpy.ops.wm.save_mainfile()
    return out


def joints_sheet(cls, rest, M):
    """Front / side / back of the rest model with the joints drawn as small spheres (to check the rig by eye)."""
    name = "MJoints"
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    bm = bmesh.new()
    r = M["height"] * 0.012
    for b in ("bip_pelvis", "bip_spine_0", "bip_spine_1", "bip_spine_2", "bip_spine_3", "bip_neck", "bip_head", "bip_upperArm_L", "bip_lowerArm_L", "bip_hand_L",
              "bip_upperArm_R", "bip_lowerArm_R", "bip_hand_R", "bip_hip_L", "bip_knee_L", "bip_foot_L", "bip_hip_R", "bip_knee_R", "bip_foot_R", "bip_index_0_L", "bip_middle_2_L"):
        if b in rest:
            for sign in (-1, 1):   # in front of and behind the body, so it shows from the front and from the side
                mat = Matrix.Translation(rest[b].translation)
                bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r, matrix=mat)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    ob.show_in_front = True
    Hh = M["height"]
    sc = bpy.context.scene
    sc.display.shading.show_xray = True; sc.display.shading.xray_alpha = 0.35
    out = shot_sheet("%s_rest" % cls.lower(), [((0, 0, Hh * 0.5), 0, 0, Hh * 1.15), ((0, 0, Hh * 0.5), 90, 0, Hh * 1.15), ((0, 0, Hh * 0.5), 180, 0, Hh * 1.15)], ["MA", name], res=420)
    sc.display.shading.show_xray = False
    return out


# ------------------------------------------------------------------------------------------- parts from the old model
def add_original_part(old_mesh, part="ToyTank", bone="bip_spine_2", sx=None, sz=None, embed=None, center_x=True, z0=None):
    """A piece of the ORIGINAL model (the Pyro's / Medic's air tank) scaled onto the toy's back, rigid on one bone.
    It is exported as its own part and takes the old renderer's materials in Unity (BuildRig materialsFrom)."""
    M = P("M"); rest = bpy.app.driver_namespace["rest"]
    src = bpy.data.objects[old_mesh]
    G = Matrix(P("G"))
    arm = bpy.data.objects["ToyArm"]
    name = "R" + part[3:]
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    ob = bpy.data.objects.new(name, src.data.copy()); bpy.context.scene.collection.objects.link(ob)
    # vertices in the old armature's rest space -> upright
    co = np.array([(G @ v.co)[:] for v in src.data.vertices])
    body = bpy.data.objects["RBody"]
    bco = np.array([v.co[:] for v in body.data.vertices])
    sx = sx or 1.3 * M["f"]; sz = sz or 0.63 * M["spine"]
    cx = (co[:, 0].min() + co[:, 0].max()) / 2 if center_x else 0.0
    zp = float(rest["bip_pelvis"].translation.z); zs0 = float(rest["bip_spine_0"].translation.z)
    zb = z0 if z0 is not None else zp + 0.35 * (zs0 - zp)
    c2 = np.empty_like(co)
    c2[:, 0] = (co[:, 0] - cx) * sx
    c2[:, 2] = (co[:, 2] - co[:, 2].min()) * sz + zb
    c2[:, 1] = (co[:, 1] - co[:, 1].min()) * sx
    # against the back: the smallest gap to the body's back over the part's height
    half = max(abs(c2[:, 0].min()), abs(c2[:, 0].max())) * 0.6
    gap = 1e9
    for z in np.arange(c2[:, 2].min(), c2[:, 2].max(), M["height"] * 0.02):
        t = (c2[:, 2] >= z) & (c2[:, 2] < z + M["height"] * 0.02)
        b = (bco[:, 2] >= z) & (bco[:, 2] < z + M["height"] * 0.02) & (np.abs(bco[:, 0]) < half)
        if t.any() and b.any():
            gap = min(gap, float(c2[t, 1].min() - bco[b, 1].max()))
    embed = M["height"] * 0.012 if embed is None else embed
    c2[:, 1] -= gap + embed
    ob.data.vertices.foreach_set("co", c2.ravel()); ob.data.update()
    for g_ in list(ob.vertex_groups):
        ob.vertex_groups.remove(g_)
    vg = ob.vertex_groups.new(name=bone); vg.add(list(range(len(co))), 1.0, "REPLACE")
    md = ob.modifiers.new("Armature", "ARMATURE"); md.object = bpy.data.objects["ToyRig"]
    parts = P("extra_parts", {}); parts[part] = {"object": name, "old_mesh": old_mesh}; setP("extra_parts", parts)
    bpy.ops.wm.save_mainfile()
    return {"bbox": [c2.min(0).round(1).tolist(), c2.max(0).round(1).tolist()], "tris": len(ob.data.polygons)}


# ----------------------------------------------------------------------------------------------------------- bake
def import_clips(cls):
    files = sorted(glob.glob(os.path.join(ROOT, "Assets", "Models", "Classes", cls, "TPS", "Animation_%s_*.fbx" % cls)))
    have = {o.get("clip_file") for o in bpy.data.objects if o.type == "ARMATURE"}
    out = {}
    for f in files:
        tag = os.path.basename(f)[len("Animation_%s_" % cls):-4]
        if tag in have:
            continue
        before = set(bpy.data.objects); ba = set(bpy.data.actions)
        bpy.ops.import_scene.fbx(filepath=f, use_anim=True, automatic_bone_orientation=False)
        new = [o for o in bpy.data.objects if o not in before]
        arms = [o for o in new if o.type == "ARMATURE"]
        for o in new:
            if o.type != "ARMATURE":
                bpy.data.objects.remove(o, do_unlink=True)
        if not arms:
            continue
        arms[0]["clip_file"] = tag
        for a in bpy.data.actions:
            if a not in ba:
                a.use_fake_user = True
        out[tag] = len([a for a in bpy.data.actions if a not in ba])
    return out


def takes_of(arm_ob):
    pre = arm_ob.name + "|"
    seen = {}
    for a in sorted(bpy.data.actions, key=lambda a: a.name):
        if a.name.startswith(pre):
            seen.setdefault(a.name.split("|")[-1], a)
    return seen


def hand_on_gun(anim, action):
    """(mean, spread) of the left knuckles' distance from the grip bone over the clip: a hand that holds the gun keeps it."""
    g = rt()
    g["set_action"](anim, action)
    f0, f1 = int(action.frame_range[0]), int(action.frame_range[1])
    ds = []
    for fr in range(f0, f1 + 1, max(1, (f1 - f0) // 12)):
        bpy.context.scene.frame_set(fr)
        k = np.mean([_np(anim.pose.bones[x % "L"].matrix)[:3, 3] for x in g["FINGERS_OLD"]], axis=0)
        ds.append(float(np.linalg.norm(k - _np(anim.pose.bones["weapon_bone"].matrix)[:3, 3])))
    return float(np.mean(ds)), float(np.max(ds) - np.min(ds))


def make_hose(g, rest, GUN, attach, out1=(-28.0, 14.0, -26.0), out2=(-40.0, 16.0, -22.0)):
    """Medigun hose (guide 10): joint_hose01-05 hang off weapon_bone_L, which Unity scales with the gun, so the old
    chain comes out GUN times too long. The chain runs from the hose's place on the gun round the right side to
    'attach' (model space at rest, carried by bip_spine_2) as a cubic Bezier; positions are written divided by GUN
    about weapon_bone_L because that scale multiplies them again."""
    S2 = np.array(rest["bip_spine_2"], dtype=float)
    inv = S2[:3, :3].T
    b_loc = inv @ (np.array(attach) - S2[:3, 3]); c1 = inv @ np.array(out1); c2 = inv @ np.array(out2)
    names = ["joint_hose0%d" % i for i in range(1, 6)]

    def post(O, R, pos):
        if "joint_hose01" not in O or "weapon_bone" not in O or "weapon_bone_L" not in pos:
            return
        Ro = O["weapon_bone"][:3, :3]; Ro = Ro / np.linalg.norm(Ro, axis=0)
        d = Ro.T @ (O["joint_hose01"][:3, 3] - O["weapon_bone"][:3, 3])
        S = pos["weapon_bone"] + R["weapon_bone"] @ d * GUN
        Rs = R["bip_spine_2"]; B = pos["bip_spine_2"] + Rs @ b_loc
        C1 = S + Rs @ c1; C2 = B + Rs @ c2
        wl = pos["weapon_bone_L"]
        for i, n in enumerate(names):
            t = i / 4.0; u = 1 - t
            q = u * u * u * S + 3 * u * u * t * C1 + 3 * u * t * t * C2 + t * t * t * B
            tan = 3 * u * u * (C1 - S) + 6 * u * t * (C2 - C1) + 3 * t * t * (B - C2)
            R[n] = g["_from_to"](R[n][:, 0], tan) @ R[n]
            pos[n] = wl + (q - wl) / GUN
    return post


def bake(cls, gun_scale=None, posture=None, only_plan=False, left_gun_tags=(), hose_attach=None, only=None, stand_post=None,
         stand_prefix=("stand_", "selectionmenu")):
    """only: lower-case take prefixes to bake again, every other clip is kept from the existing .clips.bin.
    stand_post: bake_clip post hook for the takes that stand in place (stand_prefix), e.g. toy_fix.stand_post(rest)."""
    g = rt()
    rig = bpy.data.objects["ToyRig"]; rest = bpy.app.driver_namespace.get("rest")
    M = P("M")
    if rest is None:
        rest = build_rest(bpy.data.objects["ToyArm"], M); bpy.app.driver_namespace["rest"] = rest
    rest_pose()
    imported = import_clips(cls)
    arms = {o.get("clip_file"): o for o in bpy.data.objects if o.type == "ARMATURE" and o.get("clip_file")}
    for o in arms.values():
        o.hide_set(False); o.hide_viewport = False
    ctrl = {}
    cj = os.path.join(EXPORT, "controllers.json")
    if os.path.exists(cj):
        ctrl = json.load(open(cj)).get(cls, {})
    additive = {x.lower() for x in ctrl.get("additive", [])}       # the .anim copies differ in case from the FBX takes
    used = list(ctrl.get("used", []))
    old_h = M["old"]["height"]
    root_scale = old_h * 1.164 / M["height"]
    gun_scale = gun_scale or round(1.38 * M["f"], 1)
    setP("root_scale", root_scale); setP("gun_scale", gun_scale)
    # two-handed by tag: does the left hand keep its distance to the grip on the stand clip?
    holds = {}
    order = sorted(arms, key=lambda t: (0 if t == "PRIMARY" else 1 if t == "SECONDARY" else 2, t))
    for tag in order:
        tk = takes_of(arms[tag])
        for key in ("stand_" + tag, "stand_" + tag.replace("MELE", "MELEE"), "stand_" + tag.upper()):
            if key in tk:
                mean, spread = hand_on_gun(arms[tag], tk[key])
                run = next((tk[k] for k in tk if k.startswith("a_runN_")), None)
                spread_run = hand_on_gun(arms[tag], run)[1] if run else 0.0
                holds[tag] = {"hold": round(float(g["hold_distance"](arms[tag], tk[key])), 1), "mean": round(mean, 1), "spread": round(spread, 2), "spread_run": round(spread_run, 2),
                              "two": bool(spread < 1.5 and spread_run < 2.5 and mean < 45)}
                break
    jobs, seen = [], set()
    for tag in order:
        o = arms[tag]
        for tk, a in takes_of(o).items():
            if tk in seen or tk.startswith(("ref", "ragdoll")) or tk == "melee_raw":
                continue
            seen.add(tk)
            if additive:
                add = tk.lower() in additive
            else:
                add = tk.startswith(("jumpland_", "AttackStand_", "ReloadStand_", "armslayer_", "bodylayer_", "layer_reload", "layer_fire", "layer_gesture"))
            two, hold = False, 0.0
            if not add:
                h = holds.get(tag)
                if h and h["two"]:
                    two, hold = True, h["hold"]
                if tk.lower().startswith("selectionmenu"):
                    # the menu clip shows one of the weapons: two-handed when the left hand stays on the grip
                    # (Raising this to 4.0 so that a clip whose hand RE-GRIPS counts as two-handed was tried on the
                    # Heavy's selectionMenu_Anim01: the gun is then pulled about and jumps 23 units in one frame.
                    # Such a clip stays one-handed here and gets toy_fix.attach_left_hand afterwards.)
                    mean, spread = hand_on_gun(o, a)
                    two = bool(spread < 1.5 and mean < 45); hold = round(float(g["hold_distance"](o, a)), 1) if two else 0.0
            jobs.append((o.name, a.name, tk, add, two, hold))
    plan = {"imported": imported, "holds": holds, "jobs": len(jobs), "additive": sorted(t[2] for t in jobs if t[3]), "gun_scale": gun_scale, "root_scale": root_scale,
            "two_handed": sorted(t[2] for t in jobs if t[4])[:60]}
    setP("bake_plan", {k: v for k, v in plan.items() if k != "two_handed"})
    if only_plan:
        return plan
    f = M["f"]
    k = f / 1.7
    zp = float(rest["bip_pelvis"].translation.z); zn = float(rest["bip_neck"].translation.z)
    torso = g["torso_profile"]([bpy.data.objects["RBody"]], z0=zp + 2.0, z1=zn - 3.0, dz=6.0)
    BASE = os.path.join(EXPORT, "ToyN%sRig" % cls)
    LOG = BASE + ".bake.log"
    hose_post = make_hose(g, rest, gun_scale, hose_attach) if hose_attach is not None else None
    state = {"i": 0, "clips": {}, "stats": {}, "t0": time.time()}
    if only:
        idx0 = json.load(open(BASE + ".clips.json")); nb0 = len(idx0["bones"])
        with open(BASE + ".clips.bin", "rb") as fh:      # not np.fromfile: the write at the end then failed (Errno 22)
            raw0 = np.frombuffer(fh.read(), dtype="<f4")
        for c in idx0["clips"]:
            state["clips"][c["name"]] = raw0[c["offset"]:c["offset"] + c["frames"] * nb0 * 12].reshape(c["frames"], nb0, 12).copy()
        if os.path.exists(BASE + ".bake_stats.json"):
            state["stats"] = json.load(open(BASE + ".bake_stats.json"))
        all_jobs = jobs
        jobs = [j for j in jobs if j[2].lower().startswith(tuple(only))]
    else:
        all_jobs = jobs
    open(LOG, "w").write("start %d jobs\n" % len(jobs))
    post = posture or g["POSTURE"]

    def tick():
        try:
            t = time.time()
            while state["i"] < len(jobs) and time.time() - t < 4.0:
                on, an, tk, add, two, hold = jobs[state["i"]]
                lg = bpy.data.objects[on].get("clip_file") in left_gun_tags
                hook = hose_post if lg else None
                if stand_post is not None and not add and tk.lower().startswith(stand_prefix):
                    hook = stand_post if hook is None else (lambda O, R, pos, a_=hook, b_=stand_post: (a_(O, R, pos), b_(O, R, pos)))
                fr, st = g["bake_clip"](bpy.data.objects[on], bpy.data.actions[an], rig, rest, gun_scale, two_handed=two, hold=hold, lift=2.0, posture=post,
                                        additive=add, torso=torso, arm_radius=(10.0 * k, 9.0 * k, 8.5 * k, 7.0 * k), max_push=(16.0 * k, 18.0 * k), max_gun=6.0 * k,
                                        left_gun=lg, post=hook)
                state["clips"][tk] = fr; st["additive"] = add; st["two"] = two; state["stats"][tk] = st
                state["i"] += 1
            open(LOG, "a").write("%d/%d %.0fs\n" % (state["i"], len(jobs), time.time() - state["t0"]))
            if state["i"] >= len(jobs):
                # a take the controller uses but no FBX has (Demoman: a_jumpfloat_PRIMARY): the same take of another weapon set
                have = {k2.lower(): k2 for k2 in state["clips"]}
                alias = {}
                for u in used:
                    if u.lower() in have:
                        continue
                    for a_, b_ in (("PRIMARY", "SECONDARY"), ("SECONDARY", "PRIMARY"), ("MELEE", "SECONDARY"), ("PRIMARY", "MELEE")):
                        cand = u.replace(a_, b_)
                        if cand != u and cand.lower() in have:
                            state["clips"][u] = state["clips"][have[cand.lower()]]; alias[u] = have[cand.lower()]; break
                state["alias"] = alias
                open(LOG, "a").write("alias %s\n" % json.dumps(alias))
                for attempt in range(8):          # a handle of ours not collected yet makes the open fail (Errno 22)
                    gc.collect()
                    try:
                        g["write_clips"](BASE, g["export_bones"](rig), state["clips"]); break
                    except OSError:
                        if attempt == 7:
                            raise
                        time.sleep(1.0)
                idx = json.load(open(BASE + ".clips.json")); idx["additive"] = [j[2] for j in all_jobs if j[3]]; idx["gun_scale"] = gun_scale
                json.dump(idx, open(BASE + ".clips.json", "w"))
                json.dump({k2: {a: (b if isinstance(b, bool) else float(b)) for a, b in v.items()} for k2, v in state["stats"].items()}, open(BASE + ".bake_stats.json", "w"))
                open(LOG, "a").write("DONE\n"); return None
            return 0.05
        except Exception:
            open(LOG, "a").write("ERROR\n" + traceback.format_exc()); return None
    bpy.app.timers.register(tick, first_interval=0.2)
    bpy.app.driver_namespace["bake_state"] = state
    return plan


# --------------------------------------------------------------------------------------------------------- finish
def smoothness(cls):
    BASE = os.path.join(EXPORT, "ToyN%sRig" % cls)
    idx = json.load(open(BASE + ".clips.json")); nb = len(idx["bones"])
    raw = np.frombuffer(open(BASE + ".clips.bin", "rb").read(), dtype="<f4"); bi = {b: i for i, b in enumerate(idx["bones"])}
    add = set(idx["additive"])
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE" and o.get("clip_file")]
    out = []
    for c in idx["clips"]:
        if c["name"] in add or c["frames"] < 3:
            continue
        fr = raw[c["offset"]:c["offset"] + c["frames"] * nb * 12].reshape(c["frames"], nb, 3, 4)
        p = fr[:, bi["bip_pelvis"], :, 3].astype(float)
        a_new = float(np.linalg.norm(p[2:] - 2 * p[1:-1] + p[:-2], axis=1).max())
        a_old = None
        for o in arms:
            acts = [a for a in bpy.data.actions if a.name.startswith(o.name + "|") and a.name.endswith("|" + c["name"])]
            if acts:
                o.animation_data.action = acts[0]; pts = []
                for f in range(int(acts[0].frame_range[0]), int(acts[0].frame_range[1]) + 1):
                    bpy.context.scene.frame_set(f); pts.append(list(o.pose.bones["bip_pelvis"].matrix.translation))
                q = np.array(pts)
                a_old = float(np.linalg.norm(q[2:] - 2 * q[1:-1] + q[:-2], axis=1).max()) if len(q) > 2 else 0.0
                break
        if a_old is not None:
            out.append((round(a_new / max(a_old, 0.05), 1), c["name"], round(a_new, 1), round(a_old, 1)))   # ratio, take, new, old (units / frame^2)
    out.sort(reverse=True)
    return {"median": float(np.median([x[0] for x in out])) if out else None, "worst": out[:4]}


def stance(cls, take="stand_PRIMARY"):
    """Numbers for 'does the bottom stick out': on the stand clip, how far the pelvis sits behind the middle of the
    feet (units and % of the height), the torso's forward lean and the thigh's, against the old clip."""
    BASE = os.path.join(EXPORT, "ToyN%sRig" % cls)
    idx = json.load(open(BASE + ".clips.json")); nb = len(idx["bones"])
    c = next((x for x in idx["clips"] if x["name"] == take), None)
    if c is None:
        return None
    raw = np.fromfile(BASE + ".clips.bin", dtype="<f4", count=nb * 12, offset=(c["offset"] + (c["frames"] // 2) * nb * 12) * 4).reshape(nb, 3, 4).astype(float)
    bi = {b: i for i, b in enumerate(idx["bones"])}
    rest = bpy.app.driver_namespace["rest"]; M = P("M")
    W = None
    for o in bpy.data.objects:
        if o.type == "ARMATURE" and o.get("clip_file") and any(a.name.startswith(o.name + "|") and a.name.endswith("|" + take) for a in bpy.data.actions):
            W = _np(o.matrix_world); break
    U = (lambda n: W[:3, :3] @ raw[bi[n]][:, 3] + W[:3, 3]) if W is not None else (lambda n: raw[bi[n]][:, 3])
    Rm = (lambda n: W[:3, :3] @ raw[bi[n]][:, :3]) if W is not None else (lambda n: raw[bi[n]][:, :3])
    feet = (U("bip_foot_L") + U("bip_foot_R")) / 2
    pel = U("bip_pelvis")
    # facing = the pelvis' own forward (rest forward is -y)
    D = Rm("bip_pelvis") @ _np(rest["bip_pelvis"])[:3, :3].T
    fwd = D @ np.array([0, -1.0, 0]); fwd[2] = 0; fwd /= max(np.linalg.norm(fwd), 1e-6)
    back = float(-(pel - feet) @ fwd)
    rest_back = float(-(_np(rest["bip_pelvis"].translation) - (_np(rest["bip_foot_L"].translation) + _np(rest["bip_foot_R"].translation)) / 2) @ np.array([0, -1.0, 0]))

    def lean(n):
        Dn = Rm(n) @ _np(rest[n])[:3, :3].T
        up = Dn @ np.array([0, 0, 1.0])
        return round(math.degrees(math.atan2(float(up @ fwd), float(up[2]))), 1)
    return {"pelvis_behind_feet": round(back - rest_back, 1), "percent_of_height": round((back - rest_back) / M["height"] * 100, 1),
            "lean_spine_2": lean("bip_spine_2"), "lean_pelvis": lean("bip_pelvis"), "thigh_L": lean("bip_hip_L"), "thigh_R": lean("bip_hip_R")}


def make_lod(tris=7000):
    src = bpy.data.objects["RBody"]
    old = bpy.data.objects.get("RBodyLod")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    lod = src.copy(); lod.data = src.data.copy(); lod.name = "RBodyLod"; lod.data.name = "RBodyLod"
    bpy.context.scene.collection.objects.link(lod)
    md = lod.modifiers.new("Dec", "DECIMATE"); md.decimate_type = "COLLAPSE"; md.ratio = float(tris) / len(src.data.polygons); md.use_collapse_triangulate = True
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = lod; lod.select_set(True)
    bpy.ops.object.modifier_move_to_index(modifier="Dec", index=0); bpy.ops.object.modifier_apply(modifier="Dec")
    return len(lod.data.polygons)


def textures(cls, keep_bones=("bip_head",), hue=(0.93, 0.04), sat=0.5, extra_keep_islands=(), skin_guard=True, keep_rigid=True, cloth_value=0.0, tex_name=None):
    """Toy<..>_red.png = the Meshy texture; _blue.png = its reds turned blue outside the UV of the head (skin, lips)
    and of the rigid accessories."""
    ob = bpy.data.objects["RBody"]; me = ob.data
    mat = me.materials[0]
    imgs = [n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and not any(k in n.image.name.lower() for k in ("metal", "normal", "rough"))]
    im = imgs[0]; S = im.size[0]
    px = np.array(im.pixels[:], dtype=np.float32).reshape(S, S, 4)
    names = [g.name for g in ob.vertex_groups]
    kb = {i for i, nme in enumerate(names) if nme in keep_bones}
    n = len(me.vertices)
    iid = np.zeros(n, np.int32); me.attributes["island"].data.foreach_get("value", iid)
    sizes = np.bincount(iid); body = int(np.argmax(sizes))
    vkeep = np.zeros(n, bool)
    for v in me.vertices:
        w = sum(g.weight for g in v.groups if g.group in kb)
        rig1 = keep_rigid and len(v.groups) == 1 and v.groups[0].weight > 0.999 and iid[v.index] != body      # rigid accessory
        vkeep[v.index] = w > 0.5 or rig1 or iid[v.index] in extra_keep_islands
    uv = np.array([d.uv[:] for d in me.uv_layers.active.data])

    def raster(face_ok, pad=0.15):
        mask = np.zeros((S, S), bool)
        for p in me.polygons:
            if not face_ok(p):
                continue
            t = uv[list(p.loop_indices)[:3]] * S
            if np.ptp(t, axis=0).max() > 110:
                continue
            x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 2, 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 3, S)
            if x1 <= x0 or y1 <= y0:
                continue
            xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5); a, b, c = t
            den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(den) < 1e-9:
                continue
            l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / den; l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / den; l3 = 1 - l1 - l2
            mask[y0:y1, x0:x1] |= (l1 >= -pad) & (l2 >= -pad) & (l3 >= -pad)
        return mask
    keep = raster(lambda p: vkeep[list(p.vertices)].any() if cloth_value > 0 else vkeep[list(p.vertices)].all())
    cloth = None
    if cloth_value > 0:
        # Only the team's cloth changes colour: faces that are BRIGHT red at two of their corners at least. Dark
        # red-brown leather (a vest, a collar's lining, boots) has the same hue and went blue in patches without this.
        lv = np.zeros(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv)
        xi = np.clip((uv[:, 0] * S).astype(int), 0, S - 1); yi = np.clip((uv[:, 1] * S).astype(int), 0, S - 1)
        lc = px[yi, xi, :3]
        lmx = lc.max(-1); lmn = lc.min(-1); ld = lmx - lmn; lsa = np.where(lmx > 1e-5, ld / np.maximum(lmx, 1e-5), 0); ldd = np.maximum(ld, 1e-6)
        lh = np.where(lmx == lc[:, 0], ((lc[:, 1] - lc[:, 2]) / ldd) % 6, np.where(lmx == lc[:, 1], (lc[:, 2] - lc[:, 0]) / ldd + 2, (lc[:, 0] - lc[:, 1]) / ldd + 4)) / 6.0
        lred = ((lh > hue[0]) | (lh < hue[1])) & (lsa > sat) & (lmx > cloth_value)
        cand = [p for p in me.polygons if lred[list(p.loop_indices)].sum() >= 2]   # (all three left a badge's red star and border slivers red)
        # ... in patches of some size: Meshy leaves specks of stray red on hidden faces (inside a collar, under a beard)
        par = {}

        def find(x):
            while par.setdefault(x, x) != x:
                par[x] = par[par[x]]; x = par[x]
            return x
        for p in cand:
            vs = list(p.vertices)
            for v in vs[1:]:
                par[find(v)] = find(vs[0])
        area = {}
        for p in cand:
            r_ = find(p.vertices[0]); area[r_] = area.get(r_, 0.0) + p.area
        tot = sum(area.values()) or 1.0
        big = {r_ for r_, a_ in area.items() if a_ >= 0.004 * tot}
        ok_faces = {p.index for p in cand if find(p.vertices[0]) in big}
        cloth = raster(lambda p: p.index in ok_faces, pad=0.05)
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    mx = px[..., :3].max(-1); mn = px[..., :3].min(-1); d = mx - mn
    sa = np.where(mx > 1e-5, d / np.maximum(mx, 1e-5), 0); dd = np.maximum(d, 1e-6)
    h = np.where(mx == r, ((g - b) / dd) % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) / 6.0
    # bare skin (arms, hands) is a warm colour too: its hue is read on the head and the reds stop short of it
    hs = np.where(h > 0.5, h - 1, h)
    skin = keep & (mx > 0.45) & (sa > 0.22) & (sa < 0.78) & (hs > 0.0) & (hs < 0.10)
    hue_hi = hue[1]; skin_h = None
    if skin_guard and skin.sum() > 3000:
        skin_h = float(np.median(hs[skin]))
        hue_hi = min(hue_hi, skin_h - 0.02)
    red = ((h > hue[0]) | (h < hue_hi)) & (sa > sat) & (mx > 0.06) & ~keep
    if cloth is not None:
        # + the cloth's own deep shadows (under a pouch, in a fold): crimson and strongly saturated at any brightness.
        # Leather and dark skin are browner (hue towards orange) or greyer.
        deep = ((h > 0.945) | (h < 0.008)) & (sa > 0.72)
        nearc = cloth.copy()                   # ... and only next to the cloth in the texture (8 texels)
        for _ in range(8):
            g2 = nearc.copy()
            g2[1:, :] |= nearc[:-1, :]; g2[:-1, :] |= nearc[1:, :]; g2[:, 1:] |= nearc[:, :-1]; g2[:, :-1] |= nearc[:, 1:]
            nearc = g2
        red &= cloth | (deep & nearc)
    h2 = 0.6 + np.where(h > 0.5, h - 1, h) * 0.5

    def hsv2rgb(h, s, v):
        i = np.floor(h * 6).astype(int) % 6; f = h * 6 - np.floor(h * 6); p = v * (1 - s); q = v * (1 - f * s); t = v * (1 - (1 - f) * s)
        return np.choose(i, [v, q, p, p, t, v]), np.choose(i, [t, v, v, q, p, p]), np.choose(i, [p, p, t, v, v, q])
    R, G_, B = hsv2rgb(h2, sa * 0.9, mx)
    out = px.copy(); out[..., 0] = np.where(red, R, r); out[..., 1] = np.where(red, G_, g); out[..., 2] = np.where(red, B, b)
    base = tex_name or P("tex_name", "ToyN%s" % cls)      # a new name when Unity holds the old PNGs mapped (write fails)
    setP("tex_name", base)
    for nm, arr in ((base + "_red", px), (base + "_blue", out)):
        if nm in bpy.data.images:
            bpy.data.images.remove(bpy.data.images[nm])
        a = arr.copy(); a[..., 3] = 1
        o = bpy.data.images.new(nm, S, S, alpha=False); o.pixels.foreach_set(a.ravel()); o.filepath_raw = os.path.join(TEX_DIR, nm + ".png"); o.file_format = "PNG"; o.save()
    setP("tex_node_image", im.name)
    return {"size": S, "red_px": int(red.sum()), "keep_px": int(keep.sum()), "skin_hue": skin_h, "hue_hi": hue_hi}


def export(cls, body_elements=None):
    """Writes ToyN<Class>Rig.json (+ tuning, build settings). Clips are raw (the clip armature's space); Unity finds the
    turn that brings them into the rest space by itself (BuildRig: clip space candidates)."""
    gc.collect()      # json.dump(open(...)) below leaves handles to the garbage collector; a second export in the
    #                   same Blender session then failed to open the same files ("[Errno 22] Invalid argument")
    g = {"__name__": "toy_pipeline_m"}
    exec(compile(open(os.path.join(CHAR, "toy_pipeline.py"), encoding="utf-8").read(), "toy_pipeline.py", "exec"), g)
    arm = bpy.data.objects["ToyArm"]; rig = bpy.data.objects["ToyRig"]
    rest = bpy.app.driver_namespace.get("rest") or build_rest(arm, P("M"))
    rest_pose()
    G = Matrix(P("G")); Gi = G.inverted()
    BASE = os.path.join(EXPORT, "ToyN%sRig" % cls)
    # no LOD for a body only seen in matches (the Hale boss: one mesh)
    parts = [(o, p) for o, p in (("RBody", "ToyBody"), ("RBodyLod", "ToyBodyLod")) if o in bpy.data.objects]
    extra = P("extra_parts", {})
    for part, info in extra.items():
        parts.append((info["object"], part))
    raw_out = "%s.raw%d.json" % (BASE, int(time.time() * 1000) % 100000)
    # triangles only (BuildMesh reads the index list three by three): a decimated LOD can keep a quad, a filled hole
    # too. Triangulating keeps the vertices and their order, so the face shapes stay valid.
    for obj_name, _part in parts:
        me_ = bpy.data.objects[obj_name].data
        if any(len(pl.vertices) != 3 for pl in me_.polygons):
            bm_ = bmesh.new(); bm_.from_mesh(me_)
            bmesh.ops.triangulate(bm_, faces=[f for f in bm_.faces if len(f.verts) != 3])
            bm_.to_mesh(me_); bm_.free(); me_.update()
    # face shapes (toy_fix.face_shapes): deltas per vertex of RBody, valid while RBody keeps its vertex count
    shapes = None
    sj = BASE + ".shapes.json"
    if os.path.exists(sj):
        with open(sj) as fh:
            sd = json.load(fh)
        if sd.get("verts") == len(bpy.data.objects["RBody"].data.vertices):
            shapes = {"ToyBody": {nm: {int(i): v for i, v in dl.items()} for nm, dl in sd["shapes"].items()}}
    stats = g["export_toy"](arm, {b.name: G @ b.matrix_local for b in arm.data.bones}, {}, {}, parts, raw_out, shapes=shapes)
    stats["shapes"] = sorted(shapes["ToyBody"]) if shapes else []
    with open(raw_out) as fh:
        d = json.load(fh)
    os.remove(raw_out)
    flat = lambda m: [round(float(x), 6) for r in m for x in r]
    d["rig_rest"] = {b.name: flat(Gi @ rest[b.name]) for b in arm.data.bones}
    d["old_rest"] = {b.name: flat(b.matrix_local) for b in arm.data.bones}
    d["parents"] = {b.name: (b.parent.name if b.parent else "") for b in arm.data.bones}
    d["root_scale"] = P("root_scale"); d["gun_scale"] = P("gun_scale")
    # check: the old skeleton's raw pose on the first frame of a stand clip
    chk = None
    for o in bpy.data.objects:
        if o.type == "ARMATURE" and o.get("clip_file"):
            for a in bpy.data.actions:
                if a.name.startswith(o.name + "|") and a.name.split("|")[-1] in ("stand_PRIMARY", "stand_SECONDARY", "stand_MELEE"):
                    chk = (o, a); break
        if chk:
            break
    if chk:
        o, a = chk
        rt()["set_action"](o, a); bpy.context.scene.frame_set(int(a.frame_range[0])); bpy.context.view_layer.update()
        d["check_clip"] = a.name.split("|")[-1]
        d["check_old"] = {n: flat(o.pose.bones[n].matrix) for n in ("bip_pelvis", "bip_spine_3", "bip_head", "bip_hand_L", "bip_hand_R", "bip_foot_L")}
    write_json(BASE + ".json", d)
    write_json(BASE + ".tuning.json", {"pelvisLevel": 0, "waistRelax": 0, "upperBackKeep": 0, "neckRelax": 0, "headUpright": 0})
    build = {"class": cls, "rig": "ToyN%sRig" % cls, "texture": P("tex_name", "ToyN%s" % cls), "bodyElementParts": body_elements or [],
             "materialsFrom": {part: info["old_mesh"] for part, info in extra.items()}}
    write_json(BASE + ".build.json", build)
    return stats


def finish(cls, body_elements=None, lod_tris=7000, tex_kw=None):
    out = {}
    rest_pose()
    out["smooth"] = smoothness(cls)
    out["stance"] = {t: stance(cls, t) for t in ("stand_PRIMARY", "stand_SECONDARY", "stand_MELEE")}
    out["lod"] = make_lod(lod_tris)
    out["tex"] = textures(cls, **(tex_kw or {}))
    out["export"] = export(cls, body_elements)
    st = json.load(open(os.path.join(EXPORT, "ToyN%sRig.bake_stats.json" % cls)))
    out["pull_top"] = sorted(((round(v["pull_max"], 1), k) for k, v in st.items()), reverse=True)[:3]
    out["left_miss"] = round(max(v["left_miss_max"] for v in st.values()), 2)
    notes = {"class": cls, "glb": P("glb"), "G": P("G_name"), "M": P("M"), "ratios": P("ratios"), "bake_plan": P("bake_plan"), "mesh": P("mesh"),
             "result": {k: v for k, v in out.items() if k != "export"}}
    T = bpy.data.texts.get("ToyN%s_notes" % cls) or bpy.data.texts.new("ToyN%s_notes" % cls)
    T.clear(); T.write(json.dumps(notes, indent=1, default=str)); T.use_fake_user = True
    bpy.ops.wm.save_mainfile()
    return out


def blue_preview(cls):
    ob = bpy.data.objects["RBody"]; mat = ob.data.materials[0]
    node = [x for x in mat.node_tree.nodes if x.type == "TEX_IMAGE" and x.image and x.image.name == P("tex_node_image")][0]
    orig = node.image; node.image = bpy.data.images[P("tex_name", "ToyN%s" % cls) + "_blue"]
    Hh = P("M")["height"]
    out = shot_sheet("%s_blue" % cls.lower(), [((0, 0, Hh * 0.5), 20, 6, Hh * 1.15), ((0, 0, Hh * 0.5), 200, 6, Hh * 1.15)], ["RBody"] + [v["object"] for v in P("extra_parts", {}).values()], res=420)
    node.image = orig
    return out
