"""Measure where EA's Delicate necklace, bracelet and ring sit on the body, so the Solitaire
set pieces can be placed in the same spots. Python 3.7 (Sims 4 Studio add-on), no numpy.
Writes build/set_fit.json:
  ring:     centre, axis (along the finger), top (towards the back of the hand), side,
            inner radius of EA's band (finger clearance)
  bracelet: centre, axis (along the forearm), top, side, inner radius per angle (wrist clearance)
  necklace: centreline of EA's middle strand (closed loop, from the front low point), and
            the chest slope at the front."""
import sys, os, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from s4s_geom import read_geom

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASP = os.path.join(ROOT, 'extracted', 'casp')
TEX_W, TEX_H = 1024, 2048


def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def sub(a, b): return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
def add(a, b): return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
def mul(a, s): return [a[0] * s, a[1] * s, a[2] * s]
def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def norm(a):
    l = math.sqrt(dot(a, a)); return [a[0] / l, a[1] / l, a[2] / l]
def mean(P): return [sum(p[i] for p in P) / len(P) for i in range(3)]


def eig3(A):
    """Eigen pairs of a symmetric 3x3 matrix (Jacobi), smallest first."""
    a = [row[:] for row in A]
    v = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    for _ in range(100):
        p, q = max(((i, j) for i in range(3) for j in range(i + 1, 3)), key=lambda ij: abs(a[ij[0]][ij[1]]))
        if abs(a[p][q]) < 1e-18:
            break
        th = 0.5 * math.atan2(2 * a[p][q], a[q][q] - a[p][p])
        c, s = math.cos(th), math.sin(th)
        for k in range(3):
            x, y = a[k][p], a[k][q]; a[k][p] = c * x - s * y; a[k][q] = s * x + c * y
        for k in range(3):
            x, y = a[p][k], a[q][k]; a[p][k] = c * x - s * y; a[q][k] = s * x + c * y
        for k in range(3):
            x, y = v[k][p], v[k][q]; v[k][p] = c * x - s * y; v[k][q] = s * x + c * y
    return sorted((a[i][i], [v[k][i] for k in range(3)]) for i in range(3))


def pca(P):
    c = mean(P)
    C = [[sum((p[i] - c[i]) * (p[j] - c[j]) for p in P) / len(P) for j in range(3)] for i in range(3)]
    return c, eig3(C)


def load(rel):
    return read_geom(open(os.path.join(CASP, rel), 'rb').read())


def in_box(v, box):
    x, y = v.uv[0][0] * TEX_W, v.uv[0][1] * TEX_H
    return box[0] <= x < box[1] and box[2] <= y < box[3]


