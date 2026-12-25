#!/usr/bin/env python3
"""SNOWBALL: breaking snow with a shovel drops snowballs.

  * snow block (Block::Snow) broken with ANY shovel  -> 4 snowballs (instead of the block)
  * snow layer (Block::SnowLayer) broken with a shovel -> 1 snowball
  * other tools / bare hand: unchanged (the block drops as before, the layer drops nothing)
  * new item CraftItem::Snowball = 47 (appended: saved items keep their numbers), name
    "Snowball", icon assets/textures/items/snowball.png as the next free cell of ui_atlas.png (a new row
    is added to the atlas when it is full: UI_ROWS in generate_atlas.py and UiRows in TextureAtlasLayout.hpp).
    The id is the first free one after the last CraftItem (the current file has ArmadilloScute = 47).

Patched files (src/ unless noted): Inventory.hpp, Inventory.cpp, TextureAtlas.hpp, TextureAtlasLayout.hpp (only if the UI atlas needs a
new row), DroppedItems.cpp, InventoryUI.cpp, HandRenderer.hpp, BlockInteraction.cpp, assets/textures/generate_atlas.py.
Idempotent (marker SNOWBALL), backup <file>.before_snowball, nothing is written unless every anchor is found.

AFTER running it:
    python3 assets/textures/generate_atlas.py        # rebuilds ui_atlas.png with the snowball cell
    cmake --build build                               # (re-run cmake first if the build copies assets)
Dry run: --dry-run
"""
import re
import sys
from pathlib import Path

MARK = "SNOWBALL"


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "BlockInteraction.cpp").exists():
            return c
    sys.exit("src/BlockInteraction.cpp not found - run from the project root.")


def locate(root, name, preferred):
    for rel in preferred:
        if (root / rel).exists():
            return root / rel
    hits = [h for h in root.rglob(name) if "build" not in h.parts and ".git" not in h.parts]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"{name}: cannot find it ({len(hits)} candidates) - nothing changed.")


def once(text, anchor, label):
    n = text.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor[:100]!r}")


def duplicate_block(text, pattern, old, new, label):
    """Copy the `if (...) { ... }` block that starts at `pattern` (regex, must match once) right
    after itself with old->new, so a new item gets the same handling as the reference item."""
    matches = list(re.finditer(pattern, text, re.M))
    if len(matches) != 1:
        raise ValueError(f"{label}: block found {len(matches)} times (expected 1)")
    start = matches[0].start()
    brace = text.index("{", matches[0].start())
    depth, i = 0, brace
    while True:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    end = i + 1
    block = text[start:end]
    return text[:end] + "\n" + block.replace(old, new) + text[end:]


# ---------- per-file transformations: each returns the new text ----------

def t_inventory_hpp(t):
    start = t.index("enum class CraftItem")
    m = re.search(r"\n    Count = (\d+)\n\};", t[start:])
    if m is None:
        raise ValueError("Inventory.hpp: 'Count = N' at the end of CraftItem not found")
    number = int(m.group(1))   # the first free id: Snowball takes it, Count moves up
    at = start + m.start()
    end = start + m.end()
    return (t[:at] + f"\n    Snowball = {number},   // SNOWBALL\n    Count = {number + 1}\n}};"
            + t[end:])


def t_inventory_cpp(t):
    a = '    case CraftItem::SweetBerries: return "Sweet Berries";\n'
    once(t, a, "Inventory.cpp")
    return t.replace(a, a + '    case CraftItem::Snowball: return "Snowball";   // SNOWBALL\n', 1)


def t_atlas_hpp(t):
    m = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", t, re.S)
    if m is None:
        raise ValueError("TextureAtlas.hpp: enum UiTextureTile not found")
    body = re.sub(r"//[^\n]*", "", m.group(1))
    names = [x.strip() for x in body.split(",") if x.strip()]
    cell = STATE["tiles"]          # index the snowball gets in ui_atlas.png
    if len(names) > cell:
        raise ValueError(f"TextureAtlas.hpp: the enum has {len(names)} entries but UI_TILES has only "
                         f"{cell}: they are out of step, I will not guess")
    pad = "".join(f"    UiTileUnused{i},   // SNOWBALL: no enum name for this UI_TILES cell\n"
                  for i in range(len(names), cell))
    insert_at = m.end(1)
    tail = "" if t[:insert_at].rstrip().endswith(",") else ","
    return t[:insert_at] + tail + "\n" + pad + "    Snowball,   // SNOWBALL" + t[insert_at:]


