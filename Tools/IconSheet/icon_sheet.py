"""Workshop item icon sheet (30 Nov 2026).

  python icon_sheet.py make            -> item_icons_sheet.png (+ _transparent.png), layout.json, layout.csv
  python icon_sheet.py cut NEW.png     -> out/<item>.png (512x512, transparent) + out/_contact.png to check
  python icon_sheet.py apply           -> backs up the current icons to backup_<time>/ then copies out/*.png into
                                          Assets/Resources/WorkShop/ItemIcon (Unity re-imports them, ItemIconAtlas repacks)

Every 512x512 icon of Assets/Resources/WorkShop/ItemIcon (not the 256 / 100 px UI pictures, not the style tests) goes
into a grid in alphabetical order (layout.json / layout.csv: index, row, col, name). Each icon is cropped to its
content (a square round the opaque pixels + PAD, the transparent margin dropped: items fill the cell, ~1.5x bigger than
the whole icon would be) and drawn at INNER px in the middle of a CELL px cell on pure green (0, 255, 0), darker green lines between cells.
The crop square, in the 512 icon's pixels, is stored per item ("box": x, y, side). A new sheet keeps the same grid:
cut reads the cells by proportion (any overall size), takes each cell's INNER/CELL middle part, removes the green
background (remove_bg; a white background is also handled, holes inside items then stay white), scales it to the item's box and puts
it back where it was in a transparent 512x512 icon, so the item keeps its old size and place in the game.
"""
import csv, json, os, shutil, sys, time
from collections import deque

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
ICONS = os.path.join(ROOT, "Assets", "Resources", "WorkShop", "ItemIcon")
CELL, INNER, LINE = 256, 236, 2
PAD = 0.04          # margin kept round the content, of its side
BG = (0, 255, 0)      # key green: no icon uses it (checked on all 538), so holes inside items can be keyed out
GRID = (0, 150, 0)
SKIP = {"AirStrike_StyleTest"}


def icon_names():
    out = []
    for f in sorted(os.listdir(ICONS), key=str.lower):
        if not f.endswith(".png") or f[:-4] in SKIP:
            continue
        with Image.open(os.path.join(ICONS, f)) as im:
            if im.size == (512, 512):
                out.append(f[:-4])
    return out


def content_box(im):
    """Square (x, y, side) in the icon's pixels round its opaque content, PAD of the side kept round it."""
    a = np.asarray(im)[:, :, 3]
    ys, xs = np.where(a > 8)
    if len(xs) == 0:
        return 0, 0, im.width
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    side = int(round(max(x1 - x0, y1 - y0) * (1 + 2 * PAD)))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return int(round(cx - side / 2)), int(round(cy - side / 2)), side


def flatten(ic, cut_alpha=40, grey=128):
    """Semi-transparent parts (glass, glows) laid over mid grey and made opaque, the faint rest dropped: on the green
    sheet they showed green through them, the cut kept that green and an image model would copy it."""
    a = np.asarray(ic).astype(np.float32)
    al = a[:, :, 3:4] / 255.0
    rgb = a[:, :, :3] * al + grey * (1 - al)
    out = np.concatenate([rgb, np.where(al >= cut_alpha / 255.0, 255.0, 0.0)], axis=2)
    return Image.fromarray(out.round().astype(np.uint8), "RGBA")


