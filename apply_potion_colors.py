#!/usr/bin/env python3
"""REDSTONE_POTION_COLORS: (1) fixes the swirl-colour table for the new Slow Falling effect,
(2) rebuilds EVERY potion icon from glass_bottle.png + potion_overlay.png tinted with the vanilla potion colour.

(1) apply_slow_falling.py raised the number of effects to 15, but main.cpp still says TypeCount == 14 and has
    14 swirl colours -> build error. This adds the 15th colour (Slow Falling). Skipped if already done.
(2) Swirl particles already appear for EVERY timed effect (the colour is the average of the active effects).
    The icons: speed, fire resistance, night vision, regeneration, water breathing, jump boost, slowness,
    weakness, invisibility, slow falling, healing, harming, awkward, water bottle. The old PNGs are copied to
    assets/textures/items/_before_potion_colors/. A preview sheet potion_colors_preview.png is written.
Run from the project root: python3 apply_potion_colors.py [--dry-run]
Then: python3 assets/textures/generate_atlas.py   and   cbuild
"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_POTION_COLORS"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


hits = [h for h in Path("src").rglob("main.cpp") if ".before" not in h.name and ".bak" not in h.name]
main_p = Path("src/main.cpp") if Path("src/main.cpp").is_file() else (hits[0] if len(hits) == 1 else None)
if main_p is None:
    die("main.cpp not found. Run from the project root.")
items = Path("assets/textures/items")
for need in ("glass_bottle.png", "potion_overlay.png"):
    if not (items / need).is_file():
        die(f"{items / need} not found.")
try:
    from PIL import Image
except ImportError:
    die("Pillow (PIL) is not installed: pip install pillow")

text = main_p.read_text(encoding="utf-8")
notes = []
new_text = text
m_cnt = re.search(r"static_assert\(StatusEffects::TypeCount == (\d+),", text)
if m_cnt and int(m_cnt.group(1)) == 14 and "EffectType::SlowFalling" in "".join(
        p.read_text(encoding="utf-8") for p in Path("src").glob("StatusEffects.hpp")):
    rows = list(re.finditer(r"^([ \t]*)\{0\.15f, 0\.32f, 0\.65f\},[ \t]*// Absorption\n", text, re.M))
    if len(rows) != 1 or text.count("EffectColors[14][3]") != 1:
        die("the EffectColors table was not found in the expected shape (send me main.cpp lines ~2175-2200).")
    new_text = text.replace("static_assert(StatusEffects::TypeCount == 14,", "static_assert(StatusEffects::TypeCount == 15,", 1)
    new_text = new_text.replace("EffectColors[14][3]", "EffectColors[15][3]", 1)
    r = rows[0]
    new_text = new_text.replace(r.group(0), r.group(0) + f"{r.group(1)}{{0.95f, 0.81f, 0.73f}},   // Slow Falling ({MARK})\n", 1)
    notes.append("swirl colour table: 14 -> 15 entries (Slow Falling added).")
elif m_cnt and int(m_cnt.group(1)) == 14:
    notes.append("swirl colour table untouched (Slow Falling effect is not in StatusEffects.hpp).")

# vanilla potion colours (1.21): the same numbers as the swirl table in main.cpp
COLORS = {
    "speed_potion.png": 0x33EBFF, "fire_resistance_potion.png": 0xE49A3A,
    "night_vision_potion.png": 0x1F1FA1, "regeneration_potion.png": 0xCD5CAB,
    "water_breathing_potion.png": 0x98DAC0, "jump_boost_potion.png": 0xFDFF84,
    "slowness_potion.png": 0x5A6C81, "weakness_potion.png": 0x484D48,
    "invisibility_potion.png": 0x7F8392, "slow_falling_potion.png": 0xF3CFB9,
    "healing_potion.png": 0xF82423, "harming_potion.png": 0xA9656A,
    "awkward_potion.png": 0x385DC6, "water_bottle.png": 0x385DC6,
}
bottle = Image.open(items / "glass_bottle.png").convert("RGBA")
overlay = Image.open(items / "potion_overlay.png").convert("RGBA").resize(bottle.size)
opaque = [p for p in overlay.getdata() if p[3] > 0]
if opaque and max(max(p[:3]) - min(p[:3]) for p in opaque) > 40:
    notes.append("potion_overlay.png is coloured, not grey: the tint will look dull.")


def make(color):
    r, g, b = (color >> 16) & 255, (color >> 8) & 255, color & 255
    layer = overlay.copy()
    px = layer.load()
    for y in range(layer.height):
        for x in range(layer.width):
            pr, pg, pb, pa = px[x, y]
            px[x, y] = (pr * r // 255, pg * g // 255, pb * b // 255, pa)
    return Image.alpha_composite(bottle, layer)


if DRY:
    print(f"{MARK}: would rebuild {len(COLORS)} potion icons in {items}" + (" and fix main.cpp." if new_text != text else "."))
    for n in notes:
        print("  note:", n)
    sys.exit(0)

backup = items / "_before_potion_colors"
backup.mkdir(exist_ok=True)
sheet = Image.new("RGBA", (bottle.width * 7 * 4, bottle.height * 2 * 4), (60, 60, 60, 255))
for index, (name, color) in enumerate(COLORS.items()):
    path = items / name
    if path.exists() and not (backup / name).exists():
        (backup / name).write_bytes(path.read_bytes())
    icon = make(color)
    icon.save(path)
    big = icon.resize((bottle.width * 4, bottle.height * 4), Image.NEAREST)
    sheet.alpha_composite(big, ((index % 7) * bottle.width * 4, (index // 7) * bottle.height * 4))
sheet.save("potion_colors_preview.png")
if new_text != text:
    bk = main_p.with_name(main_p.name + ".before_potion_colors")
    if not bk.exists():
        bk.write_bytes(main_p.read_bytes())
    main_p.write_text(new_text, encoding="utf-8")
print(f"{MARK}: done. {len(COLORS)} potion icons rebuilt (old ones in {backup}); preview: potion_colors_preview.png")
for n in notes:
    print("  note:", n)
print("Next: python3 assets/textures/generate_atlas.py   then   cbuild")
