#!/usr/bin/env python3
"""REDSTONE_TRIDENT_ITEM: the trident as an item you can throw.
 * New CraftItem "Trident" with its icon (assets/textures/items/trident.png) in inventory, hand and drops.
 * Hold the right mouse button with a trident in hand for 0.5 s and release: it flies (8 damage, like the
   drowned's) with the model from apply_trident_model.py. A trident that hits a mob comes back to your
   inventory (like Loyalty); one stuck in a block is picked up by walking next to it.
 * Starter kit (the same block that tops up the bow): you start with 1 trident.
Needs: apply_poison_potion.py, apply_drowned_trident.py (and the trident model script for the look).
Run from the project root:  python3 apply_trident_item.py [--dry-run]
Then:  python3 assets/textures/generate_atlas.py   and   cbuild
Backups: *.before_tridentitem. Writes nothing unless every anchor is found."""
import math
import re
import sys
from pathlib import Path

MARK = "REDSTONE_TRIDENT_ITEM"
DRY = "--dry-run" in sys.argv
ROOT = Path.cwd()


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name, under="src"):
    hits = [p for p in (ROOT / under).rglob(name)
            if p.is_file() and ".before" not in p.name and "build" not in p.relative_to(ROOT).parts]
    if len(hits) > 1:
        src = [p for p in hits if p.relative_to(ROOT).parts[0] == "src"]
        if len(src) == 1:
            hits = src
    if len(hits) != 1:
        die(f"{name} found {len(hits)} times (expected 1). Run from the project root.")
    return hits[0]


inv_h, inv_c = find("Inventory.hpp"), find("Inventory.cpp")
gen_p, atl_h, lay_h = find("generate_atlas.py", "assets"), find("TextureAtlas.hpp"), find("TextureAtlasLayout.hpp")
drop_p, hand_p, ui_p = find("DroppedItems.cpp"), find("HandRenderer.hpp"), find("InventoryUI.cpp")
main_p, arrow_h = find("main.cpp"), find("Arrow.hpp")
paths = [inv_h, inv_c, gen_p, atl_h, lay_h, drop_p, hand_p, ui_p, main_p]
old = {p: p.read_text(encoding="utf-8") for p in paths}
new = dict(old)

if "CraftItem::Trident" in old[main_p] or "Trident" in old[inv_h]:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if "REDSTONE_POISON_POTION" not in old[inv_h]:
    die("run apply_poison_potion.py first.")
if "isTrident" not in arrow_h.read_text(encoding="utf-8"):
    die("run apply_drowned_trident.py first.")
icon = ROOT / "assets/textures/items/trident.png"
if not icon.is_file():
    die(f"{icon} is missing (copy it with mcassets.py first).")


def sub1(p, pattern, repl, label, flags=re.M):
    found = list(re.finditer(pattern, new[p], flags))
    if len(found) != 1:
        die(f"anchor '{label}' found {len(found)} times in {p.name} (expected 1).")
    m = found[0]
    new[p] = new[p][:m.start()] + repl(m) + new[p][m.end():]


# ---------------- Inventory.hpp / .cpp ----------------
t = new[inv_h]
base = t.find("enum class CraftItem")
mc = re.search(r"^([ \t]*)Count = (\d+)([ \t]*//[^\n]*)?\n", t[base:], re.M) if base >= 0 else None
if not mc:
    die("Inventory.hpp: 'Count = N' of CraftItem not found.")
ID, ind = int(mc.group(2)), mc.group(1)
new[inv_h] = (t[:base + mc.start()] + f"{ind}Trident = {ID},   // {MARK}\n{ind}Count = {ID + 1}\n" + t[base + mc.end():])
sub1(inv_c, r'^([ \t]*)case CraftItem::SplashPoisonPotion:\s*return "Splash Potion of Poison";[^\n]*\n',
     lambda m: m.group(0) + f'{m.group(1)}case CraftItem::Trident: return "Trident";   // {MARK}\n', "item names")

# ---------------- atlas tile ----------------
g = new[gen_p]
m = re.search(r"PATCHED_UI_TILES = \((.*?)\n\)\n", g, re.S)
if not m:
    die("PATCHED_UI_TILES not found in generate_atlas.py")
TILE = max(int(x) for x in re.findall(r"^\s*\((\d+),\s*\"", m.group(1), re.M)) + 1
g = g[:m.end(1)] + f'\n    ({TILE}, "items/trident.png", "Trident"),   # {MARK}' + g[m.end(1):]
rows = math.ceil((TILE + 1) / 6)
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
blines.append(f"    Trident = {TILE}   // {MARK}")
new[atl_h] = h[:me.start(1)] + "\n".join(blines) + h[me.end(1):]

