#!/usr/bin/env python3
"""REDSTONE_POISON_POTION: Potion of Poison + Splash Potion of Poison.

 * Brewing: Awkward Potion + Spider Eye -> Potion of Poison (45 s, like vanilla);
   + Gunpowder -> Splash Potion of Poison; Poison + Fermented Spider Eye -> Potion of Harming.
 * Drinking gives the Poison effect (it already exists: it hurts but never kills).
 * Splash: poisons the player (45 s * 0.75 * strength), 4-block radius like the other splash potions.
 * New CraftItems, UI tiles, icons (items/poison_potion.png + splash_poison_potion.png are generated
   from glass_bottle.png / splash_potion.png + potion_overlay.png tinted 0x4E9331).
 * The witch also throws it (vanilla order: slowness from afar, poison while you have 8+ HP and are not
   poisoned, weakness up close, harming otherwise).
Needs apply_splash_potions.py and apply_splash_icons.py first.
Run from the project root:  python3 apply_poison_potion.py [--dry-run]
Then:  python3 assets/textures/generate_atlas.py   and   cbuild
Backups: *.before_poison. Writes nothing unless every required anchor is found.
"""
import math
import re
import sys
from pathlib import Path

MARK = "REDSTONE_POISON_POTION"
DRY = "--dry-run" in sys.argv
ROOT = Path.cwd()
COLOR = 0x4E9331   # vanilla poison potion colour


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name, under=".", must=True):
    hits = [p for p in (ROOT / under).rglob(name)
            if p.is_file() and ".before" not in p.name and ".bak" not in p.name and "build" not in p.relative_to(ROOT).parts]
    if len(hits) > 1:
        src = [p for p in hits if p.relative_to(ROOT).parts[0] == "src"]
        if len(src) == 1:
            hits = src
    if len(hits) == 1:
        return hits[0]
    if must:
        die(f"{name} found {len(hits)} times (expected 1). Run from the project root.")
    return None


inv_h, inv_c = find("Inventory.hpp", "src"), find("Inventory.cpp", "src")
gen_p, atl_h, lay_h = find("generate_atlas.py", "assets"), find("TextureAtlas.hpp", "src"), find("TextureAtlasLayout.hpp", "src")
drop_p, hand_p, ui_p = find("DroppedItems.cpp", "src"), find("HandRenderer.hpp", "src"), find("InventoryUI.cpp", "src")
main_p = find("main.cpp", "src")
wit_c = find("Witch.cpp", "src", False)
wit_h = find("Witch.hpp", "src", False)
paths = [inv_h, inv_c, gen_p, atl_h, lay_h, drop_p, hand_p, ui_p, main_p] + [p for p in (wit_c, wit_h) if p]
old = {p: p.read_text(encoding="utf-8") for p in paths}
new = dict(old)
warnings = []

if "PoisonPotion" in old[inv_h]:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if "SplashHealingPotion" not in old[inv_h] or "REDSTONE_SPLASH_ICONS" not in old[atl_h]:
    die("run apply_splash_potions.py and apply_splash_icons.py first.")
try:
    from PIL import Image
except ImportError:
    die("Pillow (PIL) is not installed: pip install pillow")
items = ROOT / "assets/textures/items"
for need in ("glass_bottle.png", "splash_potion.png", "potion_overlay.png"):
    if not (items / need).is_file():
        die(f"{items / need} is missing (copy it with mcassets.py first).")


def sub1(p, pattern, repl, label, required=True, flags=re.M):
    found = list(re.finditer(pattern, new[p], flags))
    if len(found) != 1:
        if required:
            die(f"anchor '{label}' found {len(found)} times in {p.name} (expected 1).")
        warnings.append(f"skipped: anchor '{label}' not found in {p.name}.")
        return False
    m = found[0]
    new[p] = new[p][:m.start()] + repl(m) + new[p][m.end():]
    return True


