"""Solitaire set pieces (necklace, bracelet, ring) as game meshes: placed where EA's Delicate
pieces sit on the body (build/set_fit.json from tools/set_fit.py), four levels of detail, UVs
on each piece's own EA texture. Sims space, metres, y up, +x = Sim's left, +z = front.

Chains are drawn EA's way: a thin tube painted with the chain picture from EA's texture,
repeated along its length (modelled links would be ~8,000 vertices and shimmer in game)."""
import os, sys, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import earring_mesh as E
from earring_mesh import Mesh, add, sub, mul, norm, cross, dot, length, tube, torus, gem, circle_path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX_W, TEX_H = 1024, 2048
ASPECT = E.STONE_ASPECT

# Where things are painted in each piece's texture (pixels of the 1024 x 2048 atlas).
#   metal: tube shading strip; across = centre +- half (dark, bright middle, dark), along = a..b
#          axis 'v' means the shading runs down the v direction (across = v)
#   gem:   centre and radius of the painted stone
#   chain: painted chain; across = a..b, along = one repeat of `periods` links
TEXTURE = {
    'ring': dict(metal=dict(across_axis='v', across=(19.0, 8.0), along=(710.0, 712.0)),
                 gem=(747.5, 22.0, 18.0)),
    'bracelet': dict(metal=dict(across_axis='v', across=(115.0, 6.0), along=(552.0, 588.0)),
                     gem=(672.0, 96.0, 28.0),
                     chain=dict(along_axis='u', across=(71.0, 92.0), along=(520.0, 612.0), periods=4)),
    'necklace': dict(metal=dict(across_axis='u', across=(810.0, 7.0), along=(150.0, 185.0)),
                     gem=(928.0, 161.0, 28.0),
                     chain=dict(along_axis='v', across=(778.0, 793.0), along=(134.0, 246.0), periods=8)),
}

LODS = [
    dict(tube_sides=6, prong_sides=5, torus_segs=10, torus_sides=5, girdle=12, table=6, chain_sides=4, chain_step=0.0025, band_segs=36, prongs=True, accents=True),
    dict(tube_sides=5, prong_sides=4, torus_segs=8, torus_sides=4, girdle=12, table=6, chain_sides=4, chain_step=0.0040, band_segs=28, prongs=True, accents=True),
    dict(tube_sides=4, prong_sides=3, torus_segs=6, torus_sides=3, girdle=8, table=4, chain_sides=3, chain_step=0.0065, band_segs=18, prongs=True, accents=True),
    dict(tube_sides=3, prong_sides=3, torus_segs=6, torus_sides=3, girdle=6, table=3, chain_sides=3, chain_step=0.0110, band_segs=12, prongs=False, accents=False),
]


def load_fit():
    return json.load(open(os.path.join(ROOT, 'build', 'set_fit.json')))


# ------------------------------------------------------------------ UVs
def px(u, v):
    return (u / TEX_W, v / TEX_H)


def remap(m, piece):
    """earring_mesh writes the earring texture's UVs (metal strip / gem picture);
    move them onto this piece's texture."""
    T = TEXTURE[piece]
    out = []
    for (u, v) in m.uv:
        u_px, v_px = u * E.TEX_W, v * E.TEX_H
        if u_px >= 958.0:          # gem: unit-disc coordinates
            gx, gy = (u_px - 992.0) / 29.0, (v_px - 32.0) / 29.0
            cx, cy, r = T['gem']
            out.append(px(cx + r * gx, cy + r * gy))
        else:                      # metal: t along, c = cos(angle round the tube)
            t = min(1.0, max(0.0, (u_px - 899.5) / 56.0))
            c = max(-1.0, min(1.0, (v_px - 10.5) / 8.0))
            M = T['metal']
            mid, half = M['across']
            a, b = M['along']
            across, along = mid + half * c, a + (b - a) * t
            out.append(px(across, along) if M['across_axis'] == 'u' else px(along, across))
    m.uv = out
    return m


