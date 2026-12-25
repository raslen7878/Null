#!/usr/bin/env python3
"""TRIPWIRE: the tripwire hook and the string (tripwire).

  * Tripwire hook: an inventory block (kit only for now: no recipe). Right-click the SIDE of a
    solid block; it points away from the wall and looks along the string. 4 directions x attached x
    powered = 16 block ids.
  * String: right-click the ground / a block with a STRING item (it is used up). It lies along its
    neighbours (a hook or another string), else away from the block you clicked. 2 axes x powered.
  * Logic (redstone core): two hooks that face each other with only strings between them (up to 40
    blocks) are "attached". While anything touches a string (you, a mob, an item, an arrow) both
    hooks are powered and give 15 to everything around them except the wall they sit on.
    Hooks re-check themselves every half second (so a broken string is noticed).
  * Breaking a string gives the string item back; breaking a hook gives the hook.
  * The kit (HOPPER_KIT) tops you up to 2 hooks and 8 strings.
  * Not yet: recipes (hook, trapped chest = chest + hook), shears to disarm, the hook's arm tilting.

Textures (copy first):  cp tripwire.png tripwire_hook.png assets/textures/blocks/
Run from the project root:  python3 apply_tripwire.py [--root DIR]
Then:  cd assets/textures && python3 generate_atlas.py   and rebuild.
All-or-nothing. Backups: <file>.before_tripwire.
"""
import argparse
import math
import pathlib
import re
import shutil
import sys

TAG = "TRIPWIRE"
COLUMNS = 6
EDITS = {}
STATE = {}


def fail(message):
    raise SystemExit("apply_tripwire.py: " + message + "\nNothing was changed.")


def edit(name, old, new, expected=1):
    def apply(text):
        found = text.count(old)
        if found != expected:
            fail(f"{name}: anchor expected {expected}x, found {found}x:\n{old}")
        return text.replace(old, new)
    EDITS.setdefault(name, []).append(apply)


def fn_edit(name, function):
    EDITS.setdefault(name, []).append(function)


# ============================================================================ BlockStates.hpp
edit("BlockStates.hpp",
     "inline bool isRedstonePlaceableItem(Block block) {\n",
     "// TRIPWIRE. Hook ids: TripwireHookState0 + (facing * 2 + attached) * 2 + powered, where facing is\n"
     "// the way the hook looks along the string: 0 north (-z), 1 east (+x), 2 south (+z), 3 west (-x);\n"
     "// the wall it sits on is behind it. String ids: TripwireState0 + axis * 2 + powered, axis 0 = along\n"
     "// x (east-west), 1 = along z (north-south).\n"
     "inline bool isTripwireHook(Block block) {\n"
     "    return block >= Block::TripwireHookState0 && block <= Block::TripwireHookStateLast;\n}\n"
     "inline constexpr Block tripwireHookBlock(int facing, bool attached, bool powered) {\n"
     "    return static_cast<Block>(static_cast<int>(Block::TripwireHookState0)\n"
     "        + ((facing & 3) * 2 + (attached ? 1 : 0)) * 2 + (powered ? 1 : 0));\n}\n"
     "inline int tripwireHookFacing(Block block) {\n"
     "    return (static_cast<int>(block) - static_cast<int>(Block::TripwireHookState0)) / 4;\n}\n"
     "inline bool tripwireHookAttached(Block block) {\n"
     "    return isTripwireHook(block)\n"
     "        && (((static_cast<int>(block) - static_cast<int>(Block::TripwireHookState0)) / 2) & 1) != 0;\n}\n"
     "inline bool tripwireHookPowered(Block block) {\n"
     "    return isTripwireHook(block)\n"
     "        && ((static_cast<int>(block) - static_cast<int>(Block::TripwireHookState0)) & 1) != 0;\n}\n"
     "inline void tripwireDirection(int facing, int& dx, int& dz) {\n"
     "    dx = (facing & 3) == 1 ? 1 : (facing & 3) == 3 ? -1 : 0;\n"
     "    dz = (facing & 3) == 2 ? 1 : (facing & 3) == 0 ? -1 : 0;\n}\n"
     "inline int tripwireHookAxis(int facing) {   // the string runs along x for east / west hooks\n"
     "    return (facing & 1) != 0 ? 0 : 1;\n}\n"
     "inline bool isTripwire(Block block) {\n"
     "    return block >= Block::TripwireState0 && block <= Block::TripwireStateLast;\n}\n"
     "inline constexpr Block tripwireBlock(int axis, bool powered) {\n"
     "    return static_cast<Block>(static_cast<int>(Block::TripwireState0)\n"
     "        + (axis != 0 ? 1 : 0) * 2 + (powered ? 1 : 0));\n}\n"
     "inline int tripwireAxis(Block block) {\n"
     "    return (static_cast<int>(block) - static_cast<int>(Block::TripwireState0)) / 2;\n}\n"
     "inline bool tripwirePowered(Block block) {\n"
     "    return isTripwire(block)\n"
     "        && ((static_cast<int>(block) - static_cast<int>(Block::TripwireState0)) & 1) != 0;\n}\n\n"
     "inline bool isRedstonePlaceableItem(Block block) {\n")


