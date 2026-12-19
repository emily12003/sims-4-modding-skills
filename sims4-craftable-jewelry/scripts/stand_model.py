"""Build the crafted object's display-stand model: EA's Delicate T-stand with its two hoop earrings
replaced by two Solitaire Drop earrings.

Only the stand's main mesh (mesh 0) of the three visible detail levels is changed:
  LOD0 = external MLOD group 0, LOD1 = external MLOD group 1, LOD2 = MLOD embedded in the MODL.
Materials (one per crystal), vertex layout, skin and shadow meshes stay EA's. The new earrings use the
same texture areas as EA's earrings (metal strip, gem picture), so the crystal colour still swaps.

Run with Python 3.7:  python -I tools/stand_model.py <out_dir>
Writes modl.bin, mlod0.bin, mlod1.bin (still keyed with EA's instance; build_mod.py re-keys them)
and stand_lod0.json for a Blender preview.
"""
import sys, os, io, json, struct, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s4s_geom  # noqa: F401  (stubs bpy, puts the add-on on sys.path)
from s4studio.buybuild.geometry import ModelLod, VertexBuffer
from s4studio.model.geometry import Vertex
import earring_mesh as E

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'extracted', 'model')

SCALE = 2.7            # display earrings are drawn bigger, like EA's (readable at inventory-icon size)
ANCHOR_X = 0.042       # where EA's earrings hang on the bar
ANCHOR_Y = 0.107       # middle of the bar; the hoop's top passes through it


# ------------------------------------------------------------------ RCOL container
def rcol_split(d):
    ver, npub, next_, ndel, nch = struct.unpack_from('<5I', d)
    assert next_ == 0
    keys = [struct.unpack_from('<QII', d, 20 + 16 * i) for i in range(nch)]
    dkeys = [struct.unpack_from('<QII', d, 20 + 16 * (nch + i)) for i in range(ndel)]
    tab = 20 + 16 * (nch + ndel)
    chunks = []
    for i in range(nch):
        o, s = struct.unpack_from('<II', d, tab + 8 * i)
        chunks.append(d[o:o + s])
    return dict(ver=ver, npub=npub, keys=keys, dkeys=dkeys, chunks=chunks)


def rcol_join(r):
    nch, ndel = len(r['chunks']), len(r['dkeys'])
    out = bytearray(struct.pack('<5I', r['ver'], r['npub'], 0, ndel, nch))
    for k in r['keys'] + r['dkeys']:
        out += struct.pack('<QII', *k)
    pos = len(out) + 8 * nch
    for c in r['chunks']:
        out += struct.pack('<II', pos, len(c))
        pos += len(c)
    for c in r['chunks']:
        out += c
    return bytes(out)


def ref_to_chunk(r, ref):
    t, i = ref & 0xF0000000, (ref & 0x0FFFFFFF) - 1
    if t == 0x00000000:
        return i
    if t == 0x10000000:
        return r['npub'] + i
    raise ValueError('unexpected reference %08X' % ref)


# ------------------------------------------------------------------ geometry helpers
def components(tris, n):
    par = list(range(n))

    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for t in tris:
        for a in t[1:]:
            par[f(a)] = f(t[0])
    comp = {}
    for i in range(n):
        comp.setdefault(f(i), []).append(i)
    return list(comp.values())


def is_ea_earring(P):
    xs = [p[0] for p in P]
    lo, hi = min(xs), max(xs)
    if lo < 0 < hi:                      # straddles the middle: bar, post or base
        return False
    ax = sorted((abs(lo), abs(hi)))
    return ax[1] > 0.03 and ax[0] < 0.05  # hangs from the bar, but is not the bar's end cap


def stand_uv(u, v):
    """CAS-atlas UV (from earring_mesh) -> the stand texture's matching area."""
    u_px, v_px = u * E.TEX_W, v * E.TEX_H
    if u_px < 958.0:                      # metal: EA's hoop strip on the stand texture
        return (0.025 + (u_px - 899.5) / 56.0 * 0.443, 0.5385 + (v_px - 10.5) / 8.0 * 0.0235)
    return (0.74 + (u_px - 992.0) / 29.0 * 0.20, 0.62 + (v_px - 32.0) / 29.0 * 0.10)   # gem picture


def stand_earrings(lod):
    """Both display earrings in stand space, stone facing the front (+z)."""
    left = E.build_left(lod, face_angle=90.0)
    right = E.mirror_x(left)
    out = E.Mesh()
    for m, sx in ((left, 1.0), (right, -1.0)):
        piv = (sx * E.HOOP_XC, E.Y_TOP, E.ZC)
        n = E.Mesh()
        n.pos = [(sx * ANCHOR_X + SCALE * (p[0] - piv[0]), ANCHOR_Y + SCALE * (p[1] - piv[1]), SCALE * (p[2] - piv[2])) for p in m.pos]
        n.nrm = list(m.nrm)
        n.uv = [stand_uv(*uv) for uv in m.uv]
        n.tris = list(m.tris)
        out.extend(n)
    return out


