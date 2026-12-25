#!/usr/bin/env python3
"""apply_bucket.py - the Bucket: scoop up water and pour it out.

  * Two new items: Bucket (empty) and Water Bucket. They stack like your other items.
  * Recipe (3x3 table): 3 iron ingots in a V        I _ I
                                                    _ I _
  * Empty bucket + right click on a water SOURCE (lakes, oceans, rivers, a poured bucket):
    the source disappears and the bucket becomes a Water Bucket. Flowing water cannot be
    scooped (as in Minecraft). You can scoop water even when no solid block is in range.
  * Water Bucket + right click on a block face: a water source appears in the free cell in
    front of it (replacing plants, fire and flowing water), the bucket becomes empty.
  * If you also applied apply_water_flow.py the new source spreads and flows.
  * Icons: bucket.png (made from your water_bucket.png: the blue water is turned into the
    dark inside of an empty bucket; replace it with your own any time) and water_bucket.png
    are added to the UI atlas. The held item and the dropped item use them too.
The script reads your enums / atlas lists and appends at their ends, so new ids never clash.
Edits: Inventory.hpp/.cpp, Crafting.hpp/.cpp, RecipeBook.cpp, TextureAtlas.hpp,
generate_atlas.py (and UiRows if the atlas is full), InventoryUI.cpp, HandRenderer.hpp,
DroppedItems.cpp, BlockInteraction.hpp/.cpp, main.cpp.

Run from the project root:
    python3 apply_bucket.py --dry-run
    python3 apply_bucket.py
Backups: <name>.before_bucket. Nothing is written unless ALL required anchors are found.
"""
import argparse
import importlib.util
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

TAG = "before_bucket"


class Edit:
    def __init__(self, label, kind, find, replace, marker, required=True):
        self.label, self.kind, self.find, self.replace = label, kind, find, replace
        self.marker, self.required = marker, required


def lit(label, find, replace, marker, required=True):
    return Edit(label, "lit", find, replace, marker, required)


def rx(label, pattern, replace, marker, required=True):
    return Edit(label, "rx", pattern, replace, marker, required)


def fn(label, function, marker, required=True):
    return Edit(label, "fn", None, function, marker, required)


def app(label, text, marker):
    return Edit(label, "app", None, text, marker, True)


def append_to_enum(enum_regex, lines):
    """Appends enumerator lines before the closing '};' of the enum matched by enum_regex."""
    def run(text):
        match = re.search(enum_regex + r"(.*?)(\n\};)", text, re.S)
        if not match:
            return None
        body_group = match.lastindex - 1
        lines_in = match.group(body_group).rstrip().split("\n")
        for index in range(len(lines_in) - 1, -1, -1):
            code, separator, comment = lines_in[index].partition("//")
            if code.strip():
                code = code.rstrip()
                if not code.endswith(","):
                    code += ","
                lines_in[index] = code + ((" " + separator + comment) if separator else "")
                break
        else:
            return None
        new_body = "\n".join(lines_in) + "\n" + "\n".join(lines)
        return text[:match.start(body_group)] + new_body + text[match.end(body_group):]
    return run


def add_craft_items(text):
    match = re.search(r"enum class CraftItem[^{]*\{(.*?)\n\};", text, re.S)
    if not match:
        return None
    count = re.search(r"\bCount = (\d+)", match.group(1))
    if not count:
        return None
    number = int(count.group(1))
    body = match.group(1)
    new_body = body.replace(
        count.group(0),
        f"Bucket = {number},\n    WaterBucket = {number + 1},\n    Count = {number + 2}")
    return text[:match.start(1)] + new_body + text[match.end(1):]


def ui_tiles_edit(text):
    """Adds the two atlas tiles at the end of UI_TILES and returns (text, tile_count)."""
    match = re.search(r"(UI_TILES\s*=\s*\()(.*?)(\n\))", text, re.S)
    if not match:
        return None
    body = match.group(2).rstrip()
    if not body.endswith(","):
        body += ","
    body += ('\n    ("items/bucket.png", "Bucket"),'
             '\n    ("items/water_bucket.png", "Water bucket"),')
    return text[:match.start(2)] + body + text[match.end(2):]


def centered_edit(text):
    match = re.search(r"(CENTERED_UI_TILES\s*=\s*\{)(.*?)(\n\})", text, re.S)
    if not match:
        return None
    body = match.group(2).rstrip()
    if not body.endswith(","):
        body += ","
    body += '\n    "items/bucket.png", "items/water_bucket.png",'
    return text[:match.start(2)] + body + text[match.end(2):]


def count_ui_tiles(text):
    match = re.search(r"UI_TILES\s*=\s*\((.*?)\n\)", text, re.S)
    return len(re.findall(r"^\s*\(\s*\"", match.group(1), re.M)) if match else 0


