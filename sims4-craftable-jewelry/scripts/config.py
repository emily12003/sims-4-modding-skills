"""Where things are on this computer. Every script imports its paths from here.

Set them in <project>/config.json (copy config.example.json from the skill), or with
environment variables, which win:
  TS4_GAME_DIR     The Sims 4 install folder (the one with Data/, Delta/, EP01/, SP49/ ...)
  S4S_ADDON_DIR    Sims 4 Studio's Blender add-on, unzipped from
                   <Sims 4 Studio folder>/Blender/Scripts/s4studio.zip (the folder that holds s4studio/)
  TS4_USER_DIR     Documents/Electronic Arts/The Sims 4 (holds Mods/ and localthumbcache.package)
  TS4_PACK         The pack the jewellery comes from (Crystal Creations = SP49)
Project layout: the scripts live in <project>/tools/, and write extracted/, build/, previews/ next to it."""
import os, json

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
_cfg = {}
_path = os.path.join(ROOT, 'config.json')
if os.path.exists(_path):
    _cfg = json.load(open(_path, encoding='utf-8'))


def _first(env, key, guesses=()):
    v = os.environ.get(env) or _cfg.get(key)
    if v:
        return v.replace('\\', '/')
    for g in guesses:
        if os.path.isdir(g):
            return g.replace('\\', '/')
    return None


GAME = _first('TS4_GAME_DIR', 'game_dir', [
    'C:/Program Files/EA Games/The Sims 4',
    'C:/Program Files (x86)/Origin Games/The Sims 4',
    'C:/Program Files (x86)/Steam/steamapps/common/The Sims 4',
    'C:/Program Files/Steam/steamapps/common/The Sims 4',
    os.path.expanduser('~/Applications/The Sims 4.app/Contents'),
])
S4S_ADDON = _first('S4S_ADDON_DIR', 's4s_addon_dir', [os.path.join(ROOT, 'vendor', 's4s_addon')])
USER_DIR = _first('TS4_USER_DIR', 'user_dir', [os.path.expanduser('~/Documents/Electronic Arts/The Sims 4')])
PACK = os.environ.get('TS4_PACK') or _cfg.get('pack') or 'SP49'


def need(value, what):
    if not value:
        raise SystemExit('Set %s in config.json (see tools/config.py).' % what)
    return value
