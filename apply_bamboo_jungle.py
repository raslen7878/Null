#!/usr/bin/env python3
"""apply_bamboo_jungle.py  --  BAMBOO_JUNGLE

A Bamboo Jungle biome (patches inside the jungles) with real bamboo:
  * 4 new blocks: Bamboo (a thin 3-pixel stalk), BambooSmallLeaves, BambooLargeLeaves (the upper blocks of
    a stalk: stalk + crossed leaf quads) and BambooSapling; 4 atlas tiles, so run generate_atlas.py.
  * the biome (BiomeType::BambooJungle, appended so saved biome IDs stay stable) is a relabel of parts of
    Jungle / Sparse Jungle like your Sparse Jungle: same terrain, jungle colours, trees a bit sparser, podzol
    clumps and dense stands of bamboo 9-16 blocks tall. New generator version (highest + 1).
  * stalks block you like thin poles (Player.cpp, if the plate patch is there), you can pick up bamboo, the
    F3 screen says "Bamboo Jungle", the fog of the jungle applies, the jungle animals spawn.
Textures needed in assets/textures/blocks/: bamboo_stalk.png, bamboo_small_leaves.png,
bamboo_large_leaves.png, bamboo_singleleaf.png (the script checks them and writes nothing if one is missing).
Sounds: bamboo uses the grass sounds until you bring bamboo sounds.

    python3 apply_bamboo_jungle.py [project_root]
Originals are kept as <file>.before_bamboo_jungle.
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


MARK = "BAMBOO_JUNGLE"
STALK_CODE = r'''// BAMBOO_JUNGLE: the bamboo stalk, a 3 x 16 x 3 pixel pole in the middle of the block. Like the vanilla
// model, the sides show the first 3 pixel columns of bamboo_stalk and the top and bottom its 3 x 3
// corner. The leaves of the upper blocks are drawn afterwards as crossed quads (the plant mesher).
void Chunk::addBambooStalk(std::vector<float>& vertices, int worldX, int y, int worldZ, float light) {
    constexpr float offsets[6][4][3] = {
        {{0,0,0},{0,1,0},{0,1,1},{0,0,1}},
        {{1,0,1},{1,1,1},{1,1,0},{1,0,0}},
        {{0,1,1},{0,1,0},{1,1,0},{1,1,1}},
        {{0,0,0},{0,0,1},{1,0,1},{1,0,0}},
        {{1,0,0},{1,1,0},{0,1,0},{0,0,0}},
        {{0,0,1},{0,1,1},{1,1,1},{1,0,1}}
    };
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float lo = 6.5f / 16.0f;
    constexpr float hi = 9.5f / 16.0f;
    constexpr float third = 3.0f / 16.0f;
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(TextureTile::BambooStalk));
    const float low[3] = {lo, 0.0f, lo};
    const float high[3] = {hi, 1.0f, hi};
    for (int face = 0; face < 6; ++face) {
        for (int corner : order) {
            float p[3];
            for (int axis = 0; axis < 3; ++axis) {
                p[axis] = offsets[face][corner][axis] > 0.5f ? high[axis] : low[axis];
            }
            const float acrossX = (p[0] - lo) / (hi - lo);
            const float acrossZ = (p[2] - lo) / (hi - lo);
            float tu = 0.0f;
            float tv = 0.0f;
            switch (face) {
                case 0: tu = acrossZ * third;            tv = p[1];                   break;
                case 1: tu = (1.0f - acrossZ) * third;   tv = p[1];                   break;
                case 2: tu = acrossX * third;            tv = third * (1.0f - acrossZ); break;
                case 3: tu = acrossX * third;            tv = third * acrossZ;        break;
                case 4: tu = (1.0f - acrossX) * third;   tv = p[1];                   break;
                default: tu = acrossX * third;           tv = p[1];                   break;
            }
            vertices.insert(vertices.end(), {
                static_cast<float>(worldX) + p[0],
                static_cast<float>(y) + p[1],
                static_cast<float>(worldZ) + p[2],
                uv.u0 + (uv.u1 - uv.u0) * tu,
                uv.vBottom + (uv.vTop - uv.vBottom) * tv,
                light,
                WhiteTint[corner][0], WhiteTint[corner][1],
                WhiteTint[corner][2], WhiteTint[corner][3]
            });
        }
    }
}

'''
GEN_CODE = r'''// ----- bamboo jungle (BAMBOO_JUNGLE) -----------------------------------------------------------
//
// In the patches of a jungle that are labelled Bamboo Jungle: podzol where the clumps are, and
// dense stands of bamboo 9-16 blocks tall (the top 3 blocks carry leaves). Every column decides on
// its own from (seed, position), so neighbouring chunks agree.
void placeBamboo(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const std::uint64_t clumpSeed = fieldSeed(seed, 311);
    const std::uint64_t stalkSalt = fieldSeed(seed, 312);
    const std::uint64_t heightSalt = fieldSeed(seed, 313);
    const std::uint64_t podzolSalt = fieldSeed(seed, 314);
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const auto& column = grid.at(localX, localZ);
            if (column.biome != BiomeType::BambooJungle) continue;
            const int ground = column.height;
            if (ground <= SeaLevel || ground + 18 >= ChunkHeight) continue;
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            Block surface = chunk.get(localX, ground, localZ);
            if (surface != Block::Grass && surface != Block::Podzol && surface != Block::Dirt
                && surface != Block::CoarseDirt) {
                continue;
            }
            // Clumps: podzol under them, and the bamboo is thickest in their middle.
            const float clump = perlin2(clumpSeed, static_cast<float>(worldX) / 9.0f,
                                        static_cast<float>(worldZ) / 9.0f);
            if (clump > 0.05f && surface == Block::Grass
                && hash01(podzolSalt, worldX, 0, worldZ) < 0.85f) {
                chunk.set(localX, ground, localZ, Block::Podzol);
                surface = Block::Podzol;
            }
            const float chance = clump > 0.0f ? 0.16f + 0.55f * std::min(clump, 0.5f) : 0.03f;
            if (hash01(stalkSalt, worldX, 0, worldZ) >= chance) continue;
            const int wanted = 9 + static_cast<int>(seededHash(heightSalt, worldX, 0, worldZ) % 8U);
            int room = 0;   // free cells above the ground (little plants do not count)
            while (room < wanted) {
                const Block cell = chunk.get(localX, ground + 1 + room, localZ);
                if (cell != Block::Air && !isPlantBlock(cell)) break;
                ++room;
            }
            const int height = std::min(wanted, room);
            if (height < 4) continue;
            for (int i = 0; i < height; ++i) {
                Block cell = Block::Bamboo;
                if (i == height - 1) cell = Block::BambooLargeLeaves;
                else if (i >= height - 3) cell = Block::BambooSmallLeaves;
                chunk.set(localX, ground + 1 + i, localZ, cell);
            }
        }
    }
}

'''
NEW_BLOCKS = [("Bamboo", "BAMBOO_JUNGLE: a bamboo stalk (a thin pole)"),
              ("BambooSmallLeaves", "stalk with small leaves"),
              ("BambooLargeLeaves", "stalk with large leaves (the top)"),
              ("BambooSapling", "")]
NEW_TILES = [
    ("BambooStalk", "blocks/bamboo_stalk.png", "Bamboo stalk"),
    ("BambooSmallLeaves", "blocks/bamboo_small_leaves.png", "Bamboo small leaves"),
    ("BambooLargeLeaves", "blocks/bamboo_large_leaves.png", "Bamboo large leaves"),
    ("BambooSapling", "blocks/bamboo_singleleaf.png", "Bamboo sapling"),
]


def exists(name):
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith("build")]
        if name in files:
            return True
    return False


biome_hpp = Patcher("Biome.hpp")
if done_marker(biome_hpp, MARK):
    print("Bamboo Jungle is already applied. Nothing to do.")
    sys.exit(0)
biome_cpp = Patcher("Biome.cpp")
chunk_hpp = Patcher("Chunk.hpp")
if not done_marker(chunk_hpp, "LUSH_CAVES") and "isPlantBlock" not in chunk_hpp.text:
    chunk_hpp.fail("Chunk.hpp does not look like your project's")
chunk_cpp = Patcher("Chunk.cpp")
world_cpp = Patcher("World.cpp")
world_save = Patcher("WorldSave.hpp")
layout = Patcher("TextureAtlasLayout.hpp")
atlas_py = Patcher("generate_atlas.py")
inventory_cpp = Patcher("Inventory.cpp")
sound_cpp = Patcher("SoundManager.cpp")
main_cpp = Patcher("main.cpp")
spawn_hpp = Patcher("PassiveMobSpawnRules.hpp") if exists("PassiveMobSpawnRules.hpp") else None
player_cpp = Patcher("Player.cpp") if exists("Player.cpp") else None

# ------------------------------------------------------------------ the textures must exist
if atlas_py.ok():
    folder = os.path.dirname(atlas_py.path)
    missing = [t[1] for t in NEW_TILES if not os.path.exists(os.path.join(folder, "textures", t[1]))
               and not os.path.exists(os.path.join(folder, t[1]))]
    if missing:
        atlas_py.fail("these bamboo textures are missing next to generate_atlas.py: " + ", ".join(missing))

# ------------------------------------------------------------------ Biome.hpp / Biome.cpp
count_before = None
if biome_hpp.ok():
    m = re.search(r"enum class BiomeType[^{]*\{(.*?)\};", biome_hpp.text, re.S)
    if m:
        body = re.sub(r"//[^\n]*", "", m.group(1))
        names = [n.strip() for n in body.replace("\n", " ").split(",") if n.strip()]
        count_before = len([n for n in names if "=" not in n])
    biome_hpp.regex(r"([ \t]*)(SnowyTundra\s*=\s*SnowyPlains)",
                    lambda m: f"{m.group(1)}// BAMBOO_JUNGLE: appended to preserve saved biome IDs.\n"
                              f"{m.group(1)}BambooJungle,\n{m.group(1)}{m.group(2)}",
                    "the SnowyTundra alias at the end of BiomeType")

PROFILE = ("        // BAMBOO_JUNGLE: a jungle with sparser big trees; the bamboo comes from World.cpp.\n"
           "        {0.010f, TreeKind::Giant, 0.035f, TreeKind::Oak, 2, 1,\n"
           "            Block::JungleLog, Block::JungleLeaves}")


def add_profile(m):
    body = m.group(2)
    stripped = re.sub(r"//[^\n]*", "", body)
    depth, entries = 0, 0
    for ch in stripped:
        if ch == "{":
            if depth == 0:
                entries += 1
            depth += 1
        elif ch == "}":
            depth -= 1
    if count_before is not None and entries != count_before:
        biome_cpp.fail(f"the profile table has {entries} entries but BiomeType has {count_before}: the table "
                       f"order no longer matches the enum, so a new biome would get the wrong profile")
        return m.group(0)
    body = body.rstrip()
    if not body.endswith(","):
        body += ","
    return m.group(1) + body + "\n" + PROFILE + m.group(3)


biome_cpp.regex(r"(static const BiomeProfile Profiles\[\] = \{)(.*?)(\n    \};)", add_profile,
                "the biome profile table", flags=re.S)

# ------------------------------------------------------------------ Chunk.hpp / Chunk.cpp
chunk_hpp.append_enum(r"enum class Block\b", NEW_BLOCKS, "Block")
chunk_hpp.regex(r"(BlockCount\s*=\s*static_cast<std::size_t>\(Block::)\w+(\)\s*\+\s*1;)",
                r"\g<1>BambooSapling\g<2>", "the BlockCount definition")
old_tiles = chunk_hpp.append_enum(r"enum class TextureTile\b", [(t[0], "") for t in NEW_TILES], "TextureTile")
tile_start = len(old_tiles) if old_tiles else 0
BAMBOO_FN = ("// BAMBOO_JUNGLE: bamboo blocks (a thin stalk, with leaves on the upper ones), drawn as plants.\n"
             "inline bool isBambooBlock(Block block) {\n"
             "    return block >= Block::Bamboo && block <= Block::BambooSapling;\n}\n\n")
chunk_hpp.regex(r"inline bool isPlantBlock\(Block block\) \{\n([ \t]*)return ",
                lambda m: BAMBOO_FN + "inline bool isPlantBlock(Block block) {\n" + m.group(1)
                + "return isBambooBlock(block)\n" + m.group(1) + "    || ", "isPlantBlock()")
chunk_hpp.regex(r"(    static void addLilyPad\([^;]*;\n)",
                r"\g<1>    static void addBambooStalk(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
                r"                               float light);   // BAMBOO_JUNGLE\n", "the addLilyPad declaration")
chunk_hpp.regex(r"(if \(block == Block::LilyPad\) \{\n.*?\n[ \t]*continue;\n([ \t]*)\}\n)",
                lambda m: m.group(1)
                + m.group(2) + "if (block == Block::Bamboo || block == Block::BambooSmallLeaves\n"
                + m.group(2) + "    || block == Block::BambooLargeLeaves) {   // BAMBOO_JUNGLE: the stalk, then the leaves\n"
                + m.group(2) + "    addBambooStalk(vertices, worldX, y, worldZ,\n"
                + m.group(2) + "                   plantEmission + blockFaceLight(BlockFace::Top,\n"
                + m.group(2) + "                       columnSkyLight[static_cast<std::size_t>(y)]));\n"
                + m.group(2) + "    if (block == Block::Bamboo) continue;   // the leaf blocks go on as crossed quads\n"
                + m.group(2) + "}\n",
                "the lily pad branch of the plant meshing", flags=re.S)
chunk_cpp.regex(r"(TextureTile\s+Chunk::textureForBlock\(Block block, int face\)\s*\{\n)",
                lambda m: m.group(1)
                + "    // BAMBOO_JUNGLE\n    switch (block) {\n"
                  "    case Block::Bamboo: return TextureTile::BambooStalk;\n"
                  "    case Block::BambooSmallLeaves: return TextureTile::BambooSmallLeaves;\n"
                  "    case Block::BambooLargeLeaves: return TextureTile::BambooLargeLeaves;\n"
                  "    case Block::BambooSapling: return TextureTile::BambooSapling;\n"
                  "    default: break;\n    }\n",
                "Chunk::textureForBlock()")
chunk_cpp.regex(r"^(void Chunk::addStonecutter\()", lambda m: STALK_CODE + m.group(1),
                "Chunk::addStonecutter()", flags=re.M)

# ------------------------------------------------------------------ atlas
rows_needed = int(math.ceil((tile_start + len(NEW_TILES)) / 6.0))


def bump(text, pattern):
    m = re.search(pattern, text, re.M)
    if not m:
        return text, None
    new = max(int(m.group(2)), rows_needed)
    return text[:m.start(2)] + str(new) + text[m.end(2):], new


if layout.ok():
    layout.text, rows = bump(layout.text, r"(constexpr int BlockRows = )(\d+)")
    if rows is None:
        layout.fail("could not find BlockRows")
if atlas_py.ok():
    atlas_py.text, rows = bump(atlas_py.text, r"^(BLOCK_ROWS = )(\d+)")
    if rows is None:
        atlas_py.fail("could not find BLOCK_ROWS")
    used = {int(i) for i in re.findall(r"^\s*\((\d+),\s*\"", atlas_py.text, re.M)}
    clash = [tile_start + i for i in range(len(NEW_TILES)) if (tile_start + i) in used]
    if clash:
        atlas_py.fail(f"block atlas cells {clash} are already used in generate_atlas.py, but the TextureTile enum "
                      f"in Chunk.hpp says they are free. The enum and the atlas disagree - send me both.")
    entries = "".join(f'    ({tile_start + i}, "{path}", "{label}"),\n' for i, (_n, path, label) in enumerate(NEW_TILES))
    atlas_py.regex(r"(PATCHED_BLOCK_TILES = \()(.*?)(\n\))",
                   lambda m: m.group(1) + m.group(2) + "\n    # BAMBOO_JUNGLE: same order as the TextureTile enum\n"
                   + entries.rstrip("\n") + m.group(3), "the PATCHED_BLOCK_TILES tuple", flags=re.S)

# ------------------------------------------------------------------ WorldSave.hpp + World.cpp
if world_save.ok():
    numbers = [int(n) for n in re.findall(r"static constexpr std::uint32_t \w+ = (\d+);", world_save.text)]
    new_version = max(numbers) + 1 if numbers else 70
    world_save.regex(r"([ \t]*)(static constexpr std::uint32_t )GeneratorVersion\s*=\s*\w+;",
                     lambda m: f"{m.group(1)}{m.group(2)}BambooJungleGeneratorVersion = {new_version}; // BAMBOO_JUNGLE\n"
                               f"{m.group(1)}{m.group(2)}GeneratorVersion = BambooJungleGeneratorVersion;",
                     "the GeneratorVersion constant")
world_cpp.regex(r"([ \t]*if \(openness > 0\.05f\) column\.biome = BiomeType::SparseJungle;\n[ \t]*\}\n)",
                lambda m: m.group(1)
                + "    // BAMBOO_JUNGLE: patches of a jungle where bamboo grows thickly. Only the label changes.\n"
                  "    if (generatorVersion >= WorldSave::BambooJungleGeneratorVersion\n"
                  "        && (column.biome == BiomeType::Jungle || column.biome == BiomeType::SparseJungle)\n"
                  "        && fbm2(fieldSeed(seed, 310), x / 85.0f, z / 85.0f, 2) > 0.10f) {\n"
                  "        column.biome = BiomeType::BambooJungle;\n    }\n",
                "the Sparse Jungle relabel")
world_cpp.regex(r"([ \t]*case BiomeType::Jungle:\s+return (\{[^}]*\});[^\n]*\n)",
                lambda m: m.group(1) + f"    case BiomeType::BambooJungle: return {m.group(2)};   // BAMBOO_JUNGLE: as Jungle\n",
                "the Jungle grass / foliage colours and plant density", expect=None)
world_cpp.regex(r"return biome == BiomeType::Jungle \|\| biome == BiomeType::SparseJungle;",
                "return biome == BiomeType::Jungle || biome == BiomeType::SparseJungle\n"
                "        || biome == BiomeType::BambooJungle;   // BAMBOO_JUNGLE", "isJungleLike()")
world_cpp.regex(r"(biome == BiomeType::Jungle \|\| biome == BiomeType::SparseJungle)(\n[ \t]*\|\| biome == BiomeType::Savanna)",
                r"\g<1> || biome == BiomeType::BambooJungle\g<2>", "isWarmSea()", optional=True)
world_cpp.regex(r"^(void placeJungleBushes\()", lambda m: GEN_CODE + m.group(1), "placeJungleBushes()", flags=re.M)
world_cpp.regex(r"(    placeJungleMelons\(chunk, seed, grid\);\n)",
                lambda m: "    if (generatorVersion >= WorldSave::BambooJungleGeneratorVersion) {   // BAMBOO_JUNGLE\n"
                          "        placeBamboo(chunk, seed, grid);\n    }\n" + m.group(1),
                "the placeJungleMelons call")

# ------------------------------------------------------------------ items, sounds, F3, spawns, collision
inventory_cpp.regex(r"(bool Inventory::isValidBlock\(Block type\)\s*\{\n)",
                    r"\g<1>    if (type == Block::Bamboo) return true;   // BAMBOO_JUNGLE\n", "Inventory::isValidBlock()")
inventory_cpp.regex(r"(const char\* blockDisplayName\(Block block\)\s*\{\n)",
                    r"""\g<1>    // BAMBOO_JUNGLE
    switch (block) {
    case Block::Bamboo:
    case Block::BambooSmallLeaves:
    case Block::BambooLargeLeaves:
    case Block::BambooSapling: return "Bamboo";
    default: break;
    }
