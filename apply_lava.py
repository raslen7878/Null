#!/usr/bin/env python3
"""LAVA: lava in the normal world (re-using the water code).

 * Blocks Lava (source), LavaFlow1..3 (flowing, 1 = strongest) and LavaFall appended at the END of the Block
   enum (saved ids stay valid); one tile `LavaStill` loaded at run time from assets/textures/blocks/lava.png
   (made from lava_still.png / nether/assets/textures/block/lava_still.png if lava.png is missing: first frame).
 * Drawn by the water mesher (smooth surface heights, no tint, always bright) - it glows: light level 15 and it
   lights the cave around it.  Not solid and not targetable (like water): you sink in it and can place blocks in it.
 * LavaFlow.hpp (new): flows like water but slower (a tick every 1.5 s) and shorter (3 blocks), falls, dries up
   when its source is gone; no infinite sources.  Lava touching water turns into Stone (source) or Cobblestone
   (flowing) - there is no Obsidian block yet.
 * Player: in lava you move slowly, swim up with Space, take 4 damage every 0.5 s and burn for 12 s unless
   fire-immune (inLava()).  The fire / drowning code is untouched (water is still water).
 * World generation: new generator version (LavaGeneratorVersion): underground water at the very bottom
   (stored y <= 22) is lava.  Old worlds keep their chunks; new chunks of old worlds get lava too only where
   the world is created with the new version, so use a new world to see it everywhere.
Patched: Chunk.hpp, World.cpp, WorldSave.hpp, TextureAtlas.cpp, TextureAtlasLayout.hpp, Player.hpp/.cpp,
BlockInteraction.cpp, main.cpp (+ new src/LavaFlow.hpp).  Marker LAVA, backups <file>.before_lava, --dry-run.
Run from the project root, then: cbuild
"""
import math
import re
import sys
from pathlib import Path

MARK = "LAVA"
BACKUP = ".before_lava"
STATE = {}


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "Chunk.hpp").exists():
            return c
    sys.exit("src/Chunk.hpp not found - run from the project root.")


def locate(root, name, preferred):
    for rel in preferred:
        if (root / rel).exists():
            return root / rel
    hits = [h for h in root.rglob(name) if not any(p.startswith("build") or p == ".git" for p in h.parts)
            and ".before" not in h.name]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"{name}: cannot find it ({len(hits)} candidates) - nothing changed.")


def rep(t, old, new, label, count=1):
    n = t.count(old)
    if n != count:
        raise ValueError(f"{label}: anchor found {n} times (expected {count}): {old.strip()[:90]!r}")
    return t.replace(old, new)


def append_enumerators(text, header, names, label):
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
            skipped_macro = True
            continue
        if skipped_macro:
            return (text[:start] + "\n".join(lines).rstrip("\n")
                    + f"\n    // {MARK}: appended so saved block ids stay stable.\n    " + ",\n    ".join(names)
                    + text[end:])
        code, sep, comment = lines[i].partition("//")
        if code.strip() and not code.strip().startswith("/*") and not code.strip().endswith("*/"):
            code = code.rstrip()
            if not code.endswith(","):
                code += ","
            lines[i] = code + (("  //" + comment) if sep else "")
            lines.insert(i + 1, f"    // {MARK}: appended so saved block ids stay stable.")
            lines.insert(i + 2, "    " + ",\n    ".join(names))
            return text[:start] + "\n".join(lines) + text[end:]
    raise ValueError(f"{label}: no enumerator found")


# ------------------------------------------------------------------ Chunk.hpp
HELPERS = f"""
// {MARK}: lava. Lava is the source block, LavaFlow1..3 flowing lava (1 = strongest), LavaFall falling lava.
inline bool isFlowingLava(Block block) {{
    return block >= Block::LavaFlow1 && block <= Block::LavaFall;
}}
inline bool isAnyLava(Block block) {{
    return block == Block::Lava || isFlowingLava(block);
}}
inline int lavaFlowLevel(Block block) {{   // 1..3, 0 for the source / falling lava
    return block >= Block::LavaFlow1 && block <= Block::LavaFlow3
        ? static_cast<int>(block) - static_cast<int>(Block::LavaFlow1) + 1 : 0;
}}
inline Block makeLavaFlow(int level) {{
    const int clamped = level < 1 ? 1 : (level > 3 ? 3 : level);
    return static_cast<Block>(static_cast<int>(Block::LavaFlow1) + clamped - 1);
}}
// Surface height of a water or lava cell (the water mesher draws both).
inline float fluidSurfaceHeight(Block block) {{
    if (block == Block::Lava) return 14.0f / 16.0f;
    if (block == Block::LavaFall) return 1.0f;
    if (isFlowingLava(block)) return (14.0f / 16.0f) * static_cast<float>(4 - lavaFlowLevel(block)) / 4.0f;
    return waterSurfaceHeight(block);
}}
"""