# ================================================================================ Chunk.hpp
def close_last_enumerator(body, what):
    """Make sure the last enumerator of `body` ends with a comma (its line may carry a // comment)."""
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


def block_enum(text):
    marker = '\n};\n#include "ShapedBlocks.hpp"'
    end = text.find(marker)
    if end < 0:
        fail('Chunk.hpp: the end of the Block enum (before #include "ShapedBlocks.hpp") not found')
    body = close_last_enumerator(text[:end], "Block")
    body += ("\n    // TRIPWIRE: hook (facing x attached x powered = 16) and string (axis x powered = 4)\n"
             "    TripwireHookState0,\n    TripwireHookStateLast = TripwireHookState0 + 15,\n"
             "    TripwireState0,\n    TripwireStateLast = TripwireState0 + 3")
    text = body + text[end:]
    count_pattern = re.compile(
        r"(inline constexpr std::size_t BlockCount =\s*static_cast<std::size_t>\(Block::)\w+(\) \+ 1;)")
    if len(count_pattern.findall(text)) != 1:
        fail("Chunk.hpp: the BlockCount definition was not found exactly once")
    return count_pattern.sub(r"\g<1>TripwireStateLast\g<2>   // TRIPWIRE", text, count=1)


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
    body = close_last_enumerator(text[:end], "TextureTile")
    first = STATE["first_tile"]
    body += (f"\n    // TRIPWIRE: atlas tiles {first}..{first + 1} (blocks/tripwire_hook.png, blocks/tripwire.png)\n"
             "    TripwireHookTexture, TripwireTexture")
    return body + text[end:]


fn_edit("Chunk.hpp", block_enum)
fn_edit("Chunk.hpp", tile_enum)
edit("Chunk.hpp",
     "        || redstone::isDaylightSensor(block)   // REDSTONE_NOTE_DAYLIGHT\n"
     "        || isLushPlantBlock(block)\n",
     "        || redstone::isDaylightSensor(block)   // REDSTONE_NOTE_DAYLIGHT\n"
     "        || redstone::isTripwireHook(block) || redstone::isTripwire(block)   // TRIPWIRE: no collision\n"
     "        || isLushPlantBlock(block)\n")
edit("Chunk.hpp",
     "                        if (redstone::isDaylightSensor(block)) {   // REDSTONE_NOTE_DAYLIGHT\n"
     "                            addDaylightSensor(vertices, worldX, y, worldZ, block);\n"
     "                            continue;\n"
     "                        }\n",
     "                        if (redstone::isDaylightSensor(block)) {   // REDSTONE_NOTE_DAYLIGHT\n"
     "                            addDaylightSensor(vertices, worldX, y, worldZ, block);\n"
     "                            continue;\n"
     "                        }\n"
     "                        if (redstone::isTripwireHook(block)) {   // TRIPWIRE\n"
     "                            addTripwireHook(vertices, worldX, y, worldZ, block);\n"
     "                            continue;\n"
     "                        }\n"
     "                        if (redstone::isTripwire(block)) {\n"
     "                            addTripwire(vertices, worldX, y, worldZ, block);\n"
     "                            continue;\n"
     "                        }\n")
