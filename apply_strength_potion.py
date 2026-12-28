#!/usr/bin/env python3
"""REDSTONE_STRENGTH_POTION: (1) the Brewing Stand burns 20 brews per Blaze Powder (the number of brews
left of the burning powder is kept in the fuel stack's 'durability', so it needs no save-format change;
planks still give 1 brew each); (2) Potion of Strength:
 * new effect Strength (+3 melee damage per level), HUD icon gui/strength.png, swirl colour;
 * Awkward Potion + Blaze Powder -> Potion of Strength (3:00); + Gunpowder -> Splash; + Fermented
   Spider Eye -> Potion of Weakness; the potion can be drunk or thrown;
 * works against overworld mobs and Nether mobs.
Needs apply_blaze_powder_brewing.py. Run from the project root. --dry-run supported.
Placeholder textures are created when missing (items/strength_potion.png, items/splash_strength_potion.png,
gui/strength.png): replace them with your own."""
import sys, shutil, struct, zlib, re
from pathlib import Path

MARK = "REDSTONE_STRENGTH_POTION"
P = {"inv_h": "src/Inventory.hpp", "inv_c": "src/Inventory.cpp", "tex_h": "src/TextureAtlas.hpp",
     "drop": "src/DroppedItems.cpp", "hand": "src/HandRenderer.hpp", "ui": "src/InventoryUI.cpp",
     "main": "src/main.cpp", "gen": "assets/textures/generate_atlas.py", "eff": "src/StatusEffects.hpp",
     "uia_h": "src/UiAssets.hpp", "uia_c": "src/UiAssets.cpp"}
paths = {k: Path(v) for k, v in P.items()}
for p in paths.values():
    if not p.exists():
        print(f"{MARK}: nothing changed. {p} not found (run from the project root)."); sys.exit(1)
T = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
if "REDSTONE_BLAZE_POWDER" not in T["inv_h"]:
    print(f"{MARK}: nothing changed. apply apply_blaze_powder_brewing.py first."); sys.exit(1)
if all(MARK in t for t in T.values()):
    print(f"{MARK}: already applied."); sys.exit(0)
if any(MARK in t for t in T.values()):
    print(f"{MARK}: nothing changed. partly applied; restore the .before_strength backups first."); sys.exit(1)
BP = "REDSTONE_BLAZE_POWDER"

FAILS = []
def rep(k, old, new):
    old = old.replace("@M@", MARK); new = new.replace("@M@", MARK)
    c = T[k].count(old)
    if c != 1:
        FAILS.append(f"  {paths[k]}: anchor {old[:90]!r} found {c} times (expected 1)"); return
    T[k] = T[k].replace(old, new, 1)

# ---- items
import re
_m = re.search(r"\n    Count = (\d+)\n\};", T["inv_h"])
if not _m:
    print(f"{MARK}: nothing changed. 'Count = N' at the end of enum CraftItem not found in src/Inventory.hpp."); sys.exit(1)
_n = int(_m.group(1))
T["inv_h"] = T["inv_h"].replace(_m.group(0),
    f"\n    StrengthPotion = {_n},       // {MARK}\n    SplashStrengthPotion = {_n+1}, // {MARK}\n    Count = {_n+2}\n}};", 1)
rep("inv_h", "        || item == CraftItem::PoisonPotion;   // REDSTONE_POISON_POTION\n",
    "        || item == CraftItem::PoisonPotion   // REDSTONE_POISON_POTION\n        || item == CraftItem::StrengthPotion;   // @M@\n")
rep("inv_h", "    case CraftItem::PoisonPotion: return CraftItem::SplashPoisonPotion;   // REDSTONE_POISON_POTION\n",
    "    case CraftItem::PoisonPotion: return CraftItem::SplashPoisonPotion;   // REDSTONE_POISON_POTION\n"
    "    case CraftItem::StrengthPotion: return CraftItem::SplashStrengthPotion;   // @M@\n")
rep("inv_h", "    case CraftItem::SplashPoisonPotion: return CraftItem::PoisonPotion;   // REDSTONE_POISON_POTION\n",
    "    case CraftItem::SplashPoisonPotion: return CraftItem::PoisonPotion;   // REDSTONE_POISON_POTION\n"
    "    case CraftItem::SplashStrengthPotion: return CraftItem::StrengthPotion;   // @M@\n")
