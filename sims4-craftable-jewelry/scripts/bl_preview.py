import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import blender_lib as L
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
tex_name = args[0] if args else 'delicate_alabaster'
prefix = args[1] if len(args) > 1 else 'preview'
lod = int(args[2]) if len(args) > 2 else 0

def textured(ob, image_path):
    mat = bpy.data.materials.new('tex'); mat.use_nodes = True
    nt = mat.node_tree
    img = nt.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(image_path)
    img.interpolation = 'Closest'
    bsdf = nt.nodes['Principled BSDF']
    nt.links.new(img.outputs['Color'], bsdf.inputs['Base Color'])
    nt.nodes.active = img
    ob.data.materials.clear(); ob.data.materials.append(mat)

L.clear_scene(); sc = L.setup_render((1000, 1000))
sc.display.shading.color_type = 'TEXTURE'
sc.display.shading.light = 'STUDIO'
head, _ = L.geom_to_object(ROOT + '/extracted/body/yfHead_lod0.geom', 'head', (0.85, 0.7, 0.6, 1))
headmat = bpy.data.materials.new('skin'); headmat.diffuse_color = (0.80, 0.62, 0.50, 1)
headmat.use_nodes = True; headmat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.80, 0.62, 0.50, 1)
head.data.materials.clear(); head.data.materials.append(headmat)
ear, g = L.geom_to_object(ROOT + '/build/geom/lod%d.geom' % lod, 'earring')
textured(ear, ROOT + '/extracted/casp/%s_full.png' % tex_name)
for ob in (head, ear):
    for p in ob.data.polygons: p.use_smooth = True
target = L.s2b((0.0790, 1.695, -0.002))
L.ortho_camera(target, (1, 0, 0), 0.075); L.render(ROOT + '/previews/%s_side.png' % prefix)
L.ortho_camera(L.s2b((0.0790, 1.697, -0.002)), (1, 0.15, 0.9), 0.045); L.render(ROOT + "/previews/%s_back34.png" % prefix)
L.ortho_camera(L.s2b((0.0790, 1.697, -0.002)), (1, 0.15, -0.9), 0.045); L.render(ROOT + "/previews/%s_front34.png" % prefix)
L.ortho_camera(L.s2b((0.0, 1.69, 0.0)), (0, -1, 0), 0.22); L.render(ROOT + '/previews/%s_front.png' % prefix)
# close-up 3/4 of the earring only
head.hide_render = True
L.ortho_camera(L.s2b((0.0815, 1.693, -0.002)), (1, -0.6, 0.25), 0.032); L.render(ROOT + '/previews/%s_closeup.png' % prefix)
