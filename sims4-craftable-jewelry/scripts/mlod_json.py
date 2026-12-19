"""Dump every mesh of an MLOD resource to JSON (pos, uv, tris) for previews and thumbnails.
Python 3.7:  python -I tools/mlod_json.py <mlod.bin> <out.json> [block ref]"""
import sys, os, io, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s4s_geom  # noqa: F401  (puts the Sims 4 Studio add-on on the path)
from s4studio.buybuild.geometry import ModelLod

rc = ModelLod.Serializer()
rc.read(io.BytesIO(open(sys.argv[1], 'rb').read()))
meshes = []
ref = int(sys.argv[3]) if len(sys.argv) > 3 else 1      # 2 = the MLOD inside a MODL
for mi, me in enumerate(rc.get_block(ref, ModelLod).meshes):
    V, T = me.get_vertices(), me.get_triangles()
    meshes.append(dict(index=mi, pos=[list(v.position) for v in V],
                       uv=[list(v.uv[0])[:2] if v.uv else [0, 0] for v in V], tris=[list(t) for t in T]))
json.dump(dict(meshes=meshes), open(sys.argv[2], 'w'))
print(sys.argv[2], [len(m['pos']) for m in meshes])