""", "blockDisplayName()")
sound_cpp.regex(r"(bool soundCategoryForBlock\(Block block, SoundCategory& category\)\s*\{\n)",
                r"""\g<1>    // BAMBOO_JUNGLE: grass sounds until bamboo sound files exist
    if (block >= Block::Bamboo && block <= Block::BambooSapling) {
        category = SoundCategory::Grass;
        return true;
    }
""", "soundCategoryForBlock()")
main_cpp.regex(r"([ \t]*)(case BiomeType::SparseJungle: biomeName = \"Sparse Jungle\"; break;\n)",
               lambda m: m.group(1) + m.group(2) + m.group(1)
               + "case BiomeType::BambooJungle: biomeName = \"Bamboo Jungle\"; break;   // BAMBOO_JUNGLE\n",
               "the F3 biome names", optional=True)
main_cpp.regex(r"([ \t]*)(case BiomeType::SparseJungle:)(\s+return \{\{0\.93f, 1\.04f, 0\.93f\})",
               lambda m: f"{m.group(1)}case BiomeType::BambooJungle:   // BAMBOO_JUNGLE\n{m.group(1)}{m.group(2)}{m.group(3)}",
               "the jungle fog colours", optional=True)
if spawn_hpp is not None:
    spawn_hpp.regex(r"(\n)([ \t]*)case BiomeType::SparseJungle:\n",
                    lambda m: f"{m.group(1)}{m.group(2)}case BiomeType::SparseJungle:\n"
                              f"{m.group(2)}case BiomeType::BambooJungle:   // BAMBOO_JUNGLE: the jungle animals\n",
                    "the jungle animals in PassiveMobSpawnRules.hpp", expect=None, optional=True)
if player_cpp is not None and "LUSH_PLATE" in player_cpp.text:
    player_cpp.regex(
        r"(int boardBoxesAt\(const World& world, int x, int y, int z, SolidBox\* boxes\) \{\n(?:.*?\n)*?)"
        r"(    if \(!isShapedBlock\(block\)\) return 0;\n)",
        lambda m: m.group(1)
        + "    if (block == Block::Bamboo || block == Block::BambooSmallLeaves\n"
          "        || block == Block::BambooLargeLeaves) {   // BAMBOO_JUNGLE: a thin pole, 3 pixels wide\n"
          "        boxes[0] = {static_cast<float>(x) + 0.40625f, static_cast<float>(x) + 0.59375f,\n"
          "                    static_cast<float>(y), static_cast<float>(y + 1),\n"
          "                    static_cast<float>(z) + 0.40625f, static_cast<float>(z) + 0.59375f};\n"
          "        return 1;\n    }\n" + m.group(2),
        "boardBoxesAt() for the bamboo collision", optional=True)
elif player_cpp is not None:
    WARNINGS.append("Player.cpp: no plate patch there (apply_lush_plate.py), so bamboo has no collision: you walk through it")

finish(".before_bamboo_jungle")
print("Now run:  python3 generate_atlas.py  (4 new bamboo tiles), rebuild, and make a NEW world: Bamboo Jungle "
      "patches appear inside jungles. Use the F9-style biome preview keys of your game to find a jungle.")