edit("Chunk.hpp",
     "    static void addRedstonePressurePlate(std::vector<float>& vertices, int worldX, int y,\n"
     "                                         int worldZ, Block state);\n",
     "    static void addRedstonePressurePlate(std::vector<float>& vertices, int worldX, int y,\n"
     "                                         int worldZ, Block state);\n"
     "    // TRIPWIRE\n"
     "    static void addTripwireHook(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
     "                                Block state);\n"
     "    static void addTripwire(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
     "                            Block state);\n")

# ================================================================================ Chunk.cpp
edit("Chunk.cpp",
     "    if (block == Block::BrewingStand) return TextureTile::BrewingStand;   // BREWING_STAND\n",
     "    if (block == Block::BrewingStand) return TextureTile::BrewingStand;   // BREWING_STAND\n"
     "    if (redstone::isTripwireHook(block)) return TextureTile::TripwireHookTexture;   // TRIPWIRE\n"
     "    if (redstone::isTripwire(block)) return TextureTile::TripwireTexture;\n")
edit("Chunk.cpp",
     "                  0.9375f, height, 0.9375f, textureForBlock(state, 0), 1.0f);\n}\n",
     "                  0.9375f, height, 0.9375f, textureForBlock(state, 0), 1.0f);\n}\n\n"
     "// TRIPWIRE: a flat plate on the wall behind the hook (its texture is a cut-out of the hook).\n"
     "void Chunk::addTripwireHook(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
     "                            Block state) {\n"
     "    constexpr float thickness = 0.0625f;\n"
     "    float x0 = 0.0f, x1 = 1.0f, z0 = 0.0f, z1 = 1.0f;\n"
     "    switch (redstone::tripwireHookFacing(state)) {\n"
     "    case 0: z0 = 1.0f - thickness; break;   // looks north: the wall is behind it, to the south\n"
     "    case 1: x1 = thickness; break;          // looks east: the wall is to the west\n"
     "    case 2: z1 = thickness; break;          // looks south: the wall is to the north\n"
     "    default: x0 = 1.0f - thickness; break;  // looks west: the wall is to the east\n"
     "    }\n"
     "    addTextureBox(vertices, worldX, y, worldZ, x0, 0.0f, z0, x1, 1.0f, z1,\n"
     "                  textureForBlock(state, 0), 1.0f);\n"
     "}\n\n"
     "// TRIPWIRE: a thin ribbon along the string; a touched string sags a little.\n"
     "void Chunk::addTripwire(std::vector<float>& vertices, int worldX, int y, int worldZ, Block state) {\n"
     "    const bool alongX = redstone::tripwireAxis(state) == 0;\n"
     "    const float low = redstone::tripwirePowered(state) ? 0.03125f : 0.09375f;\n"
     "    const float x0 = alongX ? 0.0f : 0.4375f;\n"
     "    const float x1 = alongX ? 1.0f : 0.5625f;\n"
     "    const float z0 = alongX ? 0.4375f : 0.0f;\n"
     "    const float z1 = alongX ? 0.5625f : 1.0f;\n"
     "    addTextureBox(vertices, worldX, y, worldZ, x0, low, z0, x1, low + 0.015625f, z1,\n"
     "                  textureForBlock(state, 0), 1.0f);\n"
     "}\n")

# ================================================================================ Redstone.hpp / .cpp
edit("Redstone.hpp",
     "    std::unordered_set<BlockPosition, PositionHash> comparators;\n",
     "    std::unordered_set<BlockPosition, PositionHash> comparators;\n"
     "    std::unordered_set<BlockPosition, PositionHash> tripwireHooks;   // TRIPWIRE: re-checked twice a second\n")
edit("Redstone.cpp",
     "    if (isRedstonePressurePlate(block)) return pressurePlateStrength(block);\n",
     "    if (isRedstonePressurePlate(block)) return pressurePlateStrength(block);\n"
     "    if (isTripwireHook(block) && tripwireHookPowered(block)) return RedstoneSignalMax;   // TRIPWIRE\n")
