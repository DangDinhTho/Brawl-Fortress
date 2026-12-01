# revert_uv.py -- backup.blend clean.json : faces that clean_faces turned from dark to light get their old UVs back
import bpy, sys, json
argv = sys.argv[sys.argv.index('--') + 1:]
src, cj = argv[0], argv[1]
rep = json.load(open(cj))
names = {on: bpy.data.objects[on].data.name for on in ("RBody", "RBodyLod")}
with bpy.data.libraries.load(src) as (a, b):
    b.objects = ["RBody", "RBodyLod"]
old = {}
for ob in b.objects:
    pass
old = {"RBody": b.objects[0].data, "RBodyLod": b.objects[1].data}
print("REVERT src", [o.name for o in b.objects], [len(old[k].polygons) for k in old])
for on in ("RBody", "RBodyLod"):
    me = bpy.data.objects[on].data; om = old[on]
    fl = [r["f"] for r in rep[on]["odd_list"] if max(r["was"]) < 80 and min(r["now"]) > 120]
    if om is None or len(om.polygons) != len(me.polygons):
        print("REVERT skip", on); continue
    n = 0
    for f in fl:
        for li, oli in zip(me.polygons[f].loop_indices, om.polygons[f].loop_indices):
            me.uv_layers.active.data[li].uv = om.uv_layers.active.data[oli].uv
        n += 1
    me.update()
    print("REVERT", on, n)
bpy.ops.wm.save_mainfile()
