#!/usr/bin/env python3
"""CRAFTER: the crafter block (autocrafting), a third kind in the dispenser / dropper family.

  * Same 9-slot container and screen as the dispenser (title "Crafter"), 6 directions: the mouth looks at the
    clicked side, like your dispenser. isDispenser() now also answers true for a crafter, so breaking it gives
    the items back, hoppers fill / empty it and comparators read it with no extra code.
  * A redstone pulse (rising edge, like a dispenser) reads the 9 slots as a 3x3 crafting grid and uses your
    craftingGridResult(): every recipe the crafting table knows. One item is used up from each filled slot and
    the result goes into the container in front (chest, barrel, hopper, dispenser / dropper, crafter) or, when
    there is none or it is full, falls out of the mouth as an item.
  * Recipe (vanilla): 5 iron ingots, a crafting table, 2 redstone dust, a dropper:  III / ITI / RDR
  * The test kit tops you up to 2 crafters.
  * Textures: crafter_top / bottom / north (the mouth) / south (the back) / east / west and their _triggered
    versions (assets/textures/blocks). The _crafting versions and gui/crafter.png are not used yet.
  * Not yet: slots you can switch off, the crafting flash, buckets / bottles coming back as leftovers, and
    the preview of the result in the screen.

Run from the project root:  python3 apply_crafter.py [--root DIR]
Then:  cd assets/textures && python3 generate_atlas.py   and rebuild.
All-or-nothing. Backups: <file>.before_crafter.
"""
import argparse
import math
import pathlib
import re
import shutil
import sys

TAG = "CRAFTER"
COLUMNS = 6
EDITS = {}
STATE = {}
TILES = (  # (enum name, file, label)
    ("CrafterTop", "crafter_top.png", "Crafter top"),
    ("CrafterTopTriggered", "crafter_top_triggered.png", "Crafter top triggered"),
    ("CrafterBottom", "crafter_bottom.png", "Crafter bottom"),
    ("CrafterNorth", "crafter_north.png", "Crafter north (mouth)"),
    ("CrafterSouth", "crafter_south.png", "Crafter south (back)"),
    ("CrafterSouthTriggered", "crafter_south_triggered.png", "Crafter south triggered"),
    ("CrafterEast", "crafter_east.png", "Crafter east"),
    ("CrafterEastTriggered", "crafter_east_triggered.png", "Crafter east triggered"),
    ("CrafterWest", "crafter_west.png", "Crafter west"),
    ("CrafterWestTriggered", "crafter_west_triggered.png", "Crafter west triggered"),
)


def fail(message):
    raise SystemExit("apply_crafter.py: " + message + "\nNothing was changed.")


def edit(name, old, new, expected=1):
    def apply(text):
        found = text.count(old)
        if found != expected:
            fail(f"{name}: anchor expected {expected}x, found {found}x:\n{old}")
        return text.replace(old, new)
    EDITS.setdefault(name, []).append(apply)


def fn_edit(name, function):
    EDITS.setdefault(name, []).append(function)


def close_last_enumerator(body, what):
    body = body.rstrip()
    lines = body.splitlines()
    last = lines[-1]
    if "//" in last:
        code, comment = last.split("//", 1)
        if not code.strip():
            fail(f"Chunk.hpp: the last line of the {what} enum is only a comment")
        if not code.rstrip().endswith(","):
            lines[-1] = code.rstrip() + ",   //" + comment
        return "\n".join(lines)
    return body if body.endswith(",") else body + ","


