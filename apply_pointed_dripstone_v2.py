#!/usr/bin/env python3
"""apply_pointed_dripstone_v2.py - the five shapes of pointed dripstone (DRIPSTONE_V2).

    python3 apply_pointed_dripstone_v2.py --dry-run          (checks every patch, writes nothing)
    python3 apply_pointed_dripstone_v2.py --make-textures    (also makes the 6 missing PNGs)
    python3 apply_pointed_dripstone_v2.py                    (patches; then rebuild the atlas)
    python3 apply_pointed_dripstone_v2.py --run-atlas        (patches and runs generate_atlas.py)
    python3 apply_pointed_dripstone_v2.py --revert

Run after apply_dripstone_blocks.py (the 4 old pointed blocks must exist).

What it adds (appended at the END of the Block enum, so saved worlds stay valid):
    PointedDripstoneUpTipMerge,   UpMiddle,   UpBase      (stalagmite shapes)
    PointedDripstoneDownTipMerge, DownMiddle, DownBase    (stalactite shapes)
together with the old Tip and Frustum blocks these are the five shapes of Minecraft:
tip_merge, tip, frustum, middle, base, for both directions.

Helpers in Chunk.hpp (used by the next scripts):
    PointedThickness, isStalagmiteBlock(), pointedThickness(), makePointedDripstone(),
    pointedDripstoneAt(up, length, indexFromRoot, mergedTip)   <- how a column is built

Behaviour in the game (BlockInteraction.cpp):
  * the shape of a cell follows its neighbours in the column (like Minecraft): the cell
    behind a tip is a frustum, further back a middle, at the root a base; two tips that
    touch become tip_merge;
  * breaking a stalagmite removes the cells above it, breaking a stalactite removes the
    cells below it (they would fall), and the cell that is left gets its shape back;
  * breaking the block a column grows from removes the whole column (as before).
Also: pointed dripstone no longer sways in the wind like a plant.

Atlas: 6 new tiles, the block atlas grows from 27 to 28 rows.

Touches: Chunk.hpp Chunk.cpp TextureAtlasLayout.hpp generate_atlas.py WorldSave.cpp
         BlockInteraction.cpp (+ TextureAtlasTests.py if it checks the atlas height)
Backups: <file>.before_pointed_v2
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

MARKER = "DRIPSTONE_V2"
BACKUP_SUFFIX = ".before_pointed_v2"
OLD_BLOCK_ROWS = 27
NEW_BLOCK_ROWS = 28

# (enum name, texture file, atlas label, source texture, width factor)
NEW_TILES = [
    ("PointedDripstoneUpTipMerge", "blocks/pointed_dripstone_up_tip_merge.png",
     "Pointed dripstone up tip merge", "pointed_dripstone_up_frustum.png", 0.75),
    ("PointedDripstoneUpMiddle", "blocks/pointed_dripstone_up_middle.png",
     "Pointed dripstone up middle", "pointed_dripstone_up_frustum.png", 1.25),
    ("PointedDripstoneUpBase", "blocks/pointed_dripstone_up_base.png",
     "Pointed dripstone up base", "pointed_dripstone_up_frustum.png", 1.50),
    ("PointedDripstoneDownTipMerge", "blocks/pointed_dripstone_down_tip_merge.png",
     "Pointed dripstone down tip merge", "pointed_dripstone_down_frustum.png", 0.75),
    ("PointedDripstoneDownMiddle", "blocks/pointed_dripstone_down_middle.png",
     "Pointed dripstone down middle", "pointed_dripstone_down_frustum.png", 1.25),
    ("PointedDripstoneDownBase", "blocks/pointed_dripstone_down_base.png",
     "Pointed dripstone down base", "pointed_dripstone_down_frustum.png", 1.50),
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


# ------------------------------------------------------------------ Chunk.hpp / Chunk.cpp
HELPERS = r'''// DRIPSTONE: stalagmites (growing up) and stalactites (hanging down).
// DRIPSTONE_V2: five shapes per direction. The first four ids (UpTip .. DownFrustum) come
// from the first version, the other six are appended at the end of the Block enum.
enum class PointedThickness : int { TipMerge, Tip, Frustum, Middle, Base };

inline bool isPointedDripstone(Block block) {
    return (block >= Block::PointedDripstoneUpTip
            && block <= Block::PointedDripstoneDownFrustum)
        || (block >= Block::PointedDripstoneUpTipMerge
            && block <= Block::PointedDripstoneDownBase);
}

// A stalagmite: the tip points up and the root is below.
inline bool isStalagmiteBlock(Block block) {
    return block == Block::PointedDripstoneUpTip
        || block == Block::PointedDripstoneUpFrustum
        || block == Block::PointedDripstoneUpTipMerge
        || block == Block::PointedDripstoneUpMiddle
        || block == Block::PointedDripstoneUpBase;
}

inline PointedThickness pointedThickness(Block block) {
    switch (block) {
    case Block::PointedDripstoneUpTipMerge:
    case Block::PointedDripstoneDownTipMerge: return PointedThickness::TipMerge;
    case Block::PointedDripstoneUpFrustum:
    case Block::PointedDripstoneDownFrustum: return PointedThickness::Frustum;
    case Block::PointedDripstoneUpMiddle:
    case Block::PointedDripstoneDownMiddle: return PointedThickness::Middle;
    case Block::PointedDripstoneUpBase:
    case Block::PointedDripstoneDownBase: return PointedThickness::Base;
    default: return PointedThickness::Tip;
    }
}

inline Block makePointedDripstone(bool up, PointedThickness thickness) {
    switch (thickness) {
    case PointedThickness::TipMerge:
        return up ? Block::PointedDripstoneUpTipMerge : Block::PointedDripstoneDownTipMerge;
    case PointedThickness::Frustum:
        return up ? Block::PointedDripstoneUpFrustum : Block::PointedDripstoneDownFrustum;
    case PointedThickness::Middle:
        return up ? Block::PointedDripstoneUpMiddle : Block::PointedDripstoneDownMiddle;
    case PointedThickness::Base:
        return up ? Block::PointedDripstoneUpBase : Block::PointedDripstoneDownBase;
    default:
        return up ? Block::PointedDripstoneUpTip : Block::PointedDripstoneDownTip;
    }
}

// How a column of `length` cells is built, from the root (index 0) to the tip: a base,
// then middles, then a frustum, then the tip (a merged tip when it touches the opposite
// column). One cell is only a tip, two cells are a frustum and a tip.
inline Block pointedDripstoneAt(bool up, int length, int indexFromRoot, bool mergedTip) {
    if (indexFromRoot >= length - 1) {
        return makePointedDripstone(up, mergedTip ? PointedThickness::TipMerge
                                                  : PointedThickness::Tip);
    }
    if (indexFromRoot == length - 2) return makePointedDripstone(up, PointedThickness::Frustum);
    if (indexFromRoot == 0) return makePointedDripstone(up, PointedThickness::Base);
    return makePointedDripstone(up, PointedThickness::Middle);
}
'''

NEW_BLOCKS_ENUM = (
    "HornCoralFan,\n"
    "    // DRIPSTONE_V2: appended last so saved worlds keep their block ids. The other\n"
    "    // five shapes of pointed dripstone, drawn like plants (see isPointedDripstone).\n"
    "    PointedDripstoneUpTipMerge, PointedDripstoneUpMiddle, PointedDripstoneUpBase,\n"
    "    PointedDripstoneDownTipMerge, PointedDripstoneDownMiddle, PointedDripstoneDownBase\n"
    "};\nenum class BlockFace : int")

NEW_TILES_ENUM = (
    "HornCoralFan,\n"
    "    // DRIPSTONE_V2 (same order as the Block enum and as generate_atlas.py)\n"
    "    PointedDripstoneUpTipMerge, PointedDripstoneUpMiddle, PointedDripstoneUpBase,\n"
    "    PointedDripstoneDownTipMerge, PointedDripstoneDownMiddle, PointedDripstoneDownBase\n"
    "};\n\n// Plants are drawn as crossed quads")


def patch_chunk_hpp(s):
    s.replace("HornCoralFan\n};\nenum class BlockFace : int", NEW_BLOCKS_ENUM, "Block enum end")
    s.replace("HornCoralFan\n};\n\n// Plants are drawn as crossed quads", NEW_TILES_ENUM,
              "TextureTile enum end")
    s.replace(
        "// DRIPSTONE: stalagmites (growing up) and stalactites (hanging down).\n"
        "inline bool isPointedDripstone(Block block) {\n"
        "    return block >= Block::PointedDripstoneUpTip\n"
        "        && block <= Block::PointedDripstoneDownFrustum;\n"
        "}\n",
        HELPERS, "isPointedDripstone")


def patch_chunk_cpp(s):
    lines = "".join("    if (block == Block::%s) return TextureTile::%s;\n" % (n, n)
                    for n, _p, _l, _s, _f in NEW_TILES)
    s.replace("    if (block == Block::DripstoneBlock) return TextureTile::DripstoneBlock;\n",
              "    if (block == Block::DripstoneBlock) return TextureTile::DripstoneBlock;\n"
              "    // DRIPSTONE_V2\n" + lines, "textureForBlock dripstone")
    s.replace(
        "        && !(tile >= TextureTile::SeaPickle && tile <= TextureTile::HornCoralFan);   // SEA_FLOOR",
        "        && !(tile >= TextureTile::SeaPickle && tile <= TextureTile::HornCoralFan)   // SEA_FLOOR\n"
        "        && !(tile >= TextureTile::PointedDripstoneUpTip           // DRIPSTONE_V2: rock does not sway\n"
        "             && tile <= TextureTile::PointedDripstoneDownFrustum)\n"
        "        && !(tile >= TextureTile::PointedDripstoneUpTipMerge\n"
        "             && tile <= TextureTile::PointedDripstoneDownBase);",
        "sway flag")


# ------------------------------------------------------------------ atlas, save
def patch_generate_atlas(s):
    s.replace("BLOCK_ROWS = %d   # SEA_FLOOR" % OLD_BLOCK_ROWS,
              "BLOCK_ROWS = %d   # DRIPSTONE_V2" % NEW_BLOCK_ROWS, "BLOCK_ROWS")
    entries = "    # DRIPSTONE_V2 (same order as the tiles appended in Chunk.hpp)\n" + "".join(
        '    ("%s", "%s"),\n' % (p, l) for _n, p, l, _s, _f in NEW_TILES)
    s.replace('    ("plants/horn_coral_fan.png", "Horn coral fan"),\n)\n\nUI_TILES = (',
              '    ("plants/horn_coral_fan.png", "Horn coral fan"),\n' + entries + ")\n\nUI_TILES = (",
              "BLOCK_TILES tail")


def patch_atlas_layout(s):
    s.replace("constexpr int BlockRows = %d;   // SEA_FLOOR" % OLD_BLOCK_ROWS,
              "constexpr int BlockRows = %d;   // DRIPSTONE_V2" % NEW_BLOCK_ROWS, "BlockRows")


def patch_atlas_tests(s):
    s.replace("(120, %d)" % (OLD_BLOCK_ROWS * 20), "(120, %d)" % (NEW_BLOCK_ROWS * 20),
              "block atlas size")


def patch_worldsave_cpp(s):
    s.replace("    static_cast<std::uint8_t>(Block::HornCoralFan);   // SEA_FLOOR",
              "    static_cast<std::uint8_t>(Block::PointedDripstoneDownBase);   // DRIPSTONE_V2",
              "MaximumBlockId")


# ------------------------------------------------------------------ BlockInteraction.cpp
OLD_CLEAR = '''// DRIPSTONE: pointed dripstone cannot hang in the air or stand on nothing. Starting at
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
'''

NEW_CLEAR = '''// DRIPSTONE_V2: the shape of a cell of pointed dripstone follows its neighbours in the
// column, like in Minecraft:
//   * in front of the tip there is the tip of the opposite kind: a merged tip (or a plain
//     tip when the merge was undone);
//   * in front of it there is nothing of the same kind: a tip;
//   * in front of it there is a tip: a frustum;
//   * otherwise a base when nothing of the same kind is behind it (the root), else a middle.
// False when a neighbour is in a chunk that is not loaded (then nothing is changed).
bool pointedShapeAt(World& world, int x, int y, int z, bool up, bool mergeOpposing,
                    PointedThickness& shape) {
    const int tipStep = up ? 1 : -1;
    Block inFront = Block::Air;
    Block behind = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y + tipStep, z, inFront)
        || !world.tryGetBlockAtWorld(x, y - tipStep, z, behind)) {
        return false;
    }
    const bool frontIsPointed = isPointedDripstone(inFront);
    if (frontIsPointed && isStalagmiteBlock(inFront) != up) {
        shape = (mergeOpposing || pointedThickness(inFront) == PointedThickness::TipMerge)
            ? PointedThickness::TipMerge : PointedThickness::Tip;
        return true;
    }
    if (!frontIsPointed) {
        shape = PointedThickness::Tip;
        return true;
    }
    const PointedThickness frontShape = pointedThickness(inFront);
    if (frontShape == PointedThickness::Tip || frontShape == PointedThickness::TipMerge) {
        shape = PointedThickness::Frustum;
        return true;
    }
    const bool behindIsSame = isPointedDripstone(behind) && isStalagmiteBlock(behind) == up;
    shape = behindIsSame ? PointedThickness::Middle : PointedThickness::Base;
    return true;
}

// Gives a cell of pointed dripstone the shape its neighbours ask for (nothing happens to
// other blocks). True when the cell changed.
bool refreshPointedCell(World& world, int x, int y, int z) {
    Block block = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, block) || !isPointedDripstone(block)) return false;
    const bool up = isStalagmiteBlock(block);
    PointedThickness shape = PointedThickness::Tip;
    if (!pointedShapeAt(world, x, y, z, up,
                        pointedThickness(block) == PointedThickness::TipMerge, shape)) {
        return false;
    }
    const Block wanted = makePointedDripstone(up, shape);
    if (wanted == block) return false;
    return world.setBlockAtWorld(x, y, z, wanted);
}

// Like Minecraft, a change runs down the column: when a cell changes its shape, the cell
// behind it (towards the root, `step` cells at a time) may have to change as well.
void refreshPointedColumn(World& world, int x, int y, int z, int step) {
    for (int i = 0; i < 24; ++i) {
        if (!refreshPointedCell(world, x, y, z)) return;
        y += step;
    }
}

// DRIPSTONE: pointed dripstone cannot hang in the air or stand on nothing. Starting at
// (x, y, z), removes a column of pointed dripstone: direction +1 goes up (stalagmites
// standing on a block that was broken), -1 goes down (stalactites hanging from it).
// The cell where the column ended (for example a tip of the opposite kind that touched it)
// gets its shape back.
void clearDripstoneColumn(World& world, int x, int y, int z, int direction) {
    for (int step = 0; step < 24; ++step) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block) || !isPointedDripstone(block)) break;
        if (isStalagmiteBlock(block) != (direction > 0)) break;
        world.setBlockAtWorld(x, y, z, Block::Air);
        y += direction;
    }
    refreshPointedCell(world, x, y, z);
}

// DRIPSTONE_V2: breaking a cell of pointed dripstone. A stalagmite takes the cells above
// it with it, a stalactite the cells below it (they would fall); the cell on the root side
// becomes the new tip.
void breakPointedDripstone(World& world, int x, int y, int z) {
    Block block = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, block) || !isPointedDripstone(block)) return;
    const bool up = isStalagmiteBlock(block);
    const int tipStep = up ? 1 : -1;
    world.setBlockAtWorld(x, y, z, Block::Air);
    clearDripstoneColumn(world, x, y + tipStep, z, tipStep);
    refreshPointedColumn(world, x, y - tipStep, z, -tipStep);
}
'''

OLD_PLANT_BREAK = ("        clearPlantCell(world, hit.block.x, hit.block.y, hit.block.z);\n"
                   "        if (actual == Block::Dandelion || actual == Block::Poppy) {")
NEW_PLANT_BREAK = ("        if (isPointedDripstone(actual)) {   // DRIPSTONE_V2\n"
                   "            breakPointedDripstone(world, hit.block.x, hit.block.y, hit.block.z);\n"
                   "        } else {\n"
                   "            clearPlantCell(world, hit.block.x, hit.block.y, hit.block.z);\n"
                   "        }\n"
                   "        if (actual == Block::Dandelion || actual == Block::Poppy) {")


def patch_block_interaction(s):
    s.replace(OLD_CLEAR, NEW_CLEAR, "clearDripstoneColumn")
    s.replace(OLD_PLANT_BREAK, NEW_PLANT_BREAK, "plant break")


# ------------------------------------------------------------------ textures
def make_variant(source, factor):
    """Same picture, but every row of the column is `factor` times as wide."""
    from PIL import Image
    image = Image.open(source).convert("RGBA")
    width, height = image.size
    result = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    src = image.load()
    dst = result.load()
    for y in range(height):
        opaque = [x for x in range(width) if src[x, y][3] > 0]
        if not opaque:
            continue
        first, last = opaque[0], opaque[-1]
        span = last - first + 1
        new_span = max(2, min(width, int(round(span * factor))))
        start = (width - new_span) // 2
        for x in range(new_span):
            dst[start + x, y] = src[first + min(span - 1, int((x + 0.5) * span / new_span)), y]
    return result


def make_textures(source_root, dry_run):
    try:
        from PIL import Image  # noqa: F401
    except ImportError:
        raise PatchError("Pillow is needed for --make-textures (pip install pillow)")
    made = []
    for _n, rel, _l, source_name, factor in NEW_TILES:
        name = Path(rel).name
        if any(source_root.rglob(name)):
            continue
        sources = sorted(source_root.rglob(source_name))
        if not sources:
            raise PatchError("%s not found: cannot make %s from it" % (source_name, name))
        target = sources[0].with_name(name)
        if not dry_run:
            make_variant(sources[0], factor).save(target)
        made.append(target)
    return made


# ------------------------------------------------------------------ plumbing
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
    parser.add_argument("--make-textures", action="store_true",
                        help="make the 6 missing PNGs from the old frustum textures "
                             "(placeholders: replace them with the real ones when you can)")
    args = parser.parse_args()
    root = args.root.resolve()

    try:
        atlas_script = find_file(root, "generate_atlas.py", "pointed_dripstone_up_tip")
        targets = [
            (find_file(root, "Chunk.hpp", "PointedDripstoneUpTip"), patch_chunk_hpp),
            (find_file(root, "Chunk.cpp", "PointedDripstoneUpTip"), patch_chunk_cpp),
            (find_file(root, "TextureAtlasLayout.hpp"), patch_atlas_layout),
            (atlas_script, patch_generate_atlas),
            (find_file(root, "WorldSave.cpp", "MaximumBlockId"), patch_worldsave_cpp),
            (find_file(root, "BlockInteraction.cpp", "clearDripstoneColumn"),
             patch_block_interaction),
        ]
    except PatchError as error:
        print("ERROR: %s\n(run apply_dripstone_blocks.py first if the pointed blocks are missing)"
              % error)
        return 1

    tests = None
    try:
        tests = find_file(root, "TextureAtlasTests.py", "(120, %d)" % (OLD_BLOCK_ROWS * 20))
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
        print("%d file(s) restored. (generated PNGs, if any, are left in place)" % count)
        return 0

    try:
        if MARKER in find_file(root, "Chunk.hpp").read_text(encoding="utf-8"):
            print("%s is already applied - nothing to do." % MARKER)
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
    try:
        made = make_textures(source, args.dry_run) if args.make_textures else []
    except PatchError as error:
        print("ERROR: %s\nNothing was written." % error)
        return 1
    missing = [rel for _n, rel, _l, _s, _f in NEW_TILES
               if not any(source.rglob(Path(rel).name)) and not any(
                   Path(rel).name == m.name for m in made)]
    if missing:
        print("ERROR: these textures were not found under %s:" % source)
        for rel in missing:
            print("   " + rel)
        print("Copy them there, or run again with --make-textures to build placeholders.")
        print("Nothing was written.")
        return 1

    if args.dry_run:
        for patch in patches:
            print("ok (dry run): %s" % patch.path.name)
        for target in made:
            print("would make texture: %s" % target.relative_to(root))
        print("\nAll patches apply cleanly. Nothing was written.")
        return 0

    for patch in patches:
        patch.write()
        print("patched %s" % patch.path.relative_to(root))
    for target in made:
        print("made placeholder texture %s" % target.relative_to(root))
    if tests is None:
        print("note: no TextureAtlasTests.py with a '(120, %d)' check was found; if a test "
              "checks the atlas height, change it to (120, %d)."
              % (OLD_BLOCK_ROWS * 20, NEW_BLOCK_ROWS * 20))
    if args.run_atlas:
        print("\nRunning generate_atlas.py ...")
        return subprocess.run([sys.executable, str(atlas_script)],
                              cwd=str(atlas_script.parent)).returncode
    print("\nNext: python3 %s   (rebuilds atlas.png), then rebuild the game."
          % atlas_script.relative_to(root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
