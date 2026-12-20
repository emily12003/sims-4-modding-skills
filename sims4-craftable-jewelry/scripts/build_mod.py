"""Build the Solitaire Drop jewelry mod package.

Each design clones one of EA's Crystal Creations (SP49) earring designs under new IDs:
recipe tuning + SimData, object tuning + SimData, object definition, catalog object,
the CAS parts the object maps crystals to, an English string table and (optionally)
new meshes and a picker thumbnail.

Read-only on the game install; writes only the output package.
"""
import os, re, struct, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dbpf import read_index, read_entry, write_package, fnv32, fnv64
from stbl import write_stbl
from simdata import Data

import config
import model_table as MT
GAME = config.need(config.GAME, 'game_dir')
PACK = config.PACK
SIM = GAME + '/%s/SimulationFullBuild0.package' % PACK
SIM_DELTA = GAME + '/Delta/%s/SimulationDeltaBuild0.package' % PACK   # patches override the pack's originals
SIM_SOURCES = [SIM_DELTA, SIM]
CLIENT_SOURCES = [GAME + '/Delta/%s/ClientDeltaBuild0.package' % PACK, GAME + '/%s/ClientFullBuild0.package' % PACK]
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TUNING_DIR = os.path.join(ROOT, 'extracted', 'tuning')

T_CASP, T_OBJDEF, T_COBJ, T_SIMDATA = 0x034AEECB, 0xC0DB5AE7, 0x319E4F1D, 0x545AC67A
T_RECIPE, T_OBJECT, T_STBL, T_GEOM, T_THUMB = 0xEB97F823, 0xB61DE6B4, 0x220557DA, 0x015A1849, 0x3C2A8647
T_CASTHUMB = 0x3C1AF1F2   # CAS catalog picture: instance = CAS part id, group = slot (1 = 100x100, 2 = 104x148, ...)
T_RMAP = 0xAC16FBEC
T_MODL, T_MLOD = 0x01661233, 0x01D10F34
T_FTPT, T_LITE = 0xD382BF57, 0x03B4C61D   # footprint, light: EA keys both by the model's instance
# Resource group rules (confirmed against ~200k installed CC resources and three in-game runs):
# the game looks up an object definition / catalog object / CAS part in group 0x80000000 when its id
# has the top bit set and in group 0 otherwise. Our ids must stay below 2**63 (jewelry data goes
# through signed 64-bit fields), so those resources go in group 0. Meshes are referenced by full key
# from the CAS part, so their group is free; they use the CC group.
CC_GROUP = 0x80000000
ID_GROUP = 0x00000000


def new_id(name):
    """64-bit id for a new resource, kept below 2**63: the game sends CAS part ids (and others)
    through signed 64-bit protobuf fields, which reject ids with the top bit set."""
    return fnv64(name, high_bit=False) & 0x7FFFFFFFFFFFFFFF


USED_PART_IDS = set()


def new_part_id(name):
    """CAS part id for crafted jewelry. EA saves the worn part in uint32 protobuf fields
    (PersistableJewelryComponent.current_cas_part and the jewelry tracker map), so the id must fit
    in 32 bits. EA's own 32-bit CAS part ids are sequential and stay below 0x00100000; this range
    (0x7E000000-0x7EFFFFFF) is far above them and below the signed 32-bit limit."""
    return 0x7E000000 | (fnv32(name) & 0x00FFFFFF)


def load_client(type_, group, inst):
    for path in CLIENT_SOURCES:
        if not os.path.exists(path):
            continue
        for e in read_index(path):
            if e['type'] == type_ and e['group'] == group and e['inst'] == inst and e['comp'] != 0xFFE0:
                return read_entry(path, e)
    raise KeyError('%08X:%08X:%016X not found in the pack' % (type_, group, inst))