def smooth_closed(pts, n_out):
    """Closed Catmull-Rom through pts, resampled to n_out points evenly by arc length."""
    def cr(p0, p1, p2, p3, t):
        t2, t3 = t * t, t * t * t
        return tuple(0.5 * (2 * p1[i] + (-p0[i] + p2[i]) * t + (2 * p0[i] - 5 * p1[i] + 4 * p2[i] - p3[i]) * t2 + (-p0[i] + 3 * p1[i] - 3 * p2[i] + p3[i]) * t3) for i in range(3))
    n = len(pts)
    dense = []
    for i in range(n):
        for k in range(16):
            dense.append(cr(pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n], k / 16.0))
    cum = [0.0]
    for i in range(1, len(dense) + 1):
        cum.append(cum[-1] + length(sub(dense[i % len(dense)], dense[i - 1])))
    L = cum[-1]
    out, j = [], 0
    for k in range(n_out):
        s = L * k / n_out
        while cum[j + 1] < s:
            j += 1
        f = (s - cum[j]) / max(1e-12, cum[j + 1] - cum[j])
        a, b = dense[j], dense[(j + 1) % len(dense)]
        out.append(add(a, mul(sub(b, a), f)))
    return out, L


def chain_strip(path, radius, sides, piece, closed, up_fn):
    """Thin tube along path with EA's painted chain repeated along it. Every face shows the
    whole width of the chain picture; a ring of vertices is doubled where one repeat ends."""
    C = TEXTURE[piece]['chain']
    a0, a1 = C['across']
    b0, b1 = C['along']
    m = Mesh()
    pts = list(path) + ([path[0]] if closed else [])
    n = len(pts)
    tans = []
    for i in range(n):
        if closed:
            p, q = pts[i - 1] if i > 0 else pts[-2], pts[i + 1] if i < n - 1 else pts[1]
        else:
            p, q = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        tans.append(norm(sub(q, p)))
    cum = [0.0]
    for i in range(1, n):
        cum.append(cum[-1] + length(sub(pts[i], pts[i - 1])))
    face_w = 2 * radius * math.sin(math.pi / sides)
    period_px = (b1 - b0) / C['periods']
    repeat_len = face_w * period_px / (a1 - a0) * C['periods']     # world length of one picture repeat

    def ring_at(p, T, s_along):
        up = up_fn(p)
        N = norm(sub(up, mul(T, dot(up, T))))
        B = cross(T, N)
        f = s_along / repeat_len
        along = b0 + (b1 - b0) * (f - math.floor(f) if f - math.floor(f) > 1e-9 or f < 0.5 else 1.0)
        ids = []
        for k in range(sides):
            th = 2 * math.pi * (k + 0.5) / sides
            d = add(mul(N, math.cos(th)), mul(B, math.sin(th)))
            across = a0 if k % 2 == 0 else a1
            if sides % 2 == 1 and k == sides - 1:
                across = (a0 + a1) / 2
            uv = px(along, across) if C['along_axis'] == 'u' else px(across, along)
            ids.append(m.vert(add(p, mul(d, radius)), d, uv))
        return ids

    rings = []
    for i in range(n):
        if i > 0:
            # repeat boundaries between this point and the previous one: close the old repeat
            # at its end and start the next one with fresh vertices
            k0, k1 = math.floor(cum[i - 1] / repeat_len), math.floor(cum[i] / repeat_len)
            for k in range(k0 + 1, k1 + 1):
                s = k * repeat_len
                f = (s - cum[i - 1]) / (cum[i] - cum[i - 1])
                p = add(pts[i - 1], mul(sub(pts[i], pts[i - 1]), f))
                T = norm(add(mul(tans[i - 1], 1 - f), mul(tans[i], f)))
                end = ring_at(p, T, s - 1e-7)
                # force the closing ring to the very end of the picture
                for v in end:
                    u, vv = m.uv[v]
                    m.uv[v] = (b1 / TEX_W, vv) if C['along_axis'] == 'u' else (u, b1 / TEX_H)
                rings.append(end)
                rings.append(None)                  # break: no faces across the seam
                rings.append(ring_at(p, T, s + 1e-7))
        rings.append(ring_at(pts[i], tans[i], cum[i]))
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        if a is None or b is None:
            continue
        for k in range(sides):
            k2 = (k + 1) % sides
            m.tris.append((a[k], b[k], b[k2]))
            m.tris.append((a[k], b[k2], a[k2]))
    E._fix_winding(m)
    return m


# ------------------------------------------------------------------ shared parts
def oval_setting(C, A, up, R, L, aspect=ASPECT, prong_r=0.00070):
    m = Mesh()
    A = norm(A)
    U = norm(sub(up, mul(A, dot(up, A))))
    W = cross(A, U)
    m.extend(gem(C, A, U, R, L['girdle'], L['table'], aspect=aspect))
    if L['prongs']:
        D = 2 * R
        for k in range(4):
            phi = math.pi / 4 + k * math.pi / 2
            e = add(mul(U, aspect * math.cos(phi)), mul(W, math.sin(phi)))
            prof = [(-0.30 * D, 0.60 * R), (-0.14 * D, 0.90 * R), (0.0, 1.05 * R), (0.09 * D, 1.03 * R), (0.15 * D, 0.90 * R)]
            pts = [add(C, add(mul(A, a), mul(e, r))) for a, r in prof]
            m.extend(tube(pts, prong_r, L['prong_sides'], up_hint=A))
    return m


