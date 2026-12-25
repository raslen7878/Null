#!/usr/bin/env python3
"""apply_lush_caves.py (v2)  --  LUSH_CAVES, phase 1

Minecraft-style lush caves: 17 new blocks, 17 atlas tiles, a new generator step
(generator version = highest version + 1, old worlds are NOT changed), glowing cave vines,
azalea leaves, inventory names, footsteps, and mining hardness (Tools.cpp).

v2 finds enum ends / function openers dynamically, so it also works when your files have
changed since the snapshot I wrote it for. It writes nothing unless EVERY required edit
was found. Originals are kept as <file>.before_lush_caves.

    python3 apply_lush_caves.py [project_root]
then:  python3 generate_atlas.py   and rebuild the game (new world needed to see lush caves).
"""
import math
import os
import re
import shutil
import sys

ROOT = "."
for _arg in sys.argv[1:]:
    ROOT = _arg
SKIP_DIRS = {".git", "build", "cmake-build-debug", "cmake-build-release", "worlds",
             "node_modules", "__pycache__", ".venv", "venv"}
ERRORS = []
WARNINGS = []
PATCHERS = {}


PREFER = {"generate_atlas.py": "assets/textures"}   # the main atlas script (end/ and nether/ have their own)


def find(name):
    hits = []
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs
                   if d not in SKIP_DIRS and not d.startswith("build") and not d.startswith("cmake-build")]
        if name in files:
            hits.append(os.path.join(folder, name))
    if len(hits) > 1 and name in PREFER:
        preferred = [h for h in hits if PREFER[name] in h.replace("\\", "/")]
        if len(preferred) == 1:
            hits = preferred
    if len(hits) != 1:
        ERRORS.append(f"{name}: expected exactly one file under {ROOT}, found {len(hits)} {hits}")
        return None
    return hits[0]


class Patcher:
    def __init__(self, name):
        self.name = name
        self.path = find(name)
        self.text = ""
        self.crlf = False
        self.original = ""
        if self.path:
            raw = open(self.path, encoding="utf-8", newline="").read()
            self.crlf = "\r\n" in raw
            self.text = raw.replace("\r\n", "\n")
            self.original = self.text
        PATCHERS[name] = self

    def ok(self):
        return self.path is not None

    def fail(self, message):
        ERRORS.append(f"{self.name}: {message}")

    def warn(self, message):
        WARNINGS.append(f"{self.name}: {message}")

    def regex(self, pattern, replacement, what, flags=0, expect=1, optional=False):
        """Replace `pattern` (a regex). expect=None means 'at least one'."""
        if not self.ok():
            return 0
        new_text, count = re.subn(pattern, replacement, self.text, flags=flags)
        good = count >= 1 if expect is None else count == expect
        if not good:
            (self.warn if optional else self.fail)(
                f"could not find {what} (matched {count}, wanted {expect if expect is not None else '>=1'})")
            return 0
        self.text = new_text
        return count

    def append_enum(self, header_re, entries, what):
        """Append `entries` (list of (name, comment)) to an enum; returns the old enumerator names."""
        if not self.ok():
            return None
        m = re.search(r"(" + header_re + r"[^{;]*\{)(.*?)(\n[ \t]*\};)", self.text, re.S)
        if not m:
            self.fail(f"could not find the {what} enum")
            return None
        lines = m.group(2).split("\n")
        last = None
        for i in range(len(lines) - 1, -1, -1):
            if lines[i].split("//")[0].strip():
                last = i
                break
        if last is None:
            self.fail(f"the {what} enum looks empty")
            return None
        code, sep, comment = lines[last].partition("//")
        if not code.rstrip().endswith(","):
            lines[last] = code.rstrip() + "," + (("   //" + comment) if sep else "")
        names = [n.split("=")[0].strip()
                 for n in "\n".join(l.split("//")[0] for l in lines).replace("\n", " ").split(",")
                 if n.strip()]
        rendered = []
        for index, (name, comment_text) in enumerate(entries):
            comma = "," if index < len(entries) - 1 else ""
            note = f"   // {comment_text}" if comment_text else ""
            rendered.append(f"    {name}{comma}{note}")
        body = "\n".join(lines) + "\n" + "\n".join(rendered)
        self.text = self.text[:m.start(2)] + body + self.text[m.end(2):]
        return names


def done_marker(patcher, marker):
    return patcher.ok() and marker in patcher.text


