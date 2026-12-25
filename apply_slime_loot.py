#!/usr/bin/env python3
"""SLIME_LOOT: slime ball, slime block, the three froglights and their drops.

Run it AFTER apply_slime_frog.py (it patches the slime and frog files that script creates).

 * Item  Slime Ball  (assets/textures/items/slime_ball.png): a new CraftItem + UI icon, appended
   after the last CraftItem so saves keep working. A killed size-1 slime drops 0-2 of them.
 * Blocks (appended at the end of the Block / TextureTile enums so saved ids stay valid):
     Slime Block                  blocks/slime_block.png
     Ochre / Pearlescent / Verdant Froglight   blocks/<name>_froglight_{side,top}.png
   The froglights give off full light (like the sea pickle). They are placeable full blocks that
   drop themselves.
 * A frog that eats a slime leaves a froglight by its variant (vanilla: ochre for the temperate
   frog, pearlescent for the warm one, verdant for the cold one).
 * Dropped BLOCKS from entities now work (main.cpp only spawned craft items before).

Patched: Chunk.hpp, Chunk.cpp, Inventory.hpp/.cpp, SoundManager.cpp, TextureAtlas.hpp,
TextureAtlasLayout.hpp (only if rows are needed), DroppedItems.cpp, InventoryUI.cpp,
HandRenderer.hpp, main.cpp, Slime.cpp, Frog.cpp, TextureAtlas.cpp.
Marker SLIME_LOOT, backups <file>.before_slime_loot. Run from the project root; --dry-run only checks.

AFTER:  cmake --build build. The textures are loaded at run time by enum index (TextureAtlas.cpp),
so generate_atlas.py is not touched.
"""
import math
import re
import sys
from pathlib import Path

MARK = "SLIME_LOOT"
BACKUP = ".before_slime_loot"
# (enum name, display name, icon file)
ITEMS = [("SlimeBall", "Slime Ball", "items/slime_ball.png")]
GENERATED = {}
STATE = {}

BLOCKS = [
    ("SlimeBlock", "Slime Block"),
    ("OchreFroglight", "Ochre Froglight"),
    ("PearlescentFroglight", "Pearlescent Froglight"),
    ("VerdantFroglight", "Verdant Froglight"),
]
# (TextureTile name, png under assets/textures, label) in the order they are appended
BLOCK_TILE_LIST = [
    ("SlimeBlock", "blocks/slime_block.png", "Slime block"),
    ("OchreFroglightSide", "blocks/ochre_froglight_side.png", "Ochre froglight side"),
    ("OchreFroglightTop", "blocks/ochre_froglight_top.png", "Ochre froglight top"),
    ("PearlescentFroglightSide", "blocks/pearlescent_froglight_side.png", "Pearlescent froglight side"),
    ("PearlescentFroglightTop", "blocks/pearlescent_froglight_top.png", "Pearlescent froglight top"),
    ("VerdantFroglightSide", "blocks/verdant_froglight_side.png", "Verdant froglight side"),
    ("VerdantFroglightTop", "blocks/verdant_froglight_top.png", "Verdant froglight top"),
]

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



def append_enumerator(text, header, name, label):
    """Append `name` as the last enumerator of the enum that starts with `header`."""
    found = list(re.finditer(header, text))
    if len(found) != 1:
        raise ValueError(f"{label}: enum header not found exactly once")
    start = found[0].start()
    end = text.find("\n};", start)
    if end < 0:
        raise ValueError(f"{label}: end of enum not found")
    lines = text[start:end].split("\n")
    skipped_macro = False
    for i in range(len(lines) - 1, 0, -1):
        if lines[i].strip().startswith("#"):
            skipped_macro = True   # e.g. "#undef MACRO": the macros already end with commas
            continue
        if skipped_macro:
            return (text[:start] + "\n".join(lines).rstrip("\n")
                    + f"\n    // {MARK}: appended so saved block ids stay stable.\n    {name}\n"
                    + text[end:])
        code, sep, comment = lines[i].partition("//")
        if code.strip() and not code.strip().startswith("/*") and not code.strip().endswith("*/"):
            code = code.rstrip()
            if not code.endswith(","):
                code += ","
            lines[i] = code + (("  //" + comment) if sep else "")
            lines.insert(i + 1, f"    // {MARK}: appended so saved block ids stay stable.")
            lines.insert(i + 2, f"    {name}")
            return text[:start] + "\n".join(lines) + text[end:]
    raise ValueError(f"{label}: no enumerator found")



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



