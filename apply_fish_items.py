#!/usr/bin/env python3
"""FISH_ITEMS: fish as food.

 New items (ids appended after the last CraftItem, so saves keep working):
   Raw Cod, Raw Salmon, Tropical Fish, Cooked Cod, Cooked Salmon, Ink Sac.
 - Food: raw cod 2 / salmon 2 / tropical 1 hunger, cooked cod 5, cooked salmon 6 (vanilla values).
 - Furnace: raw cod -> cooked cod, raw salmon -> cooked salmon.
 - Drops: a killed adult squid drops 1-3 ink sacs. A killed fish drops its fish (cod / salmon / tropical fish; pufferfish drops nothing).
   An adult polar bear drops 0-2 raw cod or raw salmon (only if PolarBear.cpp exists).
 - Icons: assets/textures/items/{cod,salmon,tropical_fish,cooked_cod,cooked_salmon}.png.
   cod.png and salmon.png are written here ONLY if missing (simple placeholders: replace them
   with the real icons any time and re-run generate_atlas.py).
Patched: Inventory.hpp/.cpp, TextureAtlas.hpp, TextureAtlasLayout.hpp (only if a row is needed),
DroppedItems.cpp, InventoryUI.cpp, HandRenderer.hpp, SurvivalStats.cpp, Furnace.cpp, Fish.cpp,
PolarBear.cpp, assets/textures/generate_atlas.py. Marker FISH_ITEMS, backups <file>.before_fish_items.

AFTER:  python3 assets/textures/generate_atlas.py   then rebuild (cmake --build build)
Dry run: --dry-run
"""
import base64
import re
import sys
from pathlib import Path

MARK = "FISH_ITEMS"
# (enum name, display name, icon file)
ITEMS = [
    ("RawCod", "Raw Cod", "items/cod.png"),
    ("RawSalmon", "Raw Salmon", "items/salmon.png"),
    ("TropicalFish", "Tropical Fish", "items/tropical_fish.png"),
    ("CookedCod", "Cooked Cod", "items/cooked_cod.png"),
    ("CookedSalmon", "Cooked Salmon", "items/cooked_salmon.png"),
    ("InkSac", "Ink Sac", "items/ink_sac.png"),
]
GENERATED = {"items/cod.png": "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAAtklEQVR42mNgoBeIctL5T7EhC2piMAxhotQQRlKc72ZlABdLaFnCyMDAwMBCyL8GKjIMWmpKDMu2HWJgYGBg2HXsAtwlCS1LGBmxaTZQkWG4cOcJXDMMLNt2iGHZviuMRIUBumYdBzcMzRgGIDsdXXNVWQ1Wi1AMWLbvCiM2m3FpxoiFrjSP/13rzjAsqAiDa4YBBZMArDGGEgsX7jxB0QyzGZvfccZ3lJPO/wdnNvynWvId/AAAMe5FQj0L3rYAAAAASUVORK5CYII=", "items/salmon.png": "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAAt0lEQVR42mNgoBfwsrL4T7EhGwI8MAxhotQQRlKcnyYmABcL2LCDkYGBgYGFkH9l7AwYkp+8Ymi894yBgYGBYdarD3CXBGzYwciITbOMnQHDk0MX4JphoPHeM4Ztx04wEhUG6Jrl7awwNGMYgOx0dM1JC9ZgtQjFgG3HTjBisxmXZoxYSKvI+L9uzhqGrR52cM0wIJFWgjXGUGLhyaELKJphNmPzO85AbLz3jEHezgpuIz7NwwQAAFhVS+pJV5MmAAAAAElFTkSuQmCC"}
STATE = {}


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "Inventory.hpp").exists():
            return c
    sys.exit("src/Inventory.hpp not found - run from the project root.")