def finish(marker_note):
    if WARNINGS:
        print("Warnings (optional parts that were skipped):")
        for line in WARNINGS:
            print("  -", line)
    if ERRORS:
        print("\nERRORS - nothing was written:")
        for line in ERRORS:
            print("  -", line)
        print("\nSend me the text around the place named above (or the whole file) and I will adapt the patch.")
        sys.exit(1)
    changed = 0
    for patcher in PATCHERS.values():
        if patcher.ok() and patcher.text != patcher.original:
            shutil.copyfile(patcher.path, patcher.path + marker_note)
            text = patcher.text.replace("\n", "\r\n") if patcher.crlf else patcher.text
            with open(patcher.path, "w", encoding="utf-8", newline="") as handle:
                handle.write(text)
            print("patched", patcher.path)
            changed += 1
    print(f"\n{changed} file(s) patched (originals saved as *{marker_note}).")


def function_open(signature_regex):
    """Regex for the start of a function body: the signature up to and including its '{\\n'."""
    return r"(" + signature_regex + r"\s*\{\n)"


MARK = "LUSH_CAVES"
NEW_BLOCKS = [
    ("MossBlock", ""), ("MossCarpet", ""), ("RootedDirt", ""), ("HangingRoots", ""),
    ("Azalea", ""), ("FloweringAzalea", ""), ("AzaleaLeaves", ""), ("FloweringAzaleaLeaves", ""),
    ("CaveVines", "tip of a cave vine, no berries"),
    ("CaveVinesLit", "tip with glow berries (gives light)"),
    ("CaveVinesPlant", "body of a cave vine"),
    ("CaveVinesPlantLit", "body with glow berries"),
    ("SporeBlossom", ""), ("BigDripleaf", "the leaf (a flat plate)"), ("BigDripleafStem", ""),
    ("SmallDripleaf", "lower half"), ("SmallDripleafTop", "upper half"),
]
# (TextureTile name, texture file under assets/textures, label)
NEW_TILES = [
    ("MossBlock", "blocks/moss_block.png", "Moss block"),
    ("MossCarpet", "blocks/moss_carpet.png", "Moss carpet"),
    ("RootedDirt", "blocks/rooted_dirt.png", "Rooted dirt"),
    ("HangingRoots", "blocks/hanging_roots.png", "Hanging roots"),
    ("AzaleaSide", "blocks/azalea_side.png", "Azalea"),
    ("FloweringAzaleaSide", "blocks/flowering_azalea_side.png", "Flowering azalea"),
    ("AzaleaLeaves", "blocks/azalea_leaves.png", "Azalea leaves"),
    ("FloweringAzaleaLeaves", "blocks/flowering_azalea_leaves.png", "Flowering azalea leaves"),
    ("CaveVines", "blocks/cave_vines.png", "Cave vines tip"),
    ("CaveVinesLit", "blocks/cave_vines_lit.png", "Cave vines tip with glow berries"),
    ("CaveVinesPlant", "blocks/cave_vines_plant.png", "Cave vines"),
    ("CaveVinesPlantLit", "blocks/cave_vines_plant_lit.png", "Cave vines with glow berries"),
    ("SporeBlossom", "blocks/spore_blossom.png", "Spore blossom"),
    ("BigDripleafTop", "blocks/big_dripleaf_top.png", "Big dripleaf"),
    ("BigDripleafStem", "blocks/big_dripleaf_stem.png", "Big dripleaf stem"),
    ("SmallDripleafStemBottom", "blocks/small_dripleaf_stem_bottom.png", "Small dripleaf stem"),
    ("SmallDripleafSide", "blocks/small_dripleaf_side.png", "Small dripleaf"),
]
LUSH_GEN = r'''// ----- lush caves (LUSH_CAVES) ----------------------------------------------------------
//
// Moss-covered caves like Minecraft's lush caves. Two kinds of place:
//  * the grand chambers that are NOT dripstone chambers (a thinned-out share of the other
//    3 in 10), and
//  * wide 2D zones, which only count where the cave is open (the same openness rule as the
//    dripstone zones, see dripstoneCellZone).
// Inside: moss on floors, ceilings and a little on walls, clay pools with water, moss carpet,
// grass, azalea bushes and dripleaf on the floor; cave vines (some with glow berries), spore
// blossoms and rooted dirt with hanging roots under the ceiling. Every cell is a function of
// (seed, position) and of the blocks of its own column, so neighbouring chunks agree.
namespace LushCave {
constexpr float ZoneScale = 150.0f;       // blocks per unit of the 2D zone noise
constexpr float ZoneThreshold = 0.28f;    // the noise must be above this to be in a zone
constexpr float ZoneRamp = 0.14f;         // strength goes from 0 to 1 over this much noise
constexpr std::uint32_t ChamberKeepByte = 150U;   // of 256: lush share of non-dripstone chambers
constexpr int Reach = 70;                 // a chamber can matter this far from the chunk
constexpr int MaxFree = 6;                // how many free cells above/below a cell we look at
}

bool lushReplaceable(Block block) {
    return block == Block::Stone || block == Block::Deepslate || block == Block::Dirt
        || block == Block::Gravel || block == Block::Andesite || block == Block::Granite
        || block == Block::Diorite || block == Block::Tuff;
}

// The lush chambers that can touch the chunk at (minX, minZ): grand caves that the dripstone
// chambers did not take (same hash and share as collectDripstoneChambers, inverted).
DripstoneChambers collectLushChambers(std::uint64_t seed, int minX, int minZ,
                                      std::uint32_t generatorVersion) {
    DripstoneChambers result;
    const int reach = LushCave::Reach;
    for (int regionZ = floorDiv(minZ - reach, GrandRegion);
         regionZ <= floorDiv(minZ + ChunkSize + reach, GrandRegion); ++regionZ) {
        for (int regionX = floorDiv(minX - reach, GrandRegion);
             regionX <= floorDiv(minX + ChunkSize + reach, GrandRegion); ++regionX) {
            if ((seededHash(fieldSeed(seed, 150), regionX, 0, regionZ) & 0xffU) >= 85U) continue;
            if ((seededHash(fieldSeed(seed, 202), regionX, 2, regionZ) & 0xffU)
                < dripstoneTuning().chamberShareByte) {
                continue;   // a dripstone chamber
            }
            if ((seededHash(fieldSeed(seed, 300), regionX, 3, regionZ) & 0xffU)
                >= LushCave::ChamberKeepByte) {
                continue;
            }
            const GrandCave cave = grandCaveInRegion(seed, regionX, regionZ, generatorVersion);
            if (!cave.valid) continue;
            const float rx = cave.rx * DripstoneZone::FadeEnd + 16.0f;
            const float rz = cave.rz * DripstoneZone::FadeEnd + 16.0f;
            if (cave.cx + rx < static_cast<float>(minX)
                || cave.cx - rx > static_cast<float>(minX + ChunkSize)
                || cave.cz + rz < static_cast<float>(minZ)
                || cave.cz - rz > static_cast<float>(minZ + ChunkSize)) {
                continue;
            }
            if (result.count < DripstoneZone::MaxChambers) {
                result.items[static_cast<std::size_t>(result.count++)] = cave;
            }
        }
    }
    return result;
}

// How many cells above (step = 1) or below (step = -1) the cell (localX, y, localZ) are air.
int lushFreeCells(Chunk& chunk, int localX, int y, int localZ, int step) {
    int free = 0;
    for (int yy = y + step; free < LushCave::MaxFree && yy > 0 && yy < ChunkHeight - 1
                            && chunk.get(localX, yy, localZ) == Block::Air; yy += step) {
        ++free;
    }
    return free;
}

// Plants that stand on a moss or clay floor cell at y (the cells above it are free).
void decorateLushFloor(Chunk& chunk, std::uint64_t plantSalt, int localX, int y, int localZ,
                       int worldX, int worldZ, bool clay, float zone) {
    const int free = lushFreeCells(chunk, localX, y, localZ, 1);
    if (free < 1) return;
    const float roll = hash01(plantSalt, worldX, y, worldZ);
    const std::uint32_t pick = seededHash(plantSalt, worldX, y + 977, worldZ);
    if (clay) {
        // The rim of a clay pool: dripleaf.
        if (roll < 0.11f && free >= 3) {
            chunk.set(localX, y + 1, localZ, Block::SmallDripleaf);
            chunk.set(localX, y + 2, localZ, Block::SmallDripleafTop);
        } else if (roll < 0.19f && free >= 4) {
            const int stem = 1 + static_cast<int>(pick % 2U);
            for (int i = 1; i <= stem; ++i) {
                chunk.set(localX, y + i, localZ, Block::BigDripleafStem);
            }
            chunk.set(localX, y + stem + 1, localZ, Block::BigDripleaf);
        }
        return;
    }
    const float scaled = roll / std::max(zone, 0.25f);
    if (scaled < 0.34f) {
        chunk.set(localX, y + 1, localZ, Block::MossCarpet);
    } else if (scaled < 0.46f) {
        chunk.set(localX, y + 1, localZ, Block::ShortGrass);
    } else if (scaled < 0.485f) {
        chunk.set(localX, y + 1, localZ, Block::Azalea);
    } else if (scaled < 0.50f) {
        chunk.set(localX, y + 1, localZ, Block::FloweringAzalea);
    } else if (scaled < 0.515f && free >= 4) {
        const int stem = 1 + static_cast<int>(pick % 2U);
        for (int i = 1; i <= stem; ++i) {
            chunk.set(localX, y + i, localZ, Block::BigDripleafStem);
        }
        chunk.set(localX, y + stem + 1, localZ, Block::BigDripleaf);
    }
}

// What hangs under a ceiling cell at y: cave vines (some with glow berries), a spore blossom,
// or hanging roots under rooted dirt.
void decorateLushCeiling(Chunk& chunk, std::uint64_t vineSalt, int localX, int y, int localZ,
                         int worldX, int worldZ, bool rooted, float zone) {
    const int free = lushFreeCells(chunk, localX, y, localZ, -1);
    if (free < 1) return;
    const float roll = hash01(vineSalt, worldX, y, worldZ);
    const std::uint32_t pick = seededHash(vineSalt, worldX, y + 977, worldZ);
    if (rooted) {
        if (roll < 0.60f) {
            chunk.set(localX, y - 1, localZ, Block::HangingRoots);
            if (free >= 2 && (pick & 1U) != 0U) chunk.set(localX, y - 2, localZ, Block::HangingRoots);
        }
        return;
    }
    const float scaled = roll / std::max(zone, 0.25f);
    if (scaled < 0.16f && free >= 2) {
        const int length = std::min(free, 2 + static_cast<int>(pick % 6U));
        for (int i = 1; i <= length; ++i) {
            const bool tip = i == length;
            const bool berries = hash01(vineSalt ^ 0x5bd1e995ULL, worldX, y - i, worldZ) < (tip ? 0.50f : 0.28f);
            Block cell;
            if (tip) cell = berries ? Block::CaveVinesLit : Block::CaveVines;
            else cell = berries ? Block::CaveVinesPlantLit : Block::CaveVinesPlant;
            chunk.set(localX, y - i, localZ, cell);
        }
    } else if (scaled < 0.21f && free >= 2) {
        chunk.set(localX, y - 1, localZ, Block::SporeBlossom);
    }
}

void carveLushCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                    std::uint32_t generatorVersion) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const DripstoneTuningScope tuningScope(generatorVersion);   // chamber share + openness
    const DripstoneChambers chambers = collectLushChambers(seed, minX, minZ, generatorVersion);

    // Zone strength per column: negative = outside every zone.
    std::array<float, ChunkSize * ChunkSize> strength{};
    bool anyZone = false;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const float zone = perlin2(fieldSeed(seed, 301),
                                       static_cast<float>(minX + localX) / LushCave::ZoneScale,
                                       static_cast<float>(minZ + localZ) / LushCave::ZoneScale);
            float& value = strength[static_cast<std::size_t>(localZ * ChunkSize + localX)];
            if (zone > LushCave::ZoneThreshold) {
                value = std::clamp((zone - LushCave::ZoneThreshold) / LushCave::ZoneRamp,
                                   0.0f, 1.0f);
                anyZone = true;
            } else {
                value = -1.0f;
            }
        }
    }
    if (!anyZone && chambers.count == 0) return;

    const std::uint64_t mossSalt = fieldSeed(seed, 302);
    const std::uint64_t plantSalt = fieldSeed(seed, 303);
    const std::uint64_t poolSeed = fieldSeed(seed, 304);
    const std::uint64_t vineSalt = fieldSeed(seed, 306);
    const Perlin3Sampler patches(fieldSeed(seed, 305));
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const float zone = strength[static_cast<std::size_t>(localZ * ChunkSize + localX)];
            if (zone < 0.0f && chambers.count == 0) continue;
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            const bool inside = localX > 0 && localX < ChunkSize - 1
                && localZ > 0 && localZ < ChunkSize - 1;
            const int top = std::min(grid.at(localX, localZ).height - 4, ChunkHeight - 3);
            const float poolNoise = perlin2(poolSeed, static_cast<float>(worldX) / 9.0f,
                                            static_cast<float>(worldZ) / 9.0f);
            for (int y = CaveFloor + 2; y <= top; ++y) {
                const Block block = chunk.get(localX, y, localZ);
                if (!lushReplaceable(block)) continue;
                const bool floorFace = chunk.get(localX, y + 1, localZ) == Block::Air;
                const bool ceilingFace = chunk.get(localX, y - 1, localZ) == Block::Air;
                bool wallFace = false;
                if (!floorFace && !ceilingFace) {
                    wallFace = (localX > 0 && chunk.get(localX - 1, y, localZ) == Block::Air)
                        || (localX < ChunkSize - 1 && chunk.get(localX + 1, y, localZ) == Block::Air)
                        || (localZ > 0 && chunk.get(localX, y, localZ - 1) == Block::Air)
                        || (localZ < ChunkSize - 1 && chunk.get(localX, y, localZ + 1) == Block::Air);
                    if (!wallFace) continue;
                }
                const float cellZone = dripstoneCellZone(chunk, chambers, localX, y, localZ,
                                                         std::max(zone, 0.0f));
                if (cellZone <= 0.0f) continue;
                const float patch = patches.sample(static_cast<float>(worldX) / 7.0f,
                                                   static_cast<float>(y) / 5.0f,
                                                   static_cast<float>(worldZ) / 7.0f);
                const bool mossy = patch > 0.45f - 0.65f * cellZone;

                if (floorFace) {
                    // 1. Clay pool: a clay rim, and water in the middle where it is enclosed.
                    if (poolNoise > 0.30f && cellZone > 0.55f) {
                        const bool deep = poolNoise > 0.42f && inside && y - 1 > CaveFloor
                            && lushReplaceable(chunk.get(localX, y - 1, localZ))
                            && chunk.get(localX - 1, y, localZ) != Block::Air
                            && chunk.get(localX + 1, y, localZ) != Block::Air
                            && chunk.get(localX, y, localZ - 1) != Block::Air
                            && chunk.get(localX, y, localZ + 1) != Block::Air;
                        if (deep) {
                            chunk.set(localX, y, localZ, Block::Water);
                            chunk.set(localX, y - 1, localZ, Block::Clay);
                        } else {
                            chunk.set(localX, y, localZ, Block::Clay);
                            decorateLushFloor(chunk, plantSalt, localX, y, localZ, worldX, worldZ,
                                              true, cellZone);
                        }
                        continue;
                    }
                    // 2. Moss floor with plants.
                    if (mossy) {
                        chunk.set(localX, y, localZ, Block::MossBlock);
                        decorateLushFloor(chunk, plantSalt, localX, y, localZ, worldX, worldZ,
                                          false, cellZone);
                    }
                    continue;
                }
                if (ceilingFace) {
                    // 3. Ceiling: moss or rooted dirt, with vines, blossoms and roots below.
                    const bool rooted = hash01(mossSalt, worldX, y, worldZ) < 0.07f * cellZone;
                    if (rooted) {
                        chunk.set(localX, y, localZ, Block::RootedDirt);
                        decorateLushCeiling(chunk, vineSalt, localX, y, localZ, worldX, worldZ,
                                            true, cellZone);
                    } else if (mossy) {
                        chunk.set(localX, y, localZ, Block::MossBlock);
                        decorateLushCeiling(chunk, vineSalt, localX, y, localZ, worldX, worldZ,
                                            false, cellZone);
                    }
                    continue;
                }
                // 4. Walls: a little moss.
                if (wallFace && mossy && hash01(mossSalt, worldX, y + 313, worldZ) < 0.55f) {
                    chunk.set(localX, y, localZ, Block::MossBlock);
                }
            }
        }
    }
}

'''