def frame_map(origin, ex, ey, ez):
    """Local (x, y, z) -> world origin + x*ex + y*ey + z*ez, and the same for directions."""
    def P(p): return add(origin, add(mul(ex, p[0]), add(mul(ey, p[1]), mul(ez, p[2]))))
    def D(d): return add(mul(ex, d[0]), add(mul(ey, d[1]), mul(ez, d[2])))
    return P, D


def transform(m, P, D):
    m.pos = [P(p) for p in m.pos]
    m.nrm = [norm(D(n)) for n in m.nrm]
    return m


# ------------------------------------------------------------------ ring
RING_CLEARANCE = 0.0025
def ring(lod, fit=None):
    fit = fit or load_fit()
    F = fit['ring']
    L = LODS[lod]
    m = Mesh()
    # local frame: band round the z axis (= along the finger), stone on +y (= back of the hand)
    t_rad, t_rad2 = 0.0008, 0.0013          # band: thickness (radial) and half-width (along the finger)
    r_in = F['r_inner'] + RING_CLEARANCE       # EA's band hole, opened up to clear Sims' boxy fingers
    Rb = r_in + t_rad
    band = circle_path((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), Rb, L['band_segs'], (0.0, 1.0, 0.0))
    m.extend(tube(band, t_rad, L['tube_sides'], closed=True, radius2=t_rad2, up_hint=(0.0, 0.0, 1.0)))
    top = Rb + t_rad
    R = 0.0042
    m.extend(oval_setting((0.0, top + 0.0024, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), R, L))
    if L['prongs']:
        basket = [(0.62 * R * math.sin(2 * math.pi * k / 12), top + 0.0003, 0.62 * ASPECT * R * math.cos(2 * math.pi * k / 12)) for k in range(12)]
        m.extend(tube(basket, 0.00055, L['prong_sides'], closed=True, up_hint=(0.0, 1.0, 0.0)))
    remap(m, 'ring')
    P, D = frame_map(F['centre'], F['side'], F['top'], F['axis'])
    return transform(m, P, D)


# ------------------------------------------------------------------ bracelet
CHAIN_R_BRACELET = 0.00090


def bracelet(lod, fit=None):
    fit = fit or load_fit()
    F = fit['bracelet']
    el = F['ellipse']
    L = LODS[lod]
    rz, rx = el['a'], el['b']                    # local z = towards the back of the wrist, x = side
    cz, cx = el['dt'], el['ds']
    gap = 0.050                                   # share of the loop taken by the centre setting

    def path(t):
        a = 2 * math.pi * t + math.pi / 2         # t = 0 on top of the wrist (+z)
        return (cx + rx * math.cos(a), 0.0, cz + rz * math.sin(a))

    def outward(p):
        return norm((p[0] - cx, 0.0, p[2] - cz))
    m = Mesh()
    # chain from one side of the setting round the wrist to the other
    loop_len = sum(length(sub(path((k + 1) / 400.0), path(k / 400.0))) for k in range(400))
    n = max(8, int(loop_len * (1 - 2 * gap) / L['chain_step']))
    pts = [path(gap + (1 - 2 * gap) * k / n) for k in range(n + 1)]
    chain = chain_strip(pts, CHAIN_R_BRACELET, L['chain_sides'], 'bracelet', False, outward)
    # centre stone on top of the wrist, long axis round the wrist, facing out
    R = 0.0040
    top_p = path(0.0)
    m.extend(oval_setting(add(top_p, (0.0, 0.0, 0.0024)), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), R, L))
    end_l, end_r = path(gap), path(1 - gap)
    for p in (end_l, end_r):                     # rings joining the setting to the chain
        m.extend(torus(add(p, (0.0, 0.0, 0.0006)), (0.0, 1.0, 0.0), 0.0010, 0.00030, L['torus_segs'], L['torus_sides']))
    if L['accents']:
        for t in (0.15, 0.85):
            p = path(t)
            out = outward(p)
            tang = norm(cross((0.0, 1.0, 0.0), out))
            m.extend(oval_setting(add(p, mul(out, 0.0019)), out, tang, 0.0022, L, prong_r=0.00045))
    # clasp ring under the wrist
    m.extend(torus(path(0.5), (1.0, 0.0, 0.0), 0.0015, 0.00035, L['torus_segs'], L['torus_sides'], start_dir=(0.0, 0.0, 1.0)))
    remap(m, 'bracelet')
    m.extend(chain)
    P, D = frame_map(F['centre'], F['side'], F['axis'], F['top'])
    return transform(m, P, D)


