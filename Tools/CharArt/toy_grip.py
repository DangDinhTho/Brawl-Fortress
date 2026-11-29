"""Toy characters: hands on a gun that rides the LEFT hand (the Medic's medigun), for the menu clips (29 Nov 2026).

    python toy_grip.py            (numpy only, no Blender)

Why: toy_retarget.bake_clip treats weapon_bone (in the right hand) as the grip and scales the gun about it. The
medigun's mesh rides weapon_bone_L, in the left hand: scaled 2 x from a pivot in the OTHER hand it ends up with its
fore grip below the left fist (the fist sat on the gun's body, the grip hung free under it) and its rear handle well
in front of / below the right hand. Tho, select-character popup: "chưa cầm súng đúng chỗ tay cầm".

What it does to the clips named in TAKES, always starting from the untouched copy <rig>.clips.bin.grip0:
  - the gun (weapon_bone_L, and the hose joints with a falloff to the pack) is moved in its own frame so that the
    fore grip comes into the left fist (LEFT_KNUCKLES; the move is found per clip). The left arm is not touched (it is nearly straight: the hand could
    not go down to the grip instead).
  - the right hand follows the gun by two-bone IK from its own shoulder, elbow kept on the clip's side:
      "follow": the hand keeps the place it has on the handle in this clip (SelectionMenu_Anim01: it already rests on
                the top handle), moved by hand_nudge only, so its motion is the clip's own;
      "attach": the hand is put where it sits on the handle on frame REF of the other clip (SelectionMenu_Idle: the
                hand is still on the gun in that clip, so this is exactly as smooth as the gun).
    The handle is the lever's (joint_lever), not the gun body's: see anchor().
Units: gun-frame centimetres as measured in Unity (weapon_bone_L: x right, y up, z along the barrel);
1 clip unit = UNIT cm, and the clip's gun frame has x mirrored.
"""
import json
import os
import shutil
import sys

import numpy as np

EXPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "export")
UNIT = 1.596                      # cm per clip unit (fit on 53 bones, error 0.01 cm)
GUN = "weapon_bone_L"
HOSE = (("joint_hose01", 1.0), ("joint_hose02", 0.75), ("joint_hose03", 0.5), ("joint_hose04", 0.25), ("joint_hose05", 0.0))
# joint_lever carries the gun's top handle (the item's vm_weapon_bone_L hangs off it, 703 vertices). Left where it was
# while the gun moved 16 cm, the handle dropped 32 cm (the offset is doubled by the bone's scale) and hung under the gun.
RIGID = ("joint_lever",)
ANCHOR = "joint_lever"
GUN_SCALE = 2.0                  # Unity scales weapon_bone_L: the hose joints are stored at 1 / GUN_SCALE of their offset


def M4(a):
    m = np.eye(4); m[:3, :] = a; return m


def from_to(a, b):
    a = a / (np.linalg.norm(a) + 1e-12); b = b / (np.linalg.norm(b) + 1e-12)
    v = np.cross(a, b); c = float(a @ b); s = np.linalg.norm(v)
    if s < 1e-9:
        return np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k * ((1 - c) / (s * s))


def ik2(S, T, a, b, pole):
    """Elbow and hand of a two-bone arm from S reaching for T, the elbow on the pole's side."""
    d = np.linalg.norm(T - S); n = (T - S) / (d + 1e-12)
    d = min(max(d, abs(a - b) + 1e-4), a + b - 1e-4)
    p = pole - n * (pole @ n)
    if np.linalg.norm(p) < 1e-6:
        p = np.cross(n, [0, 0, 1.0])
    p /= np.linalg.norm(p)
    x = (a * a + d * d - b * b) / (2 * d); h = np.sqrt(max(a * a - x * x, 0.0))
    return S + n * x + p * h, S + n * d


# The medigun's clips in a match (base layer): the right hand is rigid on the lever in every one of them (it moves
# 0.6 cm at most against it), 9 cm from where it holds the handle, so "attach" is as smooth as the gun. The additive
# arm clips (AttackStand_SECONDARY, ..._Prefire, layer_AttackStand_SECONDARY_Postfire, jumpland_SECONDARY) are deltas
# on top of these and stay as they are.
MATCH = ["stand_SECONDARY", "a_jumpstart_SECONDARY", "a_jumpfloat_SECONDARY"] + ["a_run%s_SECONDARY" % d for d in ("N", "NE", "E", "SE", "S", "SW", "W", "NW")]
MENU = (("SelectionMenu_Idle", "attach"), ("SelectionMenu_Anim01", "follow"))


# Where the left knuckles (mean of index / middle / ring _0) sit on the gun when the fist is round the fore grip, in
# the gun's frame (Unity cm). The gun's move is worked out per clip from it: the menu clips need (-1, 16, -3.5), the
# match clips (0.3, 7, 4.6) (the gun sits differently in the left hand there).
LEFT_KNUCKLES = (-0.1, -31.6, 30.2)


