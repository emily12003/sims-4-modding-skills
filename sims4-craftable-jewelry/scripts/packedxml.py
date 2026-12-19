import sys, struct
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simdata import Data
from xml.sax.saxutils import escape, quoteattr

def load(path):
    b = open(path, 'rb').read()
    d = Data(b)
    doc = d.tables[0]['rows']
    top = d.rel(doc + 4)
    so = d.rel(doc + 12)
    strs = {}
    def s(i):
        if i not in strs:
            strs[i] = d.cstr(d.rel(so + 4 * i))
        return strs[i]
    def plist(p):
        out = []
        if p is None: return out
        while True:
            v = struct.unpack_from('<i', b, p)[0]
            if v == -0x80000000: break
            out.append(p + v); p += 4
        return out
    def node(p):
        t = struct.unpack_from('<I', b, p)[0]
        ap = d.rel(p + 4) if struct.unpack_from('<i', b, p + 4)[0] != -0x80000000 else None
        cp = d.rel(p + 8) if struct.unpack_from('<i', b, p + 8)[0] != -0x80000000 else None
        return t, ap, cp
    def to_xml(p, ind=0, out=None):
        t, ap, cp = node(p)
        if ap is None and cp is None:
            # could be a text node or an empty element; text nodes are referenced as children of elements
            return None
        return None
    return b, d, top, s, plist, node

def render(path, outpath):
    b, d, top, s, plist, node = load(path)
    out = open(outpath, 'w', encoding='utf-8')
    def walk(p, ind):
        t, ap, cp = node(p)
        name = s(t)
        attrs = ''
        for a in plist(ap):
            n, v = struct.unpack_from('<II', b, a)
            attrs += ' %s=%s' % (s(n), quoteattr(s(v)))
        kids = plist(cp)
        # text-only element: a single child that has no attrs and no children = text
        if not kids:
            out.write('%s<%s%s/>\n' % (' ' * ind, name, attrs)); return
        if len(kids) == 1:
            kt, ka, kc = node(kids[0])
            if ka is None and kc is None:
                out.write('%s<%s%s>%s</%s>\n' % (' ' * ind, name, attrs, escape(s(kt)), name)); return
        out.write('%s<%s%s>\n' % (' ' * ind, name, attrs))
        for k in kids:
            kt, ka, kc = node(k)
            walk(k, ind + 1)
        out.write('%s</%s>\n' % (' ' * ind, name))
    walk(top, 0)
    out.close()

if __name__ == '__main__':
    render(sys.argv[1], sys.argv[2])
