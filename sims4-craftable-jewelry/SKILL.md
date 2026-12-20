---
name: sims4-craftable-jewelry
license: MIT
description: Make a new craftable jewellery design (earrings, necklace, bracelet, ring) for The Sims 4 Crystal Creations gemology table, starting from a reference picture. Covers modelling in Blender, the worn CAS parts, the display object on the table, the picker, inventory and CAS pictures, the recipe and the script that adds it to the Design Jewelry picker, then installing and testing. Comes with working Python and Blender scripts. Use this whenever someone wants custom or extra craftable jewellery, a new Crystal Creations design, more Design Jewelry options, or to turn a photo of jewellery into Sims 4 CC that works with the jewellery crafting gameplay, even if they only say "make this earring for my Sim".
---

# Craftable jewellery for Crystal Creations (SP49) from a picture

This skill comes from building a working mod ("Solitaire Drop": earrings, necklace, bracelet
and ring) from photos. It took many rounds of in-game testing. Everything that went wrong is
written down here, and the scripts that finally worked are bundled.

**Files in this skill**

| File | Read it when |
|---|---|
| `references/scripts.md` | Setting up, and before every step: what to run, in what order, with which Python |
| `references/formats.md` | Changing any binary resource (CASP, GEOM, MODL/MLOD, thumbnails, STBL ...) |
| `references/tuning-and-script.md` | Cloning the recipe and object tuning, writing the script mod, the test checklist |
| `scripts/` | Copy into the project as `tools/` (see `references/scripts.md`) |
| `assets/script_template.py`, `assets/config.example.json` | Script mod to adapt; paths config |

## 0. Ground rules with the user

- Write a short plan first and show it: for each piece its **name, description, price tier and
  unlock level** (sections 5 and 6) as well as the design. Show **Blender previews** of the design
  and get a yes before building anything for the game. Designs change a lot after the first preview (in the
  original project: realistic → EA style → a different earring shape → a finer chain).
- Ask the user where programs should be installed and how they want downloads checked, and
  follow it. You need Blender 4.x, Python 3.7, a recent Python 3, and Sims 4 Studio (only for its
  Blender add-on).
- Never copy files into Mods while the game (`TS4_x64.exe`) is running. Check the process first,
  then copy and verify the copies byte for byte.
- Ask before touching the user's other mods. To rule one out, move it to a `Mods (disabled)`
  folder; don't delete it. Other mods can break the jewellery screen (one that replaced EA's UI
  sprite sheets broke its buttons), so ask what was installed recently before blaming yours.
- Pictures are your main way to show progress. Send renders on the body, on the stand, and of the
  picker and CAS pictures with every build.

## 1. What a craftable design is made of

You don't make anything from scratch. You **clone EA's closest Crystal Creations design** and
swap pieces, so everything the game expects is already there:

| Piece | Resource | Notes |
|---|---|---|
| Wearable part | CASP 0x034AEECB + GEOMs 0x015A1849 (4 LODs) + region map 0xAC16FBEC | One CASP per crystal colour; part ID **must fit in 32 bits** |
| Table object | OBJD 0xC0DB5AE7 + COBJ 0x319E4F1D + MODL 0x01661233 + MLOD 0x01D10F34 + footprint 0xD382BF57 + light 0x03B4C61D + model table 0x81CA1A10 | The display stand with the piece on it; EA keys the footprint, light and model-table entry by the model's ID, so your new model ID needs all three |
| Object tuning | 0xB61DE6B4 (+ SimData 0x545AC67A) | Clone `gemologyTable_CraftedJewelry_<Type>` |
| Recipe | 0xEB97F823 (+ SimData) | Clone `recipe_Gemology_Jewelry_<Type>_N`; **N sets the price, crafting fee, crystal value multipliers and unlock level** (section 5), so pick N from your piece's complexity, not from the design you cloned the look from |
| Names | STBL 0x220557DA | Name + description |
| Picker and inventory pictures | Thumbnail 0x3C2A8647 | 3 sizes per object definition, JPEG + ALFA mask |
| CAS catalog pictures | CAS thumbnail 0x3C1AF1F2 | Per CAS part (every crystal colour), JPEG + ALFA mask |
| Script | `.ts4script` | Adds the new recipe IDs to the Design Jewelry list at load |

