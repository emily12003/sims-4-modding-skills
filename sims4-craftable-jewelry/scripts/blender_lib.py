"""Helpers used inside Blender (run with blender --background --python ...)."""
import sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy, bmesh
from mathutils import Vector
from s4s_geom import read_geom

# Sims 4 meshes are Y-up; Blender is Z-up. Map (x, y, z)_sims -> (x, -z, y)_blender.
def s2b(p): return (p[0], -p[2], p[1])
def b2s(p): return (p[0], p[2], -p[1])

def geom_to_object(path, name, color=(0.8, 0.8, 0.8, 1)):
    g = read_geom(open(path, 'rb').read())
    me = bpy.data.meshes.new(name)
    me.from_pydata([s2b(v.position) for v in g.vertices], [], [tuple(t) for t in g.indices])
    me.update()
    uv = me.uv_layers.new(name='UV0')
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            u, v = g.vertices[vi].uv[0]
            uv.data[li].uv = (u, 1 - v)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    mat = bpy.data.materials.new(name + '_mat'); mat.diffuse_color = color
    me.materials.append(mat)
    return ob, g

def clear_scene():
    for ob in list(bpy.data.objects): bpy.data.objects.remove(ob, do_unlink=True)

def setup_render(res=(900, 900)):
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.light = 'STUDIO'
    sc.display.shading.color_type = 'MATERIAL'
    sc.display.shading.show_cavity = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.world = sc.world or bpy.data.worlds.new('w')
    sc.display.shading.background_type = 'VIEWPORT' if False else 'WORLD'
    return sc

def ortho_camera(target, direction, scale):
    cam_data = bpy.data.cameras.new('cam'); cam_data.type = 'ORTHO'; cam_data.ortho_scale = scale
    cam = bpy.data.objects.new('cam', cam_data); bpy.context.scene.collection.objects.link(cam)
    t = Vector(target); d = Vector(direction).normalized()
    cam.location = t + d * 1.0
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    cam_data.clip_start = 0.001; cam_data.clip_end = 10
    bpy.context.scene.camera = cam
    return cam

def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
