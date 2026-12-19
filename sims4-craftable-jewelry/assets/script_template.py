# Solitaire Drop Earrings - adds extra Crystal Creations jewelry recipes to the
# Gemology Table design picker without replacing EA's tuning.
#
# How: JewelryCraftingTuning.JEWELRY_DATA.jewelry_recipes is the list the design
# picker reads every time it opens. Once recipes are loaded we append ours to a
# copy of that tuple. As a safety net the picker's row builder re-checks first.
import services
import sims4.log
from sims4.resources import Types

logger = sims4.log.Logger('SolitaireDropJewelry', default_owner='solitaire_drop')

# Recipe tuning instance ids added by this mod (see SolitaireDropEarrings.package)
EXTRA_RECIPE_IDS = (
    0x0CF1115BD2C619A7,  # recipe_Gemology_Jewelry_Earring_SolitaireDrop
    0x7F2BCDEEDAD7C63F,  # recipe_Gemology_Jewelry_Necklace_SolitaireDrop
    0x3CC2766321691157,  # recipe_Gemology_Jewelry_Bracelet_SolitaireDrop
    0x048AA56B57ADE889,  # recipe_Gemology_Jewelry_Ring_SolitaireDrop
)


def _ensure_recipes():
    try:
        from jewelry_crafting.jewelry_crafting_tuning import JewelryCraftingTuning
        data = getattr(JewelryCraftingTuning, 'JEWELRY_DATA', None)
        if data is None:
            return
        manager = services.get_instance_manager(Types.RECIPE)
        if manager is None:
            return
        current = tuple(data.jewelry_recipes)
        additions = []
        for recipe_id in EXTRA_RECIPE_IDS:
            recipe = manager.get(recipe_id)
            if recipe is None:
                continue
            # Never hand the picker a design whose object failed to load: the game's
            # picker crashes on a None definition and the whole menu stops opening.
            if getattr(recipe, 'final_product_definition', None) is None:
                logger.error('Solitaire Drop: recipe {} has no object definition; skipped', recipe)
                continue
            if recipe not in current and recipe not in additions:
                additions.append(recipe)
        if additions:
            JewelryCraftingTuning.JEWELRY_DATA = data.clone_with_overrides(
                jewelry_recipes=current + tuple(additions))
    except Exception:
        logger.exception('Solitaire Drop: could not add jewelry recipes')


def _on_recipes_loaded(manager):
    _ensure_recipes()


def _install_picker_hook():
    try:
        from jewelry_crafting.jewelry_crafting_interactions import JewelryCraftingMaterialPickerInteraction
        shape_cls = JewelryCraftingMaterialPickerInteraction._ShapeMaterial
        original = shape_cls.get_shape_rows
        if getattr(original, '_solitaire_drop_wrapped', False):
            return

        def get_shape_rows(self, sim_info, *args, **kwargs):
            _ensure_recipes()
            return original(self, sim_info, *args, **kwargs)

        get_shape_rows._solitaire_drop_wrapped = True
        shape_cls.get_shape_rows = get_shape_rows
    except Exception:
        logger.exception('Solitaire Drop: could not hook the jewelry design picker')


_install_picker_hook()
try:
    services.get_instance_manager(Types.RECIPE).add_on_load_complete(_on_recipes_loaded)
except Exception:
    logger.exception('Solitaire Drop: could not register recipe load callback')
