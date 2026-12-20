# Tuning and the script mod

## How a jewellery design works in the game

1. The gemology table's **Design Jewelry** interaction shows a picker built from
   `JewelryCraftingTuning.JEWELRY_DATA.jewelry_recipes` (module
   `jewelry_crafting.jewelry_crafting_tuning`). This list lives in tuning, not in each recipe,
   so a new recipe file alone **never appears**. The script mod adds your recipe IDs to it.
2. Each **recipe** (`recipe_Gemology_Jewelry_<Type>_<N>`) names the result object definition
   (`<T n="definition">`), its display name (`<T n="name">0x…</T>`, an STBL key, sometimes
   written with fewer than 8 hex digits), the unlock level (`skill_test` with skill 350972, the
   gemology skill) and the economy: `_retail_price`, `crafting_cost` / `flat_fee` and
   `simoleon_value_modifiers_map`. `N` is the rung of EA's price ladder (SKILL.md section 5).
3. The crafted **object tuning** (`gemologyTable_CraftedJewelry_<Type>`) has a jewellery
   component mapping each crystal to a **CAS part** (`<T n="cas_part">…</T>`, one per crystal
   colour). Putting it on adds that part to the Sim's outfit.
4. The **object definition** (OBJD) links the tuning to the model (MODL); the **catalog object**
   (COBJ, same instance) holds the name and description shown on hover and in inventory.

## Cloning a design  [build_mod.py: build_design]

Pick EA's design closest to yours for the look (Delicate was the simplest), and separately the
price rung for the recipe (SKILL.md section 5). Then for each design:

| Resource | Change |
|---|---|
| Recipe XML | cloned from the rung's recipe (`ea_tier`); instance name and ID (`n="…" s="…"`), `definition` → your OBJD ID, `name` → your STBL key; optionally `_retail_price`, `flat_fee` and the **last** `skill_test` block (unlock level; leaving `lower_bound` out unlocks from the start, for the pipeline test only) |
| Recipe SimData | table name, name key, and `_retail_price` (UINT32 at the row's start) if you override the price |
| Object tuning XML | instance name and ID; every `cas_part` → your new part IDs |
| Object tuning SimData | table name |
| OBJD | definition name, tuning name, tuning ID, MODL key |
| COBJ | name and description keys |
| CASPs | one per crystal colour; renamed (`SP49CraftedDelicate…` → `YourDesign…`) with new 32-bit IDs; EA's shared parts (such as the "botched" result) keep EA's IDs |
| STBL | name + description |

Add your design as a new entry in `DESIGNS` in `build_mod.py`; the Solitaire entries are the
worked example (`src_recipe`, `src_obj`, `src_def` are EA's names and IDs, read them from the
extracted tuning; `ea_tier` picks the price rung, and `build_mod.py` swaps in that rung's recipe
of the same type). Set `MOD_KEY` to a name unique to your mod. All 48 EA recipes must be in
`extracted/tuning` (`extract_tuning.py` writes them).

**Tip from experience:** first build a "pipeline test" design that only clones EA's Basic
design under new IDs, with no new meshes. If you can craft and wear it, IDs, tuning and script
work, and any later problem is in your art. Remove it before handing the mod over.

## The script mod  [assets/script_template.py, build_script.py]

- Copy `assets/script_template.py`, rename it, and put your recipe instance IDs in
  `EXTRA_RECIPE_IDS`.
- What it does: when recipe tuning finishes loading, it adds the IDs to
  `JEWELRY_DATA.jewelry_recipes` with `clone_with_overrides`. As a safety net, it wraps the
  picker's `JewelryCraftingMaterialPickerInteraction._ShapeMaterial.get_shape_rows` to add them
  again before the picker opens.
- It **skips a recipe whose object definition failed to load**: a `None` definition crashes the
  game's picker and the Design Jewelry menu stops opening entirely.
- Compile with **Python 3.7** (the game's version; other versions' bytecode won't load):
  `py37 -I tools/build_script.py script/my_script.py build/MyMod.ts4script`. The `.ts4script` is
  a zip with the `.pyc` at its root. No walrus operator, no 3.8+ syntax.
- Install the `.ts4script` and `.package` together in `Mods/<YourFolder>/`. Scripts are only
  loaded at most one folder deep inside Mods, and the game's "Script Mods Allowed" option must
  be on.
- To read EA's own Python (to find class and attribute names), the game ships compiled code in
  `<game>/Data/Simulation/Gameplay/*.zip`; `dis37.py` disassembles a `.pyc` with Python 3.7.

## Testing checklist for the user

1. Design Jewelry picker: the design is listed, with its picture on the blue card, name,
   crafting cost and unlock level as planned (a Sim below the level sees it locked).
2. Craft it: the object on the table shows your piece on the stand, and its inventory icon
   fills the square like EA's do. It must be a crafted piece: bought ones show the catalog
   picture instead of a drawn icon.
3. Put it on: visible on the Sim, in several outfits (everyday, formal, swimwear) and from the
   front and side, with no stray grey shadow on the skin around it (a wrong one is EA's).
4. CAS: each crystal colour has its own picture.
5. Save, quit, reload: the Sim still wears it (this catches IDs over 32 bits).
If anything misbehaves, ask for a screenshot and check `lastException` files and MCCC
messages in the Mods folder.