def recipe_id_edit(text):
    match = re.search(r"enum class CraftRecipeId[^{]*\{(.*?)\};", text, re.S)
    if not match or not re.search(r"\n\s*Count\s*\n?$", match.group(1).rstrip() + "\n"):
        return None
    body = re.sub(r"(\n\s*)Count(\s*)$", r"\1Bucket,\1Count\2", match.group(1).rstrip("\n") + "\n")
    # keep the original trailing newline layout
    return text[:match.start(1)] + body.rstrip("\n") + "\n" + text[match.end(1):]


def array_append(array_name, entry):
    """Appends `entry` as the last element of `array_name{{ ... }};` (the closing '}};')."""
    def run(text):
        start = re.search(array_name + r"\{\{", text)
        if not start:
            return None
        end = text.find("\n}};", start.end())
        if end < 0:
            return None
        body = text[start.end():end].rstrip()
        if not body.endswith(","):
            body += ","
        return text[:start.end()] + body + "\n" + entry + text[end:]
    return run


RECIPE_ENTRY = ('    {CraftRecipeId::Bucket, "Bucket",\n'
                '     {Block::Air, CraftItem::IronIngot, 3}, {}, CraftItem::Bucket,\n'
                '     ToolType::None, 1}')
PATTERN_ENTRY = ('    // Bucket: I_I / _I_\n'
                 '    {3, 2, false, true, {RawIronItem, {}, RawIronItem, {}, RawIronItem, {}}}')

BUCKET_CPP = '''

// BUCKET: an empty bucket scoops up the water source you look at; a full one pours a
// source into the free cell in front of the block you aim at.
bool useBucket(World& world, Inventory& inventory, Vec3 origin, Vec3 direction,
               float reach, const BlockRayHit* solidHit) {
    const std::size_t slot = Inventory::MainSlotCount + inventory.selectedHotbar();
    const ItemStack held = inventory.slot(slot);
    if (!held.isCraftItem()) return false;
    const auto swapHeld = [&](Inventory& target, CraftItem result) {
        if (held.count == 1) {
            return target.setSlot(slot, {Block::Air, 1, ToolType::None, 0, result});
        }
        return target.remove(slot, 1) && target.add(result, 1) == 0;
    };

    if (held.craftItem == CraftItem::Bucket) {
        const Vec3 look = normalize(direction);
        const float limit = solidHit != nullptr ? std::min(reach, solidHit->distance) : reach;
        for (float distance = 0.0f; distance <= limit; distance += 0.05f) {
            const int x = static_cast<int>(std::floor(origin.x + look.x * distance));
            const int y = static_cast<int>(std::floor(origin.y + look.y * distance));
            const int z = static_cast<int>(std::floor(origin.z + look.z * distance));
            Block block = Block::Air;
            if (!world.tryGetBlockAtWorld(x, y, z, block)) return false;
            if (block != Block::Water) continue;   // only source blocks can be scooped
            Inventory candidate = inventory;
            if (!swapHeld(candidate, CraftItem::WaterBucket)) return false;
            if (!world.setBlockAtWorld(x, y, z, Block::Air)) return false;
            inventory = candidate;
            return true;
        }
        return false;
    }

    if (held.craftItem == CraftItem::WaterBucket) {
        if (solidHit == nullptr) return false;
        BlockPosition cell = solidHit->placement;
        if (isPlantBlock(solidHit->blockType) || solidHit->blockType == Block::SnowLayer) {
            cell = solidHit->block;
        }
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, here)) return false;
        const bool freeCell = here == Block::Air || here == Block::SnowLayer@FLOWING@
            || (isPlantBlock(here) && !isSeagrassBlock(here));
        if (!freeCell) return false;
        Inventory candidate = inventory;
        if (!swapHeld(candidate, CraftItem::Bucket)) return false;
        clearPlantCell(world, cell.x, cell.y, cell.z);   // also the other half of a tall plant
        if (!world.setBlockAtWorld(cell.x, cell.y, cell.z, Block::Water)) return false;
        inventory = candidate;
        return true;
    }
    return false;
}
'''

BUCKET_HPP = '''
// BUCKET: scoop water with an empty bucket, pour it with a full one. `solidHit` is the
// result of the normal block raycast (or null); `reach` is the interaction distance.
bool useBucket(World& world, Inventory& inventory, Vec3 origin, Vec3 direction,
               float reach, const BlockRayHit* solidHit);
'''