rep("inv_c", '    case CraftItem::SplashPoisonPotion:\n        return "Splash Potion of Poison"; // REDSTONE_POISON_POTION\n',
    '    case CraftItem::SplashPoisonPotion:\n        return "Splash Potion of Poison"; // REDSTONE_POISON_POTION\n'
    '    case CraftItem::StrengthPotion:\n        return "Potion of Strength"; // @M@\n'
    '    case CraftItem::SplashStrengthPotion:\n        return "Splash Potion of Strength"; // @M@\n')
# ---- tiles: take the numbers after the highest tile already used (enum + generator + rows)
def _enum_max(text):
    m = re.search(r"enum class UiTextureTile\s*:\s*int\s*\{(.*?)\n\};", text, re.S)
    if not m:
        print(f"{MARK}: nothing changed. enum UiTextureTile not found in src/TextureAtlas.hpp."); sys.exit(1)
    cur = -1; top = -1
    for line in m.group(1).split("\n"):
        line = re.sub(r"//.*|/\*.*?\*/", "", line).strip()
        for ent in [e.strip() for e in line.split(",") if e.strip()]:
            mm = re.fullmatch(r"\w+\s*=\s*(\d+)", ent)
            cur = int(mm.group(1)) if mm else cur + 1
            top = max(top, cur)
    return m, top
_em, _top = _enum_max(T["tex_h"])
_gtop = max([int(x) for x in re.findall(r"^\s*\((\d{3,5}),\s*\"items/", T["gen"], re.M)] or [0])
_t1 = max(_top, _gtop) + 1
_t2 = _t1 + 1
_close = _em.end() - len("\n};")
T["tex_h"] = (T["tex_h"][:_close] + f"\n    StrengthPotion = {_t1},       // {MARK}\n    SplashStrengthPotion = {_t2}, // {MARK}"
              + T["tex_h"][_close:])
rep("gen", f'    (1364, "items/blaze_powder.png", "Blaze powder"),   # {BP}\n',
    f'    (1364, "items/blaze_powder.png", "Blaze powder"),   # {BP}\n'
    f'    ({_t1}, "items/strength_potion.png", "Potion of strength"),   # @M@\n'
    f'    ({_t2}, "items/splash_strength_potion.png", "Splash potion of strength"),   # @M@\n')
