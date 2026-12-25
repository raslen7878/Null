#!/usr/bin/env python3
"""MUSHROOM_FIELDS: adds the Mushroom Fields biome and the Mycelium block (Overworld only).

What you get
  * Block::Mycelium (appended, so saved block ids stay stable) + two tiles, MyceliumTop and
    MyceliumSide (appended at the end of the atlas; loaded at runtime like dried kelp / mud).
  * BiomeType::MushroomFields (appended, no trees).
  * Rare deep-sea islands become Mushroom Fields: mycelium surface, small red/brown mushrooms
    and huge mushrooms (the Dark Forest mushroom code is reused, not duplicated).
  * Generator version bump (new constant MushroomFieldsGeneratorVersion). Older worlds still
    load and keep their old generation; make a NEW world to see the biome.
  * Mycelium behaves like Podzol: shovel/soil tool category, hardness 0.5, grass step sound,
    inventory entry and name "Mycelium".
  * Two original 16x16 textures: assets/textures/blocks/mycelium_top.png / mycelium_side.png.
  * A Biome test line in tests/BiomeTests.cpp.

Files changed (Overworld only): src/Chunk.hpp, src/Chunk.cpp, src/World.cpp, src/WorldSave.hpp,
src/WorldSave.cpp, src/biomes/Biome.hpp, src/biomes/Biome.cpp, src/TextureAtlas.cpp,
src/Tools.cpp, src/Inventory.cpp, src/SoundManager.cpp, src/main.cpp (F3 biome name),
tests/BiomeTests.cpp.  Nether and End are not touched.

Usage (project root):
    python3 apply_mushroom_fields.py --dry-run     check that every edit point is found
    python3 apply_mushroom_fields.py               apply (backups: <file>.before_mushroom_fields)
    python3 apply_mushroom_fields.py --revert      restore the backups, remove the textures
Then re-run CMake so the new PNGs are copied to the build folder, and rebuild:
    cmake -S . -B build && cmake --build build

Nothing is written unless EVERY edit point is found exactly once.
"""
import argparse
import random
import re
import shutil
import struct
import sys
import zlib
from pathlib import Path

MARK = "MUSHROOM_FIELDS"
SUFFIX = ".before_mushroom_fields"
TEXTURES = ("mycelium_top.png", "mycelium_side.png")


class PatchError(Exception):
    pass


def once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise PatchError("%s: expected exactly 1 match, found %d" % (label, n))
    return text.replace(old, new, 1)


# --------------------------------------------------------------------------------------
# Edits (one function per file; each takes and returns the full text)
# --------------------------------------------------------------------------------------

def edit_chunk_hpp(t):
    t = once(t,
        "    WeatheredChiseledCopperBlock, OxidizedChiseledCopperBlock\n};",
        "    WeatheredChiseledCopperBlock, OxidizedChiseledCopperBlock,\n"
        "    // MUSHROOM_FIELDS: appended so saved block ids stay stable.\n"
        "    Mycelium\n};", "Block enum end")
    t = once(t,
        "    WeatheredChiseledCopperBlockTexture, OxidizedChiseledCopperBlockTexture\n};",
        "    WeatheredChiseledCopperBlockTexture, OxidizedChiseledCopperBlockTexture,\n"
        "    // MUSHROOM_FIELDS: loaded from blocks/mycelium_top.png and mycelium_side.png\n"
        "    MyceliumTop, MyceliumSide\n};", "TextureTile enum end")
    return t


def edit_chunk_cpp(t):
    t = once(t,
        "    if (block == Block::CoarseDirt) return TextureTile::CoarseDirt;\n",
        "    if (block == Block::Mycelium) {   // MUSHROOM_FIELDS\n"
        "        if (face == static_cast<int>(BlockFace::Top)) return TextureTile::MyceliumTop;\n"
        "        if (face == static_cast<int>(BlockFace::Bottom)) return TextureTile::Dirt;\n"
        "        return TextureTile::MyceliumSide;\n"
        "    }\n"
        "    if (block == Block::CoarseDirt) return TextureTile::CoarseDirt;\n",
        "Chunk.cpp texture mapping")
    t = once(t,
        "              \"Copper block texture tiles exceed the block atlas\");\n",
        "              \"Copper block texture tiles exceed the block atlas\");\n"
        "static_assert(static_cast<int>(TextureTile::MyceliumSide)   // MUSHROOM_FIELDS\n"
        "                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
        "              \"Mycelium texture tiles exceed the block atlas\");\n",
        "Chunk.cpp static_assert")
    return t


