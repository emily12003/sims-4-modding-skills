"""Picker / inventory thumbnails in EA's style: the whole display, EA's camera (fitted by
thumb_camera_fit.py), soft light, drop shadow, transparent background (the game draws its own
card behind it). Writes RGB JPEGs + grey alpha PNGs; thumb_alfa.py merges them EA's way.
blender -b --factory-startup -P tools/bl_picker_thumbs.py -- <ea|our> <piece> [<piece> ...]"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector
import blender_lib as L
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[sys.argv.index('--') + 1:]
which, pieces = args[0], args[1:]
CAM = json.load(open(os.path.join(ROOT, 'build', 'thumbfit', 'cameras.json')))
TEX = {'earrings': 'extracted/model/diffuse_0.png'}
CARD = (0.80, 0.86, 0.93)          # colour under see-through pixels (close to the picker card)
SIZE = 348                          # render at 3x the largest thumbnail


def basis(az, el):
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)))
    r = Vector((d.z, 0.0, -d.x)).normalized()
    return d, r, d.cross(r)


for piece in pieces:
    cam = CAM[piece]
    D = json.load(open(os.path.join(ROOT, 'build', 'thumbfit', '%s_%s.json' % (which, piece))))
    for ob in list(bpy.data.objects): bpy.data.objects.remove(ob)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 96; sc.cycles.use_denoising = True
    sc.render.resolution_x = sc.render.resolution_y = SIZE
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
    sc.view_settings.view_transform = 'Standard'
    if sc.world is None: sc.world = bpy.data.worlds.new('w')
    sc.world.use_nodes = True
    sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.75, 0.78, 0.82, 1)
    sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.9
    img = bpy.data.images.load(os.path.join(ROOT, TEX.get(piece, 'extracted/model_%s/diffuse_0.png' % piece)))
    mat = bpy.data.materials.new('t'); mat.use_nodes = True
    nt = mat.node_tree; tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img
    bsdf = nt.nodes['Principled BSDF']
    nt.links.new(tn.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.45
    lo = [1e9] * 3
    for mesh in D['meshes']:
        ys = [q[1] for q in mesh['pos']]
        if len(mesh['pos']) <= 4 or max(ys) - min(ys) < 0.001:
            continue                                # EA's flat shadow cards; we render a real shadow
        me = bpy.data.meshes.new('m')
        me.from_pydata([L.s2b(p) for p in mesh['pos']], [], [tuple(t) for t in mesh['tris']])
        uvl = me.uv_layers.new()
        for poly in me.polygons:
            poly.use_smooth = True
            for li in poly.loop_indices:
                u, v = mesh['uv'][me.loops[li].vertex_index][:2]; uvl.data[li].uv = (u, 1 - v)
        me.materials.append(mat)
        ob = bpy.data.objects.new('m', me); sc.collection.objects.link(ob)
        for p in mesh['pos']: lo = [min(lo[k], p[k]) for k in range(3)]
    # shadow catcher floor at the stand's foot
    bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0, 0, lo[1]))
    bpy.context.active_object.is_shadow_catcher = True
    d, r, u = basis(cam['az'], cam['el'])
    c = Vector(cam['centre'])
    cdat = bpy.data.cameras.new('c'); cdat.type = 'ORTHO'; cdat.ortho_scale = cam['ortho_width']
    cob = bpy.data.objects.new('c', cdat); sc.collection.objects.link(cob); sc.camera = cob
    loc = c + d * 1.0
    cob.location = L.s2b(tuple(loc))
    cob.rotation_euler = (Vector(L.s2b(tuple(-d)))).to_track_quat('-Z', 'Y').to_euler()
    # key light from the camera's upper left, so the shadow falls to the lower right like EA's
    ld = (-r * 0.8 + u * 0.4 + Vector((0, 1, 0)) * 1.0 + d * 0.3).normalized()
    sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 3.2; sun.angle = math.radians(12)
    sob = bpy.data.objects.new('sun', sun); sc.collection.objects.link(sob)
    sob.rotation_euler = Vector(L.s2b(tuple(-ld))).to_track_quat('-Z', 'Y').to_euler()
    out = os.path.join(ROOT, 'build', 'thumbfit', '%s_%s' % (which, piece)); os.makedirs(out, exist_ok=True)
    big = os.path.join(out, 'render.png'); sc.render.filepath = big
    bpy.ops.render.render(write_still=True)
    for size, px in ((3, 116), (2, 78), (1, 64)):
        im = bpy.data.images.load(big); im.scale(px, px)
        a = np.array(im.pixels[:], dtype=np.float32).reshape(px, px, 4)
        rgb, al = a[:, :, :3], a[:, :, 3:4]                         # PNG alpha is straight
        comp = rgb * al + (1 - al) * np.array(CARD, dtype=np.float32)
        o = bpy.data.images.new('o%d' % size, px, px, alpha=False)
        o.pixels[:] = np.concatenate([np.clip(comp, 0, 1), np.ones_like(al)], axis=2).ravel()
        o.filepath_raw = os.path.join(out, 'rgb%d.jpg' % size); o.file_format = 'JPEG'; o.save()
        if size == 3:                                               # preview of how the picker shows it
            o.filepath_raw = os.path.join(out, 'preview.png'); o.file_format = 'PNG'; o.save()
        m = bpy.data.images.new('a%d' % size, px, px, alpha=False)
        m.pixels[:] = np.concatenate([al, al, al, np.ones_like(al)], axis=2).ravel()
        m.filepath_raw = os.path.join(out, 'alpha%d.png' % size); m.file_format = 'PNG'; m.save()
    print(which, piece, 'rendered')