def t_dropped_cpp(t):
    a = "    case CraftItem::SweetBerries: return static_cast<int>(UiTextureTile::SweetBerries);\n"
    once(t, a, "DroppedItems.cpp")
    return t.replace(a, a + "    case CraftItem::Snowball: return static_cast<int>(UiTextureTile::Snowball);   // SNOWBALL\n", 1)


def t_inventory_ui(t):
    out = duplicate_block(t, r"^[ \t]*if \(item == CraftItem::SweetBerries\) \{",
                          "SweetBerries", "Snowball", "InventoryUI.cpp")
    return out.replace("Snowball", "Snowball", 1).replace(
        "\n    if (item == CraftItem::Snowball) {", "\n    // SNOWBALL\n    if (item == CraftItem::Snowball) {", 1)


def t_hand(t):
    a = "            case CraftItem::SweetBerries: return static_cast<int>(UiTextureTile::SweetBerries);\n"
    once(t, a, "HandRenderer.hpp")
    return t.replace(a, a + "            case CraftItem::Snowball: return static_cast<int>(UiTextureTile::Snowball);   // SNOWBALL\n", 1)


HELPER = '''// SNOWBALL: any shovel turns snow into snowballs.
bool isShovelTool(ToolType tool) {
    return tool == ToolType::WoodenShovel || tool == ToolType::StoneShovel
        || tool == ToolType::IronShovel || tool == ToolType::GoldShovel
        || tool == ToolType::CopperShovel || tool == ToolType::DiamondShovel
        || tool == ToolType::NetheriteShovel;
}

'''
LAYER_OLD = ("        world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air);\n"
             "        particles.spawnBurst(Block::Snow, {static_cast<float>(hit.block.x),\n")
LAYER_NEW = ("        world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air);\n"
             "        {   // SNOWBALL: a shovel gets a snowball from the layer\n"
             "            const ItemStack& layerTool = inventory.slot(toolSlot);\n"
             "            if (layerTool.isTool() && isShovelTool(layerTool.tool)) {\n"
             "                droppedItems.spawnCraftStack(\n"
             "                    CraftItem::Snowball, 1,\n"
             "                    {static_cast<float>(hit.block.x) + 0.5f,\n"
             "                     static_cast<float>(hit.block.y) + 0.4f,\n"
             "                     static_cast<float>(hit.block.z) + 0.5f});\n"
             "            }\n"
             "        }\n"
             "        particles.spawnBurst(Block::Snow, {static_cast<float>(hit.block.x),\n")
FLAG_OLD = "    // Ores and flint go directly into the inventory.\n"
FLAG_NEW = ("    // SNOWBALL: a shovel turns a snow block into 4 snowballs instead of the block itself.\n"
            "    const bool snowballDrop = actual == Block::Snow && toolStack.isTool()\n"
            "        && isShovelTool(toolStack.tool);\n\n" + FLAG_OLD)
DROP_OLD = ("    } else if (dropsBlock && !droppedItems.spawn(dropped, dropPosition)) {\n"
            "        if (dropsApple) droppedItems.removeLast();\n"
            "        return false;\n"
            "    }\n")
DROP_NEW = ("    } else if (snowballDrop) {   // SNOWBALL\n"
            "        if (!droppedItems.spawnCraftStack(CraftItem::Snowball, 4, dropPosition)) {\n"
            "            if (dropsApple) droppedItems.removeLast();\n"
            "            return false;\n"
            "        }\n" + DROP_OLD)


