#!/usr/bin/env python3
"""Nether Soul Sand Valley fossils: bone-block skeletons half-buried in the valley floor.

Run from the project root (the folder that contains nether/, structers/ and tests/):

    python3 apply_nether_fossils.py            # apply
    python3 apply_nether_fossils.py --restore  # undo, using the .before_nether_fossils backups

What it changes
  nether/NetherChunk.hpp        new blocks: BoneBlock (axis y), BoneBlockX, BoneBlockZ
  nether/NetherTextureAtlas.hpp 2 new tiles (bone block side / top) and per-face textures:
                                the two end faces of the bone's axis use the top texture
  nether/generate_atlas.py      the 2 new textures
  nether/CMakeLists.txt         atlas depends on the new textures (skipped with a note if
                                the file differs from what this script expects)
  nether/NetherWorld.cpp        growFossils(): at most one fossil per 40x40 area, only in
                                Soul Sand Valleys, buried 2 blocks deep, one of 4 rotations;
                                decided from world coordinates only, so a fossil that crosses a
                                chunk border is identical in both chunks
  tests/NetherWorldTests.cpp    bone block tests + "fossils exist in the valleys" test
New file
  nether/NetherFossilData.hpp   generated here from structers/nether/fossil*.nbt (no CMake change
                                needed: it is only included by NetherWorld.cpp)

Only bone_block is used from the .nbt files (any other block, e.g. coal_ore, is skipped and
listed in the output). Textures are looked up in nether/assets/textures/block/
(bone_block_side.png, bone_block_top.png) or copied from nether/assets/textures/.
Every changed file is first copied to <file>.before_nether_fossils.
"""

import gzip
import shutil
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUFFIX = ".before_nether_fossils"
TEXTURE_DIR = ROOT / "nether" / "assets" / "textures" / "block"
TEXTURE_PARENT = ROOT / "nether" / "assets" / "textures"
TEXTURES = ("bone_block_side.png", "bone_block_top.png")
NBT_DIR = ROOT / "structers" / "nether"
NEW_FILE = "nether/NetherFossilData.hpp"


# ---- a small NBT reader (same as tools/convert_end_city.py) ---------------------------

class Reader:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def unpack(self, fmt):
        size = struct.calcsize(fmt)
        value = struct.unpack_from(fmt, self.data, self.pos)[0]
        self.pos += size
        return value

    def string(self):
        length = self.unpack(">H")
        value = self.data[self.pos:self.pos + length].decode("utf-8", "replace")
        self.pos += length
        return value


def read_payload(r, tag):
    if tag == 1: return r.unpack(">b")
    if tag == 2: return r.unpack(">h")
    if tag == 3: return r.unpack(">i")
    if tag == 4: return r.unpack(">q")
    if tag == 5: return r.unpack(">f")
    if tag == 6: return r.unpack(">d")
    if tag == 7:
        n = r.unpack(">i")
        value = list(r.data[r.pos:r.pos + n])
        r.pos += n
        return value
    if tag == 8: return r.string()
    if tag == 9:
        inner = r.unpack(">b")
        return [read_payload(r, inner) for _ in range(r.unpack(">i"))]
    if tag == 10:
        result = {}
        while True:
            inner = r.unpack(">b")
            if inner == 0:
                return result
            name = r.string()
            result[name] = read_payload(r, inner)
    if tag == 11: return [r.unpack(">i") for _ in range(r.unpack(">i"))]
    if tag == 12: return [r.unpack(">q") for _ in range(r.unpack(">i"))]
    raise ValueError(f"unknown NBT tag {tag}")


def load_nbt(path):
    raw = Path(path).read_bytes()
    data = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    r = Reader(data)
    tag = r.unpack(">b")
    r.string()
    return read_payload(r, tag)


# ---- fossil conversion -----------------------------------------------------------------

AXIS_CODE = {"y": 1, "x": 2, "z": 3}   # 0 = leave the world alone


