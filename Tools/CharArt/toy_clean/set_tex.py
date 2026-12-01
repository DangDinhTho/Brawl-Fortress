# set_tex.py -- tex : stores the team texture name in the blend (toy_auto export writes it into build.json)
import bpy, sys
tex = sys.argv[sys.argv.index('--') + 1]
PATH = r"E:\UnityProjects\Brawl Fortress\Tools\CharArt\toy_auto.py"
ns = bpy.app.driver_namespace
exec(compile(open(PATH, encoding='utf-8').read(), 'toy_auto.py', 'exec'), ns.setdefault('ta', {}))
ns['ta']['setP']('tex_name', tex)
bpy.ops.wm.save_mainfile()
print("TEX", tex)