chunk_hpp = Patcher("Chunk.hpp")
if done_marker(chunk_hpp, MARK):
    print("Lush caves are already applied (Chunk.hpp has LUSH_CAVES). Nothing to do.")
    sys.exit(0)
chunk_cpp = Patcher("Chunk.cpp")
world_save = Patcher("WorldSave.hpp")
layout = Patcher("TextureAtlasLayout.hpp")
atlas_py = Patcher("generate_atlas.py")
world_cpp = Patcher("World.cpp")
inventory_cpp = Patcher("Inventory.cpp")
sound_cpp = Patcher("SoundManager.cpp")
tools_cpp = Patcher("Tools.cpp")

# ------------------------------------------------------------------ Chunk.hpp
chunk_hpp.append_enum(r"enum class Block\b", [(n, c if c else "") for n, c in NEW_BLOCKS], "Block")
chunk_hpp.text = chunk_hpp.text.replace(
    "    MossBlock,\n", "    // LUSH_CAVES: appended so saved block IDs stay stable.\n    MossBlock,\n", 1)
chunk_hpp.regex(r"(BlockCount\s*=\s*static_cast<std::size_t>\(Block::)\w+(\)\s*\+\s*1;)",
                r"\g<1>SmallDripleafTop\g<2>   // LUSH_CAVES", "the BlockCount definition")
