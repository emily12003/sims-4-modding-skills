import struct
def read_stbl(d):
    assert d[:4] == b'STBL'
    n = struct.unpack_from('<Q', d, 7)[0]
    pos = 21
    out = {}
    for _ in range(n):
        k, fl, ln = struct.unpack_from('<IBH', d, pos); pos += 7
        out[k] = d[pos:pos+ln].decode('utf-8', 'replace'); pos += ln
    return out
def write_stbl(strings):
    body = b''
    total = 0
    for k, s in strings.items():
        b = s.encode('utf-8')
        body += struct.pack('<IBH', k, 0, len(b)) + b
        total += len(b) + 1
    return b'STBL' + struct.pack('<HBQH', 5, 0, len(strings), 0) + struct.pack('<I', total) + body
