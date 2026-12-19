"""Job list for CAS catalog thumbnails: for every new CAS part of a design, its id, its crystal
texture (decoded from EA's LRLE to PNG, half size) and the thumbnail slots (groups) EA uses for
the part it was cloned from.  python -I tools/cas_thumb_jobs.py <design> [...]  ->  build/casthumb/jobs.json"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dbpf import read_index, read_entry
import build_mod as B
import lrle

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'build', 'casthumb')
T_CASTHUMB, T_LRLE, T_RLE = 0x3C1AF1F2, 0x2BC04EDF, 0x3453CF95
THUMBS = B.GAME + '/%s/thumbnails.package' % B.PACK
PIECE = {'solitaire': 'earrings', 'necklace': 'necklace', 'bracelet': 'bracelet', 'ring': 'ring'}
GEOMS = {'earrings': ['build/geom/lod0.geom'],
         'necklace': ['build/set_geom/necklace_neck_lod0.geom', 'build/set_geom/necklace_chest_lod0.geom'],
         'bracelet': ['build/set_geom/bracelet_main_lod0.geom'], 'ring': ['build/set_geom/ring_main_lod0.geom']}


def main(designs):
    os.makedirs(os.path.join(OUT, 'tex'), exist_ok=True)
    groups = {}
    for e in read_index(THUMBS):
        if e['type'] == T_CASTHUMB:
            groups.setdefault(e['inst'], []).append(e['group'])
    client = [(p, {(e['type'], e['inst']): e for e in read_index(p)}) for p in B.CLIENT_SOURCES]
    jobs = {}
    for d in designs:
        spec = B.DESIGNS[d]
        x = open(os.path.join(B.TUNING_DIR, spec['src_obj'][0] + '.xml'), encoding='utf-8').read()
        src_casps = sorted(set(int(v) for v in re.findall(r'<T n="cas_part">(\d+)</T>', x)))
        res = B.load_resources({(B.T_CASP, c) for c in src_casps})
        parts = []
        for c in src_casps:
            b = res[(B.T_CASP, c)][1]
            nm = B.casp_name(b)
            new = nm.replace(*spec['casp_rename'])
            if new == nm:
                continue                                  # EA's own part, keeps EA's thumbnails
            tex = [ii for t, g, ii in B.casp_tgis(b)[1] if t == T_RLE][0]
            png = os.path.join(OUT, 'tex', '%016X.png' % tex)
            if not os.path.exists(png):
                for path, by in client:
                    if (T_LRLE, tex) in by:
                        w, h, rgba = lrle.decode(read_entry(path, by[(T_LRLE, tex)]), level=1)
                        lrle.write_png(png, w, h, rgba)
                        break
                else:
                    raise SystemExit('no LRLE for %s' % nm)
            parts.append(dict(name=new, part_id=B.new_part_id(new), src=c, groups=sorted(groups.get(c, [])), tex=os.path.relpath(png, ROOT)))
        jobs[PIECE[d]] = dict(geoms=GEOMS[PIECE[d]], parts=parts)
        print(d, len(parts), 'parts; slots', sorted(set(tuple(p['groups']) for p in parts)), '; textures', len(set(p['tex'] for p in parts)))
        sys.stdout.flush()
    json.dump(jobs, open(os.path.join(OUT, 'jobs.json'), 'w'), indent=1)


if __name__ == '__main__':
    main(sys.argv[1:])
