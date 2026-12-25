#!/usr/bin/env python3
"""apply_bed1.py - bed part 1: the Bed becomes a real placeable block.

  * 8 new Block ids (foot/head x 4 facings), shown as one "Bed" item (CraftItem::Bed).
  * Right click with a Bed in the hand: both halves are placed, the head in the direction
    you are looking. Needs solid ground under both halves and free space.
  * Drawn as a 9/16 high box with the bed textures: top (rotated to the facing), bottom,
    and a different texture for the head end, the foot end and the two long sides.
  * Breaking either half removes both and drops one Bed.
  * The block outline matches the 9/16 height.
  * The block atlas grows from 16 to 18 rows (9 new tiles) and atlas.png is regenerated.
Sleeping comes in apply_bed2.py.

Known limits: the bed collides like a full cube (you can jump onto it, you stand at the
top of the cell) and the ray also hits the empty 7/16 above it.

Run from the project root:
    python3 apply_bed1.py --dry-run
    python3 apply_bed1.py            # patches, then runs generate_atlas.py
Backups: <name>.before_bed1.  Nothing is written unless ALL anchors are found.
"""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

TAG = "before_bed1"


class Edit:
    def __init__(self, label, find, replace, marker, regex=False, append=False):
        self.label, self.find, self.replace = label, find, replace
        self.marker, self.regex, self.append = marker, regex, append


def lit(label, find, replace, marker):
    return Edit(label, find, replace, marker)


def rx(label, pattern, replace, marker):
    return Edit(label, pattern, replace, marker, regex=True)  # "@@" = matched text


def app(label, text, marker):
    return Edit(label, None, text, marker, append=True)


BED_HELPERS = '''\
// BED: 8 block ids = part (foot / head) x facing. The facing is the direction that
// points from the foot to the head: 0 = north (-z), 1 = east (+x), 2 = south (+z), 3 = west (-x).
inline bool isBedBlock(Block block) {
    return block >= Block::BedFootNorth && block <= Block::BedHeadWest;
}
inline bool isBedHead(Block block) { return block >= Block::BedHeadNorth; }
inline int bedFacing(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::BedFootNorth)) % 4;
}
inline Block makeBedBlock(bool head, int facing) {
    return static_cast<Block>(static_cast<int>(head ? Block::BedHeadNorth
                                                    : Block::BedFootNorth) + (facing & 3));
}
inline int bedDx(int facing) { return facing == 1 ? 1 : facing == 3 ? -1 : 0; }
inline int bedDz(int facing) { return facing == 0 ? -1 : facing == 2 ? 1 : 0; }
// The tile of one face. The textures are laid out for a bed facing north (head at the
// north end); other facings turn the faces round.
inline TextureTile bedFaceTile(Block block, int face) {
    const bool head = isBedHead(block);
    if (face == static_cast<int>(BlockFace::Top)) {
        return head ? TextureTile::BedHeadTop : TextureTile::BedFootTop;
    }
    if (face == static_cast<int>(BlockFace::Bottom)) return TextureTile::BedBottom;
    const int worldDirection = face == static_cast<int>(BlockFace::Back) ? 0
        : face == static_cast<int>(BlockFace::Right) ? 1
        : face == static_cast<int>(BlockFace::Front) ? 2 : 3;
    const int local = (worldDirection - bedFacing(block) + 4) % 4;
    if (head) {
        if (local == 0) return TextureTile::BedHeadEnd;
        return local == 3 ? TextureTile::BedHeadWest : TextureTile::BedHeadEast;
    }
    if (local == 2) return TextureTile::BedFootEnd;
    return local == 3 ? TextureTile::BedFootWest : TextureTile::BedFootEast;
}

'''

