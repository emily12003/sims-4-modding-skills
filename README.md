# Sims 4 modding skills

Skills that teach Claude how to make mods for The Sims 4. Each one comes from a real mod that was
built, tested in game and fixed until it worked, and bundles the scripts that did the work.

| Skill | What it does |
|---|---|
| [sims4-craftable-jewelry](sims4-craftable-jewelry/SKILL.md) | Turns a picture of a piece of jewellery into a new craftable design for the Crystal Creations gemology table: the worn CAS parts, the display object on the table, the Design Jewelry picker entry, inventory and CAS pictures, and the script that adds it to the picker |

## Installing a skill

- **Claude apps:** download the `.skill` file from the
  [latest release](../../releases/latest) and add it where you manage your skills.
- **Claude Code:** copy the skill's folder into `~/.claude/skills/`.

Then ask Claude for what you want ("make this necklace craftable in my game", with a photo).

## What you need

- The Sims 4 with Crystal Creations.
- Blender 4.x, Python 3.7 (the game's version) and a recent Python 3.
- [Sims 4 Studio](https://sims4studio.com/), for its Blender add-on. The scripts use the add-on's
  mesh code, but it isn't included here: unzip your own copy from
  `<Sims 4 Studio folder>/Blender/Scripts/s4studio.zip` and point `config.json` at it (see
  `assets/config.example.json` in the skill).

No EA game files are included. The scripts read them from your own installation.

## License

[MIT](LICENSE): use, change and share the skill and its scripts freely, including in your
own mods; keep the copyright notice. It covers only what's in this repository, not EA's game
files or Sims 4 Studio.

The Sims 4 is a trademark of Electronic Arts. This project isn't made or endorsed by EA.
