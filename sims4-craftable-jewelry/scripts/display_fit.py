"""Find how EA moved each Delicate piece from the body (CAS mesh) onto its display stand:
a rigid transform (rotation + translation, optional uniform scale) found by aligning the CAS
template's vertices onto the display model's jewellery (principal-axes start, then ICP).
Python 3.7:  python -I tools/display_fit.py      -> build/display_fit.json"""
import sys, os, json, math, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from s4s_geom import read_geom
import set_fit as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAS_SRC = {'necklace': ['5C002/01', '5C002/03'], 'bracelet': ['5C213/01'], 'ring': ['5BE4B/01']}
# display-texture band that holds the jewellery art (display pixel rows) and texture height
BAND = {'necklace': (63.0, 128.5, 256), 'bracelet': (95.5, 128.5, 128), 'ring': (-0.5, 64.5, 128)}


def jewellery_components(mesh, piece):
    lo, hi, h = BAND[piece]
    n = len(mesh['pos'])
    par = list(range(n))

    def f(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for t in mesh['tris']:
        for b in t[1:]:
            ra, rb = f(t[0]), f(b)
            if ra != rb: par[ra] = rb
    comps = {}
    for i in range(n):
        comps.setdefault(f(i), []).append(i)
    return [c for c in comps.values() if all(lo <= mesh['uv'][i][1] * h <= hi for i in c)]


def eig_sym(A):
    """Jacobi eigen decomposition of a symmetric n x n matrix; returns (values, vectors as columns)."""
    n = len(A)
    a = [row[:] for row in A]
    v = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for _ in range(200):
        p, q = max(((i, j) for i in range(n) for j in range(i + 1, n)), key=lambda ij: abs(a[ij[0]][ij[1]]))
        if abs(a[p][q]) < 1e-20:
            break
        th = 0.5 * math.atan2(2 * a[p][q], a[q][q] - a[p][p])
        c, s = math.cos(th), math.sin(th)
        for k in range(n):
            x, y = a[k][p], a[k][q]; a[k][p] = c * x - s * y; a[k][q] = s * x + c * y
        for k in range(n):
            x, y = a[p][k], a[q][k]; a[p][k] = c * x - s * y; a[q][k] = s * x + c * y
        for k in range(n):
            x, y = v[k][p], v[k][q]; v[k][p] = c * x - s * y; v[k][q] = s * x + c * y
    return [a[i][i] for i in range(n)], v


def horn(P, Q, with_scale=False):
    """Best rotation R, scale s, translation t with s*R*p + t ~ q (Horn's quaternion method)."""
    cp, cq = F.mean(P), F.mean(Q)
    S = [[0.0] * 3 for _ in range(3)]
    for p, q in zip(P, Q):
        a, b = F.sub(p, cp), F.sub(q, cq)
        for i in range(3):
            for j in range(3):
                S[i][j] += a[i] * b[j]
    (Sxx, Sxy, Sxz), (Syx, Syy, Syz), (Szx, Szy, Szz) = S
    N = [[Sxx + Syy + Szz, Syz - Szy, Szx - Sxz, Sxy - Syx],
         [Syz - Szy, Sxx - Syy - Szz, Sxy + Syx, Szx + Sxz],
         [Szx - Sxz, Sxy + Syx, -Sxx + Syy - Szz, Syz + Szy],
         [Sxy - Syx, Szx + Sxz, Syz + Szy, -Sxx - Syy + Szz]]
    vals, vecs = eig_sym(N)
    k = max(range(4), key=lambda i: vals[i])
    w, x, y, z = [vecs[r][k] for r in range(4)]
    R = [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
         [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
         [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]
    s = 1.0
    if with_scale:
        num = sum(F.dot(F.sub(q, cq), apply(R, 1.0, [0, 0, 0], F.sub(p, cp))) for p, q in zip(P, Q))
        den = sum(F.dot(F.sub(p, cp), F.sub(p, cp)) for p in P)
        s = num / den
    t = F.sub(cq, apply(R, s, [0, 0, 0], cp))
    return R, s, t


def apply(R, s, t, p):
    return [s * (R[i][0] * p[0] + R[i][1] * p[1] + R[i][2] * p[2]) + t[i] for i in range(3)]


def nearest_fn(Q):
    """Brute-force nearest neighbour (the point sets are small)."""
    def find(p):
        best, bd = 0, 1e18
        px, py, pz = p
        for i, q in enumerate(Q):
            d = (q[0] - px) ** 2 + (q[1] - py) ** 2 + (q[2] - pz) ** 2
            if d < bd:
                best, bd = i, d
        return best, math.sqrt(bd)
    return find


def icp(P, Q, R, s, t, iters=25, with_scale=False):
    find = nearest_fn(Q)
    for _ in range(iters):
        X = [apply(R, s, t, p) for p in P]
        pairs = [find(x) for x in X]
        d = sorted(dd for _, dd in pairs)
        cut = d[int(0.9 * (len(d) - 1))]               # ignore the worst 10 % (pieces EA left out)
        A = [p for p, (j, dd) in zip(P, pairs) if dd <= cut]
        B = [Q[j] for p, (j, dd) in zip(P, pairs) if dd <= cut]
        R, s, t = horn(A, B, with_scale)
    X = [apply(R, s, t, p) for p in P]
    d = [find(x)[1] for x in X]
    rms = math.sqrt(sum(x * x for x in d) / len(d))
    med = sorted(d)[len(d) // 2]
    return R, s, t, rms, med


def principal(P):
    c, ev = F.pca(P)
    return c, [ev[2][1], ev[1][1], ev[0][1]]          # largest first


def fit(piece):
    P = []
    for rel in CAS_SRC[piece]:
        g = read_geom(open(os.path.join(ROOT, 'extracted', 'casp', rel + '_015A1849.bin'), 'rb').read())
        P += [list(v.position) for v in g.vertices]
    D = json.load(open(os.path.join(ROOT, 'build', 'display_%s.json' % piece)))
    mesh = D['meshes'][0]
    comps = jewellery_components(mesh, piece)
    Q = [mesh['pos'][i] for c in comps for i in c]
    P_full = P
    P = P[::max(1, len(P) // 300)]          # a few hundred points are plenty for a rigid fit
    Q = Q[::max(1, len(Q) // 400)] if len(Q) > 800 else Q
    cp, ap = principal(P)
    cq, aq = principal(Q)
    best = None
    for sx, sy in itertools.product((1, -1), repeat=2):
        # rotation taking P's principal axes onto Q's (with sign choices, right-handed)
        bp = [ap[0], ap[1], F.cross(ap[0], ap[1])]
        b1, b2 = F.mul(aq[0], sx), F.mul(aq[1], sy)
        bq = [b1, b2, F.cross(b1, b2)]
        R0 = [[sum(bq[k][i] * bp[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
        t0 = F.sub(cq, apply(R0, 1.0, [0, 0, 0], cp))
        R, s, t, rms, med = icp(P, Q, R0, 1.0, t0)
        if best is None or rms < best[3]:
            best = (R, s, t, rms, med)
    R, s, t, rms, med = best
    # allow a uniform scale once the pose is right (EA draws some display pieces bigger)
    R2, s2, t2, rms2, med2 = icp(P, Q, R, s, t, iters=15, with_scale=True)
    if rms2 < 0.8 * rms and abs(s2 - 1) > 0.03:
        R, s, t, rms, med = R2, s2, t2, rms2, med2
    return dict(R=R, s=s, t=t, rms=rms, median=med, n_cas=len(P), n_display=len(Q),
                jewellery_vertices=sorted(i for c in comps for i in c))


if __name__ == '__main__':
    out = {}
    for piece in ('necklace', 'bracelet', 'ring'):
        r = fit(piece)
        out[piece] = r
        sys.stdout.flush()
        print('%-9s scale %.3f  translate %s  rms %.2f mm  median %.2f mm  (CAS %d -> display %d verts)' % (
            piece, r['s'], ['%.4f' % x for x in r['t']], r['rms'] * 1000, r['median'] * 1000, r['n_cas'], r['n_display']))
        print('          rotation rows %s' % [['%.3f' % x for x in row] for row in r['R']])
    json.dump(out, open(os.path.join(ROOT, 'build', 'display_fit.json'), 'w'), indent=1)
