# File formats you will touch

Everything here was checked against Crystal Creations (SP49) files and a working mod. Offsets
are in bytes, little-endian unless noted. The scripts named in brackets read or write each format.

## Contents
1. Packages and IDs
2. CAS part (CASP)
3. Region map
4. GEOM (worn mesh)
5. RCOL, MODL, MLOD, VBUF, IBUF (display object model)
6. Object definition (OBJD) and catalog object (COBJ)
7. SimData and tuning
8. String table (STBL)
9. Textures: LRLE, RLE2/RLES, EA "DST" DDS
10. Thumbnails (picker, inventory, CAS)

## 1. Packages and IDs  [dbpf.py]

- `.package` = DBPF 2.1. Index entries: type, group, instance (64-bit), offset, sizes,
  compression (0x5A42 zlib, 0xFFFF RefPack, 0x0000 none, 0xFFE0 deleted record — skip these).
- Read the **Delta** package first (`<game>/Delta/SP49/...DeltaBuild0.package`): patches
  override the pack's originals.
- Visible assets (CASPs, meshes, textures, models) are in `ClientFullBuild0`; tuning, SimData,
  OBJD/COBJ in `SimulationFullBuild0` (and the Simulation preload); thumbnails in
  `SP49/thumbnails.package`; the body meshes in the base game `Data/Client/ClientFullBuild0`.
- New instance IDs: FNV-64 of a unique name, then **clear bit 63**. Jewellery IDs pass through
  signed 64-bit protobuf fields, and an ID with the top bit set breaks saving.
- Group rule: the game looks up an OBJD, COBJ or CASP in group 0x80000000 when the ID has the
  top bit set and in group 0 otherwise. With bit 63 cleared, put them in **group 0**. Meshes are
  referenced by full key, so they can use 0x80000000.
- **CAS part IDs for crafted jewellery must fit in 32 bits**: the jewellery component saves the
  worn part in uint32 fields. Use `0x7E000000 | (fnv32(name) & 0x00FFFFFF)` (EA's own are below
  0x00100000), and check for clashes across the whole mod.

| Resource | Type |
|---|---|
| CASP | 0x034AEECB |
| GEOM | 0x015A1849 |
| Region map | 0xAC16FBEC |
| OBJD | 0xC0DB5AE7 |
| COBJ | 0x319E4F1D |
| MODL / MLOD | 0x01661233 / 0x01D10F34 |
| Object tuning / recipe tuning | 0xB61DE6B4 / 0xEB97F823 |
| SimData | 0x545AC67A |
| Combined tuning | 0x62E94D38 |
| STBL | 0x220557DA |
| Object thumbnail / CAS thumbnail | 0x3C2A8647 / 0x3C1AF1F2 |
| LRLE / RLE2 / RLES / DDS | 0x2BC04EDF / 0x3453CF95 / 0xBA856C78 / 0x00B2D882 |

## 2. CAS part  [build_mod.py: casp_name, casp_tgis, patch_casp]

- u32 version, u32 offset of the TGI table (relative, add 8), u32 preset count (0 here).
- Byte 12: name length in bytes; then the name in **UTF-16 big-endian**.
- After the name: f32 sort priority, u16 secondary sort index, **u32 property ID = fnv32(name)**.
- The TGI table: u8 count, then entries of (u64 instance, u32 group, u32 type) — note the order.
  The CASP refers to meshes, region map and textures by index into this table.
- Cloning: rename, write the new property ID, replace the source part's own ID wherever it
  appears in the header, swap the GEOM and region-map keys for yours, add 2 bytes per added name
  character to the TGI offset.
- **Textures are not where they look**: the first TGI entry typed 0x3453CF95 is the diffuse but
  is really stored as **LRLE 0x2BC04EDF** with the same instance. The other 0x3453CF95 entries
  are a shadow map (DXT5 RLE2, in the **body's** UV space: it darkens the skin under EA's
  piece) and a mask (L8). Leave the textures as EA's, but empty the shadow slot when the
  meshes are yours.
- Texture slots sit as one run of TGI indices just before the TGI table:
  `[diffuse][shadow][composition method][region map][override count][normal][specular]`.
  The run's distance from the table differs by CASP version (the patched copies in `Delta/`
  have one more trailing byte), so find it by the TGI types, as `clear_shadow` does. Necklace,
  bracelet and ring parts have a shadow; earrings have 0 there (no shadow).
