#!/usr/bin/env python3
"""COPPER_BULB: the copper bulb (4 oxidation stages, lit / powered states).

  * 16 block ids (oxidation x lit x powered), full cubes with the 16 textures from assets/textures/blocks
    (copper_bulb[_lit][_powered].png, exposed_ / weathered_ / oxidized_ ...).
  * Redstone: every time it GETS a signal (unpowered -> powered) the light switches; losing the signal
    does nothing, exactly like vanilla. Placing it next to power switches it on once.
  * Light: lit gives light like a lamp, dimmer when more oxidised (15 / 12 / 8 / 4).
  * A comparator behind it reads 15 while it is lit.
  * It oxidises over time like the other copper blocks, keeping lit / powered.
  * Crafting (3 sticks stand in for blaze rods, like the brewing stand): copper block (any stage) at the top,
    redstone dust in the middle between 2 sticks, 1 stick at the bottom -> 4 bulbs of the same stage.
  * Breaking it drops an unlit bulb of its stage. The test kit tops you up to 4 bulbs.
  * Not yet: waxing, its own hardness / sound (it uses the default ones).

Textures are already in assets/textures/blocks. Run from the project root:
    python3 apply_copper_bulb.py [--root DIR]
Then:  cd assets/textures && python3 generate_atlas.py   and rebuild.
All-or-nothing. Backups: <file>.before_copper_bulb.
"""
import argparse
import math
import pathlib
import re
import shutil
import sys

TAG = "COPPER_BULB"
COLUMNS = 6
EDITS = {}
STATE = {}

PREFIXES = ("", "exposed_", "weathered_", "oxidized_")
LABELS = ("Copper bulb", "Exposed copper bulb", "Weathered copper bulb", "Oxidized copper bulb")


def fail(message):
    raise SystemExit("apply_copper_bulb.py: " + message + "\nNothing was changed.")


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
     "inline bool isRedstonePlaceableItem(Block block) {\n",
     "// COPPER_BULB: ids = CopperBulbState0 + oxidation * 4 + lit * 2 + powered; oxidation 0 copper,\n"
     "// 1 exposed, 2 weathered, 3 oxidized.\n"
     "inline bool isCopperBulb(Block block) {\n"
     "    return block >= Block::CopperBulbState0 && block <= Block::CopperBulbStateLast;\n}\n"
     "inline constexpr Block copperBulbBlock(int oxidation, bool lit, bool powered) {\n"
     "    return static_cast<Block>(static_cast<int>(Block::CopperBulbState0)\n"
     "        + ((oxidation < 0 ? 0 : oxidation > 3 ? 3 : oxidation) * 2 + (lit ? 1 : 0)) * 2\n"
     "        + (powered ? 1 : 0));\n}\n"
     "inline int copperBulbOxidation(Block block) {\n"
     "    return (static_cast<int>(block) - static_cast<int>(Block::CopperBulbState0)) / 4;\n}\n"
     "inline bool copperBulbLit(Block block) {\n"
     "    return isCopperBulb(block)\n"
     "        && (((static_cast<int>(block) - static_cast<int>(Block::CopperBulbState0)) / 2) & 1) != 0;\n}\n"
     "inline bool copperBulbPowered(Block block) {\n"
     "    return isCopperBulb(block)\n"
     "        && ((static_cast<int>(block) - static_cast<int>(Block::CopperBulbState0)) & 1) != 0;\n}\n\n"
     "inline bool isRedstonePlaceableItem(Block block) {\n")


# ================================================================================ Chunk.hpp
def block_enum(text):
    marker = '\n};\n#include "ShapedBlocks.hpp"'
    end = text.find(marker)
    if end < 0:
        fail('Chunk.hpp: the end of the Block enum (before #include "ShapedBlocks.hpp") not found')
    body = close_last_enumerator(text[:end], "Block")
    body += ("\n    // COPPER_BULB: oxidation(4) x lit(2) x powered(2) = 16 ids\n"
             "    CopperBulbState0,\n    CopperBulbStateLast = CopperBulbState0 + 15")
    text = body + text[end:]
    count_pattern = re.compile(
        r"(inline constexpr std::size_t BlockCount =\s*static_cast<std::size_t>\(Block::)\w+(\) \+ 1;)")
    if len(count_pattern.findall(text)) != 1:
        fail("Chunk.hpp: the BlockCount definition was not found exactly once")
    return count_pattern.sub(r"\g<1>CopperBulbStateLast\g<2>   // COPPER_BULB", text, count=1)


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
    names = ", ".join(f"CopperBulbTile{i}" for i in range(16))
    body += (f"\n    // COPPER_BULB: atlas tiles {first}..{first + 15} (oxidation x lit x powered, in id order)\n"
             f"    {names}")
    return body + text[end:]