def t_atlas_hpp(t):
    m = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", t, re.S)
    if m is None:
        raise ValueError("TextureAtlas.hpp: enum UiTextureTile not found")
    group = m.group(1)
    blanked = re.sub(r"//[^\n]*", lambda x: " " * len(x.group(0)), group)
    last = list(re.finditer(r"[A-Za-z_]\w*", blanked))[-1]
    if not re.match(r"\s*,", blanked[last.end():]):
        group = group[:last.end()] + "," + group[last.end():]
    add = "".join(f"    {n},   // {MARK}\n" for n, _, _ in ITEMS)
    return t[:m.start(1)] + group + "\n" + add.rstrip("\n") + t[m.end(1):]


def t_layout(t):
    for const, key in (("UiRows", "ui_rows"), ("BlockRows", "block_rows")):
        m = re.search(rf"constexpr int {const} = (\d+);", t)
        if m is None:
            raise ValueError(f"TextureAtlasLayout.hpp: {const} not found")
        if key in STATE and int(m.group(1)) < STATE[key]:
            t = t.replace(m.group(0), f"constexpr int {const} = {STATE[key]};   // {MARK} (was {m.group(1)})", 1)
    return t


def t_atlas_cpp(t):
    """The block / UI atlases are patched at run time by enum index (like every recent addition)."""
    a = "    return true;\n}\n\nbool patchUiAtlas("
    b = "    return true;\n}\n\n} // namespace"
    once(t, a, "end of patchBlockAtlas")
    once(t, b, "end of patchUiAtlas")
    tiles = [(n, f) for n, f, _ in [(x[0], x[1].split("/", 1)[1], 0) for x in BLOCK_TILE_LIST]]
    rows = "".join(f"        {{static_cast<int>(TextureTile::{n}), \"{f}\"}},\n" for n, f in tiles)
    orchid = ""
    if STATE.get("orchid"):
        orchid = ("    {   // BLUE_ORCHID is loaded here too, by its enum index, so it can never be misplaced\n"
                  "        LoadedImage tile;\n"
                  "        const std::filesystem::path path = directory.parent_path() / \"plants\" / \"blue_orchid.png\";\n"
                  "        if (!loadPngRgba(path.string(), tile)\n"
                  "            || !copyAtlasTile(atlas, tile, static_cast<int>(TextureTile::BlueOrchid),\n"
                  "                              TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,\n"
                  "                              TextureAtlasLayout::BlockColumns)) {\n"
                  "            std::cerr << \"Could not add blue orchid texture '\" << path << \"'\\n\";\n"
                  "        }\n    }\n")
    block = (f"    // {MARK}: slime block and the three froglights, by enum index. A missing file only blanks its tile.\n"
             "    struct SlimeLootTile {\n        int tile;\n        const char* file;\n    };\n"
             "    const SlimeLootTile slimeLootTiles[] = {\n" + rows + "    };\n"
             "    for (const SlimeLootTile& entry : slimeLootTiles) {\n"
             "        LoadedImage tile;\n"
             "        const std::filesystem::path path = directory / entry.file;\n"
             "        if (!loadPngRgba(path.string(), tile)\n"
             "            || !copyAtlasTile(atlas, tile, entry.tile, TextureAtlasLayout::BlockTileSize,\n"
             "                              TextureAtlasLayout::BlockPadding,\n"
             "                              TextureAtlasLayout::BlockColumns)) {\n"
             "            std::cerr << \"Could not add block texture '\" << path << \"'\\n\";\n"
             "        }\n    }\n" + orchid)
    ui = (f"    // {MARK}: slime ball icon, by enum index.\n"
          "    {\n        LoadedImage icon;\n"
          "        const std::filesystem::path iconPath = directory / \"items\" / \"slime_ball.png\";\n"
          "        if (!loadPngRgba(iconPath.string(), icon)\n"
          "            || !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::SlimeBall),\n"
          "                              TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,\n"
          "                              TextureAtlasLayout::UiColumns)) {\n"
          "            std::cerr << \"Could not add slime ball item texture '\" << iconPath << \"'\\n\";\n"
          "        }\n    }\n")
    t = t.replace(a, block + a, 1)
    return t.replace(b, ui + b, 1)


