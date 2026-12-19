"""LRLE (0x2BC04EDF) image decode + minimal PNG writer.
Grammar per the reverse-engineered notes in TS4Tools (LrleResource.cs): 4x4 blocks,
pixel bytes stored B,G,R,A; version 0 inline, V002 palette."""
import struct, zlib

def _varint(m, i):
    v = 0; sh = 0
    while True:
        b = m[i]; i += 1
        v |= (b & 0x7F) << sh; sh += 7
        if not b & 0x80: return v, i

def decode(data, level=0):
    assert data[:4] == b'LRLE'
    ver, w, h, mips = struct.unpack_from('<IHHI', data, 4)
    pos = 16
    offs = list(struct.unpack_from('<%dI' % mips, data, pos)); pos += 4 * mips
    pal = []
    if ver == 0x32303056:
        n = struct.unpack_from('<I', data, pos)[0]; pos += 4
        pal = [data[pos + 4 * k: pos + 4 * k + 4] for k in range(n)]; pos += 4 * n
    body = data[pos:]
    start = offs[level]; end = offs[level + 1] if level + 1 < mips else len(body)
    m = body[start:end]
    W = max(1, w >> level); H = max(1, h >> level)
    n = W * H
    out = bytearray(n * 4)
    i = 0; px = 0
    if ver == 0x32303056:
        while px < n and i < len(m):
            v, i = _varint(m, i)
            c = (v >> 2) if v & 1 else (v >> 3)
            if v & 3 == 1:
                for k in range(c):
                    idx, i = _varint(m, i)
                    out[(px + k) * 4:(px + k) * 4 + 4] = pal[idx]
            elif v & 3 == 3:
                out[px * 4:(px + c) * 4] = m[i:i + 4 * c]; i += 4 * c
            else:
                t = v & 7
                if t == 2: col = pal[m[i]]; i += 1
                elif t == 4: col = pal[struct.unpack_from('<H', m, i)[0]]; i += 2
                elif t == 6: col = m[i:i + 4]; i += 4
                else: raise ValueError('bad cmd')
                out[px * 4:(px + c) * 4] = bytes(col) * c
            px += c
    else:
        while px < n and i < len(m):
            op = m[i] & 3
            if op in (1, 3):
                c = m[i] >> 2; i += 1
            else:
                v, i = _varint(m, i); c = v >> 2
            if op == 1:
                out[px * 4:(px + c) * 4] = m[i:i + 4 * c]; i += 4 * c
            elif op == 2:
                out[px * 4:(px + c) * 4] = bytes(m[i:i + 4]) * c; i += 4
            elif op == 3:
                total = 4 * c; bs = bytearray(total); k = 0
                while k < total:
                    v, i = _varint(m, i)
                    ln = (v >> 1) if v & 1 else (v >> 2)
                    if v & 1: bs[k:k + ln] = m[i:i + ln]; i += ln
                    elif v & 2: bs[k:k + ln] = bytes([m[i]]) * ln; i += 1
                    k += ln
                for ch in range(4):
                    for p in range(c):
                        out[(px + p) * 4 + ch] = bs[ch * c + p]
            px += c
    # unswizzle 4x4 blocks, BGRA -> RGBA
    rgba = bytearray(n * 4); s = 0
    for by in range(0, H, 4):
        for bx in range(0, W, 4):
            for y in range(by, by + 4):
                for x in range(bx, bx + 4):
                    d = (y * W + x) * 4
                    rgba[d] = out[s + 2]; rgba[d + 1] = out[s + 1]; rgba[d + 2] = out[s]; rgba[d + 3] = out[s + 3]
                    s += 4
    return W, H, bytes(rgba)

def crop(W, H, rgba, x0, y0, x1, y1):
    rows = [rgba[(y * W + x0) * 4:(y * W + x1) * 4] for y in range(y0, y1)]
    return x1 - x0, y1 - y0, b''.join(rows)

def scale(w, h, rgba, f):
    out = bytearray()
    for y in range(h * f):
        row = rgba[(y // f) * w * 4:((y // f) + 1) * w * 4]
        out += b''.join(row[x * 4:x * 4 + 4] * f for x in range(w))
    return w * f, h * f, bytes(out)

def write_png(path, w, h, rgba, flatten=None):
    if flatten:  # composite over a solid colour so transparent areas are visible
        br, bg, bb = flatten
        px = bytearray(rgba)
        for k in range(0, len(px), 4):
            a = px[k + 3] / 255.0
            px[k] = int(px[k] * a + br * (1 - a)); px[k + 1] = int(px[k + 1] * a + bg * (1 - a)); px[k + 2] = int(px[k + 2] * a + bb * (1 - a)); px[k + 3] = 255
        rgba = bytes(px)
    raw = b''.join(b'\0' + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xFFFFFFFF)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')
    open(path, 'wb').write(png)