def make_region_map(ea_rmap, ea_key, new_inst, key_map):
    """Copy EA's region map with a new instance, pointing its mesh links at our meshes.
    The region map lists which GEOMs belong to the part; meshes not listed are not drawn."""
    b = ea_rmap
    old_head = struct.pack('<QII', ea_key[2], ea_key[0], ea_key[1])
    assert b.count(old_head) == 1, 'region map header key not found'
    b = b.replace(old_head, struct.pack('<QII', new_inst, ea_key[0], ea_key[1]))
    for (t, g, i), (nt, ng, ni) in key_map.items():
        old = struct.pack('<QII', i, t, g)
        assert b.count(old) == 1, 'mesh %016X:%08X not listed in the region map' % (i, g)
        b = b.replace(old, struct.pack('<QII', ni, nt, ng))
    return b

# Unique per mod (feeds the string table key). Change it for every new mod.
MOD_KEY = 'SolitaireDrop'

# Each design: src_* = EA's design to clone (the look); ea_tier = rung of EA's price ladder
# (1 Basic ... 12 Plumbob) that sets price, crafting fee, crystal value multipliers and unlock
# level, chosen from the piece's complexity (SKILL.md section 5). Optional exact overrides:
# retail_price, crafting_fee, skill_level (None = from the start, for the pipeline test only).
# display / desc: what the player reads; name only what the game really shows (SKILL.md section 6).
DESIGNS = {
    # Pipeline test: EA's Basic Earrings look, new recipe/object/CAS part ids.
    'test': dict(
        key='SolitaireDropTest',
        src_recipe=('recipe_Gemology_Jewelry_Earring_1', 355273),
        src_obj=('gemologyTable_CraftedJewelry_Earrings_Basic', 359271),
        src_def=388974,
        recipe_name='recipe_Gemology_Jewelry_Earring_SolitaireDropTest',
        obj_name='gemologyTable_CraftedJewelry_Earrings_SolitaireDropTest',
        def_name='craftEarrings_SolitaireDropTest',
        casp_rename=('SP49CraftedBasic', 'SolitaireDropTest'),
        display='Solitaire Drop (Pipeline Test)',
        desc='Test design from the Solitaire Drop mod. It looks like Basic Earrings on purpose: if you can craft and wear this, the mod is loading correctly.',
        skill_level=None,   # pipeline test only: unlocked from the start. Never ship this
    ),
    # The real design: Delicate earrings' per-crystal textures on the new lever-back solitaire mesh.
    'solitaire': dict(
        key='SolitaireDrop',
        src_recipe=('recipe_Gemology_Jewelry_Earring_4', 355276),
        src_obj=('gemologyTable_CraftedJewelry_Earrings', 355108),
        src_def=376799,
        recipe_name='recipe_Gemology_Jewelry_Earring_SolitaireDrop',
        obj_name='gemologyTable_CraftedJewelry_Earrings_SolitaireDrop',
        def_name='craftEarrings_SolitaireDrop',
        casp_rename=('SP49CraftedDelicate', 'SolitaireDrop'),
        display='Solitaire Drop Earrings',
        desc='A single oval crystal in four prongs, swinging from a little huggie hoop. Classic, simple and always in style.',
        ea_tier=5,   # SKILL.md section 5: skill 3, 235 retail, 100 to craft (claw setting, hinged hoop, swinging drop)
        geoms=os.path.join(ROOT, 'build', 'geom'),
        thumbs=os.path.join(ROOT, 'build', 'thumb_stand'),
        cas_thumbs=os.path.join(ROOT, 'build', 'casthumb_packed', 'earrings'),
        model=os.path.join(ROOT, 'build', 'model'),
    ),
    # The rest of the Solitaire set, each cloned from EA's Delicate piece of the same kind.
    'necklace': dict(
        key='SolitaireDropNecklace',
        src_recipe=('recipe_Gemology_Jewelry_Necklace_4', 355289),
        src_obj=('gemologyTable_CraftedJewelry_Necklace', 354182),
        src_def=376808,
        recipe_name='recipe_Gemology_Jewelry_Necklace_SolitaireDrop',
        obj_name='gemologyTable_CraftedJewelry_Necklace_SolitaireDrop',
        def_name='craftNecklace_SolitaireDrop',
        casp_rename=('SP49CraftedDelicate', 'SolitaireDrop'),
        display='Solitaire Drop Necklace',
        desc='A fine cable chain with a single oval crystal in four prongs, hanging from a little bail. Matches the Solitaire Drop earrings.',
        ea_tier=5,   # skill 3: claw-set stone on a bail and a fine cable chain
        geom_manifest=(os.path.join(ROOT, 'build', 'set_geom'), 'necklace'),
        thumbs=os.path.join(ROOT, 'build', 'thumb_necklace'),
        cas_thumbs=os.path.join(ROOT, 'build', 'casthumb_packed', 'necklace'),
        model=os.path.join(ROOT, 'build', 'model_necklace'),
    ),
    'bracelet': dict(
        key='SolitaireDropBracelet',
        src_recipe=('recipe_Gemology_Jewelry_Bracelet_4', 355265),
        src_obj=('gemologyTable_CraftedJewelry_Bracelet', 355106),
        src_def=376790,
        recipe_name='recipe_Gemology_Jewelry_Bracelet_SolitaireDrop',
        obj_name='gemologyTable_CraftedJewelry_Bracelet_SolitaireDrop',
        def_name='craftBracelet_SolitaireDrop',
        casp_rename=('SP49CraftedDelicate', 'SolitaireDrop'),
        display='Solitaire Drop Bracelet',
        desc='A fine cable chain with an oval crystal on top of the wrist and two small accent stones. Matches the Solitaire Drop earrings.',
        ea_tier=6,   # skill 4: three set stones on a chain
        geom_manifest=(os.path.join(ROOT, 'build', 'set_geom'), 'bracelet'),
        thumbs=os.path.join(ROOT, 'build', 'thumb_bracelet'),
        cas_thumbs=os.path.join(ROOT, 'build', 'casthumb_packed', 'bracelet'),
        model=os.path.join(ROOT, 'build', 'model_bracelet'),
    ),
    'ring': dict(
        key='SolitaireDropRing',
        src_recipe=('recipe_Gemology_Jewelry_Ring_4', 355301),
        src_obj=('gemologyTable_CraftedJewelry_Ring', 355107),
        src_def=376792,
        recipe_name='recipe_Gemology_Jewelry_Ring_SolitaireDrop',
        obj_name='gemologyTable_CraftedJewelry_Ring_SolitaireDrop',
        def_name='craftRing_SolitaireDrop',
        casp_rename=('SP49CraftedDelicate', 'SolitaireDrop'),
        display='Solitaire Drop Ring',
        desc='A slim band with a single oval crystal held high in four prongs. Matches the Solitaire Drop earrings.',
        ea_tier=5,   # skill 3: one stone raised in a four-claw setting on a slim band
        geom_manifest=(os.path.join(ROOT, 'build', 'set_geom'), 'ring'),
        thumbs=os.path.join(ROOT, 'build', 'thumb_ring'),
        cas_thumbs=os.path.join(ROOT, 'build', 'casthumb_packed', 'ring'),
        model=os.path.join(ROOT, 'build', 'model_ring'),
    ),
}


