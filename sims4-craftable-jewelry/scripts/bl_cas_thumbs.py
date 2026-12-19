"""CAS catalog thumbnails like EA's: the piece worn on EA's female body, close up, transparent
background, one per crystal colour (texture swap), in EA's slots: group 1 = 100x100,
group 2 = 104x148 (earrings also 0x101/0x102, drawn on the other ear).
blender -b --factory-startup -P tools/bl_cas_thumbs.py -- <piece> [max parts]
Writes build/casthumb/<piece>/<PARTID>_<group>_rgb.jpg and _alpha.png."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector
import blender_lib as L
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[sys.argv.index('--') + 1:]
piece = args[0]
limit = int(args[1]) if len(args) > 1 else None
job = json.load(open(os.path.join(ROOT, 'build', 'casthumb', 'jobs.json')))[piece]
CARD = (0.80, 0.86, 0.93)
SKIN = (0.62, 0.42, 0.30)
# camera per slot: direction from the piece towards the camera (Sims space), shown width (m),
# and an offset of the view centre from the piece centre
VIEW = {
    'earrings': dict(side=+1, dir=(1.0, 0.05, 0.30), w={1: 0.060, 2: 0.070}, off=(0.0, 0.006, 0.0)),
    'necklace': dict(dir=(0.12, 0.06, 1.0), w={1: 0.110, 2: 0.150}, off={1: (0.0, -0.012, 0.0), 2: (0.0, 0.020, 0.0)}),
    'bracelet': dict(dir=(-0.60, 0.50, 0.80), w={1: 0.085, 2: 0.110}, off=(0.0, 0.0, 0.0)),
    'ring': dict(dir=(-0.45, 0.10, 1.0), w={1: 0.055, 2: 0.075}, off=(0.0, 0.012, 0.0)),
}[piece]
SIZE = {1: (100, 100), 2: (104, 148)}

L.clear_scene()
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
sc.render.film_transparent = True
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
sc.view_settings.view_transform = 'Standard'
if sc.world is None: sc.world = bpy.data.worlds.new('w')
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.8, 0.8, 0.82, 1); bg.inputs['Strength'].default_value = 0.8

skin = bpy.data.materials.new('skin'); skin.use_nodes = True
sb = skin.node_tree.nodes['Principled BSDF']
sb.inputs['Base Color'].default_value = SKIN + (1,); sb.inputs['Roughness'].default_value = 0.6
for part in ('yfTop_Nude', 'yfHead'):
    ob, g = L.geom_to_object(os.path.join(ROOT, 'extracted', 'body', '%s_lod0.geom' % part), part)
    ob.data.materials.clear(); ob.data.materials.append(skin)
    for p in ob.data.polygons: p.use_smooth = True

mat = bpy.data.materials.new('jewel'); mat.use_nodes = True
nt = mat.node_tree; tn = nt.nodes.new('ShaderNodeTexImage')
jb = nt.nodes['Principled BSDF']
nt.links.new(tn.outputs['Color'], jb.inputs['Base Color'])
jb.inputs['Metallic'].default_value = 0.0; jb.inputs['Roughness'].default_value = 0.35
pts = []
for gpath in job['geoms']:
    ob, g = L.geom_to_object(os.path.join(ROOT, gpath), os.path.basename(gpath))
    me = ob.data
    if not me.uv_layers:
        uvl = me.uv_layers.new()
        for poly in me.polygons:
            for li in poly.loop_indices:
                u, v = g.vertices[me.loops[li].vertex_index].uv[0][:2]
                uvl.data[li].uv = (u, 1 - v)
    me.materials.clear(); me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    pts += [L.b2s(tuple(v.co)) for v in me.vertices]


def centre(side, group):
    P = [p for p in pts if side is None or p[0] * side > 0]
    lo = [min(p[k] for p in P) for k in range(3)]; hi = [max(p[k] for p in P) for k in range(3)]
    off = VIEW['off'][group & 0xFF] if isinstance(VIEW['off'], dict) else VIEW['off']
    return Vector([(lo[k] + hi[k]) / 2 + off[k] for k in range(3)])


cdat = bpy.data.cameras.new('c'); cdat.type = 'ORTHO'
cob = bpy.data.objects.new('c', cdat); sc.collection.objects.link(cob); sc.camera = cob
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 3.0; sun.angle = math.radians(20)
sob = bpy.data.objects.new('sun', sun); sc.collection.objects.link(sob)


def place(group):
    side = VIEW.get('side')
    d = Vector(VIEW['dir'])
    if side is not None and group >= 0x100:
        side = -side; d.x = -d.x                               # the other ear
    d.normalize()
    c = centre(side, group)
    w, h = SIZE[group & 0xFF]
    sc.render.resolution_x, sc.render.resolution_y = 2 * w, 2 * h
    cdat.ortho_scale = VIEW['w'][group & 0xFF] * max(w, h) / w   # ortho_scale spans the longer side
    cob.location = L.s2b(tuple(c + d * 1.0))
    cob.rotation_euler = Vector(L.s2b(tuple(-d))).to_track_quat('-Z', 'Y').to_euler()
    r = Vector((d.z, 0, -d.x)).normalized(); u = d.cross(r)
    ld = (-r * 0.6 + u * 0.8 + d * 0.8).normalized()
    sob.rotation_euler = Vector(L.s2b(tuple(-ld))).to_track_quat('-Z', 'Y').to_euler()


out = os.path.join(ROOT, 'build', 'casthumb', piece); os.makedirs(out, exist_ok=True)
images = {}
parts = job['parts'][:limit] if limit else job['parts']
for k, part in enumerate(parts):
    tex = part['tex']
    if tex not in images:
        images[tex] = bpy.data.images.load(os.path.join(ROOT, tex))
    tn.image = images[tex]
    for group in part['groups']:
        place(group)
        tmp = os.path.join(out, '_render.png'); sc.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        w, h = SIZE[group & 0xFF]
        im = bpy.data.images.load(tmp); im.scale(w, h)
        a = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
        rgb, al = a[:, :, :3], a[:, :, 3:4]
        comp = rgb * al + (1 - al) * np.array(CARD, dtype=np.float32)
        base = os.path.join(out, '%08X_%03X' % (part['part_id'], group))
        o = bpy.data.images.new('o', w, h, alpha=False)
        o.pixels[:] = np.concatenate([np.clip(comp, 0, 1), np.ones_like(al)], axis=2).ravel()
        o.filepath_raw = base + '_rgb.jpg'; o.file_format = 'JPEG'; o.save()
        if k == 0:
            o.filepath_raw = base + '_preview.png'; o.file_format = 'PNG'; o.save()
        m = bpy.data.images.new('a', w, h, alpha=False)
        m.pixels[:] = np.concatenate([al, al, al, np.ones_like(al)], axis=2).ravel()
        m.filepath_raw = base + '_alpha.png'; m.file_format = 'PNG'; m.save()
        for x in (im, o, m): bpy.data.images.remove(x)
    print(piece, k + 1, '/', len(parts), part['name']); sys.stdout.flush()