def edit_texture_atlas_cpp(t):
    t = once(t,
        "        static_cast<int>(TextureTile::OxidizedChiseledCopperBlockTexture)\n    };",
        "        static_cast<int>(TextureTile::OxidizedChiseledCopperBlockTexture),\n"
        "        static_cast<int>(TextureTile::MyceliumTop),    // MUSHROOM_FIELDS\n"
        "        static_cast<int>(TextureTile::MyceliumSide)\n    };", "atlas tiles list")
    t = once(t,
        "\"weathered_chiseled_copper.png\", \"oxidized_chiseled_copper.png\"};",
        "\"weathered_chiseled_copper.png\", \"oxidized_chiseled_copper.png\",\n"
        "                           \"mycelium_top.png\", \"mycelium_side.png\"};",
        "atlas names list")
    return t


def edit_biome_hpp(t):
    return once(t,
        "                       SparseJungle,\n                       SnowyTundra = SnowyPlains };",
        "                       SparseJungle,\n"
        "                       // MUSHROOM_FIELDS: appended, order = profile table.\n"
        "                       MushroomFields,\n"
        "                       SnowyTundra = SnowyPlains };", "BiomeType enum")


def edit_biome_cpp(t):
    return once(t,
        "        {0.010f, TreeKind::Oak, 0.0f, TreeKind::None, 1, 1,\n"
        "            Block::JungleLog, Block::JungleLeaves}\n    };\n    return Profiles[",
        "        {0.010f, TreeKind::Oak, 0.0f, TreeKind::None, 1, 1,\n"
        "            Block::JungleLog, Block::JungleLeaves},\n"
        "        // MUSHROOM_FIELDS: mycelium islands, no trees (huge mushrooms come from World.cpp)\n"
        "        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1,\n"
        "            Block::Wood, Block::Leaves}\n    };\n    return Profiles[",
        "Biome profile table end")


def edit_tools_cpp(t):
    t = once(t,
        "        || block == Block::MudBlock) {   // SEA_FLOOR\n        return BlockCategory::Soil;",
        "        || block == Block::MudBlock   // SEA_FLOOR\n"
        "        || block == Block::Mycelium) {   // MUSHROOM_FIELDS\n        return BlockCategory::Soil;",
        "Tools soil category")
    t = once(t,
        "    case Block::CoarseDirt:\n    case Block::Podzol:\n    case Block::Farmland:",
        "    case Block::CoarseDirt:\n    case Block::Podzol:\n    case Block::Mycelium:   // MUSHROOM_FIELDS\n"
        "    case Block::Farmland:", "Tools hardness")
    return t


def edit_inventory_cpp(t):
    t = once(t,
        "        || type == Block::MudBlock\n",
        "        || type == Block::MudBlock\n        || type == Block::Mycelium   // MUSHROOM_FIELDS\n",
        "Inventory block list")
    t = once(t,
        "    case Block::Podzol: return \"Podzol\";\n",
        "    case Block::Podzol: return \"Podzol\";\n    case Block::Mycelium: return \"Mycelium\";   // MUSHROOM_FIELDS\n",
        "Inventory name")
    return t


def edit_sound_cpp(t):
    return once(t,
        "    case Block::CoarseDirt:\n    case Block::Podzol:\n    case Block::SpruceLeaves:",
        "    case Block::CoarseDirt:\n    case Block::Podzol:\n    case Block::Mycelium:   // MUSHROOM_FIELDS\n"
        "    case Block::SpruceLeaves:", "Sound grass group")


def edit_main_cpp(t):
    return once(t,
        "                    case BiomeType::SparseJungle: biomeName = \"Sparse Jungle\"; break;\n",
        "                    case BiomeType::SparseJungle: biomeName = \"Sparse Jungle\"; break;\n"
        "                    case BiomeType::MushroomFields: biomeName = \"Mushroom Fields\"; break;   // MUSHROOM_FIELDS\n",
        "F3 biome name")