BED_MESH = '''\
if (isBedBlock(block)) {
                        // BED: a 9/16 high box with a different texture on every side.
                        const auto bedSeeThrough = [](Block other) {
                            return other == Block::Air || isPlantBlock(other)
                                || other == Block::Glass || other == Block::Water
                                || other == Block::SnowLayer;
                        };
                        for (int face = 0; face < 6; ++face) {
                            const Block neighbor = blockAt(
                                worldX + directions[face][0], y + directions[face][1],
                                worldZ + directions[face][2]);
                            if (!bedSeeThrough(neighbor)
                                && !(face == static_cast<int>(BlockFace::Top)
                                     && isLeavesBlock(neighbor))) continue;
                            addBedFace(vertices, static_cast<float>(worldX),
                                       static_cast<float>(y), static_cast<float>(worldZ),
                                       face, bedFaceTile(block, face),
                                       blockFaceLight(static_cast<BlockFace>(face),
                                           columnSkyLight[static_cast<std::size_t>(y)]),
                                       BedHeight, bedFacing(block));
                        }
                        continue;
                    }

                    // Regular block. Away from the top and bottom layers the neighbours and the'''

ADD_BED_FACE = '''\
// BED: like addLayerFace, but the top and bottom texture is turned by `rotation` quarter
// turns (clockwise seen from above) so the pillow follows the facing of the bed.
void Chunk::addBedFace(std::vector<float>& vertices, float x, float y, float z,
                       int face, TextureTile tile, float light, float height,
                       int rotation) {
    const bool flat = face == static_cast<int>(BlockFace::Top)
        || face == static_cast<int>(BlockFace::Bottom);
    if (!flat) {
        addLayerFace(vertices, x, y, z, face, tile, light, height);
        return;
    }
    constexpr float offsets[6][4][3] = {
        {{0,0,0},{0,1,0},{0,1,1},{0,0,1}},
        {{1,0,1},{1,1,1},{1,1,0},{1,0,0}},
        {{0,1,1},{0,1,0},{1,1,0},{1,1,1}},
        {{0,0,0},{0,0,1},{1,0,1},{1,0,0}},
        {{1,0,0},{1,1,0},{0,1,0},{0,0,0}},
        {{0,0,1},{0,1,1},{1,1,1},{1,0,1}}
    };
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    for (int corner : order) {
        // Corner position inside the cell, centred, turned back into the texture's own
        // orientation (image up = north, image right = east).
        float a = offsets[face][corner][0] - 0.5f;
        float b = offsets[face][corner][2] - 0.5f;
        for (int turn = 0; turn < (rotation & 3); ++turn) {
            const float previousA = a;
            a = b;
            b = -previousA;
        }
        const float across = a + 0.5f;   // 0 = left edge of the image
        const float down = b + 0.5f;     // 0 = top edge of the image
        vertices.insert(vertices.end(), {
            x + offsets[face][corner][0],
            y + offsets[face][corner][1] * height,
            z + offsets[face][corner][2],
            uv.u0 + (uv.u1 - uv.u0) * across,
            uv.vTop + (uv.vBottom - uv.vTop) * down,
            light,
            1.0f, 1.0f, 1.0f, 0.0f
        });
    }
}

void Chunk::upload(const std::vector<float>& solid, const std::vector<float>& water) {'''

BREAK_BED = '''\
if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)
        && isBedBlock(actual)) {
        // BED: breaking either half removes both and drops one bed.
        const int facing = bedFacing(actual);
        const int direction = isBedHead(actual) ? -1 : 1;   // towards the other half
        const int otherX = hit.block.x + direction * bedDx(facing);
        const int otherZ = hit.block.z + direction * bedDz(facing);
        if (!droppedItems.spawnCraftStack(
                CraftItem::Bed, 1,
                {static_cast<float>(hit.block.x) + 0.5f,
                 static_cast<float>(hit.block.y) + 0.4f,
                 static_cast<float>(hit.block.z) + 0.5f})) {
            return false;
        }
        world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air);
        Block other = Block::Air;
        if (world.tryGetBlockAtWorld(otherX, hit.block.y, otherZ, other)
            && isBedBlock(other)) {
            world.setBlockAtWorld(otherX, hit.block.y, otherZ, Block::Air);
        }
        particles.spawnBurst(Block::Wood, {static_cast<float>(hit.block.x),
                                           static_cast<float>(hit.block.y),
                                           static_cast<float>(hit.block.z)});
        return true;
    }
    @@'''