def t_chunk_hpp(t):
    for name, _ in BLOCKS:
        t = append_enumerator(t, r"enum class Block\s*(?::\s*[\w:]+\s*)?\{", name, "Block enum")
    for name, _, _ in BLOCK_TILE_LIST:
        t = append_enumerator(t, r"enum class TextureTile\s*(?::\s*[\w:]+\s*)?\{", name, "TextureTile enum")
    m = re.search(r"(BlockCount\s*=\s*static_cast<std::size_t>\(Block::)(\w+)(\)\s*\+\s*1)", t)
    if m:
        t = t[:m.start(2)] + BLOCKS[-1][0] + t[m.end(2):]
    a = "    return block == Block::SeaPickle ? 1.0f : 0.0f;\n"
    once(t, a, "blockLightEmission")
    return t.replace(a, "    if (block == Block::OchreFroglight || block == Block::PearlescentFroglight\n"
                        f"        || block == Block::VerdantFroglight) return 1.0f;   // {MARK}\n" + a, 1)


def t_chunk_cpp(t):
    a = "    if (block == Block::Cactus) {\n"
    once(t, a, "tile lookup")
    code = f"    // {MARK}\n    if (block == Block::SlimeBlock) return TextureTile::SlimeBlock;\n"
    for name in ("Ochre", "Pearlescent", "Verdant"):
        code += (f"    if (block == Block::{name}Froglight) {{\n"
                 "        return (face == static_cast<int>(BlockFace::Top)\n"
                 "                || face == static_cast<int>(BlockFace::Bottom))\n"
                 f"            ? TextureTile::{name}FroglightTop : TextureTile::{name}FroglightSide;\n"
                 "    }\n")
    return t.replace(a, code + a, 1)


def t_inventory_blocks(t):
    a = '    case Block::Ice: return "Ice";\n'
    b = "        || type == Block::Ice\n"
    once(t, a, "block names")
    once(t, b, "inventory type list")
    t = t.replace(a, a + "".join(f'    case Block::{n}: return "{d}";   // {MARK}\n' for n, d in BLOCKS), 1)
    return t.replace(b, b + "".join(f"        || type == Block::{n}   // {MARK}\n" for n, _ in BLOCKS), 1)


def t_sound(t):
    a = "    case Block::Ice:\n        category = SoundCategory::Glass;\n        return true;\n"
    once(t, a, "sound category")
    code = (f"    case Block::SlimeBlock:   // {MARK}\n        category = SoundCategory::Mud;\n        return true;\n"
            "    case Block::OchreFroglight:\n    case Block::PearlescentFroglight:\n"
            "    case Block::VerdantFroglight:\n        category = SoundCategory::Glass;\n        return true;\n")
    return t.replace(a, a + code, 1)


def t_main(t):
    old = ("            for (const ItemStack& drop : entity->pendingDrops) {\n"
           "                if (!droppedItems.spawnCraftStack(\n"
           "                        drop.craftItem, drop.count,\n"
           "                        {entity->position.x, entity->position.y + 0.45f,\n"
           "                         entity->position.z})) {\n")
    new = ("            for (const ItemStack& drop : entity->pendingDrops) {\n"
           f"                const Vec3 dropAt{{entity->position.x, entity->position.y + 0.45f,\n"
           f"                                  entity->position.z}};   // {MARK}: block drops too\n"
           "                const bool dropped = drop.craftItem != CraftItem::None\n"
           "                    ? droppedItems.spawnCraftStack(drop.craftItem, drop.count, dropAt)\n"
           "                    : droppedItems.spawnStack(drop.type, drop.count, dropAt,\n"
           "                                              {0.4f, 1.6f, 0.4f}, false, 0.0f, 0.25f);\n"
           "                if (!dropped) {\n")
    once(t, old, "main.cpp drop loop")
    return t.replace(old, new, 1)


def t_slime(t):
    a = "    // SLIME_DROP_HOOK\n"
    once(t, a, "Slime.cpp hook")
    code = (f"    // {MARK}: a size-1 slime drops 0-2 slime balls\n"
            "    if (died && slimeSize == 1) {\n"
            "        const int balls = static_cast<int>(randomRange(0.0f, 2.999f));\n"
            "        if (balls > 0) {\n"
            "            ItemStack drop;\n"
            "            drop.craftItem = CraftItem::SlimeBall;\n"
            "            drop.count = balls;\n"
            "            pendingDrops.push_back(drop);\n"
            "        }\n"
            "    }\n")
    return t.replace(a, code, 1)


