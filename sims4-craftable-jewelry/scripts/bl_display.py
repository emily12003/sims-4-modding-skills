"""Render EA's display models (from build/display_<piece>.json) with their default texture.
blender -b --factory-startup -P tools/bl_display.py -- <prefix> [json suffix]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import blender_lib as L
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[sys.argv.index('--') + 1:]
prefix = args[0]
suffix = args[1] if len(args) > 1 else ''
TINT = [(1, 1, 1, 1), (0.4, 0.7, 1.0, 1), (1, 0.5, 0.5, 1)]
for piece in ('necklace', 'bracelet', 'ring'):
    D = json.load(open(ROOT + '/build/display_%s%s.json' % (piece, suffix)))
    L.clear_scene(); sc = L.setup_render((600, 600)); sc.display.shading.color_type = 'TEXTURE'
    sc.world.color = (0.25, 0.25, 0.28)
    img = bpy.data.images.load(ROOT + '/extracted/model_%s/diffuse_1_plain.dds' % piece)
    allp = []
    for mesh in D['meshes']:
        if len(mesh['pos']) <= 4: continue
        me = bpy.data.meshes.new('m%d' % mesh['index'])
        me.from_pydata([L.s2b(p) for p in mesh['pos']], [], [tuple(t) for t in mesh['tris']])
        uvl = me.uv_layers.new()
        for poly in me.polygons:
            for li in poly.loop_indices:
                u, v = mesh['uv'][me.loops[li].vertex_index][:2]
                uvl.data[li].uv = (u, 1 - v)
        mat = bpy.data.materials.new('t'); mat.use_nodes = True
        nt = mat.node_tree; n = nt.nodes.new('ShaderNodeTexImage'); n.image = img
        mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value = 1.0
        nt.links.new(n.outputs['Color'], mix.inputs[6]); mix.inputs[7].default_value = TINT[mesh['index'] % 3]
        nt.links.new(mix.outputs[2], nt.nodes['Principled BSDF'].inputs['Base Color'])
        me.materials.append(mat)
        ob = bpy.data.objects.new(me.name, me); bpy.context.collection.objects.link(ob)
        allp += mesh['pos']
    c = [(min(p[i] for p in allp) + max(p[i] for p in allp)) / 2 for i in range(3)]
    size = max(max(p[i] for p in allp) - min(p[i] for p in allp) for i in range(3)) * 1.15
    for name, d in (('front', (0, 0, 1)), ('q34', (0.7, 0.5, 0.8)), ('top', (0, 1, 0.02))):
        L.ortho_camera(L.s2b(c), L.s2b(d), size)
        L.render(ROOT + '/previews/%s_%s_%s.png' % (prefix, piece, name))
    print(piece, 'centre', [round(x, 4) for x in c], 'size', round(size, 4))
