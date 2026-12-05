# old_char_grade.py : colour grade for the OLD (non-toy) characters, like Tho's hand-edited Demoman texture (Tho, 5 Dec
# 2026: "tươi hơn, style Brawl Stars", then "hơi chói và ám vàng quá, tôi muốn như demoman lúc trước").
# Writes into the .mat files (re-runnable; no argument = list only, "apply" = write, "preview <out.png>" = picture):
#   - the 9 classes' body materials (referenced by Resources/Characters/TPS/TPS_<Class>.prefab)
#   - Resources/OldItemMaterials/*.mat (pre-toy items / weapons, worn only by old characters)
# Both get the SAME grade so items keep matching the body at the seams (their textures were graded with the body's
# mapping, Assets/Editor/Port/ItemTextureGrade.cs). Not graded: the red Demoman body / head (Tho's own edited textures,
# TextureCompled/player/demo/"demoman_red 1.png", "demoman_head 1.png" = the target look).
# Grade = FlatKit/Stylized Surface With Outline, _BFGrade 1, shader BFGrade() in DustyroomStylizedLighting.cginc; grade()
# below is its mirror. Measured on Tho's Demoman (original -> edited, HSV): warm hues (20-30 deg) turned 10-16 deg
# towards red (no yellow cast), saturation x1.5-2, dark greyish hair / beard -> navy; the x2 value there only made up for
# the Demoman texture being darker than the others, so no brightening / gamma here (the first grade, gamma 0.85 x1.04
# and a lighter _ColorDim, was "chói"). _ColorDim is back to each material's own value.
import os, re, sys, glob, time, subprocess
ROOT = r"E:/UnityProjects/Brawl Fortress/Assets"
OUTLINE = "f7e38193b7f064d7380403618fd8b69e"   # FlatKit/Stylized Surface With Outline
SAT, HUE, COOL, BRIGHT, GAMMA = 1.25, 4, 0.35, 1.03, 0.95   # 5 Dec: 1.3 / 12 / 0.6 / 1 / 1 (HSV sat) = "hơi tối, ám đỏ"
NO_GRADE = {"demoman_red_flat.mat", "demoman_head_red_flat.mat"}
OLD_DIM = "{r: 0.48, g: 0.5, b: 0.62, a: 1}"
SURFACE = "bee44b4a58655ee4cbff107302a3e131"   # FlatKit/Stylized Surface (old bosses), BF_GRADE too since 5 Dec 2026
# Tho, 5 Dec 2026: "sửa cả màu hale, yeti boss, robot, tank, zombie". Prefabs whose materials (nested prefabs too) get the
# grade, plus the MvM tank's materials (scene objects of the MvM maps). Models/Flag/tankbody2.mat is shared with the
# Payload cart, which changes with it. None of the others is used by anything else (checked 5 Dec 2026).
OTHER_PREFABS = ["Resources/Characters/Boss/Boss_Hale.prefab", "Resources/Characters/Boss/Boss_Yeti.prefab"] + \
    ["Resources/Characters/Robot/bot_%s.prefab" % c for c in ("demoman", "engineer", "heavy", "pyro", "scout", "sniper", "soldier", "spy")] + \
    ["Resources/Characters/Zombies/zombie_%s.prefab" % c for c in ("demoman", "engineer", "heavy", "medic", "pyro", "scout", "sniper", "soldier", "spy")] + \
    ["Resources/Buildables/%s.prefab" % b for b in ("Sentry", "Dispenser", "TeleporterEnter", "TeleporterExit")] + \
    ["Prefabs/Props/ResupplyLocker/ResupplyLocker.prefab"]   # Engineer buildings (old AND toy mode: not swapped per model) + resupply locker
TANK_MATS = ["Models/train/tankbody1.mat", "Models/train/tankbody2.mat", "Models/train/tankbody1_damage1.mat",
             "Models/train/tank_tracks.mat", "Models/train/tank_eye.mat", "Models/Flag/tankbody2.mat"]