MAIN_BUCKET = '''// BUCKET: scoop water with an empty bucket, pour it with a full one.
        bool usedBucket = false;
        if (!inventoryOpen && !craftingOpen && !worldMouseBlockedUntilRelease && rightClicked) {
            usedBucket = useBucket(world, inventory, camera.position, camera.forward(),
                                   InteractionDistance, hasTarget ? &target : nullptr);
        }
        bool ateFood = false;'''

DETECT = re.compile


def make_bucket_png(textures, dry_run):
    target = textures / "items" / "bucket.png"
    if target.exists():
        print(f"  bucket.png exists, keeping it: {target}")
        return True
    source = textures / "items" / "water_bucket.png"
    if not source.exists():
        print("  water_bucket.png not found: cannot derive bucket.png")
        return False
    if dry_run:
        print(f"  [dry-run] would create {target} from water_bucket.png")
        return True
    spec = importlib.util.spec_from_file_location("generate_atlas", textures / "generate_atlas.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = [bytearray(r) for r in module.read_rgba_png(source)]
    changed = 0
    for row in rows:
        for x in range(len(row) // 4):
            r, g, b, a = row[x * 4:x * 4 + 4]
            if a > 0 and b > r + 25 and b > g + 10:      # the blue water
                row[x * 4:x * 4 + 4] = bytes((0x3C, 0x3C, 0x44, a))
                changed += 1
    module.write_png(target, rows, len(rows[0]) // 4)
    print(f"  created {target} ({changed} water pixels turned into the empty inside)")
    return True


def apply_edit(text, edit):
    if edit.marker in text:
        return text, "skipped"
    if edit.kind == "app":
        return text.rstrip("\n") + "\n" + edit.replace, "applied"
    if edit.kind == "fn":
        result = edit.replace(text)
        return (text, "missing") if result is None else (result, "applied")
    if edit.kind == "rx":
        if len(re.findall(edit.find, text)) != 1:
            return text, "missing"
        return re.sub(edit.find, lambda m: edit.replace.replace("@@", m.group(0)), text), "applied"
    if text.count(edit.find) != 1:
        return text, "missing"
    return text.replace(edit.find, edit.replace), "applied"


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-atlas", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    textures = root / "assets" / "textures"
    problems = []

    chunk_path = root / "src" / "Chunk.hpp"
    chunk_text = chunk_path.read_text(encoding="utf-8") if chunk_path.exists() else ""
    flowing = "|| isFlowingWater(here)" if "isFlowingWater" in chunk_text else ""
    bucket_cpp = BUCKET_CPP.replace("@FLOWING@", flowing)

    if not (textures / "items" / "water_bucket.png").exists():
        problems.append("assets/textures/items/water_bucket.png not found")

    edits = {
        "src/Inventory.hpp": [fn("CraftItem ids", add_craft_items, "WaterBucket = ")],
        "src/Inventory.cpp": [
            rx("display names", r'case CraftItem::Leather: return "Leather";',
               '@@\n    case CraftItem::Bucket: return "Bucket";\n'
               '    case CraftItem::WaterBucket: return "Water Bucket";',
               'case CraftItem::WaterBucket: return "Water Bucket";'),
        ],
        "src/TextureAtlas.hpp": [
            fn("UI tiles Bucket, WaterBucket",
               append_to_enum(r"enum class UiTextureTile[^{]*\{", ["    Bucket,", "    WaterBucket,"]),
               "    WaterBucket,"),
        ],
        "assets/textures/generate_atlas.py": [
            fn("UI_TILES", ui_tiles_edit, '("items/water_bucket.png", "Water bucket")'),
            fn("CENTERED_UI_TILES", centered_edit, '"items/bucket.png", "items/water_bucket.png"'),
        ],
        "src/DroppedItems.cpp": [
            rx("dropped item tiles",
               r"case CraftItem::Leather: return static_cast<int>\(UiTextureTile::Leather\);",
               "@@\n    case CraftItem::Bucket: return static_cast<int>(UiTextureTile::Bucket);\n"
               "    case CraftItem::WaterBucket: return static_cast<int>(UiTextureTile::WaterBucket);",
               "UiTextureTile::WaterBucket);"),
        ],
        "src/HandRenderer.hpp": [
            rx("held item tiles",
               r"case CraftItem::Leather: return static_cast<int>\(UiTextureTile::Leather\);",
               "@@\n            case CraftItem::Bucket: return static_cast<int>(UiTextureTile::Bucket);\n"
               "            case CraftItem::WaterBucket: return static_cast<int>(UiTextureTile::WaterBucket);",
               "UiTextureTile::WaterBucket);"),
        ],
        "src/InventoryUI.cpp": [
            rx("icon condition", r"\|\| item == CraftItem::Leather\b(?!\s*\?)",
               "@@\n           || item == CraftItem::Bucket\n           || item == CraftItem::WaterBucket",
               "|| item == CraftItem::WaterBucket"),
            rx("icon tile choice", r": item == CraftItem::Leather \? UiTextureTile::Leather",
               "@@\n        : item == CraftItem::Bucket ? UiTextureTile::Bucket\n"
               "        : item == CraftItem::WaterBucket ? UiTextureTile::WaterBucket",
               "? UiTextureTile::WaterBucket"),
        ],
        "src/Crafting.hpp": [fn("recipe id", recipe_id_edit, "    Bucket,")],
        "src/Crafting.cpp": [
            fn("recipe", array_append(r"Recipes", RECIPE_ENTRY), "CraftRecipeId::Bucket"),
            fn("pattern", array_append(r"Patterns", PATTERN_ENTRY), "// Bucket: I_I / _I_"),
        ],
        "src/RecipeBook.cpp": [
            rx("recipe tab", r"case CraftRecipeId::Shears:",
               "@@\n    case CraftRecipeId::Bucket:", "case CraftRecipeId::Bucket:", required=False),
        ],
        "src/BlockInteraction.hpp": [app("declare useBucket", BUCKET_HPP, "bool useBucket(")],
        "src/BlockInteraction.cpp": [
            lit("include cmath", "#include <random>", "#include <cmath>\n#include <random>",
                "#include <cmath>", required=False),
            lit("include algorithm", "#include <random>", "#include <algorithm>\n#include <random>",
                "#include <algorithm>", required=False),
            app("useBucket", bucket_cpp, "bool useBucket("),
        ],
        "src/main.cpp": [
            lit("use the bucket", "        bool ateFood = false;", MAIN_BUCKET, "bool usedBucket = false;"),
            rx("block interaction waits for the bucket", r"if \(!ateFood &&",
               "if (!ateFood && !usedBucket &&", "!ateFood && !usedBucket"),
        ],
    }

    new_contents = {}
    print("Checking anchors...")
    for relative, file_edits in edits.items():
        path = root / relative
        if not path.exists():
            problems.append(f"{relative}: file not found")
            continue
        text = original = path.read_text(encoding="utf-8")
        for edit in file_edits:
            text, status = apply_edit(text, edit)
            if status == "missing" and not edit.required:
                status = "n/a"
            print(f"  {status:8} {relative}: {edit.label}")
            if status == "missing":
                problems.append(f"{relative}: anchor '{edit.label}' not found as expected")
        # the UI atlas must be big enough for the two new tiles
        if relative == "assets/textures/generate_atlas.py" and text != original:
            columns = re.search(r"\bUI_COLUMNS = (\d+)", text)
            rows = re.search(r"\bUI_ROWS = (\d+)", text)
            if columns and rows:
                tiles = count_ui_tiles(text)
                needed = math.ceil(tiles / int(columns.group(1)))
                if needed > int(rows.group(1)):
                    text = re.sub(r"\bUI_ROWS = \d+", f"UI_ROWS = {needed}", text)
                    layout = root / "src" / "TextureAtlasLayout.hpp"
                    if layout.exists():
                        layout_text = layout.read_text(encoding="utf-8")
                        if re.search(r"\bUiRows = \d+;", layout_text):
                            new_contents[layout] = re.sub(r"\bUiRows = \d+;",
                                                          f"UiRows = {needed};", layout_text)
                            print(f"  applied  src/TextureAtlasLayout.hpp: UiRows = {needed} "
                                  f"({tiles} tiles)")
                        else:
                            problems.append("src/TextureAtlasLayout.hpp: UiRows not found")
                    else:
                        problems.append("src/TextureAtlasLayout.hpp not found (atlas must grow)")
        if text != original:
            new_contents[path] = text

    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
        print("\nSend me the files named above (current version) and I will fix the anchors.")
        return 1

    if not make_bucket_png(textures, args.dry_run):
        print("NOTHING WAS CHANGED (bucket icon).")
        return 1
    if args.dry_run:
        print(f"\nDry run OK: {len(new_contents)} file(s) would change.")
        return 0

    for path, text in new_contents.items():
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path.relative_to(root)}")
    if not args.no_atlas:
        for name in ("ui_atlas.png",):
            atlas = textures / name
            backup = atlas.with_name(name + "." + TAG)
            if atlas.exists() and not backup.exists():
                shutil.copy2(atlas, backup)
        print("Regenerating atlases...")
        if subprocess.run([sys.executable, "generate_atlas.py"], cwd=textures).returncode != 0:
            print("generate_atlas.py failed (message above). The C++ edits are already applied.")
            return 1
    print("\nDone. Rebuild:  cmake --build build")
    print("Test: craft a Bucket (3 iron ingots in a V), right click a lake: Water Bucket.")
    print("      Right click a block face: a water source appears; the bucket is empty again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
