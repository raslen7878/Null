#!/usr/bin/env python3
"""BEE_NEST_HONEY: bee nests get a honey level (0..5), like vanilla.

  * 5 new block ids BeeNestHoney1..5 appended after the last block (level 0 is the old BeeNest, so every
    saved nest stays valid). The front face shows the honey texture (BeeNestFrontHoney) at level 5.
  * Nests fill up over time: every 5 seconds each nest within 24 blocks of you may gain a level
    (on average one level every ~100 s). Far away nests wait until you come back.
  * A glass bottle on a nest takes the honey ONLY at level 5: you get a honey bottle and the nest drops to 0.
    (This replaces the 3 minute rest of apply_honey_bottle.py.)
  * A comparator behind a nest reads its level (0..5).
  * Breaking a nest drops a plain bee nest, whatever its level.
  * Bees spawn near nests of any level.
Not here: angry bees (that needs Bee.hpp / Bee.cpp).

Run from the project root, AFTER apply_honey_bottle.py:   python3 apply_bee_nest_honey.py [--root DIR]
All-or-nothing. Backups: <file>.before_bee_nest_honey.
"""
import argparse
import pathlib
import re
import shutil
import sys

TAG = "BEE_NEST_HONEY"
EDITS = {}


def fail(message):
    raise SystemExit("apply_bee_nest_honey.py: " + message + "\nNothing was changed.")


def edit(name, old, new, expected=1):
    def apply(text):
        found = text.count(old)
        if found != expected:
            fail(f"{name}: anchor expected {expected}x, found {found}x:\n{old}")
        return text.replace(old, new)
    EDITS.setdefault(name, []).append(apply)


def fn_edit(name, function):
    EDITS.setdefault(name, []).append(function)


def close_last_enumerator(body):
    body = body.rstrip()
    lines = body.splitlines()
    last = lines[-1]
    if "//" in last:
        code, comment = last.split("//", 1)
        if not code.strip():
            fail("Chunk.hpp: the last line of the Block enum is only a comment")
        if not code.rstrip().endswith(","):
            lines[-1] = code.rstrip() + ",   //" + comment
        return "\n".join(lines)
    return body if body.endswith(",") else body + ","


# ============================================================================ BlockStates.hpp
edit("BlockStates.hpp",
     "inline bool isRedstonePlaceableItem(Block block) {\n",
     "// BEE_NEST_HONEY: level 0 is the old BeeNest, levels 1..5 are BeeNestHoney1..5.\n"
     "inline bool isBeeNest(Block block) {\n"
     "    return block == Block::BeeNest\n"
     "        || (block >= Block::BeeNestHoney1 && block <= Block::BeeNestHoney5);\n}\n"
     "inline int beeNestHoneyLevel(Block block) {\n"
     "    if (block == Block::BeeNest || !isBeeNest(block)) return 0;\n"
     "    return static_cast<int>(block) - static_cast<int>(Block::BeeNestHoney1) + 1;\n}\n"
     "inline Block beeNestBlock(int level) {\n"
     "    if (level <= 0) return Block::BeeNest;\n"
     "    return static_cast<Block>(static_cast<int>(Block::BeeNestHoney1)\n"
     "        + (level > 5 ? 5 : level) - 1);\n}\n\n"
     "inline bool isRedstonePlaceableItem(Block block) {\n")


# ================================================================================ Chunk.hpp
def block_enum(text):
    marker = '\n};\n#include "ShapedBlocks.hpp"'
    end = text.find(marker)
    if end < 0:
        fail('Chunk.hpp: the end of the Block enum (before #include "ShapedBlocks.hpp") not found')
    body = close_last_enumerator(text[:end])
    body += ("\n    // BEE_NEST_HONEY: nest honey levels 1..5 (level 0 is BeeNest)\n"
             "    BeeNestHoney1, BeeNestHoney2, BeeNestHoney3, BeeNestHoney4, BeeNestHoney5")
    text = body + text[end:]
    count_pattern = re.compile(
        r"(inline constexpr std::size_t BlockCount =\s*static_cast<std::size_t>\(Block::)\w+(\) \+ 1;)")
    if len(count_pattern.findall(text)) != 1:
        fail("Chunk.hpp: the BlockCount definition was not found exactly once")
    return count_pattern.sub(r"\g<1>BeeNestHoney5\g<2>   // BEE_NEST_HONEY", text, count=1)


fn_edit("Chunk.hpp", block_enum)

# ================================================================================ Chunk.cpp
edit("Chunk.cpp",
     "    if (block == Block::BeeNest) {\n"
     "        if (face == static_cast<int>(BlockFace::Top)) return TextureTile::BeeNestTop;\n"
     "        if (face == static_cast<int>(BlockFace::Bottom)) return TextureTile::BeeNestBottom;\n"
     "        return face == static_cast<int>(BlockFace::Front)\n"
     "            ? TextureTile::BeeNestFront : TextureTile::BeeNestSide;\n"
     "    }\n",
     "    if (redstone::isBeeNest(block)) {   // BEE_NEST_HONEY: the honey face shows at level 5\n"
     "        if (face == static_cast<int>(BlockFace::Top)) return TextureTile::BeeNestTop;\n"
     "        if (face == static_cast<int>(BlockFace::Bottom)) return TextureTile::BeeNestBottom;\n"
     "        if (face != static_cast<int>(BlockFace::Front)) return TextureTile::BeeNestSide;\n"
     "        return redstone::beeNestHoneyLevel(block) >= 5 ? TextureTile::BeeNestFrontHoney\n"
     "                                                       : TextureTile::BeeNestFront;\n"
     "    }\n")