# ---------------- icons ----------------
case_pat = r"^([ \t]*)case CraftItem::SplashPoisonPotion:[^\n]*\n"


def case_line(m):
    return m.group(0) + f"{m.group(1)}case CraftItem::Trident: return static_cast<int>(UiTextureTile::Trident);   // {MARK}\n"


sub1(drop_p, case_pat, case_line, "dropped icon switch")
sub1(hand_p, case_pat, case_line, "hand icon switch")
sub1(ui_p, r"item == CraftItem::PoisonPotion /\* REDSTONE_POISON_POTION \*/",
     lambda m: m.group(0) + f" || item == CraftItem::Trident /* {MARK} */", "inventory icon condition")
sub1(ui_p, r"^([ \t]*): item == CraftItem::SplashPoisonPotion \? UiTextureTile::SplashPoisonPotion[^\n]*\n",
     lambda m: m.group(0) + f"{m.group(1)}: item == CraftItem::Trident ? UiTextureTile::Trident   // {MARK}\n", "inventory icon tile")

# ---------------- main.cpp ----------------
sub1(main_p, r"^([ \t]*)if \(inventory\.count\(CraftItem::Bow\) < 1\)\n[ \t]*inventory\.add\(CraftItem::Bow, 1\);\n",
     lambda m: m.group(0) + f"{m.group(1)}if (inventory.count(CraftItem::Trident) < 1) // {MARK}\n"
     f"{m.group(1)}    inventory.add(CraftItem::Trident, 1);\n", "starter kit")
sub1(main_p, r"if \(inventory\.add\(CraftItem::Arrow, 1\) == 0\) \{",
     lambda m: f"if (inventory.add(stuckArrow->isTrident() ? CraftItem::Trident : CraftItem::Arrow, 1) == 0) {{ // {MARK}",
     "arrow pickup")
sub1(main_p, r"^([ \t]*)shot->impact\(\);\n([ \t]*lastHitMob = struck;)",
     lambda m: f"{m.group(1)}if (shot->isTrident()) // {MARK}: it comes back to the thrower\n"
     f"{m.group(1)}    (void)inventory.add(CraftItem::Trident, 1);\n" + m.group(0), "arrow hits a mob")
THROW = f'''
        // {MARK}: hold the right mouse button with a trident for 0.5 s, release to throw it.
        {{
            static float tridentChargeSeconds = 0.0f;
            const std::size_t tridentSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& tridentHeld = inventory.slot(tridentSlot);
            const bool tridentUsable =
                tridentHeld.isCraftItem() && tridentHeld.craftItem == CraftItem::Trident &&
                tridentHeld.count > 0 && !inventoryOpen && !craftingOpen && !signEditorOpen &&
                !worldMouseBlockedUntilRelease;
            if (tridentUsable && rightMouseDown) {{
                tridentChargeSeconds = std::min(tridentChargeSeconds + deltaTime, 1.0f);
            }} else {{
                if (tridentUsable && tridentChargeSeconds >= 0.5f && inventory.remove(tridentSlot, 1)) {{
                    const Vec3 f = camera.forward();
                    auto thrownTrident = std::make_unique<Arrow>(
                        Vec3{{camera.position.x + f.x * 0.6f, camera.position.y - 0.1f + f.y * 0.6f,
                             camera.position.z + f.z * 0.6f}},
                        Vec3{{f.x * 32.0f, f.y * 32.0f, f.z * 32.0f}}, true, 8.0f);
                    thrownTrident->setTrident(true);
                    entityManager.spawn(std::move(thrownTrident));
                    soundManager.playGlobalSound(MobSound::BowShoot);
                }}
                tridentChargeSeconds = 0.0f;
            }}
        }}
'''
sub1(main_p, r"^([ \t]*)// WOLF_BEG_SHAKE: wolves tilt their heads", lambda m: THROW.lstrip("\n") + m.group(0), "wolf beg shake comment")

changed = [p for p in paths if new[p] != old[p]]
if DRY:
    print(f"{MARK}: dry-run OK, would patch {len(changed)} files (CraftItem id {ID}, UI tile {TILE}).")
    sys.exit(0)
for p in changed:
    (p.parent / (p.name + ".before_tridentitem")).write_text(old[p], encoding="utf-8")
    p.write_text(new[p], encoding="utf-8")
print(f"{MARK}: done. CraftItem id {ID}, UI tile {TILE}, UiRows {rows}.")
print("Next: python3 assets/textures/generate_atlas.py   then   cbuild")