def run(cls="Medic", gun_shift=None, takes=MENU + tuple((t, "attach") for t in MATCH),
        ref=("SelectionMenu_Anim01", -1), hand_nudge=(2.0, -2.0, 4.0), side="R"):
    base = os.path.join(EXPORT, "ToyN%sRig" % cls)
    if not os.path.exists(base + ".clips.bin.grip0"):
        shutil.copyfile(base + ".clips.bin", base + ".clips.bin.grip0")
    idx = json.load(open(base + ".clips.json"))
    bones = idx["bones"]; nb = len(bones); bi = {b: i for i, b in enumerate(bones)}
    with open(base + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4").copy()
    with open(base + ".clips.bin.grip0", "rb") as f:
        raw0 = np.frombuffer(f.read(), dtype="<f4")

    def frames(name):
        c = next(x for x in idx["clips"] if x["name"] == name)
        return c, raw0[c["offset"]:c["offset"] + c["frames"] * nb * 12].reshape(c["frames"], nb, 3, 4).astype(float)

    to_clip = lambda v: np.array([-v[0], v[1], v[2]]) / UNIT          # Unity gun-frame cm -> the clip's gun frame
    nudge = to_clip(hand_nudge)
    to_cm = lambda v: np.array([-v[0], v[1], v[2]]) * UNIT
    ua, la, hd = "bip_upperArm_" + side, "bip_lowerArm_" + side, "bip_hand_" + side
    kids = [b for b in bones if b.endswith("_" + side) and b.split("_")[1] in ("thumb", "index", "middle", "ring", "pinky")]
    kids += [b for b in ("effect_hand_" + side,) if b in bi]
    if side == "R":
        kids += [b for b in ("weapon_bone", "weapon_bone_1") if b in bi]       # what the right hand itself carries
    def anchor(arr, f, move=0.0):
        """The frame the right hand rides: the lever (the top handle turns on it, 12 degrees in SelectionMenu_Anim01,
        and the clip's hand goes with it: 4 cm of play against the lever, 12 cm against the gun's body). Its stored
        offset from the gun is 1 / GUN_SCALE of the real one."""
        G = M4(arr[f, bi[GUN]])
        if ANCHOR not in bi:
            G[:3, 3] += move; return G
        L = M4(arr[f, bi[ANCHOR]])
        L[:3, 3] = G[:3, 3] + GUN_SCALE * (L[:3, 3] - G[:3, 3]) + move
        return L
    _, rf = frames(ref[0])
    A_ref = anchor(rf, ref[1])
    nudge_a = A_ref[:3, :3].T @ (rf[ref[1], bi[GUN], :, :3] @ nudge)           # the nudge, in the anchor's frame
    grip = np.linalg.inv(A_ref) @ M4(rf[ref[1], bi[hd]])                       # the hand in the anchor's frame, where it holds
    grip[:3, 3] += nudge_a
    out = {}
    for take, mode in takes:
        c, fr = frames(take)
        new = fr.copy(); miss = 0.0; moved = 0.0
        if gun_shift is None:
            kn = np.mean([fr[:, bi[b], :, 3] for b in ("bip_index_0_L", "bip_middle_0_L", "bip_ring_0_L")], 0)
            kg = np.mean([np.linalg.inv(M4(fr[f, bi[GUN]]))[:3, :] @ np.append(kn[f], 1.0) for f in range(len(fr))], 0)
            shift_cm = to_cm(kg) - np.array(LEFT_KNUCKLES)
        else:
            shift_cm = np.array(gun_shift, float)
        shift = to_clip(shift_cm)
        a_len = float(np.linalg.norm(fr[0, bi[la], :, 3] - fr[0, bi[ua], :, 3]))
        b_len = float(np.linalg.norm(fr[0, bi[hd], :, 3] - fr[0, bi[la], :, 3]))
        for f in range(len(fr)):
            Rg = fr[f, bi[GUN], :, :3]
            dw = Rg @ shift                                           # the gun's move, in the clip's world
            new[f, bi[GUN], :, 3] += dw
            for n in RIGID:                                           # parts of the gun with a bone of their own
                if n in bi:
                    new[f, bi[n], :, 3] += dw
            for n, w in HOSE:
                if n in bi:
                    new[f, bi[n], :, 3] += dw * (1.0 + w) / GUN_SCALE if GUN_SCALE != 1.0 else dw * w
            Wh_old = M4(fr[f, bi[hd]])
            A_new = anchor(fr, f, dw)
            if mode == "attach":
                Wh = A_new @ grip
            else:
                Wh = Wh_old.copy(); Wh[:3, 3] += dw + A_new[:3, :3] @ nudge_a
            S = fr[f, bi[ua], :, 3]; E = fr[f, bi[la], :, 3]; H = fr[f, bi[hd], :, 3]
            T = Wh[:3, 3]
            k, t = ik2(S, T, a_len, b_len, (E - S) + (E - H))
            miss = max(miss, float(np.linalg.norm(t - T))); moved = max(moved, float(np.linalg.norm(T - H)))
            new[f, bi[ua], :, :3] = from_to(E - S, k - S) @ fr[f, bi[ua], :, :3]
            new[f, bi[la], :, :3] = from_to(H - E, t - k) @ fr[f, bi[la], :, :3]
            new[f, bi[la], :, 3] = k
            Wh[:3, 3] = t
            dl = Wh @ np.linalg.inv(Wh_old)
            new[f, bi[hd]] = Wh[:3, :]
            for n in kids:
                new[f, bi[n]] = (dl @ M4(fr[f, bi[n]]))[:3, :]
        acc = lambda a_, b_: round(float(np.linalg.norm(np.diff(a_[:, bi[b_], :, 3], 2, axis=0), axis=1).max()), 2) if len(a_) > 2 else 0.0
        raw[c["offset"]:c["offset"] + c["frames"] * nb * 12] = new.astype("<f4").ravel()
        hl = np.array([(np.linalg.inv(M4(fr[f, bi["bip_hand_L"]])) @ M4(fr[f, bi[GUN]]))[:3, 3] for f in range(len(fr))])
        out[take] = {"mode": mode, "frames": len(fr), "gun_shift_cm": [round(float(x), 1) for x in shift_cm], "hand_moved_max": round(moved * UNIT, 1), "reach_miss_max": round(miss * UNIT, 2),
                     "acc_hand": [acc(fr, hd), acc(new, hd)], "acc_elbow": [acc(fr, la), acc(new, la)], "acc_gun": acc(fr, GUN)}
    tmp = base + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(40):                 # Unity / Blender may hold the file for a moment
        try:
            os.replace(tmp, base + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    else:
        raise OSError("clips.bin is locked: " + base)
    return out


def hose_to_pack(cls="Medic", takes=("SelectionMenu_Idle", "SelectionMenu_Anim01"), attach=(3.0, 12.0, 66.0),
                 out1=(-28.0, 14.0, -26.0), out2=(-40.0, 16.0, -22.0), like="stand_SECONDARY", source=".grip0"):
    """The medigun's hose on clips the bake did not treat as the medigun's (the menu clips come from another weapon
    set's FBX, so toy_auto.make_hose never ran on them): the raw chain, twice too long under the scaled gun bone, ended
    in the air beside the pack. Same construction as make_hose, on the baked clip: a cubic Bezier from the hose's
    place on the gun (taken from `like`, a clip that has it) to `attach` on the pack (model space at rest, carried by
    bip_spine_2), joint_hose01-05 along it, x axis along the curve, positions stored at 1 / GUN_SCALE of their offset
    from weapon_bone_L. Run after run(): it reads the gun where run() left it."""
    base = os.path.join(EXPORT, "ToyN%sRig" % cls)
    idx = json.load(open(base + ".clips.json"))
    bones = idx["bones"]; nb = len(bones); bi = {b: i for i, b in enumerate(bones)}
    rr = json.load(open(base + ".json"))["rig_rest"]["bip_spine_2"]
    S2 = np.array(rr, float).reshape(4, 4)
    inv = S2[:3, :3].T
    b_loc = inv @ (np.array(attach) - S2[:3, 3]); c1 = inv @ np.array(out1); c2 = inv @ np.array(out2)
    with open(base + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4").copy()
    with open(base + ".clips.bin" + source, "rb") as f:
        raw0 = np.frombuffer(f.read(), dtype="<f4")
    cl = next(x for x in idx["clips"] if x["name"] == like)
    lf = raw0[cl["offset"]:cl["offset"] + nb * 12].reshape(nb, 3, 4).astype(float)
    d_gun = lf[bi[GUN], :, :3].T @ ((lf[bi["joint_hose01"], :, 3] - lf[bi[GUN], :, 3]) * GUN_SCALE)     # hose start, gun frame
    names = ["joint_hose0%d" % i for i in range(1, 6)]
    out = {}
    for take in takes:
        c = next(x for x in idx["clips"] if x["name"] == take)
        sl = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
        fr = raw[sl].reshape(c["frames"], nb, 3, 4).astype(float)
        fr0 = raw0[sl].reshape(c["frames"], nb, 3, 4).astype(float)
        end_gap = []; length = []
        for f in range(len(fr)):
            wl = fr[f, bi[GUN], :, 3]; Rg = fr[f, bi[GUN], :, :3]
            Rs = fr[f, bi["bip_spine_2"], :, :3]; ps = fr[f, bi["bip_spine_2"], :, 3]
            S = wl + Rg @ d_gun; B = ps + Rs @ b_loc
            C1 = S + Rs @ c1; C2 = B + Rs @ c2
            old_end = wl + GUN_SCALE * (fr[f, bi[names[-1]], :, 3] - wl)
            end_gap.append(float(np.linalg.norm(old_end - B)))
            prev = None; ln = 0.0
            for i, n in enumerate(names):
                t = i / 4.0; u = 1 - t
                q = u * u * u * S + 3 * u * u * t * C1 + 3 * u * t * t * C2 + t * t * t * B
                tan = 3 * u * u * (C1 - S) + 6 * u * t * (C2 - C1) + 3 * t * t * (B - C2)
                R0 = fr0[f, bi[n], :, :3]
                fr[f, bi[n], :, :3] = from_to(R0[:, 0], tan) @ R0
                fr[f, bi[n], :, 3] = wl + (q - wl) / GUN_SCALE
                if prev is not None:
                    ln += float(np.linalg.norm(q - prev))
                prev = q
            length.append(ln)
        raw[sl] = fr.astype("<f4").ravel()
        out[take + " hose"] = {"end_off_pack_before_cm": [round(min(end_gap) * UNIT, 1), round(max(end_gap) * UNIT, 1)],
                               "length_cm": [round(min(length) * UNIT, 1), round(max(length) * UNIT, 1)]}
    tmp = base + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(40):
        try:
            os.replace(tmp, base + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    else:
        raise OSError("clips.bin is locked: " + base)
    return out


def head_clear_data(cls, dump, clip):
    """Writes export/<rig>.head_clear.json from a Unity dump (a JSON with "bones": {name: position m}, "head": {p, x, y,
    z}, "headverts": [...] and "guns": {item: points in weapon_bone's frame, cm}, all sampled on frame 0 of `clip`):
    the centimetres per clip unit (fitted on the bones), the head's ellipsoid in bip_head's frame (1st-99th percentile
    box of the vertices that are fully the head's), and the items' sample points."""
    base = os.path.join(EXPORT, "ToyN%sRig" % cls)
    d = json.load(open(dump))
    H = d["head"]; Rh = np.array([H["x"], H["y"], H["z"]]).T; ph = np.array(H["p"])
    hv = (np.array(d["headverts"]) - ph) @ Rh * 100.0
    lo = np.percentile(hv, 1, axis=0); hi = np.percentile(hv, 99, axis=0)
    idx = json.load(open(base + ".clips.json")); bones = idx["bones"]; nb = len(bones); bi = {b: i for i, b in enumerate(bones)}
    with open(base + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4")
    c = next(x for x in idx["clips"] if x["name"].lower() == clip.lower())
    f0 = raw[c["offset"]:c["offset"] + nb * 12].reshape(nb, 3, 4).astype(float)
    names = [n for n in d["bones"] if n in bi]
    U = np.array([d["bones"][n] for n in names]) * 100.0; C = np.array([f0[bi[n], :, 3] for n in names])
    X = np.linalg.lstsq(np.hstack([C, np.ones((len(C), 1))]), U, rcond=None)[0]
    unit = float(abs(np.linalg.det(X[:3])) ** (1.0 / 3.0))
    err = float(np.abs(np.hstack([C, np.ones((len(C), 1))]) @ X - U).max())
    out = {"note": "%s, measured in Unity on %s (cm). head: ellipsoid of the head's vertices in bip_head's frame; guns: sample points of each item in weapon_bone's frame (gun scale included). unit = cm per clip unit; the clip's bone frames have x mirrored against Unity's." % (cls, clip),
           "unit": round(unit, 4), "head_centre": [round(float(x), 2) for x in (lo + hi) / 2], "head_radii": [round(float(x), 2) for x in (hi - lo) / 2], "up_axis": 1, "guns": d["guns"]}
    json.dump(out, open(base + ".head_clear.json", "w"))
    return {"unit": out["unit"], "fit_error_cm": round(err, 3), "head_centre": out["head_centre"], "head_radii": out["head_radii"], "guns": {k: len(v) for k, v in d["guns"].items()}}


def clear_head(cls="Scout", takes=("selectionMenu_Idle", "selectionMenu_Anim01"), side="R", margin=2.0, max_wrist=24.0, max_shoulder=70.0,
               smooth=6, gun_bones=("weapon_bone", "weapon_bone_1"), backup=".head0", gun=None, constant=False, power=None, hull=False, ramp=None, hand_shift=None):
    """A gun the clip rests on the shoulder, or swings past the ear, goes THROUGH the toy's head, which is twice as
    wide as the old one (Scout, select-character clips: on the idle the scattergun's muzzle came out through the hair
    at the back; on Anim01 the gun is swung down from the shoulder straight through the head).
    Per frame, the smallest turn that brings every sample point of the gun out of the head's ellipsoid (+ margin cm):
      1. the hand, its fingers and the gun about the WRIST, away from the head, up to max_wrist degrees;
      2. if that is not enough, the whole arm about the SHOULDER on top of it (the gun's middle swung away from the
         head's middle), up to max_shoulder degrees.
    Both angles are widened to the largest need within `smooth` frames on either side and blurred, so nothing
    twitches; a clip that needs about the same wrist turn all along (the idle) gets one constant turn.
    hand_shift = (right, up, forward) in cm, in the body's own frame (shoulder line, pelvis -> head): the hand is moved
    there first, the arm following by two-bone IK (elbow on the clip's side), hand and item keeping their turn. For a
    hand the clip folds right up to the ear (Engineer with the wrench: "tay phải gập gắt"): lower it in front of the
    shoulder. With `ramp` it eases in with the wrist turn. The wrist / shoulder search then runs on the moved hand.
    Data: export/<rig>.head_clear.json (measured in Unity). The untouched clips: <rig>.clips.bin<backup>."""
    base = os.path.join(EXPORT, "ToyN%sRig" % cls)
    if not os.path.exists(base + ".clips.bin" + backup):
        shutil.copyfile(base + ".clips.bin", base + ".clips.bin" + backup)
    hc = json.load(open(base + ".head_clear.json"))
    unit = hc["unit"]; F = np.array([-1.0, 1.0, 1.0])
    c_h = np.array(hc["head_centre"]) * F / unit; r_h = (np.array(hc["head_radii"]) + margin) / unit
    # the head's shape: an ellipsoid in height, and in plan a superellipse of exponent `power` (2 = round; 4 = nearly
    # square: the Scout's head with its cap, seen from above. An all-round ellipsoid let the bat through the hair at
    # the back corner; a box in height as well threw the arm out 50 degrees for nothing)
    hp = float(power or 2.0); up = int(hc.get("up_axis", 1)); hz = [i for i in range(3) if i != up]
    # hull=True: the head's convex hull instead (a third of the Scout's head vertices lie OUTSIDE the ellipsoid fitted
    # to them: the bat cleared the ellipsoid and still went through the hair). Depth is then in clip units / 20.
    if hull:
        Dh = np.array(hc["hull_dirs"]) * F; Sh = (np.array(hc["hull_support"]) + margin) / unit
    pts = np.array(hc["guns"][gun] if gun else hc["gun"]) * F / unit      # gun: which item's points (head_clear.json "guns")
    far = pts[np.argsort(np.linalg.norm(pts, axis=1))[-max(3, len(pts) // 6):]].mean(0)
    barrel_local = far / np.linalg.norm(far)                             # from the grip to the far end of the item
    if barrel_local[2] > 0.7:
        barrel_local = np.array([0.0, 0.0, 1.0])                         # a gun: its barrel axis (a bat runs along y)
    idx = json.load(open(base + ".clips.json"))
    bones = idx["bones"]; nb = len(bones); bi = {b: i for i, b in enumerate(bones)}
    with open(base + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4").copy()
    with open(base + ".clips.bin" + backup, "rb") as f:
        raw0 = np.frombuffer(f.read(), dtype="<f4")
    ua, la, hd = "bip_upperArm_" + side, "bip_lowerArm_" + side, "bip_hand_" + side
    kids = [b for b in bones if b.endswith("_" + side) and b.split("_")[1] in ("thumb", "index", "middle", "ring", "pinky")]
    kids += [b for b in gun_bones + ("effect_hand_" + side,) if b in bi]

    def rot(axis, deg):
        a_ = np.radians(deg); k = axis / (np.linalg.norm(axis) + 1e-12)
        K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        return np.eye(3) + np.sin(a_) * K + (1 - np.cos(a_)) * (K @ K)

    def widen(need, cap):
        n = len(need)
        ang = np.array([need[max(0, f - smooth):f + smooth + 1].max() for f in range(n)])
        k = np.exp(-0.5 * (np.arange(-2 * smooth, 2 * smooth + 1) / max(smooth / 2.0, 1.0)) ** 2); k /= k.sum()
        return np.minimum(np.maximum(np.convolve(np.pad(ang, 2 * smooth, mode="edge"), k, mode="valid"), need), cap)
    out = {}
    for take in takes:
        c = next((x for x in idx["clips"] if x["name"] == take), None)
        if c is None:
            continue
        sl = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
        fr = raw0[sl].reshape(c["frames"], nb, 3, 4).astype(float)
        n = len(fr); nw = np.zeros(n); nsh = np.zeros(n); aw = np.zeros((n, 3)); ash = np.zeros((n, 3)); depth0 = np.zeros(n)
        # the hand moved first (hand_shift): per frame (upper arm turn, forearm turn, new elbow, hand's move)
        ew = np.ones(n)
        if ramp is not None:
            x_ = np.clip((np.arange(n) - ramp[0]) / max(ramp[1] - ramp[0], 1), 0, 1); ew = x_ * x_ * (3 - 2 * x_)
        moved_arm = []
        other_ua = "bip_upperArm_" + ("L" if side == "R" else "R")
        for f in range(n):
            S_ = fr[f, bi[ua], :, 3]; E_ = fr[f, bi[la], :, 3]; H_ = fr[f, bi[hd], :, 3]
            if hand_shift is None or ew[f] <= 0:
                moved_arm.append((np.eye(3), np.eye(3), E_, np.zeros(3))); continue
            right = S_ - fr[f, bi[other_ua], :, 3]
            if side == "L":
                right = -right
            right /= np.linalg.norm(right)
            up_ = fr[f, bi["bip_head"], :, 3] - fr[f, bi["bip_pelvis"], :, 3]
            up_ -= right * (up_ @ right); up_ /= np.linalg.norm(up_)
            fwd = np.cross(up_, right)
            d_ = (right * hand_shift[0] + up_ * hand_shift[1] + fwd * hand_shift[2]) / unit * ew[f]
            k_, t_ = ik2(S_, H_ + d_, np.linalg.norm(E_ - S_), np.linalg.norm(H_ - E_), (E_ - S_) + (E_ - H_))
            moved_arm.append((from_to(E_ - S_, k_ - S_), from_to(H_ - E_, t_ - k_), k_, t_ - H_))

        def pose(f, wdeg, sdeg):
            """The gun's points with the arm turned sdeg about the shoulder, then the hand wdeg about the wrist."""
            Wg = fr[f, bi[gun_bones[0]]]; wrist = fr[f, bi[hd], :, 3]; S = fr[f, bi[ua], :, 3]
            P = pts @ Wg[:, :3].T + Wg[:, 3]
            P = P + moved_arm[f][3]; wrist = wrist + moved_arm[f][3]
            Rs = rot(ash[f], sdeg) if sdeg else np.eye(3)
            wrist2 = Rs @ (wrist - S) + S
            P = (P - S) @ Rs.T + S
            if wdeg:
                Rw = rot(Rs @ aw[f], wdeg); P = (P - wrist2) @ Rw.T + wrist2
            return P

        def inside(f, wdeg, sdeg):
            P = pose(f, wdeg, sdeg); Wh = fr[f, bi["bip_head"]]
            if hull:
                gap = Sh[None, :] - ((P - Wh[:, 3]) @ Wh[:, :3]) @ Dh.T      # > 0 in every direction = inside
                return max(0.0, float(gap.min(1).max())) / 20.0
            q = ((P - Wh[:, 3]) @ Wh[:, :3] - c_h) / r_h
            q = np.abs(q)
            v = np.sqrt((q[:, hz[0]] ** hp + q[:, hz[1]] ** hp) ** (2.0 / hp) + q[:, up] ** 2)
            return max(0.0, 1.0 - float(v.min()))
        for f in range(n):
            Wg = fr[f, bi[gun_bones[0]]]; wrist = fr[f, bi[hd], :, 3]; Wh = fr[f, bi["bip_head"]]; S = fr[f, bi[ua], :, 3]
            head_c = Wh[:, :3] @ c_h + Wh[:, 3]
            wrist = wrist + moved_arm[f][3]
            barrel = Wg[:, :3] @ barrel_local
            v = np.cross(head_c - wrist, barrel); aw[f] = v / (np.linalg.norm(v) + 1e-12)
            gun_c = pts.mean(0) @ Wg[:, :3].T + Wg[:, 3]
            other = fr[f, bi["bip_upperArm_" + ("L" if side == "R" else "R")], :, 3]
            v = np.cross(S - other, Wh[:, 3] - 0.5 * (S + other))     # shoulder line x up = the body's forward axis
            ash[f] = v / (np.linalg.norm(v) + 1e-12)
            depth0[f] = inside(f, 0, 0)
            if depth0[f] <= 0:
                continue
            for deg in np.arange(1.0, max_wrist + 0.5, 1.0):         # the wrist turn that pushes the barrel away
                if inside(f, deg, 0) <= 0:
                    nw[f] = deg; break
            else:
                nw[f] = -1.0                                          # the wrist alone cannot do it
        if depth0.max() <= 0 and hand_shift is None and ramp is None:
            out[take] = {"frames": n, "in_head_frames": 0}; continue
        need_f = np.where(depth0 > 0)[0]
        steady = bool(len(need_f) == 0 or (nw[need_f] > 0).all() and all(aw[a_] @ aw[b_] > 0.5 for a_, b_ in zip(need_f[:-1], need_f[1:]) if b_ == a_ + 1))
        if ramp is not None:
            # ramp = (first frame, last frame, degrees): ONE wrist turn for the whole clip, eased in between the two
            # frames and held to the end, about one fixed axis (the "away" axis of the clip's last frame, carried in
            # the hand's own frame). For a clip that brings the item up to the shoulder and then holds it like the
            # idle does (Engineer, SelectionMenu_Anim01 with the wrench: frame-by-frame turns made the wrench jump,
            # acceleration 3 -> 11). The degrees should be the idle's, so the two clips meet.
            f0_, f1_, deg_ = ramp
            x = np.clip((np.arange(n) - f0_) / max(f1_ - f0_, 1), 0, 1)
            wang = deg_ * x * x * (3 - 2 * x); sang = np.zeros(n)
            ax_h = fr[-1, bi[hd], :, :3].T @ aw[-1]
            for f in range(n):
                aw[f] = fr[f, bi[hd], :, :3] @ ax_h
            # (Tried: a shoulder "bump" for the frames where the item is flipped up through the head - Engineer's
            # wrench, 5 frames. Widened and blurred, it carried the wrench into the head on the frames around. Left out.)
            signs = "ramp"
        elif steady:
            wang = widen(nw, max_wrist); sang = np.zeros(n)
            if constant or (len(need_f) == n and np.ptp(nw) < 6.0):
                wang[:] = nw.max()                                    # constant: for looping clips (runs)
            signs = "wrist"
        else:
            # a swing through the head: the arm is lifted out to the side about the shoulder, one way for the whole clip
            nw[:] = 0.0
            worst = int(np.argmax(depth0))
            sg = 1.0 if inside(worst, 0, 20.0) <= inside(worst, 0, -20.0) else -1.0
            ash *= sg
            for f in need_f:
                for deg in np.arange(2.0, max_shoulder + 0.5, 2.0):
                    if inside(f, 0, deg) <= 0:
                        nsh[f] = deg; break
                else:
                    nsh[f] = max_shoulder
            wang = np.zeros(n); sang = widen(nsh, max_shoulder)
            if constant:
                sang[:] = nsh.max()
            signs = "shoulder"
        new = fr.copy(); left = 0.0; after = depth0.copy()
        for f in range(n):
            Ru_, Rl_, k_, dh_ = moved_arm[f]
            if wang[f] <= 0 and sang[f] <= 0 and not np.any(dh_):
                continue
            new[f, bi[ua], :, :3] = Ru_ @ fr[f, bi[ua], :, :3]        # the hand's move first
            new[f, bi[la], :, :3] = Rl_ @ fr[f, bi[la], :, :3]; new[f, bi[la], :, 3] = k_
            for b in [hd] + kids:
                new[f, bi[b], :, 3] = fr[f, bi[b], :, 3] + dh_
            S = fr[f, bi[ua], :, 3]
            Rs = rot(ash[f], sang[f]) if sang[f] > 0 else np.eye(3)
            for b in [ua, la, hd] + kids:
                new[f, bi[b], :, :3] = Rs @ new[f, bi[b], :, :3]
                new[f, bi[b], :, 3] = Rs @ (new[f, bi[b], :, 3] - S) + S
            if wang[f] > 0:
                Rw = rot(Rs @ aw[f], wang[f]); w2 = new[f, bi[hd], :, 3].copy()
                for b in [hd] + kids:
                    new[f, bi[b], :, :3] = Rw @ new[f, bi[b], :, :3]
                    new[f, bi[b], :, 3] = Rw @ (new[f, bi[b], :, 3] - w2) + w2
            left = max(left, inside(f, wang[f], sang[f])); after[f] = inside(f, wang[f], sang[f])
        acc = lambda a_, b_: round(float(np.linalg.norm(np.diff(a_[:, bi[b_], :, 3], 2, axis=0), axis=1).max()), 2) if len(a_) > 2 else 0.0
        raw[sl] = new.astype("<f4").ravel()
        out[take] = {"frames": n, "in_head_frames": int((depth0 > 0).sum()), "deepest_before": round(float(depth0.max()), 2), "deepest_after": round(left, 3),
                     "wrist_deg": [round(float(wang.min()), 1), round(float(wang.max()), 1)], "shoulder_deg": [round(float(sang.min()), 1), round(float(sang.max()), 1)],
                     "signs": signs, "after_frames": [[int(f), round(float(after[f]), 2)] for f in np.where(after > 0)[0]][:40], "wrist_need": [int(round(x)) for x in nw[::6]], "depth": [round(float(x), 2) for x in depth0[::6]], "need_frames": [int(i) for i in np.where(depth0 > 0)[0][[0, -1]]] if (depth0 > 0).any() else [],
                     "acc_gun": [acc(fr, gun_bones[0]), acc(new, gun_bones[0])], "acc_hand": [acc(fr, hd), acc(new, hd)], "acc_elbow": [acc(fr, la), acc(new, la)]}
    tmp = base + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(40):
        try:
            os.replace(tmp, base + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    else:
        raise OSError("clips.bin is locked: " + base)
    return out


PRIMARY = ["stand_PRIMARY", "a_jumpstart_PRIMARY", "a_jumpfloat_PRIMARY"] + ["a_run%s_PRIMARY" % d for d in ("N", "NE", "E", "SE", "S", "SW", "W", "NW")]


def right_gun(cls="Medic", takes=tuple(PRIMARY), gun_shift=(3.0, 8.5, 3.0), left_extra=(0.0, 4.0, 0.0), gun="weapon_bone",
              with_gun=("weapon_bone_1",), backup=".grip0"):
    """A gun in the RIGHT hand whose grip is not in the fist (the Medic's syringe gun: the hand lay along the lower
    receiver, the pistol grip stuck out below and behind it; the left palm hovered 4 cm under the fore-end).
    The gun (weapon_bone and the bones that ride with it) is moved by gun_shift in its own frame (Unity cm: x right,
    y up, z along the barrel) so that the grip comes up into the hand; the right arm is not touched. The left hand
    keeps its place on the gun (+ left_extra, to close the gap) by two-bone IK, elbow on the clip's side, hand turn
    kept: it moves exactly as the clip has it. Reads <rig>.clips.bin<backup> (made on the first run)."""
    base = os.path.join(EXPORT, "ToyN%sRig" % cls)
    if not os.path.exists(base + ".clips.bin" + backup):
        shutil.copyfile(base + ".clips.bin", base + ".clips.bin" + backup)
    idx = json.load(open(base + ".clips.json"))
    bones = idx["bones"]; nb = len(bones); bi = {b: i for i, b in enumerate(bones)}
    with open(base + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4").copy()
    with open(base + ".clips.bin" + backup, "rb") as f:
        raw0 = np.frombuffer(f.read(), dtype="<f4")
    to_clip = lambda v: np.array([-v[0], v[1], v[2]]) / UNIT
    shift = to_clip(gun_shift); lshift = to_clip(np.array(gun_shift) + np.array(left_extra))
    ua, la, hd = "bip_upperArm_L", "bip_lowerArm_L", "bip_hand_L"
    kids = [b for b in bones if b.endswith("_L") and b.split("_")[1] in ("thumb", "index", "middle", "ring", "pinky")] + [b for b in ("effect_hand_L",) if b in bi]
    out = {}
    for take in takes:
        c = next(x for x in idx["clips"] if x["name"] == take)
        fr = raw0[c["offset"]:c["offset"] + c["frames"] * nb * 12].reshape(c["frames"], nb, 3, 4).astype(float)
        new = fr.copy(); miss = 0.0
        a_len = float(np.linalg.norm(fr[0, bi[la], :, 3] - fr[0, bi[ua], :, 3]))
        b_len = float(np.linalg.norm(fr[0, bi[hd], :, 3] - fr[0, bi[la], :, 3]))
        for f in range(len(fr)):
            Rg = fr[f, bi[gun], :, :3]
            for n in (gun,) + tuple(with_gun):
                if n in bi:
                    new[f, bi[n], :, 3] += Rg @ shift
            S = fr[f, bi[ua], :, 3]; E = fr[f, bi[la], :, 3]; H = fr[f, bi[hd], :, 3]
            T = H + Rg @ lshift
            k, t = ik2(S, T, a_len, b_len, (E - S) + (E - H))
            miss = max(miss, float(np.linalg.norm(t - T)))
            new[f, bi[ua], :, :3] = from_to(E - S, k - S) @ fr[f, bi[ua], :, :3]
            new[f, bi[la], :, :3] = from_to(H - E, t - k) @ fr[f, bi[la], :, :3]
            new[f, bi[la], :, 3] = k
            d = t - H
            for n in [hd] + kids:
                new[f, bi[n], :, 3] += d
        acc = lambda a_, b_: round(float(np.linalg.norm(np.diff(a_[:, bi[b_], :, 3], 2, axis=0), axis=1).max()), 2) if len(a_) > 2 else 0.0
        raw[c["offset"]:c["offset"] + c["frames"] * nb * 12] = new.astype("<f4").ravel()
        out[take] = {"frames": len(fr), "left_miss_max_cm": round(miss * UNIT, 2), "acc_left_hand": [acc(fr, hd), acc(new, hd)], "acc_left_elbow": [acc(fr, la), acc(new, la)]}
    tmp = base + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(40):
        try:
            os.replace(tmp, base + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    else:
        raise OSError("clips.bin is locked: " + base)
    return out


def additive_follow(cls="Medic", take="AttackStand_SECONDARY_Prefire", base="stand_SECONDARY", ref=("SelectionMenu_Anim01", -1),
                    hand_nudge=(2.0, -2.0, 4.0), side="R", source=".grip0"):
    """An ADDITIVE arm clip that turns the lever (firing the medigun: the top handle swings up 30 cm) while the right
    hand is meant to stay on it. The bake keeps the old clip's local turns of the arm; on the toy's short, differently
    folded arm they no longer carry the hand as far as the handle goes, and the hand is left beside it.

    The animator is worked out here as Unity does it (per bone, in the parent's space: turn = base * ref^-1 * clip,
    move = base + clip - ref, ref = the clip's first frame) on frame 0 of `base`; the right hand is then put on the
    lever (the same hold as toy_grip.run) by two-bone IK, and the three arm bones' turns in the clip are replaced by
    the ones that give exactly that pose: clip = ref * base^-1 * wanted. Frame 0 (the reference) is not touched.
    Needs the base clip already fixed by run(). The untouched clip is read from <rig>.clips.bin<source>."""
    basep = os.path.join(EXPORT, "ToyN%sRig" % cls)
    idx = json.load(open(basep + ".clips.json"))
    bones = idx["bones"]; nb = len(bones); bi = {b: i for i, b in enumerate(bones)}
    parents = json.load(open(basep + ".json"))["parents"]
    par = {b: (parents.get(b) if parents.get(b) in bi else None) for b in bones}
    depth = lambda b: 0 if par[b] is None else 1 + depth(par[b])
    order = sorted(bones, key=depth)
    with open(basep + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4").copy()
    with open(basep + ".clips.bin" + source, "rb") as f:
        raw0 = np.frombuffer(f.read(), dtype="<f4")

    def frames(name, arr):
        c = next(x for x in idx["clips"] if x["name"] == name)
        return c, arr[c["offset"]:c["offset"] + c["frames"] * nb * 12].reshape(c["frames"], nb, 3, 4).astype(float)

    def local(fr_f):
        return {b: (M4(fr_f[bi[b]]) if par[b] is None else np.linalg.inv(M4(fr_f[bi[par[b]]])) @ M4(fr_f[bi[b]])) for b in bones}

    def world(loc):
        W = {}
        for b in order:
            W[b] = loc[b] if par[b] is None else W[par[b]] @ loc[b]
        return W

    def anchor(W):
        G = W[GUN]; L = W[ANCHOR].copy()
        L[:3, 3] = G[:3, 3] + GUN_SCALE * (L[:3, 3] - G[:3, 3])
        return L
    to_clip = lambda v: np.array([-v[0], v[1], v[2]]) / UNIT
    _, rf = frames(ref[0], raw0)
    Wr = {b: M4(rf[ref[1], bi[b]]) for b in (GUN, ANCHOR, "bip_hand_" + side)}
    A_ref = anchor(Wr)
    grip = np.linalg.inv(A_ref) @ Wr["bip_hand_" + side]
    grip[:3, 3] += A_ref[:3, :3].T @ (Wr[GUN][:3, :3] @ to_clip(hand_nudge))
    _, bf = frames(base, raw)                       # the base as it is now (after run())
    c, fr = frames(take, raw0)
    Lb = local(bf[0]); Lr = local(fr[0])
    ua, la, hd = "bip_upperArm_" + side, "bip_lowerArm_" + side, "bip_hand_" + side
    sub = [b for b in order if b != ua and (lambda x: any(q == ua for q in iter(lambda: x.__setitem__(0, par[x[0]]) or x[0], None)))([b])]
    new = fr.copy(); gap0 = []; gap1 = []
    for f in range(1, len(fr)):
        Lc = local(fr[f])
        Lf = {}
        for b in bones:
            m = np.eye(4)
            m[:3, :3] = Lb[b][:3, :3] @ Lr[b][:3, :3].T @ Lc[b][:3, :3]
            m[:3, 3] = Lb[b][:3, 3] + Lc[b][:3, 3] - Lr[b][:3, 3]
            Lf[b] = m
        Wf = world(Lf)
        Wh = anchor(Wf) @ grip
        S = Wf[ua][:3, 3]; E = Wf[la][:3, 3]; H = Wf[hd][:3, 3]
        a_len = np.linalg.norm(E - S); b_len = np.linalg.norm(H - E)
        gap0.append(float(np.linalg.norm(Wh[:3, 3] - H)))
        k, t = ik2(S, Wh[:3, 3], a_len, b_len, (E - S) + (E - H))
        gap1.append(float(np.linalg.norm(Wh[:3, 3] - t)))
        Wn = {}
        Wn[ua] = Wf[ua].copy(); Wn[ua][:3, :3] = from_to(E - S, k - S) @ Wf[ua][:3, :3]
        Wn[la] = Wf[la].copy(); Wn[la][:3, :3] = from_to(H - E, t - k) @ Wf[la][:3, :3]; Wn[la][:3, 3] = k
        Wn[hd] = Wh.copy(); Wn[hd][:3, 3] = t
        want = {ua: np.linalg.inv(Wf[par[ua]]) @ Wn[ua], la: np.linalg.inv(Wn[ua]) @ Wn[la], hd: np.linalg.inv(Wn[la]) @ Wn[hd]}
        Ln = dict(Lc)
        for b in (ua, la, hd):
            m = Lc[b].copy()
            m[:3, :3] = Lr[b][:3, :3] @ Lb[b][:3, :3].T @ want[b][:3, :3]
            Ln[b] = m
        Wc = {b: M4(fr[f, bi[b]]) for b in bones}       # the clip's own frame, the arm chain rebuilt from the new turns
        for b in order:
            if b in (ua, la, hd) or b in sub:
                Wc[b] = Wc[par[b]] @ Ln[b]
                new[f, bi[b]] = Wc[b][:3, :]
    raw[c["offset"]:c["offset"] + c["frames"] * nb * 12] = new.astype("<f4").ravel()
    tmp = basep + ".clips.bin.tmp"
    with open(tmp, "wb") as f_:
        f_.write(raw.tobytes())
    for attempt in range(40):
        try:
            os.replace(tmp, basep + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    else:
        raise OSError("clips.bin is locked: " + basep)
    return {take: {"frames": len(fr), "hand_off_handle_before_cm": [round(max(gap0) * UNIT, 1), round(float(np.mean(gap0)) * UNIT, 1)],
                   "reach_miss_max_cm": round(max(gap1) * UNIT, 2), "arm_bones_rebuilt": 3 + len(sub)}}


def freeze_legs_additive(cls, take, source=".melee0", root="bip_pelvis", legs=("bip_hip_L", "bip_hip_R")):
    """An additive swing whose hips TURN (Scout, layer_melee_swing: measured in Unity over stand_MELEE, the feet went
    25 cm in opposite directions while their mean moved only 5 cm - the pelvis yaws and on the toy's legs the old hip
    turns no longer undo it; toy_fix.plant_additive, which shifts the whole skeleton, cannot help with a turn).
    The pelvis and both legs take the clip's FIRST frame on every frame: their additive deltas become zero, so the
    feet stand exactly where the base clip has them. The spine and everything above keep their matrices, so the
    pelvis' turn and travel pass into spine_0's delta and the upper body swings as before.
    The untouched clip is read from <rig>.clips.bin<source> (made here if missing)."""
    base = os.path.join(EXPORT, "ToyN%sRig" % cls)
    if not os.path.exists(base + ".clips.bin" + source):
        shutil.copyfile(base + ".clips.bin", base + ".clips.bin" + source)
    idx = json.load(open(base + ".clips.json"))
    bones = idx["bones"]; nb = len(bones); bi = {b: i for i, b in enumerate(bones)}
    parents = json.load(open(base + ".json"))["parents"]

    def under(b, tops):
        while b:
            if b in tops:
                return True
            b = parents.get(b)
        return False
    froz = [b for b in bones if b == root or under(b, legs)]
    with open(base + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4").copy()
    with open(base + ".clips.bin" + source, "rb") as f:
        raw0 = np.frombuffer(f.read(), dtype="<f4")
    c = next(x for x in idx["clips"] if x["name"].lower() == take.lower())
    sl = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
    fr = raw0[sl].reshape(c["frames"], nb, 3, 4).astype(float)
    new = fr.copy()
    moved = 0.0
    for b in froz:
        moved = max(moved, float(np.linalg.norm(fr[:, bi[b], :, 3] - fr[0, bi[b], :, 3], axis=1).max()))
        new[:, bi[b]] = fr[0, bi[b]]
    raw[sl] = new.astype("<f4").ravel()
    tmp = base + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(40):
        try:
            os.replace(tmp, base + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    else:
        raise OSError("clips.bin is locked: " + base)
    return {take: {"frames": c["frames"], "bones_frozen": len(froz), "they_moved_up_to_cm": round(moved * UNIT, 1)}}


def scout():
    """Everything toy_grip does for the Scout: the scattergun out of the head on the menu clips, the bat out of the
    head on the melee clips (looping clips: one constant turn each)."""
    base = os.path.join(EXPORT, "ToyNScoutRig")
    idx = json.load(open(base + ".clips.json"))
    add = set(x.lower() for x in idx.get("additive", []))
    mel = tuple(c["name"] for c in idx["clips"] if "melee" in c["name"].lower() and c["name"].lower() not in add
                and not c["name"].lower().startswith(("layer", "attack", "jumpland", "melee_")))
    # Both with the head as an ellipsoid. It lies INSIDE the real head (a third of the head's vertices are outside
    # it), so what it reports as inside really is; the convex hull (hull=True) is the other extreme and turns the arm
    # out up to 54 degrees on the runs. NOTE when judging pictures: a bat drawn whole OVER the back of the head in a
    # view from behind is behind the head, not through it (I took that for a penetration and chased it for an hour).
    out = clear_head("Scout", takes=("selectionMenu_Idle", "selectionMenu_Anim01", "selectionMenu_all"), gun="Scattergun", power=2.0)
    out.update(clear_head("Scout", takes=mel, gun="Bat", constant=True, max_wrist=40.0, power=2.0))
    out.update(freeze_legs_additive("Scout", "layer_melee_swing"))
    return out


def shift_hand(cls, take, side="L", shift=(12.0, 0.0, 4.0), window=(0.14, 0.26, 0.56, 0.68), backup=".hand0", with_bones=(), pole=None, chain=False):
    """A free hand the clip brings up to the face (Sniper, SelectionMenu_Anim01: the left hand goes to the hat's brim
    and, the toy's head being twice as wide, sinks into the cheek up to the wrist). The hand is moved by `shift` =
    (outwards, up, forward) cm in the body's own frame, the arm following by two-bone IK, hand and fingers keeping their
    turn; eased in and out over `window` = (start, full, full until, end) as fractions of the clip, so the rest of
    the clip is untouched. The untouched clips: <rig>.clips.bin<backup>. Returns the hand's acceleration before / after."""
    base = os.path.join(EXPORT, "ToyN%sRig" % cls)
    if not os.path.exists(base + ".clips.bin" + backup):
        shutil.copyfile(base + ".clips.bin", base + ".clips.bin" + backup)
    unit = json.load(open(base + ".head_clear.json"))["unit"]
    idx = json.load(open(base + ".clips.json")); bones = idx["bones"]; nb = len(bones); bi = {b: i for i, b in enumerate(bones)}
    with open(base + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4").copy()
    with open(base + ".clips.bin" + backup, "rb") as f:
        raw0 = np.frombuffer(f.read(), dtype="<f4")
    c = next(x for x in idx["clips"] if x["name"] == take)
    sl = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
    # chain=True: on top of what the clip holds now (a second move in the same clip: the other hand, another window)
    fr = (raw if chain else raw0)[sl].reshape(c["frames"], nb, 3, 4).astype(float); new = fr.copy(); n = len(fr)
    ua, la, hd = "bip_upperArm_" + side, "bip_lowerArm_" + side, "bip_hand_" + side
    other = "bip_upperArm_" + ("L" if side == "R" else "R")
    kids = [b for b in bones if b.endswith("_" + side) and b.split("_")[1] in ("thumb", "index", "middle", "ring", "pinky")]
    kids += [b for b in ("effect_hand_" + side,) + tuple(with_bones) if b in bi]
    ss = lambda x: x * x * (3 - 2 * x)
    t = np.arange(n) / max(n - 1, 1)
    w = np.ones(n) if window is None else ss(np.clip((t - window[0]) / (window[1] - window[0]), 0, 1)) * (1 - ss(np.clip((t - window[2]) / (window[3] - window[2]), 0, 1)))
    short = 0.0                                          # how far the arm fell short of the asked place (cm): 0 = reached
    for f in range(n):
        if w[f] <= 0:
            continue
        S_ = fr[f, bi[ua], :, 3]; E_ = fr[f, bi[la], :, 3]; H_ = fr[f, bi[hd], :, 3]
        out_ = S_ - fr[f, bi[other], :, 3]; out_ /= np.linalg.norm(out_)          # from the other shoulder to this one
        up_ = fr[f, bi["bip_head"], :, 3] - fr[f, bi["bip_pelvis"], :, 3]
        up_ -= out_ * (up_ @ out_); up_ /= np.linalg.norm(up_)
        fwd = np.cross(up_, out_) * (1.0 if side == "R" else -1.0)
        # which way is forward: the side the hand is on while it is at the face (the face looks forward)
        d_ = (out_ * shift[0] + up_ * shift[1] + fwd * shift[2]) / unit * w[f]
        # pole = (outwards, up, forward): which side of the line shoulder - hand the elbow goes (None: the clip's side)
        pl_ = (E_ - S_) + (E_ - H_) if pole is None else out_ * pole[0] + up_ * pole[1] + fwd * pole[2]
        k_, t_ = ik2(S_, H_ + d_, np.linalg.norm(E_ - S_), np.linalg.norm(H_ - E_), pl_)
        new[f, bi[ua], :, :3] = from_to(E_ - S_, k_ - S_) @ fr[f, bi[ua], :, :3]
        new[f, bi[la], :, :3] = from_to(H_ - E_, t_ - k_) @ fr[f, bi[la], :, :3]; new[f, bi[la], :, 3] = k_
        for b in [hd] + kids:
            new[f, bi[b], :, 3] = fr[f, bi[b], :, 3] + (t_ - H_)
        short = max(short, float(np.linalg.norm(t_ - (H_ + d_))) * unit)
    acc = lambda a_, b_: round(float(np.linalg.norm(np.diff(a_[:, bi[b_], :, 3], 2, axis=0), axis=1).max()), 2) if len(a_) > 2 else 0.0
    raw[sl] = new.astype("<f4").ravel()
    tmp = base + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(40):
        try:
            os.replace(tmp, base + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    else:
        raise OSError("clips.bin is locked: " + base)
    fz = int(np.argmax(w))
    Hh = fr[fz, bi["bip_head"]]
    return {"frames": n, "moved_frames": int((w > 0).sum()), "acc_hand": [acc(fr, hd), acc(new, hd)], "acc_elbow": [acc(fr, la), acc(new, la)], "short_cm": round(short, 2),
            "hand_from_head_cm_before": [round(float(x) * unit, 1) for x in (fr[fz, bi[hd], :, 3] - Hh[:, 3])],
            "hand_from_head_cm_after": [round(float(x) * unit, 1) for x in (new[fz, bi[hd], :, 3] - Hh[:, 3])]}


def straighten_back(cls, takes, steps=(("bip_spine_2", 6.0), ("bip_spine_3", 6.0)), head_keep=1.0, backup=".back0"):
    """A pose that reads hunched on the toy body (Sniper, select-character clips, Tho: "trong hoi gu"): the upper spine
    leans forward over the lower back and the big head hangs in front of it. Each (bone, degrees) in `steps` turns that
    bone and everything below it in the skeleton (chest, neck, head, both arms, the item) backwards about the bone's own
    position, round the horizontal side axis (the shoulder line); then the head is turned forward again by head_keep x
    the total, about its own position, so the face keeps looking where it did. The same turn on every frame.
    The untouched clips: <rig>.clips.bin<backup>."""
    base = os.path.join(EXPORT, "ToyN%sRig" % cls)
    if not os.path.exists(base + ".clips.bin" + backup):
        shutil.copyfile(base + ".clips.bin", base + ".clips.bin" + backup)
    idx = json.load(open(base + ".clips.json")); bones = idx["bones"]; nb = len(bones); bi = {b: i for i, b in enumerate(bones)}
    parents = json.load(open(base + ".json"))["parents"]
    par = parents if isinstance(parents, dict) else {bones[i]: (bones[q] if isinstance(q, int) and q >= 0 else q) for i, q in enumerate(parents)}

    def below(root):
        out = []
        for b in bones:
            q = par.get(b)                               # not the bone itself: it is turned once, by the caller
            while q in par and q is not None and q != -1:
                if q == root:
                    out.append(b); break
                q = par.get(q)
        return out
    with open(base + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4").copy()
    with open(base + ".clips.bin" + backup, "rb") as f:
        raw0 = np.frombuffer(f.read(), dtype="<f4")

    def rot(axis, deg):
        a_ = np.radians(deg); k = axis / (np.linalg.norm(axis) + 1e-12)
        K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        return np.eye(3) + np.sin(a_) * K + (1 - np.cos(a_)) * (K @ K)
    out = {}
    for take in takes:
        c = next((x for x in idx["clips"] if x["name"] == take), None)
        if c is None:
            continue
        sl = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
        new = raw0[sl].reshape(c["frames"], nb, 3, 4).astype(float).copy()
        lean0 = lean1 = 0.0
        for f in range(len(new)):
            P = lambda b: new[f, bi[b], :, 3]
            up = P("bip_head") - 0.5 * (P("bip_foot_L") + P("bip_foot_R")); up /= np.linalg.norm(up)
            side = P("bip_upperArm_R") - P("bip_upperArm_L"); side -= up * (side @ up); side /= np.linalg.norm(side)
            fwd = P("bip_head") - P("bip_spine_1"); fwd -= up * (fwd @ up) + side * (fwd @ side)       # the way the head hangs out
            if f == 0:
                lean0 = float(np.linalg.norm(fwd))
            if np.linalg.norm(fwd) < 1e-6:
                continue
            fwd /= np.linalg.norm(fwd)
            axis = np.cross(fwd, up)                    # turning about it by +deg carries "up" towards -fwd... checked below
            total = 0.0
            for bone, deg in steps:
                piv = P(bone).copy()
                R = rot(axis, deg)
                if ((R @ (P("bip_head") - piv)) @ fwd) > ((P("bip_head") - piv) @ fwd):
                    R = rot(axis, -deg)
                for b in [bone] + below(bone):
                    new[f, bi[b], :, :3] = R @ new[f, bi[b], :, :3]
                    new[f, bi[b], :, 3] = R @ (new[f, bi[b], :, 3] - piv) + piv
                total += deg
            if head_keep:
                piv = P("bip_head").copy(); R = rot(axis, total * head_keep)
                # the opposite way of the steps
                probe = rot(axis, 1.0) @ up
                if (probe @ fwd) < 0:
                    R = rot(axis, -total * head_keep)
                for b in ["bip_head"] + below("bip_head"):
                    new[f, bi[b], :, :3] = R @ new[f, bi[b], :, :3]
                    new[f, bi[b], :, 3] = R @ (new[f, bi[b], :, 3] - piv) + piv
            if f == 0:
                h = P("bip_head") - P("bip_spine_1"); lean1 = float(h @ fwd)
        raw[sl] = new.astype("<f4").ravel()
        out[take] = {"frames": int(c["frames"]), "head_ahead_of_spine_1": [round(lean0, 2), round(lean1, 2)]}
    tmp = base + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(40):
        try:
            os.replace(tmp, base + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    else:
        raise OSError("clips.bin is locked: " + base)
    return out


def soldier(raise_r=(4.0, 27.0, 6.0), left_in=(-7.0, -4.0, 1.0), pole_r=(0.6, -1.0, 0.0), anim_raise=(4.0, 34.0, 6.0)):
    """The Soldier's select-character clips (popup weapon: RocketLauncher, weaponScale 2).
    Idle: the launcher stands on the floor beside him and, twice as long as the clip expects, its bell went 22 cm BELOW
    the floor: the right hand (with the launcher) is raised by raise_r. The left arm stuck out stiffly at 28 degrees:
    the hand comes in by left_in. Anim0l: the same two moves where the clip holds that pose (its end; the left arm
    also at its start), eased; in between the hands work the launcher and are left alone."""
    gun = ("weapon_bone", "weapon_bone_1", "weapon_bone_2", "weapon_bone_3")
    out = {"idle_R": shift_hand("Soldier", "selectionMenu_Idle", "R", raise_r, window=None, with_bones=gun, pole=pole_r)}
    out["idle_L"] = shift_hand("Soldier", "selectionMenu_Idle", "L", left_in, window=None, chain=True)
    out["anim_R"] = shift_hand("Soldier", "selectionMenu_Anim0l", "R", anim_raise, window=(0.70, 0.80, 2.0, 3.0), with_bones=gun, pole=pole_r)
    out["anim_L_end"] = shift_hand("Soldier", "selectionMenu_Anim0l", "L", left_in, window=(0.84, 0.93, 2.0, 3.0), chain=True)
    out["anim_L_start"] = shift_hand("Soldier", "selectionMenu_Anim0l", "L", left_in, window=(-2.0, -1.0, 0.07, 0.13), chain=True)
    # the clip opens with the launcher on the shoulder, 4-8 cm inside the helmet for its first 25 frames
    out["anim_R_start"] = shift_hand("Soldier", "selectionMenu_Anim0l", "R", (12.0, 0.0, 0.0), window=(-2.0, -1.0, 0.13, 0.22), with_bones=gun, chain=True)
    return out


def soldier_launcher(right=24.0, back=12.0, up=0.0):
    """The rocket launcher on the shoulder in every PRIMARY clip (stand, runs, jumps) lies 11-18 cm INSIDE the helmet:
    the toy's head is twice as wide and the launcher twice as thick. Both hands and the launcher are moved `right` cm
    out over the shoulder and `back` cm towards the body (so the left arm, nearly straight in the clip, still reaches
    its grip), the arms by IK; the same on every frame, so the loops stay loops. Originals: .clips.bin.gun0."""
    idx = json.load(open(os.path.join(EXPORT, "ToyNSoldierRig.clips.json")))
    takes = [c["name"] for c in idx["clips"] if c["name"].endswith("_PRIMARY") and c["name"].split("_")[0] in ("stand", "a", "jump") and "jumpland" not in c["name"]]
    gun = ("weapon_bone", "weapon_bone_1", "weapon_bone_L")
    out = {}
    for t in takes:
        r_ = shift_hand("Soldier", t, "R", (right, up, -back), window=None, with_bones=gun, backup=".gun0")
        l_ = shift_hand("Soldier", t, "L", (-right, up, -back), window=None, backup=".gun0", chain=True)
        out[t] = {"short_R": r_["short_cm"], "short_L": l_["short_cm"], "acc_R": r_["acc_hand"], "acc_L": l_["acc_hand"]}
    return out


def knife_grip(cls="Spy", takes=None, item="Knife", scale=1.0, blade_axis=(0.0, 1.0, 0.0), handle=(-6.4, 12.0),
               centre_shift=(0.0, 0.0, 0.0), side="R", backup=".knife0", fist_centre=None, fist_axis=None, handle_point=None, turn_hand=False):
    """A knife held by the toy fist (Spy, Tho: "anim cam dao ... bi veo qua, tay khong nam dung con dao"). The clips
    hold the knife where the OLD hand closed on it; the toy fist is wider, sits elsewhere round the hand bone, and the
    knife is scaled 2.5 x about weapon_bone (in the handle's lower third): the handle lay along the outside of the
    fingers. Per frame, in the hand's frame: the knife is turned the least way that lays its blade axis along the
    fist's tunnel (from the little finger's knuckle to the index finger's: the blade leaves on the thumb side, a
    forward grip), and moved so the middle of its handle is at the middle of the curled fingers (the mean of the
    circles through each finger's three joints) + centre_shift (hand frame, clip units).
    blade_axis / handle: in weapon_bone's frame (Unity axes, clip units): the blade's direction and the handle's ends
    along it (Knife: +y, handle -6.4 .. 12, blade to 28). scale = AlignBones.toyScale of the item (it scales about
    weapon_bone). The untouched clips: <rig>.clips.bin<backup>."""
    base = os.path.join(EXPORT, "ToyN%sRig" % cls)
    if not os.path.exists(base + ".clips.bin" + backup):
        shutil.copyfile(base + ".clips.bin", base + ".clips.bin" + backup)
    idx = json.load(open(base + ".clips.json")); bones = idx["bones"]; nb = len(bones); bi = {b: i for i, b in enumerate(bones)}
    if takes is None:
        # the base-layer clips the controller plays with the knife, and the select-character clips. NOT the additive
        # arm / body layers (their weapon_bone is a difference: changing it threw the knife about, acc 42 -> 145) and
        # not the unused MELEE_ALLCLASS / Melee_*Swing takes in the bake
        takes = ["stand_MELEE", "a_jumpfloat_MELEE", "a_jumpstart_MELEE"] + ["a_run%s_MELEE" % d for d in ("N", "NE", "E", "SE", "S", "SW", "W", "NW")] +                 ["SelectionMenu_Idle", "SelectionMenu_Anim01"]
    with open(base + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4").copy()
    with open(base + ".clips.bin" + backup, "rb") as f:
        raw0 = np.frombuffer(f.read(), dtype="<f4")
    F = np.array([-1.0, 1.0, 1.0])
    a_l = np.array(blade_axis) * F; a_l /= np.linalg.norm(a_l)
    h_l = a_l * (0.5 * (handle[0] + handle[1])) * scale
    if handle_point is not None:                  # the point of the item that goes to the fist's middle (weapon_bone frame)
        h_l = np.array(handle_point) * F * scale
    hd = "bip_hand_" + side
    fingers = [("bip_%s_%d_" % (n, j)) + side for n in ("index", "middle", "ring", "pinky") for j in range(3)]
    _par = json.load(open(base + ".json"))["parents"]
    hand_group = [hd] + [b for b in _below(bones, _par, hd) if not b.startswith("weapon_bone")]

    def circ(a, b, c):
        ab, ac = b - a, c - a; n = np.cross(ab, ac); nn = n @ n
        if nn < 1e-9:
            return (a + b + c) / 3
        return a + (np.cross(n, ab) * (ac @ ac) + np.cross(ac, n) * (ab @ ab)) / (2 * nn)
    out = {}
    for take in takes:
        c = next((x for x in idx["clips"] if x["name"] == take), None)
        if c is None:
            continue
        sl = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
        fr = raw0[sl].reshape(c["frames"], nb, 3, 4).astype(float); new = fr.copy()
        turn = []
        for f in range(len(fr)):
            R = fr[f, bi[hd], :, :3]; t = fr[f, bi[hd], :, 3]
            J = {b: fr[f, bi[b], :, 3] for b in fingers}
            cen = np.mean([circ(J["bip_%s_0_%s" % (n, side)], J["bip_%s_1_%s" % (n, side)], J["bip_%s_2_%s" % (n, side)]) for n in ("index", "middle", "ring", "pinky")], 0)
            cen = cen + R @ np.array(centre_shift)
            bt = J["bip_index_0_" + side] - J["bip_pinky_0_" + side]; bt /= np.linalg.norm(bt)
            if fist_centre is not None:            # a fist moulded in the mesh (hand frame = the Blender rest hand frame)
                cen = t + R @ (np.array(fist_centre) + np.array(centre_shift))
                bt = -(R @ np.array(fist_axis)); bt /= np.linalg.norm(bt)
            W = fr[f, bi["weapon_bone"]]
            bw = W[:, :3] @ a_l
            turn.append(float(np.degrees(np.arccos(np.clip(bw @ bt, -1, 1)))))
            if turn_hand:
                # keep the item's turn (a gun keeps the clip's aim: turning the revolver to fit the fist tipped its
                # barrel up 20-31 deg, Tho: "chia sung chech len") and turn the HAND about the wrist instead, so the
                # fist's tunnel lies along the grip; then move the item so its grip point is in the moved fist
                Rh = from_to(bt, bw); w0 = fr[f, bi[hd], :, 3].copy()
                for b in hand_group:
                    new[f, bi[b], :, :3] = Rh @ fr[f, bi[b], :, :3]; new[f, bi[b], :, 3] = Rh @ (fr[f, bi[b], :, 3] - w0) + w0
                cen2 = Rh @ (cen - w0) + w0
                new[f, bi["weapon_bone"], :, 3] = cen2 - W[:, :3] @ h_l
                continue
            Rm = from_to(bw, bt)
            Wr = Rm @ W[:, :3]
            new[f, bi["weapon_bone"], :, :3] = Wr
            new[f, bi["weapon_bone"], :, 3] = cen - Wr @ h_l
        raw[sl] = new.astype("<f4").ravel()
        acc = lambda a_: round(float(np.linalg.norm(np.diff(a_[:, bi["weapon_bone"], :, 3], 2, axis=0), axis=1).max()), 2) if len(a_) > 2 else 0.0
        out[take] = {"frames": int(c["frames"]), "turn_deg": [round(min(turn), 1), round(max(turn), 1)], "acc": [acc(fr), acc(new)]}
    tmp = base + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(40):
        try:
            os.replace(tmp, base + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    else:
        raise OSError("clips.bin is locked: " + base)
    return out


def _load(cls):
    base = os.path.join(EXPORT, "ToyN%sRig" % cls)
    idx = json.load(open(base + ".clips.json")); bones = idx["bones"]; bi = {b: i for i, b in enumerate(bones)}
    parents = json.load(open(base + ".json"))["parents"]
    with open(base + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4").copy()
    return base, idx, bones, bi, parents, raw


def _save(base, raw):
    tmp = base + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(40):
        try:
            os.replace(tmp, base + ".clips.bin"); return
        except OSError:
            import time; time.sleep(0.5)
    raise OSError("clips.bin is locked: " + base)


def _below(bones, parents, root):
    out = []
    for b in bones:
        q = parents.get(b)
        while q:
            if q == root:
                out.append(b); break
            q = parents.get(q)
    return out


def tilt_upper(cls, takes, back_deg=0.0, left_deg=0.0, pivot="bip_spine_0", head_keep=0.0):
    """Leans the upper body (pivot and everything above it: chest, arms, held item, head) back by back_deg and towards
    the character's left by left_deg, about the pivot, round the clip world's axes (x = side, +x = left; -y = up;
    -z = forward: measured on stand_MELEE, where the knees bend towards -z). head_keep: the head turned back by that
    share of the total so the face keeps its pitch. Works on the clips AS THEY ARE (run it after knife_grip /
    shift_hand: those rewrite their takes from their backups). Spy menu clips (Tho: "nhan vat do bi nga ve phia truoc")."""
    base, idx, bones, bi, parents, raw = _load(cls); nb = len(bones)

    def rot(axis, deg):
        a_ = np.radians(deg); k = np.array(axis, float); k /= np.linalg.norm(k)
        K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        return np.eye(3) + np.sin(a_) * K + (1 - np.cos(a_)) * (K @ K)
    group = [pivot] + _below(bones, parents, pivot)
    hgroup = ["bip_head"] + _below(bones, parents, "bip_head")
    out = {}
    for take in takes:
        c = next((x for x in idx["clips"] if x["name"] == take), None)
        if c is None:
            continue
        sl = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
        fr = raw[sl].reshape(c["frames"], nb, 3, 4).astype(float)
        # signs: back = the head goes to +z, left = the head goes to +x
        f0 = fr[0]; piv = f0[bi[pivot], :, 3]; h = f0[bi["bip_head"], :, 3] - piv
        Rb = rot((1, 0, 0), back_deg); Rb = Rb if (Rb @ h)[2] >= h[2] else rot((1, 0, 0), -back_deg)
        Rl = rot((0, 0, 1), left_deg); Rl = Rl if (Rl @ h)[0] >= h[0] else rot((0, 0, 1), -left_deg)
        R = Rl @ Rb
        Rh = np.linalg.inv(R) if head_keep else None
        before = f0[bi["bip_head"], :, 3].copy()
        for f in range(len(fr)):
            piv = fr[f, bi[pivot], :, 3].copy()
            for b in group:
                fr[f, bi[b], :, :3] = R @ fr[f, bi[b], :, :3]; fr[f, bi[b], :, 3] = R @ (fr[f, bi[b], :, 3] - piv) + piv
            if head_keep:
                hp = fr[f, bi["bip_head"], :, 3].copy()
                ang_ = np.arccos(np.clip((np.trace(Rh) - 1) / 2, -1, 1))
                ax_ = np.array([Rh[2, 1] - Rh[1, 2], Rh[0, 2] - Rh[2, 0], Rh[1, 0] - Rh[0, 1]])
                Rk = rot(ax_, np.degrees(ang_) * head_keep) if np.linalg.norm(ax_) > 1e-9 else np.eye(3)
                for b in hgroup:
                    fr[f, bi[b], :, :3] = Rk @ fr[f, bi[b], :, :3]; fr[f, bi[b], :, 3] = Rk @ (fr[f, bi[b], :, 3] - hp) + hp
        raw[sl] = fr.astype("<f4").ravel()
        out[take] = {"head_moved": [round(float(x), 2) for x in fr[0, bi["bip_head"], :, 3] - before]}
    _save(base, raw)
    return out


def legs_apart(cls, takes, extra=10.0, pole_out=0.0):
    """The feet set further apart sideways: each foot (with its toes) moved extra/2 clip units outwards along the
    hips' line, the leg solved again by two-bone IK (hip fixed, knee on the clip's side, a little outwards: pole_out),
    the foot keeping its turn and its height. For a toy whose fat thighs went through each other when the clip
    stands with the knees close together (Spy menu clips, Tho: "chan bi xuyen vao nhau")."""
    base, idx, bones, bi, parents, raw = _load(cls); nb = len(bones)
    out = {}
    for take in takes:
        c = next((x for x in idx["clips"] if x["name"] == take), None)
        if c is None:
            continue
        sl = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
        fr = raw[sl].reshape(c["frames"], nb, 3, 4).astype(float)
        before = [float(fr[0, bi["bip_knee_L"], 0, 3] - fr[0, bi["bip_knee_R"], 0, 3]), float(fr[0, bi["bip_foot_L"], 0, 3] - fr[0, bi["bip_foot_R"], 0, 3])]
        for f in range(len(fr)):
            sd = fr[f, bi["bip_hip_L"], :, 3] - fr[f, bi["bip_hip_R"], :, 3]; sd[1] = 0.0; sd /= np.linalg.norm(sd)
            for side, sg in (("L", 1.0), ("R", -1.0)):
                hip, knee, foot = ("bip_hip_" + side, "bip_knee_" + side, "bip_foot_" + side)
                S_ = fr[f, bi[hip], :, 3]; E_ = fr[f, bi[knee], :, 3]; H_ = fr[f, bi[foot], :, 3]
                d_ = sd * sg * extra * 0.5
                # pole: forward only (clip world -z) + pole_out sideways. The clip's own bend direction with 0.3 outwards
                # bowed the knees out 3.3 cm (Tho: "chan hoi bi vong kieng")
                pole = np.array([0.0, 0.0, -1.0]) * np.linalg.norm(E_ - S_) + sd * sg * pole_out * np.linalg.norm(E_ - S_)
                k_, t_ = ik2(S_, H_ + d_, np.linalg.norm(E_ - S_), np.linalg.norm(H_ - E_), pole)
                short_ = max(locals().get("short_", 0.0), float(np.linalg.norm(t_ - (H_ + d_))))
                fr[f, bi[hip], :, :3] = from_to(E_ - S_, k_ - S_) @ fr[f, bi[hip], :, :3]
                fr[f, bi[knee], :, :3] = from_to(H_ - E_, t_ - k_) @ fr[f, bi[knee], :, :3]; fr[f, bi[knee], :, 3] = k_
                for b in [foot] + _below(bones, parents, foot):
                    fr[f, bi[b], :, 3] = fr[f, bi[b], :, 3] + (t_ - H_)
        raw[sl] = fr.astype("<f4").ravel()
        out[take] = {"short": round(float(locals().get("short_", 0.0)), 2), "knees_x_before_after": [round(before[0], 1), round(float(fr[0, bi["bip_knee_L"], 0, 3] - fr[0, bi["bip_knee_R"], 0, 3]), 1)],
                     "feet_x_before_after": [round(before[1], 1), round(float(fr[0, bi["bip_foot_L"], 0, 3] - fr[0, bi["bip_foot_R"], 0, 3]), 1)]}
    _save(base, raw)
    return out


def hand_turn(cls, take, side="R", blade_axis=(0.0, 1.0, 0.0), target=(-0.25, 0.55, -0.8), weight=1.0, max_bend=None, ref=0, ramp=None):
    """Turns the hand (with its fingers and the held item) about the wrist so the item's blade points along `target`
    (clip world: +x left, +y DOWN, -z forward for the Spy; the Engineer's clip world is +x left, +y back, +z up; side
    component flipped for the left hand), the least turn, scaled by weight. The same on every frame of the take (the
    hand keeps the clip's small motion). Works on the clip as it is.
    ref: the frame the turn is worked out on; ramp = (first, last) frame: the turn eases in between them (smoothstep),
    none before (Engineer, SelectionMenu_Anim01: it holds the idle's pose from frame 28 on)."""
    base, idx, bones, bi, parents, raw = _load(cls); nb = len(bones)
    c = next(x for x in idx["clips"] if x["name"] == take)
    sl = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
    fr = raw[sl].reshape(c["frames"], nb, 3, 4).astype(float)
    hd = "bip_hand_" + side; group = [hd] + _below(bones, parents, hd)
    if "weapon_bone" in bi and "weapon_bone" not in group:
        group.append("weapon_bone")
    F = np.array([-1.0, 1.0, 1.0]); a_l = np.array(blade_axis) * F; a_l /= np.linalg.norm(a_l)
    tg = np.array(target, float); tg[0] *= (1.0 if side == "R" else -1.0); tg /= np.linalg.norm(tg)
    if ref < 0:
        ref = len(fr) + ref
    W0 = fr[ref, bi["weapon_bone"], :, :3] @ a_l
    R0 = from_to(W0, tg)
    ang = float(np.degrees(np.arccos(np.clip(W0 @ tg, -1, 1))))
    if weight != 1.0:
        k = np.cross(W0, tg); k /= np.linalg.norm(k)
        a_ = np.radians(ang * weight); K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        R0 = np.eye(3) + np.sin(a_) * K + (1 - np.cos(a_)) * (K @ K)
    bend = twist = None
    if max_bend is not None:
        # swing-twist about the forearm: the twist (pronation) is hidden by the cuff, the swing is the wrist bending
        # (95 deg of it read as a broken wrist): keep the twist whole, cap the swing
        u = fr[0, bi[hd], :, 3] - fr[0, bi["bip_lowerArm_" + side], :, 3]; u /= np.linalg.norm(u)
        qw = np.sqrt(max(1e-12, 1 + np.trace(R0))) / 2
        qv = np.array([R0[2, 1] - R0[1, 2], R0[0, 2] - R0[2, 0], R0[1, 0] - R0[0, 1]]) / (4 * qw)
        tv = u * (qv @ u); tq = np.append(tv, qw); tq /= np.linalg.norm(tq)
        def qmat(q):
            x, y, z, w_ = q
            return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w_), 2 * (x * z + y * w_)],
                             [2 * (x * y + z * w_), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w_)],
                             [2 * (x * z - y * w_), 2 * (y * z + x * w_), 1 - 2 * (x * x + y * y)]])
        Rt = qmat(tq); Rs = R0 @ Rt.T
        sa = float(np.degrees(np.arccos(np.clip((np.trace(Rs) - 1) / 2, -1, 1))))
        twist = float(np.degrees(2 * np.arccos(np.clip(abs(tq[3]), -1, 1)))); bend = sa
        if sa > max_bend:
            ax_ = np.array([Rs[2, 1] - Rs[1, 2], Rs[0, 2] - Rs[2, 0], Rs[1, 0] - Rs[0, 1]]); ax_ /= np.linalg.norm(ax_)
            a_ = np.radians(max_bend); K = np.array([[0, -ax_[2], ax_[1]], [ax_[2], 0, -ax_[0]], [-ax_[1], ax_[0], 0]])
            Rs = np.eye(3) + np.sin(a_) * K + (1 - np.cos(a_)) * (K @ K)
        R0 = Rs @ Rt
    # axis-angle of the full turn, so a ramp can scale it per frame
    ca = np.clip((np.trace(R0) - 1) / 2, -1, 1); a0 = float(np.arccos(ca))
    k0 = np.array([R0[2, 1] - R0[1, 2], R0[0, 2] - R0[2, 0], R0[1, 0] - R0[0, 1]])
    k0 = k0 / (np.linalg.norm(k0) + 1e-12)
    K0 = np.array([[0, -k0[2], k0[1]], [k0[2], 0, -k0[0]], [-k0[1], k0[0], 0]])
    for f in range(len(fr)):
        Rf = R0
        if ramp is not None:
            x_ = float(np.clip((f - ramp[0]) / max(ramp[1] - ramp[0], 1), 0, 1)); s_ = x_ * x_ * (3 - 2 * x_)
            if s_ <= 0:
                continue
            Rf = np.eye(3) + np.sin(a0 * s_) * K0 + (1 - np.cos(a0 * s_)) * (K0 @ K0)
        w = fr[f, bi[hd], :, 3].copy()
        for b in group:
            fr[f, bi[b], :, :3] = Rf @ fr[f, bi[b], :, :3]; fr[f, bi[b], :, 3] = Rf @ (fr[f, bi[b], :, 3] - w) + w
    raw[sl] = fr.astype("<f4").ravel(); _save(base, raw)
    W1 = R0 @ W0
    return {"turn_deg": round(ang * weight, 1), "bend_deg": None if bend is None else round(bend, 1), "twist_deg": None if twist is None else round(twist, 1),
            "blade_off_target_deg": round(float(np.degrees(np.arccos(np.clip(W1 @ tg, -1, 1)))), 1)}


def wrist_pose(cls, takes, side="R", max_bend=20.0, blade_axis=(0.0, 1.0, 0.0), target=(-0.25, 0.55, -0.8), rest_offset=6.9):
    """Straightens a wrist the old clip keeps cocked (Spy, SelectionMenu_Idle: the right hand bent 72 deg against the
    forearm; on the toy's big rigid fist it read as a broken wrist, Tho: "tay bi gap"). Per frame: the hand (fingers,
    held item) is swung about the wrist so its bend from the forearm is at most max_bend (rest_offset = the bend of
    the rest pose, which counts as straight); then ONE twist about the forearm for the whole take (worked out on frame 0)
    turns the item's blade as near to `target` (clip world, +x left, +y down, -z forward) as a twist can.
    Works on the clips as they are."""
    base, idx, bones, bi, parents, raw = _load(cls); nb = len(bones)
    hd, la = "bip_hand_" + side, "bip_lowerArm_" + side
    group = [hd] + _below(bones, parents, hd)
    if "weapon_bone" in bi and "weapon_bone" not in group:
        group.append("weapon_bone")
    F = np.array([-1.0, 1.0, 1.0]); a_l = np.array(blade_axis) * F; a_l /= np.linalg.norm(a_l)
    tg = np.array(target, float); tg[0] *= (1.0 if side == "R" else -1.0); tg /= np.linalg.norm(tg)
    sgn = 1.0 if side == "R" else -1.0

    def rot(axis, a_):
        k = axis / (np.linalg.norm(axis) + 1e-12); K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        return np.eye(3) + np.sin(a_) * K + (1 - np.cos(a_)) * (K @ K)
    out = {}
    for take in takes:
        c = next((x for x in idx["clips"] if x["name"] == take), None)
        if c is None:
            continue
        sl = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
        fr = raw[sl].reshape(c["frames"], nb, 3, 4).astype(float)
        bends = []; twist = None
        for f in range(len(fr)):
            w = fr[f, bi[hd], :, 3].copy()
            fa = w - fr[f, bi[la], :, 3]; fa /= np.linalg.norm(fa)
            hy = fr[f, bi[hd], :, :3][:, 1] * sgn
            b = float(np.degrees(np.arccos(np.clip(fa @ hy, -1, 1)))); bends.append(b)
            lim = max_bend + rest_offset
            if b > lim:
                R1 = rot(np.cross(hy, fa), np.radians(b - lim))
                for bn in group:
                    fr[f, bi[bn], :, :3] = R1 @ fr[f, bi[bn], :, :3]; fr[f, bi[bn], :, 3] = R1 @ (fr[f, bi[bn], :, 3] - w) + w
            if twist is None:                      # one twist for the take, from frame 0
                bl = fr[f, bi["weapon_bone"], :, :3] @ a_l
                p_b = bl - fa * (bl @ fa); p_t = tg - fa * (tg @ fa)
                twist = float(np.arctan2(np.cross(p_b, p_t) @ fa, p_b @ p_t)) if np.linalg.norm(p_b) > 1e-6 and np.linalg.norm(p_t) > 1e-6 else 0.0
            R2 = rot(fa, twist)
            for bn in group:
                fr[f, bi[bn], :, :3] = R2 @ fr[f, bi[bn], :, :3]; fr[f, bi[bn], :, 3] = R2 @ (fr[f, bi[bn], :, 3] - w) + w
        bl = fr[0, bi["weapon_bone"], :, :3] @ a_l
        raw[sl] = fr.astype("<f4").ravel()
        out[take] = {"bend_before": [round(min(bends), 1), round(max(bends), 1)], "twist_deg": round(float(np.degrees(twist)), 1),
                     "blade_off_target_deg": round(float(np.degrees(np.arccos(np.clip(bl @ tg, -1, 1)))), 1)}
    _save(base, raw)
    return out


def spy(scale=1.0, centre_shift=(0.0, 0.0, 0.0), menu_back=7.0, menu_left=4.0, menu_legs=8.0, menu_hand=(-7.0, 1.0, 3.0), menu_blade=(-0.25, 0.55, -0.8), menu_wrist=1.0):
    """The Spy: the knife into the toy fist on the melee and select-character clips. Since round 3 the right fist is
    moulded in the mesh (fingers rigid on the hand): its cavity's middle and axis (index -> little finger), in the hand's
    frame, are in fix_args["fist_R"] of blend/ToyNSpy.blend."""
    out = knife_grip("Spy", scale=scale, centre_shift=centre_shift, fist_centre=(3.54, 6.8, -0.16), fist_axis=(0.62, -0.3, 0.725))
    # the revolver in the same rigid fist: its grip's axis (bottom -> frame) along the fist's tunnel, the upper half of
    # the grip in the fist (grip measured in Unity: export/spy_revolver_pts.json)
    a_ = np.array([-0.028, 0.93, 0.365]); c_ = np.array([-0.15, -7.96, -4.49]) + a_ * 2.5
    rev = ["stand_SECONDARY", "a_jumpfloat_SECONDARY", "a_jumpstart_SECONDARY"] + ["a_run%s_SECONDARY" % d for d in ("N", "NE", "E", "SE", "S", "SW", "W", "NW")]
    out.update(knife_grip("Spy", takes=rev, item="Revolver", blade_axis=tuple(a_), fist_centre=(3.54, 6.8, -0.16), fist_axis=(0.62, -0.3, 0.725), handle_point=tuple(c_), turn_hand=True))
    # the select-character / Home clips (Tho: knife held more naturally, less leaning forward, legs not through each
    # other). AFTER knife_grip: it rewrites its takes from the .knife0 backup
    menu = ("SelectionMenu_Idle", "SelectionMenu_Anim01")
    out["menu_tilt"] = tilt_upper("Spy", menu, back_deg=menu_back, left_deg=menu_left, head_keep=0.5)
    out["menu_legs"] = legs_apart("Spy", menu, extra=menu_legs)
    out["menu_hand"] = shift_hand("Spy", "SelectionMenu_Idle", "R", menu_hand, window=None, with_bones=("weapon_bone",), pole=(0.3, -1.0, -0.5), chain=True)
    # the old clip cocks the right wrist 72 deg (Idle) / 38 deg (Anim01): straighten to 20, then twist the knife forward
    # (round 4 used hand_turn: a capped bend towards the target, which kept the wrist bent 64 deg)
    out["menu_wrist"] = wrist_pose("Spy", menu, "R", max_bend=20.0, target=menu_blade)
    return out


def sniper(shift=(13.0, 0.0, 0.0), idle_shift=(-9.0, -11.4, 7.4), idle_pole=(0.5, -1.0, -0.6), back_steps=(("bip_spine_1", 4.0), ("bip_spine_2", 7.0), ("bip_spine_3", 7.0))):
    """The Sniper's select-character clips. Anim01: the left hand out of the cheek while it goes up to the glasses.
    Idle: the right arm holding the rifle was folded to 68 degrees with the hand out beside the shoulder (Tho: "tay
    ... gap di dang"); the hand (with the rifle: with_bones) is brought to where Anim01 holds it relative to the
    shoulder, in front of the hip, which opens the elbow to about 86 degrees and lets the two clips meet."""
    out = {"Anim01": shift_hand("Sniper", "SelectionMenu_Anim01", "L", shift)}
    out["Idle"] = shift_hand("Sniper", "SelectionMenu_Idle", "R", idle_shift, window=None, with_bones=("weapon_bone", "weapon_bone_1"), pole=idle_pole)
    # last: the back upright (reads <rig>.clips.bin.back0, which was made AFTER the two hand moves above: if their
    # numbers change, delete .back0 first)
    out["back"] = straighten_back("Sniper", ("SelectionMenu_Idle", "SelectionMenu_Anim01"), back_steps)
    return out


def shrink_carry(cls, takes, k, side="L", pivot="weapon_bone", with_bones=("weapon_bone_1",), backup=".carry0"):
    """An item carried on the shoulder is made smaller than the guns (the Engineer's tool box: AlignBones.toyScale
    0.62 on top of weaponScale 2.3; at 2.3 it was bigger than his head). The clips were baked for the big item, so
    the hand that steadies it now hovers above it. Per frame the wrist goes to pivot + k x (wrist - pivot), i.e. it
    keeps its place ON the item as the item shrinks about `pivot` (the bone the item hangs on); the arm follows by
    two-bone IK with the elbow on the clip's side, the hand keeps its turn. Smooth by construction (a fixed share of
    the clip's own offset). with_bones: the item's OTHER bones go the same way (the tool box's handle rides
    weapon_bone_1, 43 units from weapon_bone: each bone shrinking about itself left the handle floating above the
    box). Reads <rig>.clips.bin<backup> (made on the first run)."""
    base = os.path.join(EXPORT, "ToyN%sRig" % cls)
    if not os.path.exists(base + ".clips.bin" + backup):
        shutil.copyfile(base + ".clips.bin", base + ".clips.bin" + backup)
    idx = json.load(open(base + ".clips.json"))
    bones = idx["bones"]; nb = len(bones); bi = {b: i for i, b in enumerate(bones)}
    with open(base + ".clips.bin", "rb") as f:
        raw = np.frombuffer(f.read(), dtype="<f4").copy()
    with open(base + ".clips.bin" + backup, "rb") as f:
        raw0 = np.frombuffer(f.read(), dtype="<f4")
    ua, la, hd = "bip_upperArm_" + side, "bip_lowerArm_" + side, "bip_hand_" + side
    kids = [b for b in bones if b.endswith("_" + side) and b.split("_")[1] in ("thumb", "index", "middle", "ring", "pinky")] + [b for b in ("effect_hand_" + side,) if b in bi]
    out = {}
    for take in takes:
        c = next((x for x in idx["clips"] if x["name"] == take), None)
        if c is None:
            continue
        sl = slice(c["offset"], c["offset"] + c["frames"] * nb * 12)
        fr = raw0[sl].reshape(c["frames"], nb, 3, 4).astype(float); new = fr.copy()
        dist = []; miss = 0.0
        for f in range(len(fr)):
            P = fr[f, bi[pivot], :, 3]; S = fr[f, bi[ua], :, 3]; E = fr[f, bi[la], :, 3]; H = fr[f, bi[hd], :, 3]
            dist.append(float(np.linalg.norm(H - P)))
            for b in with_bones:
                if b in bi:
                    new[f, bi[b], :, 3] = P + k * (fr[f, bi[b], :, 3] - P)
            T = P + k * (H - P)
            kk, tt = ik2(S, T, np.linalg.norm(E - S), np.linalg.norm(H - E), (E - S) + (E - H))
            miss = max(miss, float(np.linalg.norm(tt - T)))
            new[f, bi[ua], :, :3] = from_to(E - S, kk - S) @ fr[f, bi[ua], :, :3]
            new[f, bi[la], :, :3] = from_to(H - E, tt - kk) @ fr[f, bi[la], :, :3]; new[f, bi[la], :, 3] = kk
            for b in [hd] + kids:
                new[f, bi[b], :, 3] = fr[f, bi[b], :, 3] + (tt - H)
        acc = lambda a_, b_: round(float(np.linalg.norm(np.diff(a_[:, bi[b_], :, 3], 2, axis=0), axis=1).max()), 2) if len(a_) > 2 else 0.0
        raw[sl] = new.astype("<f4").ravel()
        out[take] = {"frames": len(fr), "hand_to_pivot_units": [round(min(dist), 1), round(max(dist), 1)], "miss": round(miss, 2), "acc_hand": [acc(fr, hd), acc(new, hd)], "acc_elbow": [acc(fr, la), acc(new, la)]}
    tmp = base + ".clips.bin.tmp"
    with open(tmp, "wb") as f:
        f.write(raw.tobytes())
    for attempt in range(40):
        try:
            os.replace(tmp, base + ".clips.bin"); break
        except OSError:
            import time; time.sleep(0.5)
    else:
        raise OSError("clips.bin is locked: " + base)
    return out


def engineer(hand_shift=(0.0, -14.0, 0.0), wrench_back=(-0.2, 0.97, 0.05), wrench_ramp=(14, 28), wrench_weight=0.3, wrench_max_bend=None, wrench_lift=10.0, left_bend=(0.0, 1.5, 3.0)):
    """The Engineer's select-character clips. The popup shows the WRENCH (ConfigManager.classMenuWeapon), which the
    clips rest on the right shoulder with the hand folded up beside the ear: on the toy the wrench lies inside the
    head (0.36 of its radius) and the arm is bent double ("tay phải cầm cờ lê gập gắt, cờ lê xuyên qua đầu").
    The hand is lowered 14 cm in front of the shoulder (arm by IK); the wrench then clears the head with no wrist
    turn at all. Constant on the idle, eased in over frames 14-28 of Anim01, which holds the idle's pose from there
    to its end. (A first try turned the wrist 29 degrees instead: out of the head, the arm still bent double.)"""
    out = clear_head("Engineer", takes=("SelectionMenu_Idle",), gun="Wrench", power=2.0, max_wrist=60.0, hand_shift=hand_shift)
    deg = (out["SelectionMenu_Idle"].get("wrist_deg") or [0.0, 0.0])[1]
    out.update(clear_head("Engineer", takes=("SelectionMenu_Anim01",), gun="Wrench", power=2.0, ramp=(14, 28, deg), hand_shift=hand_shift))
    # v2 model (29 Nov 2026, Tho: "cờ lê đang bị xuyên qua vai"): the clip lays the wrench across the back of the neck
    # (from the hand at the front of the right shoulder towards the spine and down: 10.8-12 cm into the shoulder on the
    # thicker toy body). The hand turns about the wrist so the wrench points straight back over the shoulder, a little
    # outwards (Engineer clip world: +x left, +y back, +z up): 0 cm in the body. Anim01 eases into it where it settles
    # into the idle's pose.
    # Round 4 (Tho: "bị đẩy ra ngoài quá rồi. nó có thể xuyên một chút vào người cũng được, phải liền mạch với anim
    # trước đó"): only wrench_weight of the full turn, eased in over the same frames as the hand's lowering (during the
    # swing up, not after it); Anim01 ends on exactly the idle's pose, so the two clips join.
    # Rounds 4-6 turned it towards wrench_back; Tho then (round 7): "dùng lại anim cũ đi, cờ lê vẫn để chéo ra phía sau
    # gáy, chỉ cần nhấc lên một chút cho khỏi đâm xuyên quá sâu vào thân": the clip's diagonal is kept (wrench_weight
    # 0) and the wrench is only LIFTED: its far end raised wrench_lift degrees about the wrist, in the vertical plane
    # through its own direction.
    if wrench_weight:
        out["turn_idle"] = hand_turn("Engineer", "SelectionMenu_Idle", "R", (0.0, 1.0, 0.0), wrench_back, weight=wrench_weight, max_bend=wrench_max_bend)
        out["turn_anim"] = hand_turn("Engineer", "SelectionMenu_Anim01", "R", (0.0, 1.0, 0.0), wrench_back, weight=wrench_weight, max_bend=wrench_max_bend, ref=-1, ramp=wrench_ramp)
    if wrench_lift:
        base, idx, bones, bi, parents, raw = _load("Engineer"); nb = len(bones)
        c = next(x for x in idx["clips"] if x["name"] == "SelectionMenu_Idle")
        W = raw[c["offset"]:c["offset"] + nb * 12].reshape(nb, 3, 4).astype(float)[bi["weapon_bone"]]
        d = W[:, :3] @ np.array([0.0, 1.0, 0.0]); d /= np.linalg.norm(d)        # the wrench, clip world (+z up)
        up = np.array([0.0, 0.0, 1.0]); h = d - up * (d @ up); h /= np.linalg.norm(h)
        el = np.arctan2(d @ up, d @ h) + np.radians(wrench_lift)
        tg = h * np.cos(el) + up * np.sin(el)                                 # clip world, as hand_turn takes it for "R"
        out["lift_idle"] = hand_turn("Engineer", "SelectionMenu_Idle", "R", (0.0, 1.0, 0.0), tuple(tg))
        out["lift_anim"] = hand_turn("Engineer", "SelectionMenu_Anim01", "R", (0.0, 1.0, 0.0), tuple(tg), ref=-1, ramp=wrench_ramp)
    # Round 8 (Tho: "tay trái đang để thẳng quá, cho nó hơi gập nhẹ cho tự nhiên"): the free left arm hangs dead straight
    # (180 deg) on the idle and from about 40% of Anim01 on (Anim01 ends on the idle's pose). The hand goes forward and
    # up by left_bend (outwards, up, forward cm), arm by IK with the elbow behind: the same on the idle and eased in on
    # Anim01 where its arm has straightened, so the clips still join.
    if left_bend:
        out["left_idle"] = shift_hand("Engineer", "SelectionMenu_Idle", "L", left_bend, window=None, pole=(0.3, 0.0, -1.0), chain=True)
        out["left_anim"] = shift_hand("Engineer", "SelectionMenu_Anim01", "L", left_bend, window=(0.30, 0.45, 2.0, 3.0), pole=(0.3, 0.0, -1.0), chain=True)
    return out


def engineer_box(k=0.9, shift=(16.0, -28.0, 2.0)):
    """The clips that carry the tool box (base layer of BOX), for the box at AlignBones.toyScale k (both ToolBox
    prefabs: Resources/Weapons is the one the match uses, WorkShop/Items the editor previews).
    v2 model (Tho: "hộp dụng cụ đang bị to quá xuyên qua đầu"): the clips carry the box right behind the neck at the
    head's height; the toy head is twice as big, so even at 0.5 it sat 12-19 cm inside the head. Then the box and the
    left hand that holds its handle are moved by `shift` = (outwards, up, forward) cm in the body's frame, arm by IK,
    the same on every frame."""
    idx = json.load(open(os.path.join(EXPORT, "ToyNEngineerRig.clips.json")))
    add = set(x.lower() for x in idx.get("additive", []))
    box = tuple(c["name"] for c in idx["clips"] if "building_deployed" in c["name"].lower() and c["name"].lower() not in add
                and not c["name"].lower().startswith(("jumpland", "layer", "attack")))
    out = shrink_carry("Engineer", box, k)
    if shift:
        for t in box:
            r_ = shift_hand("Engineer", t, "L", shift, window=None, with_bones=("weapon_bone", "weapon_bone_1"), chain=True)
            out[t]["shift_short_cm"] = r_.get("short_cm")
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("scout", "engineer", "sniper", "soldier", "spy"):
        o_ = {"scout": scout, "engineer": engineer, "sniper": sniper, "soldier": soldier, "spy": spy}[sys.argv[1]]()
        if sys.argv[1] == "engineer":
            o_.update(engineer_box())
        if sys.argv[1] == "soldier":
            o_.update(soldier_launcher())
        print(json.dumps(o_, indent=1)); sys.exit(0)
    kw = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
    out = run(**kw)
    out.update(hose_to_pack())
    out.update(additive_follow())
    out.update(right_gun())
    print(json.dumps(out, indent=1))