def locate(root, name, preferred, required=True):
    for rel in preferred:
        if (root / rel).exists():
            return root / rel
    hits = [h for h in root.rglob(name) if "build" not in h.parts and ".git" not in h.parts]
    if len(hits) == 1:
        return hits[0]
    if not required and not hits:
        return None
    sys.exit(f"{name}: cannot find it ({len(hits)} candidates) - nothing changed.")


def once(t, anchor, label):
    n = t.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor[:90]!r}")


def after(t, anchor, addition, label):
    once(t, anchor, label)
    return t.replace(anchor, anchor + addition, 1)


def before(t, anchor, addition, label):
    once(t, anchor, label)
    return t.replace(anchor, addition + anchor, 1)


def duplicate_block(text, pattern, old, new, label):
    matches = list(re.finditer(pattern, text, re.M))
    if len(matches) != 1:
        raise ValueError(f"{label}: block found {len(matches)} times (expected 1)")
    start = matches[0].start()
    i = text.index("{", start)
    depth = 0
    while True:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    end = i + 1
    return text[:end] + "\n" + text[start:end].replace(old, new) + "   // " + MARK + text[end:]


def t_inventory_hpp(t):
    start = t.index("enum class CraftItem")
    m = re.search(r"\n    Count = (\d+)\n\};", t[start:])
    if m is None:
        raise ValueError("Inventory.hpp: 'Count = N' at the end of CraftItem not found")
    number = int(m.group(1))
    lines = "".join(f"\n    {name} = {number + i},   // {MARK}" for i, (name, _, _) in enumerate(ITEMS))
    at, end = start + m.start(), start + m.end()
    return t[:at] + lines + f"\n    Count = {number + len(ITEMS)}\n}};" + t[end:]


def t_inventory_cpp(t):
    a = '    case CraftItem::SweetBerries: return "Sweet Berries";\n'
    return after(t, a, "".join(f'    case CraftItem::{n}: return "{d}";   // {MARK}\n' for n, d, _ in ITEMS), "Inventory.cpp")


def t_atlas_hpp(t):
    m = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", t, re.S)
    if m is None:
        raise ValueError("TextureAtlas.hpp: enum UiTextureTile not found")
    body = re.sub(r"//[^\n]*", "", m.group(1))
    names = [x.strip() for x in body.split(",") if x.strip()]
    cell = STATE["tiles"]
    if len(names) > cell:
        raise ValueError(f"TextureAtlas.hpp: the enum has {len(names)} entries but UI_TILES has only {cell}")
    pad = "".join(f"    UiTileUnused{i},   // {MARK}: no enum name for this UI_TILES cell\n"
                  for i in range(len(names), cell))
    add = "".join(f"    {n},   // {MARK}\n" for n, _, _ in ITEMS)
    group = m.group(1)
    blanked = re.sub(r"//[^\n]*", lambda x: " " * len(x.group(0)), group)
    last = list(re.finditer(r"[A-Za-z_]\w*", blanked))[-1]
    if not re.match(r"\s*,", blanked[last.end():]):   # the last name has no comma: put it right after the name
        group = group[:last.end()] + "," + group[last.end():]
    return t[:m.start(1)] + group + "\n" + pad + add.rstrip("\n") + t[m.end(1):]


def t_dropped_cpp(t):
    a = "    case CraftItem::SweetBerries: return static_cast<int>(UiTextureTile::SweetBerries);\n"
    return after(t, a, "".join(
        f"    case CraftItem::{n}: return static_cast<int>(UiTextureTile::{n});   // {MARK}\n" for n, _, _ in ITEMS),
        "DroppedItems.cpp")


def t_hand(t):
    a = "            case CraftItem::SweetBerries: return static_cast<int>(UiTextureTile::SweetBerries);\n"
    return after(t, a, "".join(
        f"            case CraftItem::{n}: return static_cast<int>(UiTextureTile::{n});   // {MARK}\n" for n, _, _ in ITEMS),
        "HandRenderer.hpp")


def t_inventory_ui(t):
    for n, _, _ in ITEMS:
        t = duplicate_block(t, r"^[ \t]*if \(item == CraftItem::SweetBerries\) \{", "SweetBerries", n,
                            "InventoryUI.cpp")
    return t


