"""Model table (MTBL, 81CA1A10): the game's per-model bounding box, used to frame the icons it
draws itself, such as the inventory icon of a crafted piece. A model with no entry is framed as if it
were much bigger, so it comes out as a speck in the middle of the icon.

EA's expansion packs ship one table per model: group 0, instance = the model's instance, one entry.
Layout (version 3): 'MTBL', u32 version, u32 count, then 56-byte entries:
  u64 model instance, u64 (0), u32 flags, 6 floats box (min xyz, max xyz), f32, u32, u32.
The box is the union of the model's LOD 0 meshes, leaving out the flat drop-shadow mesh."""
import io
import struct
import s4s_geom  # noqa: F401  (puts the Sims 4 Studio add-on on the path)
from s4studio.buybuild.geometry import ModelLod

T_MTBL = 0x81CA1A10
ENTRY = 56


def entries(table):
    assert table[:4] == b'MTBL', 'not a model table'
    ver, n = struct.unpack_from('<II', table, 4)
    assert ver == 3 and len(table) == 12 + ENTRY * n, 'unexpected model table layout'
    return {struct.unpack_from('<Q', table, 12 + ENTRY * k)[0]: table[12 + ENTRY * k:12 + ENTRY * (k + 1)] for k in range(n)}


def lod0_box(mlod0):
    m = ModelLod.Serializer()
    m.read(io.BytesIO(mlod0))
    lo, hi = [1e9] * 3, [-1e9] * 3
    for me in m.get_block(1, ModelLod).meshes:
        if me.is_dropshadow():
            continue
        lo = [min(a, b) for a, b in zip(lo, me.bounds.min)]
        hi = [max(a, b) for a, b in zip(hi, me.bounds.max)]
    assert lo[0] < 1e9, 'no meshes'
    return lo + hi


def table_for(model_inst, mlod0, template_entry=None):
    """A one-entry table for our model. template_entry: EA's entry for the model we cloned, so the
    other fields match it; only the instance and the box are ours."""
    e = bytearray(template_entry or bytes(ENTRY))
    struct.pack_into('<QQ', e, 0, model_inst, 0)
    struct.pack_into('<6f', e, 20, *lod0_box(mlod0))
    return b'MTBL' + struct.pack('<II', 3, 1) + bytes(e)