edit("Redstone.cpp",
     "    if (isRedstoneTorch(block)) {\n"
     "        int sx = 0, sy = 0, sz = 0;\n"
     "        const TorchMount mount = redstoneTorchMount(block);\n",
     "    if (isTripwireHook(block)) {   // TRIPWIRE: everything except the wall it sits on\n"
     "        if (!tripwireHookPowered(block)) return 0;\n"
     "        int dx = 0, dz = 0;\n"
     "        tripwireDirection(tripwireHookFacing(block), dx, dz);\n"
     "        return target == BlockPosition{source.x - dx, source.y, source.z - dz} ? 0 : RedstoneSignalMax;\n"
     "    }\n"
     "    if (isRedstoneTorch(block)) {\n"
     "        int sx = 0, sy = 0, sz = 0;\n"
     "        const TorchMount mount = redstoneTorchMount(block);\n")
edit("Redstone.cpp",
     "    else if (isObserver(block)) enqueue(position);\n",
     "    else if (isObserver(block)) enqueue(position);\n"
     "    else if (isTripwireHook(block)) { tripwireHooks.insert(position); enqueue(position); }   // TRIPWIRE\n")
edit("Redstone.cpp",
     "    if (!isComparator(current)) comparators.erase(position);\n"
     "    else comparators.insert(position);\n",
     "    if (!isComparator(current)) comparators.erase(position);\n"
     "    else comparators.insert(position);\n"
     "    if (!isTripwireHook(current)) tripwireHooks.erase(position);   // TRIPWIRE\n"
     "    else tripwireHooks.insert(position);\n")
edit("Redstone.cpp",
     "    // REDSTONE_NOTE_DAYLIGHT: daylight sensors look at the sky again every 2 seconds (a roof may have changed)\n",
     "    // TRIPWIRE: hooks look along their string again (a string may have been broken)\n"
     "    if (!tripwireHooks.empty() && ticks % 10 == 0) {\n"
     "        for (const BlockPosition& hook : tripwireHooks) {\n"
     "            const ChunkPosition chunk = chunkOf(hook);\n"
     "            if (!chunkLoaded || chunkLoaded(chunk.x, chunk.z)) enqueue(hook);\n"
     "        }\n"
     "    }\n"
     "    // REDSTONE_NOTE_DAYLIGHT: daylight sensors look at the sky again every 2 seconds (a roof may have changed)\n")
TRIPWIRE_LOGIC = '''    // TRIPWIRE: a hook sits on the side of a block and looks along the string. Two hooks that face
    // each other with only strings between them (up to 40 blocks) are attached; while something
    // touches one of those strings both hooks are powered.
    if (isTripwireHook(current)) {
        const int facing = tripwireHookFacing(current);
        int dx = 0, dz = 0;
        tripwireDirection(facing, dx, dz);
        Block wall = Block::Air;
        if (!readBlock({position.x - dx, position.y, position.z - dz}, wall)) return;
        if (!supportsRedstone(wall)) { writeBlock(position, Block::Air); return; }
        bool connected = false;
        bool touched = false;
        BlockPosition partner{};
        for (int step = 1; step <= 40; ++step) {
            const BlockPosition probe{position.x + dx * step, position.y, position.z + dz * step};
            Block between = Block::Air;
            if (!readBlock(probe, between)) return;
            if (isTripwire(between) && tripwireAxis(between) == tripwireHookAxis(facing)) {
                if (tripwirePowered(between)) touched = true;
                continue;
            }
            if (isTripwireHook(between) && tripwireHookFacing(between) == (facing + 2) % 4) {
                connected = true;
                partner = probe;
            }
            break;
        }
        const Block target = tripwireHookBlock(facing, connected, connected && touched);
        if (target != current) {
            writeBlock(position, target);
            if (connected) enqueue(partner);
        }
        return;
    }
    if (isTripwire(current)) {
        const int axis = tripwireAxis(current);
        const int count = entityCount ? std::max(0, entityCount(position, current)) : 0;
        const Block target = tripwireBlock(axis, count > 0);
        if (target != current) writeBlock(position, target);
        // wake the hooks at both ends of this string (they decide whether they are attached / powered)
        const int dx = axis == 0 ? 1 : 0;
        const int dz = axis == 0 ? 0 : 1;
        for (int side = -1; side <= 1; side += 2) {
            for (int step = 1; step <= 41; ++step) {
                const BlockPosition probe{position.x + dx * step * side, position.y,
                                          position.z + dz * step * side};
                Block between = Block::Air;
                if (!readBlock(probe, between)) break;
                if (isTripwire(between) && tripwireAxis(between) == axis) continue;
                if (isTripwireHook(between)) enqueue(probe);
                break;
            }
        }
        return;
    }

'''
edit("Redstone.cpp",
     "    if (isRedstonePressurePlate(current)) {\n"
     "        Block support = Block::Air;\n"
     "        if (!readBlock({position.x, position.y - 1, position.z}, support)) return;\n",
     TRIPWIRE_LOGIC +
     "    if (isRedstonePressurePlate(current)) {\n"
     "        Block support = Block::Air;\n"
     "        if (!readBlock({position.x, position.y - 1, position.z}, support)) return;\n")