# ------------------------------------------------------------------ small binary helpers
def lp_str(b, pos):
    n = struct.unpack_from('<I', b, pos)[0]
    return n, b[pos + 4:pos + 4 + n]


def patch_objdef(b, src_tuning_id, def_name, obj_name, obj_id):
    """Rename definition + tuning name, set tuning id; shift the property table offsets."""
    ver, table = struct.unpack_from('<HI', b, 0)
    n1, _ = lp_str(b, 6)
    p2 = 6 + 4 + n1
    n2, _ = lp_str(b, p2)
    p_after = p2 + 4 + n2
    assert struct.unpack_from('<Q', b, p_after)[0] == src_tuning_id
    new = bytearray(b[:6])
    new += struct.pack('<I', len(def_name)) + def_name.encode()
    new += struct.pack('<I', len(obj_name)) + obj_name.encode()
    new += struct.pack('<Q', obj_id)
    new += b[p_after + 8:]
    d1 = len(def_name) - n1
    d2 = d1 + len(obj_name) - n2

    def shift(o):
        if o >= p_after: return o + d2
        if o >= p2: return o + d1
        return o
    ntable = shift(table)
    struct.pack_into('<I', new, 2, ntable)
    cnt = struct.unpack_from('<H', new, ntable)[0]
    for i in range(cnt):
        p = ntable + 2 + i * 8
        h, o = struct.unpack_from('<II', new, p)
        struct.pack_into('<I', new, p + 4, shift(o))
    return bytes(new)