fn_edit("Chunk.hpp", block_enum)
fn_edit("Chunk.hpp", tile_enum)
edit("Chunk.hpp",
     "inline Block nextCopperOxidationStage(Block block) {\n"
     "    if (!isCopperBlock(block)) return block;\n",
     "inline Block nextCopperOxidationStage(Block block) {\n"
     "    if (redstone::isCopperBulb(block)) {   // COPPER_BULB: the next stage keeps lit / powered\n"
     "        return redstone::copperBulbOxidation(block) >= 3\n"
     "            ? block : static_cast<Block>(static_cast<int>(block) + 4);\n"
     "    }\n"
     "    if (!isCopperBlock(block)) return block;\n")
edit("Chunk.hpp",
     "    if (block == Block::RedstoneLampLit) return 1.0f;   // REDSTONE_CORE\n",
     "    if (block == Block::RedstoneLampLit) return 1.0f;   // REDSTONE_CORE\n"
     "    if (redstone::isCopperBulb(block) && redstone::copperBulbLit(block)) {   // COPPER_BULB: 15 / 12 / 8 / 4\n"
     "        constexpr float stages[4] = {1.0f, 0.8f, 0.55f, 0.3f};\n"
     "        return stages[redstone::copperBulbOxidation(block)];\n"
     "    }\n")

# ================================================================================ Chunk.cpp
edit("Chunk.cpp",
     "    if (block == Block::BrewingStand) return TextureTile::BrewingStand;   // BREWING_STAND\n",
     "    if (block == Block::BrewingStand) return TextureTile::BrewingStand;   // BREWING_STAND\n"
     "    if (redstone::isCopperBulb(block)) {   // COPPER_BULB: one tile per state, same on every face\n"
     "        return static_cast<TextureTile>(static_cast<int>(TextureTile::CopperBulbTile0)\n"
     "            + (static_cast<int>(block) - static_cast<int>(Block::CopperBulbState0)));\n"
     "    }\n")

# ================================================================================ Redstone.cpp
BULB_LOGIC = '''    if (isCopperBulb(current)) {   // COPPER_BULB: every NEW signal switches the light
        constexpr int bulbSides[6][3] = {{-1, 0, 0}, {1, 0, 0}, {0, -1, 0},
                                         {0, 1, 0}, {0, 0, -1}, {0, 0, 1}};
        bool bulbPowered = false;
        bool bulbUnknown = false;
        for (const auto& side : bulbSides) {
            const BlockPosition neighbor{position.x + side[0], position.y + side[1], position.z + side[2]};
            Block neighborBlock = Block::Air;
            if (!readBlock(neighbor, neighborBlock)) { bulbUnknown = true; break; }
            if (powerFromAny(neighbor, neighborBlock, position) > 0) { bulbPowered = true; break; }
        }
        if (bulbUnknown) return;
        const bool wasPowered = copperBulbPowered(current);
        if (bulbPowered != wasPowered) {
            const bool lit = (bulbPowered && !wasPowered) ? !copperBulbLit(current) : copperBulbLit(current);
            writeBlock(position, copperBulbBlock(copperBulbOxidation(current), lit, bulbPowered));
        }
        return;
    }
'''
edit("Redstone.cpp",
     "    if (isRedstoneLamp(current)) {\n"
     "        bool powered = false;\n",
     BULB_LOGIC +
     "    if (isRedstoneLamp(current)) {\n"
     "        bool powered = false;\n")

# ================================================================================ Inventory.cpp
edit("Inventory.cpp",
     "        || redstone::isHopper(type)   // HOPPER_BLOCK\n",
     "        || redstone::isHopper(type)   // HOPPER_BLOCK\n"
     "        || redstone::isCopperBulb(type)   // COPPER_BULB\n")
edit("Inventory.cpp",
     '    case Block::Chest: return "Chest";\n',
     '    case Block::Chest: return "Chest";\n'
     '    case Block::CopperBulbState0: return "Copper Bulb";   // COPPER_BULB\n'
     '    case static_cast<Block>(static_cast<int>(Block::CopperBulbState0) + 4): return "Exposed Copper Bulb";\n'
     '    case static_cast<Block>(static_cast<int>(Block::CopperBulbState0) + 8): return "Weathered Copper Bulb";\n'
     '    case static_cast<Block>(static_cast<int>(Block::CopperBulbState0) + 12): return "Oxidized Copper Bulb";\n')

