"""Use Sims 4 Studio's own Blender-addon GEOM code outside Blender (bpy stubbed)."""
import sys, types, io
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
ADDON = config.need(config.S4S_ADDON, 's4s_addon_dir (Sims 4 Studio Blender add-on, unzipped)')
if 'bpy' not in sys.modules:
    bpy = types.ModuleType('bpy'); bpy.app = types.SimpleNamespace(version=(4, 4, 0)); sys.modules['bpy'] = bpy
sys.path.insert(0, ADDON)
from s4studio.cas.geometry import BodyGeometry
from s4studio.core import ResourceKey

def read_geom(data):
    g = BodyGeometry(ResourceKey(BodyGeometry.ID))
    g.read(io.BytesIO(data))
    return g

def write_geom(g, keep_declarations=True):
    """Write a GEOM. By default the vertex layout read from the file (EA's element order)
    is kept; the add-on would otherwise rebuild it in its own order."""
    if keep_declarations and getattr(g.vertex_format, 'declarations', None):
        g.vertex_format.from_vertex = lambda vertex: None
    s = io.BytesIO()
    g.write(s)
    return s.getvalue()