def patch_cobj(b, name_key, desc_key):
    b = bytearray(b)
    struct.pack_into('<II', b, 8, name_key, desc_key)
    return bytes(b)


def casp_name(b):
    return b[13:13 + b[12]].decode('utf-16-be')


def casp_tgis(b):
    tgi_off = struct.unpack_from('<I', b, 4)[0] + 8
    n = b[tgi_off]
    out = []
    for i in range(n):
        inst, g, t = struct.unpack_from('<QII', b, tgi_off + 1 + 16 * i)
        out.append((t, g, inst))
    return tgi_off, out


def patch_casp(b, src_id, new_id, new_name, tgi_replace=None):
    """Rename the CAS part, point self-references at the new id, optionally swap TGIs."""
    ver, tgi_rel, presets = struct.unpack_from('<III', b, 0)
    assert presets == 0
    ln = b[12]; assert ln < 0x80
    name_end = 13 + ln
    newname = new_name.encode('utf-16-be')
    assert len(newname) < 0x80
    body = bytearray(b[:12]) + bytes([len(newname)]) + newname + b[name_end:]
    delta = len(newname) - ln
    struct.pack_into('<I', body, 4, tgi_rel + delta)
    pid_pos = 13 + len(newname) + 4 + 2   # propertyID after sortPriority(f32) + secondarySortIndex(u16)
    struct.pack_into('<I', body, pid_pos, fnv32(new_name))
    tgi_off = tgi_rel + delta + 8
    head = bytes(body[:tgi_off]).replace(struct.pack('<Q', src_id), struct.pack('<Q', new_id))
    body = bytearray(head) + body[tgi_off:]
    if tgi_replace:
        n = body[tgi_off]
        for i in range(n):
            p = tgi_off + 1 + 16 * i
            inst, g, t = struct.unpack_from('<QII', body, p)
            if (t, g, inst) in tgi_replace:
                nt, ng, ni = tgi_replace[(t, g, inst)]
                struct.pack_into('<QII', body, p, ni, ng, nt)
    return bytes(body)


def clear_shadow(b):
    """Empty the CAS part's shadow slot. EA's shadow texture darkens the skin where EA's own
    piece lies (a necklace's chain and pendant), so on a new mesh it draws a stray shadow. The
    slot is the byte after the diffuse index, in the run [diffuse][shadow][composition][region
    map] just before the TGI table (how far before depends on the CASP version, so it is found
    by the TGI types). EA's earrings already leave it at 0 (no shadow)."""
    b = bytearray(b)
    tgi_off, tg = casp_tgis(bytes(b))
    T_TEX = 0x3453CF95
    def is_(i, t): return i < len(tg) and tg[i][0] == t
    hits = [p for p in range(tgi_off - 24, tgi_off - 3)
            if is_(b[p], T_TEX) and (b[p + 1] == 0 or is_(b[p + 1], T_TEX)) and is_(b[p + 3], T_RMAP)]
    assert len(hits) == 1, 'unexpected CASP layout'
    b[hits[0] + 1] = 0
    return bytes(b)


