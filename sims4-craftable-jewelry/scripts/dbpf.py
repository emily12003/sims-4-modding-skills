"""Minimal read-only DBPF v2 (Sims 4 .package) reader."""
import struct, zlib, sys, collections

def read_index(path):
    with open(path, 'rb') as f:
        hdr = f.read(96)
        assert hdr[:4] == b'DBPF', 'not DBPF'
        count = struct.unpack_from('<I', hdr, 36)[0]
        idx_size = struct.unpack_from('<I', hdr, 44)[0]
        idx_pos = struct.unpack_from('<I', hdr, 64)[0] or struct.unpack_from('<I', hdr, 40)[0]
        f.seek(idx_pos)
        data = f.read(idx_size)
    flags = struct.unpack_from('<I', data, 0)[0]
    pos = 4
    const = {}
    names = ['type', 'group', 'inst_hi', 'inst_lo', 'offset', 'filesize', 'memsize', 'comp']
    for i in range(8):
        if flags & (1 << i):
            const[i] = struct.unpack_from('<I', data, pos)[0]; pos += 4
    entries = []
    for _ in range(count):
        vals = []
        for i in range(8):
            if i in const:
                vals.append(const[i])
            else:
                vals.append(struct.unpack_from('<I', data, pos)[0]); pos += 4
        t, g, ih, il, off, fs, ms, comp = vals
        entries.append(dict(type=t, group=g, inst=(ih << 32) | il, offset=off,
                            filesize=fs & 0x7FFFFFFF, memsize=ms, comp=comp & 0xFFFF))
    return entries

def refpack(src):
    # EA RefPack decompression
    pos = 0
    flags = src[0]
    pos = 2
    if flags & 0x80:
        size = int.from_bytes(src[pos:pos+4], 'big'); pos += 4
    else:
        size = int.from_bytes(src[pos:pos+3], 'big'); pos += 3
    out = bytearray()
    n = len(src)
    while pos < n:
        b0 = src[pos]
        if b0 < 0x80:
            b1 = src[pos+1]; pos += 2
            plain = b0 & 3; cnt = ((b0 >> 2) & 7) + 3; off = ((b0 & 0x60) << 3) + b1 + 1
        elif b0 < 0xC0:
            b1, b2 = src[pos+1], src[pos+2]; pos += 3
            plain = b1 >> 6; cnt = (b0 & 0x3F) + 4; off = ((b1 & 0x3F) << 8) + b2 + 1
        elif b0 < 0xE0:
            b1, b2, b3 = src[pos+1], src[pos+2], src[pos+3]; pos += 4
            plain = b0 & 3; cnt = ((b0 & 0x0C) << 6) + b3 + 5; off = ((b0 & 0x10) << 12) + (b1 << 8) + b2 + 1
        elif b0 < 0xFC:
            plain = ((b0 & 0x1F) << 2) + 4; cnt = 0; off = 0; pos += 1
        else:
            plain = b0 & 3; cnt = 0; off = 0; pos += 1
        out += src[pos:pos+plain]; pos += plain
        for _ in range(cnt):
            out.append(out[-off])
        if b0 >= 0xFC:
            break
    return bytes(out)

def read_entry(path, e):
    with open(path, 'rb') as f:
        f.seek(e['offset'])
        raw = f.read(e['filesize'])
    c = e['comp']
    if c == 0x0000:
        return raw
    if c == 0x5A42:
        return zlib.decompress(raw)
    if c == 0xFFFF:
        return refpack(raw)
    if c == 0xFFFE:
        return raw
    raise ValueError('unknown compression %x' % c)

def write_package(path, resources, compress=True):
    """resources: list of (type, group, instance, bytes)."""
    body = bytearray(b'\0' * 96)
    index = bytearray(struct.pack('<I', 0))
    for t, g, inst, data in resources:
        off = len(body)
        if compress:
            payload = zlib.compress(data, 9); comp = 0x5A42
        else:
            payload = data; comp = 0
        body += payload
        index += struct.pack('<IIIIIIIHH', t, g, (inst >> 32) & 0xFFFFFFFF, inst & 0xFFFFFFFF,
                             off, len(payload) | 0x80000000, len(data), comp, 1)
    ipos = len(body)
    body += index
    hdr = bytearray(96)
    hdr[0:4] = b'DBPF'
    struct.pack_into('<II', hdr, 4, 2, 1)
    struct.pack_into('<I', hdr, 36, len(resources))
    struct.pack_into('<I', hdr, 44, len(index))
    struct.pack_into('<I', hdr, 60, 3)
    struct.pack_into('<I', hdr, 64, ipos)
    body[0:96] = hdr
    with open(path, 'wb') as f:
        f.write(body)

def fnv32(s):
    h = 0x811C9DC5
    for c in s.lower().encode('utf-8'):
        h = (h * 0x01000193) & 0xFFFFFFFF
        h ^= c
    return h

def fnv64(s, high_bit=True):
    h = 0xCBF29CE484222325
    for c in s.lower().encode('utf-8'):
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
        h ^= c
    return h | (0x8000000000000000 if high_bit else 0)

if __name__ == '__main__':
    p = sys.argv[1]
    es = read_index(p)
    cnt = collections.Counter(e['type'] for e in es)
    print(len(es), 'entries')
    for t, n in cnt.most_common():
        print('%08X %d' % (t, n))
