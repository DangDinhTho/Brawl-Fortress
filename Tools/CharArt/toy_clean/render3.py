# render3.py -- obj texfile outprefix spec[;spec]  spec = name:cx,cy,cz:dx,dy,dz:width  (z centre in fraction of height if <=1.5)
import bpy, sys, os
from mathutils import Vector
argv = sys.argv[sys.argv.index('--')+1:]
on, texf, outp, specs = argv[0], argv[1], argv[2], argv[3].split(';')
res = int(argv[4]) if len(argv) > 4 else 1100
sc = bpy.context.scene
for a in bpy.data.objects:
    if a.type == 'ARMATURE': a.data.pose_position = 'REST'
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light = 'STUDIO'; sh.color_type = 'TEXTURE'; sh.show_backface_culling = True
sh.background_type = 'VIEWPORT'; sh.background_color = (1, 0, 1); sh.show_cavity = False
sc.render.resolution_x = sc.render.resolution_y = res
sc.view_settings.view_transform = 'Standard'
cam_d = bpy.data.cameras.new('ChkCam'); cam_d.type = 'ORTHO'
cam = bpy.data.objects.new('ChkCam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
img = bpy.data.images.load(texf)
mat = bpy.data.materials.new('chk'); mat.use_nodes = True
n = mat.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; mat.node_tree.nodes.active = n
for o in bpy.data.objects: o.hide_render = True
ob = bpy.data.objects[on]; ob.hide_render = False
ob.data.materials.clear(); ob.data.materials.append(mat)
for sp in specs:
    nm, c, d, w = sp.split(':')
    c = Vector([float(x) for x in c.split(',')]); d = Vector([float(x) for x in d.split(',')]).normalized()
    cam.location = c + d * 400; cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    cam_d.ortho_scale = float(w); cam_d.clip_end = 2000
    sc.render.filepath = f"{outp}_{nm}.png"; bpy.ops.render.render(write_still=True)
print("DONE")
