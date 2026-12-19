"""Extract EA's display models for the Delicate necklace, bracelet and ring (MODL, MLOD groups 0/1
and shadows), plus the default-crystal diffuse texture, and dump LOD0's meshes for previews.
Python 3.7:  python -I tools/display_dump.py
Writes extracted/model_<piece>/ and build/display_<piece>.json."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dbpf import read_index, read_entry
from s4s_model import read_mlod
import dst

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import config
GAME = config.need(config.GAME, 'game_dir')
SOURCES = [GAME + '/Delta/%s/ClientDeltaBuild0.package' % config.PACK, GAME + '/%s/ClientFullBuild0.package' % config.PACK]
MODELS = {'necklace': 0x5D8F475945011631, 'bracelet': 0xDE568EDF60575B29, 'ring': 0x3220008E53326231}
T_MODL, T_MLOD, T_DDS = 0x01661233, 0x01D10F34, 0x00B2D882


def index():
    out = {}
    for p in SOURCES:
        for e in read_index(p):
            k = (e['type'], e['group'], e['inst'])
            if k not in out and e['comp'] != 0xFFE0:
                out[k] = (p, e)
    return out


def main():
    idx = index()
    for piece, inst in MODELS.items():
        folder = os.path.join(ROOT, 'extracted', 'model_' + piece)
        os.makedirs(folder, exist_ok=True)
        for (t, g, i), (p, e) in idx.items():
            if i == inst and t in (T_MODL, T_MLOD):
                open(os.path.join(folder, '%08X_%08X.bin' % (t, g)), 'wb').write(read_entry(p, e))
        m = read_mlod(open(os.path.join(folder, '%08X_00000000.bin' % T_MLOD), 'rb').read())
        meshes = []
        for mi, me in enumerate(m.meshes):
            V, T = me.get_vertices(), me.get_triangles()
            meshes.append(dict(index=mi, shadow=bool(me.is_dropshadow), pos=[list(v.position) for v in V],
                               uv=[list(v.uv[0]) if v.uv else [0, 0] for v in V], tris=[list(t) for t in T]))
        # default material's diffuse (first element) and one crystal variant
        ms = m.meshes[0].material
        tex = []
        for el in ms.elements[:2]:
            prm = el.material.material_block._MaterialBlock__parameters
            for k, v in prm.items():
                if '%08X' % int(k) == '6CC0FD85' and hasattr(v[0], 'i'):
                    tex.append((v[0].t, v[0].g, v[0].i))
        for n, key in enumerate(tex):
            if key in idx:
                d = read_entry(*idx[key])
                open(os.path.join(folder, 'diffuse_%d_plain.dds' % n), 'wb').write(dst.unshuffle(d))
        print(piece, 'meshes', [(x['index'], len(x['pos']), len(x['tris']), 'shadow' if x['shadow'] else '') for x in meshes],
              'materials', len(ms.elements), 'diffuse', ['%016X' % k[2] for k in tex], 'files', sorted(os.listdir(folder)))
        json.dump(dict(meshes=meshes), open(os.path.join(ROOT, 'build', 'display_%s.json' % piece), 'w'))


if __name__ == '__main__':
    main()