def t_chunk(t):
    t = append_enumerators(t, r"enum class Block\s*(?::\s*[\w:]+\s*)?\{",
                           ["Lava", "LavaFlow1", "LavaFlow2", "LavaFlow3", "LavaFall"], "Block enum")
    t = append_enumerators(t, r"enum class TextureTile\s*(?::\s*[\w:]+\s*)?\{", ["LavaStill"], "TextureTile enum")
    m = re.search(r"(BlockCount\s*=\s*static_cast<std::size_t>\(Block::)(\w+)(\)\s*\+\s*1)", t)
    if m is None:
        raise ValueError("BlockCount definition not found")
    t = t[:m.start(2)] + "LavaFall" + t[m.end(2):]
    t = rep(t, "    if (block == Block::Torch) return 0.95f;\n",
            "    if (block == Block::Torch) return 0.95f;\n"
            f"    if (block >= Block::Lava && block <= Block::LavaFall) return 1.0f;   // {MARK}: lava glows\n",
            "light emission")
    t = rep(t, "inline bool isWaterBlock(Block block) {\n    return isAnyWater(block) || isWaterPlantBlock(block);\n}\n",
            "inline bool isWaterBlock(Block block) {\n    return isAnyWater(block) || isWaterPlantBlock(block);\n}\n" + HELPERS,
            "helpers")
    t = rep(t, "    if (isAnyWater(block)) return incomingLight * 0.8f;   // WATER_GEN\n",
            "    if (isAnyWater(block) || isAnyLava(block)) return incomingLight * 0.8f;   // WATER_GEN / LAVA\n",
            "light attenuation")
    t = rep(t, "            && !isAnyWater(block) && !(isOakDoorBlock(block) && isOakDoorOpen(block))\n",
            f"            && !isAnyWater(block) && !isAnyLava(block)   // {MARK}\n"
            "            && !(isOakDoorBlock(block) && isOakDoorOpen(block))\n", "open table")
    t = rep(t, "                    || isPlantBlock(other) || isAnyWater(other)\n                    || other == Block::Glass",
            f"                    || isPlantBlock(other) || isAnyWater(other) || isAnyLava(other)   // {MARK}\n"
            "                    || other == Block::Glass", "hidesFaces")
    t = rep(t, "                            || isAnyWater(neighbor)   // WATER_GEN\n",
            f"                            || isAnyWater(neighbor) || isAnyLava(neighbor)   // WATER_GEN / {MARK}\n",
            "neighbour visibility")
    # the water mesher draws lava too
    t = rep(t, "                    if (isAnyWater(block)) {\n                        // WATER_SMOOTH:",
            f"                    if (isAnyWater(block) || isAnyLava(block)) {{   // {MARK}: lava uses the water mesher\n"
            "                        const bool lavaCell = isAnyLava(block);\n"
            "                        // WATER_SMOOTH:", "mesher start")
    t = rep(t, "                        const auto wetCell = [](Block cell) {\n"
               "                            return isAnyWater(cell) || isSeagrassBlock(cell);\n                        };\n"
               "                        const float sourceHeight = waterSurfaceHeight(Block::Water);\n",
            "                        const auto wetCell = [lavaCell](Block cell) {\n"
            "                            return lavaCell ? isAnyLava(cell)\n"
            "                                            : (isAnyWater(cell) || isSeagrassBlock(cell));\n"
            "                        };\n"
            "                        const float sourceHeight = fluidSurfaceHeight(lavaCell ? Block::Lava : Block::Water);\n",
            "wetCell")
    t = rep(t, "                                    const float h = isAnyWater(shared)\n"
               "                                        ? waterSurfaceHeight(shared) : sourceHeight;\n",
            "                                    const float h = (isAnyWater(shared) || isAnyLava(shared))\n"
            "                                        ? fluidSurfaceHeight(shared) : sourceHeight;\n", "corner height")
    t = rep(t, "                        const float waterColor[4] = {job.waterTint[waterAt],\n"
               "                                                     job.waterTint[waterAt + 1],\n"
               "                                                     job.waterTint[waterAt + 2], 1.0f};\n",
            "                        const float waterColor[4] = {lavaCell ? 1.0f : job.waterTint[waterAt],\n"
            "                                                     lavaCell ? 1.0f : job.waterTint[waterAt + 1],\n"
            "                                                     lavaCell ? 1.0f : job.waterTint[waterAt + 2], 1.0f};\n",
            "tint")
    t = rep(t, "                                         face, flat ? TextureTile::Water : TextureTile::WaterFlow,\n"
               "                                         blockFaceLight(static_cast<BlockFace>(face),\n"
               "                                             columnSkyLight[static_cast<std::size_t>(y)]),\n"
               "                                         cornerHeights, waterColor);\n",
            "                                         face, lavaCell ? TextureTile::LavaStill\n"
            "                                             : (flat ? TextureTile::Water : TextureTile::WaterFlow),\n"
            "                                         lavaCell ? 1.0f : blockFaceLight(static_cast<BlockFace>(face),\n"
            "                                             columnSkyLight[static_cast<std::size_t>(y)]),\n"
            "                                         cornerHeights, waterColor);\n", "face call")
    return t


