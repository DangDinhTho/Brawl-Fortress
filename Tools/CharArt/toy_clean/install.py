# install.py S cls old new : copy the new team PNGs into ToyDemo with the old import settings (new guid),
# point build.json at the new texture name
import sys, os, shutil, uuid, json, re
S, cls, old, new = sys.argv[1:5]
TD = r"E:/UnityProjects/Brawl Fortress/Assets/Art/Characters/ToyDemo"
for team in ("red", "blue"):
    src = os.path.join(S, "tex", "%s_%s.png" % (new, team)); dst = os.path.join(TD, "%s_%s.png" % (new, team))
    shutil.copyfile(src, dst)
    meta = open(os.path.join(TD, "%s_%s.png.meta" % (old, team)), encoding="utf-8").read()
    meta = re.sub(r"guid: [0-9a-f]{32}", "guid: " + uuid.uuid4().hex, meta, count=1)
    open(dst + ".meta", "w", encoding="utf-8", newline="").write(meta)
bp = r"E:/UnityProjects/Brawl Fortress/Tools/CharArt/export/ToyN%sRig.build.json" % cls
b = json.load(open(bp)); b["texture"] = new
tmp = bp + ".tmp"
with open(tmp, "w") as fh:
    json.dump(b, fh)
os.replace(tmp, bp)
print("installed", new, "build.json texture =", new)