# ============================================================================ BlockStates.hpp
edit("BlockStates.hpp",
     "// REDSTONE_DISPENSER: dispenser / dropper. facing = the side the mouth looks at: 0 -x, 1 +x, 2 up, 3 down, 4 -z, 5 +z.\n"
     "inline bool isDispenser(Block block) {\n"
     "    return block >= Block::DispenserState0 && block <= Block::DispenserStateLast;\n"
     "}\n",
     "// CRAFTER: a third kind in the dispenser family. ids = CrafterState0 + facing * 2 + triggered, the facing is\n"
     "// numbered like the dispenser's (0 -x, 1 +x, 2 up, 3 down, 4 -z, 5 +z).\n"
     "inline bool isCrafter(Block block) {\n"
     "    return block >= Block::CrafterState0 && block <= Block::CrafterStateLast;\n"
     "}\n"
     "constexpr Block crafterBlock(int facing, bool triggered) {\n"
     "    const int clamped = facing < 0 ? 0 : (facing > 5 ? 5 : facing);\n"
     "    return static_cast<Block>(static_cast<int>(Block::CrafterState0) + clamped * 2 + (triggered ? 1 : 0));\n"
     "}\n"
     "inline int crafterFacing(Block block) {\n"
     "    return isCrafter(block) ? (static_cast<int>(block) - static_cast<int>(Block::CrafterState0)) / 2 : 0;\n"
     "}\n"
     "inline bool crafterTriggered(Block block) {\n"
     "    return isCrafter(block) && ((static_cast<int>(block) - static_cast<int>(Block::CrafterState0)) & 1) != 0;\n"
     "}\n\n"
     "// REDSTONE_DISPENSER: dispenser / dropper. facing = the side the mouth looks at: 0 -x, 1 +x, 2 up, 3 down, 4 -z, 5 +z.\n"
     "inline bool isDispenser(Block block) {   // CRAFTER: a crafter is a nine-slot box too\n"
     "    return (block >= Block::DispenserState0 && block <= Block::DispenserStateLast) || isCrafter(block);\n"
     "}\n")
edit("BlockStates.hpp",
     "    return isDispenser(block) && (static_cast<int>(block) - static_cast<int>(Block::DispenserState0)) >= 12;\n",
     "    return isDispenser(block) && !isCrafter(block)   // CRAFTER\n"
     "        && (static_cast<int>(block) - static_cast<int>(Block::DispenserState0)) >= 12;\n")
edit("BlockStates.hpp",
     "    return isDispenser(block) ? ((static_cast<int>(block) - static_cast<int>(Block::DispenserState0)) % 12) / 2 : 0;\n",
     "    if (isCrafter(block)) return crafterFacing(block);   // CRAFTER\n"
     "    return isDispenser(block) ? ((static_cast<int>(block) - static_cast<int>(Block::DispenserState0)) % 12) / 2 : 0;\n")
edit("BlockStates.hpp",
     "    return isDispenser(block) && ((static_cast<int>(block) - static_cast<int>(Block::DispenserState0)) & 1) != 0;\n",
     "    if (isCrafter(block)) return crafterTriggered(block);   // CRAFTER\n"
     "    return isDispenser(block) && ((static_cast<int>(block) - static_cast<int>(Block::DispenserState0)) & 1) != 0;\n")


# ================================================================================ Chunk.hpp
def block_enum(text):
    marker = '\n};\n#include "ShapedBlocks.hpp"'
    end = text.find(marker)
    if end < 0:
        fail('Chunk.hpp: the end of the Block enum (before #include "ShapedBlocks.hpp") not found')
    body = close_last_enumerator(text[:end], "Block")
    body += ("\n    // CRAFTER: facing(6) x triggered(2) = 12 ids\n"
             "    CrafterState0,\n    CrafterStateLast = CrafterState0 + 11")
    text = body + text[end:]
    count_pattern = re.compile(
        r"(inline constexpr std::size_t BlockCount =\s*static_cast<std::size_t>\(Block::)\w+(\) \+ 1;)")
    if len(count_pattern.findall(text)) != 1:
        fail("Chunk.hpp: the BlockCount definition was not found exactly once")
    return count_pattern.sub(r"\g<1>CrafterStateLast\g<2>   // CRAFTER", text, count=1)


def next_tile_id(body):
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    value = -1
    for token in body.split(","):
        token = token.strip()
        if not token:
            continue
        if "=" in token:
            literal = token.split("=", 1)[1].strip()
            if not re.fullmatch(r"\d+", literal):
                fail(f"Chunk.hpp: a TextureTile value is not a plain number ({token!r})")
            value = int(literal)
        else:
            value += 1
    return value + 1


