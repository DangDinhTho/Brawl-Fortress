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


if __name__ == "__main__":
    kw = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
    out = run(**kw)
    out.update(hose_to_pack())
    out.update(additive_follow())
    out.update(right_gun())
    print(json.dumps(out, indent=1))