def t_survival(t):
    sat = {"RawCod": "0.4", "RawSalmon": "0.4", "TropicalFish": "0.2", "CookedCod": "6.0", "CookedSalmon": "9.6"}
    nut = {"RawCod": 2, "RawSalmon": 2, "TropicalFish": 1, "CookedCod": 5, "CookedSalmon": 6}
    t = after(t, "    case CraftItem::SweetBerries: return 0.4f;\n", "".join(
        f"    case CraftItem::{n}: return {sat[n]}f;   // {MARK}\n" for n in sat), "SurvivalStats saturation")
    return after(t, "    case CraftItem::SweetBerries: return 2;\n", "".join(
        f"    case CraftItem::{n}: return {nut[n]};   // {MARK}\n" for n in nut), "SurvivalStats nutrition")


def t_furnace(t):
    a = "        if (input.craftItem == CraftItem::RawRabbit) {\n"
    add = ""
    for raw, cooked in (("RawCod", "CookedCod"), ("RawSalmon", "CookedSalmon")):
        add += (f"        if (input.craftItem == CraftItem::{raw}) {{   // {MARK}\n"
                f"            result = ItemStack{{Block::Air, 1, ToolType::None, 0, CraftItem::{cooked}}};\n"
                f"            return true;\n        }}\n")
    return before(t, a, add, "Furnace.cpp")


def t_fish(t):
    old = "    pendingSounds.push_back(died ? MobSound::FishDeath : MobSound::FishHurt);\n}"
    new = ("    pendingSounds.push_back(died ? MobSound::FishDeath : MobSound::FishHurt);\n"
           f"    if (died) {{   // {MARK}: a dead fish drops itself (pufferfish: nothing)\n"
           "        ItemStack drop;\n"
           "        drop.count = 1;\n"
           "        if (variant == FishModel::Variant::Salmon) drop.craftItem = CraftItem::RawSalmon;\n"
           "        else if (variant == FishModel::Variant::Pufferfish) drop.count = 0;\n"
           "        else if (variant >= FishModel::Variant::TropicalA1) drop.craftItem = CraftItem::TropicalFish;\n"
           "        else drop.craftItem = CraftItem::RawCod;\n"
           "        if (drop.count > 0) pendingDrops.push_back(drop);\n"
           "    }\n}")
    once(t, old, "Fish.cpp")
    return t.replace(old, new, 1)


def t_squid(t):
    old = "    pendingSounds.push_back(died ? MobSound::SquidDeath : MobSound::SquidHurt);\n}"
    new = ("    pendingSounds.push_back(died ? MobSound::SquidDeath : MobSound::SquidHurt);\n"
           f"    if (died && !isBaby()) {{   // {MARK}: 1-3 ink sacs\n"
           "        ItemStack drop;\n"
           "        drop.craftItem = CraftItem::InkSac;\n"
           "        drop.count = static_cast<int>(randomRange(1.0f, 3.999f));\n"
           "        pendingDrops.push_back(drop);\n"
           "    }\n}")
    once(t, old, "Squid.cpp")
    return t.replace(old, new, 1)


def t_polar_bear(t):
    old = "    if (died) {\n        pendingSounds.push_back(MobSound::PolarBearDeath);\n        return;\n    }"
    new = ("    if (died) {\n        pendingSounds.push_back(MobSound::PolarBearDeath);\n"
           f"        if (!isBaby()) {{   // {MARK}: 0-2 raw cod or salmon (3 cod : 1 salmon)\n"
           "            static unsigned counter = 0x9e3779b9u;\n"
           "            counter = counter * 1664525u + 1013904223u + static_cast<unsigned>(position.x * 131.0f);\n"
           "            const int amount = static_cast<int>((counter >> 16) % 3U);\n"
           "            if (amount > 0) {\n"
           "                ItemStack drop;\n"
           "                drop.craftItem = ((counter >> 8) % 4U) == 0U ? CraftItem::RawSalmon : CraftItem::RawCod;\n"
           "                drop.count = amount;\n"
           "                pendingDrops.push_back(drop);\n"
           "            }\n        }\n"
           "        return;\n    }")
    once(t, old, "PolarBear.cpp")
    return t.replace(old, new, 1)