PLACE_BED = '''

// BED: places both halves; the head goes in the direction the player is looking.
bool placeBed(World& world, Inventory& inventory, const BlockRayHit& hit,
              Vec3 lookDirection,
              const std::function<bool(int, int, int)>& blockedByPlayer) {
    const ItemStack stack = inventory.selectedStack();
    if (!stack.isCraftItem() || stack.craftItem != CraftItem::Bed || stack.count <= 0) {
        return false;
    }
    BlockPosition foot = hit.placement;
    if (isPlantBlock(hit.blockType) || hit.blockType == Block::SnowLayer) foot = hit.block;
    const int facing = std::abs(lookDirection.x) > std::abs(lookDirection.z)
        ? (lookDirection.x > 0.0f ? 1 : 3)
        : (lookDirection.z > 0.0f ? 2 : 0);
    const int headX = foot.x + bedDx(facing);
    const int headZ = foot.z + bedDz(facing);
    const auto usable = [&](int x, int z) {
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(x, foot.y, z, here)) return false;
        if (here != Block::Air && !isPlantBlock(here) && here != Block::SnowLayer) {
            return false;
        }
        if (!world.isSolidAtBlock(x, foot.y - 1, z)) return false;
        return !blockedByPlayer(x, foot.y, z);
    };
    if (!usable(foot.x, foot.z) || !usable(headX, headZ)) return false;
    clearPlantCell(world, foot.x, foot.y, foot.z);
    clearPlantCell(world, headX, foot.y, headZ);
    if (!world.setBlockAtWorld(foot.x, foot.y, foot.z, makeBedBlock(false, facing))) {
        return false;
    }
    if (!world.setBlockAtWorld(headX, foot.y, headZ, makeBedBlock(true, facing))) {
        world.setBlockAtWorld(foot.x, foot.y, foot.z, Block::Air);
        return false;
    }
    return inventory.remove(Inventory::MainSlotCount + inventory.selectedHotbar(), 1);
}
'''

TILES = [
    ("blocks/white_bed_head_up.png", "Bed head top"),
    ("blocks/white_bed_foot_up.png", "Bed foot top"),
    ("blocks/white_bed_head_east.png", "Bed head east side"),
    ("blocks/white_bed_head_west.png", "Bed head west side"),
    ("blocks/bed_head_north.png", "Bed head end"),
    ("blocks/white_bed_foot_east.png", "Bed foot east side"),
    ("blocks/white_bed_foot_west.png", "Bed foot west side"),
    ("blocks/white_bed_foot_south.png", "Bed foot end"),
    ("blocks/bed_down.png", "Bed bottom"),
]
TILE_LINES = "".join(f'    ("{p}", "{n}"),\n' for p, n in TILES)

