"""Find the camera EA used for a picker thumbnail: project EA's own display model (orthographic,
azimuth/elevation search) and match its outline to the alpha mask inside EA's thumbnail.
Needs build/thumbfit/ea_<piece>.json (EA's display LOD0, from mlod_json.py).
python -I tools/thumb_camera_fit.py <piece>=<EA definition id> [...]
  e.g. earrings=376799 necklace=376808  ->  build/thumbfit/cameras.json (merged)"""
import sys, os, json, math, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
from pngio import read_png
from dbpf import read_index, read_entry
ROOT = config.ROOT
T_THUMB = 0x3C2A8647


def ea_mask(piece, def_id):
    """Save EA's 116 px thumbnail and its ALFA mask to extracted/ea_thumbs/; return the mask path."""
    out = os.path.join(ROOT, 'extracted', 'ea_thumbs'); os.makedirs(out, exist_ok=True)
    pk = config.need(config.GAME, 'game_dir') + '/%s/thumbnails.package' % config.PACK
    grp = ((def_id & 0x0FFFFFFF) << 4) | 3
    e = [e for e in read_index(pk) if e['type'] == T_THUMB and e['inst'] == def_id and e['group'] == grp][0]
    d = read_entry(pk, e)
    open(os.path.join(out, '%s.jpg' % piece), 'wb').write(d)
    i = d.index(b'ALFA'); n = struct.unpack('>I', d[i + 4:i + 8])[0]
    path = os.path.join(out, '%s_alpha.png' % piece)
    open(path, 'wb').write(d[i + 8:i + 8 + n])
    return path


N = 58          # work at half size


def basis(az, el):
    a, e = math.radians(az), math.radians(el)
    d = (math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e))
    r = (d[2], 0.0, -d[0]); n = math.hypot(r[0], r[2]); r = (r[0] / n, 0.0, r[2] / n)
    u = (d[1] * r[2] - d[2] * r[1], d[2] * r[0] - d[0] * r[2], d[0] * r[1] - d[1] * r[0])
    return d, r, u


def raster(tris2d, n):
    img = bytearray(n * n)
    for (ax, ay), (bx, by), (cx, cy) in tris2d:
        x0, x1 = max(0, int(min(ax, bx, cx))), min(n - 1, int(max(ax, bx, cx)) + 1)
        y0, y1 = max(0, int(min(ay, by, cy))), min(n - 1, int(max(ay, by, cy)) + 1)
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12: continue
        for y in range(y0, y1 + 1):
            py = y + 0.5
            for x in range(x0, x1 + 1):
                px = x + 0.5
                l1 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
                l2 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / den
                if l1 >= 0 and l2 >= 0 and l1 + l2 <= 1: img[y * n + x] = 1
    return img


def bbox(img, n):
    xs = [i % n for i, v in enumerate(img) if v]; ys = [i // n for i, v in enumerate(img) if v]
    return min(xs), max(xs) + 1, min(ys), max(ys) + 1


def fit(piece, def_id):
    w, h, ch, rows = read_png(ea_mask(piece, def_id))
    full = [rows[y][x] for y in range(h) for x in range(w)]
    mask = bytearray(N * N)
    for y in range(N):
        for x in range(N):
            m = sum(full[(2 * y + j) * w + 2 * x + i] for j in (0, 1) for i in (0, 1)) / 4.0
            mask[y * N + x] = 1 if m > 200 else 0
    mb = bbox(mask, N)
    D = json.load(open(os.path.join(ROOT, 'build', 'thumbfit', 'ea_%s.json' % piece)))
    tris = [[m['pos'][a] for a in t] for m in D['meshes'] if len(m['pos']) > 4 for t in m['tris']]
    tris = tris[::max(1, len(tris) // 600)] if len(tris) > 900 else tris
    best = None
    for az in range(-50, 51, 5):
        for el in range(0, 61, 5):
            d, r, u = basis(az, el)
            P = [[(p[0] * r[0] + p[1] * r[1] + p[2] * r[2], -(p[0] * u[0] + p[1] * u[1] + p[2] * u[2])) for p in t] for t in tris]
            xs = [q[0] for t in P for q in t]; ys = [q[1] for t in P for q in t]
            sx = (mb[1] - mb[0]) / (max(xs) - min(xs)); sy = (mb[3] - mb[2]) / (max(ys) - min(ys))
            s = (sx + sy) / 2
            ox, oy = mb[0] - s * min(xs), mb[2] - s * min(ys)
            img = raster([[(s * x + ox, s * y + oy) for x, y in t] for t in P], N)
            inter = sum(1 for a, b in zip(img, mask) if a and b); uni = sum(1 for a, b in zip(img, mask) if a or b)
            iou = inter / uni
            if best is None or iou > best['iou']:
                # camera centre (world) = point projecting to the image centre
                cx, cy = (N / 2 - ox) / s, (N / 2 - oy) / s
                centre = [cx * r[k] - cy * u[k] for k in range(3)]
                best = dict(az=az, el=el, iou=iou, ortho_width=N / s, centre=centre, aspect_ok=abs(sx / sy - 1))
    return best


if __name__ == '__main__':
    path = os.path.join(ROOT, 'build', 'thumbfit', 'cameras.json')
    out = json.load(open(path)) if os.path.exists(path) else {}
    for arg in sys.argv[1:]:
        p, d = arg.split('=')
        out[p] = fit(p, int(d, 0))
        print(p, {k: (round(v, 4) if isinstance(v, float) else [round(x, 4) for x in v] if isinstance(v, list) else v) for k, v in out[p].items()})
        sys.stdout.flush()
    json.dump(out, open(path, 'w'), indent=1)
