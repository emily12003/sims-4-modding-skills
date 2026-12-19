"""RLE2 (0x3453CF95, 'DXT5'+'RLE2') texture decode to RGBA, first mip only.
Commands are u16: op = c & 3, count = c >> 2. op0 = transparent blocks, op1 = full DXT5 blocks
(alpha endpoints 2 B from stream 0, alpha indices 6 B from stream 1, colours 4 B from stream 2,
colour indices 4 B from stream 3), op2 = opaque blocks (colour streams only)."""
import struct, sys


def _c565(c):
    return (((c >> 11) & 31) * 255 // 31, ((c >> 5) & 63) * 255 // 63, (c & 31) * 255 // 31)


def _colour_block(cb):
    c0, c1, idx = struct.unpack('<HHI', cb)
    a, b = _c565(c0), _c565(c1)
    pal = [a, b, tuple((2 * x + y) // 3 for x, y in zip(a, b)), tuple((x + 2 * y) // 3 for x, y in zip(a, b))]
    return [pal[(idx >> (2 * i)) & 3] for i in range(16)]


def _alpha_block(ab):
    a0, a1 = ab[0], ab[1]
    bits = int.from_bytes(ab[2:8], 'little')
    if a0 > a1:
        pal = [a0, a1] + [((7 - j) * a0 + j * a1) // 7 for j in range(1, 7)]
    else:
        pal = [a0, a1] + [((5 - j) * a0 + j * a1) // 5 for j in range(1, 5)] + [0, 255]
    return [pal[(bits >> (3 * i)) & 7] for i in range(16)]


def decode(b):
    assert b[:4] == b'DXT5' and b[4:8] == b'RLE2', b[:8]
    w, h, mips, _ = struct.unpack_from('<HHHH', b, 8)
    cmd, o2, o3, o0, o1 = struct.unpack_from('<5I', b, 16)
    cmd_end = struct.unpack_from('<I', b, 36)[0] if mips > 1 else o2
    out = bytearray(w * h * 4)
    bw = w // 4
    blk = 0
    for p in range(cmd, cmd_end, 2):
        c = struct.unpack_from('<H', b, p)[0]
        op, n = c & 3, c >> 2
        for _ in range(n):
            if op != 0:
                if op == 1:
                    alpha = _alpha_block(b[o0:o0 + 2] + b[o1:o1 + 6]); o0 += 2; o1 += 6
                else:
                    alpha = [255] * 16
                cols = _colour_block(b[o2:o2 + 4] + b[o3:o3 + 4]); o2 += 4; o3 += 4
                bx, by = (blk % bw) * 4, (blk // bw) * 4
                for i in range(16):
                    x, y = bx + (i & 3), by + (i >> 2)
                    q = (y * w + x) * 4
                    out[q:q + 4] = bytes(cols[i]) + bytes([alpha[i]])
            blk += 1
    return w, h, bytes(out)


if __name__ == '__main__':
    sys.path.insert(0, __import__('os').path.dirname(__file__))
    from lrle import write_png
    W, H, px = decode(open(sys.argv[1], 'rb').read())
    write_png(sys.argv[2], W, H, px)
    xs = [i % W for i in range(W * H) if px[i * 4 + 3]]
    ys = [i // W for i in range(W * H) if px[i * 4 + 3]]
    print(sys.argv[1], W, H, 'opaque area x %d..%d y %d..%d' % (min(xs), max(xs), min(ys), max(ys)))