# ---------------- Inventory.hpp ----------------
t = new[inv_h]
base = t.find("enum class CraftItem")
mc = re.search(r"^([ \t]*)Count = (\d+)([ \t]*//[^\n]*)?\n", t[base:], re.M) if base >= 0 else None
if not mc:
    die("Inventory.hpp: 'Count = N' of CraftItem not found.")
ID, ind = int(mc.group(2)), mc.group(1)
t = (t[:base + mc.start()]
     + f"{ind}PoisonPotion = {ID},   // {MARK}\n{ind}SplashPoisonPotion = {ID + 1},   // {MARK}\n{ind}Count = {ID + 2}\n"
     + t[base + mc.end():])
new[inv_h] = t
sub1(inv_h, r"(inline bool isDrinkablePotion\(CraftItem item\) \{.*?)(;[ \t]*\n\})",
     lambda m: m.group(1) + f"\n        || item == CraftItem::PoisonPotion;   // {MARK}\n}}", "isDrinkablePotion", flags=re.S)
sub1(inv_h, r"(inline CraftItem splashFromPotion\(CraftItem potion\) \{\s*switch \(potion\) \{\n)",
     lambda m: m.group(1) + f"    case CraftItem::PoisonPotion: return CraftItem::SplashPoisonPotion;   // {MARK}\n", "splashFromPotion")
sub1(inv_h, r"(inline CraftItem potionFromSplash\(CraftItem splash\) \{\s*switch \(splash\) \{\n)",
     lambda m: m.group(1) + f"    case CraftItem::SplashPoisonPotion: return CraftItem::PoisonPotion;   // {MARK}\n", "potionFromSplash")

# ---------------- Inventory.cpp: names ----------------
sub1(inv_c, r'^([ \t]*)case CraftItem::SplashHealingPotion:\s*return "Splash Potion of Healing";[^\n]*\n',
     lambda m: m.group(0) + f'{m.group(1)}case CraftItem::PoisonPotion: return "Potion of Poison";   // {MARK}\n'
     f'{m.group(1)}case CraftItem::SplashPoisonPotion: return "Splash Potion of Poison";   // {MARK}\n', "item names")

# ---------------- atlas tiles ----------------
g = new[gen_p]
m = re.search(r"PATCHED_UI_TILES = \((.*?)\n\)\n", g, re.S)
if not m:
    die("PATCHED_UI_TILES not found in generate_atlas.py")
TILE = max(int(x) for x in re.findall(r"^\s*\((\d+),\s*\"", m.group(1), re.M)) + 1
g = (g[:m.end(1)] + f'\n    ({TILE}, "items/poison_potion.png", "Potion of poison"),   # {MARK}'
     f'\n    ({TILE + 1}, "items/splash_poison_potion.png", "Splash potion of poison"),   # {MARK}' + g[m.end(1):])
rows = math.ceil((TILE + 2) / 6)
mr = re.search(r"^UI_ROWS = (\d+)", g, re.M)
if not mr:
    die("UI_ROWS not found in generate_atlas.py")
g = g[:mr.start(1)] + str(max(int(mr.group(1)), rows)) + g[mr.end(1):]
new[gen_p] = g
l = new[lay_h]
ml = re.search(r"constexpr int UiRows = (\d+);", l)
if not ml:
    die("UiRows not found in TextureAtlasLayout.hpp")
new[lay_h] = l[:ml.start(1)] + str(max(int(ml.group(1)), rows)) + l[ml.end(1):]
h = new[atl_h]
me = re.search(r"enum class UiTextureTile : int \{\n(.*?)\n\};", h, re.S)
if not me:
    die("enum UiTextureTile not found in TextureAtlas.hpp")
blines = me.group(1).split("\n")
while blines and not blines[-1].strip():
    blines.pop()
ml_ = re.match(r"^(\s*\w+(?:[ \t]*=[ \t]*\d+)?)(\s*,)?(\s*//.*)?$", blines[-1])
if not ml_:
    die("could not read the last enumerator of UiTextureTile")
