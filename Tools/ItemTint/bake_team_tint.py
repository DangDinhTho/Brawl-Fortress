# bake_team_tint.py [list | preview <out_dir> | apply] : team colour for the workshop items whose TF2 textures
# left the team region WHITE (TF2 tinted it at run time: $blendtintbybasealpha, the base texture's ALPHA channel is
# the tint mask - alpha 255 = tinted by the team colour, alpha 0 = keep the texture; the red and blue texture
# variants in this project are identical copies, so both teams rendered the region white/grey).
#
# The fix bakes the tint into the PNGs under Assets/Models/WorkShopItems: a red texture is multiplied by TINT_RED
# over its mask, its "_blue" sibling by TINT_BLUE; a tintable texture WITHOUT a blue sibling gets one written next
# to it, "<name>_teamblue.png", baked blue (menu Tools/Items/Wire Team Tint Blue Materials then makes the blue
# materials + MeshDynamicColor entries for those; ItemTeamTintWiring.cs).
#
# Which textures: a texture is "tintable" when its alpha is a real mask (has values < 100 AND > 200, masked area
# > 3%) and the pixels under the mask are grey-ish (mean saturation < 0.25: a coloured region under the mask is a
# phong/spec mask, not a tint mask). SKIP lists the false positives found by eye; FORCE adds textures the heuristic
# misses. Originals are copied to Tools/ItemTint/backup/<relpath> first and every bake reads FROM the backup, so
# apply is idempotent and re-tuning the tints is one more run.
#
#   python Tools/ItemTint/bake_team_tint.py list                 - what would change
#   python Tools/ItemTint/bake_team_tint.py preview <out_dir>    - red|blue sheets, nothing written to Assets
#   python Tools/ItemTint/bake_team_tint.py apply                - backup + bake into Assets
import os, sys, shutil
import numpy as np
from PIL import Image

ROOT = r"E:/UnityProjects/Brawl Fortress/Assets/Models/WorkShopItems"
BACKUP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backup")

TINT_RED = (184, 56, 59)     # TF2 team red  B8383B
TINT_BLUE = (88, 133, 162)   # TF2 team blue 5885A2

SKIP = set([
    # masked but the region must stay as drawn (checked by eye)
])
FORCE = set([
    # tintable items the heuristic misses
])


def is_blue_name(name):
    # a texture is a blue variant when removing one "_blue" yields a sibling file
    base, ext = os.path.splitext(name)
    if "_blue" not in base:
        return None
    red = base.replace("_blue", "", 1) + ext
    return red


def mask_stats(im):
    """(mask fraction, mean saturation under mask, amin, amax) at 128 px."""
    arr = np.asarray(im.resize((128, 128)), dtype=np.float32)
    rgb, a = arr[..., :3], arr[..., 3]
    hi = a > 128
    frac = float(hi.mean())
    if hi.any():
        mx = rgb[hi].max(axis=1)
        mn = rgb[hi].min(axis=1)
        sat = float(((mx - mn) / np.maximum(mx, 1)).mean())
    else:
        sat = 0.0
    return frac, sat, int(a.min()), int(a.max())


def tintable(rel, im):
    if rel in SKIP:
        return False
    if rel in FORCE:
        return True
    frac, sat, amin, amax = mask_stats(im)
    return amin < 100 and amax > 200 and frac > 0.03 and sat < 0.25


def bake(im, tint):
    """rgb * lerp(white, tint, alpha); the alpha channel is kept as it is."""
    arr = np.asarray(im, dtype=np.float32)
    f = arr[..., 3:4] / 255.0
    t = np.array(tint, dtype=np.float32) / 255.0
    arr[..., :3] *= (1.0 - f) + f * t
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGBA")


def collect():
    """[(red relpath, blue relpath or None)] of the tintable textures."""
    all_png = []
    for d, _, fs in os.walk(ROOT):
        for f in fs:
            if f.lower().endswith(".png"):
                all_png.append(os.path.relpath(os.path.join(d, f), ROOT).replace("\\", "/"))
    names = set(all_png)
    pairs = []
    for rel in sorted(all_png):
        folder, name = os.path.split(rel)
        red_of = is_blue_name(name)
        if red_of and (folder + "/" + red_of if folder else red_of) in names:
            continue  # handled with its red
        src = os.path.join(ROOT, rel)
        im = Image.open(src).convert("RGBA")
        if not tintable(rel, im):
            continue
        blue = None
        base, ext = os.path.splitext(name)
        for cand in names:
            cf, cn = os.path.split(cand)
            if cf != folder:
                continue
            rb = is_blue_name(cn)
            if rb == name:
                blue = cand
                break
        pairs.append((rel, blue))
    return pairs


def backed_up(rel):
    dst = os.path.join(BACKUP, rel)
    if not os.path.exists(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(ROOT, rel), dst)
    return dst


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "list"
    pairs = collect()
    print("tintable textures:", len(pairs), "of them without a blue sibling:", sum(1 for _, b in pairs if b is None))
    if mode == "list":
        for r, b in pairs:
            print("  %-70s blue: %s" % (r, b or "-> <name>_teamblue.png"))
        return
    out_dir = sys.argv[2] if mode == "preview" and len(sys.argv) > 2 else None

    def source(rel_, backup_now):
        """always bake from the ORIGINAL: the backup when one exists (so apply and preview stay idempotent)."""
        b = os.path.join(BACKUP, rel_)
        if os.path.exists(b):
            return b
        return backed_up(rel_) if backup_now else os.path.join(ROOT, rel_)

    failed = []
    for rel, blue in pairs:
        im_red = bake(Image.open(source(rel, mode == "apply")).convert("RGBA"), TINT_RED)
        if blue:
            im_blue = bake(Image.open(source(blue, mode == "apply")).convert("RGBA"), TINT_BLUE)
        else:
            im_blue = bake(Image.open(source(rel, mode == "apply")).convert("RGBA"), TINT_BLUE)
        if mode == "preview":
            w, h = im_red.size
            s = 256.0 / max(w, h)
            # drop the alpha channel: it is the tint mask, not transparency
            a = im_red.convert("RGB").resize((int(w * s), int(h * s)))
            b = im_blue.convert("RGB").resize((int(w * s), int(h * s)))
            sheet = Image.new("RGB", (a.size[0] * 2 + 8, a.size[1]), (30, 30, 30))
            sheet.paste(a, (0, 0))
            sheet.paste(b, (a.size[0] + 8, 0))
            os.makedirs(out_dir, exist_ok=True)
            sheet.save(os.path.join(out_dir, os.path.basename(rel)))
        elif mode == "apply":
            base, ext = os.path.splitext(rel)
            targets = [(im_red, os.path.join(ROOT, rel)),
                       (im_blue, os.path.join(ROOT, blue) if blue else os.path.join(ROOT, base + "_teamblue" + ext))]
            for img, dst in targets:
                try:
                    img.save(dst)
                except OSError as e:
                    failed.append((dst, str(e)))
    if mode == "apply":
        print("baked", len(pairs) * 2, "textures,", len(failed), "failed")
        for dst, e in failed:
            print("  FAILED (close Unity and re-run apply):", dst, e)
    print("done:", mode)


if __name__ == "__main__":
    main()
