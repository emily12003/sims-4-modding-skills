"""EA's shuffled DDS (DST1/DST5) <-> plain DDS (DXT1/DXT5)."""
import sys

def unshuffle(d):
    head, body = bytearray(d[:128]), d[128:]
    cc = bytes(head[84:88])
    out = bytearray()
    if cc == b'DST1':
        n = len(body) // 2
        for i in range(0, n, 4):
            out += body[i:i + 4] + body[n + i:n + i + 4]
        head[84:88] = b'DXT1'
    elif cc == b'DST5':
        n = len(body) // 16          # blocks
        a0, a1, c0, c1 = 0, n * 2, n * 8, n * 12   # alpha endpoints, alpha indices, colours, colour indices
        for b in range(n):
            out += body[a0 + 2 * b:a0 + 2 * b + 2] + body[a1 + 6 * b:a1 + 6 * b + 6] + body[c0 + 4 * b:c0 + 4 * b + 4] + body[c1 + 4 * b:c1 + 4 * b + 4]
        head[84:88] = b'DXT5'
    else:
        return d
    return bytes(head) + bytes(out)

if __name__ == '__main__':
    open(sys.argv[2], 'wb').write(unshuffle(open(sys.argv[1], 'rb').read()))
