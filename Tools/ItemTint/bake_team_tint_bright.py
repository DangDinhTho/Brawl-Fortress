# bake_team_tint_bright.py [list | apply] : the SECOND half of the texture bake of bake_team_tint.py, for the
# graded copies in Assets/Art/BrightPort/ItemTextures (ItemTextureGrade.cs wrote "<name>_bright.png" there, alpha
# kept, and pointed the item materials of Demoman / Pyro / Sniper / Soldier / Spy at them - so those items render
# the BRIGHT texture, and the tint baked into Assets/Models/WorkShopItems alone never shows).
#
# Which textures: exactly the ones the main bake decided were tintable - a "<name>_bright.png" is baked when
# "<name>.png" is in Tools/ItemTint/backup (the main bake backs up every texture it bakes), so the two bakes can
# never disagree. Red/blue the same way: a name with "_blue" whose red sibling is also in the backup gets
# TINT_BLUE, everything else TINT_RED; a red without a blue "_bright" sibling in its folder gets a
# "<name>_bright_teamblue.png" written next to it (menu Tools/Items/Wire Team Tint Blue Materials wires those).
# Originals go to Tools/ItemTint/backup_bright/<relpath> first; every bake reads FROM the backup (idempotent).
import os, sys, shutil
import numpy as np
from PIL import Image

ROOT = r"E:/UnityProjects/Brawl Fortress/Assets/Art/BrightPort/ItemTextures"
HERE = os.path.dirname(os.path.abspath(__file__))
BACKUP_MAIN = os.path.join(HERE, "backup")          # of the main bake: ITS file names = the tintable set
BACKUP = os.path.join(HERE, "backup_bright")

TINT_RED = (184, 56, 59)
TINT_BLUE = (88, 133, 162)

SKIP_FOLDERS = {"Weapons", "Buildables"}  # not workshop cosmetics


def baked_names():
    """file names (no folder) the main bake baked."""
    names = set()
    for d, _, fs in os.walk(BACKUP_MAIN):
        for f in fs:
            if f.lower().endswith(".png"):
                names.add(f)
    return names


def bake(im, tint):
    arr = np.asarray(im, dtype=np.float32)
    f = arr[..., 3:4] / 255.0
    t = np.array(tint, dtype=np.float32) / 255.0
    arr[..., :3] *= (1.0 - f) + f * t
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGBA")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "list"
    baked = baked_names()
    jobs = []  # (relpath, tint, teamblue relpath or None)
    for d, _, fs in os.walk(ROOT):
        rel_dir = os.path.relpath(d, ROOT).replace("\\", "/")
        if rel_dir.split("/")[0] in SKIP_FOLDERS:
            continue
        names = set(fs)
        for f in sorted(fs):
            if not f.endswith("_bright.png") or f.endswith("_teamblue.png"):
                continue
            src_name = f[:-len("_bright.png")] + ".png"   # the WorkShopItems original
            if src_name not in baked:
                continue
            rel = (rel_dir + "/" + f) if rel_dir != "." else f
            base = src_name[:-4]
            if "_blue" in base and base.replace("_blue", "", 1) + ".png" in baked:
                jobs.append((rel, TINT_BLUE, None))
            else:
                # a red: does a blue _bright sibling sit in this folder?
                has_blue = any(
                    c != f and c.endswith("_bright.png") and "_blue" in c
                    and c.replace("_blue", "", 1) == f for c in names)
                tb = None if has_blue else rel[:-4] + "_teamblue.png"
                jobs.append((rel, TINT_RED, tb))
    print("bright textures to bake:", len(jobs),
          "teamblue copies:", sum(1 for _, _, tb in jobs if tb))
    if mode == "list":
        for rel, tint, tb in jobs:
            print("  %-80s %s%s" % (rel, "BLUE" if tint == TINT_BLUE else "RED",
                                    "  -> " + os.path.basename(tb) if tb else ""))
        return

    failed = []
    for rel, tint, tb in jobs:
        bak = os.path.join(BACKUP, rel)
        if not os.path.exists(bak):
            os.makedirs(os.path.dirname(bak), exist_ok=True)
            shutil.copy2(os.path.join(ROOT, rel), bak)
        im = Image.open(bak).convert("RGBA")
        targets = [(bake(im, tint), os.path.join(ROOT, rel))]
        if tb:
            targets.append((bake(im, TINT_BLUE), os.path.join(ROOT, tb)))
        for img, dst in targets:
            try:
                img.save(dst)
            except OSError as e:
                failed.append((dst, str(e)))
    print("baked", sum(2 if tb else 1 for _, _, tb in jobs), "textures,", len(failed), "failed")
    for dst, e in failed:
        print("  FAILED (close Unity and re-run apply):", dst, e)
    print("done:", mode)


if __name__ == "__main__":
    main()
