"""Read Sims 4 object models (MODL / MLOD) with Sims 4 Studio's add-on code, outside Blender."""
import io
import s4s_geom  # stubs bpy and puts the add-on on sys.path
from s4studio.buybuild.geometry import Model, ModelLod, ObjectMesh, VertexBuffer, IndexBuffer
from s4studio.core import ResourceKey


def read_mlod(data):
    m = ModelLod(ResourceKey(ModelLod.ID))
    m.read(io.BytesIO(data))
    return m


def read_modl(data):
    m = Model(ResourceKey(Model.ID))
    m.read(io.BytesIO(data))
    return m