blines[-1] = ml_.group(1) + "," + (ml_.group(3) or "")
blines.append(f"    PoisonPotion = {TILE},   // {MARK}")
blines.append(f"    SplashPoisonPotion = {TILE + 1}   // {MARK}")
new[atl_h] = h[:me.start(1)] + "\n".join(blines) + h[me.end(1):]
warnings.append(f"CraftItem ids {ID}, {ID + 1}; UI tiles {TILE}, {TILE + 1}; UiRows {rows}.")

# ---------------- icons: dropped / hand / inventory ----------------
case_pat = (r"^([ \t]*)case CraftItem::SplashHealingPotion:\s*return\s+static_cast<int>\(\s*UiTextureTile::SplashHealingPotion\s*\)\s*;[^\n]*\n")


def case_lines(m):
    i = m.group(1)
    return (m.group(0)
            + f"{i}case CraftItem::PoisonPotion: return static_cast<int>(UiTextureTile::PoisonPotion);   // {MARK}\n"
            + f"{i}case CraftItem::SplashPoisonPotion: return static_cast<int>(UiTextureTile::SplashPoisonPotion);   // {MARK}\n")


sub1(drop_p, case_pat, case_lines, "dropped icon switch")
sub1(hand_p, case_pat, case_lines, "hand icon switch")
sub1(drop_p, r'^([ \t]*)\{CraftItem::SplashHealingPotion,[^\n]*\n',
     lambda m: m.group(0) + f'{m.group(1)}{{CraftItem::PoisonPotion, {{"poison_potion", "speed_potion"}}}},   // {MARK}\n'
     f'{m.group(1)}{{CraftItem::SplashPoisonPotion, {{"splash_poison_potion", "splash_speed_potion"}}}},   // {MARK}\n',
     "3D icon list", required=False)
if not sub1(ui_p, r"(\bisSplashPotion\(item\))",
            lambda m: m.group(1) + f" || item == CraftItem::PoisonPotion /* {MARK} */", "inventory icon condition", required=False):
    sub1(ui_p, r"(\bitem == CraftItem::SlownessPotion)(?=[ \t]*\|\||[ \t]*\n[ \t]*\|\|)",
         lambda m: m.group(1) + f" || item == CraftItem::PoisonPotion /* {MARK} */", "inventory icon condition (fallback)")
sub1(ui_p, r"^([ \t]*): item == CraftItem::SplashHealingPotion\s*\?\s*UiTextureTile::SplashHealingPotion[^\n]*\n",
     lambda m: m.group(0) + f"{m.group(1)}: item == CraftItem::PoisonPotion ? UiTextureTile::PoisonPotion   // {MARK}\n"
     f"{m.group(1)}: item == CraftItem::SplashPoisonPotion ? UiTextureTile::SplashPoisonPotion   // {MARK}\n", "inventory icon tile")

# ---------------- main.cpp ----------------
sub1(main_p, r"(item\.craftItem == CraftItem::)Gunpowder\);",
     lambda m: f"{m.group(1)}SpiderEye ||   // {MARK}: poison\n" + " " * 16 + f"{m.group(1)}Gunpowder);", "brewing ingredient list")
sub1(main_p, r"^([ \t]*)case CraftItem::RabbitFoot:\s*inputPotion = CraftItem::AwkwardPotion;\s*outputPotion = CraftItem::JumpBoostPotion;\s*break;\n",
     lambda m: m.group(0) + f"{m.group(1)}case CraftItem::SpiderEye: // {MARK}\n{m.group(1)}    inputPotion = CraftItem::AwkwardPotion;\n"
     f"{m.group(1)}    outputPotion = CraftItem::PoisonPotion;\n{m.group(1)}    break;\n", "brewing recipe")
sub1(main_p, r"^([ \t]*)case CraftItem::WaterBreathingPotion:\s*return CraftItem::HarmingPotion;",
     lambda m: f"{m.group(1)}case CraftItem::PoisonPotion: // {MARK}: fermented spider eye\n" + m.group(0), "fermented spider eye -> harming")