def ui_tile_count(t):
    a = t.index("UI_TILES = (")
    b = t.index("\n)\n", a)
    return len(re.findall(r'^\s+\("', t[a:b], re.M)), b


# Later items whose icon cell is known by name. Used to put the UI_TILES order back in step with
# the UiTextureTile enum when an earlier patch added an enum name without its UI cell.
KNOWN_ICONS = {
    "ArmadilloScute": ("items/armadillo_scute.png", "Armadillo scute"),
    "DriedKelp": ("items/dried_kelp.png", "Dried kelp"),
    "Snowball": ("items/snowball.png", "Snowball"),
    "Kelp": ("items/kelp.png|plants/kelp.png", "Kelp"),
}


def tile_entries(t):
    a = t.index("UI_TILES = (")
    b = t.index("\n)\n", a)
    lines = t[a:b].split("\n")
    entries = [i for i, line in enumerate(lines) if re.match(r'^\s+\("', line)]
    return a, b, lines, entries


def reconcile_tiles(t):
    """Make UI_TILES line up with the enum (index i <-> enum name i) for the known late items."""
    names = STATE.get("enum")
    if not names:
        return t
    root = STATE["root"]
    for i, name in enumerate(names):
        a, b, lines, entries = tile_entries(t)
        if name not in KNOWN_ICONS:
            continue
        icons, display = KNOWN_ICONS[name]
        textures = root / "assets" / "textures"
        icon = next((p for p in icons.split("|") if (textures / p).exists()), None)
        if icon is None and name == "Kelp":
            found = sorted(textures.rglob("kelp.png"))
            if found:
                icon = found[0].relative_to(textures).as_posix()
            else:   # no kelp picture anywhere: reuse the dried kelp one so the cell order stays right
                icon = "items/dried_kelp.png"
                print("  note: no kelp.png found - the Kelp cell uses dried_kelp.png for now")
        if icon is None:
            raise ValueError(f"icon for {name} not found ({icons})")
        current = re.match(r'^\s+\("([^"]+)"', lines[entries[i]]).group(1) if i < len(entries) else None
        if current == icon:
            continue
        line = f'    ("{icon}", "{display}"),   # {MARK}: keeps UI_TILES in step with the enum'
        if i < len(entries):
            at = a + len("\n".join(lines[:entries[i]])) + 1
        else:
            at = b
            line = "\n" + line
            at = b
        t = t[:at] + line + ("\n" if i < len(entries) else "") + t[at:]
    return t