old_tiles = chunk_hpp.append_enum(r"enum class TextureTile\b", [(t[0], "") for t in NEW_TILES], "TextureTile")
tile_start = len(old_tiles) if old_tiles else 0
if old_tiles:
    chunk_hpp.text = chunk_hpp.text.replace(
        "    MossBlock,\n    MossCarpet,\n    RootedDirt,\n    HangingRoots,\n    AzaleaSide,",
        "    // LUSH_CAVES: block atlas cells " + str(tile_start) + ".." + str(tile_start + len(NEW_TILES) - 1)
        + " (PATCHED_BLOCK_TILES in generate_atlas.py)\n    MossBlock,\n    MossCarpet,\n    RootedDirt,\n    HangingRoots,\n    AzaleaSide,", 1)

LUSH_PLANT_FN = (
    "// LUSH_CAVES: plants of the lush caves (crossed quads, no collision).\n"
    "inline bool isLushPlantBlock(Block block) {\n"
    "    return block == Block::HangingRoots || block == Block::Azalea\n"
    "        || block == Block::FloweringAzalea\n"
    "        || (block >= Block::CaveVines && block <= Block::SporeBlossom)\n"
    "        || block == Block::BigDripleafStem || block == Block::SmallDripleaf\n"
    "        || block == Block::SmallDripleafTop;\n"
    "}\n\n")
