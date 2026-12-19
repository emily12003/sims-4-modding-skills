"""Procedural Solitaire Drop earring (lever-back + 4-prong round brilliant).

Pure Python. Coordinates are Sims 4 space: x = Sim's left (+) / right (-), y up, z forward.
Units are metres. The model is built for the left ear (+x) and mirrored for the right.

UVs point into EA's Crystal Creations "Delicate" earring texture (1024 x 2048), so
the game's own per-crystal textures colour the stone and the metal tint applies:
  metal tube strip  : pixels u 899..956, v 5..16   (wire with a highlight stripe)
  crystal facets    : centred on pixel (981, 31), radius 14
"""
import math

TEX_W, TEX_H = 1024, 2048

# ---------------------------------------------------------------- vector helpers
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def length(a): return math.sqrt(dot(a, a))
def norm(a):
    l = length(a)
    return (a[0] / l, a[1] / l, a[2] / l) if l > 1e-12 else (0.0, 0.0, 0.0)


class Mesh:
    """Unindexed-friendly mesh: each vertex carries position, normal, uv."""
    def __init__(self):
        self.pos, self.nrm, self.uv, self.tris = [], [], [], []

    def vert(self, p, n, uv):
        self.pos.append(p); self.nrm.append(n); self.uv.append(uv)
        return len(self.pos) - 1

    def extend(self, other):
        base = len(self.pos)
        self.pos += other.pos; self.nrm += other.nrm; self.uv += other.uv
        self.tris += [(a + base, b + base, c + base) for a, b, c in other.tris]


def px_uv(u_px, v_px):
    return (u_px / TEX_W, v_px / TEX_H)


# metal UV: along-length fraction t in [0,1], angle theta around the tube
def metal_uv(t, theta):
    return px_uv(899.5 + 56.0 * t, 10.5 + 8.0 * math.cos(theta))


# ---------------------------------------------------------------- primitives
def tube(path, radius, sides, closed=False, radius2=None, up_hint=(0.0, 0.0, 1.0)):
    """Sweep a circle (or ellipse: radius along frame N, radius2 along B) along path."""
    m = Mesh()
    pts = list(path)
    if closed:
        pts = pts + [pts[0]]
    n = len(pts)
    # tangents
    tans = []
    for i in range(n):
        if closed:
            a = pts[i - 1] if i > 0 else pts[-2]
            b = pts[i + 1] if i < n - 1 else pts[1]
        else:
            a = pts[max(i - 1, 0)]; b = pts[min(i + 1, n - 1)]
        tans.append(norm(sub(b, a)))
    # parallel-transport frames
    t0 = tans[0]
    N = norm(cross(t0, up_hint))
    if length(N) < 1e-6:
        N = norm(cross(t0, (1.0, 0.0, 0.0)))
    frames = []
    for i in range(n):
        T = tans[i]
        N = norm(sub(N, mul(T, dot(N, T))))
        B = cross(T, N)
        frames.append((N, B))
    # cumulative length for u
    cum = [0.0]
    for i in range(1, n):
        cum.append(cum[-1] + length(sub(pts[i], pts[i - 1])))
    L = cum[-1] or 1.0
    r2 = radius if radius2 is None else radius2
    rings = []
    for i in range(n):
        N, B = frames[i]
        ring = []
        for s in range(sides):
            th = 2 * math.pi * s / sides
            off = add(mul(N, radius * math.cos(th)), mul(B, r2 * math.sin(th)))
            # ellipse normal
            nn = norm(add(mul(N, math.cos(th) / radius), mul(B, math.sin(th) / r2)))
            ring.append(m.vert(add(pts[i], off), nn, metal_uv(cum[i] / L, th)))
        rings.append(ring)
    for i in range(n - 1):
        a, b = rings[i], rings[i + 1]
        for s in range(sides):
            s2 = (s + 1) % sides
            m.tris.append((a[s], b[s], b[s2]))
            m.tris.append((a[s], b[s2], a[s2]))
    _fix_winding(m, outward_from_normals=True)
    if not closed:
        # flat end caps with their own vertices (normal along the tube axis)
        for ring, end, direction in ((rings[0], pts[0], mul(tans[0], -1)), (rings[-1], pts[-1], tans[-1])):
            c = m.vert(end, direction, metal_uv(0.5, 0.0))
            cap = [m.vert(m.pos[v], direction, m.uv[v]) for v in ring]
            for s in range(sides):
                a, b = cap[s], cap[(s + 1) % sides]
                fn = cross(sub(m.pos[b], m.pos[a]), sub(m.pos[c], m.pos[a]))
                m.tris.append((a, b, c) if dot(fn, direction) >= 0 else (b, a, c))
    return m


