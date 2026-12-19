"""Dump every resource a CAS part references (meshes, textures) from SP49 to a folder."""
import sys, os, struct, pickle
sys.path.insert(0, os.path.dirname(__file__))
from dbpf import read_index, read_entry
from build_mod import casp_tgis
import config
CL = config.need(config.GAME, 'game_dir') + '/%s/ClientFullBuild0.package' % config.PACK
names = {}
idx = read_index(CL)
by_key = {(e['type'], e['group'], e['inst']): e for e in idx}
casps = {e['inst']: e for e in idx if e['type'] == 0x034AEECB}
out = sys.argv[1]
for want in sys.argv[2:]:
    inst = int(want, 0)
    d = read_entry(CL, casps[inst])
    nm = d[13:13 + d[12]].decode('utf-16-be')
    folder = os.path.join(out, '%X' % inst); os.makedirs(folder, exist_ok=True)
    open(os.path.join(folder, 'name.txt'), 'w').write(nm)
    open(os.path.join(folder, 'casp.bin'), 'wb').write(d)
    _, tgis = casp_tgis(d)
    open(os.path.join(folder, 'tgis.txt'), 'w').write('\n'.join('%02d %08X %08X %016X' % (i, t, g, ii) for i, (t, g, ii) in enumerate(tgis)))
    for i, (t, g, ii) in enumerate(tgis):
        e = by_key.get((t, g, ii))
        status = 'missing'
        if e:
            open(os.path.join(folder, '%02d_%08X.bin' % (i, t)), 'wb').write(read_entry(CL, e)); status = 'ok'
        print(nm, i, '%08X %08X %016X' % (t, g, ii), status)
