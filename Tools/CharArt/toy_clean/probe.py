# probe.py -- obj texfile x,y,z radius : faces near a point (front-most) with UV px and colours
import bpy, bmesh, sys, numpy as np
from mathutils import Vector
argv = sys.argv[sys.argv.index('--')+1:]
on, texf, pt, r = argv[0], argv[1], Vector([float(x) for x in argv[2].split(',')]), float(argv[3])
ob = bpy.data.objects[on]
img = bpy.data.images.load(texf); W = img.size[0]
px = np.array(img.pixels[:], np.float32).reshape(W, W, 4)[..., :3]
bm = bmesh.new(); bm.from_mesh(ob.data); uvl = bm.loops.layers.uv.active
def col(u, v):
    x = int(np.clip(u % 1 * W, 0, W - 1)); y = int(np.clip(v % 1 * W, 0, W - 1)); return (px[y, x] * 255).round().astype(int).tolist()
rows = []
for f in bm.faces:
    c = f.calc_center_median()
    d = (Vector((c.x, c.y, c.z)) - pt)
    if abs(d.x) < r and abs(d.z) < r and abs(d.y) < r * 3:
        uvs = [l[uvl].uv.copy() for l in f.loops]
        cu = sum((u for u in uvs), Vector((0, 0))) / len(uvs)
        ext = max(max(u.x for u in uvs) - min(u.x for u in uvs), max(u.y for u in uvs) - min(u.y for u in uvs)) * W
        rows.append((round(c.y, 1), f.index, [round(c.x, 1), round(c.z, 1)], round(f.calc_area(), 2), round(ext), col(cu.x, cu.y), [col(u.x, u.y) for u in uvs], round(f.normal.y, 2)))
rows.sort()
for r_ in rows[:40]: print("ROW", r_)
