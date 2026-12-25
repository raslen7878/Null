#!/usr/bin/env python3
"""HONEY_BOTTLE: the honey bottle item.

  * New item CraftItem::HoneyBottle (stack 16, icon items/honey_bottle.png).
  * Getting it: right-click a BEE NEST with an empty glass bottle. A nest has no honey levels in this
    game, so each nest needs 3 minutes before it gives honey again (kept in memory: after a restart every
    nest is full again).
  * Drinking it: hold the use button for 2 s like food (restores 6 hunger, 1.2 saturation; only when you are
    hungry) and you get the empty glass bottle back.
  * Recipes: 4 honey bottles (2x2) -> honey block; honey block + 4 glass bottles -> 4 honey bottles;
    honey bottle -> 3 sugar. (Unlike vanilla, crafting does not hand the bottles back.)
  * The test kit tops you up to 4 honey bottles.
  * Not yet: angry bees, the honey level / honey face of the nest, honeycomb.

Run from the project root, AFTER apply_honey_block.py:   python3 apply_honey_bottle.py [--root DIR]
Then:  cd assets/textures && python3 generate_atlas.py   and rebuild.
All-or-nothing. Backups: <file>.before_honey_bottle.
"""
import argparse
import math
import pathlib
import re
import shutil
import sys

TAG = "HONEY_BOTTLE"
COLUMNS = 6
EDITS = {}
STATE = {}


def fail(message):
    raise SystemExit("apply_honey_bottle.py: " + message + "\nNothing was changed.")


def edit(name, old, new, expected=1):
    def apply(text):
        found = text.count(old)
        if found != expected:
            fail(f"{name}: anchor expected {expected}x, found {found}x:\n{old}")
        return text.replace(old, new)
    EDITS.setdefault(name, []).append(apply)


def fn_edit(name, function):
    EDITS.setdefault(name, []).append(function)


# ============================================================================ Inventory.hpp / .cpp
def craft_item_enum(text):
    start = text.find("enum class CraftItem")
    if start < 0:
        fail("Inventory.hpp: 'enum class CraftItem' not found")
    match = re.compile(r"(\n[ \t]*)Count\s*=\s*(\d+)").search(text, start)
    if match is None:
        fail("Inventory.hpp: 'Count = <number>' not found in the CraftItem enum")
    nl, number = match.group(1), int(match.group(2))
    new = (f"{nl}// {TAG}: appended to preserve saved item IDs."
           f"{nl}HoneyBottle = {number},{nl}Count = {number + 1}")
    return text[:match.start()] + new + text[match.end():]


fn_edit("Inventory.hpp", craft_item_enum)
edit("Inventory.hpp",
     "inline int craftItemStackLimit(CraftItem item) {\n",
     "inline int craftItemStackLimit(CraftItem item) {\n"
     "    if (item == CraftItem::HoneyBottle) return 16;   // HONEY_BOTTLE\n")
edit("Inventory.cpp",
     '    case CraftItem::EnchantedBook: return "Enchanted Book";\n',
     '    case CraftItem::EnchantedBook: return "Enchanted Book";\n'
     '    case CraftItem::HoneyBottle: return "Honey Bottle";   // HONEY_BOTTLE\n')

# ============================================================================ SurvivalStats.cpp
edit("SurvivalStats.cpp",
     "    case CraftItem::DriedKelp: return 0.6f;\n    default: return 0.0f;\n",
     "    case CraftItem::DriedKelp: return 0.6f;\n"
     "    case CraftItem::HoneyBottle: return 1.2f;   // HONEY_BOTTLE\n"
     "    default: return 0.0f;\n")
edit("SurvivalStats.cpp",
     "    case CraftItem::DriedKelp: return 1;\n    default: return 0;\n",
     "    case CraftItem::DriedKelp: return 1;\n"
     "    case CraftItem::HoneyBottle: return 6;   // HONEY_BOTTLE\n"
     "    default: return 0;\n")
edit("SurvivalStats.cpp",
     "    return food == CraftItem::DriedKelp ? 0.8f : 1.6f;\n",
     "    return food == CraftItem::DriedKelp ? 0.8f\n"
     "        : food == CraftItem::HoneyBottle ? 2.0f : 1.6f;   // HONEY_BOTTLE: drinking takes 40 ticks\n")


