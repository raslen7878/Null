#!/usr/bin/env python3
"""REDSTONE_SPLASH_ICONS - أيقونة خاصة لكل جرعة splash (زجاجة splash_potion.png + overlay ملوّن).

يحتاج: assets/textures/items/splash_potion.png و potion_overlay.png
يفعل:
  * يولّد 11 ملفاً assets/textures/items/splash_<x>_potion.png + معاينة splash_potions_preview.png
  * generate_atlas.py: 11 تايل جديد بعد آخر تايل + رفع UI_ROWS
  * TextureAtlasLayout.hpp: رفع UiRows
  * TextureAtlas.hpp: يثبّت PhantomMembrane=321 و SlowFallingPotion=322 صراحةً (إن وُجدا)
    ويضيف تايلات Splash*  بقيم صريحة
  * يوجّه أيقونات الـ splash (DroppedItems / HandRenderer / InventoryUI) إلى التايلات الجديدة
التشغيل من جذر المشروع: python3 apply_splash_icons.py [--dry-run]
ثم: python3 assets/textures/generate_atlas.py   ثم cbuild
"""
import re, sys, math
from pathlib import Path

MARK = "REDSTONE_SPLASH_ICONS"
OLD = "REDSTONE_SPLASH_POTIONS"
DRY = "--dry-run" in sys.argv
ROOT = Path.cwd()

# (جرعة، splash، ملف الجرعة، لون)
P = [
    ("SpeedPotion", "SplashSpeedPotion", "speed_potion", 0x33EBFF),
    ("FireResistancePotion", "SplashFireResistancePotion", "fire_resistance_potion", 0xE49A3A),
    ("NightVisionPotion", "SplashNightVisionPotion", "night_vision_potion", 0x1F1FA1),
    ("RegenerationPotion", "SplashRegenerationPotion", "regeneration_potion", 0xCD5CAB),
    ("WaterBreathingPotion", "SplashWaterBreathingPotion", "water_breathing_potion", 0x98DAC0),
    ("JumpBoostPotion", "SplashJumpBoostPotion", "jump_boost_potion", 0xFDFF84),
    ("SlownessPotion", "SplashSlownessPotion", "slowness_potion", 0x5A6C81),
    ("InvisibilityPotion", "SplashInvisibilityPotion", "invisibility_potion", 0x7F8392),
    ("WeaknessPotion", "SplashWeaknessPotion", "weakness_potion", 0x484D48),
    ("HarmingPotion", "SplashHarmingPotion", "harming_potion", 0xA9656A),
    ("HealingPotion", "SplashHealingPotion", "healing_potion", 0xF82423),
]


def stop(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name, under="."):
    hits = [p for p in (ROOT / under).rglob(name) if p.is_file() and ".before_" not in p.name]
    if len(hits) != 1:
        stop(f"file {name} found {len(hits)} times (expected 1). Run from the project root.")
    return hits[0]


try:
    from PIL import Image
except ImportError:
    stop("Pillow (PIL) is not installed: pip install pillow")

items = ROOT / "assets/textures/items"
for need in ("splash_potion.png", "potion_overlay.png"):
    if not (items / need).is_file():
        stop(f"{items / need} is missing (copy it with mcassets.py first).")

gen_p = find("generate_atlas.py", "assets")
atl_h = find("TextureAtlas.hpp", "src")
lay_h = find("TextureAtlasLayout.hpp", "src")
drop_p = find("DroppedItems.cpp", "src")
hand_p = find("HandRenderer.hpp", "src")
ui_p = find("InventoryUI.cpp", "src")
paths = [gen_p, atl_h, lay_h, drop_p, hand_p, ui_p]
old = {p: p.read_text(encoding="utf-8") for p in paths}
new = dict(old)

if "SplashSpeedPotion" in old[atl_h] and MARK in old[gen_p]:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if OLD not in old[drop_p]:
    stop("run apply_splash_potions.py first.")

# ---------------- generate_atlas.py ----------------
g = old[gen_p]
m = re.search(r"PATCHED_UI_TILES = \((.*?)\n\)\n", g, re.S)
if not m:
    stop("PATCHED_UI_TILES not found in generate_atlas.py")
indices = [int(x) for x in re.findall(r"^\s*\((\d+),\s*\"", m.group(1), re.M)]
start = max(indices) + 1
lines = "".join(f'    ({start + i}, "items/splash_{f}.png", "Splash {f.replace("_", " ")}"),   # {MARK}\n'
                for i, (_, _, f, _) in enumerate(P))
g = g[:m.end(1)] + "\n" + lines.rstrip("\n") + g[m.end(1):]
rows_needed = math.ceil((start + len(P)) / 6)
mr = re.search(r"^UI_ROWS = (\d+)", g, re.M)
if not mr:
    stop("UI_ROWS not found in generate_atlas.py")
rows = max(int(mr.group(1)), rows_needed)
g = g[:mr.start(1)] + str(rows) + g[mr.end(1):]
mem = re.search(r'\((\d+), "items/phantom_membrane\.png"', g)
slow = re.search(r'\((\d+), "items/slow_falling_potion\.png"', g)
new[gen_p] = g

# ---------------- TextureAtlasLayout.hpp ----------------
l = old[lay_h]
ml = re.search(r"constexpr int UiRows = (\d+);", l)
if not ml:
    stop("UiRows not found in TextureAtlasLayout.hpp")