Instance IDs: FNV-64 of a unique name, with bit 63 cleared (group 0). CAS part IDs:
`0x7E000000 | (fnv32(name) & 0xFFFFFF)`. Check for clashes across the whole mod.

### Every place the design shows up, and what feeds it

Go through this list for every design. Each row is something the player sees. A row you skip
shows EA's original (or nothing) in that spot.

| Where the player sees it | What it shows | Resources to make or swap |
|---|---|---|
| **Design Jewelry picker** ("Choose Design" pop-up on the gemology table) | Picture, name, crafting cost, unlock level | Recipe (name STBL key, `skill_test` level, `flat_fee`, `_retail_price`, `definition` → your OBJD) + its SimData (which repeats `_retail_price`); the **object definition thumbnail** 0x3C2A8647; the script adding the recipe ID to the picker list |
| **Tooltip / description** in the picker and on hover | Name + description | COBJ name and description STBL keys; STBL entries |
| **The table while crafting** and **the finished object** (table, floor, shelves) | The display stand with your piece on it | OBJD → your MODL (re-keyed); your MLOD LOD0 (group 0), LOD1 (group 1) and the LOD inside the MODL; EA's shadow MLODs (groups 0x10000+) can stay |
| **Crystal colour on the finished object** | The stone tinted per crystal | Map your display UVs onto the stone area of EA's display texture; the object's material variants then swap it for you |
| **Inventory** (Sim and household) | Icon + name | Bought pieces show your catalog picture; crafted pieces get an icon the game draws from the display model, framed by the model table box (section 4); name from the COBJ |
| **Object tuning** (what it is, value, wear interaction) | — | Clone `gemologyTable_CraftedJewelry_<Type>`, rename, point every `cas_part` at your new CAS parts; plus its SimData |
| **Wearing it** (Put On, outfits) | The piece on the Sim | One **CASP per crystal colour** (27 for each type, plus EA's shared botched part, which stays EA's), each pointing at your 4 GEOM LODs and your region map; textures stay EA's |
| **CAS catalog** | A picture per crystal colour | CAS thumbnail 0x3C1AF1F2 for **every** new CASP: instance = part ID, group = slot (1 = 100×100, 2 = 104×148; earrings also 0x101 and 0x102 for the other ear) |
| **Hidden in some outfits / body shapes** | — | Region map: every region the piece covers must list your meshes (see section 4) |
| **Other languages** | Name and description | One STBL per language (the top byte of the instance is the language). With only English, other languages show blank text |

Copy EA's slots exactly: list what EA ships for the part or definition you cloned (thumbnail
sizes, CAS thumbnail groups), and make one of each.

## 2. Tools

- **The bundled scripts** do every step below; `references/scripts.md` says which is which.
  The worked-example scripts (`earring_mesh.py`, `set_parts.py`, `stand_model.py`,
  `display_model.py` and the `DESIGNS` table in `build_mod.py`) hold the Solitaire set's
  shapes and placements: copy and adapt them for a new design rather than starting over.
- **Blender** 4.x for previews, clip checks and pictures. Blender's Python has numpy; the
  other interpreters don't, so the scripts are pure Python.
- **Sims 4 Studio's Blender add-on**: `<Sims 4 Studio folder>/Blender/Scripts/s4studio.zip`,
  unzipped. The scripts load it outside Blender to read and write GEOM, MODL and MLOD. It isn't
  ours to redistribute: each user unzips their own copy and sets `s4s_addon_dir`.
- **Python 3.7** for anything using the add-on and to compile the `.ts4script` (the game runs
  3.7 bytecode).

## 3. Workflow

1. **Study the reference picture.** Write down the parts (hoop, hinge, link, stone shape,
   prong count, chain thickness). Say what you'll simplify, and what the game will make of each
   material: every stone is the crystal the Sim crafts with and every metal is the metal they
   pick, so pearls become crystal beads and gold becomes "the chosen metal". Name the design
   after that (section 6), and rate each piece's complexity to get its price tier (section 5).