chunk_hpp.regex(r"inline bool isPlantBlock\(Block block\) \{\n([ \t]*)return ",
                lambda m: LUSH_PLANT_FN + "inline bool isPlantBlock(Block block) {\n" + m.group(1)
                + "return isLushPlantBlock(block)\n" + m.group(1) + "    || ",
                "isPlantBlock()")
chunk_hpp.regex(r"inline bool isThinGroundCover\(Block block\) \{\n([ \t]*)return ",
                lambda m: "inline bool isThinGroundCover(Block block) {\n" + m.group(1)
                + "return block == Block::MossCarpet || block == Block::BigDripleaf   // LUSH_CAVES\n"
                + m.group(1) + "    || ",
                "isThinGroundCover()")
chunk_hpp.regex(r"inline bool isLeavesBlock\(Block block\) \{\n([ \t]*)return ",
                lambda m: "inline bool isLeavesBlock(Block block) {\n" + m.group(1)
                + "return block == Block::AzaleaLeaves || block == Block::FloweringAzaleaLeaves   // LUSH_CAVES\n"
                + m.group(1) + "    || ",
                "isLeavesBlock()")
chunk_hpp.regex(r"isLeavesBlock\((\w+(?:\.\w+)?)\)(\s*&&\s*)\1(\s*!=\s*Block::PaleOakLeaves)",
                lambda m: f"isLeavesBlock({m.group(1)}){m.group(2)}{m.group(1)}{m.group(3)}"
                          f" && {m.group(1)} != Block::AzaleaLeaves"
                          f" && {m.group(1)} != Block::FloweringAzaleaLeaves   /* LUSH_CAVES: untinted */",
                "the leaf tint exclusions (PaleOakLeaves)", expect=None, optional=True)
