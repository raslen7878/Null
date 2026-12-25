#!/usr/bin/env python3
"""apply_dripstone_blocks.py - adds the Dripstone block and pointed dripstone.

    python3 apply_dripstone_blocks.py --dry-run     (checks every patch, writes nothing)
    python3 apply_dripstone_blocks.py               (patches; then rebuild the atlas)
    python3 apply_dripstone_blocks.py --run-atlas   (patches and runs generate_atlas.py)
    python3 apply_dripstone_blocks.py --revert

New blocks (appended at the END of the Block enum, so saved worlds stay valid):
  DripstoneBlock                  a full block, mined with a pickaxe like stone
  PointedDripstoneUpTip/Frustum   stalagmites, drawn like plants (crossed quads)
  PointedDripstoneDownTip/Frustum stalactites, drawn like plants
5 new tiles are appended to the block atlas (it grows from 22 to 23 rows).

Behaviour: the Dripstone block can be broken, picked up, placed and saved. Pointed
dripstone has no collision, is broken instantly and drops nothing; breaking the block
it grows from removes the whole stalagmite/stalactite column.
Nothing generates these blocks yet: that is the next script.

Touches: Chunk.hpp Chunk.cpp TextureAtlasLayout.hpp generate_atlas.py WorldSave.cpp
         Inventory.cpp DroppedItems.hpp DroppedItems.cpp Tools.cpp SoundManager.cpp
         BlockInteraction.cpp (+ TextureAtlasTests.py if it has the atlas height check)
Backups: <file>.before_dripstone
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

MARKER = "DRIPSTONE"
BACKUP_SUFFIX = ".before_dripstone"
NEW_BLOCK_ROWS = 23

NEW_TILES = [
    ("DripstoneBlock", "blocks/dripstone_block.png", "Dripstone block"),
    ("PointedDripstoneUpTip", "blocks/pointed_dripstone_up_tip.png", "Pointed dripstone up tip"),
    ("PointedDripstoneUpFrustum", "blocks/pointed_dripstone_up_frustum.png",
     "Pointed dripstone up frustum"),
    ("PointedDripstoneDownTip", "blocks/pointed_dripstone_down_tip.png",
     "Pointed dripstone down tip"),
    ("PointedDripstoneDownFrustum", "blocks/pointed_dripstone_down_frustum.png",
     "Pointed dripstone down frustum"),
]


class PatchError(Exception):
    pass


class Patch:
    def __init__(self, path):
        self.path = Path(path)
        if not self.path.exists():
            raise PatchError("file not found: %s" % self.path)
        self.text = self.path.read_text(encoding="utf-8")

    def replace(self, old, new, label):
        count = self.text.count(old)
        if count != 1:
            raise PatchError("%s: anchor '%s' found %d times (expected exactly 1)"
                             % (self.path.name, label, count))
        self.text = self.text.replace(old, new, 1)

    def write(self):
        backup = self.path.with_name(self.path.name + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(self.path, backup)
        self.path.write_text(self.text, encoding="utf-8")


# ---------------------------------------------------------------- Chunk.hpp / Chunk.cpp
def patch_chunk_hpp(s):
    s.replace(
        "    PotatoStage4, PotatoStage5, PotatoStage6, PotatoStage7\n};\nenum class BlockFace : int",
        "    PotatoStage4, PotatoStage5, PotatoStage6, PotatoStage7,\n"
        "    // DRIPSTONE: appended last so saved worlds keep their block ids. The four\n"
        "    // pointed blocks are drawn like plants (see isPointedDripstone / isPlantBlock).\n"
        "    DripstoneBlock,\n"
        "    PointedDripstoneUpTip, PointedDripstoneUpFrustum,       // stalagmites\n"
        "    PointedDripstoneDownTip, PointedDripstoneDownFrustum    // stalactites\n"
        "};\nenum class BlockFace : int", "Block enum end")
    s.replace(
        "    PotatoStage0, PotatoStage1, PotatoStage2, PotatoStage3\n};",
        "    PotatoStage0, PotatoStage1, PotatoStage2, PotatoStage3,\n"
        "    // DRIPSTONE (same order as the tiles appended in generate_atlas.py)\n"
        "    DripstoneBlock,\n"
        "    PointedDripstoneUpTip, PointedDripstoneUpFrustum,\n"
        "    PointedDripstoneDownTip, PointedDripstoneDownFrustum\n};", "TextureTile enum end")
    s.replace(
        "inline bool isPlantBlock(Block block) {\n",
        "// DRIPSTONE: stalagmites (growing up) and stalactites (hanging down).\n"
        "inline bool isPointedDripstone(Block block) {\n"
        "    return block >= Block::PointedDripstoneUpTip\n"
        "        && block <= Block::PointedDripstoneDownFrustum;\n"
        "}\n\n"
        "inline bool isPlantBlock(Block block) {\n", "isPlantBlock head")
    s.replace(
        "        || isSeagrassBlock(block)\n        || isCropBlock(block);\n}",
        "        || isSeagrassBlock(block)\n        || isCropBlock(block)\n"
        "        || isPointedDripstone(block);   // DRIPSTONE\n}", "isPlantBlock body")


def patch_chunk_cpp(s):
    tiles = "".join(
        "    if (block == Block::%s) return TextureTile::%s;\n" % (n, n) for n, _p, _l in NEW_TILES)
    s.replace(
        "    if (isAnyWater(block)) return TextureTile::Water;           // WATER_TILE\n"
        "    return TextureTile::Leaves;\n}",
        "    if (isAnyWater(block)) return TextureTile::Water;           // WATER_TILE\n"
        "    // DRIPSTONE\n"
        "    if (block == Block::PointedDripstoneUpTip) return TextureTile::PointedDripstoneUpTip;\n"
        "    if (block == Block::PointedDripstoneUpFrustum) return TextureTile::PointedDripstoneUpFrustum;\n"
        "    if (block == Block::PointedDripstoneDownTip) return TextureTile::PointedDripstoneDownTip;\n"
        "    if (block == Block::PointedDripstoneDownFrustum) return TextureTile::PointedDripstoneDownFrustum;\n"
        "    if (block == Block::DripstoneBlock) return TextureTile::DripstoneBlock;\n"
        "    return TextureTile::Leaves;\n}", "textureForBlock tail")


# ---------------------------------------------------------------- atlas
def patch_atlas_layout(s):
    s.replace("constexpr int BlockRows = 22;",
              "constexpr int BlockRows = %d;" % NEW_BLOCK_ROWS, "BlockRows")


def patch_generate_atlas(s):
    s.replace("BLOCK_ROWS = 22\n", "BLOCK_ROWS = %d\n" % NEW_BLOCK_ROWS, "BLOCK_ROWS")
    entries = "".join('    ("%s", "%s"),\n' % (p, l) for _n, p, l in NEW_TILES)
    s.replace('    ("blocks/potatoes_stage3.png", "Potato crop stage 3"),\n)\n',
              '    ("blocks/potatoes_stage3.png", "Potato crop stage 3"),\n' + entries + ")\n",
              "BLOCK_TILES tail")


def patch_atlas_tests(s):
    s.replace("(120, 440)", "(120, %d)" % (NEW_BLOCK_ROWS * 20), "block atlas size")


# ---------------------------------------------------------------- everything else
def patch_worldsave_cpp(s):
    s.replace("    static_cast<std::uint8_t>(Block::PotatoStage7);",
              "    static_cast<std::uint8_t>(Block::PointedDripstoneDownFrustum);   // DRIPSTONE",
              "MaximumBlockId")


def patch_inventory_cpp(s):
    s.replace("        || (type >= Block::Snow && type <= Block::MossyCobblestone);\n}",
              "        || (type >= Block::Snow && type <= Block::MossyCobblestone)\n"
              "        || type == Block::DripstoneBlock;   // DRIPSTONE\n}", "isValidBlock")
    s.replace('    case Block::DeepslateGoldOre: return "Deepslate Gold Ore";\n',
              '    case Block::DeepslateGoldOre: return "Deepslate Gold Ore";\n'
              '    case Block::DripstoneBlock: return "Dripstone Block";   // DRIPSTONE\n',
              "display name")


def patch_dropped_hpp(s):
    s.replace("        static_cast<std::size_t>(Block::DeepslateGoldOre) + 1;",
              "        static_cast<std::size_t>(Block::DripstoneBlock) + 1;   // DRIPSTONE",
              "ModelCount")


def patch_dropped_cpp(s):
    s.replace(
        "         blockId <= static_cast<int>(Block::DeepslateGoldOre); ++blockId) {\n"
        "        vertices.clear();",
        "         blockId <= static_cast<int>(Block::DripstoneBlock); ++blockId) {\n"
        "        // DRIPSTONE: initializeRenderer needs a model for EVERY id up to the last\n"
        "        // one, so the ids in between (crops, water...) get an unused cube too.\n"
        "        vertices.clear();", "model loop")


def patch_tools_cpp(s):
    s.replace("        || (block >= Block::Terracotta && block <= Block::LightGrayTerracotta)) {\n"
              "        return BlockCategory::Stone;",
              "        || (block >= Block::Terracotta && block <= Block::LightGrayTerracotta)\n"
              "        || block == Block::DripstoneBlock) {   // DRIPSTONE\n"
              "        return BlockCategory::Stone;", "stone category")
    s.replace("    case Block::Stone:\n    case Block::Furnace:\n    case Block::LitFurnace: return 1.5f;",
              "    case Block::Stone:\n    case Block::DripstoneBlock:   // DRIPSTONE\n"
              "    case Block::Furnace:\n    case Block::LitFurnace: return 1.5f;", "hardness")


def patch_sound_cpp(s):
    s.replace("    case Block::LightGrayTerracotta:\n        category = SoundCategory::Stone;",
              "    case Block::LightGrayTerracotta:\n    case Block::DripstoneBlock:   // DRIPSTONE\n"
              "        category = SoundCategory::Stone;", "stone sounds")


def patch_block_interaction(s):
    s.replace(
        "}\n\n}\n\nbool breakTargetedBlock(World& world, DroppedItems& droppedItems,",
        '''}

// DRIPSTONE: pointed dripstone cannot hang in the air or stand on nothing. Starting at
// (x, y, z), removes a column of pointed dripstone: direction +1 goes up (stalagmites
// standing on a block that was broken), -1 goes down (stalactites hanging from it).
void clearDripstoneColumn(World& world, int x, int y, int z, int direction) {
    for (int step = 0; step < 24; ++step) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block) || !isPointedDripstone(block)) return;
        const bool growsUp = block == Block::PointedDripstoneUpTip
            || block == Block::PointedDripstoneUpFrustum;
        if (growsUp != (direction > 0)) return;
        world.setBlockAtWorld(x, y, z, Block::Air);
        y += direction;
    }
}

}

bool breakTargetedBlock(World& world, DroppedItems& droppedItems,''', "namespace end")
    s.replace(
        "    clearPlantCell(world, hit.block.x, hit.block.y + 1, hit.block.z);\n"
        "    clearSnowLayer(world, hit.block.x, hit.block.y + 1, hit.block.z);\n",
        "    clearDripstoneColumn(world, hit.block.x, hit.block.y + 1, hit.block.z, 1);    // DRIPSTONE\n"
        "    clearDripstoneColumn(world, hit.block.x, hit.block.y - 1, hit.block.z, -1);\n"
        "    clearPlantCell(world, hit.block.x, hit.block.y + 1, hit.block.z);\n"
        "    clearSnowLayer(world, hit.block.x, hit.block.y + 1, hit.block.z);\n", "break cleanup")


def find_file(root, name, must_contain=None):
    direct = root / "src" / name
    candidates = [direct] if direct.exists() else []
    if not candidates:
        candidates = sorted(p for p in root.rglob(name)
                            if not any(part.startswith(("build", ".")) or part == "__pycache__"
                                       for part in p.relative_to(root).parts[:-1]))
    if must_contain:
        candidates = [c for c in candidates
                      if must_contain in c.read_text(encoding="utf-8", errors="ignore")]
    if not candidates:
        raise PatchError("%s not found under the project root" % name)
    return candidates[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    parser.add_argument("--run-atlas", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()

    try:
        atlas_script = find_file(root, "generate_atlas.py", "potatoes_stage3")
        targets = [
            (find_file(root, "Chunk.hpp"), patch_chunk_hpp),
            (find_file(root, "Chunk.cpp"), patch_chunk_cpp),
            (find_file(root, "TextureAtlasLayout.hpp"), patch_atlas_layout),
            (atlas_script, patch_generate_atlas),
            (find_file(root, "WorldSave.cpp"), patch_worldsave_cpp),
            (find_file(root, "Inventory.cpp"), patch_inventory_cpp),
            (find_file(root, "DroppedItems.hpp"), patch_dropped_hpp),
            (find_file(root, "DroppedItems.cpp"), patch_dropped_cpp),
            (find_file(root, "Tools.cpp"), patch_tools_cpp),
            (find_file(root, "SoundManager.cpp"), patch_sound_cpp),
            (find_file(root, "BlockInteraction.cpp"), patch_block_interaction),
        ]
    except PatchError as error:
        print("ERROR: %s" % error)
        return 1

    tests = None
    try:
        tests = find_file(root, "TextureAtlasTests.py", "(120, 440)")
    except PatchError:
        pass

    if args.revert:
        count = 0
        for path, _fn in targets + ([(tests, None)] if tests else []):
            backup = path.with_name(path.name + BACKUP_SUFFIX)
            if backup.exists():
                shutil.copy2(backup, path)
                print("restored %s" % path.relative_to(root))
                count += 1
        print("%d file(s) restored." % count)
        return 0

    try:
        if MARKER in find_file(root, "Chunk.hpp").read_text(encoding="utf-8"):
            print("DRIPSTONE is already applied - nothing to do.")
            return 0
        patches = []
        for path, fn in targets:
            patch = Patch(path)
            fn(patch)
            patches.append(patch)
        if tests:
            patch = Patch(tests)
            patch_atlas_tests(patch)
            patches.append(patch)
    except PatchError as error:
        print("ERROR: %s\nNothing was written." % error)
        return 1

    source = atlas_script.parent
    missing = [rel for _n, rel, _l in NEW_TILES
               if not any(source.rglob(Path(rel).name))]
    if missing:
        print("ERROR: these textures were not found under %s:" % source)
        for rel in missing:
            print("   " + rel)
        print("Nothing was written.")
        return 1

    if args.dry_run:
        for patch in patches:
            print("ok (dry run): %s" % patch.path.name)
        print("\nAll patches apply cleanly. Nothing was written.")
        return 0

    for patch in patches:
        patch.write()
        print("patched %s" % patch.path.relative_to(root))
    if tests is None:
        print("note: TextureAtlasTests.py has no '(120, 440)' check; if it tests the atlas "
              "height, change it to (120, %d)." % (NEW_BLOCK_ROWS * 20))
    if args.run_atlas:
        print("\nRunning generate_atlas.py ...")
        return subprocess.run([sys.executable, str(atlas_script)],
                              cwd=str(atlas_script.parent)).returncode
    print("\nNext: python3 %s   (rebuilds atlas.png), then rebuild the game."
          % atlas_script.relative_to(root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