# ================================================================================ BlockInteraction.cpp
edit("BlockInteraction.cpp",
     "        : isBarrelBlock(actual) ? Block::Barrel   // BARREL\n",
     "        : isBarrelBlock(actual) ? Block::Barrel   // BARREL\n"
     "        : redstone::isCopperBulb(actual)   // COPPER_BULB: it drops unlit, with its oxidation stage\n"
     "            ? redstone::copperBulbBlock(redstone::copperBulbOxidation(actual), false, false)\n")

# ================================================================================ main.cpp
edit("main.cpp",
     "                if (isComposterBlock(container)) {\n"
     "                    const int level = composterLevel(container);\n",
     "                if (redstone::isCopperBulb(container)) {   // COPPER_BULB: 15 while it is lit\n"
     "                    return redstone::copperBulbLit(container) ? 15 : 0;\n"
     "                }\n"
     "                if (isComposterBlock(container)) {\n"
     "                    const int level = composterLevel(container);\n")
edit("main.cpp",
     "        if (inventory.count(CraftItem::Chest) < 2)\n"
     "            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));\n",
     "        if (inventory.count(CraftItem::Chest) < 2)\n"
     "            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));\n"
     "        if (inventory.count(redstone::copperBulbBlock(0, false, false)) < 4)   // COPPER_BULB\n"
     "            inventory.add(redstone::copperBulbBlock(0, false, false),\n"
     "                          4 - inventory.count(redstone::copperBulbBlock(0, false, false)));\n")

# ================================================================================ Crafting.cpp
edit("Crafting.cpp",
     "        for (std::size_t index = 0; index < result.recipes.size(); ++index) {\n"
     "            result.recipes[index].displayName = result.names[index].c_str();\n",
     "        // COPPER_BULB: copper block / (stick, redstone, stick) / stick -> 4 bulbs of the same stage.\n"
     "        // Sticks stand in for blaze rods (like the brewing stand's temporary recipe).\n"
     "        {\n"
     "            static const char* const bulbNames[4] = {\"Copper Bulb\", \"Exposed Copper Bulb\",\n"
     "                                                     \"Weathered Copper Bulb\", \"Oxidized Copper Bulb\"};\n"
     "            for (int stage = 0; stage < 4; ++stage) {\n"
     "                addExtra(bulbNames[stage],\n"
     "                         {blockIngredient(static_cast<Block>(static_cast<int>(Block::CopperBlock) + stage)),\n"
     "                          itemIngredient(CraftItem::RedstoneDust), itemIngredient(CraftItem::Stick)},\n"
     "                         3, 3, {{0, 1, 0, 3, 2, 3, 0, 3, 0}},\n"
     "                         redstone::copperBulbBlock(stage, false, false), 4);\n"
     "            }\n"
     "        }\n"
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
    if "isHopper" not in find_file(root, "BlockStates.hpp").read_text(encoding="utf-8"):
        fail("BlockStates.hpp has no isHopper (the hopper patches carry the anchors)")
    atlas_py = root / "assets" / "textures" / "generate_atlas.py"
    layout = find_file(root, "TextureAtlasLayout.hpp")
    if not atlas_py.is_file():
        fail(f"{atlas_py} not found")
    for stage in range(4):
        for lit in (0, 1):
            for powered in (0, 1):
                name = (PREFIXES[stage] + "copper_bulb" + ("_lit" if lit else "")
                        + ("_powered" if powered else "") + ".png")
                if not (root / "assets" / "textures" / "blocks" / name).is_file():
                    print(f"note: assets/textures/blocks/{name} is missing (the atlas will use a placeholder)")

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
                 "(run apply_trapped_textures.py and apply_tripwire.py first if you have not).")
        table_end = "\n)\n\n# Item sprites are 16x16"
        if atlas.count(table_end) != 1:
            fail("generate_atlas.py: the end of the explicit tile table was not found exactly once")
        lines = [f",\n    # {TAG}"]
        index = 0
        for stage in range(4):
            for lit in (0, 1):
                for powered in (0, 1):
                    name = (PREFIXES[stage] + "copper_bulb" + ("_lit" if lit else "")
                            + ("_powered" if powered else "") + ".png")
                    label = LABELS[stage] + (" lit" if lit else "") + (" powered" if powered else "")
                    lines.append(f'    ({first + index}, "blocks/{name}", "{label}")')
                    index += 1
        atlas = atlas.replace(table_end, ",\n".join(lines).replace(",\n    # ", ",\n    # ", 1)
                              .replace(f",\n    # {TAG},\n", f",\n    # {TAG}\n") + table_end)
        required = math.ceil((first + 16) / COLUMNS)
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
        STATE["note"] = f"tiles {first}..{first + 15};{note or ' the atlas rows were already big enough.'}"

    for path, text in results.items():
        backup = path.with_name(path.name + ".before_copper_bulb")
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