chunk_hpp.regex(r"(inline float blockLightEmission\(Block block\) \{\n)",
                r"\g<1>    if (block == Block::CaveVinesLit || block == Block::CaveVinesPlantLit) return 0.85f;   // LUSH_CAVES: glow berries\n",
                "blockLightEmission()")

# ------------------------------------------------------------------ Chunk.cpp
TEXTURE_SWITCH = (
    "    // LUSH_CAVES\n    switch (block) {\n"
    "    case Block::MossBlock: return TextureTile::MossBlock;\n"
    "    case Block::MossCarpet: return TextureTile::MossCarpet;\n"
    "    case Block::RootedDirt: return TextureTile::RootedDirt;\n"
    "    case Block::HangingRoots: return TextureTile::HangingRoots;\n"
    "    case Block::Azalea: return TextureTile::AzaleaSide;\n"
    "    case Block::FloweringAzalea: return TextureTile::FloweringAzaleaSide;\n"
    "    case Block::AzaleaLeaves: return TextureTile::AzaleaLeaves;\n"
    "    case Block::FloweringAzaleaLeaves: return TextureTile::FloweringAzaleaLeaves;\n"
    "    case Block::CaveVines: return TextureTile::CaveVines;\n"
    "    case Block::CaveVinesLit: return TextureTile::CaveVinesLit;\n"
    "    case Block::CaveVinesPlant: return TextureTile::CaveVinesPlant;\n"
    "    case Block::CaveVinesPlantLit: return TextureTile::CaveVinesPlantLit;\n"
    "    case Block::SporeBlossom: return TextureTile::SporeBlossom;\n"
    "    case Block::BigDripleaf: return TextureTile::BigDripleafTop;\n"
    "    case Block::BigDripleafStem: return TextureTile::BigDripleafStem;\n"
    "    case Block::SmallDripleaf: return TextureTile::SmallDripleafStemBottom;\n"
    "    case Block::SmallDripleafTop: return TextureTile::SmallDripleafSide;\n"
    "    default: break;\n    }\n")