def tile_enum(text):
    start = text.find("enum class TextureTile")
    if start < 0:
        fail("Chunk.hpp: 'enum class TextureTile' not found")
    open_brace = text.find("{", start)
    end = text.find("\n};", open_brace)
    if open_brace < 0 or end < 0:
        fail("Chunk.hpp: the end of the TextureTile enum was not found")
    STATE["first_tile"] = next_tile_id(text[open_brace + 1:end])
    first = STATE["first_tile"]
    body = close_last_enumerator(text[:end], "TextureTile")
    names = ", ".join(name for name, _, _ in TILES)
    body += f"\n    // CRAFTER: atlas tiles {first}..{first + len(TILES) - 1}\n    {names}"
    return body + text[end:]


fn_edit("Chunk.hpp", block_enum)
fn_edit("Chunk.hpp", tile_enum)

# ================================================================================ Chunk.cpp
edit("Chunk.cpp",
     "    if (redstone::isDispenser(block)) {   // REDSTONE_DISPENSER: mouth on the facing side, furnace pictures elsewhere\n",
     "    if (redstone::isCrafter(block)) {   // CRAFTER: north = the mouth, south = the back, top = the grid\n"
     "        const int crafterSide = redstone::crafterFacing(block);\n"
     "        const bool lit = redstone::crafterTriggered(block);\n"
     "        if (face == crafterSide) return TextureTile::CrafterNorth;\n"
     "        if (face == (crafterSide ^ 1)) return lit ? TextureTile::CrafterSouthTriggered : TextureTile::CrafterSouth;\n"
     "        if (face == 2) return lit ? TextureTile::CrafterTopTriggered : TextureTile::CrafterTop;\n"
     "        if (face == 3) return TextureTile::CrafterBottom;\n"
     "        if (face <= 1) return lit ? TextureTile::CrafterEastTriggered : TextureTile::CrafterEast;\n"
     "        return lit ? TextureTile::CrafterWestTriggered : TextureTile::CrafterWest;\n"
     "    }\n"
     "    if (redstone::isDispenser(block)) {   // REDSTONE_DISPENSER: mouth on the facing side, furnace pictures elsewhere\n")

# ================================================================================ Redstone.hpp / .cpp
edit("Redstone.hpp",
     "    bool dropper{false};\n};\n",
     "    bool dropper{false};\n    bool crafter{false};   // CRAFTER: craft instead of throwing an item out\n};\n")
edit("Redstone.cpp",
     "        const bool dropper = dispenserIsDropper(current);\n"
     "        const int facing = dispenserFacing(current);\n"
     "        const bool triggered = dispenserTriggered(current);\n"
     "        if (powered && !triggered) {\n"
     "            writeBlock(position, dispenserBlock(dropper, facing, true));\n"
     "            if (dispenseEvents.size() < 256) dispenseEvents.push_back({position, facing, dropper});\n"
     "        } else if (!powered && triggered) {\n"
     "            writeBlock(position, dispenserBlock(dropper, facing, false));\n"
     "        }\n",
     "        const bool dropper = dispenserIsDropper(current);\n"
     "        const bool crafter = isCrafter(current);   // CRAFTER\n"
     "        const int facing = dispenserFacing(current);\n"
     "        const bool triggered = dispenserTriggered(current);\n"
     "        if (powered && !triggered) {\n"
     "            writeBlock(position, crafter ? crafterBlock(facing, true) : dispenserBlock(dropper, facing, true));\n"
     "            if (dispenseEvents.size() < 256) dispenseEvents.push_back({position, facing, dropper, crafter});\n"
     "        } else if (!powered && triggered) {\n"
     "            writeBlock(position, crafter ? crafterBlock(facing, false) : dispenserBlock(dropper, facing, false));\n"
     "        }\n")

# ================================================================================ InventoryUI.hpp / .cpp
edit("InventoryUI.hpp",
     "    void setDispenserMode(bool on, bool dropper = false) { dispenserMode = on; dropperMode = dropper; }\n",
     "    void setDispenserMode(bool on, bool dropper = false, bool crafter = false) {   // CRAFTER: the third kind\n"
     "        dispenserMode = on;\n"
     "        dropperMode = dropper;\n"
     "        crafterMode = crafter;\n"
     "    }\n")
