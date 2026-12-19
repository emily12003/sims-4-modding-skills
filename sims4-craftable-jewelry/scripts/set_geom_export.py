"""Write the Solitaire necklace, bracelet and ring as GEOM resources.

Each output mesh uses EA's Delicate GEOM of the same piece and level of detail as its template
(shader, material, bone list, vertex layout). Every new vertex takes its bone weights, second UV
(body-shape morphs) and colour from the nearest vertex of that template, so the piece moves and
reshapes with the Sim like EA's does.
    python37 tools/set_geom_export.py build/set_geom
Writes <out>/<piece>_<part>_lod<n>.geom and <out>/manifest.json ({EA GEOM key: file})."""
import os, sys, json, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from s4s_geom import read_geom, write_geom
from s4studio.model.geometry import Vertex
import earring_mesh as E
import set_parts as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASP = os.path.join(ROOT, 'extracted', 'casp')

# EA template GEOM per piece / part / LOD: (file in extracted/casp, index in the CAS part's list)
TEMPLATES = {
    'ring': {'main': ['5BE4B/01', '5BE4B/02', '5BE4B/03', '5BE4B/04']},
    'bracelet': {'main': ['5C213/01', '5C213/02', '5C213/03', '5C213/04']},
    'necklace': {'neck': ['5C002/01', '5C002/04', '5C002/06', '5C002/08'],
                 'chest': ['5C002/03', '5C002/05', '5C002/07', '5C002/09']},
}


def tgi_key(rel):
    """EA's key for an extracted GEOM, from the CAS part's tgis.txt listing."""
    folder, idx = rel.split('/')
    for line in open(os.path.join(CASP, folder, 'tgis.txt')):
        i, t, g, inst = line.split()
        if i == idx:
            return int(t, 16), int(g, 16), int(inst, 16)
    raise KeyError(rel)


class Nearest:
    """Nearest template vertex, by a uniform grid."""
    def __init__(self, verts, cell=0.004):
        self.v, self.cell, self.grid = verts, cell, {}
        for i, v in enumerate(verts):
            self.grid.setdefault(self._k(v.position), []).append(i)

    def _k(self, p):
        return tuple(int(p[i] // self.cell) for i in range(3))

    def find(self, p):
        k = self._k(p)
        best, bd = None, 1e9
        for r in range(0, 30):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    for dz in range(-r, r + 1):
                        if max(abs(dx), abs(dy), abs(dz)) != r:
                            continue
                        for i in self.grid.get((k[0] + dx, k[1] + dy, k[2] + dz), ()):
                            q = self.v[i].position
                            d = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 + (q[2] - p[2]) ** 2
                            if d < bd:
                                best, bd = i, d
            if best is not None and bd ** 0.5 < (r) * self.cell:
                break
        return self.v[best], bd ** 0.5


def build_geom(template_rel, mesh):
    tpl = read_geom(open(os.path.join(CASP, template_rel + '_015A1849.bin'), 'rb').read())
    near = Nearest(tpl.vertices)
    tans = E.tangents(mesh)
    verts, far = [], 0.0
    for i in range(len(mesh.pos)):
        src, d = near.find(mesh.pos[i])
        far = max(far, d)
        v = Vertex()
        v.position = list(mesh.pos[i])
        v.normal = list(mesh.nrm[i])
        v.uv = [list(mesh.uv[i])] + [list(u) for u in src.uv[1:]]
        v.blend_indices = list(src.blend_indices)
        v.blend_weights = list(src.blend_weights)
        v.colour = [list(c) for c in src.colour]
        v.tangent = list(tans[i])
        verts.append(v)
    assert len(verts) < 65536
    tpl.vertices = verts
    tpl.indices = [list(t) for t in mesh.tris]
    tpl.uv_stitches = []
    tpl.vertex_stitches = []
    tpl.slot_ray_intersections = []
    b = bytearray(write_geom(tpl))
    struct.pack_into('<I', b, 4, 0)       # EA's RCOL header (S4S writes 1 public chunk + type id)
    struct.pack_into('<I', b, 28, 0)
    return bytes(b), far


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    fit = S.load_fit()
    manifest = {}
    for piece, parts in TEMPLATES.items():
        for lod in range(4):
            meshes = S.piece_meshes(piece, lod, fit)
            for part, tpls in parts.items():
                data, far = build_geom(tpls[lod], meshes[part])
                name = '%s_%s_lod%d.geom' % (piece, part, lod)
                open(os.path.join(out, name), 'wb').write(data)
                g2 = read_geom(data)
                t, g, i = tgi_key(tpls[lod])
                manifest.setdefault(piece, {})['%08X:%08X:%016X' % (t, g, i)] = name
                print('%-28s %5d verts %5d tris  template %s  furthest weight source %.1f mm  readback %d verts' % (
                    name, len(meshes[part].pos), len(meshes[part].tris), tpls[lod], far * 1000, len(g2.vertices)))
    json.dump(manifest, open(os.path.join(out, 'manifest.json'), 'w'), indent=1)