# ------------------------------------------------------------------ necklace
CHAIN_R_NECKLACE = 0.00078


def necklace(lod, fit=None, split=True):
    """Returns (neck part, chest part). EA splits its necklaces between the neck region (worn
    under collars) and the chest region; the back of the chain goes with the neck, the front
    and the pendant with the chest."""
    fit = fit or load_fit()
    F = fit['necklace']
    L = LODS[lod]
    line = [tuple(p) for p in F['line']]
    # follow EA's middle strand, lifted off the skin by the difference in chain thickness
    zc = (F['front'][2] + F['back'][2]) / 2

    def outward(p):
        d = (p[0], 0.0, p[2] - zc)
        return norm(add(norm(d), (0.0, 0.35, 0.0)))
    pts_raw, Ltot = smooth_closed(line, 400)
    pts_raw = [add(p, mul(outward(p), 0.0002)) for p in pts_raw]
    n = max(12, int(Ltot / L['chain_step']))
    loop, _ = smooth_closed(pts_raw[::4], n)
    # start the loop at the back so the front (pendant) is in one piece
    back_i = max(range(len(loop)), key=lambda i: loop[i][1] - 0.2 * loop[i][2])
    loop = loop[back_i:] + loop[:back_i]
    front = F['front']
    # neck part: the back third of the chain (round the back of the neck)
    def is_back(p): return p[2] < zc - 0.012
    neck_pts, chest_pts = [], []
    # split into contiguous runs: [back ... | side ... front ... side | ... back]
    labels = [is_back(p) for p in loop]
    first_front = labels.index(False)
    last_front = len(labels) - 1 - labels[::-1].index(False)
    chest_run = loop[max(0, first_front - 1):last_front + 2]
    back_run = loop[last_front:] + loop[:first_front + 1]
    neck = chain_strip(back_run, CHAIN_R_NECKLACE, L['chain_sides'], 'necklace', False, outward)
    chest = chain_strip(chest_run, CHAIN_R_NECKLACE, L['chain_sides'], 'necklace', False, outward)
    # pendant: hangs from the front of the chain down the chest, tilted off it so the back of
    # the stone clears the skin
    low = min(chest_run, key=lambda p: p[1])
    down = norm(F['chest_down'])
    out0 = norm(cross((1.0, 0.0, 0.0), down))
    if out0[2] < 0:
        out0 = mul(out0, -1)
    hang = norm(add(down, mul(out0, 0.36)))
    face = norm(cross((1.0, 0.0, 0.0), hang))
    if face[2] < 0:
        face = mul(face, -1)
    side = (1.0, 0.0, 0.0)
    pend = Mesh()
    pend.extend(torus(add(low, mul(hang, 0.0014)), side, 0.0015, 0.00040, L['torus_segs'], L['torus_sides'], start_dir=hang))
    pend.extend(torus(add(low, mul(hang, 0.0049)), face, 0.0016, 0.00048, L['torus_segs'], L['torus_sides'], start_dir=hang))
    R = 0.0068
    pend.extend(oval_setting(add(low, mul(hang, 0.0066 + ASPECT * R)), face, hang, R, L))
    remap(pend, 'necklace')
    chest.extend(pend)
    if not split:
        neck.extend(chest)
        return neck
    return neck, chest


def piece_meshes(piece, lod, fit=None):
    """{'main': mesh} for ring/bracelet, {'neck': mesh, 'chest': mesh} for the necklace."""
    if piece == 'necklace':
        n, c = necklace(lod, fit)
        return {'neck': n, 'chest': c}
    return {'main': {'ring': ring, 'bracelet': bracelet}[piece](lod, fit)}


if __name__ == '__main__':
    fit = load_fit()
    for piece in ('ring', 'bracelet', 'necklace'):
        for lod in range(4):
            parts = piece_meshes(piece, lod, fit)
            print(piece, 'LOD%d' % lod, ', '.join('%s %d verts %d tris' % (k, len(m.pos), len(m.tris)) for k, m in parts.items()))