edit("InventoryUI.hpp",
     "    bool dropperMode{false};\n",
     "    bool dropperMode{false};\n    bool crafterMode{false};   // CRAFTER\n")
edit("InventoryUI.cpp",
     "            dispenserMode ? (dropperMode ? \"Dropper\" : \"Dispenser\") : \"Hopper\", s,\n",
     "            dispenserMode ? (crafterMode ? \"Crafter\" : (dropperMode ? \"Dropper\" : \"Dispenser\")) : \"Hopper\", s,\n")

# ================================================================================ BlockInteraction.cpp
edit("BlockInteraction.cpp",
     "            else if (redstone::isDispenser(actual))   // REDSTONE_DISPENSER\n",
     "            else if (redstone::isCrafter(actual)) drop = redstone::crafterBlock(0, false);   // CRAFTER\n"
     "            else if (redstone::isDispenser(actual))   // REDSTONE_DISPENSER\n")
edit("BlockInteraction.cpp",
     "    if (redstone::isDispenser(placementBlock))\n"
     "        placementBlock = redstone::dispenserBlock(redstone::dispenserIsDropper(placementBlock),\n"
     "                                                  static_cast<int>(hit.face), false);\n",
     "    if (redstone::isCrafter(placementBlock))   // CRAFTER: the mouth looks at the clicked side too\n"
     "        placementBlock = redstone::crafterBlock(static_cast<int>(hit.face), false);\n"
     "    else if (redstone::isDispenser(placementBlock))\n"
     "        placementBlock = redstone::dispenserBlock(redstone::dispenserIsDropper(placementBlock),\n"
     "                                                  static_cast<int>(hit.face), false);\n")

# ================================================================================ Inventory.cpp
edit("Inventory.cpp",
     "        || redstone::isHopper(type)   // HOPPER_BLOCK\n",
     "        || redstone::isHopper(type)   // HOPPER_BLOCK\n"
     "        || redstone::isCrafter(type)   // CRAFTER\n")
edit("Inventory.cpp",
     '    case Block::Chest: return "Chest";\n',
     '    case Block::Chest: return "Chest";\n'
     '    case Block::CrafterState0: return "Crafter";   // CRAFTER\n')

# ================================================================================ Crafting.cpp
edit("Crafting.cpp",
     "        for (std::size_t index = 0; index < result.recipes.size(); ++index) {\n"
     "            result.recipes[index].displayName = result.names[index].c_str();\n",
     "        // CRAFTER: addExtra handles three kinds of ingredient; the crafter needs four (iron, a crafting\n"
     "        // table, redstone, a dropper), so this is the same helper with the fourth slot of the recipe.\n"
     "        const auto addExtraFour = [&](const char* name, const std::vector<RecipeIngredient>& ingredients,\n"
     "                                      int width, int height, const std::array<int, 9>& cells,\n"
     "                                      Block output, int outputQuantity) {\n"
     "            const std::size_t id = Recipes.size() + result.recipes.size();\n"
     "            result.names.push_back(name);\n"
     "            CraftRecipe recipe{static_cast<CraftRecipeId>(id), \"\", {}, {}, CraftItem::None,\n"
     "                               ToolType::None, outputQuantity, ArmorType::None, {}, output};\n"
     "            RecipeIngredient* slots[4] = {&recipe.first, &recipe.second, &recipe.third, &recipe.fourth};\n"
     "            CraftPattern pattern;\n"
     "            pattern.width = width;\n"
     "            pattern.height = height;\n"
     "            pattern.shapeless = false;\n"
     "            pattern.mirrorable = true;\n"
     "            for (std::size_t kind = 0; kind < ingredients.size() && kind < 4; ++kind) {\n"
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
     "        addExtraFour(\"Crafter\",\n"
     "                     {iron, itemIngredient(CraftItem::CraftingTable),\n"
     "                      itemIngredient(CraftItem::RedstoneDust),\n"
     "                      blockIngredient(redstone::dispenserBlock(true, 0, false))},\n"
     "                     3, 3, {{1, 1, 1, 1, 2, 1, 3, 4, 3}}, redstone::crafterBlock(0, false), 1);\n"
     "        for (std::size_t index = 0; index < result.recipes.size(); ++index) {\n"
     "            result.recipes[index].displayName = result.names[index].c_str();\n")

