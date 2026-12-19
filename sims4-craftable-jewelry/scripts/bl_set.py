"""Render the Solitaire set design studies (gold metal, painted gem) and a 2x2 contact sheet.
blender -b --factory-startup -P tools/bl_set.py -- <gem texture name> <prefix>"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
import mathutils
import blender_lib as L
import earring_mesh as E
import set_designs as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
tex_name = args[0] if args else 'delicate_amethyst'
prefix = args[1] if len(args) > 1 else 'set'
OUT = os.path.join(ROOT, 'previews')
RES = 700


def image_material(name, image):
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree
    node = nt.nodes.new('ShaderNodeTexImage'); node.image = image; node.interpolation = 'Closest'
    nt.links.new(node.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
    return mat


gold_img = bpy.data.images.new('gold', 4, 4)
gold_img.pixels = [0.86, 0.62, 0.24, 1.0] * 16
GOLD = image_material('gold', gold_img)
GEM = image_material('gem', bpy.data.images.load(os.path.join(ROOT, 'extracted', 'casp', '%s_full.png' % tex_name)))


def add_piece(m, name):
    is_gem = [m.uv[a][0] * E.TEX_W >= 958.0 for a, b, c in m.tris]
    me = bpy.data.meshes.new(name)
    me.from_pydata([L.s2b(p) for p in m.pos], [], [tuple(t) for t in m.tris])
    uvl = me.uv_layers.new()
    for poly in me.polygons:
        poly.material_index = 1 if is_gem[poly.index] else 0
        for li in poly.loop_indices:
            u, v = m.uv[me.loops[li].vertex_index]
            uvl.data[li].uv = (u, 1.0 - v)
    me.materials.append(GOLD); me.materials.append(GEM)
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    return ob


def frame(ob, direction):
    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
    lo = mathutils.Vector([min(p[i] for p in pts) for i in range(3)])
    hi = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
    c = (lo + hi) / 2
    size = max(hi - lo) * 1.35
    cam = L.ortho_camera(tuple(c), direction, size)
    cam.data.clip_start = 0.0001
    return cam


views = {
    'earring': (0.55, -0.85, 0.15),
    'ring': (0.45, -0.75, 0.50),
    'bracelet': (0.20, -0.85, 0.50),
    'necklace': (0.15, -0.95, 0.15),
}
labels = ['earring', 'ring', 'bracelet', 'necklace']
paths = []
for name in labels:
    L.clear_scene()
    sc = L.setup_render((RES, RES))
    sc.display.shading.color_type = 'TEXTURE'
    sc.display.shading.light = 'STUDIO'
    sc.display.shading.show_specular_highlight = True
    ob = add_piece(S.PIECES[name](), name)
    frame(ob, views[name])
    path = os.path.join(OUT, '%s_%s.png' % (prefix, name))
    L.render(path)
    paths.append(path)

# 2x2 contact sheet
sheet = np.zeros((2 * RES, 2 * RES, 4), dtype=np.float32)
for i, p in enumerate(paths):
    im = bpy.data.images.load(p)
    a = np.array(im.pixels[:], dtype=np.float32).reshape(RES, RES, 4)
    r, c = divmod(i, 2)
    sheet[(1 - r) * RES:(2 - r) * RES, c * RES:(c + 1) * RES] = a
out = bpy.data.images.new('sheet', 2 * RES, 2 * RES)
out.pixels = sheet.ravel()
out.filepath_raw = os.path.join(OUT, '%s_sheet.png' % prefix); out.file_format = 'PNG'; out.save()
print('sheet saved')