def edit_biome_tests(t):
    return once(t,
        "    return passed ? 0 : 1;\n}",
        "    // MUSHROOM_FIELDS\n"
        "    passed &= expect(selectBiomeTree(BiomeType::MushroomFields, Block::Mycelium, 0.0f)\n"
        "                         == TreeKind::None\n"
        "                     && selectBiomeTree(BiomeType::MushroomFields, Block::Grass, 0.0f)\n"
        "                         == TreeKind::None\n"
        "                     && biomeProfile(BiomeType::MushroomFields).primaryTreeChance == 0.0f,\n"
        "                     \"mushroom fields never grow trees\");\n"
        "    return passed ? 0 : 1;\n}", "BiomeTests end")


def edit_world_cpp(t):
    # 1. a per-column weight that survives the ocean block
    t = once(t,
        "    float oceanDepth = 0.0f;    // 0 = shallow shelf, 1 = deepest basin\n",
        "    float oceanDepth = 0.0f;    // 0 = shallow shelf, 1 = deepest basin\n"
        "    float mushroomIslandWeight = 0.0f;   // MUSHROOM_FIELDS: 0 = not a mushroom island\n",
        "World mushroomIslandWeight")
    # 2. which deep-sea islands become Mushroom Fields
    t = once(t,
        "        floorHeight = lerp(floorHeight, static_cast<float>(SeaLevel) + 5.0f + detail * 2.0f, island);\n",
        "        floorHeight = lerp(floorHeight, static_cast<float>(SeaLevel) + 5.0f + detail * 2.0f, island);\n"
        "        // MUSHROOM_FIELDS: a slow noise (240 blocks) picks WHOLE islands, so an island is\n"
        "        // either Mushroom Fields or ordinary. Raise PickStart/PickFull for rarer ones.\n"
        "        if (generatorVersion >= WorldSave::MushroomFieldsGeneratorVersion) {\n"
        "            constexpr float PickStart = 0.05f;\n"
        "            constexpr float PickFull = 0.20f;\n"
        "            mushroomIslandWeight = island * smoothStep(PickStart, PickFull,\n"
        "                perlin2(fieldSeed(seed, 256), x / 240.0f, z / 240.0f));\n"
        "        }\n", "World island pick")
    # 3. soft ground with a dirt layer below it
    t = once(t,
        "bool isEarthSurface(Block top) {\n    return top == Block::SnowyGrass || top == Block::Podzol\n"
        "        || top == Block::CoarseDirt;\n}",
        "bool isEarthSurface(Block top) {\n    return top == Block::SnowyGrass || top == Block::Podzol\n"
        "        || top == Block::CoarseDirt\n        || top == Block::Mycelium;   // MUSHROOM_FIELDS\n}",
        "World isEarthSurface")
    # 4. label + surface (after the shore relabelling, so it wins over Beach/Ocean)
    t = once(t,
        "    return column;\n}\n\n// Columns of one chunk plus a 4-block margin",
        "    // MUSHROOM_FIELDS: the island picked above becomes a Mushroom Fields biome. Only the\n"
        "    // label and the surface block change; the island keeps its own shape and its sand\n"
        "    // beach ring at sea level.\n"
        "    if (generatorVersion >= WorldSave::MushroomFieldsGeneratorVersion\n"
        "        && mushroomIslandWeight > 0.5f) {\n"
        "        column.biome = BiomeType::MushroomFields;\n"
        "        if (static_cast<float>(column.height - Depth) >= static_cast<float>(SeaLevel) + 1.5f) {\n"
        "            column.top = Block::Mycelium;\n"
        "        }\n"
        "    }\n"
        "    return column;\n}\n\n// Columns of one chunk plus a 4-block margin", "World biome override")
    # 5. small mushrooms on the mycelium (same loop as the swamp mushrooms)
    t = once(t,
        "            // SWAMP_BIOME: mushrooms on the dim swamp floor.\n",
        "            // MUSHROOM_FIELDS: small mushrooms dot the mycelium.\n"
        "            if (column.biome == BiomeType::MushroomFields && column.top == Block::Mycelium) {\n"
        "                const float fieldRoll = coordinateRandom(seed, worldX, worldZ, 258);\n"
        "                if (fieldRoll < 0.06f) {\n"
        "                    chunk.set(x, y, z, fieldRoll < 0.03f\n"
        "                        ? Block::BrownMushroom : Block::RedMushroom);\n"
        "                    continue;\n"
        "                }\n"
        "            }\n"
        "            // SWAMP_BIOME: mushrooms on the dim swamp floor.\n", "World small mushrooms")
    # 6. huge mushrooms: parameterise the Dark Forest code instead of copying it
    t = once(t,
        "void placeDarkForestMushrooms(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {\n"
        "    constexpr std::uint64_t HugeMushroomSalt = 123;\n",
        "// MUSHROOM_FIELDS: biome/ground/chance/salt are parameters now (defaults = Dark Forest),\n"
        "// so Mushroom Fields reuses this code.\n"
        "void placeDarkForestMushrooms(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
        "                              BiomeType biome = BiomeType::DarkForest,\n"
        "                              Block ground = Block::Grass, float chance = 0.0045f,\n"
        "                              std::uint64_t HugeMushroomSalt = 123) {\n",
        "World huge mushroom signature")
    t = once(t,
        "            if (column.biome != BiomeType::DarkForest || column.top != Block::Grass) continue;\n",
        "            if (column.biome != biome || column.top != ground) continue;\n",
        "World huge mushroom filter")
    t = once(t,
        "HugeMushroomSalt) >= 0.0045f) continue;",
        "HugeMushroomSalt) >= chance) continue;", "World huge mushroom chance")
    t = once(t,
        "        { profile::Timer timer(profile::Plants); placeDarkForestMushrooms(chunk, seed, grid); }\n",
        "        { profile::Timer timer(profile::Plants); placeDarkForestMushrooms(chunk, seed, grid); }\n"
        "        if (generatorVersion >= WorldSave::MushroomFieldsGeneratorVersion) {   // MUSHROOM_FIELDS\n"
        "            profile::Timer timer(profile::Plants);\n"
        "            placeDarkForestMushrooms(chunk, seed, grid, BiomeType::MushroomFields,\n"
        "                                     Block::Mycelium, 0.010f, 131);\n"
        "        }\n", "World huge mushroom call")
    # 7. explicit cases (avoids -Wswitch warnings; mycelium itself is never tinted)
    t = once(t,
        "Rgb biomeGrassTint(BiomeType biome) {\n    switch (biome) {\n",
        "Rgb biomeGrassTint(BiomeType biome) {\n    switch (biome) {\n"
        "    case BiomeType::MushroomFields: return {0.33f, 0.79f, 0.25f};   // MUSHROOM_FIELDS #55C93F\n",
        "World grass tint case")
    t = once(t,
        "Rgb biomeFoliageTint(BiomeType biome) {\n    switch (biome) {\n",
        "Rgb biomeFoliageTint(BiomeType biome) {\n    switch (biome) {\n"
        "    case BiomeType::MushroomFields: return {0.17f, 0.73f, 0.06f};   // MUSHROOM_FIELDS #2BBB0F\n",
        "World foliage tint case")
    t = once(t,
        "PlantDensity plantDensity(BiomeType biome) {\n    switch (biome) {\n",
        "PlantDensity plantDensity(BiomeType biome) {\n    switch (biome) {\n"
        "    case BiomeType::MushroomFields: return {0.0f, 0.0f, 0.0f, 0.0f};   // MUSHROOM_FIELDS\n",
        "World plant density case")
    return t