# ================================================================================ main.cpp
edit("main.cpp",
     "            for (const redstone::DispenseEvent& shot : world.takeRedstoneDispenses()) {\n"
     "                ChestState* box = chests.find(shot.position.x, shot.position.y, shot.position.z);\n"
     "                if (box == nullptr) continue;\n",
     "            for (const redstone::DispenseEvent& shot : world.takeRedstoneDispenses()) {\n"
     "                ChestState* box = chests.find(shot.position.x, shot.position.y, shot.position.z);\n"
     "                if (box == nullptr) continue;\n"
     "                if (shot.crafter) {   // CRAFTER: craft what the nine slots show and put it in front\n"
     "                    std::array<ItemStack, 9> craftGrid{};\n"
     "                    for (std::size_t s = 0; s < 9; ++s) craftGrid[s] = box->slots[s];\n"
     "                    ItemStack crafted = craftingGridResult(craftGrid, 3);\n"
     "                    if (crafted.empty()) continue;\n"
     "                    for (std::size_t s = 0; s < 9; ++s) {   // one of each filled slot is used up\n"
     "                        if (box->slots[s].empty()) continue;\n"
     "                        if (--box->slots[s].count <= 0) box->slots[s] = ItemStack{};\n"
     "                    }\n"
     "                    int mouthX = 0, mouthY = 0, mouthZ = 0;\n"
     "                    redstone::observerDirection(shot.facing, mouthX, mouthY, mouthZ);\n"
     "                    const int frontX = shot.position.x + mouthX;\n"
     "                    const int frontY = shot.position.y + mouthY;\n"
     "                    const int frontZ = shot.position.z + mouthZ;\n"
     "                    Block frontBlock = Block::Air;\n"
     "                    std::size_t frontSlots = 0;\n"
     "                    if (world.tryGetBlockAtWorld(frontX, frontY, frontZ, frontBlock)) {\n"
     "                        if (redstone::isHopper(frontBlock)) frontSlots = HopperSlotCount;\n"
     "                        else if (redstone::isDispenser(frontBlock)) frontSlots = DispenserSlotCount;\n"
     "                        else if (redstone::isChestLike(frontBlock) || isBarrelBlock(frontBlock)) frontSlots = ChestSlotCount;\n"
     "                    }\n"
     "                    int remaining = crafted.count;\n"
     "                    if (frontSlots > 0) {\n"
     "                        ChestState& frontBox = chests.open(frontX, frontY, frontZ);\n"
     "                        ItemStack one = crafted;\n"
     "                        one.count = 1;\n"
     "                        while (remaining > 0 && chestInsertOne(frontBox, frontSlots, one)) --remaining;\n"
     "                    }\n"
     "                    if (remaining > 0) {   // no container (or it is full): the rest falls out of the mouth\n"
     "                        crafted.count = remaining;\n"
     "                        const Vec3 mouth{static_cast<float>(shot.position.x) + 0.5f + static_cast<float>(mouthX) * 0.7f,\n"
     "                                         static_cast<float>(shot.position.y) + 0.5f + static_cast<float>(mouthY) * 0.7f\n"
     "                                             - (mouthY == 0 ? 0.15f : 0.0f),\n"
     "                                         static_cast<float>(shot.position.z) + 0.5f + static_cast<float>(mouthZ) * 0.7f};\n"
     "                        const Vec3 push{static_cast<float>(mouthX) * 1.6f,\n"
     "                                        static_cast<float>(mouthY) * 1.6f + (mouthY == 0 ? 1.0f : 0.0f),\n"
     "                                        static_cast<float>(mouthZ) * 1.6f};\n"
     "                        droppedItems.spawnStack(crafted, mouth, push, false, 0.0f, 0.4f);\n"
     "                    }\n"
     "                    continue;\n"
     "                }\n")