def make():
    names = icon_names()
    cols = int(np.ceil(np.sqrt(len(names))))
    rows = int(np.ceil(len(names) / cols))
    W, H = cols * CELL, rows * CELL
    sheet = Image.new("RGBA", (W, H), BG + (255,))
    clear = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    off = (CELL - INNER) // 2
    layout = []
    for i, n in enumerate(names):
        r, c = divmod(i, cols)
        full = Image.open(os.path.join(ICONS, n + ".png")).convert("RGBA")
        bx, by, side = content_box(full)
        ic = full.crop((bx, by, bx + side, by + side)).resize((INNER, INNER), Image.LANCZOS)   # outside 512 = transparent
        x, y = c * CELL + off, r * CELL + off
        sheet.alpha_composite(flatten(ic), (x, y))
        clear.alpha_composite(ic, (x, y))
        layout.append({"index": i, "row": r, "col": c, "name": n, "box": [bx, by, side]})
    d = ImageDraw.Draw(sheet)
    for c in range(1, cols):
        d.rectangle([c * CELL - LINE // 2, 0, c * CELL + LINE // 2 - 1, H], fill=GRID)
    for r in range(1, rows):
        d.rectangle([0, r * CELL - LINE // 2, W, r * CELL + LINE // 2 - 1], fill=GRID)
    sheet.convert("RGB").save(os.path.join(HERE, "item_icons_sheet.png"))
    clear.save(os.path.join(HERE, "item_icons_sheet_transparent.png"))
    with open(os.path.join(HERE, "layout.json"), "w", encoding="utf-8") as fh:
        json.dump({"cols": cols, "rows": rows, "cell": CELL, "inner": INNER, "count": len(names), "items": layout}, fh, indent=1)
    with open(os.path.join(HERE, "layout.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["index", "row", "col", "name"])
        for e in layout:
            w.writerow([e["index"], e["row"] + 1, e["col"] + 1, e["name"]])
    print("sheet %dx%d, %d icons, %d cols x %d rows" % (W, H, len(names), cols, rows))


def _grow(m, px):
    for _ in range(px):
        g = m.copy()
        g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]
        m = g
    return m


def remove_bg(a, tol=38):
    """Background colour = median of the cell's border. A saturated key colour (the sheet's green: no icon uses it) is
    removed everywhere in the cell, holes inside an item included (a strap's loop); a white / grey background only by a
    flood fill from the border (white parts of an item inside its dark outline must stay). A 2 px fringe next to the
    removed pixels gets a partial alpha, and on a green key the green spill there is taken out."""
    h, w, _ = a.shape
    rgb = a[:, :, :3].astype(np.int16)
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    bg = np.median(border, axis=0)
    dist = np.abs(rgb - bg).max(2)
    near = dist <= tol
    chroma = bg.max() - bg.min() > 150
    if chroma:
        seen = near
    else:
        seen = np.zeros((h, w), bool)
        q = deque()
        for y in range(h):
            for x in range(w):
                if (y in (0, h - 1) or x in (0, w - 1)) and near[y, x] and not seen[y, x]:
                    seen[y, x] = True; q.append((y, x))
        while q:
            y, x = q.popleft()
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                yy, xx = y + dy, x + dx
                if 0 <= yy < h and 0 <= xx < w and not seen[yy, xx] and near[yy, xx]:
                    seen[yy, xx] = True; q.append((yy, xx))
    alpha = np.where(seen, 0, 255).astype(np.uint8)
    edge = (~seen) & _grow(seen, 2) & (dist < tol * 3)
    alpha[edge] = np.clip(dist[edge] * 255 // (tol * 3), 0, 255).astype(np.uint8)
    out = a.copy(); out[:, :, 3] = alpha
    if chroma and bg[1] > bg[0] and bg[1] > bg[2]:
        spill = _grow(seen, 3) & ~seen
        r, g, b_ = out[:, :, 0].astype(np.int16), out[:, :, 1].astype(np.int16), out[:, :, 2].astype(np.int16)
        out[:, :, 1] = np.where(spill, np.minimum(g, np.maximum(r, b_)), g).astype(np.uint8)
    return out


def cut(path):
    L = json.load(open(os.path.join(HERE, "layout.json"), encoding="utf-8"))
    src = Image.open(path).convert("RGBA")
    W, H = src.size
    cw, ch = W / L["cols"], H / L["rows"]
    k = L["inner"] / L["cell"]
    out_dir = os.path.join(HERE, "out")
    os.makedirs(out_dir, exist_ok=True)
    thumbs = []
    for e in L["items"]:
        x0, y0 = e["col"] * cw, e["row"] * ch
        ix0, iy0 = x0 + cw * (1 - k) / 2, y0 + ch * (1 - k) / 2
        box = (round(ix0), round(iy0), round(ix0 + cw * k), round(iy0 + ch * k))
        cell = np.asarray(src.crop(box)).copy()
        bx, by, side = e.get("box", [0, 0, 512])
        item = Image.fromarray(remove_bg(cell)).resize((side, side), Image.LANCZOS)
        ic = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        ic.paste(item, (bx, by))          # parts of the square outside the icon are dropped
        ic.save(os.path.join(out_dir, e["name"] + ".png"))
        thumbs.append(ic.resize((128, 128), Image.LANCZOS))
    cols = L["cols"]
    sheet = Image.new("RGBA", (cols * 128, L["rows"] * 128), (60, 60, 70, 255))
    for i, t in enumerate(thumbs):
        sheet.alpha_composite(t, ((i % cols) * 128, (i // cols) * 128))
    sheet.save(os.path.join(out_dir, "_contact.png"))
    print("cut %d icons from %dx%d (cell %.1f x %.1f) -> %s" % (len(thumbs), W, H, cw, ch, out_dir))


def apply():
    out_dir = os.path.join(HERE, "out")
    files = [f for f in os.listdir(out_dir) if f.endswith(".png") and not f.startswith("_")]
    bk = os.path.join(HERE, "backup_" + time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(bk)
    for f in files:
        dst = os.path.join(ICONS, f)
        if os.path.exists(dst):
            shutil.copy2(dst, os.path.join(bk, f))
        shutil.copyfile(os.path.join(out_dir, f), dst)
    print("replaced %d icons, old ones in %s" % (len(files), bk))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "make"
    if cmd == "make":
        make()
    elif cmd == "cut":
        cut(sys.argv[2])
    elif cmd == "apply":
        apply()
    else:
        print(__doc__)