# ------------------------------------------------------------------ World.cpp
def t_world(t):
    t = rep(t, "        && !isAnyWater(block)\n        && !(isOakDoorBlock(block) && isOakDoorOpen(block))\n",
            f"        && !isAnyWater(block) && !isAnyLava(block)   // {MARK}\n"
            "        && !(isOakDoorBlock(block) && isOakDoorOpen(block))\n", "isSolidAtBlock")
    t = rep(t, "constexpr std::uint32_t WetChance = 100;   // out of 256: roughly 4 cells in 10\n}",
            "constexpr std::uint32_t WetChance = 100;   // out of 256: roughly 4 cells in 10\n"
            f"constexpr int LavaTopY = 22;   // {MARK}: wet cells at or below this stored height hold lava\n}}", "aquifer consts")
    t = rep(t, "void carveAquifers(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {",
            f"void carveAquifers(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
            f"                   std::uint32_t generatorVersion) {{   // {MARK}", "carveAquifers signature")
    t = rep(t, "        carveAquifers(chunk, seed, grid);", "        carveAquifers(chunk, seed, grid, generatorVersion);",
            "carveAquifers call")
    t = rep(t, "                } else if (water) {\n                    chunk.set(localX, y, localZ, Block::Water);\n                }",
            f"                }} else if (water) {{   // {MARK}\n"
            "                    chunk.set(localX, y, localZ,\n"
            "                              generatorVersion >= WorldSave::LavaGeneratorVersion\n"
            "                                      && y <= Aquifer::LavaTopY ? Block::Lava : Block::Water);\n"
            "                }", "aquifer fill")
    return t


def t_save(t):
    versions = [int(x) for x in re.findall(r"GeneratorVersion\s*=\s*(\d+)\s*;", t)]
    if not versions:
        raise ValueError("no numbered generator versions found")
    m = re.search(r"([ \t]*)static constexpr std::uint32_t GeneratorVersion\s*=\s*(\w+)\s*;", t)
    if m is None:
        raise ValueError("the `GeneratorVersion = <latest>;` line was not found")
    new = (f"{m.group(1)}static constexpr std::uint32_t LavaGeneratorVersion = {max(versions) + 1};   // {MARK}\n"
           f"{m.group(1)}static constexpr std::uint32_t GeneratorVersion = LavaGeneratorVersion;")
    return t[:m.start()] + new + t[m.end():]


