"""Turn the procedural earring into GEOM resources, using EA's Delicate earring GEOM
for each LOD as the template (material/shader, bone list, vertex attributes)."""
import os, sys, collections, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from s4s_geom import read_geom, write_geom
from s4studio.model.geometry import Vertex
import earring_mesh as EM

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_DIR = os.path.join(ROOT, 'extracted', 'casp', '5C236')  # Delicate (Alabaster) earrings
TEMPLATES = ['01_015A1849.bin', '02_015A1849.bin', '03_015A1849.bin', '04_015A1849.bin']  # LOD0..3


def side_constants(g):
    """Per-ear constant attributes (UV1, colour, blend data) of the EA template."""
    out = {}
    for side, test in (('L', lambda v: v.position[0] > 0), ('R', lambda v: v.position[0] < 0)):
        vs = [v for v in g.vertices if test(v)]
        uv1 = collections.Counter(tuple(round(a, 6) for a in v.uv[1]) for v in vs).most_common(1)[0][0]
        col = collections.Counter(tuple(v.colour[0]) for v in vs).most_common(1)[0][0]
        bi = collections.Counter(tuple(v.blend_indices) for v in vs).most_common(1)[0][0]
        bw = collections.Counter(tuple(v.blend_weights) for v in vs).most_common(1)[0][0]
        out[side] = dict(uv1=list(uv1), colour=list(col), bi=list(bi), bw=list(bw))
    return out


def ea_header(data):
    """Match EA's RCOL header bytes (S4S writes 1 public chunk + type id; EA writes zeros)."""
    b = bytearray(data)
    struct.pack_into('<I', b, 4, 0)
    struct.pack_into('<I', b, 28, 0)
    return bytes(b)


def build_geom(lod):
    tpl_bytes = open(os.path.join(TEMPLATE_DIR, TEMPLATES[lod]), 'rb').read()
    g = read_geom(tpl_bytes)
    consts = side_constants(g)
    left, right = EM.build_pair(lod)
    verts, tris = [], []
    for side, m in (('L', left), ('R', right)):
        base = len(verts)
        tans = EM.tangents(m)
        c = consts[side]
        for i in range(len(m.pos)):
            v = Vertex()
            v.position = list(m.pos[i])
            v.normal = list(m.nrm[i])
            v.uv = [list(m.uv[i]), list(c['uv1'])]
            v.blend_indices = list(c['bi'])
            v.blend_weights = list(c['bw'])
            v.colour = [list(c['colour'])]
            v.tangent = list(tans[i])
            verts.append(v)
        tris += [[a + base, b + base, cc + base] for a, b, cc in m.tris]
    assert len(verts) < 65536
    g.vertices = verts
    g.indices = tris
    g.uv_stitches = []
    g.vertex_stitches = []
    g.slot_ray_intersections = []
    return ea_header(write_geom(g)), len(verts), len(tris)


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for lod in range(4):
        data, nv, nt = build_geom(lod)
        open(os.path.join(out, 'lod%d.geom' % lod), 'wb').write(data)
        # read back to make sure it parses
        g2 = read_geom(data)
        print('LOD%d: %d verts, %d tris, %d bytes, readback %d verts' % (lod, nv, nt, len(data), len(g2.vertices)))