def _versions(hpp):
    """name -> value of every '<Name>GeneratorVersion = <number>;' constant in WorldSave.hpp"""
    out = {}
    for m in re.finditer(r"static constexpr std::uint32_t (\w+GeneratorVersion) = (\d+);", hpp):
        out[m.group(1)] = int(m.group(2))
    return out


def edit_worldsave_hpp(t):
    versions = _versions(t)
    if not versions:
        raise PatchError("WorldSave.hpp: no generator version constants found")
    new_value = max(versions.values()) + 1
    current = re.search(r"static constexpr std::uint32_t GeneratorVersion = (\w+);", t)
    if not current:
        raise PatchError("WorldSave.hpp: 'GeneratorVersion = <name>;' not found")
    line = current.group(0)
    if t.count(line) != 1:
        raise PatchError("WorldSave.hpp: GeneratorVersion line is not unique")
    t = t.replace(line,
        "static constexpr std::uint32_t MushroomFieldsGeneratorVersion = %d; // MUSHROOM_FIELDS\n"
        "    static constexpr std::uint32_t GeneratorVersion = MushroomFieldsGeneratorVersion;" % new_value, 1)
    return t


def edit_worldsave_cpp_factory(hpp_text):
    """Needs the ORIGINAL WorldSave.hpp to know which versions must stay loadable."""
    versions = _versions(hpp_text)
    current = re.search(r"static constexpr std::uint32_t GeneratorVersion = (\w+);", hpp_text).group(1)

    def edit(t):
        # 1. block id limit
        m = re.search(r"static_cast<std::uint8_t>\(Block::\w+\);", t)
        if not m or t.count(m.group(0)) != 1:
            raise PatchError("WorldSave.cpp: MaximumBlockId line not found")
        t = t.replace(m.group(0), "static_cast<std::uint8_t>(Block::Mycelium);   // MUSHROOM_FIELDS", 1)
        # 2. versions that were current (or planned) before this change must still load
        keep = [name for name, value in sorted(versions.items(), key=lambda kv: kv[1])
                if value >= 45 and ("WorldSave::" + name) not in t]
        if ("WorldSave::" + current) not in t and current not in keep:
            keep.append(current)
        anchor = "                && generator != GeneratorVersion)"
        add = "".join("                && generator != WorldSave::%s   // MUSHROOM_FIELDS: older worlds keep loading\n"
                      % name for name in keep)
        return once(t, anchor, add + anchor, "WorldSave.cpp version whitelist")
    return edit