# ------------------------------------------------------------------ texture
def t_atlas_cpp(t):
    a = "    return true;\n}\n\nbool patchUiAtlas("
    if t.count(a) != 1:
        raise ValueError(f"TextureAtlas.cpp: end of patchBlockAtlas found {t.count(a)} times")
    code = (f"    // {MARK}: lava tile, by enum index. A missing file only blanks its tile.\n"
            "    {\n"
            "        LoadedImage lavaTile;\n"
            "        const std::filesystem::path lavaPath = directory / \"lava.png\";\n"
            "        if (!loadPngRgba(lavaPath.string(), lavaTile)\n"
            "            || !copyAtlasTile(atlas, lavaTile, static_cast<int>(TextureTile::LavaStill),\n"
            "                              TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,\n"
            "                              TextureAtlasLayout::BlockColumns)) {\n"
            "            std::cerr << \"Could not add block texture '\" << lavaPath << \"'\\n\";\n"
            "        }\n    }\n")
    return t.replace(a, code + a, 1)


def t_layout(t):
    m = re.search(r"constexpr int BlockRows = (\d+);", t)
    if m is None:
        raise ValueError("TextureAtlasLayout.hpp: BlockRows not found")
    if int(m.group(1)) < STATE["block_rows"]:
        t = t.replace(m.group(0), f"constexpr int BlockRows = {STATE['block_rows']};   // {MARK} (was {m.group(1)})", 1)
    return t


# ------------------------------------------------------------------ player
def t_player_hpp(t):
    t = rep(t, "    bool inWater() const { return inWaterFlag; }\n",
            f"    bool inWater() const {{ return inWaterFlag; }}\n    bool inLava() const {{ return inLavaFlag; }}   // {MARK}\n",
            "inLava()")
    t = rep(t, "    bool headUnderwaterFlag{false};\n",
            f"    bool headUnderwaterFlag{{false}};\n    bool inLavaFlag{{false}};   // {MARK}\n", "member")
    return rep(t, "    bool waterAt(const World& world, float y) const;\n",
               f"    bool waterAt(const World& world, float y) const;\n    bool lavaAt(const World& world, float y) const;   // {MARK}\n",
               "lavaAt decl")


def t_player_cpp(t):
    t = rep(t, "    inWaterFlag = waterAt(world, feetPosition.y + 0.4f)\n        || waterAt(world, feetPosition.y + 1.0f);\n",
            "    inWaterFlag = waterAt(world, feetPosition.y + 0.4f)\n        || waterAt(world, feetPosition.y + 1.0f);\n"
            f"    inLavaFlag = lavaAt(world, feetPosition.y + 0.4f)   // {MARK}\n"
            "        || lavaAt(world, feetPosition.y + 1.0f);\n"
            "    const bool inFluid = inWaterFlag || inLavaFlag;\n", "flags")
    t = rep(t, "    const bool sprinting = !inWaterFlag\n", "    const bool sprinting = !inFluid\n", "sprint")
    t = rep(t, "        * (inWaterFlag ? WaterSpeedFactor : 1.0f) * (inBerryBush ? 0.45f : 1.0f)",
            "        * (inLavaFlag ? 0.35f : (inWaterFlag ? WaterSpeedFactor : 1.0f)) * (inBerryBush ? 0.45f : 1.0f)",
            "speed")
    t = rep(t, "    if (spaceDown && grounded && !inWaterFlag) {", "    if (spaceDown && grounded && !inFluid) {", "jump")
    t = rep(t, "    if (inWaterFlag) {\n", "    if (inFluid) {   // swimming physics also in lava\n", "swim block")
    t = rep(t, "    inWaterFlag = false;\n    headUnderwaterFlag = false;\n",
            f"    inWaterFlag = false;\n    inLavaFlag = false;   // {MARK}\n    headUnderwaterFlag = false;\n",
            "resets", count=2)
    return rep(t, "        && isWaterBlock(block);   // SEAGRASS\n}\n",
               "        && isWaterBlock(block);   // SEAGRASS\n}\n\n"
               f"bool Player::lavaAt(const World& world, float y) const {{   // {MARK}\n"
               "    Block block = Block::Air;\n"
               "    return world.tryGetBlockAtWorld(static_cast<int>(std::floor(feetPosition.x)),\n"
               "                                    static_cast<int>(std::floor(y)),\n"
               "                                    static_cast<int>(std::floor(feetPosition.z)), block)\n"
               "        && isAnyLava(block);\n}\n", "lavaAt def")