# ================================================================================ Inventory.cpp
edit("Inventory.cpp",
     "        || redstone::isHopper(type)   // HOPPER_BLOCK\n",
     "        || redstone::isHopper(type)   // HOPPER_BLOCK\n"
     "        || redstone::isTripwireHook(type)   // TRIPWIRE\n")
edit("Inventory.cpp",
     '    case Block::Chest: return "Chest";\n',
     '    case Block::Chest: return "Chest";\n'
     '    case Block::TripwireHookState0: return "Tripwire Hook";   // TRIPWIRE\n')

# ================================================================================ BlockInteraction.cpp
edit("BlockInteraction.cpp",
     "        } else if (stack.craftItem == CraftItem::BrewingStand) {   // BREWING_STAND\n"
     "            placementBlock = Block::BrewingStand;\n",
     "        } else if (stack.craftItem == CraftItem::String) {   // TRIPWIRE: the string lies on the ground\n"
     "            placementBlock = redstone::tripwireBlock(1, false);\n"
     "        } else if (stack.craftItem == CraftItem::BrewingStand) {   // BREWING_STAND\n"
     "            placementBlock = Block::BrewingStand;\n")
TRIPWIRE_PLACE = '''    if (redstone::isTripwireHook(placementBlock)) {   // TRIPWIRE: on the side of a block, looking away from it
        int hookFacing = -1;
        switch (hit.face) {
        case BlockFace::Back: hookFacing = 0; break;    // clicked the north side: looks north
        case BlockFace::Right: hookFacing = 1; break;   // east side
        case BlockFace::Front: hookFacing = 2; break;   // south side
        case BlockFace::Left: hookFacing = 3; break;    // west side
        default: return false;                          // never on the top or the bottom
        }
        int dx = 0, dz = 0;
        redstone::tripwireDirection(hookFacing, dx, dz);
        Block wall = Block::Air;
        if (!world.tryGetBlockAtWorld(placeAt.x - dx, placeAt.y, placeAt.z - dz, wall)
            || !redstone::Redstone::supportsRedstone(wall)) return false;
        placementBlock = redstone::tripwireHookBlock(hookFacing, false, false);
    }
    if (redstone::isTripwire(placementBlock)) {   // TRIPWIRE: along a hook / string next to it, else away from the click
        const auto lineBlock = [&](int dx, int dz) {
            Block neighbor = Block::Air;
            return world.tryGetBlockAtWorld(placeAt.x + dx, placeAt.y, placeAt.z + dz, neighbor)
                && (redstone::isTripwire(neighbor) || redstone::isTripwireHook(neighbor));
        };
        const bool alongX = lineBlock(1, 0) || lineBlock(-1, 0);
        const bool alongZ = lineBlock(0, 1) || lineBlock(0, -1);
        int axis = (hit.face == BlockFace::Left || hit.face == BlockFace::Right) ? 0 : 1;
        if (alongX && !alongZ) axis = 0;
        else if (alongZ && !alongX) axis = 1;
        placementBlock = redstone::tripwireBlock(axis, false);
    }
'''
edit("BlockInteraction.cpp",
     "    if (redstone::isRedstoneLever(placementBlock)) {\n"
     "        placementBlock = redstone::leverBlock(\n"
     "            redstone::Redstone::leverMountForSupportFace(static_cast<int>(hit.face)), false);\n"
     "    }\n",
     TRIPWIRE_PLACE +
     "    if (redstone::isRedstoneLever(placementBlock)) {\n"
     "        placementBlock = redstone::leverBlock(\n"
     "            redstone::Redstone::leverMountForSupportFace(static_cast<int>(hit.face)), false);\n"
     "    }\n")
