#!/usr/bin/env python3
"""TRAPPED_CHEST (v1): a chest that powers redstone while someone has it open.

  * 2 new blocks appended after the last block of the enum (saved ids stay valid):
    TrappedChest and TrappedChestOpen. Both are full cubes with the normal chest textures for now
    (trapped.png comes in the next patch). They are normal inventory blocks: no craft item.
  * Open = the screen is open: right-click sets TrappedChestOpen (it emits 15 like a redstone block
    to every neighbour), closing the screen sets TrappedChest again. If the game is closed while it
    is open, the chunk load puts it back (a scheduled revert in Redstone::registerWatcher).
  * It stores items exactly like a chest (ChestManager, 27 slots): the screen, breaking it (the items
    come back to you), hoppers and droppers next to it, and comparators reading it all work.
  * Breaking an open one drops the closed one.
  * The test kit (HOPPER_KIT in main.cpp) tops you up to 2 trapped chests.
  * Not yet: the recipe (chest + tripwire hook), the double chest, the red latch texture.

Run from the project root:  python3 apply_trapped_chest.py [--root DIR]
All-or-nothing. Backups: <file>.before_trapped_chest.
"""
import argparse
import pathlib
import re
import shutil
import sys

TAG = "TRAPPED_CHEST"
EDITS = {}


def fail(message):
    raise SystemExit("apply_trapped_chest.py: " + message + "\nNothing was changed.")


def edit(name, old, new, expected=1):
    def apply(text):
        found = text.count(old)
        if found != expected:
            fail(f"{name}: anchor expected {expected}x, found {found}x:\n{old}")
        return text.replace(old, new)
    EDITS.setdefault(name, []).append(apply)


def fn_edit(name, function):
    EDITS.setdefault(name, []).append(function)


# ================================================================ Chunk.hpp: block ids
def block_enum(text):
    marker = '\n};\n#include "ShapedBlocks.hpp"'
    end = text.find(marker)
    if end < 0:
        fail('Chunk.hpp: the end of the Block enum (before #include "ShapedBlocks.hpp") not found')
    body = text[:end].rstrip()
    last_line = body.splitlines()[-1]
    if "//" in last_line:
        fail("Chunk.hpp: the last enumerator of Block has a comment on its line; put it on its own line")
    if not body.endswith(","):
        body += ","
    body += ("\n    // TRAPPED_CHEST: a chest that powers redstone while it is open; appended so saved ids stay valid.\n"
             "    TrappedChest,\n    TrappedChestOpen")
    text = body + text[end:]
    count_pattern = re.compile(
        r"(inline constexpr std::size_t BlockCount =\s*static_cast<std::size_t>\(Block::)\w+(\) \+ 1;)")
    if len(count_pattern.findall(text)) != 1:
        fail("Chunk.hpp: the BlockCount definition was not found exactly once")
    return count_pattern.sub(r"\g<1>TrappedChestOpen\g<2>   // TRAPPED_CHEST", text, count=1)


fn_edit("Chunk.hpp", block_enum)

# ================================================================ Chunk.cpp: chest textures
edit("Chunk.cpp",
     "    if (block == Block::Chest) {\n"
     "        if (face == static_cast<int>(BlockFace::Top)\n",
     "    if (block == Block::Chest || redstone::isTrappedChest(block)) {   // TRAPPED_CHEST: chest tiles for now\n"
     "        if (face == static_cast<int>(BlockFace::Top)\n")

# ================================================================ BlockStates.hpp
edit("BlockStates.hpp",
     "inline bool isRedstonePlaceableItem(Block block) {\n",
     "// TRAPPED_CHEST: a chest that powers adjacent redstone while it is open\n"
     "inline bool isTrappedChest(Block block) {\n"
     "    return block == Block::TrappedChest || block == Block::TrappedChestOpen;\n}\n"
     "inline bool isChestLike(Block block) {\n"
     "    return block == Block::Chest || isTrappedChest(block);\n}\n\n"
     "inline bool isRedstonePlaceableItem(Block block) {\n")

# ================================================================ Redstone.cpp
edit("Redstone.cpp",
     "int Redstone::signalStrength(Block block) {\n"
     "    if (block == Block::RedstoneBlock) return RedstoneSignalMax;\n",
     "int Redstone::signalStrength(Block block) {\n"
     "    if (block == Block::RedstoneBlock) return RedstoneSignalMax;\n"
     "    if (block == Block::TrappedChestOpen) return RedstoneSignalMax;   // TRAPPED_CHEST\n")
edit("Redstone.cpp",
     "    else if (isComparator(block)) { comparators.insert(position); enqueue(position); }\n}\n",
     "    else if (isComparator(block)) { comparators.insert(position); enqueue(position); }\n"
     "    // TRAPPED_CHEST: nobody has it open after a reload, so it must not keep powering\n"
     "    else if (block == Block::TrappedChestOpen) scheduleBlockUpdate(position, 2, block, Block::TrappedChest);\n}\n")

# ================================================================ Inventory.cpp / Tools.cpp / SoundManager.cpp / BlockInteraction.cpp
edit("Inventory.cpp",
     "        || type == Block::Chest\n",
     "        || type == Block::Chest\n"
     "        || type == Block::TrappedChest || type == Block::TrappedChestOpen   // TRAPPED_CHEST\n")
edit("Inventory.cpp",
     '    case Block::Chest: return "Chest";\n',
     '    case Block::Chest: return "Chest";\n'
     '    case Block::TrappedChest: return "Trapped Chest";   // TRAPPED_CHEST\n'
     '    case Block::TrappedChestOpen: return "Trapped Chest";\n')