def t_interaction(t):
    return rep(t, "            && !isAnyWater(destination))) {   // WATER_GEN",
               f"            && !isAnyWater(destination) && !isAnyLava(destination))) {{   // WATER_GEN / {MARK}",
               "place into lava")


def t_main(t):
    t = rep(t, '#include "WaterFlow.hpp"   // WATER_FLOW\n', '#include "WaterFlow.hpp"   // WATER_FLOW\n#include "LavaFlow.hpp"   // LAVA\n', "include")
    t = rep(t, "    WaterFlow waterFlow;   // WATER_FLOW\n    World world(worldDirectory, requestedSeed);\n"
               "    world.onBlockChanged = [&waterFlow](int x, int y, int z) {\n        waterFlow.notify(x, y, z);\n    };\n",
            "    WaterFlow waterFlow;   // WATER_FLOW\n    LavaFlow lavaFlow;   // LAVA\n"
            "    World world(worldDirectory, requestedSeed);\n"
            "    world.onBlockChanged = [&waterFlow, &lavaFlow](int x, int y, int z) {\n"
            "        waterFlow.notify(x, y, z);\n        lavaFlow.notify(x, y, z);   // LAVA\n    };\n", "flow objects")
    t = rep(t, "        waterFlow.update(world, deltaTime);   // WATER_FLOW\n",
            "        waterFlow.update(world, deltaTime);   // WATER_FLOW\n        lavaFlow.update(world, deltaTime);   // LAVA\n",
            "update")
    t = rep(t, "        if (player.inWater()) fireBurnTimer = 0.0f;   // WATER_FLOW\n",
            "        // LAVA: in lava you burn for a long time and take 4 damage every half second.\n"
            "        {\n"
            "            static float lavaDamageCooldown = 0.0f;\n"
            "            lavaDamageCooldown = std::max(0.0f, lavaDamageCooldown - deltaTime);\n"
            "            if (player.inLava() && !statusEffects.fireImmune()) {\n"
            "                fireBurnTimer = std::max(fireBurnTimer, 12.0f);\n"
            "                if (lavaDamageCooldown <= 0.0f) {\n"
            "                    lavaDamageCooldown = 0.5f;\n"
            "                    if (survival.damage(4.0f, inventory)) {\n"
            "                        soundManager.playGlobalSound(MobSound::PlayerHurt, 0.55f);\n"
            "                    }\n"
            "                }\n"
            "            }\n"
            "        }\n"
            "        if (player.inWater()) fireBurnTimer = 0.0f;   // WATER_FLOW\n", "lava damage")
    return t


