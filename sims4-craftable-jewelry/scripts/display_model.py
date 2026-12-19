"""Display models for the Solitaire necklace, bracelet and ring: EA's Delicate display (bust,
bracelet stand, ring tray) with EA's piece swapped for ours.

For each of the three visible detail levels (MLOD group 0, group 1, the MLOD inside the MODL):
  * EA's jewellery in mesh 0 is found by its texture area (the jewellery art band) and removed;
  * our piece (tools/set_parts.py, same detail level) is moved onto the stand with the transform
    EA used for theirs (build/display_fit.json), and its UVs moved to the display texture's
    copy of the jewellery art, so the crystal colour still swaps per material;
  * meshes sharing the buffers (the stand itself) are carried over unchanged.
Python 3.7:  python -I tools/display_model.py <piece> <out_dir>
Writes modl.bin, mlod0.bin, mlod1.bin (keyed with EA's instance; build_mod.py re-keys them)."""
import sys, os, io, json, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s4s_geom  # noqa: F401
from s4studio.buybuild.geometry import ModelLod, VertexBuffer
import earring_mesh as E
import set_parts as S
import display_fit as DF
from stand_model import rcol_split, rcol_join, ref_to_chunk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T_MLOD = 0x01D10F34
# CAS texture pixel -> display texture pixel, and the display texture size
UVMAP = {'necklace': (lambda u, v: ((u - 768) / 2.0, v / 2.0), 128, 256),
         'bracelet': (lambda u, v: ((u - 512) / 3.0, v / 2.0 + 64), 64, 128),
         'ring': (lambda u, v: (u - 704.0, v), 64, 128)}


def mesh_fields(raw, k):
    """(offset of mesh k inside the MLOD chunk, its 13 leading u32 fields)."""
    pos = 12
    for _ in range(k):
        pos += 4 + struct.unpack_from('<I', raw, pos)[0]
    return pos, list(struct.unpack_from('<13I', raw, pos))


# Where our piece goes on each stand (display space, metres, y up, +z front).
#   necklace: EA's display necklace is the worn one moved down onto the bust, so ours is too
#   bracelet: round the stand's drum (elliptical, x +-26.1 mm, z -35.0..25.7 mm), stone at the front
#   ring:     standing in the tray on its floor (y 37.6 mm), hole sideways, stone up and to the front
NECKLACE_DROP = (0.0, -1.4085, 0.0)
BRACELET_DRUM = dict(centre=(0.0, 0.0585, -0.00465), rx=0.0261, rz=0.03035)
RING_TRAY = dict(floor=0.0376, centre_xz=(0.0, -0.002), scale=0.86, tilt=0.65)


def display_fit_dicts():
    """set_parts-style fit dicts that build the bracelet and ring directly in display space."""
    fit = S.load_fit()
    d = BRACELET_DRUM
    chain_clear = S.CHAIN_R_BRACELET + 0.0007
    fit['bracelet'] = dict(centre=list(d['centre']), axis=[0.0, 1.0, 0.0], top=[0.0, 0.0, 1.0], side=[-1.0, 0.0, 0.0],
                           ellipse=dict(dt=0.0, ds=0.0, a=d['rz'] + chain_clear, b=d['rx'] + chain_clear))
    top = E.norm((0.0, 1.0, RING_TRAY['tilt']))
    fit['ring'] = dict(fit['ring'], centre=[0.0, 0.0, 0.0], axis=[1.0, 0.0, 0.0], top=list(top),
                       side=list(E.cross(top, (1.0, 0.0, 0.0))))
    return fit


def our_piece(piece, lod, fit=None):
    dfit = display_fit_dicts()
    parts = S.piece_meshes(piece, lod, dfit)
    m = E.Mesh()
    for k in sorted(parts):
        m.extend(parts[k])
    if piece == 'necklace':
        m.pos = [E.add(p, NECKLACE_DROP) for p in m.pos]
    elif piece == 'ring':
        sc = RING_TRAY['scale']
        r_out = dfit['ring']['r_inner'] + S.RING_CLEARANCE + 0.0016
        cy = RING_TRAY['floor'] + sc * r_out
        cx, cz = RING_TRAY['centre_xz']
        m.pos = [(cx + sc * p[0], cy + sc * p[1], cz + sc * p[2]) for p in m.pos]
    f, dw, dh = UVMAP[piece]
    uv = []
    for u, v in m.uv:
        X, Y = f(u * S.TEX_W, v * S.TEX_H)
        uv.append((X / dw, Y / dh))
    m.uv = uv
    return m