def other_materials():
    gp = {}
    for d, _, fs in os.walk(ROOT):
        for f in fs:
            if f.endswith((".mat.meta", ".prefab.meta")):
                m = re.search(r"^guid: ([0-9a-f]{32})", open(os.path.join(d, f), encoding="utf-8", errors="ignore").read(), re.M)
                if m: gp[m.group(1)] = os.path.join(d, f[:-5]).replace("\\", "/")
    mats, seen = set(), set()

    def visit(p):
        if p in seen: return
        seen.add(p)
        for g in set(re.findall(r"guid: ([0-9a-f]{32})", open(p, encoding="utf-8", errors="ignore").read())):
            q = gp.get(g)
            if q and q.endswith(".mat"): mats.add(q)
            elif q and q.endswith(".prefab"): visit(q)
    for p in OTHER_PREFABS: visit(ROOT + "/" + p)
    return mats | set(ROOT + "/" + m for m in TANK_MATS)


def grade(c, sat=SAT, hue=HUE, cool=COOL, bright=BRIGHT, gamma=GAMMA):
    """Mirror of the shader's BFGrade: c = sRGB float array (..., 3) in 0..1."""
    import numpy as np
    c = np.clip(c, 0, 1) ** gamma
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    mx, mn = c.max(-1), c.min(-1); d = mx - mn
    safe = np.where(d > 1e-6, d, 1)
    h = np.where(r == mx, (g - b) / safe, np.where(g == mx, 2 + (b - r) / safe, 4 + (r - g) / safe))
    h = np.where(d > 1e-6, (h / 6) % 1, 0)
    s = np.where(mx > 0, d / np.where(mx > 0, mx, 1), 0); v = mx
    hd = h * 360; w = np.clip(1 - np.abs(hd - 35) / 45, 0, 1)
    h = ((hd - hue * w) / 360) % 1
    p = np.abs(((h[..., None] + np.array([1, 2 / 3, 1 / 3])) % 1) * 6 - 3)
    c = v[..., None] * (1 + (np.clip(p - 1, 0, 1) - 1) * s[..., None])
    l = (c * [0.299, 0.587, 0.114]).sum(-1, keepdims=True)
    c = np.maximum(l + (c - l) * sat, 0)            # around the luma: keeps the brightness
    t = np.clip((v - 0.08) / 0.24, 0, 1); t = t * t * (3 - 2 * t)
    wd = ((1 - t) * (1 - np.clip(s * sat, 0, 1)) * cool)[..., None]
    c = c + (l * np.array([0.72, 0.9, 2.2]) - c) * wd
    return np.clip(c * bright, 0, 1)


def preview(out):
    import numpy as np
    from PIL import Image, ImageDraw
    B, T = ROOT + "/Art/BrightPort/ClassTextures/", ROOT + "/TextureCompled/player/"
    rows = [T + "demo/demoman_red 1.png", B + "soldier_red_bright.png", B + "scout_blue_bright.png", B + "heavy_head_bright.png",
            B + "pyro_red_bright.png", B + "engineer_red_bright.png", B + "medic_blue_bright.png", B + "spy_red_bright.png"]
    Z = 256; img = Image.new("RGB", (Z * 2, Z * len(rows))); dr = ImageDraw.Draw(img)
    for i, p in enumerate(rows):
        x = np.asarray(Image.open(p).convert("RGB").resize((Z, Z))) / 255.
        y = x if i == 0 else grade(x)
        img.paste(Image.fromarray((x * 255).astype(np.uint8)), (0, i * Z))
        img.paste(Image.fromarray((y * 255).astype(np.uint8)), (Z, i * Z))
    dr.text((4, 4), "before", fill=(255, 255, 0)); dr.text((Z + 4, 4), "graded", fill=(255, 255, 0))
    dr.text((4, Z - 14), "row 1: Tho's Demoman (target, not graded)", fill=(255, 255, 0))
    img.save(out)


