"""Read-only parser for Sims 4 DATA (SimData / combined tuning) resources."""
import struct

NULL = 0x80000000
TYPES = ['BOOL', 'CHAR8', 'INT8', 'UINT8', 'INT16', 'UINT16', 'INT32', 'UINT32', 'INT64', 'UINT64',
         'FLOAT', 'STRING8', 'HASHEDSTRING8', 'OBJECT', 'VECTOR', 'FLOAT2', 'FLOAT3', 'FLOAT4',
         'TABLESETREFERENCE', 'RESOURCEKEY', 'LOCKEY', 'UNDEFINED']


class Data:
    def __init__(self, b):
        self.b = b
        assert b[:4] == b'DATA'
        self.version = struct.unpack_from('<I', b, 4)[0]
        ti = self.rel(8)
        ntab = struct.unpack_from('<i', b, 12)[0]
        so = self.rel(16)
        nsch = struct.unpack_from('<i', b, 20)[0]
        self.schemas = {}
        pos = so
        for _ in range(nsch):
            name = self.cstr(self.rel(pos))
            nhash, shash, ssize = struct.unpack_from('<III', b, pos + 4)
            coff = self.rel(pos + 16)
            ncol = struct.unpack_from('<I', b, pos + 20)[0]
            cols = []
            cp = coff
            for _ in range(ncol):
                cname = self.cstr(self.rel(cp))
                cnh, dt, fl, off = struct.unpack_from('<IHHI', b, cp + 4)
                csch = self.rel(cp + 16)
                cols.append(dict(name=cname, type=dt, offset=off, schema=csch))
                cp += 20
            self.schemas[pos] = dict(name=name, hash=shash, size=ssize, cols=cols, pos=pos)
            pos += 24
        self.tables = []
        pos = ti
        for _ in range(ntab):
            name = self.cstr(self.rel(pos))
            nhash = struct.unpack_from('<I', b, pos + 4)[0]
            sch = self.rel(pos + 8)
            dt, rs = struct.unpack_from('<II', b, pos + 12)
            ro = self.rel(pos + 20)
            rc = struct.unpack_from('<I', b, pos + 24)[0]
            self.tables.append(dict(name=name, schema=sch, type=dt, rowsize=rs, rows=ro, count=rc))
            pos += 28

    def rel(self, pos):
        v = struct.unpack_from('<i', self.b, pos)[0]
        if v == -0x80000000 or v == 0 and False:
            return None
        return pos + v if v != -0x80000000 else None

    def cstr(self, pos):
        if pos is None:
            return None
        e = self.b.index(b'\0', pos)
        return self.b[pos:e].decode('utf-8', 'replace')
