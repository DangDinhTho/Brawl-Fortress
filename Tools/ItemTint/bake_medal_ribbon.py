# bake_medal_ribbon.py [preview <out_dir> | apply] : the old Soldier's chest medal ribbon.
# TextureCompled/player/soldier/medals.png (red) / medals_blue.png are a real red/blue pair (the prefab's
# MeshDynamicColor swaps medals_red.mat / medals_blue.mat) but BOTH leave the ribbon WHITE - TF2 tinted it at run
# time via the VMT colour, which this project never implemented. There is no alpha mask (alpha 255 everywhere), so
# the ribbon is selected by COLOUR: near-white pixels (high min channel, low channel spread), a soft ramp so the
# shading survives; the gold medal discs are saturated and stay as they are.
# Originals go to Tools/ItemTint/backup_medals/ first; the bake reads FROM the backup (idempotent).
# The PREFAB's materials (medals_red.mat / medals_blue.mat) really point at the BrightPort graded copies in
# Assets/Art/BrightPort/ClassTextures (medals_bright.png / medals_blue_bright.png) - those are baked too; the
# TextureCompled pair only feeds a future re-grade.
import io, os, struct, sys, shutil, zlib
import numpy as np
from PIL import Image


def write_png(path, im):
    """Write a PNG even while Unity has the file memory-mapped (no truncate): overwrite in place,
    padded to the old length with an ancillary paDd chunk before IEND (decoders skip it)."""
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    data = buf.getvalue()
    try:
        with open(path, "w+b") as f:
            f.write(data)
        return
    except OSError:
        pass
    old = os.path.getsize(path)
    pad = old - len(data) - 12          # a paDd chunk costs 12 bytes + its payload
    if pad < 0:
        raise OSError(f"{path}: new PNG {len(data)} B > mapped file {old} B - close Unity and re-run apply")
    chunk_data = b"\0" * pad
    chunk = struct.pack(">I", pad) + b"paDd" + chunk_data
    chunk += struct.pack(">I", zlib.crc32(b"paDd" + chunk_data) & 0xFFFFFFFF)
    out = data[:-12] + chunk + data[-12:]   # IEND is the last 12 bytes
    assert len(out) == old
    with open(path, "r+b") as f:
        f.write(out)

DIR = r"E:/UnityProjects/Brawl Fortress/Assets/TextureCompled/player/soldier"
BRIGHT = r"E:/UnityProjects/Brawl Fortress/Assets/Art/BrightPort/ClassTextures"
BACKUP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backup_medals")

TINT_RED = (184, 56, 59)
TINT_BLUE = (88, 133, 162)
FILES = [  # (dir, name, tint)
    (DIR, "medals.png", TINT_RED),
    (DIR, "medals_blue.png", TINT_BLUE),
    (BRIGHT, "medals_bright.png", TINT_RED),
    (BRIGHT, "medals_blue_bright.png", TINT_BLUE),
]


def white_mask(rgb):
    """0..1 per pixel: 1 = white ribbon, 0 = gold/grey. Soft edges."""
    mx = rgb.max(axis=-1)
    mn = rgb.min(axis=-1)
    bright = np.clip((mn - 170.0) / 40.0, 0, 1)     # light enough
    grey = np.clip(1.0 - (mx - mn) / 50.0, 0, 1)    # not saturated (gold has spread ~60+)
    return bright * grey


def bake(im, tint):
    arr = np.asarray(im, dtype=np.float32)
    w = white_mask(arr[..., :3])[..., None]
    t = np.array(tint, dtype=np.float32) / 255.0
    arr[..., :3] *= (1.0 - w) + w * t
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGBA")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "preview"
    out_dir = sys.argv[2] if mode == "preview" and len(sys.argv) > 2 else None
    for d, name, tint in FILES:
        bak = os.path.join(BACKUP, name)
        if not os.path.exists(bak):
            os.makedirs(BACKUP, exist_ok=True)
            shutil.copy2(os.path.join(d, name), bak)
        im = Image.open(bak).convert("RGBA")
        out = bake(im, tint)
        if mode == "preview":
            os.makedirs(out_dir, exist_ok=True)
            out.convert("RGB").save(os.path.join(out_dir, name))
            # the mask itself, to eye-check the selection
            m = (white_mask(np.asarray(im, dtype=np.float32)[..., :3]) * 255).astype(np.uint8)
            Image.fromarray(m, "L").save(os.path.join(out_dir, "mask_" + name))
        else:
            write_png(os.path.join(d, name), out)
            print("baked", name)
    print("done:", mode)


if __name__ == "__main__":
    main()