def t_generate_atlas(t):
    t = reconcile_tiles(t)
    count, close = ui_tile_count(t)
    if STATE.get("enum") and len(STATE["enum"]) != count:
        raise ValueError(f"generate_atlas.py has {count} UI_TILES but TextureAtlas.hpp has "
                         f"{len(STATE['enum'])} names and I cannot line them up")
    c = re.search(r"^UI_COLUMNS = (\d+)", t, re.M)
    r = re.search(r"^UI_ROWS = (\d+)", t, re.M)
    if c is None or r is None:
        raise ValueError("generate_atlas.py: UI_COLUMNS / UI_ROWS not found")
    columns, rows = int(c.group(1)), int(r.group(1))
    needed = -(-(count + len(ITEMS)) // columns)
    STATE["tiles"] = count
    STATE["rows"] = max(rows, needed)
    add = "".join(f'\n    ("{icon}", "{d}"),   # {MARK} (UI cell {count + i})'
                  for i, (_, d, icon) in enumerate(ITEMS))
    t = t[:close] + add + t[close:]
    if needed > rows:
        t = t.replace(r.group(0), f"UI_ROWS = {needed}   # {MARK} (was {rows})", 1)
    k = t.index("CENTERED_UI_TILES = {") + len("CENTERED_UI_TILES = {")
    t = t[:k] + "".join(f'\n    "{icon}",   # {MARK}' for _, _, icon in ITEMS) + t[k:]
    return t


def t_layout(t):
    m = re.search(r"constexpr int UiRows = (\d+);", t)
    if m is None:
        raise ValueError("TextureAtlasLayout.hpp: UiRows not found")
    if int(m.group(1)) >= STATE["rows"]:
        return t
    return t.replace(m.group(0), f"constexpr int UiRows = {STATE['rows']};   // {MARK} (was {m.group(1)})", 1)


FILES = [
    ("generate_atlas.py", ["assets/textures/generate_atlas.py"], t_generate_atlas, True),
    ("TextureAtlasLayout.hpp", ["src/TextureAtlasLayout.hpp"], t_layout, True),
    ("Inventory.hpp", ["src/Inventory.hpp"], t_inventory_hpp, True),
    ("Inventory.cpp", ["src/Inventory.cpp"], t_inventory_cpp, True),
    ("TextureAtlas.hpp", ["src/TextureAtlas.hpp"], t_atlas_hpp, True),
    ("DroppedItems.cpp", ["src/DroppedItems.cpp"], t_dropped_cpp, True),
    ("InventoryUI.cpp", ["src/InventoryUI.cpp"], t_inventory_ui, True),
    ("HandRenderer.hpp", ["src/HandRenderer.hpp"], t_hand, True),
    ("SurvivalStats.cpp", ["src/SurvivalStats.cpp"], t_survival, True),
    ("Furnace.cpp", ["src/Furnace.cpp"], t_furnace, True),
    ("Fish.cpp", ["src/entities/mobs/passive/fish/Fish.cpp"], t_fish, True),
    ("Squid.cpp", ["src/entities/mobs/passive/squid/Squid.cpp"], t_squid, True),
    ("PolarBear.cpp", ["src/entities/mobs/passive/polarbear/PolarBear.cpp"], t_polar_bear, False),
]


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    STATE["root"] = root
    atlas_hpp = locate(root, "TextureAtlas.hpp", ["src/TextureAtlas.hpp"])
    m = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", atlas_hpp.read_text(encoding="utf-8"), re.S)
    if m is not None and MARK not in atlas_hpp.read_text(encoding="utf-8"):
        STATE["enum"] = [x.strip() for x in re.sub(r"//[^\n]*", "", m.group(1)).split(",") if x.strip()]
    plan = []
    for name, pref, fn, required in FILES:
        path = locate(root, name, pref, required)
        if path is None:
            print(f"  {name}: not found (skipped: polar bear drops need apply_polar_bear.py first)")
            continue
        old = path.read_text(encoding="utf-8")
        if MARK in old:
            print(f"  {path.relative_to(root)}: already patched")
            if name == "generate_atlas.py":
                STATE["done"] = True
            continue
        if name == "TextureAtlasLayout.hpp" and STATE.get("done"):
            continue
        try:
            new = fn(old)
        except ValueError as error:
            sys.exit(f"{MARK}: nothing changed. {error}\nThe file was edited? Send it to me.")
        if new != old:
            plan.append((path, old, new))
    missing = [icon for _, _, icon in ITEMS
               if not (root / "assets" / "textures" / icon).exists() and icon not in GENERATED]
    if missing:
        sys.exit(f"{MARK}: nothing changed. Missing icons: {missing}")
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched.")
        return
    for icon, data in GENERATED.items():
        target = root / "assets" / "textures" / icon
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(base64.b64decode(data))
            print(f"  {target.relative_to(root)}: written (placeholder icon)")
    for path, old, new in plan:
        backup = path.with_name(path.name + ".before_fish_items")
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Now: python3 assets/textures/generate_atlas.py  then rebuild.")


main()
