"""Pull tuning instances (recipes, object tuning ...) out of a pack as readable XML.

A pack keeps all its tuning in one binary "combined tuning" resource (0x62E94D38) per
SimulationFullBuild / SimulationDeltaBuild package. This turns it into XML once
(cached in extracted/combined_<pack>_{delta,full}.xml), then writes each named instance with its
shared references (<r x=...>) filled in, to extracted/tuning/<name>.xml. The patch (Delta)
copy wins over the pack's original, as in the game.
python -I tools/extract_tuning.py <instance name> [...]
python -I tools/extract_tuning.py --list <text>      (names containing <text>)
python -I tools/extract_tuning.py --all <text>       (write every instance whose name contains <text>,
                                                      e.g. recipe_Gemology_Jewelry_ for all 48 price rungs)"""
import sys, os, copy
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
from dbpf import read_index, read_entry
import packedxml

GAME = config.need(config.GAME, 'game_dir')
OUT = os.path.join(config.ROOT, 'extracted')
SOURCES = [('delta', GAME + '/Delta/%s/SimulationDeltaBuild0.package' % config.PACK),
           ('full', GAME + '/%s/SimulationFullBuild0.package' % config.PACK)]
T_COMBINED = 0x62E94D38


def combined_xml(tag, path):
    xml = os.path.join(OUT, 'combined_%s_%s.xml' % (config.PACK, tag))
    if not os.path.exists(xml):
        if not os.path.exists(path):
            return None
        os.makedirs(OUT, exist_ok=True)
        entries = [e for e in read_index(path) if e['type'] == T_COMBINED]
        if not entries:
            return None
        binp = xml[:-4] + '.bin'
        open(binp, 'wb').write(read_entry(path, entries[0]))
        packedxml.render(binp, xml)
    return ET.parse(xml).getroot()


def instances(root):
    return {I.get('n'): I for R in root.findall('R') for I in R}


def resolve(e, merged):
    out = []
    for c in list(e):
        if c.tag == 'r':
            ref = copy.deepcopy(merged[c.get('x')])
            ref.attrib.pop('x', None)
            if c.get('n'):
                ref.set('n', c.get('n'))
            resolve(ref, merged)
            out.append(ref)
        else:
            resolve(c, merged)
            out.append(c)
    for c in list(e):
        e.remove(c)
    for c in out:
        e.append(c)


def main(args):
    roots = [(tag, r) for tag, r in ((t, combined_xml(t, p)) for t, p in SOURCES) if r is not None]
    if args and args[0] == '--list':
        names = sorted(set(n for _, r in roots for n in instances(r) if args[1].lower() in n.lower()))
        print('\n'.join(names))
        return
    if args and args[0] == '--all':
        args = sorted(set(n for _, r in roots for n in instances(r) if args[1].lower() in n.lower()))
    os.makedirs(os.path.join(OUT, 'tuning'), exist_ok=True)
    for name in args:
        for tag, root in roots:
            I = instances(root).get(name)
            if I is None:
                continue
            I = copy.deepcopy(I)
            resolve(I, {e.get('x'): e for e in root.find('g')})
            ET.indent(I)
            open(os.path.join(OUT, 'tuning', name + '.xml'), 'w', encoding='utf-8').write(
                '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(I, encoding='unicode'))
            print('wrote %s (from %s)' % (name, tag))
            break
        else:
            print('not found:', name)


if __name__ == '__main__':
    main(sys.argv[1:])
