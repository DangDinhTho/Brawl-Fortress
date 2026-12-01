"""Workshop item icon sheet (30 Nov 2026).

  python icon_sheet.py make            -> item_icons_page1..6.png, layout.json, layout.csv
  python icon_sheet.py cut 3 NEW.png   -> the icons of page 3 from its redrawn image: out/<item>.png (512x512,
                                          transparent) + out/_contact_page3.png to check
  python icon_sheet.py apply           -> backs up the current icons to backup_<time>/ then copies out/*.png into
                                          Assets/Resources/WorkShop/ItemIcon (Unity re-imports them, ItemIconAtlas repacks)

Every 512x512 icon of Assets/Resources/WorkShop/ItemIcon (not the 256 / 100 px UI pictures, not the style tests) goes
into 6 pages of 10 x 9 cells in alphabetical order (layout.json / layout.csv: index, page, row, col, name). Each icon is cropped to its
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
PAGE_COLS, PAGE_ROWS = 10, 9    # 6 pages of 90 cells (Tho: one 24x23 sheet was too big to redraw in one go)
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
    per = PAGE_COLS * PAGE_ROWS
    pages = int(np.ceil(len(names) / per))
    W, H = PAGE_COLS * CELL, PAGE_ROWS * CELL
    off = (CELL - INNER) // 2
    layout = []
    sheets = [Image.new("RGBA", (W, H), BG + (255,)) for _ in range(pages)]
    for i, n in enumerate(names):
        pg, k = divmod(i, per)
        r, c = divmod(k, PAGE_COLS)
        full = Image.open(os.path.join(ICONS, n + ".png")).convert("RGBA")
        bx, by, side = content_box(full)
        ic = full.crop((bx, by, bx + side, by + side)).resize((INNER, INNER), Image.LANCZOS)   # outside 512 = transparent
        sheets[pg].alpha_composite(flatten(ic), (c * CELL + off, r * CELL + off))
        layout.append({"index": i, "page": pg + 1, "row": r, "col": c, "name": n, "box": [bx, by, side]})
    for pg, sheet in enumerate(sheets):
        d = ImageDraw.Draw(sheet)
        for c in range(1, PAGE_COLS):
            d.rectangle([c * CELL - LINE // 2, 0, c * CELL + LINE // 2 - 1, H], fill=GRID)
        for r in range(1, PAGE_ROWS):
            d.rectangle([0, r * CELL - LINE // 2, W, r * CELL + LINE // 2 - 1], fill=GRID)
        sheet.convert("RGB").save(os.path.join(HERE, "item_icons_page%d.png" % (pg + 1)))
    with open(os.path.join(HERE, "layout.json"), "w", encoding="utf-8") as fh:
        json.dump({"pages": pages, "cols": PAGE_COLS, "rows": PAGE_ROWS, "cell": CELL, "inner": INNER, "count": len(names),
                   "items": layout}, fh, indent=1)
    with open(os.path.join(HERE, "layout.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["index", "page", "row", "col", "name"])
        for e in layout:
            w.writerow([e["index"], e["page"], e["row"] + 1, e["col"] + 1, e["name"]])
    print("%d pages of %dx%d (%d cols x %d rows), %d icons" % (pages, W, H, PAGE_COLS, PAGE_ROWS, len(names)))


def _grow(m, px):
    for _ in range(px):
        g = m.copy()
        g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]
        m = g
    return m


def remove_bg(a, tol=38, key=None):
    """Background colour = median of the cell's border. A saturated key colour (the sheet's green: no icon uses it) is
    removed everywhere in the cell, holes inside an item included (a strap's loop); a white / grey background only by a
    flood fill from the border (white parts of an item inside its dark outline must stay). A 2 px fringe next to the
    removed pixels gets a partial alpha, and on a green key the green spill there is taken out."""
    h, w, _ = a.shape
    rgb = a[:, :, :3].astype(np.int16)
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    bg = np.asarray(key, float) if key is not None else np.median(border, axis=0)
    dist = np.abs(rgb - bg).max(2)
    near = dist <= tol
    chroma = bg.max() - bg.min() > 150
    green_key = chroma and bg[1] > bg[0] and bg[1] > bg[2]
    soft = None
    if green_key:
        # pure key anywhere (holes inside items) + green-tinted glow joined to the border (a purple / orange halo drawn
        # over the green came out teal / olive and stayed as a fringe round the taunt cards); green INSIDE an item's dark
        # outline (parrot, frog, green fire on a weapon) is not joined to the border by green pixels, so it stays
        r_, g_, b2 = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
        gdom = g_ - np.maximum(r_, b2)
        bg_dom = float(bg[1] - max(bg[0], bg[2]))
        cand = gdom > 20          # 50 left the outer, faintly green part of the glows opaque
        conn = np.zeros((h, w), bool)
        q = deque((y, x) for y in range(h) for x in (0, w - 1) if cand[y, x])
        q.extend((y, x) for x in range(w) for y in (0, h - 1) if cand[y, x])
        for y, x in q:
            conn[y, x] = True
        while q:
            y, x = q.popleft()
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < h and 0 <= xx < w and not conn[yy, xx] and cand[yy, xx]:
                    conn[yy, xx] = True; q.append((yy, xx))
        seen = near | (conn & (gdom > bg_dom * 0.55))
        soft = conn & ~seen                     # a fading halo: classic key, alpha = 1 - its green excess
        soft_a = np.clip(1.0 - gdom / bg_dom, 0, 1) ** 2   # squared: the glow, its colour lost to the green, stays faint
    elif chroma:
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
    if soft is not None:
        alpha[soft] = np.minimum(alpha[soft], (soft_a[soft] * 255).astype(np.uint8))
    out = a.copy(); out[:, :, 3] = alpha
    if green_key:
        spill = _grow(seen, 3) & ~seen
        if soft is not None:
            spill |= soft
        r, g, b_ = out[:, :, 0].astype(np.int16), out[:, :, 1].astype(np.int16), out[:, :, 2].astype(np.int16)
        out[:, :, 1] = np.where(spill, np.minimum(g, np.maximum(r, b_)), g).astype(np.uint8)
    return out


def cut(page, path):
    """Cuts the icons of one page (1-6) from the redrawn image of that page into out/."""
    L = json.load(open(os.path.join(HERE, "layout.json"), encoding="utf-8"))
    items = [e for e in L["items"] if e["page"] == page]
    src = Image.open(path).convert("RGBA")
    W, H = src.size
    # the page's key colour, measured once over the page: a cell filled by a big item (taunt cards) has only glow on
    # its border and its own median was not green, so its corners stayed green
    px = np.asarray(src.convert("RGB").resize((W // 4, H // 4))).reshape(-1, 3).astype(int)
    keyish = px[(px[:, 1] > 180) & (px[:, 0] < 110) & (px[:, 2] < 110)]
    key = np.median(keyish, axis=0) if len(keyish) else None
    cw, ch = W / L["cols"], H / L["rows"]
    k = L["inner"] / L["cell"]
    out_dir = os.path.join(HERE, "out")
    os.makedirs(out_dir, exist_ok=True)
    thumbs = []
    for e in items:
        # the WHOLE cell (a redrawn item may be bigger than the old INNER square: taunt cards lost their edges), scaled
        # so its INNER middle part covers the item's box; the rest lands round the box, outside 512 is dropped
        x0, y0 = e["col"] * cw, e["row"] * ch
        cell = np.asarray(src.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch)))).copy()
        bx, by, side = e["box"]
        full = int(round(side / k))
        item = Image.fromarray(remove_bg(cell, key=key)).resize((full, full), Image.LANCZOS)
        ic = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        ic.paste(item, (bx - (full - side) // 2, by - (full - side) // 2))   # parts outside the icon are dropped
        ic.save(os.path.join(out_dir, e["name"] + ".png"))
        thumbs.append(ic.resize((128, 128), Image.LANCZOS))
    cols = L["cols"]
    sheet = Image.new("RGBA", (cols * 128, L["rows"] * 128), (60, 60, 70, 255))
    for i, t in enumerate(thumbs):
        sheet.alpha_composite(t, ((i % cols) * 128, (i // cols) * 128))
    sheet.save(os.path.join(out_dir, "_contact_page%d.png" % page))
    print("page %d: cut %d icons from %dx%d (cell %.1f x %.1f) -> %s" % (page, len(thumbs), W, H, cw, ch, out_dir))


def _bands(profile, n, min_gap=3):
    """Runs of a projection above its gap level: the n tiles along one axis (None if not n of them)."""
    on = profile > 0.12     # the gaps are pure black (~0); a last row with 2 of 8 tiles covers ~0.25 of the width
    runs, start = [], None
    for i, v in enumerate(on):
        if v and start is None:
            start = i
        elif not v and start is not None:
            runs.append((start, i)); start = None
    if start is not None:
        runs.append((start, len(on)))
    runs = [r for r in runs if r[1] - r[0] > len(on) / n * 0.4]       # drop sparkles in the gaps
    return runs if len(runs) == n else None


def make_fix(names_file="fix_names.json", cols=8):
    """A redraw sheet with only some items (Tho, 1 Dec 2026: ~60 of his tiles showed another item than the original):
    item_icons_fix.png (same green / tight-crop style as the pages, `cols` columns) + fix_layout.json (page 1). Cut it
    back with: python icon_sheet.py cut_tiles 1 <image> fix_layout.json"""
    names = json.load(open(os.path.join(HERE, names_file), encoding="utf-8"))
    rows = int(np.ceil(len(names) / cols))
    W, H = cols * CELL, rows * CELL
    sheet = Image.new("RGBA", (W, H), BG + (255,))
    off = (CELL - INNER) // 2
    src_dir = os.path.join(HERE, "orig")            # the ORIGINAL icons (rebuilt from the backups), not the current tiles
    layout = []
    for i, n in enumerate(names):
        r, c = divmod(i, cols)
        full = Image.open(os.path.join(src_dir, n + ".png")).convert("RGBA")
        bx, by, side = content_box(full)
        ic = full.crop((bx, by, bx + side, by + side)).resize((INNER, INNER), Image.LANCZOS)
        sheet.alpha_composite(flatten(ic), (c * CELL + off, r * CELL + off))
        layout.append({"index": i, "page": 1, "row": r, "col": c, "name": n, "box": [bx, by, side]})
    d = ImageDraw.Draw(sheet)
    for c in range(1, cols):
        d.rectangle([c * CELL - LINE // 2, 0, c * CELL + LINE // 2 - 1, H], fill=GRID)
    for r in range(1, rows):
        d.rectangle([0, r * CELL - LINE // 2, W, r * CELL + LINE // 2 - 1], fill=GRID)
    sheet.convert("RGB").save(os.path.join(HERE, "item_icons_fix.png"))
    with open(os.path.join(HERE, "fix_layout.json"), "w", encoding="utf-8") as fh:
        json.dump({"pages": 1, "cols": cols, "rows": rows, "cell": CELL, "inner": INNER, "count": len(names), "items": layout}, fh, indent=1)
    with open(os.path.join(HERE, "fix_layout.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["index", "row", "col", "name"])
        for e in layout:
            w.writerow([e["index"], e["row"] + 1, e["col"] + 1, e["name"]])
    print("fix sheet %dx%d, %d items, %d x %d" % (W, H, len(names), cols, rows))


def cut_tiles(page, path, margin=0.0, layout_file="layout.json"):
    """Tho's second redraw (30 Nov 2026): every item is a rounded square TILE with its own coloured background, tiles
    on a black page. The icon becomes the whole tile: found by the black gaps (row / column projections), its square
    scaled to fill the 512 icon, the black outside the rounded corners made transparent (flood fill from the border)."""
    L = json.load(open(os.path.join(HERE, layout_file), encoding="utf-8"))
    items = [e for e in L["items"] if e["page"] == page]
    src = Image.open(path).convert("RGBA")
    W, H = src.size
    rgb = np.asarray(src.convert("RGB")).astype(np.int16)
    solid = rgb.max(2) > 45
    cols = _bands(solid.mean(0), L["cols"]) or [(round(c * W / L["cols"]), round((c + 1) * W / L["cols"])) for c in range(L["cols"])]
    rows = _bands(solid.mean(1), L["rows"]) or [(round(r * H / L["rows"]), round((r + 1) * H / L["rows"])) for r in range(L["rows"])]
    out_dir = os.path.join(HERE, "out"); os.makedirs(out_dir, exist_ok=True)
    # one tile size per page (median of the bands), centred on each band: a dark tile (the taunt cards sit on near-black
    # tiles) gave a narrower band. The alpha is the tile's rounded rectangle (corner radius 0.13 of the tile, measured on
    # the bright tiles), anti-aliased: a flood fill of the black page ate the dark taunt tiles and their cards' rims.
    tw = float(np.median([b - a_ for a_, b in cols])); th = float(np.median([b - a_ for a_, b in rows]))
    rad = 0.13 * min(tw, th)
    thumbs = []
    for e in items:
        cx = (cols[e["col"]][0] + cols[e["col"]][1]) / 2; cy = (rows[e["row"]][0] + rows[e["row"]][1]) / 2
        half = max(tw, th) * (1 + 2 * margin) / 2
        box = (int(round(cx - half)), int(round(cy - half)), int(round(cx + half)), int(round(cy + half)))
        a = np.asarray(src.crop(box)).copy()
        h, w, _ = a.shape
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        px, py = np.abs(xx + 0.5 - w / 2), np.abs(yy + 0.5 - h / 2)
        qx, qy = px - (tw / 2 - rad), py - (th / 2 - rad)
        dist = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rad
        a[:, :, 3] = (np.clip(0.5 - dist, 0, 1) * 255).astype(np.uint8)
        ic = Image.fromarray(a, "RGBA").resize((512, 512), Image.LANCZOS)
        ic.save(os.path.join(out_dir, e["name"] + ".png"))
        thumbs.append(ic.resize((128, 128), Image.LANCZOS))
    sheet = Image.new("RGBA", (L["cols"] * 128, L["rows"] * 128), (230, 0, 200, 255))
    for i, t in enumerate(thumbs):
        sheet.alpha_composite(t, ((i % L["cols"]) * 128, (i // L["cols"]) * 128))
    sheet.save(os.path.join(out_dir, "_contact_page%d.png" % page))
    print("page %d: %d tiles, bands found: cols %s rows %s" % (page, len(thumbs), _bands(solid.mean(0), L["cols"]) is not None,
                                                             _bands(solid.mean(1), L["rows"]) is not None))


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
        cut(int(sys.argv[2]), sys.argv[3])
    elif cmd == "cut_tiles":
        cut_tiles(int(sys.argv[2]), sys.argv[3], layout_file=sys.argv[4] if len(sys.argv) > 4 else "layout.json")
    elif cmd == "make_fix":
        make_fix()
    elif cmd == "apply":
        apply()
    else:
        print(__doc__)