- Each crystal colour is a separate CASP (27 per jewellery type) sharing the meshes.

## 3. Region map  [build_mod.py: make_region_map]

Data starts at byte 44 of the resource (after the RCOL header). u32 version (1), u32 entry
count, then per entry: u32 region, f32 layer, u8 is-replacement, u32 key count, keys as
(u64 instance, u32 type, u32 group). Each region the piece covers must list **all** your LOD
meshes for that region, or the piece disappears in outfits that use the region. The necklace
uses region 13 (neck) and 14 (chest) and keeps EA's tiny 24-vertex helper box in region 19.

## 4. GEOM  [s4s_geom.py (Sims 4 Studio add-on), geom_export.py, set_geom_export.py]

Read and write with Sims 4 Studio's Blender add-on (`s4studio.cas.geometry.BodyGeometry`),
loaded outside Blender with `bpy` stubbed. Keep EA's vertex layout (`keep_declarations`) and
copy, for every new vertex, the **bone indices/weights, extra UV channels and colour from the
nearest template vertex**, so the piece follows the body. Recompute tangents. The add-on leaves
two RCOL header bytes (4 and 28) stale: zero them. 4 LODs per mesh; EA's LOD0 for this jewellery
is a few hundred to ~1,500 vertices.

Coordinates: Y up, +x = the Sim's left, +z = front, metres. Blender: `(x, y, z) -> (x, -z, y)`.

## 5. RCOL, MODL, MLOD, VBUF, IBUF  [stand_model.py, display_model.py, mlod_json.py]

- **RCOL container**: u32 version, u32 public-chunk count, u32 0, u32 external-key count,
  u32 chunk count; chunk keys (u64 instance, u32 type, u32 group); external keys; then
  (offset, size) per chunk. References inside: `0x0000000n` = public chunk n-1,
  `0x1000000n` = private chunk (public count + n-1), `0x3000000n` = external key n-1.
- **MODL**: 'MODL', u32 version (0x300), u32 LOD count, 6 f32 bounds, extra-bounds count,
  fade type, custom fade distance, then 20-byte LOD entries (ref, flags, LOD id, min distance,
  max distance). EA's display stands have **three visible LODs**: id 0 (external MLOD group 0),
  id 1 (external MLOD group 1), id 2 (**an MLOD inside the MODL itself**), plus shadow LODs
  0x10000+ (external, can stay EA's). Change all three visible ones.
- **MLOD**: 'MLOD', version, mesh count; each mesh is u32 size then fields: name, material ref,
  vertex-format ref, **vertex buffer ref (+16), index buffer ref (+20)**, primitive type/flags,
  **stream offset in bytes (+28)**, start vertex (+32), **start index (+36)**, min vertex index,
  **vertex count (+44)**, **primitive count (+48)**, **bounds 6 f32 (+52)**, then skin ref etc.
  Meshes often **share** one vertex and index buffer: the stand body follows the jewellery
  mesh. When you change mesh 0's size, shift the stream offset and start index of the meshes
  after it, and update mesh 0's counts and bounds, and keep them exact.
- **VBUF**: 16-byte header (magic, version, flags, **swizzle-info ref at +12**), then vertices.
  Write vertices with the add-on's `VertexBuffer.Buffer.write_vertices` (it handles the packed
  int16 positions and UV scales).
- **Swizzle info**: u32 segment count, then per mesh in the buffer: u32 vertex size, u32 vertex
  count, u32 byte offset, then one u32 swizzle command per 4 bytes of vertex. Update mesh 0's
  count and move the later segments' offsets.
- **IBUF**: 16-byte header, flags at +8 = 1 means **differenced** 16-bit indices (each stored
  value is the difference from the previous index). Keep the trailing indices of the shared
  meshes unchanged.
- After writing, **read every mesh back** with the add-on and compare: one wrong offset and the
  stand vanishes or explodes in game.

## 6. OBJD and COBJ  [build_mod.py: patch_objdef, patch_cobj]

- **OBJD**: u16 version, u32 property-table offset, then length-prefixed definition name,
  length-prefixed tuning name, u64 tuning ID, then the rest. Renaming shifts the property table:
  fix the table offset and every property offset after the names. The MODL key is inside as
  (u32 instance high, u32 instance low, u32 type, u32 group): replace EA's MODL instance with
  yours.