def convert_fossil(path, skipped):
    data = load_nbt(path)
    sx, sy, sz = data["size"]
    palette = data["palette"]
    codes = []
    for entry in palette:
        name = (entry.get("id") or entry.get("Name") or "").replace("minecraft:", "")
        props = entry.get("properties") or entry.get("Properties") or {}
        if name == "bone_block":
            codes.append(AXIS_CODE.get(props.get("axis", "y"), 1))
        else:
            codes.append(0)
            if name not in ("air", "structure_block", "structure_void"):
                skipped.add(name)
    cells = [0] * (sx * sy * sz)
    for block in data["blocks"]:
        x, y, z = block["pos"]
        cells[(y * sz + z) * sx + x] = codes[block["state"]]
    return Path(path).stem, (sx, sy, sz), cells


def build_fossil_header():
    files = sorted(NBT_DIR.glob("fossil*.nbt"))
    if not files:
        fail(f"no fossil*.nbt files in {NBT_DIR.relative_to(ROOT)}")
    skipped = set()
    pieces = [convert_fossil(path, skipped) for path in files]
    pieces = [p for p in pieces if any(p[2])]
    if not pieces:
        fail("the fossil files contain no bone_block")
    lines = [
        "#pragma once",
        "",
        "// Generated by apply_nether_fossils.py from structers/nether/fossil*.nbt. Do not edit.",
        "// Cell codes: 0 = leave the world alone, 1 = bone block (axis y), 2 = axis x, 3 = axis z.",
        "// Index of a cell = (y * sizeZ + z) * sizeX + x.",
        "",
        "namespace nether {",
        "",
        "struct FossilPiece {",
        "    int sizeX;",
        "    int sizeY;",
        "    int sizeZ;",
        "    const unsigned char* cells;",
        "};",
        "",
    ]
    for index, (name, size, cells) in enumerate(pieces):
        lines.append(f"// {name}: {size[0]} x {size[1]} x {size[2]}")
        lines.append(f"inline constexpr unsigned char kFossil{index}Cells[] = {{")
        for start in range(0, len(cells), 40):
            lines.append("    " + ",".join(str(c) for c in cells[start:start + 40]) + ",")
        lines.append("};")
        lines.append("")
    lines.append("inline constexpr FossilPiece kFossils[] = {")
    for index, (name, size, cells) in enumerate(pieces):
        lines.append("    {%d, %d, %d, kFossil%dCells}," % (size[0], size[1], size[2], index))
    lines.append("};")
    lines.append(f"inline constexpr int kFossilCount = {len(pieces)};")
    extent = max(max(size[0], size[2]) for _, size, _ in pieces)
    lines.append(f"inline constexpr int kFossilMaxExtent = {extent};")
    lines += ["", "}", ""]
    summary = ", ".join(
        f"{n} ({s[0]}x{s[1]}x{s[2]}, {sum(1 for c in cells if c)} bones)" for n, s, cells in pieces)
    return "\n".join(lines), summary, skipped


# ---- patches ---------------------------------------------------------------------------