def t_block_interaction(t):
    h = "bool isPlantableCrop(CraftItem item) {"
    for a in (h, LAYER_OLD, FLAG_OLD, DROP_OLD):
        once(t, a, "BlockInteraction.cpp")
    t = t.replace(h, HELPER + h, 1)
    t = t.replace(LAYER_OLD, LAYER_NEW, 1)
    t = t.replace(FLAG_OLD, FLAG_NEW, 1)
    t = t.replace(DROP_OLD, DROP_NEW, 1)
    return t


def ui_tile_count(t):
    a = t.index("UI_TILES = (")
    b = t.index("\n)\n", a)
    return len(re.findall(r'^\s+\("', t[a:b], re.M)), b


def t_generate_atlas(t):
    count, close = ui_tile_count(t)
    c = re.search(r"^UI_COLUMNS = (\d+)", t, re.M)
    r = re.search(r"^UI_ROWS = (\d+)", t, re.M)
    if c is None or r is None:
        raise ValueError("generate_atlas.py: UI_COLUMNS / UI_ROWS not found")
    columns, rows = int(c.group(1)), int(r.group(1))
    needed = -(-(count + 1) // columns)
    STATE["tiles"] = count
    STATE["rows"] = max(rows, needed)
    t = t[:close] + '\n    ("items/snowball.png", "Snowball"),   # SNOWBALL (UI cell %d)' % count + t[close:]
    if needed > rows:
        t = t.replace(r.group(0), "UI_ROWS = %d   # SNOWBALL (was %d)" % (needed, rows), 1)
    b = '    "items/feather.png", "items/egg.png",\n}'
    if t.count(b) == 1:
        t = t.replace(b, '    "items/feather.png", "items/egg.png",\n    "items/snowball.png",   # SNOWBALL\n}', 1)
    else:   # the item sprite is 16x16: add it to CENTERED_UI_TILES another way
        k = t.index("CENTERED_UI_TILES = {") + len("CENTERED_UI_TILES = {")
        t = t[:k] + '\n    "items/snowball.png",   # SNOWBALL' + t[k:]
    return t


def t_layout(t):
    m = re.search(r"constexpr int UiRows = (\d+);", t)
    if m is None:
        raise ValueError("TextureAtlasLayout.hpp: UiRows not found")
    if int(m.group(1)) >= STATE["rows"]:
        return t
    return t.replace(m.group(0), "constexpr int UiRows = %d;   // SNOWBALL (was %s)"
                     % (STATE["rows"], m.group(1)), 1)


STATE = {}


FILES = [
    ("generate_atlas.py", ["assets/textures/generate_atlas.py"], t_generate_atlas),
    ("TextureAtlasLayout.hpp", ["src/TextureAtlasLayout.hpp"], t_layout),
    ("Inventory.hpp", ["src/Inventory.hpp"], t_inventory_hpp),
    ("Inventory.cpp", ["src/Inventory.cpp"], t_inventory_cpp),
    ("TextureAtlas.hpp", ["src/TextureAtlas.hpp"], t_atlas_hpp),
    ("DroppedItems.cpp", ["src/DroppedItems.cpp"], t_dropped_cpp),
    ("InventoryUI.cpp", ["src/InventoryUI.cpp"], t_inventory_ui),
    ("HandRenderer.hpp", ["src/HandRenderer.hpp"], t_hand),
    ("BlockInteraction.cpp", ["src/BlockInteraction.cpp"], t_block_interaction),
]


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    plan = []
    for name, pref, fn in FILES:
        path = locate(root, name, pref)
        old = path.read_text(encoding="utf-8")
        if MARK in old:
            print(f"  {path.relative_to(root)}: already patched")
            if name == "generate_atlas.py":
                STATE["done"] = True
            continue
        if name == "TextureAtlasLayout.hpp" and STATE.get("done"):
            continue   # generate_atlas.py was patched in an earlier run: the rows were handled then
        try:
            new = fn(old)
        except ValueError as error:
            sys.exit(f"{MARK}: nothing changed. {error}\nThe file was edited? Send it to me.")
        if new != old:
            plan.append((path, old, new))
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched.")
        return
    for path, old, new in plan:
        backup = path.with_name(path.name + ".before_snowball")
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Now: python3 assets/textures/generate_atlas.py  then rebuild.")


main()