LAVA_FLOW = r'''#pragma once

// LAVA: lava that spreads. Lava is the source, LavaFlow1..3 are flowing cells (1 = strongest) and LavaFall
// is falling lava. Like water but slower (one tick every 1.5 s) and shorter (3 blocks): it falls first, then
// spreads sideways one level weaker per block, flows dry up when their source is gone, and there are no
// infinite sources. Lava touching water turns to Stone (a source) or Cobblestone (a flow).
// Nothing moves until a block next to lava changes (World::onBlockChanged calls notify()).

#include "Chunk.hpp"
#include "World.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <unordered_set>

class LavaFlow {
public:
    static constexpr float TickSeconds = 1.5f;
    static constexpr int MaximumTicksPerFrame = 100;
    static constexpr std::size_t MaximumQueued = 8000;

    // A block changed at (x, y, z): the lava cells around it look at it again.
    void notify(int x, int y, int z) {
        constexpr int offsets[7][3] = {{0, 0, 0}, {-1, 0, 0}, {1, 0, 0}, {0, 1, 0},
                                       {0, -1, 0}, {0, 0, -1}, {0, 0, 1}};
        for (const auto& offset : offsets) schedule(x + offset[0], y + offset[1], z + offset[2]);
    }

    void update(World& world, float deltaTime) {
        if (!(deltaTime > 0.0f)) return;
        clock += std::min(deltaTime, 0.1f);
        for (int count = 0; count < MaximumTicksPerFrame && !queue.empty()
                            && queue.front().due <= clock; ++count) {
            const Entry entry = queue.front();
            queue.pop_front();
            scheduled.erase(keyOf(entry.x, entry.y, entry.z));
            tick(world, entry.x, entry.y, entry.z);
        }
    }

    std::size_t pending() const { return queue.size(); }

private:
    struct Entry {
        int x;
        int y;
        int z;
        float due;
    };

    static constexpr int Horizontal[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};

    static std::uint64_t keyOf(int x, int y, int z) {
        constexpr std::int64_t bias = 1 << 20;
        constexpr std::uint64_t mask = (1ULL << 21) - 1;
        return ((static_cast<std::uint64_t>(x + bias) & mask) << 42)
            | ((static_cast<std::uint64_t>(z + bias) & mask) << 21)
            | (static_cast<std::uint64_t>(y) & mask);
    }

    void schedule(int x, int y, int z) {
        if (y < 0 || y >= Chunk::Height || queue.size() >= MaximumQueued) return;
        if (scheduled.insert(keyOf(x, y, z)).second) queue.push_back({x, y, z, clock + TickSeconds});
    }

    // 4 = a source or falling lava, 4 - level for flowing lava, 0 = no lava.
    static int amount(Block block) {
        if (block == Block::Lava || block == Block::LavaFall) return 4;
        if (isFlowingLava(block)) return 4 - lavaFlowLevel(block);
        return 0;
    }

    static bool canFlowInto(Block target, int wanted) {
        if (target == Block::Air || target == Block::Fire || target == Block::SnowLayer) return true;
        if (isPlantBlock(target)) return !isSeagrassBlock(target);
        if (isFlowingLava(target) && target != Block::LavaFall) return amount(target) < wanted;
        return false;
    }

    static bool touchesWater(const World& world, int x, int y, int z) {
        constexpr int offsets[5][3] = {{-1, 0, 0}, {1, 0, 0}, {0, 1, 0}, {0, 0, -1}, {0, 0, 1}};
        for (const auto& offset : offsets) {
            Block neighbour = Block::Air;
            if (world.tryGetBlockAtWorld(x + offset[0], y + offset[1], z + offset[2], neighbour)
                && isAnyWater(neighbour)) {
                return true;
            }
        }
        return false;
    }

    void tick(World& world, int x, int y, int z) {
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, here) || !isAnyLava(here)) return;
        // Water next to lava: the lava hardens.
        if (touchesWater(world, x, y, z)) {
            world.setBlockAtWorld(x, y, z, here == Block::Lava ? Block::Stone : Block::Cobblestone);
            return;
        }
        if (here != Block::Lava) {
            const Block updated = newState(world, x, y, z);
            if (updated != here) {
                world.setBlockAtWorld(x, y, z, updated);   // wakes up the neighbours
                if (updated == Block::Air) return;
                here = updated;
            }
        }
        spread(world, x, y, z, here);
    }

    // What this (non-source) lava cell should be, given its neighbours.
    static Block newState(const World& world, int x, int y, int z) {
        Block above = Block::Air;
        if (world.tryGetBlockAtWorld(x, y + 1, z, above) && amount(above) > 0) return Block::LavaFall;
        int highest = 0;
        for (const auto& direction : Horizontal) {
            Block neighbour = Block::Air;
            if (!world.tryGetBlockAtWorld(x + direction[0], y, z + direction[1], neighbour)) continue;
            if (neighbour == Block::LavaFall) continue;   // falling lava feeds the cell below, not the sides
            highest = std::max(highest, amount(neighbour));
        }
        const int strength = highest - 1;
        return strength <= 0 ? Block::Air : makeLavaFlow(4 - strength);
    }

    void spread(World& world, int x, int y, int z, Block here) {
        Block below = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y - 1, z, below)) return;
        if (isAnyWater(below)) {   // lava falling into water: stone
            world.setBlockAtWorld(x, y - 1, z, Block::Stone);
            return;
        }
        if (canFlowInto(below, 4)) {
            world.setBlockAtWorld(x, y - 1, z, Block::LavaFall);
            return;
        }
        if (isAnyLava(below) && below != Block::LavaFall && below != Block::Lava) {
            // a weaker flow under us: it becomes falling lava, like in Minecraft
            world.setBlockAtWorld(x, y - 1, z, Block::LavaFall);
            return;
        }
        const int outgoing = here == Block::LavaFall ? 3 : amount(here) - 1;
        if (outgoing <= 0) return;
        for (const auto& direction : Horizontal) {
            const int nx = x + direction[0];
            const int nz = z + direction[1];
            Block target = Block::Air;
            if (!world.tryGetBlockAtWorld(nx, y, nz, target) || !canFlowInto(target, outgoing)) continue;
            world.setBlockAtWorld(nx, y, nz, makeLavaFlow(4 - outgoing));
        }
    }

    float clock{0.0f};
    std::deque<Entry> queue;
    std::unordered_set<std::uint64_t> scheduled;
};
'''


