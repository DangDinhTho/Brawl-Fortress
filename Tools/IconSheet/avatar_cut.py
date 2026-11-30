"""Class avatars (30 Nov 2026): cuts Tho's three 3x3 sheets (red, blue, grey; order Scout Soldier Pyro / Demoman Heavy
Engineer / Medic Sniper Spy) into Assets/GUIComplete/class_portraits/<class>[_blue][_grey].png (256x256, AvatarAtlas;
GUIManager.GetAvatar). The grey sheet serves both <class>_grey and <class>_blue_grey.

  python avatar_cut.py RED.webp BLUE.webp GREY.webp [--apply]

Each third of the sheet is one cell. Its dark background (median of the cell border) is removed by a flood fill from
the cell border, so the rounded tile, its frame and whatever pokes out of it (a hand, a hat brim) stay. The tile
itself = rows / columns where most of the cell is not background; the sprite is that square + MARGIN, so a tile fills
the same place in every avatar. Without --apply the avatars go to avatars_out/ with a contact sheet; with it the old
ones are copied to avatars_backup_<time>/ first.
"""
import os, shutil, sys, time
from collections import deque

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DST = os.path.join(HERE, "..", "..", "Assets", "GUIComplete", "class_portraits")
ORDER = ["scout", "soldier", "pyro", "demoman", "heavy", "engineer", "medic", "sniper", "spy"]
SIZE, MARGIN, TOL = 256, 0.045, 14   # TOL 30 ate dark parts poking out of the frame (grey fist, hat brim)


def cut_cell(cell):
    a = np.asarray(cell.convert("RGBA")).copy()
    h, w, _ = a.shape
    rgb = a[:, :, :3].astype(np.int16)
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    bg = np.median(border, axis=0)
    near = np.abs(rgb - bg).max(2) <= TOL
    # the tile (rounded square) is never background: where a hand or a hat brim breaks its frame, the dark outlines
    # joined the background and the fill ran inside (Heavy blue / grey, Engineer grey)
    far = ~near
    rows = np.where(far.mean(1) > 0.5)[0]; cols = np.where(far.mean(0) > 0.5)[0]
    ty0, ty1, tx0, tx1 = rows.min() + 2, rows.max() - 1, cols.min() + 2, cols.max() - 1
    rad = 0.05 * (tx1 - tx0)
    yy, xx = np.mgrid[0:h, 0:w]
    dx = np.maximum(np.maximum(tx0 + rad - xx, xx - (tx1 - rad)), 0)
    dy = np.maximum(np.maximum(ty0 + rad - yy, yy - (ty1 - rad)), 0)
    inside = (xx >= tx0) & (xx <= tx1) & (yy >= ty0) & (yy <= ty1) & (dx * dx + dy * dy <= rad * rad)
    near &= ~inside
    seen = np.zeros((h, w), bool)
    q = deque((y, x) for y in range(h) for x in (0, w - 1) if near[y, x])
    q.extend((y, x) for x in range(w) for y in (0, h - 1) if near[y, x])
    for y, x in q:
        seen[y, x] = True
    while q:
        y, x = q.popleft()
        for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= yy < h and 0 <= xx < w and not seen[yy, xx] and near[yy, xx]:
                seen[yy, xx] = True; q.append((yy, xx))
    # soft edge: 1 px ring next to the background gets a partial alpha by its distance to the background colour
    dist = np.abs(rgb - bg).max(2)
    ring = np.zeros_like(seen)
    ring[1:] |= seen[:-1]; ring[:-1] |= seen[1:]; ring[:, 1:] |= seen[:, :-1]; ring[:, :-1] |= seen[:, 1:]
    ring &= ~seen
    alpha = np.where(seen, 0, 255).astype(np.float32)
    alpha[ring] = np.clip(dist[ring] / (TOL * 3.0), 0, 1) * 255
    a[:, :, 3] = alpha.astype(np.uint8)
    # the tile: rows / columns more than half covered
    solid = ~seen
    rows = np.where(solid.mean(1) > 0.5)[0]; cols = np.where(solid.mean(0) > 0.5)[0]
    y0, y1, x0, x1 = rows.min(), rows.max() + 1, cols.min(), cols.max() + 1
    side = max(y1 - y0, x1 - x0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    half = side * (1 + 2 * MARGIN) / 2
    box = (int(round(cx - half)), int(round(cy - half)), int(round(cx + half)), int(round(cy + half)))
    img = Image.fromarray(a, "RGBA").crop(box)          # beyond the cell = transparent
    return img.resize((SIZE, SIZE), Image.LANCZOS), (x1 - x0, y1 - y0)


def main(red, blue, grey, apply=False):
    out = os.path.join(HERE, "avatars_out"); os.makedirs(out, exist_ok=True)
    made = {}
    for path, suffixes in ((red, [""]), (blue, ["_blue"]), (grey, ["_grey", "_blue_grey"])):
        sheet = Image.open(path).convert("RGBA")
        W, H = sheet.size
        for i, cls in enumerate(ORDER):
            r, c = divmod(i, 3)
            cell = sheet.crop((round(c * W / 3), round(r * H / 3), round((c + 1) * W / 3), round((r + 1) * H / 3)))
            img, tile = cut_cell(cell)
            for s in suffixes:
                img.save(os.path.join(out, cls + s + ".png")); made[cls + s] = tile
    names = [c + s for s in ("", "_blue", "_grey", "_blue_grey") for c in ORDER]
    contact = Image.new("RGBA", (9 * SIZE, 4 * SIZE), (40, 40, 48, 255))
    for k, n in enumerate(names):
        contact.alpha_composite(Image.open(os.path.join(out, n + ".png")), ((k % 9) * SIZE, (k // 9) * SIZE))
    contact.save(os.path.join(out, "_contact.png"))
    print("tiles (w, h):", {k: v for k, v in made.items() if "_" not in k})
    if apply:
        bk = os.path.join(HERE, "avatars_backup_" + time.strftime("%Y%m%d_%H%M%S")); os.makedirs(bk)
        for n in names:
            d = os.path.join(DST, n + ".png")
            shutil.copy2(d, os.path.join(bk, n + ".png"))
            shutil.copyfile(os.path.join(out, n + ".png"), d)
        print("replaced %d avatars, old ones in %s" % (len(names), bk))
        apply_hud(bk)


HUD = os.path.join(HERE, "..", "..", "Assets", "GUIComplete", "hud_org")


def apply_hud(bk):
    """The same portraits are also GUIComplete/hud_org/class_<class>red / blue.png (also in AvatarAtlas): the big
    picture of PopupSelectClass, PopupInsideRoom's selected class (GetAvatarSprite "class_<class><team>"), the HUD
    health item. They get the red / blue avatars."""
    out = os.path.join(HERE, "avatars_out")
    os.makedirs(os.path.join(bk, "hud_org"), exist_ok=True)
    n = 0
    for cls in ORDER:
        for team, src in (("red", cls), ("blue", cls + "_blue")):
            d = os.path.join(HUD, "class_%s%s.png" % (cls, team))
            shutil.copy2(d, os.path.join(bk, "hud_org", os.path.basename(d)))
            shutil.copyfile(os.path.join(out, src + ".png"), d); n += 1
    print("replaced %d hud_org portraits" % n)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--hud-only" in sys.argv:          # avatars_out already cut and applied: only the hud_org copies
        apply_hud(os.path.join(HERE, "avatars_backup_" + time.strftime("%Y%m%d_%H%M%S")))
    else:
        main(*args[:3], apply="--apply" in sys.argv)
