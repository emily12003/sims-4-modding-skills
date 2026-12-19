"""Pack the rendered CAS pictures EA's way (JPEG + ALFA mask): build/casthumb/<piece>/ -> build/casthumb_packed/<piece>/<PARTID>_<GROUP>.jpg"""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from thumb_alfa import pack
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for piece in sys.argv[1:]:
    src = os.path.join(ROOT, 'build', 'casthumb', piece); out = os.path.join(ROOT, 'build', 'casthumb_packed', piece)
    os.makedirs(out, exist_ok=True)
    n = 0
    for rgb in sorted(glob.glob(os.path.join(src, '*_rgb.jpg'))):
        base = os.path.basename(rgb)[:-len('_rgb.jpg')]
        pack(rgb, os.path.join(src, base + '_alpha.png'), os.path.join(out, base + '.jpg')); n += 1
    print(piece, n, 'pictures')
