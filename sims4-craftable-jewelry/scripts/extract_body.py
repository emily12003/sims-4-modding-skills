"""Extract EA's nude adult female body meshes (LOD0) for fitting, clip checks and CAS pictures.
Finds the CAS parts by name in the base game's client packages and saves the GEOM with the most
vertices each refers to.  python -I tools/extract_body.py  ->  extracted/body/<name>_lod0.geom
Names: yfTop_Nude, yfBottom_Nude, yfHead (y = young adult, f = female). Pass others to change."""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
from dbpf import read_index, read_entry
from build_mod import casp_name, casp_tgis, T_CASP, T_GEOM
from s4s_geom import read_geom

GAME = config.need(config.GAME, 'game_dir')
NAMES = sys.argv[1:] or ['yfTop_Nude', 'yfBottom_Nude', 'yfHead']
out = os.path.join(config.ROOT, 'extracted', 'body')
os.makedirs(out, exist_ok=True)
packs = sorted(glob.glob(GAME + '/Data/Client/ClientFullBuild*.package'))
geoms, parts = {}, {}
for p in packs:
    for e in read_index(p):
        if e['type'] == T_GEOM:
            geoms.setdefault((e['group'], e['inst']), (p, e))
        elif e['type'] == T_CASP and e['comp'] != 0xFFE0:
            parts.setdefault(e['inst'], (p, e))
found = {}
for inst, (p, e) in parts.items():
    b = read_entry(p, e)
    nm = casp_name(b)
    if nm in NAMES and nm not in found:
        found[nm] = b
for nm in NAMES:
    if nm not in found:
        print('not found:', nm); continue
    best = None
    for t, g, i in casp_tgis(found[nm])[1]:
        if t == T_GEOM and (g, i) in geoms:
            p, e = geoms[(g, i)]
            d = read_entry(p, e)
            n = len(read_geom(d).vertices)
            if best is None or n > best[0]:
                best = (n, d)
    open(os.path.join(out, nm + '_lod0.geom'), 'wb').write(best[1])
    print(nm, best[0], 'vertices')
