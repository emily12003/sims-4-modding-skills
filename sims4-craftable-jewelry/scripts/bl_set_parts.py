"""Preview the game-ready set pieces on EA's female body, with their own EA textures.
blender -b --factory-startup -P tools/bl_set_parts.py -- <prefix> [lod] [template]
'template' also draws EA's Delicate piece (dark) to compare placement."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import blender_lib as L
import set_parts as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
prefix = args[0] if args else 'parts'
lod = int(args[1]) if len(args) > 1 else 0
show_tpl = len(args) > 2 and args[2] == 'template'
TEX = {'ring': '5BE4B', 'bracelet': '5C213', 'necklace': '5C002'}
TPL = {'ring': ['5BE4B/01'], 'bracelet': ['5C213/01'], 'necklace': ['5C002/01', '5C002/03']}


def mat_tex(png, tint=(1.0, 0.85, 0.55)):
    mat = bpy.data.materials.new('t'); mat.use_nodes = True
    nt = mat.node_tree
    img = nt.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(png); img.interpolation = 'Closest'
    nt.links.new(img.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
    return mat


def add_mesh(m, name, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([L.s2b(p) for p in m.pos], [], [tuple(t) for t in m.tris])
    uvl = me.uv_layers.new()
    for poly in me.polygons:
        poly.use_smooth = True
        for li in poly.loop_indices:
            u, v = m.uv[me.loops[li].vertex_index]
            uvl.data[li].uv = (u, 1.0 - v)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    return ob


VIEWS = {
    'necklace': [('front', (0.0, 1.55, 0.03), (0, 0, 1), 0.20), ('side', (0.0, 1.56, 0.0), (1, 0.15, 0.1), 0.20), ('close', (0.0, 1.535, 0.045), (0.25, 0.1, 1), 0.06)],
    'bracelet': [('top', (-0.574, 1.106, -0.018), (-0.7, 0.71, -0.02), 0.11), ('along', (-0.574, 1.106, -0.018), (-0.72, -0.69, 0.03), 0.09), ('front', (-0.574, 1.106, -0.018), (0, 0.1, 1), 0.12)],
    'ring': [('top', (-0.660, 1.022, -0.024), (-0.75, 0.66, -0.02), 0.06), ('along', (-0.660, 1.022, -0.024), (-0.66, -0.75, 0.05), 0.05), ('front', (-0.660, 1.022, -0.024), (0.0, 0.1, 1), 0.06)],
}

for piece in ('necklace', 'bracelet', 'ring'):
    L.clear_scene()
    sc = L.setup_render((700, 700))
    sc.display.shading.color_type = 'TEXTURE'
    sc.world.color = (0.20, 0.20, 0.23)
    skin = bpy.data.materials.new('skin'); skin.use_nodes = True
    skin.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.78, 0.60, 0.48, 1)
    for part in ('yfTop_Nude', 'yfHead'):
        ob, g = L.geom_to_object(ROOT + '/extracted/body/%s_lod0.geom' % part, part)
        ob.data.materials.clear(); ob.data.materials.append(skin)
        for p in ob.data.polygons: p.use_smooth = True
        # the UV image node would otherwise sample nothing: use flat colour via a 1px image
        img = bpy.data.images.new('skin_px', 1, 1); img.pixels = [0.78, 0.60, 0.48, 1.0]
        n = skin.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img
        skin.node_tree.links.new(n.outputs['Color'], skin.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    mat = mat_tex(ROOT + '/extracted/casp/%s/diffuse.png' % TEX[piece])
    for k, m in S.piece_meshes(piece, lod).items():
        add_mesh(m, '%s_%s' % (piece, k), mat)
    if show_tpl:
        dark = bpy.data.materials.new('dark'); dark.use_nodes = True
        img = bpy.data.images.new('blue_px', 1, 1); img.pixels = [0.1, 0.3, 0.9, 1.0]
        n = dark.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img
        dark.node_tree.links.new(n.outputs['Color'], dark.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
        for f in TPL[piece]:
            ob, g = L.geom_to_object(ROOT + '/extracted/casp/%s_015A1849.bin' % f, f)
            ob.data.materials.clear(); ob.data.materials.append(dark)
    for name, target, direction, scale in VIEWS[piece]:
        L.ortho_camera(L.s2b(target), L.s2b(direction), scale)
        L.render(ROOT + '/previews/%s_%s_%s.png' % (prefix, piece, name))
print('done')