EDITS = [
    ("src/Chunk.hpp", edit_chunk_hpp),
    ("src/Chunk.cpp", edit_chunk_cpp),
    ("src/TextureAtlas.cpp", edit_texture_atlas_cpp),
    ("src/biomes/Biome.hpp", edit_biome_hpp),
    ("src/biomes/Biome.cpp", edit_biome_cpp),
    ("src/Tools.cpp", edit_tools_cpp),
    ("src/Inventory.cpp", edit_inventory_cpp),
    ("src/SoundManager.cpp", edit_sound_cpp),
    ("src/main.cpp", edit_main_cpp),
    ("tests/BiomeTests.cpp", edit_biome_tests),
    ("src/World.cpp", edit_world_cpp),
    ("src/WorldSave.hpp", edit_worldsave_hpp),
    # src/WorldSave.cpp is added in plan() because it depends on the original WorldSave.hpp
]


# --------------------------------------------------------------------------------------
# Textures (original pixel art, generated here; no external files needed)
# --------------------------------------------------------------------------------------

def _png(width, height, rows):
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xffffffff)
    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def _mycelium_pixel(rng):
    palette = [(112, 98, 122)] * 5 + [(103, 90, 113)] * 4 + [(121, 108, 131)] * 3 + [(94, 82, 104)] * 2
    roll = rng.random()
    if roll < 0.07:
        return (150, 138, 160)       # pale spore speck
    if roll < 0.12:
        return (78, 68, 88)          # dark pocket
    return rng.choice(palette)


def make_top():
    rng = random.Random(0x4D59434C)
    grid = [[_mycelium_pixel(rng) for _ in range(16)] for _ in range(16)]
    for _ in range(14):              # a few 2x1 clumps so it is not pure noise
        x, y = rng.randrange(15), rng.randrange(16)
        grid[y][x + 1] = grid[y][x]
    return grid


def _dirt_pixel(rng):
    palette = [(134, 96, 67)] * 5 + [(121, 85, 58)] * 3 + [(150, 108, 74)] * 2 + [(107, 75, 51)] * 2
    return rng.choice(palette)