edit("BlockInteraction.cpp",
     "        : isBarrelBlock(actual) ? Block::Barrel   // BARREL\n",
     "        : isBarrelBlock(actual) ? Block::Barrel   // BARREL\n"
     "        : redstone::isTripwireHook(actual) ? redstone::tripwireHookBlock(0, false, false)   // TRIPWIRE\n")
edit("BlockInteraction.cpp",
     "    const bool brewingStandDrop = actual == Block::BrewingStand\n"
     "        || redstone::isHopper(actual);",
     "    const bool brewingStandDrop = actual == Block::BrewingStand\n"
     "        || redstone::isTripwire(actual)   // TRIPWIRE: the string drops as a string item\n"
     "        || redstone::isHopper(actual);")
edit("BlockInteraction.cpp",
     "                redstone::isHopper(actual) ? CraftItem::Hopper : CraftItem::BrewingStand,\n",
     "                redstone::isTripwire(actual) ? CraftItem::String   // TRIPWIRE\n"
     "                    : redstone::isHopper(actual) ? CraftItem::Hopper : CraftItem::BrewingStand,\n")

# ================================================================================ main.cpp
edit("main.cpp",
     "                const auto variant = redstone::pressurePlateVariant(plateBlock);\n"
     "                const bool detectItems = redstone::pressurePlateDetectsItems(variant);\n",
     "                const bool tripwire = redstone::isTripwire(plateBlock);   // TRIPWIRE: anything that touches it\n"
     "                const auto variant = tripwire ? redstone::PressurePlateVariant::Oak\n"
     "                                              : redstone::pressurePlateVariant(plateBlock);\n"
     "                const bool detectItems = tripwire || redstone::pressurePlateDetectsItems(variant);\n")
edit("main.cpp",
     "        if (inventory.count(CraftItem::Chest) < 2)\n"
     "            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));\n",
     "        if (inventory.count(CraftItem::Chest) < 2)\n"
     "            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));\n"
     "        if (inventory.count(redstone::tripwireHookBlock(0, false, false)) < 2)   // TRIPWIRE\n"
     "            inventory.add(redstone::tripwireHookBlock(0, false, false),\n"
     "                          2 - inventory.count(redstone::tripwireHookBlock(0, false, false)));\n"
     "        if (inventory.count(CraftItem::String) < 8)\n"
     "            inventory.add(CraftItem::String, 8 - inventory.count(CraftItem::String));\n")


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
        # --- generate_atlas.py: 2 explicit tiles (+ rows), checked against the enum count
        atlas = atlas_py.read_text(encoding="utf-8")
        ids = [int(m) for m in re.findall(r"(?m)^\s*\((\d+),\s*\"", atlas)]
        if not ids or max(ids) + 1 != first:
            fail(f"tile ids disagree: the TextureTile enum has {first} tiles, but the explicit table in "
                 f"generate_atlas.py ends at {max(ids) if ids else None}. Send me generate_atlas.py "
                 "(run apply_trapped_textures.py first if you have not).")
        table_end = "\n)\n\n# Item sprites are 16x16"
        if atlas.count(table_end) != 1:
            fail("generate_atlas.py: the end of the explicit tile table was not found exactly once")
        atlas = atlas.replace(
            table_end,
            f',\n    # {TAG}\n'
            f'    ({first}, "blocks/tripwire_hook.png", "Tripwire hook"),\n'
            f'    ({first + 1}, "blocks/tripwire.png", "Tripwire")' + table_end)
        required = math.ceil((first + 2) / COLUMNS)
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
        STATE["note"] = f"tiles {first}..{first + 1};{note or ' the atlas rows were already big enough.'}"

    for path, text in results.items():
        backup = path.with_name(path.name + ".before_tripwire")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    if STATE.get("note"):
        print(STATE["note"])
    print("Next: cp tripwire.png tripwire_hook.png assets/textures/blocks/ ; "
          "cd assets/textures && python3 generate_atlas.py ; rebuild")
    return 0


if __name__ == "__main__":
    sys.exit(main())