2. **Pull EA's template** (`extract_tuning.py`, `extract_casp_assets.py`, `extract_body.py`,
   `display_dump.py`): the CASPs, GEOMs, region map and textures; the display OBJD/MODL/MLODs;
   the recipe and object tuning XML; the body meshes.
3. **Find where your piece sits on the body.** Load the body and EA's template piece and
   measure EA's placement (centre, axis, radius; `set_fit.py`). Sims space is Y up, +x = Sim's
   left, +z = front; Blender is `(x, y, z) -> (x, -z, y)`.
4. **Model procedurally in Python**, not by hand, so every change is a re-run. Generate 4 LODs
   (fewer sides and steps on each). Keep LOD0 near EA's vertex counts (hundreds to about
   1,500 vertices); real chain links make thousands of vertices and flicker in game. Match EA's
   style: fewer, bigger shapes, slightly oversized stones, soft bevels. Earrings turn a few
   degrees toward the front, like EA's, so they read from the front and the side.
5. **Map your UVs onto EA's texture art**, never a new texture. Metal goes on EA's metal strip
   and the stone on EA's gem area. The crystal colour then follows the material the Sim crafts
   with, like EA's pieces. Chains are thin tubes painted with EA's chain art, repeated along the
   length.
6. **Clip check** (`bl_clip_check.py`): count your vertices inside the body mesh. Aim for almost
   none. EA's own ring has about 8%; the ring band needed 2.5 mm clearance from the finger.
7. **Export GEOMs** (`geom_export.py`, `set_geom_export.py`): copy, for each new vertex, the bone
   indices and weights (plus the extra UV and colour channels) from the **nearest template
   vertex**, so it follows the body. Recompute tangents. Zero the RCOL header bytes the add-on
   leaves stale.
8. **Region map**: list your meshes per region (earrings: ears; necklace: neck *and* chest, with
   the mesh split at the collarbone; keep EA's helper entries). If this is wrong the jewellery
   disappears in some outfits.
9. **Display object** (`stand_model.py`, `display_model.py`): in EA's display MODL/MLODs find
   the jewellery by its texture area, remove it, and add yours placed on the stand (bust,
   bracelet drum, ring tray, earring T-bar). Draw it over life size like EA does (about 2–3×)
   so it reads on the stand. Copy EA's footprint and light under your new model ID, point the
   definition's footprint at the copy, and ship a **model table** for the new model ID
   (`build_mod.py` and `model_table.py` do all of this). Keep the stand meshes. Do LOD0 (MLOD
   group 0), LOD1 (group 1) **and** the LOD inside the MODL. Shared buffers, swizzle tables and
   differenced indices are explained in `references/formats.md`. Read every mesh back after
   writing.
10. **Pictures, the way EA makes them** (the picker and CAS look wrong without this):
    - EA's thumbnails are JPEGs with a see-through mask (an `ALFA` segment holding a grey PNG).
      The game draws its own card (the light blue gradient in the picker) wherever the mask is
      0. A plain JPEG shows as a flat grey square.
    - **Object picture** (Design Jewelry picker): 64, 78 and 116 px. Show the **whole display
      stand**, not a close crop, from EA's camera: `thumb_camera_fit.py` finds it by fitting EA's
      model outline to EA's own mask. `bl_picker_thumbs.py` renders with a transparent
      background, soft key light from the upper left and a shadow to the lower right; leave out
      EA's flat "shadow card" meshes, which render as black sheets. `thumb_alfa.py` adds the mask.
    - **CAS pictures** (`cas_thumb_jobs.py`, `bl_cas_thumbs.py`, `pack_cas_thumbs.py`): the piece
      worn on EA's body, close up, one per crystal colour (swap the texture and re-render).
    - Make a sheet of your pictures next to EA's on the picker's colour and compare. Also shrink
      the stand picture to ~48 px: the piece must still read.
11. **Recipe and object** (`build_mod.py`, `references/tuning-and-script.md`): clone EA's recipe
    at your piece's price tier (`ea_tier`), point it at your object definition, set the name and
    description. Only the pipeline test may unlock from the start (`skill_level=None`).
12. **Script** (`assets/script_template.py`, `build_script.py`): add your recipe IDs to the
    Design Jewelry list. Compile with Python 3.7.
13. **Build, install, test.** Close the game, install, rename `localthumbcache.package`, then
    give the user the checklist in `references/tuning-and-script.md`.

Start with a **pipeline test** if this is your first design: clone EA's Basic design under new
IDs with no new art, and check it can be crafted and worn. Remove it before handing over.

## 4. Things that went wrong (check these first)

- **The diffuse texture is not where it looks.** In the CASP, the first texture key typed
  0x3453CF95 is really stored as **LRLE 0x2BC04EDF** with the same instance. The other
  0x3453CF95 entries are a shadow map and a mask.
- **A grey shadow on the skin that doesn't match the piece** (a ring round the neck above the
  chain, a line down the chest): EA's necklace, bracelet and ring CAS parts have a **shadow
  texture** painted in the body's UV space, shaped like EA's own chain and pendant. A clone with
  new meshes still draws it. Empty the part's shadow slot (`clear_shadow` in `build_mod.py`
  does this for every part with your own meshes); EA's earrings have no shadow either, so pieces
  look right without one. Check the skin round every worn piece in CAS, close up.