def head_dim(p):
    """_ColorDim of the material in git HEAD before any grade (old items: the FlatKit default of the set)."""
    rel = os.path.relpath(p, os.path.dirname(ROOT)).replace("\\", "/")
    try:
        txt = subprocess.run(["git", "show", "8cfc37b40:" + rel], cwd=os.path.dirname(ROOT), capture_output=True,
                             text=True, encoding="utf-8").stdout
        m = re.search(r"^    - _ColorDim: (.*)$", txt, re.M)
        if m: return m.group(1).strip()
    except Exception:
        pass
    return OLD_DIM


def set_prop(txt, section, key, value, nextsec):
    a = txt.index("    %s:" % section)
    b = txt.index("    %s:" % nextsec, a) if nextsec else txt.index("\n  m_BuildTextureStacks", a)
    block = txt[a:b]
    pat = re.compile(r"^    - %s: .*$" % re.escape(key), re.M)
    if pat.search(block):
        block = pat.sub("    - %s: %s" % (key, value), block, count=1)
    else:
        lines = block.split("\n")
        hdr, items = lines[0], [l for l in lines[1:] if l]
        if hdr.endswith("[]"): hdr = hdr[:-3]
        items.append("    - %s: %s" % (key, value))
        items.sort(key=lambda l: l.split(":")[0].strip("- ").strip())
        block = "\n".join([hdr] + items) + ("\n" if nextsec else "")
    return txt[:a] + block + txt[b:]


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "preview":
        preview(sys.argv[2]); return
    apply = len(sys.argv) > 1 and sys.argv[1] == "apply"
    guid_path = {}
    for d, _, fs in os.walk(ROOT + "/Models/Classes"):
        for f in fs:
            if f.endswith(".mat.meta"):
                m = re.search(r"^guid: ([0-9a-f]{32})", open(os.path.join(d, f), encoding="utf-8").read(), re.M)
                if m: guid_path[m.group(1)] = os.path.join(d, f[:-5]).replace("\\", "/")
    body = set()
    for c in ["Demoman", "Engineer", "Heavy", "Medic", "Pyro", "Scout", "Sniper", "Soldier", "Spy"]:
        txt = open(ROOT + "/Resources/Characters/TPS/TPS_%s.prefab" % c, encoding="utf-8").read()
        for g in re.findall(r"guid: ([0-9a-f]{32}), type: 2", txt):
            if g in guid_path: body.add(guid_path[g])
    items = set(p.replace("\\", "/") for p in glob.glob(ROOT + "/Resources/OldItemMaterials/*.mat"))
    others = other_materials()   # old bosses, MvM robots, zombies, MvM tank (their _ColorDim is left alone)
    done, failed = 0, []
    for p in sorted(body | items | others):
        raw = open(p, "rb").read(); crlf = b"\r\n" in raw
        t = raw.decode("utf-8").replace("\r\n", "\n")
        shader = t.split("m_Shader:", 1)[1].split("\n", 1)[0]
        if OUTLINE not in shader and SURFACE not in shader: continue
        done += 1
        if not apply: continue
        on = 0 if os.path.basename(p) in NO_GRADE else 1
        t = t.replace("\n  - BF_GRADE_ON\n", "\n")   # an earlier version used a keyword
        for k, v in (("_BFGrade", on), ("_BFSaturation", SAT), ("_BFHueShift", HUE), ("_BFCool", COOL),
                     ("_BFBrightness", BRIGHT), ("_BFGamma", GAMMA)):
            t = set_prop(t, "m_Floats", k, v, "m_Colors")
        if p not in others:
            t = set_prop(t, "m_Colors", "_ColorDim", head_dim(p) if p in body else OLD_DIM, None)
        if crlf: t = t.replace("\n", "\r\n")
        data = t.encode("utf-8")
        if data == raw: continue
        for attempt in range(20):   # Unity locks files while it imports them
            try:
                with open(p, "wb") as fh: fh.write(data)
                break
            except OSError:
                time.sleep(1)
        else:
            failed.append(p)
    print(("graded " if apply else "would grade ") + str(done) + " materials")
    if failed: print("LOCKED, run again:", len(failed), failed[:5])


if __name__ == "__main__":
    main()