# atlas rows must reach the new tiles
if Path("src/TextureAtlasLayout.hpp").exists():
    _lay = Path("src/TextureAtlasLayout.hpp").read_text(encoding="utf-8")
    _mr = re.search(r"constexpr int UiRows = (\d+);", _lay)
    _need = -(-(_t2 + 1) // 6)
    if _mr and int(_mr.group(1)) < _need:
        T["lay"] = _lay.replace(_mr.group(0), f"constexpr int UiRows = {_need}; /* {MARK}: was {_mr.group(1)} */", 1)
        paths["lay"] = Path("src/TextureAtlasLayout.hpp")
        _g = T["gen"]; _mg = re.search(r"^UI_ROWS = (\d+)", _g, re.M)
        if not _mg:
            print(f"{MARK}: nothing changed. UI_ROWS not found in generate_atlas.py."); sys.exit(1)
        T["gen"] = _g.replace(_mg.group(0), f"UI_ROWS = {_need}  # {MARK}: was {_mg.group(1)} #", 1)
rep("drop", "    case CraftItem::SplashPoisonPotion: return static_cast<int>(UiTextureTile::SplashPoisonPotion);   // REDSTONE_POISON_POTION\n",
    "    case CraftItem::SplashPoisonPotion: return static_cast<int>(UiTextureTile::SplashPoisonPotion);   // REDSTONE_POISON_POTION\n"
    "    case CraftItem::StrengthPotion: return static_cast<int>(UiTextureTile::StrengthPotion);   // @M@\n"
    "    case CraftItem::SplashStrengthPotion: return static_cast<int>(UiTextureTile::SplashStrengthPotion);   // @M@\n")
rep("drop", '            {CraftItem::SplashPoisonPotion, {"splash_poison_potion", "splash_speed_potion"}},   // REDSTONE_POISON_POTION\n',
    '            {CraftItem::SplashPoisonPotion, {"splash_poison_potion", "splash_speed_potion"}},   // REDSTONE_POISON_POTION\n'
    '            {CraftItem::StrengthPotion, {"strength_potion", "speed_potion"}},   // @M@\n'
    '            {CraftItem::SplashStrengthPotion, {"splash_strength_potion", "splash_speed_potion"}},   // @M@\n')
rep("hand", "                    UiTextureTile::SplashPoisonPotion); // REDSTONE_POISON_POTION\n",
    "                    UiTextureTile::SplashPoisonPotion); // REDSTONE_POISON_POTION\n"
    "            case CraftItem::StrengthPotion: // @M@\n                return static_cast<int>(UiTextureTile::StrengthPotion);\n"
    "            case CraftItem::SplashStrengthPotion:\n                return static_cast<int>(UiTextureTile::SplashStrengthPotion);\n")
rep("ui", "item == CraftItem::PoisonPotion /* REDSTONE_POISON_POTION */ ||",
    "item == CraftItem::PoisonPotion /* REDSTONE_POISON_POTION */ || item == CraftItem::StrengthPotion /* @M@ */ ||")
rep("ui", "            : item == CraftItem::SplashPoisonPotion ? UiTextureTile::SplashPoisonPotion   // REDSTONE_POISON_POTION\n",
    "            : item == CraftItem::SplashPoisonPotion ? UiTextureTile::SplashPoisonPotion   // REDSTONE_POISON_POTION\n"
    "            : item == CraftItem::StrengthPotion ? UiTextureTile::StrengthPotion   // @M@\n"
    "            : item == CraftItem::SplashStrengthPotion ? UiTextureTile::SplashStrengthPotion   // @M@\n")
# ---- effect
rep("eff", "    SlowFalling, // REDSTONE_SLOW_FALLING\n    Count\n", "    SlowFalling, // REDSTONE_SLOW_FALLING\n    Strength,    // @M@\n    Count\n")
rep("eff", '    case EffectType::SlowFalling:\n        return {"Slow Falling", true};\n',
    '    case EffectType::SlowFalling:\n        return {"Slow Falling", true};\n    case EffectType::Strength:   // @M@\n        return {"Strength", true};\n')
rep("eff", "    // Invisibility: mobs only notice you from 70%",
    "    // Strength (@M@): your melee hits do 3 damage more per level.\n"
    "    float strengthBonus() const {\n"
    "        return active(EffectType::Strength)\n"
    "                   ? 3.0f * static_cast<float>(amplifier(EffectType::Strength) + 1)\n"
    "                   : 0.0f;\n    }\n"
    "    // Invisibility: mobs only notice you from 70%")
rep("uia_h", "    GLuint slowFallingEffectIcon{0};    // gui/slow_falling.png (REDSTONE_SLOW_FALLING)\n",
    "    GLuint slowFallingEffectIcon{0};    // gui/slow_falling.png (REDSTONE_SLOW_FALLING)\n    GLuint strengthEffectIcon{0};       // gui/strength.png (@M@)\n")
rep("uia_c", '        loadFirstTexture("slow_falling.png", {directory + "/gui/slow_falling.png"});\n',
    '        loadFirstTexture("slow_falling.png", {directory + "/gui/slow_falling.png"});\n'
    '    assets.strengthEffectIcon = // @M@\n        loadFirstTexture("strength.png", {directory + "/gui/strength.png"});\n')
rep("ui", "    case EffectType::SlowFalling:\n        return assets.slowFallingEffectIcon; // REDSTONE_SLOW_FALLING\n",
    "    case EffectType::SlowFalling:\n        return assets.slowFallingEffectIcon; // REDSTONE_SLOW_FALLING\n    case EffectType::Strength:\n        return assets.strengthEffectIcon; // @M@\n")
# ---- main.cpp (whitespace-tolerant: the file may have been reformatted)
def rep_re(k, pattern, repl, optional=False):
    ms = list(re.finditer(pattern, T[k]))
    if len(ms) != 1:
        if not optional:
            FAILS.append(f"  {paths[k]}: pattern {pattern[:90]!r} found {len(ms)} times (expected 1)")
        return False
    m = ms[0]
    T[k] = T[k][:m.start()] + repl(m).replace("@M@", MARK) + T[k][m.end():]
    return True

rep_re("main", r"StatusEffects::TypeCount == 15,", lambda m: "StatusEffects::TypeCount == 16,")
rep_re("main", r"EffectColors\[15\]\[3\]", lambda m: "EffectColors[16][3]")
rep_re("main", r"(\{0\.95f, 0\.81f, 0\.73f\},[^\n]*\n)",
       lambda m: m.group(1) + "                {0.58f, 0.14f, 0.14f}, // Strength (@M@)\n")
rep_re("main", r"(item\.craftItem == CraftItem::GhastTear\s*// regeneration \(REDSTONE_BLAZE_GHAST_ITEMS\)\n)",
       lambda m: m.group(1) + "                || item.craftItem == CraftItem::BlazePowder // @M@: strength\n")
rep_re("main", r"(case CraftItem::GhastTear:[^\n]*\n\s+inputPotion = CraftItem::AwkwardPotion;\n\s+outputPotion = CraftItem::RegenerationPotion;\n\s+break;\n)",
       lambda m: m.group(1) + "        case CraftItem::BlazePowder: // @M@: Strength\n            inputPotion = CraftItem::AwkwardPotion;\n            outputPotion = CraftItem::StrengthPotion;\n            break;\n")
rep_re("main", r"(case CraftItem::WaterBottle:)(\s+)(return CraftItem::WeaknessPotion;)",
       lambda m: m.group(1) + m.group(2) + m.group(3) + "\n                case CraftItem::StrengthPotion: // @M@: strength + fermented spider eye = weakness\n                    return CraftItem::WeaknessPotion;")
rep_re("main", r"if \(--fuel\.count <= 0\)\s+fuel = \{\};",
       lambda m: ("if (fuel.isCraftItem() && fuel.craftItem == CraftItem::BlazePowder) {\n"
                  "            // @M@: one Blaze Powder lasts 20 brews; the brews left of the burning one are kept\n"
                  "            // in the stack's durability (0 = a fresh powder).\n"
                  "            if (fuel.durability <= 0)\n                fuel.durability = 20;\n"
                  "            if (--fuel.durability <= 0) {\n                fuel.durability = 0;\n"
                  "                if (--fuel.count <= 0)\n                    fuel = {};\n            }\n"
                  "        } else if (--fuel.count <= 0) {\n            fuel = {};\n        }"))
rep_re("main", r"(splashBlue = 0\.19f;\s+break;\s+)(case CraftItem::HarmingPotion:)",
       lambda m: m.group(1) + "case CraftItem::StrengthPotion: // @M@\n"
       "                    splashEffect = EffectType::Strength;\n                    splashSeconds = 180.0f;\n"
       "                    splashRed = 0.58f;\n                    splashGreen = 0.14f;\n                    splashBlue = 0.14f;\n                    break;\n                "
       + m.group(2))
rep_re("main", r"else if \(heldPotion\.craftItem == CraftItem::WeaknessPotion\) \{",
       lambda m: "else if (heldPotion.craftItem == CraftItem::StrengthPotion) { // @M@\n"
       "                            statusEffects.add(EffectType::Strength, 180.0f);\n"
       "                        } " + m.group(0))
rep_re("main", r"statusEffects\.weaknessPenalty\(\)\) // FERMENTED_SPIDER_EYE: Weakness",
       lambda m: "statusEffects.weaknessPenalty() +\n                             statusEffects.strengthBonus()) // FERMENTED_SPIDER_EYE: Weakness, @M@: Strength")
nether = rep_re("main", r"toolAttackDamage\(tool\) - statusEffects\.weaknessPenalty\(\)\)",
                lambda m: "toolAttackDamage(tool) - statusEffects.weaknessPenalty() +\n                                  statusEffects.strengthBonus() /* @M@ */)", optional=True)

if FAILS:
    print(f"{MARK}: nothing changed. these anchors were not found:\n" + "\n".join(FAILS)); sys.exit(1)
# ---- placeholder textures
def write_png(path, rows, w, h):
    raw = b"".join(b"\x00" + bytes(sum((list(px) for px in row), [])) for row in rows)
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))

