"""Render a stand-model JSON (pos/uv/tris in Sims space) with a texture, plus the texture with the UV layout."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import blender_lib as L
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[sys.argv.index('--') + 1:]
src, tex, prefix = args[0], args[1], args[2]
D = json.load(open(os.path.join(ROOT, src)))
L.clear_scene(); sc = L.setup_render((900, 900))
me = bpy.data.meshes.new('stand')
me.from_pydata([L.s2b(p) for p in D['pos']], [], [tuple(t) for t in D['tris']])
uvl = me.uv_layers.new()
for poly in me.polygons:
    for li in poly.loop_indices:
        u, v = D['uv'][me.loops[li].vertex_index]
        uvl.data[li].uv = (u, 1.0 - v)
ob = bpy.data.objects.new('stand', me); bpy.context.collection.objects.link(ob)
mat = bpy.data.materials.new('t'); mat.use_nodes = True
nt = mat.node_tree; img = nt.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(os.path.join(ROOT, tex))
nt.links.new(img.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
me.materials.append(mat)
sc.display.shading.color_type = 'TEXTURE'; sc.display.shading.light = 'STUDIO'
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); bpy.context.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'
c = (0.0, 0.0, 0.058)
for name, (yaw, pitch, scale) in {'front': (0, 0, 0.13), 'q34': (35, 15, 0.13), 'closeup': (20, 5, 0.06)}.items():
    r = 0.5
    y, p = math.radians(yaw), math.radians(pitch)
    off = (r * math.sin(y) * math.cos(p), -r * math.cos(y) * math.cos(p), r * math.sin(p))
    cc = c if name != 'closeup' else (0.042, 0.0, 0.07)
    cam.location = (cc[0] + off[0], cc[1] + off[1], cc[2] + off[2])
    d = [cc[i] - cam.location[i] for i in range(3)]
    import mathutils
    cam.rotation_euler = mathutils.Vector(d).to_track_quat('-Z', 'Y').to_euler()
    cam.data.ortho_scale = scale
    sc.render.filepath = os.path.join(ROOT, 'previews', '%s_%s.png' % (prefix, name))
    bpy.ops.render.render(write_still=True)
img.image.filepath_raw = os.path.join(ROOT, 'previews', '%s_texture.png' % prefix); img.image.file_format = 'PNG'; img.image.save()