def make_side(dirt_path):
    rng = random.Random(0x4D594353)
    grid = None
    try:                             # use the project's own dirt texture when Pillow is around
        from PIL import Image
        image = Image.open(dirt_path).convert("RGBA")
        if image.size == (16, 16):
            pixels = image.load()
            grid = [[pixels[x, y][:3] for x in range(16)] for y in range(16)]
    except Exception:
        grid = None
    if grid is None:
        grid = [[_dirt_pixel(rng) for _ in range(16)] for _ in range(16)]
    for x in range(16):              # ragged mycelium fringe along the top
        depth = 3 + rng.choice((0, 1, 1, 2))
        for y in range(depth):
            colour = _mycelium_pixel(rng)
            if y == depth - 1:       # darker rim, like the shaded edge of the cap
                colour = tuple(int(c * 0.82) for c in colour)
            grid[y][x] = colour
    return grid


def texture_bytes(root):
    dirt = root / "assets" / "textures" / "blocks" / "dirt.png"
    out = {}
    for name, grid in (("mycelium_top.png", make_top()), ("mycelium_side.png", make_side(dirt))):
        rows = [[v for px in row for v in (px[0], px[1], px[2], 255)] for row in grid]
        out[name] = _png(16, 16, rows)
    return out


# --------------------------------------------------------------------------------------

def find_root():
    for candidate in (Path.cwd(), Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent):
        if (candidate / "src" / "Chunk.hpp").exists():
            return candidate
    sys.exit("Run from the project root (src/Chunk.hpp not found).")


def plan(root):
    """Returns [(path, old_text, new_text)] or raises PatchError. Writes nothing."""
    jobs = []
    originals = {}
    for rel, fn in EDITS:
        path = root / rel
        if not path.exists():
            raise PatchError("%s not found" % rel)
        old = path.read_text(encoding="utf-8")
        originals[rel] = old
        if MARK in old:
            continue                 # already applied to this file
        try:
            jobs.append((path, old, fn(old)))
        except PatchError as error:
            raise PatchError("%s -> %s" % (rel, error))
    save_cpp = root / "src" / "WorldSave.cpp"
    if not save_cpp.exists():
        raise PatchError("src/WorldSave.cpp not found")
    old = save_cpp.read_text(encoding="utf-8")
    if MARK not in old:
        if MARK in originals["src/WorldSave.hpp"]:
            raise PatchError("WorldSave.hpp is patched but WorldSave.cpp is not; use --revert first")
        try:
            jobs.append((save_cpp, old, edit_worldsave_cpp_factory(originals["src/WorldSave.hpp"])(old)))
        except PatchError as error:
            raise PatchError("src/WorldSave.cpp -> %s" % error)
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()
    root = find_root()
    rels = [rel for rel, _ in EDITS] + ["src/WorldSave.cpp"]

    if args.revert:
        restored = 0
        for rel in rels:
            path = root / rel
            backup = path.with_name(path.name + SUFFIX)
            if backup.exists():
                shutil.copy2(backup, path)
                backup.unlink()
                restored += 1
                print("restored", rel)
        for name in TEXTURES:
            for base in (root / "assets" / "textures" / "blocks", root / "build" / "assets" / "textures" / "blocks"):
                if (base / name).exists():
                    (base / name).unlink()
                    print("removed", (base / name).relative_to(root))
        print("revert done (%d files restored)" % restored)
        return 0

    try:
        jobs = plan(root)
    except PatchError as error:
        print("ERROR: %s\nNothing was written." % error)
        return 1
    if not jobs and all((root / "assets" / "textures" / "blocks" / n).exists() for n in TEXTURES):
        print("Already applied, nothing to do.")
        return 0
    if args.dry_run:
        print("All %d edit points were found exactly once. Nothing was written." % len(jobs))
        return 0

    for path, old, new in jobs:
        backup = path.with_name(path.name + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(new, encoding="utf-8")
        print("patched", path.relative_to(root))

    textures = texture_bytes(root)
    targets = [root / "assets" / "textures" / "blocks"]
    if (root / "build" / "assets" / "textures" / "blocks").is_dir():
        targets.append(root / "build" / "assets" / "textures" / "blocks")
    for base in targets:
        base.mkdir(parents=True, exist_ok=True)
        for name, data in textures.items():
            (base / name).write_bytes(data)
            print("wrote", (base / name).relative_to(root))
    print("\nDone. Re-run CMake so the PNGs reach the build folder, then rebuild:")
    print("    cmake -S . -B build && cmake --build build")
    print("Mushroom Fields only appears in a NEW world (older worlds keep their generator).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
