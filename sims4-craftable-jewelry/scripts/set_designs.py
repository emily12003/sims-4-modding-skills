"""Solitaire set design studies: ring, bracelet and necklace in the earring's style
(chunky metal, oval stone in four prongs, EA's painted gem). Sims space, metres, y up, +z front.
These are previews only; they are not yet game parts."""
import math
import earring_mesh as E
from earring_mesh import Mesh, add, sub, mul, norm, cross, dot, tube, torus, gem, circle_path

PRONG_R = 0.00070
ASPECT = E.STONE_ASPECT


def oval_setting(C, A, up, R, aspect=ASPECT, girdle=12, table=6, prong_r=PRONG_R):
    """Oval stone with its table facing A, long axis along `up`, held by four prongs."""
    m = Mesh()
    A = norm(A)
    U = norm(sub(up, mul(A, dot(up, A))))
    W = cross(A, U)
    m.extend(gem(C, A, U, R, girdle, table, aspect=aspect))
    D = 2 * R
    for k in range(4):
        phi = math.pi / 4 + k * math.pi / 2
        e = add(mul(U, aspect * math.cos(phi)), mul(W, math.sin(phi)))
        prof = [(-0.30 * D, 0.60 * R), (-0.14 * D, 0.90 * R), (0.0, 1.05 * R), (0.09 * D, 1.03 * R), (0.15 * D, 0.90 * R)]
        pts = [add(C, add(mul(A, a), mul(e, r))) for a, r in prof]
        m.extend(tube(pts, prong_r, 5, up_hint=A))
    return m


def chain(path_fn, n_links, link_L, link_W, link_r, skip=None):
    """Fine cable chain: oval links centred on a closed path, each long along the path and
    turned 90 degrees from its neighbours, so they read as interlocked."""
    m = Mesh()
    pts = [path_fn(k / n_links) for k in range(n_links)]
    for k in range(n_links):
        if skip and skip(k / n_links):
            continue
        p = pts[k]
        T = norm(sub(pts[(k + 1) % n_links], pts[k - 1]))
        side = norm(cross(T, (0.0, 1.0, 0.0))) if abs(T[1]) < 0.9 else (1.0, 0.0, 0.0)
        up = cross(side, T)
        Wd = side if k % 2 else up              # the link's short axis
        loop = [add(p, add(mul(T, 0.5 * link_L * math.cos(2 * math.pi * j / 10)),
                            mul(Wd, 0.5 * link_W * math.sin(2 * math.pi * j / 10)))) for j in range(10)]
        m.extend(tube(loop, link_r, 4, closed=True, up_hint=cross(T, Wd)))
    return m


def ring():
    m = Mesh()
    Rb = 0.0095                                     # band centre radius (inner ~17 mm across)
    band = circle_path((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), Rb, 36, (0.0, 1.0, 0.0))
    m.extend(tube(band, 0.0009, 6, closed=True, radius2=0.0015, up_hint=(0.0, 0.0, 1.0)))
    top = Rb + 0.0009
    R = 0.0045
    C = (0.0, top + 0.0023, 0.0)
    m.extend(oval_setting(C, (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), R))
    # basket under the stone, sitting on the band
    basket = [(0.62 * R * math.sin(2 * math.pi * k / 12), top + 0.0003, 0.62 * ASPECT * R * math.cos(2 * math.pi * k / 12)) for k in range(12)]
    m.extend(tube(basket, 0.00055, 5, closed=True, up_hint=(0.0, 1.0, 0.0)))
    return m


def bracelet():
    m = Mesh()
    rx, rz = 0.032, 0.027
    gap = 0.030                                     # fraction of the loop taken by the centre stone

    def path(t):
        a = 2 * math.pi * t + math.pi / 2           # t = 0 at the front (+z)
        return (rx * math.cos(a), 0.0, rz * math.sin(a))
    m.extend(chain(path, 96, 0.0026, 0.0015, 0.00024, skip=lambda t: t < gap or t > 1 - gap))
    # centre stone, facing out, long axis along the bracelet
    R = 0.0042
    m.extend(oval_setting((0.0, 0.0, rz + 0.0022), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), R))
    for sx in (-1.0, 1.0):                          # rings joining the setting to the chain
        m.extend(torus((sx * (ASPECT * R + 0.0009), 0.0, rz + 0.0004), (0.0, 1.0, 0.0), 0.0009, 0.00028, 8, 4))
    # two small accent stones
    for t in (0.13, 0.87):
        p = path(t)
        out = norm((p[0] / rx, 0.0, p[2] / rz))
        tang = norm(cross((0.0, 1.0, 0.0), out))
        m.extend(oval_setting(add(p, mul(out, 0.0018)), out, tang, 0.0024, prong_r=0.00045))
    # clasp ring at the back
    m.extend(torus((0.0, 0.0, -rz), (1.0, 0.0, 0.0), 0.0016, 0.00035, 10, 5))
    return m


def necklace():
    m = Mesh()

    def path(t):
        a = 2 * math.pi * t + math.pi / 2           # t = 0 at the front
        s = (1.0 + math.sin(a)) / 2                 # 1 at the front, 0 at the back
        return (0.060 * math.cos(a), -0.055 * s * s, 0.050 * math.sin(a))
    m.extend(chain(path, 190, 0.0024, 0.0014, 0.00020, skip=lambda t: t < 0.004 or t > 0.996))
    low = path(0.0)
    # pendant: bail, jump ring and the oval stone, facing the front
    m.extend(torus(add(low, (0.0, -0.0014, 0.0)), (1.0, 0.0, 0.0), 0.0016, 0.0004, 10, 5))
    m.extend(torus(add(low, (0.0, -0.0050, 0.0)), (0.0, 0.0, 1.0), 0.0017, 0.0005, 10, 5))
    R = 0.0068
    m.extend(oval_setting(add(low, (0.0, -0.0067 - ASPECT * R, 0.0)), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), R))
    return m


def earring():
    return E.build_left(0, face_angle=90.0)


PIECES = {'earring': earring, 'ring': ring, 'bracelet': bracelet, 'necklace': necklace}