# ================================================================================ BlockInteraction.cpp
edit("BlockInteraction.cpp",
     "        : isBarrelBlock(actual) ? Block::Barrel   // BARREL\n",
     "        : isBarrelBlock(actual) ? Block::Barrel   // BARREL\n"
     "        : redstone::isBeeNest(actual) ? Block::BeeNest   // BEE_NEST_HONEY: any level drops a plain nest\n")


def honey_collection(text):
    start = text.find("    if (solidHit != nullptr && solidHit->blockType == Block::BeeNest) {\n"
                      "        static std::map<")
    marker = "        lastHoney[key] = now;\n        inventory = candidate;\n        return true;\n    }\n"
    end = text.find(marker, start)
    if start < 0 or end < 0:
        fail("BlockInteraction.cpp: the bee nest part of apply_honey_bottle.py was not found "
             "(run apply_honey_bottle.py first)")
    end += len(marker)
    new = ('    if (solidHit != nullptr && redstone::isBeeNest(solidHit->blockType)) {   // BEE_NEST_HONEY\n'
           '        // only a full nest (honey level 5) gives its honey; the nest goes back to level 0\n'
           '        if (redstone::beeNestHoneyLevel(solidHit->blockType) < 5) return false;\n'
           '        Inventory candidate = inventory;\n'
           '        if (held.count == 1) {\n'
           '            if (!candidate.setSlot(slot, {Block::Air, 1, ToolType::None, 0, CraftItem::HoneyBottle})) {\n'
           '                return false;\n'
           '            }\n'
           '        } else if (!candidate.remove(slot, 1) || candidate.add(CraftItem::HoneyBottle, 1) != 0) {\n'
           '            return false;\n'
           '        }\n'
           '        if (!world.setBlockAtWorld(solidHit->block.x, solidHit->block.y, solidHit->block.z,\n'
           '                                   redstone::beeNestBlock(0))) {\n'
           '            return false;\n'
           '        }\n'
           '        inventory = candidate;\n'
           '        return true;\n'
           '    }\n')
    return text[:start] + new + text[end:]


fn_edit("BlockInteraction.cpp", honey_collection)

# ================================================================================ main.cpp
edit("main.cpp",
     "                                    && block == Block::BeeNest) {\n",
     "                                    && redstone::isBeeNest(block)) {   // BEE_NEST_HONEY\n")
edit("main.cpp",
     "                if (isComposterBlock(container)) {\n"
     "                    const int level = composterLevel(container);\n",
     "                if (redstone::isBeeNest(container)) {   // BEE_NEST_HONEY: the honey level, 0..5\n"
     "                    return redstone::beeNestHoneyLevel(container);\n"
     "                }\n"
     "                if (isComposterBlock(container)) {\n"
     "                    const int level = composterLevel(container);\n")
edit("main.cpp",
     "        world.updateCopperOxidation(deltaTime);\n",
     "        world.updateCopperOxidation(deltaTime);\n"
     "        {   // BEE_NEST_HONEY: nests near you fill up over time (about one level per 100 s)\n"
     "            static float honeyClock = 0.0f;\n"
     "            honeyClock += deltaTime;\n"
     "            if (honeyClock >= 5.0f) {\n"
     "                honeyClock = 0.0f;\n"
     "                const Vec3 honeyCenter = player.position();\n"
     "                const int honeyX = static_cast<int>(std::floor(honeyCenter.x));\n"
     "                const int honeyZ = static_cast<int>(std::floor(honeyCenter.z));\n"
     "                std::uniform_real_distribution<float> honeyChance(0.0f, 1.0f);\n"
     "                for (int hx = honeyX - 24; hx <= honeyX + 24; ++hx) {\n"
     "                    for (int hz = honeyZ - 24; hz <= honeyZ + 24; ++hz) {\n"
     "                        if (!world.isChunkLoadedAt(hx, hz)) continue;\n"
     "                        const int surface = world.terrainHeightAt(hx, hz);\n"
     "                        for (int hy = surface; hy <= surface + 20; ++hy) {\n"
     "                            Block nest = Block::Air;\n"
     "                            if (!world.tryGetBlockAtWorld(hx, hy, hz, nest) || !redstone::isBeeNest(nest)) continue;\n"
     "                            const int level = redstone::beeNestHoneyLevel(nest);\n"
     "                            if (level < 5 && honeyChance(naturalMobSpawnRandom) < 0.05f) {\n"
     "                                world.setBlockAtWorld(hx, hy, hz, redstone::beeNestBlock(level + 1));\n"
     "                            }\n"
     "                        }\n"
     "                    }\n"
     "                }\n"
     "            }\n"
     "        }\n")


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
        backup = path.with_name(path.name + ".before_bee_nest_honey")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    print("Done. Rebuild: nests fill up near you; a glass bottle takes honey from a full nest (level 5).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