- **Jewellery invisible in some outfits**: the region map didn't list the meshes for that
  region, or the part ID was over 32 bits.
- **The object on the table looked like EA's design**: the OBJD still pointed at EA's MODL.
  Re-key the MODL and point the OBJD at it.
- **The design never appeared in the picker**: a recipe file alone isn't enough; the script must
  add its ID to `JEWELRY_DATA.jewelry_recipes`. If the whole Design Jewelry menu stops opening,
  a listed recipe has no object definition (the script template guards against this).
- **Picker picture is a grey square next to EA's blue cards**: the JPEG has no ALFA mask, or it's
  a close crop instead of the whole stand.
- **Blank pictures in CAS**: no 0x3C1AF1F2 thumbnails for the new CAS parts. Every crystal
  colour is its own part and needs its own pictures.
- **Inventory icon of a crafted piece is a speck** (the whole stand drawn about 5× too small,
  centred): the new model ID has no **model table** entry (MTBL 0x81CA1A10). The game frames the
  icons it draws itself with that table's bounding box and guesses big without one. Ship a
  one-entry table under the model's instance, as `model_table.py` builds (layout in
  `references/formats.md`, section 6). Bought pieces never show this, because they display your
  catalog picture, so **test icons on a crafted piece**. Diagnosis took many rounds; the test
  that settled it was a copy of the design pointing at EA's own model ID (fine) against one
  with the copied model under a new ID (speck). To see exactly what the game drew, read the
  icons out of `localthumbcache.package` (`references/formats.md`, section 10).