def patch_simdata(b, old_name, new_name, name_key_pair=None):
    tail = old_name.encode() + b'\0'
    assert b.endswith(tail), 'table name is not the last string'
    b = bytearray(b[:-len(tail)] + new_name.encode() + b'\0')
    if name_key_pair:
        old_key, new_key = name_key_pair
        d = Data(bytes(b))
        row = d.tables[0]['rows']
        assert struct.unpack_from('<I', b, row + 24)[0] == old_key
        struct.pack_into('<I', b, row + 24, new_key)
    return bytes(b)


# ------------------------------------------------------------------ the build
def load_resources(keys):
    out = {}
    for path in SIM_SOURCES:
        if not os.path.exists(path):
            continue
        for e in read_index(path):
            k = (e['type'], e['inst'])
            if k in keys and k not in out and e['comp'] != 0xFFE0:
                out[k] = (e['group'], read_entry(path, e))
    missing = keys - set(out)
    assert not missing, missing
    return out


def build_design(spec):
    res = []
    key = spec['key']
    src_recipe_name, src_recipe_id = spec['src_recipe']
    if spec.get('ea_tier'):
        # Price, crafting fee, crystal value multipliers and unlock level come from EA's recipe
        # at that rung of the ladder (1 = Basic ... 12 = Plumbob); the look still comes from
        # src_obj/src_def. See SKILL.md "Price and unlock level".
        src_recipe_name = re.sub(r'_\d+$', '_%d' % spec['ea_tier'], src_recipe_name)
        src_recipe_id = int(re.search(r' s="(\d+)"', open(os.path.join(TUNING_DIR, src_recipe_name + '.xml'), encoding='utf-8').read()).group(1))
    src_obj_name, src_obj_id = spec['src_obj']
    recipe_id, obj_id, def_id = new_id(spec['recipe_name']), new_id(spec['obj_name']), new_id(spec['def_name'])
    name_key, desc_key = fnv32(key + ':name'), fnv32(key + ':desc')

    recipe_xml = open(os.path.join(TUNING_DIR, src_recipe_name + '.xml'), encoding='utf-8').read()
    obj_xml = open(os.path.join(TUNING_DIR, src_obj_name + '.xml'), encoding='utf-8').read()
    m_name = re.search(r'<T n="name">0x([0-9A-Fa-f]{1,8})</T>', recipe_xml)   # EA drops leading zeros
    src_name_key = int(m_name.group(1), 16)
    src_casps = sorted(set(int(x) for x in re.findall(r'<T n="cas_part">(\d+)</T>', obj_xml)))

    wanted = {(T_SIMDATA, src_recipe_id), (T_SIMDATA, src_obj_id), (T_OBJDEF, spec['src_def']), (T_COBJ, spec['src_def'])}
    wanted |= {(T_CASP, c) for c in src_casps}
    src = load_resources(wanted)

    # --- recipe
    x = recipe_xml.replace('n="%s" s="%d"' % (src_recipe_name, src_recipe_id), 'n="%s" s="%d"' % (spec['recipe_name'], recipe_id))
    assert len(re.findall(r'<T n="definition">\d+</T>', x)) == 1
    x = re.sub(r'<T n="definition">\d+</T>', '<T n="definition">%d</T>' % def_id, x)
    if spec.get('retail_price') is not None:
        assert x.count('<T n="_retail_price">') == 1
        x = re.sub(r'<T n="_retail_price">\d+</T>', '<T n="_retail_price">%d</T>' % spec['retail_price'], x)
    if spec.get('crafting_fee') is not None:
        assert x.count('<T n="flat_fee">') == 1
        x = re.sub(r'<T n="flat_fee">\d+</T>', '<T n="flat_fee">%d</T>' % spec['crafting_fee'], x)
    assert x.count(m_name.group(0)) == 1
    x = x.replace(m_name.group(0), '<T n="name">0x%08X</T>' % name_key)
    # unlock level: the recipe's own skill_test block is the last one in the file
    m = list(re.finditer(r'  <V t="enabled" n="skill_test">.*?\n  </V>\n', x, re.S))[-1]
    if 'skill_level' not in spec:
        block = m.group(0)   # keep the tier's own unlock level
    elif spec['skill_level'] is None:
        block = '  <V t="enabled" n="skill_test">\n    <U n="enabled">\n      <T n="skill">350972</T>\n    </U>\n  </V>\n'
    else:
        block = ('  <V t="enabled" n="skill_test">\n    <U n="enabled">\n      <T n="skill">350972</T>\n'
                 '      <V n="skill_range" t="interval">\n        <U n="interval">\n          <U n="skill_interval">\n'
                 '            <T n="lower_bound">%d</T>\n          </U>\n        </U>\n      </V>\n    </U>\n  </V>\n') % spec['skill_level']
    x = x[:m.start()] + block + x[m.end():]
    res.append((T_RECIPE, 0, recipe_id, x.encode('utf-8')))
    g, sd = src[(T_SIMDATA, src_recipe_id)]
    sd = patch_simdata(sd, src_recipe_name, spec['recipe_name'], (src_name_key, name_key))
    if spec.get('retail_price') is not None:
        # the recipe SimData repeats _retail_price (UINT32 at the row's start); the picker reads it
        b = bytearray(sd); d = Data(bytes(b)); row = d.tables[0]['rows']
        col = [c for c in d.schemas[d.tables[0]['schema']]['cols'] if c['name'] == '_retail_price'][0]
        struct.pack_into('<I', b, row + col['offset'], spec['retail_price']); sd = bytes(b)
    res.append((T_SIMDATA, g, recipe_id, sd))

    # --- CAS parts (one per source part; meshes swapped when we have our own)
    tgi_replace = None
    geom_res = []
    if spec.get('geoms') or spec.get('geom_manifest'):
        any_casp = src[(T_CASP, src_casps[0])][1]
        _, tg = casp_tgis(any_casp)
        if spec.get('geom_manifest'):
            # set pieces: {EA GEOM key: our file}; EA meshes not listed (e.g. the necklace's
            # hidden helper box) stay EA's own
            folder, piece = spec['geom_manifest']
            man = json.load(open(os.path.join(folder, 'manifest.json')))[piece]
            files = {tuple(int(x, 16) for x in k.split(':')): os.path.join(folder, f) for k, f in man.items()}
            assert all(k in tg for k in files), 'manifest names a mesh the CAS part does not use'
            geom_list = [(k, files[k], '%s:geom:%08X' % (key, k[1])) for k in tg if k in files]
        else:
            geom_keys = [k for k in tg if k[0] == T_GEOM]
            assert len(geom_keys) == 4
            geom_list = [(k, os.path.join(spec['geoms'], 'lod%d.geom' % lod), '%s:geom:lod%d' % (key, lod)) for lod, k in enumerate(geom_keys)]
        tgi_replace = {}
        for k, f, id_name in geom_list:
            new_key = (T_GEOM, CC_GROUP, new_id(id_name))
            tgi_replace[k] = new_key
            geom_res.append((T_GEOM, CC_GROUP, new_key[2], open(f, 'rb').read()))
        rmap_keys = [k for k in tg if k[0] == T_RMAP]
        assert len(rmap_keys) == 1
        ea_rmap_key = rmap_keys[0]
        rmap_inst = new_id('%s:regionmap' % key)
        rmap = make_region_map(load_client(*ea_rmap_key), ea_rmap_key, rmap_inst, dict(tgi_replace))
        tgi_replace[ea_rmap_key] = (T_RMAP, ea_rmap_key[1], rmap_inst)
        geom_res.append((T_RMAP, ea_rmap_key[1], rmap_inst, rmap))
    casp_map = {}
    for c in src_casps:
        _, b = src[(T_CASP, c)]
        nm = casp_name(b)
        new_name = nm.replace(*spec['casp_rename'])
        if new_name == nm:
            # shared EA part (e.g. the botched-craft earring): keep using EA's own
            casp_map[c] = c
            continue
        part_id = new_part_id(new_name)
        assert part_id not in casp_map.values() and part_id not in USED_PART_IDS, 'CAS part id clash: %s' % new_name
        USED_PART_IDS.add(part_id)
        casp_map[c] = part_id
        if tgi_replace:
            _, tg = casp_tgis(b)
            assert all(k in tg for k in tgi_replace), 'CAS part %s uses different meshes' % nm
        nb = patch_casp(b, c, part_id, new_name, tgi_replace)
        if tgi_replace:
            nb = clear_shadow(nb)   # our own meshes: EA's skin shadow no longer fits (SKILL.md section 4)
        res.append((T_CASP, ID_GROUP, part_id, nb))
        if spec.get('cas_thumbs'):
            pics = [f for f in os.listdir(spec['cas_thumbs']) if f.startswith('%08X_' % part_id)] if os.path.isdir(spec['cas_thumbs']) else []
            assert pics, 'no CAS catalog pictures for %s' % new_name
            for f in pics:
                res.append((T_CASTHUMB, int(f.split('_')[1].split('.')[0], 16), part_id, open(os.path.join(spec['cas_thumbs'], f), 'rb').read()))
    res += geom_res

    # --- object tuning
    x = obj_xml.replace('n="%s" s="%d"' % (src_obj_name, src_obj_id), 'n="%s" s="%d"' % (spec['obj_name'], obj_id))
    x = re.sub(r'<T n="cas_part">(\d+)</T>', lambda mm: '<T n="cas_part">%d</T>' % casp_map[int(mm.group(1))], x)
    res.append((T_OBJECT, 0, obj_id, x.encode('utf-8')))
    g, sd = src[(T_SIMDATA, src_obj_id)]
    res.append((T_SIMDATA, g, obj_id, patch_simdata(sd, src_obj_name, spec['obj_name'])))

    # --- definition + catalog
    res.append((T_OBJDEF, ID_GROUP, def_id, patch_objdef(src[(T_OBJDEF, spec['src_def'])][1], src_obj_id, spec['def_name'], spec['obj_name'], obj_id)))
    res.append((T_COBJ, ID_GROUP, def_id, patch_cobj(src[(T_COBJ, spec['src_def'])][1], name_key, desc_key)))

    # --- display model (built by tools/stand_model.py): new MODL + LOD0/LOD1 MLODs; shadows stay EA's
    if spec.get('model'):
        k = len(res) - 2
        t_, g_, i_, objd = res[k]
        assert t_ == T_OBJDEF
        old_modl = None
        for pos in range(0, len(objd) - 15):
            hi, lo, t, g = struct.unpack_from('<IIII', objd, pos)
            if t == T_MODL and g == 0:
                old_modl = (hi << 32) | lo
                break
        assert old_modl, 'no model key in the object definition'
        new_modl = new_id('%s:model' % key)
        old_ref = struct.pack('<IIII', old_modl >> 32, old_modl & 0xFFFFFFFF, T_MODL, 0)
        assert objd.count(old_ref) == 1
        res[k] = (t_, g_, i_, objd.replace(old_ref, struct.pack('<IIII', new_modl >> 32, new_modl & 0xFFFFFFFF, T_MODL, 0)))
        modl = open(os.path.join(spec['model'], 'modl.bin'), 'rb').read()
        for t, g in ((T_MODL, 0), (T_MLOD, 0), (T_MLOD, 1)):
            old = struct.pack('<QII', old_modl, t, g)
            assert modl.count(old) == 1, 'MODL does not reference %08X:%08X' % (t, g)
            modl = modl.replace(old, struct.pack('<QII', new_modl, t, g))
        res.append((T_MODL, 0, new_modl, modl))
        for g in (0, 1):
            res.append((T_MLOD, g, new_modl, open(os.path.join(spec['model'], 'mlod%d.bin' % g), 'rb').read()))
        # Footprint and light: EA ships both under the model's own instance, and the definition's
        # footprint key points there too. Mirror that: copy both, re-keyed (the RCOL chunk key
        # inside holds the instance too).
        for t in (T_FTPT, T_LITE):
            b = load_client(t, 0, old_modl)
            old_k = struct.pack('<Q', old_modl)
            assert b.count(old_k) == 1, '%08X does not hold its instance once' % t
            res.append((t, 0, new_modl, b.replace(old_k, struct.pack('<Q', new_modl))))
        t_, g_, i_, objd = res[k]
        old_fp = struct.pack('<IIII', old_modl >> 32, old_modl & 0xFFFFFFFF, T_FTPT, 0)
        assert objd.count(old_fp) == 1, 'the definition does not use the footprint keyed by its model'
        res[k] = (t_, g_, i_, objd.replace(old_fp, struct.pack('<IIII', new_modl >> 32, new_modl & 0xFFFFFFFF, T_FTPT, 0)))
        # Model table: the box the game frames its own icons with (crafted pieces' inventory icons).
        # Without an entry for our model ID the piece is drawn as a speck. One table per model, like
        # EA's expansion packs; the box comes from our LOD 0 (matches EA's table for all 89 SP49 models).
        ea_entry = None   # EA's entry, for the fields besides the box: per-model table or the pack's
        for g, i in ((0, old_modl), (0x5A, 0), (0, 0)):
            try:
                ea_entry = MT.entries(load_client(MT.T_MTBL, g, i)).get(old_modl)
            except KeyError:
                continue
            if ea_entry:
                break
        mlod0 = open(os.path.join(spec['model'], 'mlod0.bin'), 'rb').read()
        res.append((MT.T_MTBL, 0, new_modl, MT.table_for(new_modl, mlod0, ea_entry)))

    # --- thumbnails (JPEG, 3 sizes; group = low 28 bits of instance << 4 | size)
    if spec.get('thumbs') and os.path.isdir(spec['thumbs']):
        for size in (1, 2, 3):
            f = os.path.join(spec['thumbs'], 'thumb%d.jpg' % size)
            if os.path.exists(f):
                grp = (((def_id & 0x0FFFFFFF) << 4) | size) & 0xFFFFFFFF
                res.append((T_THUMB, grp, def_id, open(f, 'rb').read()))

    strings = {name_key: spec['display'], desc_key: spec['desc']}
    ids = dict(recipe_id=recipe_id, obj_id=obj_id, def_id=def_id, casps=len(casp_map))
    return res, strings, ids


def build(out_path, design_names):
    res, strings, report = [], {}, {}
    for n in design_names:
        r, s, ids = build_design(DESIGNS[n])
        res += r; strings.update(s); report[n] = ids
    # one string table per mod: a key shared with another mod makes one overwrite the other's names
    stbl_inst = fnv64(MOD_KEY + 'Mod:stbl', high_bit=False) & 0x00FFFFFFFFFFFFFF  # top byte 00 = English
    res.append((T_STBL, 0x80000000, stbl_inst, write_stbl(strings)))
    keys = [(t, g, i) for t, g, i, _ in res]
    assert len(keys) == len(set(keys)), 'duplicate resource keys'
    write_package(out_path, res)
    return report, len(res)


if __name__ == '__main__':
    out = sys.argv[1]
    names = sys.argv[2:] or ['solitaire', 'necklace', 'bracelet', 'ring']
    report, n = build(out, names)
    print('%d resources' % n)
    print(json.dumps({k: {kk: (hex(vv) if isinstance(vv, int) and vv > 1000 else vv) for kk, vv in v.items()} for k, v in report.items()}, indent=1))