sub1(main_p, r"^([ \t]*)case CraftItem::HarmingPotion:\s*splashTimed = false;",
     lambda m: f"{m.group(1)}case CraftItem::PoisonPotion: // {MARK}\n{m.group(1)}    splashEffect = EffectType::Poison;\n"
     f"{m.group(1)}    splashSeconds = 45.0f;\n{m.group(1)}    splashRed = 0.31f;\n{m.group(1)}    splashGreen = 0.58f;\n"
     f"{m.group(1)}    splashBlue = 0.19f;\n{m.group(1)}    break;\n" + m.group(0), "splash switch")
sub1(main_p, r"^([ \t]*)\} else if \(heldPotion\.craftItem == CraftItem::WeaknessPotion\) \{\n",
     lambda m: f"{m.group(1)}}} else if (heldPotion.craftItem == CraftItem::PoisonPotion) {{ // {MARK}\n"
     f"{m.group(1)}    statusEffects.add(EffectType::Poison, 45.0f);\n" + m.group(0), "drink branch")
if wit_c and wit_h:
    sub1(main_p, r"^([ \t]*)Witch::PlayerWeakened = statusEffects\.active\(EffectType::Weakness\);\n",
         lambda m: m.group(0) + f"{m.group(1)}Witch::PlayerPoisoned = statusEffects.active(EffectType::Poison); // {MARK}\n"
         f"{m.group(1)}Witch::PlayerHealth = survival.health();\n", "witch polling block")
    sub1(wit_h, r"^([ \t]*)static inline bool PlayerWeakened\{false\};\n",
         lambda m: m.group(0) + f"{m.group(1)}static inline bool PlayerPoisoned{{false}};   // {MARK}\n"
         f"{m.group(1)}static inline float PlayerHealth{{20.0f}};\n", "Witch.hpp statics")
    sub1(wit_c, r"^([ \t]*)\} else if \(horizontal <= 3\.0f && !PlayerWeakened && chance\(\) < 0\.25f\) \{\n",
         lambda m: f"{m.group(1)}}} else if (PlayerHealth >= 8.0f && !PlayerPoisoned) {{ // {MARK}: vanilla order\n"
         f"{m.group(1)}    item = CraftItem::SplashPoisonPotion;\n" + m.group(0), "Witch throw choice")
else:
    warnings.append("Witch files not found: the witch will not throw poison (run apply_witch.py, then this script again is not needed: re-run after).")

# ---------------- icon images ----------------
overlay = Image.open(items / "potion_overlay.png").convert("RGBA")


def make(bottle_name):
    bottle = Image.open(items / bottle_name).convert("RGBA")
    layer = overlay.resize(bottle.size)
    r, g_, b = (COLOR >> 16) & 255, (COLOR >> 8) & 255, COLOR & 255
    px = layer.load()
    for y in range(layer.height):
        for x in range(layer.width):
            pr, pg, pb, pa = px[x, y]
            px[x, y] = (pr * r // 255, pg * g_ // 255, pb * b // 255, pa)
    return Image.alpha_composite(bottle, layer)


if DRY:
    print(f"{MARK}: would patch {sum(1 for p in paths if new[p] != old[p])} files and write 2 icons.")
    for w in warnings:
        print("  note:", w)
    sys.exit(0)
for p in paths:
    if new[p] != old[p]:
        bk = p.with_name(p.name + ".before_poison")
        if not bk.exists():
            bk.write_text(old[p], encoding="utf-8")
        p.write_text(new[p], encoding="utf-8")
make("glass_bottle.png").save(items / "poison_potion.png")
make("splash_potion.png").save(items / "splash_poison_potion.png")
print(f"{MARK}: done.")
for w in warnings:
    print("  note:", w)
print("Next: python3 assets/textures/generate_atlas.py   then   cbuild")