# ============================================================================ TextureAtlas.hpp (UI tile)
def ui_tile_enum(text):
    start = text.find("enum class UiTextureTile")
    if start < 0:
        fail("TextureAtlas.hpp: 'enum class UiTextureTile' not found")
    open_brace = text.find("{", start)
    end = text.find("\n};", open_brace)
    if open_brace < 0 or end < 0:
        fail("TextureAtlas.hpp: the end of the UiTextureTile enum was not found")
    body = re.sub(r"/\*.*?\*/", "", text[open_brace + 1:end], flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    value = -1
    for token in body.split(","):
        token = token.strip()
        if not token:
            continue
        if "=" in token:
            literal = token.split("=", 1)[1].strip()
            if not re.fullmatch(r"\d+", literal):
                fail(f"TextureAtlas.hpp: a UiTextureTile value is not a plain number ({token!r})")
            value = int(literal)
        else:
            value += 1
    STATE["ui_tile"] = value + 1
    head = text[:end].rstrip()
    lines = head.splitlines()
    if "//" in lines[-1]:
        code, comment = lines[-1].split("//", 1)
        if not code.rstrip().endswith(","):
            lines[-1] = code.rstrip() + ",   //" + comment
        head = "\n".join(lines)
    elif not head.endswith(","):
        head += ","
    head += f"\n    // {TAG}: item icon, tile {STATE['ui_tile']} (items/honey_bottle.png)\n    HoneyBottle"
    return head + text[end:]


fn_edit("TextureAtlas.hpp", ui_tile_enum)

# ============================================================================ icons
edit("DroppedItems.cpp",
     "    case CraftItem::Hopper: return static_cast<int>(UiTextureTile::Hopper);   // HOPPER_BLOCK\n",
     "    case CraftItem::Hopper: return static_cast<int>(UiTextureTile::Hopper);   // HOPPER_BLOCK\n"
     "    case CraftItem::HoneyBottle: return static_cast<int>(UiTextureTile::HoneyBottle);   // HONEY_BOTTLE\n")
edit("HandRenderer.hpp",
     "            case CraftItem::Hopper: return static_cast<int>(UiTextureTile::Hopper);   // HOPPER_BLOCK\n",
     "            case CraftItem::Hopper: return static_cast<int>(UiTextureTile::Hopper);   // HOPPER_BLOCK\n"
     "            case CraftItem::HoneyBottle: return static_cast<int>(UiTextureTile::HoneyBottle);   // HONEY_BOTTLE\n")
edit("InventoryUI.cpp",
     "        || item == CraftItem::Hopper   // HOPPER_BLOCK\n",
     "        || item == CraftItem::Hopper   // HOPPER_BLOCK\n"
     "        || item == CraftItem::HoneyBottle   // HONEY_BOTTLE\n")
edit("InventoryUI.cpp",
     "                : item == CraftItem::Hopper ? UiTextureTile::Hopper   // HOPPER_BLOCK\n",
     "                : item == CraftItem::Hopper ? UiTextureTile::Hopper   // HOPPER_BLOCK\n"
     "                : item == CraftItem::HoneyBottle ? UiTextureTile::HoneyBottle   // HONEY_BOTTLE\n")

# ============================================================================ BlockInteraction.cpp: bee nest
edit("BlockInteraction.cpp",
     "#include <random>\n",
     "#include <random>\n#include <chrono>   // HONEY_BOTTLE\n#include <map>\n#include <tuple>\n")
edit("BlockInteraction.cpp",
     "    if (!held.isCraftItem() || held.craftItem != CraftItem::EmptyGlassBottle) return false;\n\n"
     "    const Vec3 look = normalize(direction);\n",
     "    if (!held.isCraftItem() || held.craftItem != CraftItem::EmptyGlassBottle) return false;\n\n"
     "    // HONEY_BOTTLE: a bee nest gives honey. It has no honey levels, so each nest has to rest for\n"
     "    // 3 minutes before it gives again (kept in memory: every nest is full again after a restart).\n"
     "    if (solidHit != nullptr && solidHit->blockType == Block::BeeNest) {\n"
     "        static std::map<std::tuple<int, int, int>, std::chrono::steady_clock::time_point> lastHoney;\n"
     "        const auto key = std::make_tuple(solidHit->block.x, solidHit->block.y, solidHit->block.z);\n"
     "        const auto now = std::chrono::steady_clock::now();\n"
     "        const auto previous = lastHoney.find(key);\n"
     "        if (previous != lastHoney.end() && now - previous->second < std::chrono::seconds(180)) {\n"
     "            return false;\n"
     "        }\n"
     "        Inventory candidate = inventory;\n"
     "        if (held.count == 1) {\n"
     "            if (!candidate.setSlot(slot, {Block::Air, 1, ToolType::None, 0, CraftItem::HoneyBottle})) {\n"
     "                return false;\n"
     "            }\n"
     "        } else if (!candidate.remove(slot, 1) || candidate.add(CraftItem::HoneyBottle, 1) != 0) {\n"
     "            return false;\n"
     "        }\n"
     "        lastHoney[key] = now;\n"
     "        inventory = candidate;\n"
     "        return true;\n"
     "    }\n\n"
     "    const Vec3 look = normalize(direction);\n")

# ============================================================================ main.cpp
edit("main.cpp",
     "                    if (ateFood) {   // FOOD_EFFECTS\n"
     "                        spawnEatCrumbs(eatenFood, BlockBreakParticles::EatParticlesPerBite + 3);\n",
     "                    if (ateFood) {   // FOOD_EFFECTS\n"
     "                        if (eatenFood == CraftItem::HoneyBottle) {   // HONEY_BOTTLE: the bottle comes back\n"
     "                            (void)inventory.add(CraftItem::EmptyGlassBottle, 1);\n"
     "                        }\n"
     "                        spawnEatCrumbs(eatenFood, BlockBreakParticles::EatParticlesPerBite + 3);\n")
edit("main.cpp",
     "        if (inventory.count(CraftItem::Chest) < 2)\n"
     "            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));\n",
     "        if (inventory.count(CraftItem::Chest) < 2)\n"
     "            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));\n"
     "        if (inventory.count(CraftItem::HoneyBottle) < 4)   // HONEY_BOTTLE\n"
     "            inventory.add(CraftItem::HoneyBottle, 4 - inventory.count(CraftItem::HoneyBottle));\n")

# ============================================================================ Crafting.cpp
edit("Crafting.cpp",
     "        for (std::size_t index = 0; index < result.recipes.size(); ++index) {\n"
     "            result.recipes[index].displayName = result.names[index].c_str();\n",
     "        // HONEY_BOTTLE: addExtra only makes blocks, so this one makes items. Same rules.\n"
     "        const auto addExtraItem = [&](const char* name, const std::vector<RecipeIngredient>& ingredients,\n"
     "                                      int width, int height, const std::array<int, 9>& cells,\n"
     "                                      CraftItem output, int outputQuantity, bool shapeless = false) {\n"
     "            const std::size_t id = Recipes.size() + result.recipes.size();\n"
     "            result.names.push_back(name);\n"
     "            CraftRecipe recipe{static_cast<CraftRecipeId>(id), \"\", {}, {}, output,\n"
     "                               ToolType::None, outputQuantity, ArmorType::None, {}, Block::Air};\n"
     "            RecipeIngredient* slots[3] = {&recipe.first, &recipe.second, &recipe.third};\n"
     "            CraftPattern pattern;\n"
     "            pattern.width = width;\n"
     "            pattern.height = height;\n"
     "            pattern.shapeless = shapeless;\n"
     "            pattern.mirrorable = true;\n"
     "            for (std::size_t kind = 0; kind < ingredients.size() && kind < 3; ++kind) {\n"
     "                *slots[kind] = ingredients[kind];\n"
     "                int total = 0;\n"
     "                for (std::size_t cell = 0; cell < 9; ++cell) {\n"
     "                    if (cells[cell] == static_cast<int>(kind) + 1) {\n"
     "                        pattern.cells[cell] = ingredients[kind];\n"
     "                        ++total;\n"
     "                    }\n"
     "                }\n"
     "                slots[kind]->quantity = total;\n"
     "            }\n"
     "            result.recipes.push_back(recipe);\n"
     "            result.patterns.push_back(pattern);\n"
     "        };\n"
     "        addExtra(\"Honey Block\", {itemIngredient(CraftItem::HoneyBottle)}, 2, 2,\n"
     "                 {{1, 1, 1, 1, 0, 0, 0, 0, 0}}, Block::HoneyBlock, 1);\n"
     "        addExtraItem(\"Honey Bottle\", {blockIngredient(Block::HoneyBlock),\n"
     "                                      itemIngredient(CraftItem::EmptyGlassBottle)},\n"
     "                     5, 1, {{1, 2, 2, 2, 2, 0, 0, 0, 0}}, CraftItem::HoneyBottle, 4, true);\n"
     "        addExtraItem(\"Sugar from Honey\", {itemIngredient(CraftItem::HoneyBottle)}, 1, 1,\n"
     "                     {{1, 0, 0, 0, 0, 0, 0, 0, 0}}, CraftItem::Sugar, 3, true);\n"
     "        for (std::size_t index = 0; index < result.recipes.size(); ++index) {\n"
     "            result.recipes[index].displayName = result.names[index].c_str();\n")


def find_file(root, name):
    direct = root / "src" / name
    if direct.is_file():
        return direct
    hits = [p for p in root.rglob(name) if p.is_file()
            and not any(part in ("tests", "tools", "build", "build_asan", "end", "nether", ".git")
                        for part in p.parts)]
    if len(hits) == 1:
        return hits[0]
    fail(f"could not find a unique {name} under {root} (found {len(hits)})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    root = pathlib.Path(parser.parse_args().root).resolve()
    if "HoneyBlock" not in find_file(root, "Chunk.hpp").read_text(encoding="utf-8"):
        fail("Chunk.hpp has no HoneyBlock: run apply_honey_block.py first (the recipes need it)")
    atlas_py = root / "assets" / "textures" / "generate_atlas.py"
    layout = find_file(root, "TextureAtlasLayout.hpp")
    if not atlas_py.is_file():
        fail(f"{atlas_py} not found")
    if not (root / "assets" / "textures" / "items" / "honey_bottle.png").is_file():
        print("note: assets/textures/items/honey_bottle.png is missing (the icon will be blank)")

    results = {}
    for name, functions in EDITS.items():
        path = find_file(root, name)
        text = path.read_text(encoding="utf-8")
        if TAG in text:
            print(f"{path}: already patched, skipping")
            continue
        for function in functions:
            text = function(text)
        results[path] = text

    if "ui_tile" in STATE:
        tile = STATE["ui_tile"]
        atlas = atlas_py.read_text(encoding="utf-8")
        anchor = '    (307, "items/comparator.png", "Comparator"),   # REDSTONE_COMPARATOR\n'
        if atlas.count(anchor) != 1:
            fail("generate_atlas.py: the PATCHED_UI_TILES comparator line was not found exactly once")
        atlas = atlas.replace(
            anchor, anchor + f'    ({tile}, "items/honey_bottle.png", "Honey bottle"),   # {TAG}\n')
        required = math.ceil((tile + 1) / COLUMNS)
        rows_match = re.search(r"(?m)^(UI_ROWS\s*=\s*)(\d+)", atlas)
        if rows_match is None:
            fail("generate_atlas.py: UI_ROWS not found")
        note = ""
        if int(rows_match.group(2)) < required:
            atlas = atlas[:rows_match.start(2)] + str(required) + atlas[rows_match.end(2):]
            note += f" UI_ROWS -> {required};"
        results[atlas_py] = atlas
        layout_text = layout.read_text(encoding="utf-8")
        layout_match = re.search(r"(constexpr int UiRows = )(\d+)", layout_text)
        if layout_match is None:
            fail("TextureAtlasLayout.hpp: UiRows not found")
        if int(layout_match.group(2)) < required:
            layout_text = (layout_text[:layout_match.start(2)] + str(required)
                           + layout_text[layout_match.end(2):])
            results[layout] = layout_text
            note += f" UiRows -> {required};"
        STATE["note"] = f"icon tile {tile};{note or ' the UI atlas rows were already big enough.'}"

    for path, text in results.items():
        backup = path.with_name(path.name + ".before_honey_bottle")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    if STATE.get("note"):
        print(STATE["note"])
    print("Next: cd assets/textures && python3 generate_atlas.py ; rebuild")
    return 0


if __name__ == "__main__":
    sys.exit(main())
