"""Ray-cast the head mesh along x at the piercing depth to find the earlobe's skin."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from s4s_geom import read_geom

def head_tris(path='extracted/body/yfHead_lod0.geom'):
    g = read_geom(open(path, 'rb').read())
    P = [tuple(v.position) for v in g.vertices]
    return [(P[a], P[b], P[c]) for a, b, c in g.indices]

def hits_x(tris, y, z):
    out = []
    for A, B, C in tris:
        # 2D point-in-triangle in (y,z), then interpolate x
        (ay, az), (by, bz), (cy, cz) = (A[1], A[2]), (B[1], B[2]), (C[1], C[2])
        d = (by - ay) * (cz - az) - (cy - ay) * (bz - az)
        if abs(d) < 1e-14: continue
        u = ((y - ay) * (cz - az) - (cy - ay) * (z - az)) / d
        v = ((by - ay) * (z - az) - (y - ay) * (bz - az)) / d
        if u < 0 or v < 0 or u + v > 1: continue
        x = A[0] + u * (B[0] - A[0]) + v * (C[0] - A[0])
        if x > 0.05: out.append(round(x, 4))
    return sorted(out)

if __name__ == '__main__':
    T = head_tris()
    z = float(sys.argv[1]) if len(sys.argv) > 1 else -0.002
    for i in range(0, 22):
        y = 1.692 + i * 0.001
        print('y %.3f  skin x: %s' % (y, hits_x(T, y, z)))
