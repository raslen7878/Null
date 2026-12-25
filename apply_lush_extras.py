#!/usr/bin/env python3
"""apply_lush_extras.py  --  LUSH_EXTRAS

1. A real 3D azalea bush (flowering too): a leafy top part on a thin stem, with the vanilla
   texture regions (azalea_top on top, the upper half of azalea_side on the sides, azalea_plant on
   the stem), instead of two crossed pictures. Adds 3 atlas tiles (azalea_top, flowering_azalea_top,
   azalea_plant), so run generate_atlas.py afterwards.
2. Spore blossoms let tiny green spores drift down (uses your ambient leaf particle, tinted green).
3. Tropical fish live in the lush cave pools (clay floor, 2+ blocks of water, underground), groups
   of up to 8 (pools are that deep in worlds made after apply_lush_finish.py).

Run after apply_lush_caves.py (the spores use apply_lush_phase3.py's hook if it is there):
    python3 apply_lush_extras.py [project_root]
Originals are kept as <file>.before_lush_extras.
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


MARK = "LUSH_EXTRAS"
AZALEA_CODE = r'''// LUSH_EXTRAS: a box inside one block, like addTextureBox, but the top, the bottom and the four
// sides can take different tiles (the azalea has a leafy top and a different side).
static void addTextureBoxTiles(std::vector<float>& vertices, int worldX, int y, int worldZ,
                               float x0, float y0, float z0, float x1, float y1, float z1,
                               TextureTile sideTile, TextureTile topTile, TextureTile bottomTile,
                               float light) {
    constexpr float offsets[6][4][3] = {
        {{0,0,0},{0,1,0},{0,1,1},{0,0,1}},
        {{1,0,1},{1,1,1},{1,1,0},{1,0,0}},
        {{0,1,1},{0,1,0},{1,1,0},{1,1,1}},
        {{0,0,0},{0,0,1},{1,0,1},{1,0,0}},
        {{1,0,0},{1,1,0},{0,1,0},{0,0,0}},
        {{0,0,1},{0,1,1},{1,1,1},{1,0,1}}
    };
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    const float lo[3] = {x0, y0, z0};
    const float hi[3] = {x1, y1, z1};
    for (int face = 0; face < 6; ++face) {
        const TextureTile tile = face == 2 ? topTile : (face == 3 ? bottomTile : sideTile);
        const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
        for (int corner : order) {
            float p[3];
            for (int axis = 0; axis < 3; ++axis) {
                p[axis] = offsets[face][corner][axis] > 0.5f ? hi[axis] : lo[axis];
            }
            float tu = 0.0f;
            float tv = 0.0f;
            switch (face) {
                case 0: tu = p[2];         tv = p[1];         break;
                case 1: tu = 1.0f - p[2];  tv = p[1];         break;
                case 2: tu = p[0];         tv = 1.0f - p[2];  break;
                case 3: tu = p[0];         tv = p[2];         break;
                case 4: tu = 1.0f - p[0];  tv = p[1];         break;
                default: tu = p[0];        tv = p[1];         break;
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

// LUSH_EXTRAS: the azalea as in Minecraft: a leafy 16 x 8 x 16 top on a thin 4 x 8 x 4 stem. The
// side texture shows its upper half on the top part and the stem texture its lower half on the
// stem, exactly the texture regions of the vanilla model.
void Chunk::addAzalea(std::vector<float>& vertices, int worldX, int y, int worldZ, bool flowering,
                      float light) {
    const TextureTile side = flowering ? TextureTile::FloweringAzaleaSide : TextureTile::AzaleaSide;
    const TextureTile top = flowering ? TextureTile::FloweringAzaleaTop : TextureTile::AzaleaTop;
    addTextureBoxTiles(vertices, worldX, y, worldZ, 0.0f, 0.5f, 0.0f, 1.0f, 1.0f, 1.0f,
                       side, top, top, light);
    addTextureBoxTiles(vertices, worldX, y, worldZ, 0.375f, 0.0f, 0.375f, 0.625f, 0.5f, 0.625f,
                       TextureTile::AzaleaPlant, TextureTile::AzaleaPlant, TextureTile::AzaleaPlant,
                       light);
}

'''
FISH_CODE = r'''        // LUSH_EXTRAS: tropical fish in the pools of the lush caves (clay floor, 2 or more blocks of
        // water, underground), in a group of up to 8 like Minecraft.
        lushFishSpawnTimer -= deltaTime;
        if (lushFishSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextLushFishDelay(18.0f, 28.0f);
            lushFishSpawnTimer = nextLushFishDelay(naturalMobSpawnRandom);
            const Vec3 lushPlayer = player.position();
            int nearbyFish = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::Fish) continue;
                const float dx = entity->position.x - lushPlayer.x;
                const float dy = entity->position.y - lushPlayer.y;
                const float dz = entity->position.z - lushPlayer.z;
                if (dx * dx + dz * dz < 48.0f * 48.0f && std::abs(dy) < 40.0f) ++nearbyFish;
            }
            // The top water cell of a lush pool in this column: underground, with 2 or more blocks
            // of water over a clay floor.
            const auto lushPoolTop = [&](int x, int z, int& topY) {
                if (!world.isChunkLoadedAt(x, z)) return false;
                const int surface = world.terrainHeightAt(x, z);
                const int playerY = static_cast<int>(std::floor(lushPlayer.y));
                const int highest = std::min(surface - 4, playerY + 14);
                const int lowest = std::max(2, playerY - 22);
                for (int y = highest; y >= lowest; --y) {
                    Block cell = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, y, z, cell) || !isWaterBlock(cell)) continue;
                    int floorY = y;   // walk down through the water to the floor
                    Block floorBlock = Block::Air;
                    while (floorY >= lowest - 1 && world.tryGetBlockAtWorld(x, floorY, z, floorBlock)
                           && isWaterBlock(floorBlock)) {
                        --floorY;
                    }
                    if (world.tryGetBlockAtWorld(x, floorY, z, floorBlock) && floorBlock == Block::Clay
                        && y - floorY >= 2) {
                        topY = y;
                        return true;
                    }
                    return false;   // water that is not a lush pool
                }
                return false;
            };
            if (nearbyFish < 14) {
                std::uniform_real_distribution<float> lushAngle(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> lushDistance(6.0f, 28.0f);
                std::uniform_int_distribution<int> lushOffset(-2, 2);
                std::uniform_int_distribution<int> lushVariant(
                    static_cast<int>(FishModel::Variant::TropicalA1),
                    static_cast<int>(FishModel::Variant::TropicalB6));
                for (int attempt = 0; attempt < 40; ++attempt) {
                    const float angle = lushAngle(naturalMobSpawnRandom);
                    const float distance = lushDistance(naturalMobSpawnRandom);
                    const int centerX = static_cast<int>(std::floor(lushPlayer.x + std::cos(angle) * distance));
                    const int centerZ = static_cast<int>(std::floor(lushPlayer.z + std::sin(angle) * distance));
                    int centerTop = 0;
                    if (!lushPoolTop(centerX, centerZ, centerTop)) continue;
                    const auto groupVariant = static_cast<FishModel::Variant>(lushVariant(naturalMobSpawnRandom));
                    int spawned = 0;
                    for (int member = 0; member < 24 && spawned < 8; ++member) {
                        const int x = centerX + lushOffset(naturalMobSpawnRandom);
                        const int z = centerZ + lushOffset(naturalMobSpawnRandom);
                        int top = 0;
                        if (!lushPoolTop(x, z, top)) continue;
                        entityManager.spawn(std::make_unique<Fish>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(top - 1) + 0.1f,
                                 static_cast<float>(z) + 0.5f}, groupVariant));
                        ++spawned;
                    }
                    if (spawned > 0) break;
                }
            }
        }
'''
SPORE_CODE = r'''        // LUSH_EXTRAS: spore blossoms let tiny green spores drift down (the blossoms near the player
        // are looked for twice a second, the spores are made every frame).
        {
            static float sporeScanTimer = 0.0f;
            static std::vector<Vec3> sporeBlossoms;
            static std::mt19937 sporeRandom{std::random_device{}()};
            sporeScanTimer -= deltaTime;
            if (sporeScanTimer <= 0.0f) {
                sporeScanTimer = 0.5f;
                sporeBlossoms.clear();
                const Vec3 sporePlayer = player.position();
                const int px = static_cast<int>(std::floor(sporePlayer.x));
                const int py = static_cast<int>(std::floor(sporePlayer.y));
                const int pz = static_cast<int>(std::floor(sporePlayer.z));
                for (int y = py - 8; y <= py + 14 && sporeBlossoms.size() < 24; ++y) {
                    for (int z = pz - 14; z <= pz + 14; ++z) {
                        for (int x = px - 14; x <= px + 14; ++x) {
                            Block cell = Block::Air;
                            if (world.tryGetBlockAtWorld(x, y, z, cell) && cell == Block::SporeBlossom) {
                                sporeBlossoms.push_back(Vec3{static_cast<float>(x), static_cast<float>(y),
                                                             static_cast<float>(z)});
                            }
                        }
                    }
                }
            }
            std::uniform_real_distribution<float> sporeUnit(0.0f, 1.0f);
            for (const Vec3& blossom : sporeBlossoms) {
                if (ambientParticles.particleCount() > 420) break;
                if (sporeUnit(sporeRandom) >= deltaTime * 6.0f) continue;   // about 6 spores a second
                ambientParticles.spawn(AmbientParticleKind::Leaf,
                    Vec3{blossom.x + 0.05f + sporeUnit(sporeRandom) * 0.9f, blossom.y + 0.05f,
                         blossom.z + 0.05f + sporeUnit(sporeRandom) * 0.9f},
                    Vec3{0.0f, -0.4f, 0.0f}, 0.60f, 0.88f, 0.42f,
                    0.04f + sporeUnit(sporeRandom) * 0.03f, 3.0f + sporeUnit(sporeRandom) * 2.0f);
            }
        }
'''
NEW_TILES = [
    ("AzaleaTop", "blocks/azalea_top.png", "Azalea top"),
    ("FloweringAzaleaTop", "blocks/flowering_azalea_top.png", "Flowering azalea top"),
    ("AzaleaPlant", "blocks/azalea_plant.png", "Azalea stem"),
]

chunk_hpp = Patcher("Chunk.hpp")
if not done_marker(chunk_hpp, "LUSH_CAVES"):
    print("Run apply_lush_caves.py first (the lush blocks do not exist yet).")
    sys.exit(1)
if done_marker(chunk_hpp, MARK):
    print("The lush extras are already applied. Nothing to do.")
    sys.exit(0)
chunk_cpp = Patcher("Chunk.cpp")
layout = Patcher("TextureAtlasLayout.hpp")
atlas_py = Patcher("generate_atlas.py")
main_cpp = Patcher("main.cpp")

# ------------------------------------------------------------------ 1. the 3D azalea
old_tiles = chunk_hpp.append_enum(r"enum class TextureTile\b", [(t[0], "") for t in NEW_TILES], "TextureTile")
tile_start = len(old_tiles) if old_tiles else 0
if old_tiles:
    chunk_hpp.text = chunk_hpp.text.replace(
        "    AzaleaTop,\n", "    // LUSH_EXTRAS: block atlas cells " + str(tile_start) + ".." + str(tile_start + 2)
        + "\n    AzaleaTop,\n", 1)
chunk_hpp.regex(r"(    static void addLilyPad\([^;]*;\n)",
                r"\g<1>    static void addAzalea(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
                r"                          bool flowering, float light);   // LUSH_EXTRAS\n",
                "the addLilyPad declaration")
chunk_hpp.regex(r"(if \(block == Block::LilyPad\) \{\n.*?\n[ \t]*continue;\n([ \t]*)\}\n)",
                lambda m: m.group(1)
                + m.group(2) + "if (block == Block::Azalea || block == Block::FloweringAzalea) {   // LUSH_EXTRAS: a real 3D bush\n"
                + m.group(2) + "    addAzalea(vertices, worldX, y, worldZ, block == Block::FloweringAzalea,\n"
                + m.group(2) + "              plantEmission + blockFaceLight(BlockFace::Top,\n"
                + m.group(2) + "                  columnSkyLight[static_cast<std::size_t>(y)]));\n"
                + m.group(2) + "    continue;\n"
                + m.group(2) + "}\n",
                "the lily pad branch of the plant meshing", flags=re.S)
chunk_cpp.regex(r"^(void Chunk::addStonecutter\()", lambda m: AZALEA_CODE + m.group(1),
                "Chunk::addStonecutter()", flags=re.M)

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
                   lambda m: m.group(1) + m.group(2) + "\n    # LUSH_EXTRAS: the 3D azalea\n"
                   + entries.rstrip("\n") + m.group(3), "the PATCHED_BLOCK_TILES tuple", flags=re.S)

# ------------------------------------------------------------------ 2 + 3. spores and fish (main.cpp)
main_cpp.regex(r"(    float nautilusSpawnTimer = 20\.0f;\n)",
               r"\g<1>    float lushFishSpawnTimer = 25.0f;   // LUSH_EXTRAS\n", "the nautilusSpawnTimer declaration")
main_cpp.regex(r"(\n)([ \t]*nautilusSpawnTimer -= deltaTime;\n)",
               lambda m: m.group(1) + FISH_CODE + m.group(2), "the nautilus spawn timer (a place for the fish spawn)")
if main_cpp.ok():
    done = main_cpp.regex(r"(        lushPlants\.update\(world, player\.position\(\), deltaTime\);[^\n]*\n)",
                          lambda m: m.group(1) + SPORE_CODE, "the lushPlants.update call", optional=True)
    if not done:
        main_cpp.regex(r"(        dripstone\.update\(world,[^;]*;\n)", lambda m: m.group(1) + SPORE_CODE,
                       "the dripstone.update call (a place for the spore particles)")
        WARNINGS[:] = [w for w in WARNINGS if "lushPlants.update" not in w]

finish(".before_lush_extras")
print("Now run:  python3 generate_atlas.py  (3 new azalea tiles), rebuild. Tropical fish need the deeper pools "
      "of a world made after apply_lush_finish.py; the 3D azalea and the spores work in every world.")
