#!/usr/bin/env python3
"""REDSTONE_SLOW_FALLING: phantom membrane + potion of slow falling.

 * Phantom drops 0-1 Phantom Membrane when it dies.
 * Brewing: Phantom Membrane + Awkward Potion -> Potion of Slow Falling (+ fermented spider eye -> Slowness).
 * Drinking it gives the Slow Falling effect (90 s): you sink slowly (1.5 blocks/s max) and take no fall damage.
 * New CraftItems, UI tiles, effect icon (gui/slow_falling.png), hand / dropped / inventory icons.
 * assets/textures/items/slow_falling_potion.png is composed from glass_bottle.png + tinted potion_overlay.png.
Run from the project root:  python3 apply_slow_falling.py [--dry-run]
Then:  python3 assets/textures/generate_atlas.py   and   cbuild
Backups: *.before_slow_falling. Writes nothing unless every required anchor is found.
"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_SLOW_FALLING"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name, must=True):
    hits = [h for h in Path(".").rglob(name)
            if ".before" not in h.name and ".bak" not in h.name and "build" not in h.parts]
    for h in hits:
        if h.parts[:1] == ("src",) and len(h.parts) == 2:
            return h
    for h in hits:
        if h.parts[:3] == ("assets", "textures", name):
            return h
    if len(hits) > 1:
        in_src = [h for h in hits if h.parts[:1] == ("src",)]
        if len(in_src) == 1:
            hits = in_src
    if len(hits) == 1:
        return hits[0]
    if must:
        die(f"{name} not found exactly once ({len(hits)} found: {', '.join(map(str, hits))}). Run from the project root.")
    return None


inv_h, inv_c = find("Inventory.hpp"), find("Inventory.cpp")
atl_h, gen_p = find("TextureAtlas.hpp"), find("generate_atlas.py")
dr_c, hand_h = find("DroppedItems.cpp"), find("HandRenderer.hpp")
ui_c, uia_h, uia_c = find("InventoryUI.cpp"), find("UiAssets.hpp"), find("UiAssets.cpp")
eff_h, main_p = find("StatusEffects.hpp"), find("main.cpp")
pl_h, pl_c = find("Player.hpp"), find("Player.cpp")
ph_c = find("Phantom.cpp")
layout_h = find("TextureAtlasLayout.hpp", False)
files = [inv_h, inv_c, atl_h, gen_p, dr_c, hand_h, ui_c, uia_h, uia_c, eff_h, main_p, pl_h, pl_c, ph_c]
texts = {p: p.read_text(encoding="utf-8") for p in files}
if any(MARK in t for t in texts.values()) or "PhantomMembrane" in texts[inv_h]:
    print(f"{MARK}: already applied.")
    sys.exit(0)
warnings = []


def sub1(p, pattern, repl, label, required=True, flags=re.M):
    """Replace exactly one regex match; repl is a function(match) -> str."""
    found = list(re.finditer(pattern, texts[p], flags))
    if len(found) != 1:
        if required:
            die(f"anchor '{label}' found {len(found)} times in {p} (expected 1).")
        warnings.append(f"skipped (anchor '{label}' not found in {p.name}).")
        return False
    m = found[0]
    texts[p] = texts[p][:m.start()] + repl(m) + texts[p][m.end():]
    return True


# ---------------- Inventory.hpp: ids, drinkable ----------------
base = texts[inv_h].find("enum class CraftItem")
m_cnt = re.search(r"^([ \t]*)Count = (\d+)\n", texts[inv_h][base:], re.M) if base >= 0 else None
if not m_cnt:
    die("Inventory.hpp: 'Count = N' of CraftItem not found.")
ID, ind = int(m_cnt.group(2)), m_cnt.group(1)
texts[inv_h] = (texts[inv_h][:base + m_cnt.start()]
                + f"{ind}PhantomMembrane = {ID},   // {MARK}\n{ind}SlowFallingPotion = {ID + 1},   // {MARK}\n"
                + f"{ind}Count = {ID + 2}\n" + texts[inv_h][base + m_cnt.end():])
sub1(inv_h, r"item == CraftItem::InvisibilityPotion;",
     lambda m: "item == CraftItem::InvisibilityPotion || item == CraftItem::SlowFallingPotion;",
     "isDrinkablePotion end")

# ---------------- Inventory.cpp: names ----------------
sub1(inv_c, r'^([ \t]*)case CraftItem::InvisibilityPotion:\s*return "Potion of Invisibility";[^\n]*\n',
     lambda m: m.group(0) + f'{m.group(1)}case CraftItem::PhantomMembrane:\n{m.group(1)}    return "Phantom Membrane"; // {MARK}\n'
     f'{m.group(1)}case CraftItem::SlowFallingPotion:\n{m.group(1)}    return "Potion of Slow Falling"; // {MARK}\n',
     "item names")

# ---------------- atlas tiles ----------------
g = texts[gen_p]
b0 = g.find("PATCHED_UI_TILES = (")
b1 = g.find("\n)\n", b0) if b0 >= 0 else -1
if b0 < 0 or b1 < 0:
    die("generate_atlas.py: PATCHED_UI_TILES not found.")
ents = list(re.finditer(r"^[ \t]*\((\d+), \"[^\n]*\n", g[b0:b1 + 1], re.M))
if not ents:
    die("generate_atlas.py: PATCHED_UI_TILES is empty.")
TILE = max(int(e.group(1)) for e in ents) + 1
last_end = b0 + ents[-1].end()
texts[gen_p] = (g[:last_end]
                + f'    ({TILE}, "items/phantom_membrane.png", "Phantom membrane"),   # {MARK}\n'
                + f'    ({TILE + 1}, "items/slow_falling_potion.png", "Potion of slow falling"),   # {MARK}\n'
                + g[last_end:])
m_rows = re.search(r"^UI_ROWS = (\d+)", g, re.M)
if not m_rows or int(m_rows.group(1)) * 6 <= TILE + 1:
    die(f"generate_atlas.py: UI_ROWS too small for tile {TILE + 1} (raise UI_ROWS here and UiRows in TextureAtlasLayout.hpp).")
if layout_h:
    m_lay = re.search(r"UiRows = (\d+)", layout_h.read_text(encoding="utf-8"))
    if m_lay and int(m_lay.group(1)) * 6 <= TILE + 1:
        die(f"TextureAtlasLayout.hpp: UiRows = {m_lay.group(1)} is too small for tile {TILE + 1}.")
t = texts[atl_h]
e0 = t.find("enum class UiTextureTile")
e1 = t.find("\n};", e0)
if e0 < 0 or e1 < 0:
    die("TextureAtlas.hpp: UiTextureTile enum not found.")
mm = list(re.finditer(r"^([ \t]*)(\w+)(,?)([ \t]*//[^\n]*)?$", t[e0:e1], re.M))
if not mm:
    die("TextureAtlas.hpp: no enumerator found.")
lm = mm[-1]
texts[atl_h] = (t[:e0 + lm.start()] + f"{lm.group(1)}{lm.group(2)},{lm.group(4) or ''}\n"
                f"{lm.group(1)}PhantomMembrane,   // {MARK}: tile {TILE}\n"
                f"{lm.group(1)}SlowFallingPotion   // {MARK}: tile {TILE + 1}" + t[e0 + lm.end():])
warnings.append(f"CraftItem ids {ID}, {ID + 1}; UI tiles {TILE}, {TILE + 1}.")

# ---------------- icons: dropped / hand / inventory ----------------
def icon_cases(m):
    i = m.group(1)
    return (m.group(0)
            + f"{i}case CraftItem::PhantomMembrane:\n{i}    return static_cast<int>(UiTextureTile::PhantomMembrane); // {MARK}\n"
            + f"{i}case CraftItem::SlowFallingPotion:\n{i}    return static_cast<int>(UiTextureTile::SlowFallingPotion); // {MARK}\n")


icon_pat = (r"^([ \t]*)case CraftItem::InvisibilityPotion:\s*return static_cast<int>\(UiTextureTile::InvisibilityPotion\);[^\n]*\n")
sub1(dr_c, icon_pat, icon_cases, "dropped icon")
sub1(hand_h, icon_pat, icon_cases, "hand icon")
sub1(dr_c, r'^([ \t]*)\{CraftItem::InvisibilityPotion,\s*\{"invisibility_potion", "night_vision_potion", "speed_potion"\}\},\n',
     lambda m: m.group(0) + f'{m.group(1)}{{CraftItem::SlowFallingPotion, {{"slow_falling_potion", "speed_potion"}}}},   // {MARK}\n'
     f'{m.group(1)}{{CraftItem::PhantomMembrane, {{"phantom_membrane"}}}},   // {MARK}\n',
     "3D icon list", required=False)
sub1(ui_c, r"^([ \t]*)item == CraftItem::InvisibilityPotion // INVISIBILITY\n",
     lambda m: m.group(0) + f"{m.group(1)}|| item == CraftItem::PhantomMembrane || item == CraftItem::SlowFallingPotion   // {MARK}\n",
     "inventory icon condition")
sub1(ui_c, r"^([ \t]*)\? UiTextureTile::InvisibilityPotion // INVISIBILITY\n",
     lambda m: m.group(0) + f"{m.group(1)[:-2]}: item == CraftItem::PhantomMembrane ? UiTextureTile::PhantomMembrane\n"
     f"{m.group(1)[:-2]}: item == CraftItem::SlowFallingPotion ? UiTextureTile::SlowFallingPotion\n",
     "inventory icon tile")

# ---------------- effect: enum, info, icon ----------------
sub1(eff_h, r"^([ \t]*)Absorption,\n[ \t]*Count\n",
     lambda m: f"{m.group(1)}Absorption,\n{m.group(1)}SlowFalling,   // {MARK}\n{m.group(1)}Count\n", "EffectType enum")
sub1(eff_h, r'^([ \t]*)case EffectType::Absorption:\s*return \{"Absorption", true\};\n',
     lambda m: m.group(0) + f'{m.group(1)}case EffectType::SlowFalling:\n{m.group(1)}    return {{"Slow Falling", true}};\n', "effectInfo")
sub1(ui_c, r"^([ \t]*)case EffectType::DolphinsGrace:\s*return assets\.dolphinsGraceEffectIcon;\n",
     lambda m: m.group(0) + f"{m.group(1)}case EffectType::SlowFalling:\n{m.group(1)}    return assets.slowFallingEffectIcon; // {MARK}\n",
     "effect icon switch")
sub1(uia_h, r"^([ \t]*)GLuint dolphinsGraceEffectIcon\{0\};[^\n]*\n",
     lambda m: m.group(0) + f"{m.group(1)}GLuint slowFallingEffectIcon{{0}};   // gui/slow_falling.png ({MARK})\n", "UiAssets.hpp icon")
sub1(uia_c, r'^([ \t]*)assets\.dolphinsGraceEffectIcon\s*=\s*loadFirstTexture\("dolphins_grace\.png",\s*\{directory \+ "/gui/dolphins_grace\.png"\}\);\n',
     lambda m: m.group(0) + f'{m.group(1)}assets.slowFallingEffectIcon = // {MARK}\n'
     f'{m.group(1)}    loadFirstTexture("slow_falling.png", {{directory + "/gui/slow_falling.png"}});\n', "UiAssets.cpp load")

# ---------------- main.cpp: brewing, drinking, fall ----------------
sub1(main_p, r"^([ \t]*)\|\| item\.craftItem == CraftItem::RabbitFoot[^\n]*\n",
     lambda m: m.group(0) + f"{m.group(1)}|| item.craftItem == CraftItem::PhantomMembrane // slow falling ({MARK})\n",
     "brewing ingredient list")
sub1(main_p, r"^([ \t]*)case CraftItem::RabbitFoot:\s*inputPotion = CraftItem::AwkwardPotion;\s*outputPotion = CraftItem::JumpBoostPotion;\s*break;\n",
     lambda m: m.group(0) + f"{m.group(1)}case CraftItem::PhantomMembrane: // {MARK}\n{m.group(1)}    inputPotion = CraftItem::AwkwardPotion;\n"
     f"{m.group(1)}    outputPotion = CraftItem::SlowFallingPotion;\n{m.group(1)}    break;\n", "brewing recipe")
sub1(main_p, r"^([ \t]*)(case CraftItem::FireResistancePotion:)(\s*return CraftItem::SlownessPotion;)",
     lambda m: f"{m.group(1)}case CraftItem::SlowFallingPotion: // {MARK}: fermented spider eye\n{m.group(1)}{m.group(2)}{m.group(3)}",
     "fermented spider eye", required=False)
sub1(main_p, r"^([ \t]*)\} else if \(heldPotion\.craftItem == CraftItem::WeaknessPotion\) \{\n",
     lambda m: f"{m.group(1)}}} else if (heldPotion.craftItem == CraftItem::SlowFallingPotion) {{ // {MARK}\n"
     f"{m.group(1)}    statusEffects.add(EffectType::SlowFalling, 90.0f);\n" + m.group(0), "drink branch")
sub1(main_p, r"^([ \t]*)player\.setJumpMultiplier\(1\.0f \+ statusEffects\.jumpBoostExtra\(\)\);[^\n]*\n",
     lambda m: m.group(0) + f"{m.group(1)}player.setSlowFalling(statusEffects.active(EffectType::SlowFalling)); // {MARK}\n",
     "setJumpMultiplier call")
sub1(main_p, r"^([ \t]*)float landingDistance = player\.takeLandingDistance\(\);\n",
     lambda m: m.group(0) + f"{m.group(1)}if (statusEffects.active(EffectType::SlowFalling))\n{m.group(1)}    landingDistance = 0.0f; // {MARK}: no fall damage\n",
     "landing distance")

# ---------------- POTION_FX swirl colours (the table is sized by the number of effects) ----------------
sub1(main_p, r"static_assert\(StatusEffects::TypeCount == 14,", lambda m: "static_assert(StatusEffects::TypeCount == 15,", "POTION_FX static_assert")
sub1(main_p, r"static constexpr float EffectColors\[14\]\[3\] = \{", lambda m: "static constexpr float EffectColors[15][3] = {", "EffectColors size")
sub1(main_p, r"^([ \t]*)\{0\.15f, 0\.32f, 0\.65f\},[ \t]*// Absorption\n",
     lambda m: m.group(0) + f"{m.group(1)}{{0.95f, 0.81f, 0.73f}},   // Slow Falling ({MARK})\n", "EffectColors Absorption row")

# ---------------- Player: slow descent ----------------
sub1(pl_h, r"^([ \t]*)float takeLandingDistance\(\);[^\n]*\n",
     lambda m: m.group(0) + f"{m.group(1)}void setSlowFalling(bool value) {{ slowFalling = value; }}   // {MARK}\n{m.group(1)}bool slowFalling{{false}};\n",
     "Player.hpp takeLandingDistance")
sub1(pl_c, r"^([ \t]*)movementVelocity\.y = std::max\(movementVelocity\.y - Gravity \* dt, -MaximumFallSpeed\);\n",
     lambda m: f"{m.group(1)}// {MARK}: slow falling = a quarter of the gravity, at most 1.5 blocks/s\n"
     f"{m.group(1)}movementVelocity.y = std::max(movementVelocity.y - Gravity * (slowFalling ? 0.25f : 1.0f) * dt,\n"
     f"{m.group(1)}                               -(slowFalling ? 1.5f : MaximumFallSpeed));\n", "Player.cpp gravity")

# ---------------- Phantom drop ----------------
sub1(ph_c, r"^([ \t]*)if \(died\)\s*flight = \{0\.0f, 0\.0f, 0\.0f\};[^\n]*\n",
     lambda m: m.group(0) + f"{m.group(1)}if (died && AiMath::randomInt(2) > 0)   // {MARK}: 0-1 phantom membrane\n"
     f"{m.group(1)}    pendingDrops.push_back({{Block::Air, 1, ToolType::None, 0, CraftItem::PhantomMembrane}});\n", "Phantom drop")

# ---------------- icon file ----------------
items_dir = Path("assets/textures/items")
potion_png = items_dir / "slow_falling_potion.png"
make_icon = not potion_png.exists()
if make_icon:
    for need in ("glass_bottle.png", "potion_overlay.png"):
        if not (items_dir / need).is_file():
            warnings.append(f"{items_dir / need} missing: slow_falling_potion.png will not be generated "
                            "(the tile falls back to a placeholder).")
            make_icon = False
if not (items_dir / "phantom_membrane.png").is_file():
    warnings.append("assets/textures/items/phantom_membrane.png is missing (the membrane icon will be a placeholder).")

if DRY:
    print(f"{MARK}: would patch {len(files)} files" + (" and create slow_falling_potion.png" if make_icon else "") + ".")
    for w in warnings:
        print("  note:", w)
    sys.exit(0)

for p, txt in texts.items():
    bk = p.with_name(p.name + ".before_slow_falling")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(txt, encoding="utf-8")
if make_icon:
    try:
        from PIL import Image
        bottle = Image.open(items_dir / "glass_bottle.png").convert("RGBA")
        overlay = Image.open(items_dir / "potion_overlay.png").convert("RGBA").resize(bottle.size)
        r, gc, b = 0xF3, 0xCF, 0xB9   # vanilla potion colour of Slow Falling
        px = overlay.load()
        for y in range(overlay.height):
            for x in range(overlay.width):
                pr, pg, pb, pa = px[x, y]
                px[x, y] = (pr * r // 255, pg * gc // 255, pb * b // 255, pa)
        Image.alpha_composite(bottle, overlay).save(potion_png)
    except Exception as error:   # PIL missing or a bad PNG: not fatal
        warnings.append(f"could not generate {potion_png}: {error}")
print(f"{MARK}: done.")
for w in warnings:
    print("  note:", w)
print("Next: python3 assets/textures/generate_atlas.py   then   cbuild")
