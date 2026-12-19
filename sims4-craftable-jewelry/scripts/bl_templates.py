"""Render EA's Delicate necklace/bracelet/ring LOD0 with their textures, front and side.
blender -b --factory-startup -P tools/bl_templates.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import blender_lib as L
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = ROOT + '/extracted/casp/'
def textured(ob, png):
    mat = bpy.data.materials.new('t'); mat.use_nodes = True
    nt = mat.node_tree; img = nt.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(png); img.interpolation = 'Closest'
    nt.links.new(img.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
    ob.data.materials.clear(); ob.data.materials.append(mat)
for name, files, tex, views in (
        ('necklace', ['5C002/01_015A1849.bin', '5C002/03_015A1849.bin'], '5C002', [((0, 1.55, 0.0), (0, 0, 1), 0.20), ((0, 1.55, 0.0), (1, 0, 0), 0.20)]),
        ('bracelet', ['5C213/01_015A1849.bin'], '5C213', [((-0.578, 1.111, -0.022), (0, 0, 1), 0.09), ((-0.578, 1.111, -0.022), (-1, 0.3, 0), 0.09), ((-0.578, 1.111, -0.022), (0, -1, 0), 0.09)]),
        ('ring', ['5BE4B/01_015A1849.bin'], '5BE4B', [((-0.667, 1.02, -0.032), (0, 0, 1), 0.05), ((-0.667, 1.02, -0.032), (-1, 0, 0), 0.05), ((-0.667, 1.02, -0.032), (0, -1, 0), 0.05)])):
    L.clear_scene(); sc = L.setup_render((600, 600)); sc.display.shading.color_type = 'TEXTURE'
    sc.world.color = (0.25, 0.25, 0.28)
    for f in files:
        ob, g = L.geom_to_object(C + f, f)
        textured(ob, C + tex + '/diffuse.png')
    for k, (t, d, s) in enumerate(views):
        L.ortho_camera(L.s2b(t), L.s2b(d), s)
        L.render(ROOT + '/previews/tpl_%s_%d.png' % (name, k))