edit("main.cpp",
     "                inventoryUI.setDispenserMode(true, redstone::dispenserIsDropper(target.blockType));\n",
     "                inventoryUI.setDispenserMode(true, redstone::dispenserIsDropper(target.blockType),\n"
     "                                             redstone::isCrafter(target.blockType));   // CRAFTER\n")
edit("main.cpp",
     "        if (inventory.count(CraftItem::Chest) < 2)\n"
     "            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));\n",
     "        if (inventory.count(CraftItem::Chest) < 2)\n"
     "            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));\n"
     "        if (inventory.count(redstone::crafterBlock(0, false)) < 2)   // CRAFTER\n"
     "            inventory.add(redstone::crafterBlock(0, false),\n"
     "                          2 - inventory.count(redstone::crafterBlock(0, false)));\n")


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
    if "isHopper" not in find_file(root, "BlockStates.hpp").read_text(encoding="utf-8"):
        fail("BlockStates.hpp has no isHopper (the hopper patches carry the anchors)")
    atlas_py = root / "assets" / "textures" / "generate_atlas.py"
    layout = find_file(root, "TextureAtlasLayout.hpp")
    if not atlas_py.is_file():
        fail(f"{atlas_py} not found")
    for _, file_name, _ in TILES:
        if not (root / "assets" / "textures" / "blocks" / file_name).is_file():
            print(f"note: assets/textures/blocks/{file_name} is missing (the atlas will use a placeholder)")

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
    if "first_tile" not in STATE:
        print("Chunk.hpp was already patched: the atlas files are left alone")
    else:
        first = STATE["first_tile"]
        atlas = atlas_py.read_text(encoding="utf-8")
        ids = [int(m) for m in re.findall(r"(?m)^\s*\((\d+),\s*\"", atlas)]
        if not ids or max(ids) + 1 != first:
            fail(f"tile ids disagree: the TextureTile enum has {first} tiles, but the explicit table in "
                 f"generate_atlas.py ends at {max(ids) if ids else None}. Send me generate_atlas.py "
                 "(run the earlier texture patches first if you have not).")
        table_end = "\n)\n\n# Item sprites are 16x16"
        if atlas.count(table_end) != 1:
            fail("generate_atlas.py: the end of the explicit tile table was not found exactly once")
        entries = f",\n    # {TAG}\n" + ",\n".join(
            f'    ({first + i}, "blocks/{file_name}", "{label}")'
            for i, (_, file_name, label) in enumerate(TILES))
        atlas = atlas.replace(table_end, entries + table_end)
        required = math.ceil((first + len(TILES)) / COLUMNS)
        rows_match = re.search(r"(?m)^(BLOCK_ROWS\s*=\s*)(\d+)", atlas)
        if rows_match is None:
            fail("generate_atlas.py: BLOCK_ROWS not found")
        note = ""
        if int(rows_match.group(2)) < required:
            atlas = atlas[:rows_match.start(2)] + str(required) + atlas[rows_match.end(2):]
            note += f" BLOCK_ROWS -> {required};"
        results[atlas_py] = atlas
        layout_text = layout.read_text(encoding="utf-8")
        layout_match = re.search(r"(constexpr int BlockRows = )(\d+)", layout_text)
        if layout_match is None:
            fail("TextureAtlasLayout.hpp: BlockRows not found")
        if int(layout_match.group(2)) < required:
            layout_text = (layout_text[:layout_match.start(2)] + str(required)
                           + layout_text[layout_match.end(2):])
            layout_text = layout_text.replace(f"BlockRows = {required};",
                                              f"BlockRows = {required};   // {TAG}", 1)
            results[layout] = layout_text
            note += f" BlockRows -> {required};"
        STATE["note"] = f"tiles {first}..{first + len(TILES) - 1};{note or ' the atlas rows were already big enough.'}"

    for path, text in results.items():
        backup = path.with_name(path.name + ".before_crafter")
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