def t_frog(t):
    a = "                prey->hurt(10.0f, Vec3{0.0f, 0.0f, 0.0f});\n"
    once(t, a, "Frog.cpp eat")
    code = (f"                {{   // {MARK}: the frog leaves a froglight by its variant\n"
            "                    ItemStack light;\n"
            "                    light.type = frogVariant == FrogModel::Variant::Cold ? Block::VerdantFroglight\n"
            "                        : frogVariant == FrogModel::Variant::Warm ? Block::PearlescentFroglight\n"
            "                                                                 : Block::OchreFroglight;\n"
            "                    light.count = 1;\n"
            "                    pendingDrops.push_back(light);\n"
            "                }\n")
    return t.replace(a, a + code, 1)


FILES = [
    ("TextureAtlas.cpp", ["src/TextureAtlas.cpp"], t_atlas_cpp),
    ("TextureAtlasLayout.hpp", ["src/TextureAtlasLayout.hpp"], t_layout),
    ("Chunk.hpp", ["src/Chunk.hpp"], t_chunk_hpp),
    ("Chunk.cpp", ["src/Chunk.cpp"], t_chunk_cpp),
    ("Inventory.hpp", ["src/Inventory.hpp"], t_inventory_hpp),
    ("Inventory.cpp", ["src/Inventory.cpp"], lambda t: t_inventory_blocks(t_inventory_cpp(t))),
    ("SoundManager.cpp", ["src/SoundManager.cpp"], t_sound),
    ("TextureAtlas.hpp", ["src/TextureAtlas.hpp"], t_atlas_hpp),
    ("DroppedItems.cpp", ["src/DroppedItems.cpp"], t_dropped_cpp),
    ("InventoryUI.cpp", ["src/InventoryUI.cpp"], t_inventory_ui),
    ("HandRenderer.hpp", ["src/HandRenderer.hpp"], t_hand),
    ("main.cpp", ["src/main.cpp"], t_main),
    ("Slime.cpp", ["src/entities/mobs/hostile/slime/Slime.cpp"], t_slime),
    ("Frog.cpp", ["src/entities/mobs/passive/frog/Frog.cpp"], t_frog),
]


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    STATE["root"] = root
    textures = root / "assets" / "textures"
    need = [icon for _, _, icon in ITEMS] + [png for _, png, _ in BLOCK_TILE_LIST]
    missing = [p for p in need if not (textures / p).exists()]
    if missing:
        sys.exit(f"{MARK}: nothing changed. Missing textures: {missing}")
    atlas_text = locate(root, "TextureAtlas.hpp", ["src/TextureAtlas.hpp"]).read_text(encoding="utf-8")
    m = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", atlas_text, re.S)
    if m is not None and MARK not in atlas_text:
        names = [x for x in re.sub(r"//[^\n]*", "", m.group(1)).split(",") if x.strip()]
        STATE["ui_rows"] = math.ceil((len(names) + len(ITEMS)) / 6)
    chunk_text = locate(root, "Chunk.hpp", ["src/Chunk.hpp"]).read_text(encoding="utf-8")
    em = re.search(r"enum class TextureTile\s*(?::\s*[\w:]+\s*)?\{(.*?)\n\};", chunk_text, re.S)
    if em is not None:
        body = re.sub(r"//[^\n]*|/\*.*?\*/|^[ \t]*#[^\n]*", "", em.group(1), flags=re.S | re.M)
        tile_names = [x.strip() for x in body.split(",") if x.strip()]
        STATE["orchid"] = "BlueOrchid" in tile_names
        if MARK not in chunk_text:
            STATE["block_rows"] = math.ceil((len(tile_names) + len(BLOCK_TILE_LIST)) / 6)
    plan = []
    for name, pref, fn in FILES:
        path = locate(root, name, pref)
        old = path.read_text(encoding="utf-8")
        if MARK in old:
            print(f"  {path.relative_to(root)}: already patched")
            continue
        if name == "Slime.cpp" and "SLIME_DROP_HOOK" not in old:
            sys.exit(f"{MARK}: nothing changed. Slime.cpp has no SLIME_DROP_HOOK: run "
                     "apply_slime_frog.py first.")
        try:
            new = fn(old)
        except ValueError as error:
            sys.exit(f"{MARK}: nothing changed. {name}: {error}\nThe file was edited? Send it to me.")
        if new != old:
            plan.append((path, old, new))
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched.")
        return
    for path, old, new in plan:
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Now: cmake --build build   (generate_atlas.py is not needed for these textures)")


main()