def decode_indices(ib):
    n = (len(ib) - 16) // 2
    out, last = [], 0
    for k in range(n):
        last += struct.unpack_from('<h', ib, 16 + 2 * k)[0]
        out.append(last)
    return out


def encode_indices(head, idx):
    b = bytearray(head)
    last = 0
    for a in idx:
        d = a - last
        assert -32768 <= d <= 32767
        b += struct.pack('<h', d)
        last = a
    return bytes(b)


def rebuild_lod(r, mlod_chunk, piece, lod, fit):
    rc = ModelLod.Serializer()
    rc.read(io.BytesIO(rcol_join(r)))
    ref = (mlod_chunk + 1) if mlod_chunk < r['npub'] else (0x10000000 | (mlod_chunk - r['npub'] + 1))
    mlod = rc.get_block(ref, ModelLod)
    me = mlod.meshes[0]
    V, T = me.get_vertices(), me.get_triangles()
    mesh = dict(pos=[v.position for v in V], uv=[v.uv[0] for v in V], tris=T)
    drop = set(i for c in DF.jewellery_components(mesh, piece) for i in c)
    assert drop, 'no jewellery found in mesh 0'
    keep = [i for i in range(len(V)) if i not in drop]
    remap = {old: new for new, old in enumerate(keep)}
    template = V[min(drop)]
    verts = [V[i] for i in keep]
    tris = [[remap[a] for a in t] for t in T if t[0] not in drop]

    ours = our_piece(piece, lod, fit)
    tans = E.tangents(ours)
    base = len(verts)
    for i in range(len(ours.pos)):
        v = template.clone()
        v.position = list(ours.pos[i])
        v.normal = list(ours.nrm[i]) + [0.0] * (len(template.normal) - 3)
        v.uv = [list(ours.uv[i])] + [list(u) for u in template.uv[1:]]
        v.tangent = list(tans[i]) + ([1.0] if len(template.tangent) > 3 else [])
        verts.append(v)
    tris += [[a + base, b + base, c + base] for a, b, c in ours.tris]
    assert len(verts) < 0x7FFF

    raw = bytearray(r['chunks'][mlod_chunk])
    nmesh = struct.unpack_from('<I', raw, 8)[0]
    pos0, f0 = mesh_fields(raw, 0)
    vb_ci, ib_ci = ref_to_chunk(r, f0[4]), ref_to_chunk(r, f0[5])
    assert f0[7:11] == [0, 0, 0, 0], 'mesh 0 does not start at the buffer start'
    stride = me.get_vertex_format().stride
    # other meshes in the same buffers (the stand) follow mesh 0; keep their data
    sharing = []
    for k in range(1, nmesh):
        pk, fk = mesh_fields(raw, k)
        if ref_to_chunk(r, fk[4]) == vb_ci:
            assert ref_to_chunk(r, fk[5]) == ib_ci
            sharing.append((k, pk, fk))
    vb_old = r['chunks'][vb_ci]
    tail_bytes = vb_old[16 + stride * len(V):]
    ib_old = r['chunks'][ib_ci]
    assert struct.unpack_from('<I', ib_old, 8)[0] == 1, 'index buffer is not differenced 16-bit'
    old_idx = decode_indices(ib_old)
    assert len(old_idx) >= 3 * len(T)
    tail_idx = old_idx[3 * len(T):]

    buf = VertexBuffer.Buffer()
    buf.write_vertices(me.get_vertex_format(), verts, me.get_uv_scales(), me.get_pos_scale(), me.get_shader())
    vdata = buf.stream.getvalue()
    assert len(vdata) == stride * len(verts)
    r['chunks'][vb_ci] = vb_old[:16] + vdata + tail_bytes
    # swizzle table: one segment per mesh in this buffer (vertex size, count, byte offset, then
    # one swizzle command per 4 bytes of vertex). Mesh 0's segment starts at 0; later ones move.
    sw_ci = ref_to_chunk(r, struct.unpack_from('<I', vb_old, 12)[0])
    sw = bytearray(r['chunks'][sw_ci])
    nseg, q = struct.unpack_from('<I', sw, 0)[0], 4
    seen0 = False
    for _ in range(nseg):
        size, count, off = struct.unpack_from('<3I', sw, q)
        if off == 0:
            assert size == stride and count == len(V) and not seen0
            struct.pack_into('<I', sw, q + 4, len(verts)); seen0 = True
        else:
            struct.pack_into('<I', sw, q + 8, off + (len(verts) - len(V)) * stride)
        q += 12 + 4 * (size // 4)
    assert seen0 and q == len(sw), 'swizzle table not as expected'
    r['chunks'][sw_ci] = bytes(sw)
    r['chunks'][ib_ci] = encode_indices(ib_old[:16], [a for t in tris for a in t] + tail_idx)

    P = [v.position for v in verts]
    bmin = [min(p[k] for p in P) for k in range(3)]
    bmax = [max(p[k] for p in P) for k in range(3)]
    struct.pack_into('<II', raw, pos0 + 44, len(verts), len(tris))
    struct.pack_into('<6f', raw, pos0 + 52, *(bmin + bmax))
    dv, di = (len(verts) - len(V)) * stride, (len(tris) - len(T)) * 3
    for k, pk, fk in sharing:
        struct.pack_into('<I', raw, pk + 28, fk[7] + dv)      # stream offset (bytes)
        struct.pack_into('<I', raw, pk + 36, fk[9] + di)      # start index
    r['chunks'][mlod_chunk] = bytes(raw)

    # read back: our mesh and every mesh sharing the buffers must decode as intended
    rc2 = ModelLod.Serializer()
    rc2.read(io.BytesIO(rcol_join(r)))
    m2 = rc2.get_block(ref, ModelLod)
    V2, T2 = m2.meshes[0].get_vertices(), m2.meshes[0].get_triangles()
    assert len(V2) == len(verts) and [list(t) for t in T2] == tris
    err = max(max(abs(a - b) for a, b in zip(v.position, w.position)) for v, w in zip(verts, V2))
    for k, pk, fk in sharing:
        a, b = mlod.meshes[k], m2.meshes[k]
        Va, Vb = a.get_vertices(), b.get_vertices()
        assert len(Va) == len(Vb) and [list(t) for t in a.get_triangles()] == [list(t) for t in b.get_triangles()]
        assert max(max(abs(x - y) for x, y in zip(p.position, q.position)) for p, q in zip(Va, Vb)) < 1e-6
    print('%s LOD%d: EA mesh 0 %d verts (%d jewellery) -> %d verts / %d tris; %d stand meshes kept; read-back error %.6f' % (
        piece, lod, len(V), len(drop), len(verts), len(tris), len(sharing), err))
    return dict(pos=[list(v.position) for v in V2], uv=[list(v.uv[0])[:2] for v in V2], tris=[list(t) for t in T2])


def main(piece, out):
    os.makedirs(out, exist_ok=True)
    fit = None
    src = os.path.join(ROOT, 'extracted', 'model_' + piece)
    prev = None
    for lod, name in ((0, '01D10F34_00000000.bin'), (1, '01D10F34_00000001.bin')):
        r = rcol_split(open(os.path.join(src, name), 'rb').read())
        p = rebuild_lod(r, 0, piece, lod, fit)
        open(os.path.join(out, 'mlod%d.bin' % lod), 'wb').write(rcol_join(r))
        if lod == 0:
            prev = p
    r = rcol_split(open(os.path.join(src, '01661233_00000000.bin'), 'rb').read())
    ci = [i for i, k in enumerate(r['keys']) if k[1] == T_MLOD]
    assert len(ci) == 1
    rebuild_lod(r, ci[0], piece, 2, fit)
    open(os.path.join(out, 'modl.bin'), 'wb').write(rcol_join(r))
    # preview data: every mesh of LOD0 (ours + stand), in the display_<piece>.json layout
    rc = ModelLod.Serializer()
    rc.read(io.BytesIO(open(os.path.join(out, 'mlod0.bin'), 'rb').read()))
    meshes = []
    m = rc.get_block(1, ModelLod)
    for mi, me in enumerate(m.meshes):
        V, T = me.get_vertices(), me.get_triangles()
        meshes.append(dict(index=mi, pos=[list(v.position) for v in V], uv=[list(v.uv[0])[:2] if v.uv else [0, 0] for v in V], tris=[list(t) for t in T]))
    json.dump(dict(meshes=meshes), open(os.path.join(ROOT, 'build', 'display_%s_new.json' % piece), 'w'))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