def circle_path(center, axis, R, segs, start_dir):
    axis = norm(axis)
    e1 = norm(sub(start_dir, mul(axis, dot(start_dir, axis))))
    e2 = cross(axis, e1)
    return [add(center, add(mul(e1, R * math.cos(2 * math.pi * k / segs)), mul(e2, R * math.sin(2 * math.pi * k / segs))))
            for k in range(segs)]


def torus(center, axis, R, r, segs, sides, start_dir=(0.0, 1.0, 0.0)):
    return tube(circle_path(center, axis, R, segs, start_dir), r, sides, closed=True, up_hint=axis)


def _fix_winding(m, outward_from_normals=True):
    """Make each triangle's winding agree with its vertex normals (counter-clockwise front faces)."""
    fixed = []
    for a, b, c in m.tris:
        fn = cross(sub(m.pos[b], m.pos[a]), sub(m.pos[c], m.pos[a]))
        vn = add(add(m.nrm[a], m.nrm[b]), m.nrm[c])
        fixed.append((a, b, c) if dot(fn, vn) >= 0 else (a, c, b))
    m.tris = fixed


def gem(center, axis, up, R, girdle_n=16, table_n=8, aspect=1.0):
    """Round brilliant: table, crown, pavilion to a culet. Flat-shaded facets."""
    m = Mesh()
    A = norm(axis)
    E2 = norm(sub(up, mul(A, dot(up, A))))
    E3 = cross(A, E2)
    D = 2 * R
    crown_h, pav_d, table_r = 0.16 * D, 0.43 * D, 0.56 * R

    def ring(r, h, n, phase=0.0):
        return [add(center, add(mul(A, h), add(mul(E2, aspect * r * math.cos(phase + 2 * math.pi * k / n)),
                                                 mul(E3, r * math.sin(phase + 2 * math.pi * k / n)))))
                for k in range(n)]
    G = ring(R, 0.0, girdle_n)
    T = ring(table_r, crown_h, table_n)
    culet = add(center, mul(A, -pav_d))
    tip = add(center, mul(A, crown_h))

    def gem_uv(p):
        d = sub(p, center)
        return px_uv(992.0 + 29.0 * dot(d, E3) / R, 32.0 + 29.0 * dot(d, E2) / (aspect * R))

    def facet(a, b, c):
        n = norm(cross(sub(b, a), sub(c, a)))
        mid = mul(add(add(a, b), c), 1 / 3)
        if dot(n, sub(mid, add(center, mul(A, (crown_h - pav_d) / 2)))) < 0:
            b, c = c, b; n = mul(n, -1)
        i = m.vert(a, n, gem_uv(a)); j = m.vert(b, n, gem_uv(b)); k = m.vert(c, n, gem_uv(c))
        m.tris.append((i, j, k))

    # table (fan)
    for k in range(1, table_n - 1):
        facet(T[0], T[k], T[k + 1])
    # crown: girdle_n must be 2 * table_n
    step = girdle_n // table_n
    for i in range(table_n):
        t0, t1 = T[i], T[(i + 1) % table_n]
        gs = [G[(i * step + s) % girdle_n] for s in range(step + 1)]
        for s in range(step):
            facet(t0, gs[s], gs[s + 1])
        facet(t0, gs[step], t1)
    # pavilion
    for k in range(girdle_n):
        facet(G[k], G[(k + 1) % girdle_n], culet)
    return m