def bottle(splash):
    g = [[(0, 0, 0, 0)] * 16 for _ in range(16)]
    for y in range(6, 14):
        for x in range(4, 12):
            g[y][x] = (148, 36, 35, 255)
    for y in range(2, 6):
        for x in range(6, 10):
            g[y][x] = (200, 200, 205, 255)
    if splash:
        for (x, y) in ((2, 8), (13, 6), (3, 3), (12, 12)):
            g[y][x] = (148, 36, 35, 255)
    return g

def icon():
    return [[(148, 36, 35, 255) if 2 <= x < 16 and 2 <= y < 16 else (0, 0, 0, 0) for x in range(18)] for y in range(18)]

if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK (nether weapon stats: {'yes' if nether else 'no'})."); sys.exit(0)
for k, p in paths.items():
    shutil.copy2(p, str(p) + ".before_strength")
    p.write_text(T[k], encoding="utf-8")
for rel, make, w in (("assets/textures/items/strength_potion.png", lambda: bottle(False), 16),
                     ("assets/textures/items/splash_strength_potion.png", lambda: bottle(True), 16),
                     ("assets/textures/gui/strength.png", icon, 18)):
    target = Path(rel)
    if not target.exists():
        write_png(target, make(), w, w)
        print(f"{MARK}: created a placeholder {target} - replace it with your own texture.")
print(f"{MARK}: done (Nether weapon stats: {'yes' if nether else 'no'}). Regenerate the UI atlas, then cbuild.")
