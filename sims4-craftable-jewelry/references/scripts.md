# The scripts, in the order you use them

## Setup

1. Copy the skill's `scripts/` folder into a new project as `tools/`. The scripts write
   `extracted/`, `build/` and `previews/` next to it.
2. Copy `assets/config.example.json` to `<project>/config.json` and fill it in (see
   `tools/config.py`): game folder, Sims 4 Studio add-on folder, Documents/Electronic Arts/The
   Sims 4 folder, pack (SP49).
3. Three interpreters (names below are placeholders; use the real paths):
   - `py37`: **Python 3.7**, for anything that reads meshes with the Sims 4 Studio add-on and for
     compiling the game script. No numpy.
   - `python`: any Python 3.8+, for the package builder, tuning and pictures (pure Python).
   - `blender`: Blender 4.x, run as `blender -b --factory-startup -P tools/<script>.py -- <args>`.
   Always run with `-I` and from the project folder.

**Generic** scripts work for any design as they are. **Worked-example** scripts contain the
Solitaire Drop set's shapes and placements: copy and adapt them. Everything marked Solitaire
is an example, not a requirement.

## 1. Extract EA's data (generic)

| Step | Command | Output |
|---|---|---|
| Tuning (recipes, crafted objects) | `python -I tools/extract_tuning.py --list Jewelry` then `python -I tools/extract_tuning.py --all recipe_Gemology_Jewelry_` (all 48 recipes: `build_mod.py` takes each piece's price rung from them) and `python -I tools/extract_tuning.py gemologyTable_CraftedJewelry_Ring` | `extracted/tuning/*.xml` |
| A CAS part and everything it uses | `py37 -I tools/extract_casp_assets.py extracted/casp 0x5BE4B` | `extracted/casp/<ID>/` (GEOMs, region map, textures, `tgis.txt`) |
| Body meshes | `py37 -I tools/extract_body.py` | `extracted/body/yfTop_Nude_lod0.geom`, `yfHead_lod0.geom` |
| Display models | `py37 -I tools/display_dump.py` (edit its MODL instances for your pieces) | `extracted/model_<piece>/`, `build/display_<piece>.json` |
| Any MLOD as JSON | `py37 -I tools/mlod_json.py <mlod.bin> <out.json> [2 for the MLOD inside a MODL]` | mesh JSON for previews |
| Textures | `lrle.py` (CAS diffuse), `rle2.py` (RLE2), `dst.py` (EA DDS ↔ DDS) | PNG / DDS |

Find a CAS part's ID: the crafted object tuning lists them (`<T n="cas_part">`); their names
start with `yfAcc_` / `yuAcc_` + type + `SP49Crafted<Design>`.

## 2. Design and model the piece (worked example)

| Script | What it does |
|---|---|
| `earring_mesh.py` | Procedural earring (hoop, hinge, link, oval stone in prongs), 4 LODs, UVs on EA's texture. Has `Mesh`, `tangents`, vector helpers used by everything else |
| `set_designs.py` + `bl_set.py` | Design studies for the user to approve (Blender renders) |
| `set_fit.py` | Measures where EA's necklace, bracelet and ring sit on the body (centre, axis, radii) → `build/set_fit.json` |
| `set_parts.py` | Builds necklace, bracelet and ring meshes at those spots, per LOD (chains as painted tubes) |
| `lobe_probe.py` | Finds the earlobe surface for placing an earring |
| `bl_reference_views.py`, `bl_preview.py`, `bl_templates.py`, `bl_set_parts.py` | Renders on the head/body, with EA's piece for comparison |
| `bl_clip_check.py` | Counts vertices inside the body (aim for almost none) |

## 3. Game meshes (generic pattern, Solitaire paths)

| Script | What it does |
|---|---|
| `geom_export.py` (earrings), `set_geom_export.py` (set) | Writes GEOMs using EA's GEOM per LOD as template: bone weights from the nearest template vertex, tangents, header fix. Set version also writes `manifest.json` {EA GEOM key: file} that `build_mod.py` reads |
| `s4s_geom.py`, `s4s_model.py` | Load the Sims 4 Studio add-on outside Blender (bpy stubbed) |

## 4. Display object (generic logic, Solitaire placement)

| Script | What it does |
|---|---|
| `stand_model.py` | Earring T-stand: removes EA's earrings from the three visible LODs, adds yours (`SCALE` = how much bigger than worn; Solitaire used 2.7, EA's are about 2–3×) |
| `display_fit.py` | Finds EA's jewellery inside a display mesh by its texture area; optional body→display transform fit |
| `model_table.py` | Model table (MTBL) for a new model ID: the box the game frames crafted pieces' inventory icons with; called by `build_mod.py` |
| `display_model.py` | Necklace bust / bracelet drum / ring tray: same replacement, with your piece placed on the stand (see `NECKLACE_DROP`, `BRACELET_DRUM`, `RING_TRAY`) |
| `bl_display.py`, `bl_stand.py` | Renders of the display models |

## 5. Pictures (generic)

| Step | Command |
|---|---|
| Fit EA's thumbnail camera | dump EA's and your display LOD0 to `build/thumbfit/{ea,our}_<piece>.json` with `mlod_json.py`, then `python -I tools/thumb_camera_fit.py ring=<EA definition ID> ...` (it pulls EA's thumbnail and mask from the game) → `build/thumbfit/cameras.json` |
| Render picker/inventory pictures | `blender ... bl_picker_thumbs.py -- our <piece> ...` (also `ea` to compare) |
| Pack with the mask | `python -I tools/thumb_alfa.py build/thumbfit/our_<piece> build/thumb_<piece>` |
| CAS picture jobs (textures, slots) | `python -I tools/cas_thumb_jobs.py <design> ...` → `build/casthumb/jobs.json` |
| Render CAS pictures | `blender ... bl_cas_thumbs.py -- <piece> [n]` (`n` = only the first n colours, for a test) |
| Pack CAS pictures | `python -I tools/pack_cas_thumbs.py <piece> ...` |

`pngio.py` reads and writes PNGs without extra libraries. Make a contact sheet of the results
and look at it before building.

## 6. Build and install

| Step | Command |
|---|---|
| Package | `python -I tools/build_mod.py build/MyMod.package <design> ...` (designs are entries in `DESIGNS`) |
| Script | `py37 -I tools/build_script.py script/my_script.py build/MyMod.ts4script` |
| Install | Check the game isn't running; copy both files to `Mods/<Folder>/`; verify the copies byte for byte; rename `localthumbcache.package` so icons are redrawn |

Helpers: `dbpf.py` (read and write packages, FNV hashes), `simdata.py`, `packedxml.py`,
`stbl.py`, `blender_lib.py` (Blender scene, camera, GEOM import), `config.py`, `dis37.py`
(disassemble the game's Python).