PATCHES = {
    'nether/NetherChunk.hpp': [
        (r'''    MagmaBlock,
    NetherBricks
};''',
         r'''    MagmaBlock,
    NetherBricks,
    BoneBlock,   // axis along y: end faces on top and bottom
    BoneBlockX,  // axis along x
    BoneBlockZ   // axis along z
};'''),
    ],
    'nether/NetherTextureAtlas.hpp': [
        (r'''    NetherBricks,
    DestroyStage0,''',
         r'''    NetherBricks,
    BoneBlockSide,
    BoneBlockTop,
    DestroyStage0,'''),
        (r'''    case Block::NetherBricks: return TextureTile::NetherBricks;
''',
         r'''    case Block::NetherBricks: return TextureTile::NetherBricks;
    case Block::BoneBlock:
    case Block::BoneBlockX:
    case Block::BoneBlockZ: return TextureTile::BoneBlockSide;
'''),
        (r'''    if (block == Block::AncientDebris && topOrBottom) return TextureTile::AncientDebrisTop;
''',
         r'''    if (block == Block::AncientDebris && topOrBottom) return TextureTile::AncientDebrisTop;
    // Bone blocks: the two end faces of the bone's axis show the top texture.
    if (block == Block::BoneBlock && topOrBottom) return TextureTile::BoneBlockTop;
    if (block == Block::BoneBlockX && (face == 0 || face == 1)) return TextureTile::BoneBlockTop;
    if (block == Block::BoneBlockZ && (face == 4 || face == 5)) return TextureTile::BoneBlockTop;
'''),
    ],
    'nether/generate_atlas.py': [
        (r'''    ("block/nether_bricks.png", "Nether bricks"),
''',
         r'''    ("block/nether_bricks.png", "Nether bricks"),
    ("block/bone_block_side.png", "Bone block side"),
    ("block/bone_block_top.png", "Bone block top (axis end)"),
'''),
    ],
    'nether/NetherWorld.cpp': [
        (r'''#include "NetherFortress.hpp"
''',
         r'''#include "NetherFortress.hpp"
#include "NetherFossilData.hpp"
'''),
        (r'''// Ground cover on warped nylium: roots, sprouts, fungi and twisting vines.
''',
         r'''// ---------------------------------------------------------------------------
// Soul Sand Valley fossils
// ---------------------------------------------------------------------------

constexpr int FossilCell = 40;  // at most one fossil per 40x40 area

Block fossilBlock(unsigned char code, bool swapAxes) {
    switch (code) {
    case 1: return Block::BoneBlock;
    case 2: return swapAxes ? Block::BoneBlockZ : Block::BoneBlockX;
    case 3: return swapAxes ? Block::BoneBlockX : Block::BoneBlockZ;
    default: return Block::Air;
    }
}

bool fossilCanReplace(Block block) {
    return block == Block::Air || block == Block::Netherrack
        || block == Block::SoulSand || block == Block::SoulSoil;
}

// Bone-block fossils half-buried in the Soul Sand Valley floor. Like the huge
// fungi, a fossil is decided from world coordinates only (cell hash, centre
// column, surface height), so a fossil that crosses a chunk border is the same
// in both chunks. Each chunk places just the blocks that fall inside it.
void growFossils(Chunk& chunk, std::uint64_t seed) {
    if (kFossilCount == 0) return;
    const int originX = chunk.chunkX() * Chunk::Size;
    const int originZ = chunk.chunkZ() * Chunk::Size;
    const int reach = kFossilMaxExtent;
    const int firstCellX = floorDivide(originX - reach, FossilCell);
    const int lastCellX = floorDivide(originX + Chunk::Size + reach, FossilCell);
    const int firstCellZ = floorDivide(originZ - reach, FossilCell);
    const int lastCellZ = floorDivide(originZ + Chunk::Size + reach, FossilCell);
    for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
        for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
            const std::uint32_t cell = blockHash(seed + 0xf055ULL, cellX, 11, cellZ);
            if (cell % 100U >= 35U) continue;  // not every cell has a fossil
            const int centerX = cellX * FossilCell
                + static_cast<int>((cell >> 8U) % static_cast<std::uint32_t>(FossilCell));
            const int centerZ = cellZ * FossilCell
                + static_cast<int>((cell >> 16U) % static_cast<std::uint32_t>(FossilCell));
            if (centerX < originX - reach || centerX >= originX + Chunk::Size + reach
                || centerZ < originZ - reach || centerZ >= originZ + Chunk::Size + reach) {
                continue;
            }
            if (World::biomeAt(centerX, centerZ, seed) != Biome::SoulSandValley) continue;
            const int surface = standingSurface(seed, centerX, centerZ, 4);
            if (surface < 0) continue;

            const FossilPiece& piece =
                kFossils[(cell >> 4U) % static_cast<std::uint32_t>(kFossilCount)];
            const int rotation = static_cast<int>((cell >> 26U) % 4U);
            const bool swapAxes = rotation % 2 == 1;
            const int rotatedSizeX = swapAxes ? piece.sizeZ : piece.sizeX;
            const int rotatedSizeZ = swapAxes ? piece.sizeX : piece.sizeZ;
            const int baseY = surface - 2;  // buried two blocks deep
            if (baseY < 1 || baseY + piece.sizeY >= Chunk::Height - 2) continue;

            for (int y = 0; y < piece.sizeY; ++y) {
                for (int z = 0; z < piece.sizeZ; ++z) {
                    for (int x = 0; x < piece.sizeX; ++x) {
                        const unsigned char code =
                            piece.cells[(y * piece.sizeZ + z) * piece.sizeX + x];
                        if (code == 0) continue;
                        int dx = x;
                        int dz = z;
                        switch (rotation) {
                        case 1: dx = piece.sizeZ - 1 - z; dz = x; break;
                        case 2: dx = piece.sizeX - 1 - x; dz = piece.sizeZ - 1 - z; break;
                        case 3: dx = z; dz = piece.sizeX - 1 - x; break;
                        default: break;
                        }
                        const int worldX = centerX - rotatedSizeX / 2 + dx;
                        const int worldZ = centerZ - rotatedSizeZ / 2 + dz;
                        const int localX = worldX - originX;
                        const int localZ = worldZ - originZ;
                        if (localX < 0 || localX >= Chunk::Size
                            || localZ < 0 || localZ >= Chunk::Size) {
                            continue;
                        }
                        const int worldY = baseY + y;
                        if (!fossilCanReplace(chunk.get(localX, worldY, localZ))) continue;
                        chunk.set(localX, worldY, localZ, fossilBlock(code, swapAxes));
                    }
                }
            }
        }
    }
}

// Ground cover on warped nylium: roots, sprouts, fungi and twisting vines.
'''),
        (r'''    growCrimsonGroundCover(chunk, seed);
    generateFortresses(chunk, seed);
''',
         r'''    growCrimsonGroundCover(chunk, seed);
    growFossils(chunk, seed);
    generateFortresses(chunk, seed);
'''),
    ],
    'tests/NetherWorldTests.cpp': [
        (r'''    return passed ? 0 : 1;
}
''',
         r'''    passed &= expect(nether::isSolidBlock(nether::Block::BoneBlock)
                     && nether::isSolidBlock(nether::Block::BoneBlockX)
                     && nether::isSolidBlock(nether::Block::BoneBlockZ)
                     && nether::textureForBlock(nether::Block::BoneBlock)
                         == nether::TextureTile::BoneBlockSide
                     && nether::textureForBlockFace(nether::Block::BoneBlock, 0)
                         == nether::TextureTile::BoneBlockSide
                     && nether::textureForBlockFace(nether::Block::BoneBlock, 2)
                         == nether::TextureTile::BoneBlockTop
                     && nether::textureForBlockFace(nether::Block::BoneBlock, 3)
                         == nether::TextureTile::BoneBlockTop
                     && nether::textureForBlockFace(nether::Block::BoneBlockX, 0)
                         == nether::TextureTile::BoneBlockTop
                     && nether::textureForBlockFace(nether::Block::BoneBlockX, 1)
                         == nether::TextureTile::BoneBlockTop
                     && nether::textureForBlockFace(nether::Block::BoneBlockX, 2)
                         == nether::TextureTile::BoneBlockSide
                     && nether::textureForBlockFace(nether::Block::BoneBlockZ, 4)
                         == nether::TextureTile::BoneBlockTop
                     && nether::textureForBlockFace(nether::Block::BoneBlockZ, 5)
                         == nether::TextureTile::BoneBlockTop
                     && nether::textureForBlockFace(nether::Block::BoneBlockZ, 0)
                         == nether::TextureTile::BoneBlockSide,
                     "bone blocks map to their textures, with the axis ends on the top texture");
    {
        // Soul Sand Valleys grow bone-block fossils. A fossil is at most about one
        // 40x40 area wide, so some chunks within 16 chunks of the origin have bones.
        int boneBlocks = 0;
        for (int chunkZ = -16; chunkZ <= 16; ++chunkZ) {
            for (int chunkX = -16; chunkX <= 16; ++chunkX) {
                nether::Chunk chunk(chunkX, chunkZ);
                nether::World::generateChunkData(chunk, world.seed());
                for (int y = 0; y < nether::Chunk::Height; ++y) {
                    for (int z = 0; z < nether::Chunk::Size; ++z) {
                        for (int x = 0; x < nether::Chunk::Size; ++x) {
                            const nether::Block block = chunk.get(x, y, z);
                            boneBlocks += block == nether::Block::BoneBlock
                                || block == nether::Block::BoneBlockX
                                || block == nether::Block::BoneBlockZ;
                        }
                    }
                }
            }
        }
        passed &= expect(boneBlocks > 0, "Soul Sand Valleys grow bone-block fossils");
    }
    return passed ? 0 : 1;
}
'''),
    ],
}

