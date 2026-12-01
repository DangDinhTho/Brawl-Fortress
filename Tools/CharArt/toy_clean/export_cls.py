# export_cls.py -- cls : toy_auto export of the opened blend (meshes only; clips / shapes files untouched)
import bpy, sys, json, os
argv = sys.argv[sys.argv.index('--') + 1:]
cls = argv[0]
PATH = r"E:\UnityProjects\Brawl Fortress\Tools\CharArt\toy_auto.py"
ns = bpy.app.driver_namespace
exec(compile(open(PATH, encoding='utf-8').read(), 'toy_auto.py', 'exec'), ns.setdefault('ta', {}))
ta = ns['ta']
B = os.path.join(ta["EXPORT"], "ToyN%sRig" % cls)
build = json.load(open(B + ".build.json"))
ta["rest_pose"]()
e = ta["export"](cls, build.get("bodyElementParts") or None)
print("EXPORT", cls, json.dumps(e)[:600])