edit("Tools.cpp",
     "block == Block::Chest || isBarrelBlock(block)",
     "block == Block::Chest || block == Block::TrappedChest || block == Block::TrappedChestOpen   // TRAPPED_CHEST\n"
     "        || isBarrelBlock(block)")
edit("Tools.cpp",
     "    case Block::Chest:\n",
     "    case Block::Chest:\n    case Block::TrappedChest:   // TRAPPED_CHEST\n    case Block::TrappedChestOpen:\n")
edit("SoundManager.cpp",
     "    case Block::Chest:\n",
     "    case Block::Chest:\n    case Block::TrappedChest:   // TRAPPED_CHEST\n    case Block::TrappedChestOpen:\n")
edit("BlockInteraction.cpp",
     "        : isBarrelBlock(actual) ? Block::Barrel   // BARREL\n",
     "        : isBarrelBlock(actual) ? Block::Barrel   // BARREL\n"
     "        : actual == Block::TrappedChestOpen ? Block::TrappedChest   // TRAPPED_CHEST\n")

# ================================================================ main.cpp
edit("main.cpp",
     "    bool barrelBlockOpened = false;\n",
     "    bool barrelBlockOpened = false;\n"
     "    bool trappedChestScreen = false;   // TRAPPED_CHEST: the chest screen shows a trapped chest\n")
edit("main.cpp",
     "            barrelBlockOpened = false;\n"
     "        }\n"
     "        if (!carried.empty() && !insertStack(inventory, carried)\n",
     "            barrelBlockOpened = false;\n"
     "        }\n"
     "        if (trappedChestScreen) {   // TRAPPED_CHEST: it stops powering\n"
     "            Block openBlock = Block::Air;\n"
     "            if (world.tryGetBlockAtWorld(chestX, chestY, chestZ, openBlock)\n"
     "                && openBlock == Block::TrappedChestOpen) {\n"
     "                world.setBlockAtWorld(chestX, chestY, chestZ, Block::TrappedChest);\n"
     "            }\n"
     "            trappedChestScreen = false;\n"
     "        }\n"
     "        if (!carried.empty() && !insertStack(inventory, carried)\n")
edit("main.cpp",
     "            } else if (target.blockType == Block::Chest\n"
     "                       || isBarrelBlock(target.blockType)) {\n",
     "            } else if (redstone::isChestLike(target.blockType)   // TRAPPED_CHEST\n"
     "                       || isBarrelBlock(target.blockType)) {\n")
edit("main.cpp",
     "                    barrelBlockOpened = isBarrel;\n"
     "                    chests.open(chestX, chestY, chestZ);\n",
     "                    barrelBlockOpened = isBarrel;\n"
     "                    chests.open(chestX, chestY, chestZ);\n"
     "                    trappedChestScreen = redstone::isTrappedChest(target.blockType);   // TRAPPED_CHEST\n"
     "                    if (target.blockType == Block::TrappedChest) {\n"
     "                        world.setBlockAtWorld(chestX, chestY, chestZ, Block::TrappedChestOpen);\n"
     "                    }\n")
edit("main.cpp",
     "                if (container == Block::Chest || isBarrelBlock(container)) capacity = ChestSlotCount;\n",
     "                if (redstone::isChestLike(container) || isBarrelBlock(container)) capacity = ChestSlotCount;   // TRAPPED_CHEST\n")
edit("main.cpp",
     "                        } else if (targetBlock == Block::Chest || isBarrelBlock(targetBlock)) {\n",
     "                        } else if (redstone::isChestLike(targetBlock) || isBarrelBlock(targetBlock)) {   // TRAPPED_CHEST\n")
edit("main.cpp",
     "                        || above == Block::Chest || isBarrelBlock(above)) {\n",
     "                        || redstone::isChestLike(above) || isBarrelBlock(above)) {   // TRAPPED_CHEST\n")
edit("main.cpp",
     "                        if (frontBlock == Block::Chest || isBarrelBlock(frontBlock)) slotLimit = ChestSlotCount;\n",
     "                        if (redstone::isChestLike(frontBlock) || isBarrelBlock(frontBlock)) slotLimit = ChestSlotCount;   // TRAPPED_CHEST\n")
edit("main.cpp",
     "                    || redstone::isDispenser(target.blockType);   // REDSTONE_DISPENSER_UI: contents go to the player\n",
     "                    || redstone::isDispenser(target.blockType)   // REDSTONE_DISPENSER_UI: contents go to the player\n"
     "                    || redstone::isTrappedChest(target.blockType);   // TRAPPED_CHEST: its items come back too\n")
edit("main.cpp",
     "        if (inventory.count(CraftItem::Chest) < 2)\n"
     "            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));\n",
     "        if (inventory.count(CraftItem::Chest) < 2)\n"
     "            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));\n"
     "        if (inventory.count(Block::TrappedChest) < 2)   // TRAPPED_CHEST\n"
     "            inventory.add(Block::TrappedChest, 2 - inventory.count(Block::TrappedChest));\n")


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
        fail("BlockStates.hpp has no isHopper (the hopper patches are expected, they carry the anchors)")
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
    for path, text in results.items():
        backup = path.with_name(path.name + ".before_trapped_chest")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    print("Done. Rebuild: right-click a trapped chest, a lamp / dust next to it lights while it is open.")


if __name__ == "__main__":
    sys.exit(main())