CMAKE_PATCH = (
    'nether/CMakeLists.txt',
    r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/blackstone_top.png"
''',
    r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/blackstone_top.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/bone_block_side.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/bone_block_top.png"
''',
)


def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


def restore():
    restored = 0
    names = sorted(set(PATCHES) | {CMAKE_PATCH[0]})
    for relative in names:
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        if backup.is_file():
            path.write_bytes(backup.read_bytes())
            backup.unlink()
            restored += 1
            print(f"restored {relative}")
    generated = ROOT / NEW_FILE
    if generated.is_file():
        generated.unlink()
        print(f"removed {NEW_FILE}")
    print(f"Done: {restored} file(s) restored.")


def main():
    if "--restore" in sys.argv:
        restore()
        return
    if not (ROOT / "nether").is_dir() or not (ROOT / "tests").is_dir():
        fail("run this script from the project root (the folder with nether/ and tests/)")
    chunk_header = ROOT / "nether" / "NetherChunk.hpp"
    if not chunk_header.is_file():
        fail("missing nether/NetherChunk.hpp")
    if "BoneBlock" in chunk_header.read_text():
        fail("this looks applied already (BoneBlock exists). Use --restore first to redo it.")
    names = sorted(set(PATCHES) | {CMAKE_PATCH[0]})
    existing = [r for r in names if (ROOT / r).with_name(Path(r).name + SUFFIX).exists()]
    if existing:
        fail("backups already exist (" + ", ".join(existing)
             + "): this was probably applied already. Use --restore first to redo it.")

    header_text, summary, skipped = build_fossil_header()

    results = {}
    for relative, replacements in PATCHES.items():
        path = ROOT / relative
        if not path.is_file():
            fail(f"missing file: {relative}")
        text = path.read_text()
        for index, (old, new) in enumerate(replacements, 1):
            count = text.count(old)
            if count != 1:
                fail(f"{relative}: patch {index} matched {count} times (expected 1). "
                     "The file differs from what this script expects; send it to me.\n"
                     "--- looking for:\n" + old[:300])
            text = text.replace(old, new)
        results[relative] = text

    cmake_note = None
    cmake_relative, cmake_old, cmake_new = CMAKE_PATCH
    cmake_path = ROOT / cmake_relative
    if cmake_path.is_file():
        cmake_text = cmake_path.read_text()
        if cmake_text.count(cmake_old) == 1:
            results[cmake_relative] = cmake_text.replace(cmake_old, cmake_new)
        else:
            cmake_note = ("nether/CMakeLists.txt was not changed (its texture list differs from "
                          "what this script expects). Add these two lines to the atlas texture "
                          "list so it rebuilds when they change:\n" + cmake_new)
    else:
        cmake_note = "nether/CMakeLists.txt not found; the atlas dependency list was not changed."

    missing = []
    for name in TEXTURES:
        if (TEXTURE_DIR / name).is_file():
            continue
        if (TEXTURE_PARENT / name).is_file():
            shutil.copyfile(TEXTURE_PARENT / name, TEXTURE_DIR / name)
            print(f"copied {name} into nether/assets/textures/block/")
        else:
            missing.append(name)
    if missing:
        fail("missing textures: " + ", ".join(missing)
             + " (put them in nether/assets/textures/block/)")

    for relative, content in results.items():
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        backup.write_bytes(path.read_bytes())
        path.write_text(content)
        print(f"updated {relative}")
    (ROOT / NEW_FILE).write_text(header_text)
    print(f"wrote {NEW_FILE}: {summary}")
    if skipped:
        print("note: skipped blocks that are not bone blocks:", ", ".join(sorted(skipped)))
    if cmake_note:
        print("\nNOTE: " + cmake_note)

    print("\nDone. Rebuild (the atlas regenerates) and test; look for bone fossils in a Soul Sand Valley.")
    print("To undo: python3 apply_nether_fossils.py --restore")


if __name__ == "__main__":
    main()