- **Footprint 0xD382BF57 and light 0x03B4C61D**: small RCOL resources that EA stores under the
  **model's instance** (group 0); the footprint also sits in the simulation package. The OBJD's
  footprint key points at that same instance. Copy both under your new model ID, replacing the
  instance in the RCOL chunk key inside too, and point the OBJD's footprint key at your copy.
  (`build_mod.py` does this to mirror EA's layout.)
- **Model table 0x81CA1A10 (MTBL)**: a bounding box per model ID, used to frame the icons the
  game draws itself (crafted pieces' inventory icons). With no entry the piece is drawn as a speck.
  Layout: `'MTBL'`, u32 version 3, u32 count, then 56-byte entries: u64 model instance, u64 0,
  u32 flags, 6 floats (min x y z, max x y z), f32, u32, u32. A pack ships one big table
  (SP49: group 0x5A, instance 0) and the game merges tables, so a mod ships its own: group 0,
  **instance = its model's instance**, one entry, like EP01's per-model tables. The box is the
  union of LOD 0's meshes without the drop-shadow mesh; that rule reproduces EA's table for all
  89 SP49 models. `model_table.py` builds it.
- **COBJ**: catalog name and description STBL keys as two u32 at offset 8.

## 7. SimData and tuning  [simdata.py, packedxml.py, extract_tuning.py, build_mod.py: patch_simdata]

- A pack's tuning is in one **combined tuning** resource (0x62E94D38), a DATA blob holding an
  XML document. `extract_tuning.py` renders it to XML and writes single instances with shared
  references (`<r x=...>`) filled in. Use `--list` to search names.
- Every recipe and object tuning has a **SimData** twin (same instance). Its table name is the
  last string in the file: replace it with your tuning name. The recipe's SimData also holds the
  name STBL key (u32 at row + 24).

## 8. STBL  [stbl.py]

'STBL', u16 version 5, u8 0, u64 count, u16 0, u32 total string bytes (+1 each), then per
string: u32 key (fnv32), u8 flags, u16 length, UTF-8 bytes. The **top byte of the instance is
the language** (0x00 English). Without an STBL for a language, that language shows blank names.

## 9. Textures  [lrle.py, rle2.py, dst.py]

- **LRLE** (CAS diffuse): 'LRLE', version, u16 w, u16 h, mip count, mip offsets, optional
  palette (version 'V002'), then run-length coded 4×4 blocks. `lrle.decode(data, level)`.
- **RLE2 / RLES**: 'DXT5' + 'RLE2', w, h, mips, then per mip 5 u32 offsets (commands, colours,
  colour indices, alpha endpoints, alpha indices). Commands are u16: op = c & 3, count = c >> 2.
- **EA DDS** (display textures): DST1/DST5 are DXT1/DXT5 with the blocks shuffled into separate
  streams; `dst.py` converts both ways. Decode DXT1 blocks with `rle2._colour_block`.

## 10. Thumbnails  [thumb_alfa.py, bl_picker_thumbs.py, bl_cas_thumbs.py]

- JPEG (JFIF) with an extra APP0 segment right after the JFIF one: `ALFA`, **big-endian** u32
  length, then an 8-bit greyscale PNG mask. The UI shows its own card where the mask is 0, so a
  JPEG without the mask looks like a grey square.
- **Object thumbnail** 0x3C2A8647, instance = definition ID, group =
  `((definition ID & 0x0FFFFFFF) << 4) | size`, size 1 = 64 px, 2 = 78 px, 3 = 116 px. Used in
  the Design Jewelry picker. Inventory icons are rendered by the game from the model and
  cached in `Documents/Electronic Arts/The Sims 4/localthumbcache.package`.
- **Reading that cache to see what the game drew**: while the game runs, the cache's index is
  still zero (it's written on exit), but the pictures are already in the file. Scan it for
  `FF D8 FF`, walk the JPEG segments (the APP0 `ALFA` segment's PNG follows its big-endian
  length, past the u16 segment length) to the end marker after `FF DA`, and composite each over
  the card colour with its mask. Object icons are 64 px; compare yours with EA's side by side.
- **CAS thumbnail** 0x3C1AF1F2, instance = CAS part ID, group = slot: 1 = 100×100,
  2 = 104×148; earrings also 0x101 and 0x102. Copy the slot set EA ships for the part you cloned.