chunk_cpp.regex(r"(TextureTile\s+Chunk::textureForBlock\(Block block, int face\)\s*\{\n)",
                lambda m: m.group(1) + TEXTURE_SWITCH, "Chunk::textureForBlock()")
chunk_cpp.regex(r"(\n)(Chunk::Chunk\(int chunkX, int chunkZ\))",
                "\nstatic_assert(static_cast<int>(TextureTile::SmallDripleafSide)   // LUSH_CAVES\n"
                "                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
                "              \"Lush Caves texture tiles exceed the block atlas\");\n\n"
                "\\2", "the Chunk constructor (for a static_assert)", optional=True)
chunk_cpp.regex(r"(tile == TextureTile::PaleOakLeaves)(;)",
                lambda m: m.group(1) + "\n        || tile == TextureTile::AzaleaLeaves"
                + " || tile == TextureTile::FloweringAzaleaLeaves" + m.group(2) + "   // LUSH_CAVES",
                "the leaf-sway tile test", optional=True)

# ------------------------------------------------------------------ WorldSave.hpp
if world_save.ok():
    numbers = [int(n) for n in re.findall(r"static constexpr std::uint32_t \w+ = (\d+);", world_save.text)]
    new_version = (max(numbers) + 1) if numbers else 61
    world_save.regex(r"([ \t]*)(static constexpr std::uint32_t )GeneratorVersion\s*=\s*\w+;",
                     lambda m: f"{m.group(1)}{m.group(2)}LushCavesGeneratorVersion = {new_version}; // LUSH_CAVES\n"
                               f"{m.group(1)}{m.group(2)}GeneratorVersion = LushCavesGeneratorVersion;",
                     "the GeneratorVersion constant")

# ------------------------------------------------------------------ atlas layout + generator
rows_needed = int(math.ceil((tile_start + len(NEW_TILES)) / 6.0))


def bump_rows(text, pattern, label):
    m = re.search(pattern, text, re.M)
    if not m:
        return text, None
    current = int(m.group(2))
    new = max(current, rows_needed)
    return text[:m.start(2)] + str(new) + text[m.end(2):], new


if layout.ok():
    layout.text, rows = bump_rows(layout.text, r"(constexpr int BlockRows = )(\d+)", "BlockRows")
    if rows is None:
        layout.fail("could not find BlockRows")
    else:
        layout.text = layout.text.replace(f"BlockRows = {rows};", f"BlockRows = {rows};   // LUSH_CAVES", 1)
if atlas_py.ok():
    atlas_py.text, rows = bump_rows(atlas_py.text, r"^(BLOCK_ROWS = )(\d+)", "BLOCK_ROWS")
    if rows is None:
        atlas_py.fail("could not find BLOCK_ROWS")
    used = {int(i) for i in re.findall(r"^\s*\((\d+),\s*\"", atlas_py.text, re.M)}
    clash = [tile_start + i for i in range(len(NEW_TILES)) if (tile_start + i) in used]
    if clash:
        atlas_py.fail(f"block atlas cells {clash} are already used in generate_atlas.py, but the TextureTile "
                      f"enum in Chunk.hpp says they are free. The enum and the atlas disagree - send me both.")
    entries = "".join(
        f'    ({tile_start + i}, "{path}", "{label}"),\n' for i, (_n, path, label) in enumerate(NEW_TILES))
    atlas_py.regex(r"(PATCHED_BLOCK_TILES = \()(.*?)(\n\))",
                   lambda m: m.group(1) + m.group(2) + "\n    # LUSH_CAVES: same order as the TextureTile enum\n"
                   + entries.rstrip("\n") + m.group(3), "the PATCHED_BLOCK_TILES tuple", flags=re.S)

# ------------------------------------------------------------------ World.cpp
if world_cpp.ok():
    if re.search(r"^void carveGeodes\(", world_cpp.text, re.M):
        world_cpp.regex(r"^(void carveGeodes\()", lambda m: LUSH_GEN + m.group(1), "carveGeodes()", flags=re.M)
    else:
        world_cpp.regex(r"^(void World::generateChunkData\()", lambda m: LUSH_GEN + m.group(1),
                        "World::generateChunkData()", flags=re.M)
    CALL = ("    if (generatorVersion >= WorldSave::LushCavesGeneratorVersion) {   // LUSH_CAVES\n"
            "        carveLushCaves(chunk, seed, grid, generatorVersion);\n    }\n")
    pattern = (r"(    if \(generatorVersion >= WorldSave::GeodeGeneratorVersion\) \{[^\n]*\n"
               r"        carveGeodes\([^\n]*\n    \}\n)")
    if re.search(pattern, world_cpp.text):
        world_cpp.regex(pattern, lambda m: m.group(1) + CALL, "the carveGeodes call")
    else:
        start = world_cpp.text.find("void World::generateChunkData(")
        gate = "    if (generatorVersion >= WorldSave::PlantGeneratorVersion) {"
        at = world_cpp.text.find(gate, start) if start >= 0 else -1
        if at < 0:
            world_cpp.fail("could not find a place for the carveLushCaves call in generateChunkData()")
        else:
            world_cpp.text = world_cpp.text[:at] + CALL + world_cpp.text[at:]