l = l[:ml.start(1)] + str(max(int(ml.group(1)), rows)) + l[ml.end(1):]
new[lay_h] = l

# ---------------- TextureAtlas.hpp ----------------
h = old[atl_h]
me = re.search(r"enum class UiTextureTile : int \{\n(.*?)\n\};", h, re.S)
if not me:
    stop("enum UiTextureTile not found in TextureAtlas.hpp")
body = me.group(1)
if mem:
    body, k = re.subn(r"^(\s*)PhantomMembrane(?:[ \t]*=[ \t]*\d+)?", rf"\1PhantomMembrane = {mem.group(1)}", body, flags=re.M)
if slow:
    body, k = re.subn(r"^(\s*)SlowFallingPotion(?:[ \t]*=[ \t]*\d+)?", rf"\1SlowFallingPotion = {slow.group(1)}", body, flags=re.M)
blines = body.split("\n")
while blines and not blines[-1].strip():
    blines.pop()
ml_ = re.match(r"^(\s*\w+(?:[ \t]*=[ \t]*\d+)?)(\s*,)?(\s*//.*)?$", blines[-1])
if not ml_:
    stop("could not read the last enumerator of UiTextureTile")
blines[-1] = ml_.group(1) + "," + (ml_.group(3) or "")
for i, (_, s, _, _) in enumerate(P):
    blines.append(f"    {s} = {start + i}" + ("," if i < len(P) - 1 else "") + f"   // {MARK}")
h = h[:me.start(1)] + "\n".join(blines) + h[me.end(1):]
new[atl_h] = h

# ---------------- icon switches ----------------
def retarget_switch(path):
    t = old[path]
    t, removed = re.subn(r"case CraftItem::Splash\w+Potion:[ \t]*// " + OLD + r"\n[ \t]*", "", t)
    if removed < 1:
        stop(f"no splash case labels found in {path} (was apply_splash_potions.py applied?).")
    mm = re.search(r"^([ \t]*)case CraftItem::HarmingPotion:", t, re.M)
    if not mm:
        stop(f"case HarmingPotion not found in {path}")
    block = "".join(f"{mm.group(1)}case CraftItem::{s}: return static_cast<int>(UiTextureTile::{s});   // {MARK}\n"
                    for _, s, _, _ in P)
    return t[:mm.start()] + block + t[mm.start():]

new[hand_p] = retarget_switch(hand_p)
d = retarget_switch(drop_p)
# 3D icons of dropped / thrown splash potions
d = re.sub(r"[ \t]*\{CraftItem::Splash\w+Potion,[^\n]*// " + OLD + r"\n?", "", d)
s0 = d.find("const IconModel overrides[] = {")
e0 = d.find("\n        };", s0)
if s0 < 0 or e0 < 0:
    stop("IconModel overrides[] not found in DroppedItems.cpp")
ov = "".join(f'\n            {{CraftItem::{s}, {{"splash_{f}", "splash_speed_potion"}}}},   // {MARK}'
             for _, s, f, _ in P)
d = d[:e0] + ov + d[e0:]
new[drop_p] = d

u = old[ui_p]
u, removed = re.subn(r"^[ \t]*: item == CraftItem::Splash\w+Potion \?[^\n]*\n", "", u, flags=re.M)
mh = re.search(r"^([ \t]*): item == CraftItem::HarmingPotion\s*\?", u, re.M)
if not mh:
    stop("ternary of HarmingPotion not found in InventoryUI.cpp")
tern = "".join(f"{mh.group(1)}: item == CraftItem::{s} ? UiTextureTile::{s}   // {MARK}\n" for _, s, _, _ in P)
u = u[:mh.start()] + tern + u[mh.start():]
new[ui_p] = u

# ---------------- images ----------------
bottle = Image.open(items / "splash_potion.png").convert("RGBA")
overlay = Image.open(items / "potion_overlay.png").convert("RGBA").resize(bottle.size)


def make(color):
    r, g_, b = (color >> 16) & 255, (color >> 8) & 255, color & 255
    layer = overlay.copy()
    px = layer.load()
    for y in range(layer.height):
        for x in range(layer.width):
            pr, pg, pb, pa = px[x, y]
            px[x, y] = (pr * r // 255, pg * g_ // 255, pb * b // 255, pa)
    return Image.alpha_composite(bottle, layer)


if DRY:
    print(f"[dry-run] tiles {start}..{start + len(P) - 1}, UiRows -> {rows}; would write {len(P)} icons and edit {len(paths)} files")
    sys.exit(0)

sheet = Image.new("RGBA", (bottle.width * 6 * 4, bottle.height * 2 * 4), (60, 60, 60, 255))
for i, (_, _, f, color) in enumerate(P):
    icon = make(color)
    icon.save(items / f"splash_{f}.png")
    sheet.alpha_composite(icon.resize((bottle.width * 4, bottle.height * 4), Image.NEAREST),
                          ((i % 6) * bottle.width * 4, (i // 6) * bottle.height * 4))
sheet.save("splash_potions_preview.png")
for p in paths:
    if new[p] != old[p]:
        bk = p.with_name(p.name + ".before_splash_icons")
        if not bk.exists():
            bk.write_text(old[p], encoding="utf-8")
        p.write_text(new[p], encoding="utf-8")
print(f"{MARK}: done. tiles {start}..{start + len(P) - 1}, UiRows {rows}. معاينة: splash_potions_preview.png")
print("Next: python3 assets/textures/generate_atlas.py   then   cbuild")