def components(g):
    par = list(range(len(g.vertices)))

    def f(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for t in g.indices:
        for a, b in ((t[0], t[1]), (t[1], t[2])):
            ra, rb = f(a), f(b)
            if ra != rb: par[ra] = rb
    seen = {}
    for i, v in enumerate(g.vertices):
        k = tuple(round(c, 5) for c in v.position)
        if k in seen:
            ra, rb = f(i), f(seen[k])
            if ra != rb: par[ra] = rb
        else:
            seen[k] = i
    out = {}
    for i in range(len(g.vertices)):
        out.setdefault(f(i), []).append(i)
    return list(out.values())


def radial(p, c, axis):
    d = sub(p, c)
    d = sub(d, mul(axis, dot(d, axis)))
    return math.sqrt(dot(d, d)), d


def fit_ring():
    g = load('5BE4B/01_015A1849.bin')
    gem_box = (727, 768, 0, 44)
    main_bone = 0      # the stone ring; bone 1 carries EA's second, thin band on another finger
    V = [v for v in g.vertices if v.blend_indices[0] == main_bone and v.blend_weights[0] > 0.5]
    M = [v.position for v in V if not in_box(v, gem_box)]
    G = [v.position for v in V if in_box(v, gem_box)]
    c, ev = pca(M)
    axis = norm(ev[0][1])
    top = sub(mean(G), c); top = norm(sub(top, mul(axis, dot(top, axis))))
    side = cross(axis, top)
    # band centre: the band is round, so centre it between the extremes across the finger
    ps = [dot(p, side) for p in M]
    pt = [dot(p, top) for p in M]
    pa = [dot(p, axis) for p in M]
    r_out = (max(ps) - min(ps)) / 2
    centre = add(add(mul(side, (max(ps) + min(ps)) / 2), mul(top, min(pt) + r_out)), mul(axis, sum(pa) / len(pa)))
    # finger clearance: the band's inner surface (ignore the stone and its setting, above the band)
    rs = [radial(p, centre, axis)[0] for p in M if dot(sub(p, centre), top) < 0.6 * r_out]
    r_in = sorted(rs)[max(0, int(0.02 * len(rs)))]
    return dict(centre=centre, axis=axis, top=top, side=side, r_outer=r_out, r_inner=r_in)


def fit_bracelet(ring):
    g = load('5C213/01_015A1849.bin')
    P = [v.position for v in g.vertices]
    c, ev = pca(P)
    axis = norm(ev[0][1])
    if dot(axis, ring['axis']) < 0:
        axis = mul(axis, -1)
    # the stone faces the back of the wrist, like the ring's stone faces the back of the hand
    top = norm(sub(ring['top'], mul(axis, dot(ring['top'], axis))))
    side = cross(axis, top)
    # wrist clearance per angle: smallest distance of EA's bangles from the forearm axis
    bins = 24
    inner = [None] * bins
    for p in P:
        r, d = radial(p, c, axis)
        ang = math.atan2(dot(d, side), dot(d, top)) % (2 * math.pi)
        k = int(ang / (2 * math.pi) * bins) % bins
        inner[k] = r if inner[k] is None else min(inner[k], r)
    # fill empty bins from neighbours
    for _ in range(bins):
        for k in range(bins):
            if inner[k] is None:
                nb = [inner[(k - 1) % bins], inner[(k + 1) % bins]]
                nb = [x for x in nb if x is not None]
                if nb: inner[k] = sum(nb) / len(nb)
    return dict(centre=c, axis=axis, top=top, side=side, inner=inner,
                axial_extent=[min(dot(sub(p, c), axis) for p in P), max(dot(sub(p, c), axis) for p in P)])


def fit_necklace():
    g = load('5C002/03_015A1849.bin')
    comps = components(g)
    # EA's middle strand: the component reaching furthest round the neck whose low point is
    # about 1.544 m (the outer strand drops to 1.49 m, the inner one is in the neck mesh)
    best = None
    for cpt in comps:
        P = [g.vertices[i].position for i in cpt]
        lo = min(p[1] for p in P)
        span = max(p[0] for p in P) - min(p[0] for p in P)
        if span > 0.08 and 1.53 < lo < 1.56:
            best = P
    assert best, 'middle strand not found'
    P = best
    front = min(P, key=lambda p: p[1])
    back = max(P, key=lambda p: p[1])
    zc = (front[2] + back[2]) / 2
    # centreline: mean position per angle about the vertical through the strand's middle
    bins = 72
    acc = [[0.0, 0.0, 0.0, 0] for _ in range(bins)]
    for p in P:
        ang = math.atan2(p[0], p[2] - zc) % (2 * math.pi)     # 0 at the front, increasing to +x
        k = int(ang / (2 * math.pi) * bins) % bins
        a = acc[k]; a[0] += p[0]; a[1] += p[1]; a[2] += p[2]; a[3] += 1
    pts = []
    for k, a in enumerate(acc):
        if a[3]:
            pts.append((k, [a[0] / a[3], a[1] / a[3], a[2] / a[3]]))
    # the strand is symmetric: average each bin with its mirror for a clean, symmetric path
    by = dict(pts)
    line = []
    for k in range(bins):
        m = (bins - k) % bins
        if k in by and m in by:
            p, q = by[k], by[m]
            line.append([(p[0] - q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2])
        elif k in by:
            line.append(by[k])
        else:
            line.append(None)
    # close gaps by linear interpolation round the loop
    for k in range(bins):
        if line[k] is None:
            a = next(j for j in range(1, bins) if line[(k - j) % bins] is not None)
            b = next(j for j in range(1, bins) if line[(k + j) % bins] is not None)
            pa, pb = line[(k - a) % bins], line[(k + b) % bins]
            line[k] = add(mul(pa, b / (a + b)), mul(pb, a / (a + b)))
    # chest slope at the front, from the strands that lie on it (middle front -> outer front)
    outer = None
    for cpt in comps:
        Q = [g.vertices[i].position for i in cpt]
        if min(q[1] for q in Q) < 1.50 and max(q[0] for q in Q) - min(q[0] for q in Q) > 0.08:
            outer = min(Q, key=lambda q: q[1])
    slope = norm(sub(outer, front)) if outer else norm([0.0, -1.0, 0.6])
    return dict(line=line, front=front, back=back, chest_down=slope)


if __name__ == '__main__':
    ring = fit_ring()
    out = dict(ring=ring, bracelet=fit_bracelet(ring), necklace=fit_necklace())
    os.makedirs(os.path.join(ROOT, 'build'), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, 'build', 'set_fit.json'), 'w'), indent=1)
    r, b, n = out['ring'], out['bracelet'], out['necklace']
    f = lambda v: '(%s)' % ', '.join('%.4f' % x for x in v)
    print('ring: centre %s axis %s top %s r_outer %.4f r_inner %.4f' % (f(r['centre']), f(r['axis']), f(r['top']), r['r_outer'], r['r_inner']))
    print('bracelet: centre %s axis %s top %s inner %s axial %s' % (f(b['centre']), f(b['axis']), f(b['top']), ' '.join('%.4f' % x for x in b['inner']), f(b['axial_extent'])))
    print('necklace: front %s back %s chest_down %s; line[0] %s line[18] %s line[36] %s' % (f(n['front']), f(n['back']), f(n['chest_down']), f(n['line'][0]), f(n['line'][18]), f(n['line'][36])))