EDITS = {
    "src/Chunk.hpp": [
        rx("Block ids", r"TallSeagrassTop = 78[^\n]*\n\};",
           "TallSeagrassTop = 78,    // top half, always bottom + 1\n"
           "    // BED: foot / head x facing (the facing points from the foot to the head)\n"
           "    BedFootNorth = 79, BedFootEast = 80, BedFootSouth = 81, BedFootWest = 82,\n"
           "    BedHeadNorth = 83, BedHeadEast = 84, BedHeadSouth = 85, BedHeadWest = 86\n};",
           "BedFootNorth = 79"),
        rx("texture tiles", r"TallSeagrassBottom,\s*\n\s*TallSeagrassTop\n\};",
           "TallSeagrassBottom,\n    TallSeagrassTop,\n    BedHeadTop,\n    BedFootTop,\n"
           "    BedHeadEast,\n    BedHeadWest,\n    BedHeadEnd,\n    BedFootEast,\n"
           "    BedFootWest,\n    BedFootEnd,\n    BedBottom\n};", "    BedHeadTop,"),
        lit("bed helpers", "inline bool isPlantBlock(Block block) {",
            BED_HELPERS + "inline bool isPlantBlock(Block block) {", "inline bool isBedBlock("),
        lit("sky light",
            "if (block == Block::Air || isPlantBlock(block) || block == Block::SnowLayer) {",
            "if (block == Block::Air || isPlantBlock(block) || block == Block::SnowLayer\n"
            "        || isBedBlock(block)) {", "|| isBedBlock(block)) {"),
        lit("ambient occlusion", "&& !isLeavesBlock(block) && block != Block::SnowLayer",
            "&& !isLeavesBlock(block) && block != Block::SnowLayer && !isBedBlock(block)",
            "&& !isBedBlock(block)"),
        lit("hides faces", "|| other == Block::Glass || other == Block::SnowLayer);",
            "|| other == Block::Glass || other == Block::SnowLayer\n"
            "                    || isBedBlock(other));", "|| isBedBlock(other));"),
        lit("mesh branch",
            "// Regular block. Away from the top and bottom layers the neighbours and the",
            BED_MESH, "BED: a 9/16 high box"),
        lit("neighbours of a bed", "|| neighbor == Block::Water   // WATER_GEN",
            "|| neighbor == Block::Water   // WATER_GEN\n"
            "                            || isBedBlock(neighbor)", "|| isBedBlock(neighbor)"),
        lit("declare addBedFace", "static constexpr float SnowLayerHeight = 2.0f / 16.0f;",
            "static constexpr float SnowLayerHeight = 2.0f / 16.0f;\n"
            "    static constexpr float BedHeight = 9.0f / 16.0f;\n"
            "    static void addBedFace(std::vector<float>& vertices, float x, float y, float z,\n"
            "                           int face, TextureTile tile, float light, float height,\n"
            "                           int rotation);", "static void addBedFace("),
    ],
    "src/Chunk.cpp": [
        rx("textureForBlock", r"if \(block == Block::Water\) return TextureTile::Water;",
           "if (isBedBlock(block)) return bedFaceTile(block, face);\n    @@",
           "isBedBlock(block)) return bedFaceTile"),
        lit("addBedFace definition",
            "void Chunk::upload(const std::vector<float>& solid, const std::vector<float>& water) {",
            ADD_BED_FACE, "void Chunk::addBedFace("),
    ],
    "src/WorldSave.cpp": [
        rx("max block id", r"static_cast<std::uint8_t>\(Block::TallSeagrassTop\);",
           "static_cast<std::uint8_t>(Block::BedHeadWest);   // BED", "Block::BedHeadWest"),
    ],
    "src/Inventory.cpp": [
        lit("display name", 'case Block::Chest: return "Chest";',
            'case Block::Chest: return "Chest";\n'
            '    case Block::BedFootNorth: case Block::BedFootEast:\n'
            '    case Block::BedFootSouth: case Block::BedFootWest:\n'
            '    case Block::BedHeadNorth: case Block::BedHeadEast:\n'
            '    case Block::BedHeadSouth: case Block::BedHeadWest: return "Bed";',
            "case Block::BedHeadWest: return"),
    ],
    "src/TextureAtlasLayout.hpp": [
        lit("block atlas rows", "BlockRows = 16;", "BlockRows = 18;", "BlockRows = 18;"),
    ],
    "assets/textures/generate_atlas.py": [
        lit("BLOCK_ROWS", "BLOCK_ROWS = 16", "BLOCK_ROWS = 18", "BLOCK_ROWS = 18"),
        rx("bed tiles", r'\("plants/tall_seagrass_top\.png", "Tall seagrass top"\),\s*\n\)',
           '("plants/tall_seagrass_top.png", "Tall seagrass top"),\n' + TILE_LINES + ")",
           '"blocks/bed_down.png", "Bed bottom"'),
    ],
    "src/BlockInteraction.hpp": [
        lit("include functional", '#include "DroppedItems.hpp"',
            '#include "DroppedItems.hpp"\n\n#include <functional>', "#include <functional>"),
        rx("declare placeBed",
           r"bool placeSelectedBlock\(World& world, Inventory& inventory, const BlockRayHit& hit,\s*bool intersectsPlayer\);",
           "@@\n// BED: places a bed (two blocks), the head towards `lookDirection`.\n"
           "bool placeBed(World& world, Inventory& inventory, const BlockRayHit& hit,\n"
           "              Vec3 lookDirection,\n"
           "              const std::function<bool(int, int, int)>& blockedByPlayer);",
           "bool placeBed("),
    ],
    "src/BlockInteraction.cpp": [
        lit("include cmath", "#include <random>", "#include <cmath>\n#include <random>",
            "#include <cmath>"),
        rx("break bed",
           r"if \(world\.tryGetBlockAtWorld\(hit\.block\.x, hit\.block\.y, hit\.block\.z, actual\)\s*\n\s*&& isPlantBlock\(actual\)\) \{",
           BREAK_BED, "// BED: breaking either half"),
        app("placeBed", PLACE_BED, "bool placeBed("),
    ],
    "src/main.cpp": [
        lit("outline height", "target.blockType == Block::SnowLayer ? 2.0f / 16.0f : 1.0f);",
            "target.blockType == Block::SnowLayer ? 2.0f / 16.0f\n"
            "                             : isBedBlock(target.blockType) ? 9.0f / 16.0f : 1.0f);",
            "isBedBlock(target.blockType) ? 9.0f"),
        lit("place bed", "placeSelectedBlock(world, inventory, target, intersects);",
            "if (inventory.selectedStack().isCraftItem()\n"
            "                    && inventory.selectedStack().craftItem == CraftItem::Bed) {\n"
            "                    placeBed(world, inventory, target, camera.forward(),\n"
            "                             [&](int bx, int by, int bz) {\n"
            "                                 return player.intersectsBlock(bx, by, bz);\n"
            "                             });\n"
            "                } else {\n"
            "                    placeSelectedBlock(world, inventory, target, intersects);\n"
            "                }", "placeBed(world, inventory, target"),
    ],
}


