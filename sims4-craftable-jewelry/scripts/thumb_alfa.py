"""Pack picker thumbnails EA's way: a JFIF JPEG with an 'ALFA' APP0 segment holding an 8-bit
grey PNG mask (the game draws its own card where the mask is 0). Drops Blender's metadata.
python -I tools/thumb_alfa.py <dir with rgbN.jpg + alphaN.png> <out dir>  ->  thumbN.jpg"""
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pngio import read_png, write_png


def segments(d):
    assert d[:2] == b'\xff\xd8'
    i, out = 2, []
    while True:
        m = d[i + 1]
        if m == 0xDA:
            out.append((m, d[i:])); return out
        n = struct.unpack('>H', d[i + 2:i + 4])[0]
        out.append((m, d[i:i + 2 + n])); i += 2 + n


def pack(rgb_jpg, alpha_png, out_jpg):
    w, h, ch, rows = read_png(alpha_png)
    grey = bytes(r[x * ch] for r in rows for x in range(w))
    tmp = out_jpg + '.mask.png'
    png = write_png(tmp, w, h, 1, grey); os.remove(tmp)
    alfa = b'ALFA' + struct.pack('>I', len(png)) + png
    assert len(alfa) + 2 < 65536, 'mask too big for one segment'
    seg = b'\xff\xe0' + struct.pack('>H', len(alfa) + 2) + alfa
    parts = segments(open(rgb_jpg, 'rb').read())
    body = b''
    for m, s in parts:
        if m == 0xE0 and s[4:8] == b'JFIF':
            body += s + seg
        elif 0xE1 <= m <= 0xEF or m == 0xFE:
            continue                                   # EXIF / comments from Blender
        else:
            body += s
    assert seg in body, 'no JFIF header to follow'
    open(out_jpg, 'wb').write(b'\xff\xd8' + body)


if __name__ == '__main__':
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    for size in (1, 2, 3):
        pack(os.path.join(src, 'rgb%d.jpg' % size), os.path.join(src, 'alpha%d.png' % size), os.path.join(out, 'thumb%d.jpg' % size))
    print(out, 'ok')
