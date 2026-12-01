# items_toy_shader.py [apply] : the workshop items' toon look written straight into the .mat files (for when the Unity
# editor cannot be driven; same result as menu Tools/Characters/Toy Shader/Apply Toy Shader To Workshop Items, which is
# ToyShaderSetup.ApplyItems). Materials: every FlatKit material referenced by the prefabs in Resources/WorkShop/Items and
# Resources/Weapons (and the prefabs nested in them). Shader -> BrawlFortress/ToyCharacter, toy body values copied from a
# converted toy body material (Toon preset), hull outline 0. The FlatKit values stay in the file (Revert menu).
import os, re, sys
ROOT = r"E:/UnityProjects/Brawl Fortress/Assets"
apply = len(sys.argv) > 1 and sys.argv[1] == "apply"
FLATKIT = "f7e38193b7f064d7380403618fd8b69e"
TOY = "79cc7f625205b4f488bde2317db93420"
REF = ROOT + "/Art/Characters/ToyDemo/ToyNEngineer13_red.mat"
FLOATS = ["_Brightness", "_OutlineDepthOffset", "_OutlineWidth", "_RampCenter", "_RampSoftness", "_RimPower", "_RimStrength",
          "_RimTop", "_Saturation", "_ShadeStrength", "_SpecPower", "_SpecSoftness", "_SpecStrength", "_UseSceneLight", "_Wrap"]
COLORS = ["_Color", "_ColorDim", "_LightDirView", "_OutlineColor", "_RimColor", "_SpecColor2"]

guid_path = {}
for d, _, fs in os.walk(ROOT):
    for f in fs:
        if f.endswith((".mat.meta", ".prefab.meta")):
            with open(os.path.join(d, f), encoding="utf-8", errors="ignore") as fh:
                m = re.search(r"^guid: ([0-9a-f]{32})", fh.read(), re.M)
            if m: guid_path[m.group(1)] = os.path.join(d, f[:-5]).replace("\\", "/")

mats, seen = set(), set()
def visit(path):
    if path in seen: return
    seen.add(path)
    txt = open(path, encoding="utf-8", errors="ignore").read()
    for g in set(re.findall(r"guid: ([0-9a-f]{32})", txt)):
        p = guid_path.get(g)
        if p and p.endswith(".mat"): mats.add(p)
    for g in set(re.findall(r"m_SourcePrefab: \{fileID: \d+, guid: ([0-9a-f]{32})", txt)):
        p = guid_path.get(g)
        if p and p.endswith(".prefab"): visit(p)
for sub in ("Resources/WorkShop/Items", "Resources/Weapons"):
    for d, _, fs in os.walk(ROOT + "/" + sub):
        for f in fs:
            if f.endswith(".prefab"): visit(os.path.join(d, f).replace("\\", "/"))

ref = open(REF, encoding="utf-8").read()
val = {}
for k in FLOATS + COLORS:
    m = re.search(r"^    - %s: (.*)$" % re.escape(k), ref, re.M)
    val[k] = m.group(1)

def set_prop(txt, section, key, value, nextsec):
    """section 'm_Floats' / 'm_Colors': replace '    - key: ...' inside it, or insert it in name order."""
    a = txt.index("    %s:" % section); b = txt.index("    %s:" % nextsec, a) if nextsec else txt.index("\n  m_BuildTextureStacks", a)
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
        block = "\n".join([hdr] + items) + ("\n" if nextsec else "")   # the last section ends at the "\n" before m_BuildTextureStacks
    return txt[:a] + block + txt[b:]

todo = []
for p in sorted(mats):
    t = open(p, encoding="utf-8", errors="ignore").read()
    if FLATKIT in t.split("m_Shader:", 1)[1].split("\n", 1)[0] and not os.path.basename(p).startswith("ToyN"):
        todo.append(p)
print("materials referenced", len(mats), "flatkit to convert", len(todo), "prefabs visited", len(seen))
if apply:
    for p in todo:
        raw = open(p, "rb").read(); crlf = b"\r\n" in raw
        t = raw.decode("utf-8").replace("\r\n", "\n")
        t = re.sub(r"^  m_Shader: .*$", "  m_Shader: {fileID: 4800000, guid: %s, type: 3}" % TOY, t, count=1, flags=re.M)
        t = re.sub(r"^  m_CustomRenderQueue: .*$", "  m_CustomRenderQueue: -1", t, count=1, flags=re.M)
        for k in FLOATS: t = set_prop(t, "m_Floats", k, val[k], "m_Colors")
        for k in COLORS: t = set_prop(t, "m_Colors", k, val[k], None)
        if crlf: t = t.replace("\n", "\r\n")
        open(p, "wb").write(t.encode("utf-8"))
    print("converted", len(todo))
