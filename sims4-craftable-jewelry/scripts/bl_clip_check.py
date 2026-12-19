"""How much of each set piece (and of EA's Delicate piece, for comparison) is inside the body.
blender -b --factory-startup -P tools/bl_clip_check.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils.bvhtree import BVHTree
from mathutils import Vector
import blender_lib as L
import set_parts as S
from s4s_geom import read_geom

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
verts, faces = [], []
for part in ('yfTop_Nude', 'yfHead'):
    g = read_geom(open(ROOT + '/extracted/body/%s_lod0.geom' % part, 'rb').read())
    base = len(verts)
    verts += [Vector(v.position) for v in g.vertices]
    faces += [tuple(i + base for i in t) for t in g.indices]
    print(part, len(g.vertices), 'verts')
body = BVHTree.FromPolygons(verts, faces)


def report(name, pts):
    depths = []
    for p in pts:
        loc, nrm, idx, dist = body.find_nearest(Vector(p))
        if loc is None:
            continue
        d = (Vector(p) - loc).dot(nrm)
        depths.append(d if d < 0 else 0.0)
    inside = [d for d in depths if d < -0.0002]
    print('%-26s %5d verts, %4d inside the body (%.0f%%), deepest %.1f mm' % (name, len(pts), len(inside), 100.0 * len(inside) / max(1, len(pts)), -1000 * min(depths + [0.0])))


fit = S.load_fit()
TPL = {'ring': ['5BE4B/01'], 'bracelet': ['5C213/01'], 'necklace': ['5C002/01', '5C002/03']}
for piece in ('ring', 'bracelet', 'necklace'):
    for k, m in S.piece_meshes(piece, 0, fit).items():
        report('mine %s %s' % (piece, k), m.pos)
    pts = []
    for f in TPL[piece]:
        g = read_geom(open(ROOT + '/extracted/casp/%s_015A1849.bin' % f, 'rb').read())
        pts += [v.position for v in g.vertices]
    report('EA Delicate %s' % piece, pts)