# ---------------------------------------------------------------- the earring
LOD_PARAMS = [
    dict(wire_sides=6, plate_sides=6, seg_scale=0.8, ring_segs=10, ring_sides=6, prongs=True, gallery=False, bail=True, girdle=12, table=6),
    dict(wire_sides=5, plate_sides=6, seg_scale=0.6, ring_segs=8, ring_sides=5, prongs=True, gallery=False, bail=True, girdle=12, table=6),
    dict(wire_sides=4, plate_sides=4, seg_scale=0.4, ring_segs=8, ring_sides=4, prongs=True, gallery=False, bail=True, girdle=8, table=4),
    dict(wire_sides=3, plate_sides=3, seg_scale=0.25, ring_segs=6, ring_sides=3, prongs=False, gallery=False, bail=False, girdle=6, table=3),
]

# Placement measured from EA's young-adult head mesh and the Delicate earrings.
ZC = -0.0020            # depth of the earring plane (piercing)
X_BACK, X_FRONT = 0.0712, 0.0822
# The ear is solid above y 1.699; its outer skin is at x ~0.0793 (z = ZC). The wire goes straight
# through it like a real piercing (perpendicular to the skin) instead of grazing it on a wide arc.
Y_TOP = 1.7030          # height of the wire where it passes through the lobe (EA's Delicate: 1.703)
BEND_R = 0.0015         # radius of the two tight bends either side of the piercing
Y_RING = 1.6915         # jump ring centre (unchanged from the first version)
WIRE_R = 0.00075        # chunky, like EA's jewellery wire
STONE_D = 0.0110        # oval stone width; oversized on purpose, EA jewellery is drawn bigger than life
STONE_ASPECT = 1.32     # oval: height / width, like the reference photo
HOOP_XC, HOOP_AX, HOOP_AY = 0.0768, 0.0054, 0.0070   # huggie hoop: centre x, half width (x), half height (y)
FACE_ANGLE = 45.0       # degrees the dangling part (ring, bail, stone) is turned from facing sideways
                        # (+x) towards the front (+z), so the stone reads from the front and the side