FILES = [
    ("Chunk.hpp", ["src/Chunk.hpp"], t_chunk),
    ("World.cpp", ["src/World.cpp"], t_world),
    ("WorldSave.hpp", ["src/WorldSave.hpp"], t_save),
    ("TextureAtlas.cpp", ["src/TextureAtlas.cpp"], t_atlas_cpp),
    ("TextureAtlasLayout.hpp", ["src/TextureAtlasLayout.hpp"], t_layout),
    ("Player.hpp", ["src/Player.hpp"], t_player_hpp),
    ("Player.cpp", ["src/Player.cpp"], t_player_cpp),
    ("BlockInteraction.cpp", ["src/BlockInteraction.cpp"], t_interaction),
    ("main.cpp", ["src/main.cpp"], t_main),
]


def prepare_texture(root, dry):
    target = root / "assets" / "textures" / "blocks" / "lava.png"
    if target.exists():
        return
    sources = [root / "assets" / "textures" / "blocks" / "lava_still.png",
               root / "nether" / "assets" / "textures" / "block" / "lava_still.png"]
    sources += [h for h in root.rglob("lava_still.png") if not any(p.startswith("build") for p in h.parts)]
    source = next((s for s in sources if s.exists()), None)
    if source is None:
        sys.exit(f"{MARK}: nothing changed. Put a 16x16 lava picture at {target} (or lava_still.png next to it).")
    if dry:
        print(f"  lava.png would be made from {source}")
        return
    try:
        from PIL import Image
    except ImportError:
        sys.exit(f"{MARK}: nothing changed. Pillow is missing; copy the first 16x16 frame of {source} to {target}.")
    image = Image.open(source).convert("RGBA")
    image.crop((0, 0, image.width, image.width)).resize((16, 16), Image.NEAREST).save(target)
    print(f"  made {target.relative_to(root)} from {source.relative_to(root)}")


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    prepare_texture(root, dry)
    chunk_text = (root / "src" / "Chunk.hpp").read_text(encoding="utf-8")
    em = re.search(r"enum class TextureTile\s*(?::\s*[\w:]+\s*)?\{(.*?)\n\};", chunk_text, re.S)
    if em is not None and MARK not in chunk_text:
        body = re.sub(r"//[^\n]*|/\*.*?\*/|^[ \t]*#[^\n]*", "", em.group(1), flags=re.S | re.M)
        names = [x.strip() for x in body.split(",") if x.strip()]
        STATE["block_rows"] = math.ceil((len(names) + 3) / 6)
    else:
        STATE["block_rows"] = 0
    plan = []
    for name, pref, fn in FILES:
        path = locate(root, name, pref)
        old = path.read_text(encoding="utf-8")
        if re.search(r"//[^\n]*\bLAVA\b", old):
            print(f"  {path.relative_to(root)}: already patched")
            continue
        try:
            new = fn(old)
        except ValueError as error:
            sys.exit(f"{MARK}: nothing changed. {name}: {error}\nThe file was edited? Send it to me.")
        if new != old:
            plan.append((path, old, new))
    flow_path = root / "src" / "LavaFlow.hpp"
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched" + ("" if flow_path.exists() else " + LavaFlow.hpp"))
        return
    for path, old, new in plan:
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    if not flow_path.exists():
        flow_path.write_text(LAVA_FLOW, encoding="utf-8")
        print("  src/LavaFlow.hpp: created")
    print(f"{MARK}: done. Rebuild: cbuild (use a NEW world to see the cave lava everywhere)")


main()