def apply_edit(text, edit):
    if edit.marker in text:
        return text, "skipped"
    if edit.append:
        return text.rstrip("\n") + "\n" + edit.replace, "applied"
    if edit.regex:
        if len(re.findall(edit.find, text)) != 1:
            return text, "missing"
        return re.sub(edit.find, lambda m: edit.replace.replace("@@", m.group(0)), text), "applied"
    if text.count(edit.find) != 1:
        return text, "missing"
    return text.replace(edit.find, edit.replace), "applied"


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-atlas", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()

    new_contents, problems = {}, []
    print("Checking anchors...")
    for relative, edits in EDITS.items():
        path = root / relative
        if not path.exists():
            problems.append(f"{relative}: file not found")
            continue
        text = original = path.read_text(encoding="utf-8")
        for edit in edits:
            text, status = apply_edit(text, edit)
            print(f"  {status:8} {relative}: {edit.label}")
            if status == "missing":
                problems.append(f"{relative}: anchor '{edit.label}' not found exactly once")
        if text != original:
            new_contents[path] = text

    for _, name in TILES:
        pass
    for rel, _ in TILES:
        if not (root / "assets/textures" / rel).exists():
            problems.append(f"assets/textures/{rel}: texture missing")

    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
        print("\nSend me the files named above (current version) and I will fix the anchors.")
        return 1
    if args.dry_run:
        print(f"\nDry run OK: {len(new_contents)} file(s) would be changed.")
        return 0

    for path, text in new_contents.items():
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path.relative_to(root)}")

    textures = root / "assets" / "textures"
    if not args.no_atlas:
        atlas = textures / "atlas.png"
        backup = atlas.with_name("atlas.png." + TAG)
        if atlas.exists() and not backup.exists():
            shutil.copy2(atlas, backup)
        print("Regenerating atlases...")
        if subprocess.run([sys.executable, "generate_atlas.py"], cwd=textures).returncode != 0:
            print("generate_atlas.py failed (message above). The C++ edits are already applied.")
            return 1

    print("\nDone. Rebuild:  cmake --build build")
    print("Test: craft a Bed (3 wool + 3 planks, wool from shearing sheep), right click the")
    print("      ground: both halves appear, head where you look. Break one half: both go.")
    print("If a side looks wrong (flipped / wrong end), send a screenshot description.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