# ------------------------------------------------------------------ Inventory.cpp
inventory_cpp.regex(r"(bool Inventory::isValidBlock\(Block type\)\s*\{\n)",
                    r"""\g<1>    // LUSH_CAVES
    if (type == Block::MossBlock || type == Block::MossCarpet || type == Block::RootedDirt
        || type == Block::HangingRoots || type == Block::Azalea || type == Block::FloweringAzalea
        || type == Block::AzaleaLeaves || type == Block::FloweringAzaleaLeaves
        || type == Block::SporeBlossom) {
        return true;
    }
""", "Inventory::isValidBlock()")
inventory_cpp.regex(r"(const char\* blockDisplayName\(Block block\)\s*\{\n)",
                    r"""\g<1>    // LUSH_CAVES
    switch (block) {
    case Block::MossBlock: return "Moss Block";
    case Block::MossCarpet: return "Moss Carpet";
    case Block::RootedDirt: return "Rooted Dirt";
    case Block::HangingRoots: return "Hanging Roots";
    case Block::Azalea: return "Azalea";
    case Block::FloweringAzalea: return "Flowering Azalea";
    case Block::AzaleaLeaves: return "Azalea Leaves";
    case Block::FloweringAzaleaLeaves: return "Flowering Azalea Leaves";
    case Block::CaveVines:
    case Block::CaveVinesLit:
    case Block::CaveVinesPlant:
    case Block::CaveVinesPlantLit: return "Cave Vines";
    case Block::SporeBlossom: return "Spore Blossom";
    case Block::BigDripleaf:
    case Block::BigDripleafStem: return "Big Dripleaf";
    case Block::SmallDripleaf:
    case Block::SmallDripleafTop: return "Small Dripleaf";
    default: break;
    }
""", "blockDisplayName()")

# ------------------------------------------------------------------ SoundManager.cpp
sound_cpp.regex(r"(bool soundCategoryForBlock\(Block block, SoundCategory& category\)\s*\{\n)",
                r"""\g<1>    // LUSH_CAVES: grass sounds until moss / azalea / dripleaf sound files exist
    switch (block) {
    case Block::MossBlock:
    case Block::MossCarpet:
    case Block::RootedDirt:
    case Block::HangingRoots:
    case Block::Azalea:
    case Block::FloweringAzalea:
    case Block::AzaleaLeaves:
    case Block::FloweringAzaleaLeaves:
    case Block::CaveVines:
    case Block::CaveVinesLit:
    case Block::CaveVinesPlant:
    case Block::CaveVinesPlantLit:
    case Block::SporeBlossom:
    case Block::BigDripleaf:
    case Block::BigDripleafStem:
    case Block::SmallDripleaf:
    case Block::SmallDripleafTop:
        category = SoundCategory::Grass;
        return true;
    default: break;
    }
""", "soundCategoryForBlock()")

# ------------------------------------------------------------------ Tools.cpp (mining)
tools_cpp.regex(r"(BlockCategory blockCategory\(Block block\)\s*\{\n)",
                r"""\g<1>    // LUSH_CAVES
    if (block == Block::MossBlock || block == Block::MossCarpet
        || block == Block::AzaleaLeaves || block == Block::FloweringAzaleaLeaves) {
        return BlockCategory::Leaves;
    }
    if (block == Block::RootedDirt) return BlockCategory::Soil;
""", "blockCategory()")
tools_cpp.regex(r"(float blockHardness\(Block block\)\s*\{\n)",
                r"""\g<1>    // LUSH_CAVES (plants such as vines and azaleas are already 0 through isPlantBlock)
    if (block == Block::MossBlock || block == Block::MossCarpet || block == Block::BigDripleaf) return 0.1f;
    if (block == Block::AzaleaLeaves || block == Block::FloweringAzaleaLeaves) return 0.2f;
    if (block == Block::RootedDirt) return 0.5f;
""", "blockHardness()")

finish(".before_lush_caves")
print("Next:  python3 generate_atlas.py   (rebuilds the atlas), then rebuild the game and make a NEW world.")