def build_left(lod=0, stone_d=STONE_D, face_angle=FACE_ANGLE):
    P = LOD_PARAMS[lod]
    out = Mesh()
    # jump ring + bail + stone stack (top to bottom)
    ring_R, ring_r = 0.0019, 0.00062
    y_ring = Y_RING
    bail_R, bail_r = 0.0014, 0.00055
    y_bail = y_ring - ring_R - 0.0001
    R = stone_d / 2
    y_stone = y_bail - bail_R - R - 0.00005
    # --- huggie hoop: an oval in the x-y plane through the piercing at Y_TOP; it wraps under the lobe.
    #     Front side at X_FRONT, back side just behind the lobe, as the old lever-back's legs were.
    yc = Y_TOP - HOOP_AY
    n = max(8, int(round(24 * P['seg_scale'])))
    hoop = [(HOOP_XC + HOOP_AX * math.sin(2 * math.pi * k / n), yc + HOOP_AY * math.cos(2 * math.pi * k / n), ZC) for k in range(n)]
    out.extend(tube(hoop, WIRE_R * 1.25, P['wire_sides'], closed=True, radius2=WIRE_R * 0.9))
    # hinge knuckle at the bottom of the hoop
    y_bottom = yc - HOOP_AY
    out.extend(tube([(HOOP_XC - 0.0011, y_bottom, ZC), (HOOP_XC + 0.0011, y_bottom, ZC)], WIRE_R * 1.55, P['plate_sides']))
    y_ring = y_bottom - ring_R + ring_r + 0.0002
    y_bail = y_ring - ring_R - 0.0001
    y_stone = y_bail - bail_R - R * STONE_ASPECT - 0.00005
    n_pendant = len(out.pos)   # everything from here on hangs from the hook and is turned to the front
    # --- jump ring (faces sideways, so it reads as a circle from the side)
    out.extend(torus((HOOP_XC, y_ring, ZC), (1.0, 0.0, 0.0), ring_R, ring_r, P['ring_segs'], P['ring_sides']))
    # --- bail (perpendicular to the jump ring)
    if P['bail']:
        out.extend(torus((HOOP_XC, y_bail, ZC), (0.0, 0.0, 1.0), bail_R, bail_r, max(6, P['ring_segs'] - 2), max(3, P['ring_sides'] - 1)))
    # --- stone, table facing outwards (+x)
    C = (HOOP_XC, y_stone, ZC)
    A = (1.0, 0.0, 0.0)
    out.extend(gem(C, A, (0.0, 1.0, 0.0), R, P['girdle'], P['table'], aspect=STONE_ASPECT))
    # --- 4 prongs + gallery ring
    if P['prongs']:
        D = 2 * R
        for k in range(4):
            phi = math.pi / 4 + k * math.pi / 2
            e = (0.0, STONE_ASPECT * math.cos(phi), math.sin(phi))
            prof = [(-0.30 * D, 0.60 * R), (-0.14 * D, 0.90 * R), (0.0, 1.05 * R), (0.09 * D, 1.03 * R), (0.15 * D, 0.90 * R)]
            if P['seg_scale'] < 0.5:
                prof = [prof[0], prof[2], prof[4]]
            pts = [add(C, add(mul(A, a), mul(e, r))) for a, r in prof]
            out.extend(tube(pts, 0.00070, max(3, P['wire_sides'] - 1), up_hint=A))
        if P['gallery']:
            out.extend(torus(add(C, mul(A, -0.22 * D)), A, 0.72 * R, 0.00028, P['girdle'], 4, start_dir=(0.0, 1.0, 0.0)))
    # --- turn the pendant about the vertical axis through the hook's front leg; the top of the
    #     jump ring sits on that axis, so it stays hanging from the wire
    a = math.radians(face_angle)
    ca, sa = math.cos(a), math.sin(a)
    def turn(v, cx, cz):
        dx, dz = v[0] - cx, v[2] - cz
        return (cx + dx * ca - dz * sa, v[1], cz + dx * sa + dz * ca)
    for i in range(n_pendant, len(out.pos)):
        out.pos[i] = turn(out.pos[i], HOOP_XC, ZC)
        out.nrm[i] = turn(out.nrm[i], 0.0, 0.0)
    return out


def mirror_x(m):
    r = Mesh()
    r.pos = [(-p[0], p[1], p[2]) for p in m.pos]
    r.nrm = [(-n[0], n[1], n[2]) for n in m.nrm]
    r.uv = list(m.uv)
    r.tris = [(a, c, b) for a, b, c in m.tris]
    return r


def tangents(m):
    """Per-vertex tangent from UV0 (u direction), orthogonalised to the normal."""
    acc = [(0.0, 0.0, 0.0)] * len(m.pos)
    for a, b, c in m.tris:
        p0, p1, p2 = m.pos[a], m.pos[b], m.pos[c]
        u0, u1, u2 = m.uv[a], m.uv[b], m.uv[c]
        e1, e2 = sub(p1, p0), sub(p2, p0)
        du1, dv1 = u1[0] - u0[0], u1[1] - u0[1]
        du2, dv2 = u2[0] - u0[0], u2[1] - u0[1]
        det = du1 * dv2 - du2 * dv1
        if abs(det) < 1e-14:
            continue
        f = 1.0 / det
        t = mul(sub(mul(e1, dv2), mul(e2, dv1)), f)
        for i in (a, b, c):
            acc[i] = add(acc[i], t)
    out = []
    for i, t in enumerate(acc):
        n = m.nrm[i]
        t = sub(t, mul(n, dot(n, t)))
        if length(t) < 1e-12:
            t = cross(n, (0.0, 1.0, 0.0)) if abs(n[1]) < 0.9 else cross(n, (1.0, 0.0, 0.0))
        out.append(norm(t))
    return out


def build_pair(lod=0):
    left = build_left(lod)
    right = mirror_x(left)
    return left, right