- **Testing without crafting**: with `testingcheats true` and `bb.showhiddenobjects`, every
  design (EA's and yours) can be bought in buy mode by name. Use it to check the object and its
  stand quickly; a bought piece's icon is just your catalog picture, so craft one to check the
  inventory icon and the real flow.
- **Inventory icon shows an old version**: the game caches rendered icons in
  `Documents/Electronic Arts/The Sims 4/localthumbcache.package`. With the game closed, rename or
  delete it after every update; the game rebuilds it. Check all three detail levels of the
  display model contain your piece before blaming the cache.
- **An extra design in the picker**: a test design left in the build. Remove test designs from
  the package *and* their recipe IDs from the script before handing over.
- **"Alpha CC" look**: too many polygons, too shiny, realistic proportions.
- **MCCC exception in CAS** pointed at a bad CASP reference. Verify every key a CASP lists
  resolves to your package or the game's.
- Python 3.7 has no walrus operator or newer syntax; test-compile the script before installing.
- Long pure-Python geometry steps (nearest neighbour, ICP) can take ages. Subsample and
  brute-force small sets rather than building clever grids.

## 5. Price, crafting cost and unlock level

Every EA design sits on one rung of a 12-step ladder, the same for necklaces, earrings,
bracelets and rings. The recipe number `N` in `recipe_Gemology_Jewelry_<Type>_N` is the rung.
It sets the base price (`_retail_price`, also stored in the recipe SimData), the crafting fee
paid at the table (`crafting_cost` / `flat_fee`), the unlock level (the last `skill_test`,
gemology skill 350972) and the value multipliers per state (`simoleon_value_modifiers_map`:
cheaper rungs multiply more). The recipes differ in nothing else, so the rung is independent of
the design whose look you clone.

| `ea_tier` (N) | EA design | Unlocks at gemology level | Base price | Crafting fee |
|---|---|---|---|---|
| 1 | Basic | from the start | 98 | 40 |
| 2 | Chunky | from the start | 135 | 45 |
| 3 | Raw | from the start | 148 | 50 |
| 4 | Delicate | 2 | 183 | 70 |
| 5 | Naturalist | 3 | 235 | 100 |
| 6 | Eye | 4 | 295 | 130 |
| 7 | Bling | 5 | 378 | 190 |
| 8 | Mystic | 6 | 460 | 250 |
| 9 | Botanical | 7 | 560 | 320 |
| 10 | Edwardian Gothic | 8 | 670 | 400 |
| 11 | Star | 9 | 845 | 500 |
| 12 | Plumbob | 10 | 1,145 | 650 |

**Rate each piece on its own**, by what the Sim has to make. A one-rosette ring is simpler than
a nine-rosette collar, so pieces of one set can sit on different rungs. EA's examples are on the
table:

| Rungs | What the piece is |
|---|---|
| 1–3 | One plain element: a stone on a chain or cord, a plain stud, a rough crystal |
| 4 | One small stone in a simple setting, on a fine chain or band |
| 5 | One stone in a claw (prong) setting, or with a moving part (hinge, swinging drop) |
| 6–7 | Several set stones, or one shaped motif (an eye, a small cluster) |
| 8–9 | Many small elements in repeated motifs: flowers, rosettes, bead edges, openwork frames |
| 10–12 | Ornate, layered statement pieces with many motifs and stones |

Count stones and beads, settings, motifs, moving parts and openwork, and pick the closest rung.
Worked examples:

- Solitaire Drop (one oval stone in four claws): earrings, necklace and ring on rung 5; the
  bracelet, with two extra accent stones, on rung 6.
- Beaded Rosette (rosettes of seven beads): necklace with nine rosettes on rung 9; earrings (two
  rosettes, openwork frame, bead edge, drop) and bracelet (five rosettes) on rung 8; ring with
  one rosette on rung 6.

In `DESIGNS` set `ea_tier`. `retail_price`, `crafting_fee` and `skill_level` override single
values if the user wants something between rungs; keep the three in step, as EA does. Put the
chosen rung and its reason in the plan. The original Solitaire build kept the cloned design's
rung (Delicate) for everything and unlocked from the start, and the user rightly called it out.

## 6. Names and descriptions

- **Name only what the game shows.** Stones are always the crafted crystal and metal is always
  the chosen metal. Don't put materials the game can't make into names or descriptions: no
  pearl, enamel, gold or silver. A set inspired by seed pearls was first called "Seed Pearl
  Rosette", but it has no pearls in game, so it became **Beaded Rosette**. Words like crystal,
  stone, bead, setting, claw and chain are always true.
- **Describe the model you built, not the photo.** Count what you actually modelled (nine
  rosettes, six beads round a centre bead) and leave out details you simplified away.
- Saying the beads take the crystal's colour is fine ("pale crystals give a soft, milky look");
  promising a colour is not.
- Keep EA's tone: one or two short sentences; set pieces end with "Matches the … earrings."
- Display names and descriptions live in the string table and can change at any time without
  breaking saves. The internal names (`recipe_name`, `obj_name`, `def_name`, CAS part names)
  feed the IDs, so keep them once anything has been crafted, even after a rename. Give every mod
  its own `MOD_KEY`: two mods sharing a string-table key overwrite each other's names.

## 7. Handing over

Tell the user exactly what to test (the checklist in `references/tuning-and-script.md`) and what
you couldn't verify without the game. Send previews with every build.