# ------------------------------------------------------------------ one detail level
def rebuild_lod(r, mlod_chunk, lod):
    """Replace the earrings in the MLOD chunk `mlod_chunk` of container r (in place); return preview data."""
    rc = ModelLod.Serializer()
    rc.read(io.BytesIO(rcol_join(r)))
    ref = (mlod_chunk + 1) if mlod_chunk < r['npub'] else (0x10000000 | (mlod_chunk - r['npub'] + 1))
    mlod = rc.get_block(ref, ModelLod)
    me = mlod.meshes[0]
    V, T = me.get_vertices(), me.get_triangles()
    comps = components(T, len(V))
    drop = set()
    for c in comps:
        if is_ea_earring([V[i].position for i in c]):
            drop.update(c)
    keep = [i for i in range(len(V)) if i not in drop]
    remap = {old: new for new, old in enumerate(keep)}
    template = V[next(iter(drop))]
    verts = [V[i] for i in keep]
    tris = [[remap[a] for a in t] for t in T if t[0] not in drop]
    assert all(all(a in remap for a in t) for t in T if t[0] not in drop)

    ear = stand_earrings(lod)
    tans = E.tangents(ear)
    base = len(verts)
    for i in range(len(ear.pos)):
        v = template.clone()
        v.position = list(ear.pos[i])
        v.normal = list(ear.nrm[i]) + [0.0] * (len(template.normal) - 3)
        v.uv = [list(ear.uv[i])]
        v.tangent = list(tans[i]) + ([1.0] if len(template.tangent) > 3 else [])
        verts.append(v)
    tris += [[a + base, b + base, c + base] for a, b, c in ear.tris]

    # vertex buffer
    buf = VertexBuffer.Buffer()
    buf.write_vertices(me.get_vertex_format(), verts, me.get_uv_scales(), me.get_pos_scale(), me.get_shader())
    vdata = buf.stream.getvalue()
    raw = bytearray(r['chunks'][mlod_chunk])
    f = struct.unpack_from('<13I', raw, 12)
    vb_ci, ib_ci = ref_to_chunk(r, f[4]), ref_to_chunk(r, f[5])
    assert f[7:11] == (0, 0, 0, 0), 'mesh 0 does not start at the buffer start'
    vb_old = r['chunks'][vb_ci]
    assert len(vb_old) == 16 + me.get_vertex_format().stride * len(V), 'vertex buffer holds more than mesh 0'
    r['chunks'][vb_ci] = vb_old[:16] + vdata
    # swizzle table of that vertex buffer: one segment, vertex count at +8
    sw_ref = struct.unpack_from('<I', vb_old, 12)[0]
    sw_ci = ref_to_chunk(r, sw_ref)
    sw = bytearray(r['chunks'][sw_ci])
    assert struct.unpack_from('<iII', sw, 0)[0] == 1 and struct.unpack_from('<I', sw, 8)[0] == len(V)
    struct.pack_into('<I', sw, 8, len(verts))
    r['chunks'][sw_ci] = bytes(sw)
    # index buffer: same header (differenced 16-bit indices)
    ib_old = r['chunks'][ib_ci]
    ver_, flags, unk = struct.unpack_from('<III', ib_old, 4)
    assert flags == 1 and len(ib_old) == 16 + 2 * 3 * len(T), 'index buffer layout not as expected'
    assert len(verts) < 0x7FFF
    flat = [a for t in tris for a in t]
    idata = bytearray()
    last = 0
    for a in flat:
        idata += struct.pack('<h', a - last)
        last = a
    r['chunks'][ib_ci] = ib_old[:16] + bytes(idata)
    # mesh 0 header: vertex/primitive counts and bounds
    P = [v.position for v in verts]
    bmin = [min(p[k] for p in P) for k in range(3)]
    bmax = [max(p[k] for p in P) for k in range(3)]
    struct.pack_into('<II', raw, 12 + 44, len(verts), len(tris))
    struct.pack_into('<6f', raw, 12 + 52, *(bmin + bmax))
    r['chunks'][mlod_chunk] = bytes(raw)

    # read back through the add-on and compare
    rc2 = ModelLod.Serializer()
    rc2.read(io.BytesIO(rcol_join(r)))
    me2 = rc2.get_block(ref, ModelLod).meshes[0]
    V2, T2 = me2.get_vertices(), me2.get_triangles()
    assert len(V2) == len(verts) and T2 == tris
    err = max(max(abs(a - b) for a, b in zip(v.position, w.position)) for v, w in zip(verts, V2))
    uerr = max(max(abs(a - b) for a, b in zip(v.uv[0], w.uv[0])) for v, w in zip(verts, V2))
    print('LOD%d: EA %d verts / %d tris -> kept %d stand verts, added %d earring verts; now %d verts / %d tris; '
          'read-back error pos %.6f uv %.6f' % (lod, len(V), len(T), len(keep), len(ear.pos), len(verts), len(tris), err, uerr))
    return dict(pos=[list(v.position) for v in V2], uv=[list(v.uv[0]) for v in V2], tris=T2)


def main(out):
    os.makedirs(out, exist_ok=True)
    for lod, name in ((0, '01D10F34_00000000.bin'), (1, '01D10F34_00000001.bin')):
        r = rcol_split(open(os.path.join(SRC, name), 'rb').read())
        prev = rebuild_lod(r, 0, lod)
        open(os.path.join(out, 'mlod%d.bin' % lod), 'wb').write(rcol_join(r))
        if lod == 0:
            json.dump(prev, open(os.path.join(out, 'stand_lod0.json'), 'w'))
    r = rcol_split(open(os.path.join(SRC, '01661233_00000000.bin'), 'rb').read())
    assert r['keys'][1][1] == 0x01D10F34
    rebuild_lod(r, 1, 2)
    open(os.path.join(out, 'modl.bin'), 'wb').write(rcol_join(r))


if __name__ == '__main__':
    main(sys.argv[1])
