#!/usr/bin/env python3
"""SHAPED_BLOCKS update: the stonecutter of Minecraft (whole blocks, pieces, chains, copper x4).

For a game that already has apply_shapes.py applied (run it again after an older version of
this file: it only changes what is missing). It changes two files:
  * ShapedBlocks.hpp: the stonecutter part. A block is cut into
      - whole blocks: polished deepslate -> deepslate bricks / tiles, deepslate bricks -> tiles,
        polished tuff -> tuff bricks / chiseled tuff bricks, tuff bricks -> chiseled tuff bricks,
        stone bricks -> chiseled stone bricks;
      - the slab / stairs / wall of its own family AND of the families made from it (stone ->
        stone brick, granite -> polished granite, cobbled deepslate -> polished / bricks /
        tiles, tuff -> polished / bricks ...); a copper block gives the cut copper pieces x4
        (slab x8, stairs x4).
    Cut sandstone and cut red sandstone only have a slab, like Minecraft. Your own rows in
    ShapedFamilies are not touched.
  * Crafting.cpp: no crafted stairs for a material that has none.

    python3 apply_shapes_stonecutter.py [project_dir] [--dry-run | --undo]
"""
import os
import sys

BACKUP = ".before_cut"

SECTION = r'''// ---- stonecutter -----------------------------------------------------------------------------
// Like Minecraft. For the block in the stonecutter:
//  1. whole blocks of ShapedBlockCuttings (polished deepslate -> bricks, tiles ...),
//  2. the slab (x2), stairs (x1) and wall (x1) of its own family AND of the families made from it
//     (stone -> stone brick, granite -> polished granite, cobbled deepslate -> polished / bricks /
//     tiles, tuff -> polished / bricks ...). From a copper block the cut copper pieces come
//     x4 (slab x8, stairs x4).
// These recipes come after the ones the stonecutter already had for that block.
struct ShapedBlockCutting {
    Block input;
    Block result;   // a whole block, x1
};
inline constexpr ShapedBlockCutting ShapedBlockCuttings[] = {
    {Block::StoneBricks, Block::ChiseledStoneBricks},
    {Block::PolishedDeepslate, Block::DeepslateBricks},
    {Block::PolishedDeepslate, Block::DeepslateTiles},
    {Block::DeepslateBricks, Block::DeepslateTiles},
    {Block::PolishedTuff, Block::TuffBricks},
    {Block::PolishedTuff, Block::ChiseledTuffBricks},
    {Block::TuffBricks, Block::ChiseledTuffBricks},
};

struct ShapedCutting {
    Block input;    // the block in the stonecutter ...
    Block family;   // ... can also be cut into the pieces of the family with this source
    int multiplier{1};
};
inline constexpr ShapedCutting ShapedCuttings[] = {
    {Block::Stone, Block::StoneBricks},
    {Block::Sandstone, Block::CutSandstone},
    {Block::RedSandstone, Block::CutRedSandstone},
    {Block::Granite, Block::PolishedGranite},
    {Block::Diorite, Block::PolishedDiorite},
    {Block::Andesite, Block::PolishedAndesite},
    {Block::CobbledDeepslate, Block::PolishedDeepslate},
    {Block::CobbledDeepslate, Block::DeepslateBricks},
    {Block::CobbledDeepslate, Block::DeepslateTiles},
    {Block::PolishedDeepslate, Block::DeepslateBricks},
    {Block::PolishedDeepslate, Block::DeepslateTiles},
    {Block::DeepslateBricks, Block::DeepslateTiles},
    {Block::Tuff, Block::PolishedTuff},
    {Block::Tuff, Block::TuffBricks},
    {Block::PolishedTuff, Block::TuffBricks},
    {Block::CopperBlock, Block::CutCopperBlock, 4},
    {Block::ExposedCopperBlock, Block::ExposedCutCopperBlock, 4},
    {Block::WeatheredCopperBlock, Block::WeatheredCutCopperBlock, 4},
    {Block::OxidizedCopperBlock, Block::OxidizedCutCopperBlock, 4},
};

// 0 when `input` cannot be cut into the pieces of this family, else how many times the usual
// count (1, or 4 from a copper block).
inline int shapedCutMultiplier(int family, Block input) {
    const ShapedFamily& entry = ShapedFamilies[family];
    if (entry.woodType >= 0) return 0;   // wood is not cut in a stonecutter
    if (entry.source == input) return 1;
    for (const ShapedCutting& cutting : ShapedCuttings) {
        if (cutting.input == input && cutting.family == entry.source) return cutting.multiplier;
    }
    return 0;
}
inline bool shapedCutsFrom(int family, Block input) { return shapedCutMultiplier(family, input) > 0; }

inline int shapedBlockCutCount(Block input) {
    int count = 0;
    for (const ShapedBlockCutting& cutting : ShapedBlockCuttings) {
        if (cutting.input == input) ++count;
    }
    return count;
}

// The recipe-th piece recipe of `input` (after the whole-block ones): its family and kind
// (0 slab, 1 stairs, 2 wall).
inline bool shapedStonecutterPiece(Block input, int piece, int& familyOut, int& kindOut) {
    if (piece < 0) return false;
    int index = 0;
    for (int family = 0; family < ShapedFamilyCount; ++family) {
        if (!shapedCutsFrom(family, input)) continue;
        for (int kind = 0; kind < 3; ++kind) {
            if ((kind == 1 && !ShapedFamilies[family].stairs)
                || (kind == 2 && !ShapedFamilies[family].wall)) {
                continue;
            }
            if (index++ == piece) {
                familyOut = family;
                kindOut = kind;
                return true;
            }
        }
    }
    return false;
}
inline int shapedStonecutterCount(Block input) {
    int count = shapedBlockCutCount(input);
    for (int family = 0; family < ShapedFamilyCount; ++family) {
        if (!shapedCutsFrom(family, input)) continue;
        count += 1 + (ShapedFamilies[family].stairs ? 1 : 0) + (ShapedFamilies[family].wall ? 1 : 0);
    }
    return count;
}
inline Block shapedStonecutterResult(Block input, int recipe) {
    if (recipe < 0) return Block::Air;
    const int blocks = shapedBlockCutCount(input);
    if (recipe < blocks) {
        int index = 0;
        for (const ShapedBlockCutting& cutting : ShapedBlockCuttings) {
            if (cutting.input == input && index++ == recipe) return cutting.result;
        }
        return Block::Air;
    }
    int family = 0;
    int kind = 0;
    if (!shapedStonecutterPiece(input, recipe - blocks, family, kind)) return Block::Air;
    return kind == 0 ? shapedSlabBlock(family, ShapedBottom)
         : kind == 1 ? shapedStairsBlock(family, 0, ShapedBottom)
         : shapedWallBlock(family);
}
inline int shapedStonecutterOutputCount(Block input, int recipe) {
    if (recipe < 0) return 0;
    const int blocks = shapedBlockCutCount(input);
    if (recipe < blocks) return 1;
    int family = 0;
    int kind = 0;
    if (!shapedStonecutterPiece(input, recipe - blocks, family, kind)) return 0;
    return (kind == 0 ? 2 : 1) * shapedCutMultiplier(family, input);
}

'''


def find_file(root, name):
    hits = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("build", "worlds", "assets")]
        if name in files:
            hits.append(os.path.join(folder, name))
    hits.sort(key=lambda p: (0 if os.sep + "src" + os.sep in p else 1, len(p)))
    return hits[0] if hits else None


def patch_header(text):
    problems = []
    if "bool stairs{true};" not in text:
        old = "    bool wall;          // does this material have a wall?\n};"
        if text.count(old) != 1:
            problems.append("struct ShapedFamily (the 'bool wall;' line) not found")
        else:
            text = text.replace(old, "    bool wall;          // does this material have a wall?\n"
                                "    bool stairs{true};  // does it have stairs? (cut sandstone only has a slab, like Minecraft)\n};")
    for name, block in (("Cut Sandstone", "CutSandstone"), ("Cut Red Sandstone", "CutRedSandstone")):
        old_row = '{"%s", Block::%s, -1, false},' % (name, block)
        new_row = '{"%s", Block::%s, -1, false, false},' % (name, block)
        if text.count(old_row) == 1:
            text = text.replace(old_row, new_row)
        elif text.count(new_row) != 1:
            problems.append("row %r not found" % old_row)
    if "ShapedBlockCuttings" not in text:
        start = text.find("// ---- stonecutter ---")
        end = text.find("// ---- neighbours -> shape code")
        if start < 0 or end < start:
            problems.append("the stonecutter section of ShapedBlocks.hpp was not found")
        else:
            text = text[:start] + SECTION + text[end:]
    return text, problems


def patch_crafting(text):
    if "if (entry.stairs)" in text:
        return text, []
    old = ('            add(name + " Stairs", unit, 6, 3, 3, {1, 0, 0, 1, 1, 0, 1, 1, 1},\n'
           '                shapedStairsBlock(family, 0, ShapedBottom), 4);\n')
    new = ('            if (entry.stairs) {\n'
           '                add(name + " Stairs", unit, 6, 3, 3, {1, 0, 0, 1, 1, 0, 1, 1, 1},\n'
           '                    shapedStairsBlock(family, 0, ShapedBottom), 4);\n'
           '            }\n')
    if text.count(old) != 1:
        return text, ["the stairs recipe of Crafting.cpp was not found"]
    return text.replace(old, new), []


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        data = f.read()
    return data.replace("\r\n", "\n"), "\r\n" in data


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    root = args[0] if args else "."
    header = find_file(root, "ShapedBlocks.hpp")
    crafting = find_file(root, "Crafting.cpp")
    if header is None or crafting is None:
        sys.exit("ShapedBlocks.hpp / Crafting.cpp not found: run apply_shapes.py first.")
    if "--undo" in flags:
        for path in (header, crafting):
            if os.path.exists(path + BACKUP):
                with open(path + BACKUP, "rb") as saved, open(path, "wb") as target:
                    target.write(saved.read())
                os.remove(path + BACKUP)
                print("restored", path)
        return
    header_old, header_crlf = read(header)
    crafting_old, crafting_crlf = read(crafting)
    header_text, problems = patch_header(header_old)
    crafting_text, more = patch_crafting(crafting_old)
    problems += more
    if problems:
        print("Nothing was changed:")
        for problem in problems:
            print("  -", problem)
        sys.exit(1)
    changes = [(header, header_text, header_old, header_crlf),
               (crafting, crafting_text, crafting_old, crafting_crlf)]
    changes = [c for c in changes if c[1] != c[2]]
    if not changes:
        sys.exit("Already up to date.")
    if "--dry-run" in flags:
        print("dry run: %d file(s) can be patched" % len(changes))
        return
    for path, text, _, crlf in changes:
        if not os.path.exists(path + BACKUP):
            with open(path, "rb") as source, open(path + BACKUP, "wb") as backup:
                backup.write(source.read())
        with open(path, "w", encoding="utf-8", newline="") as target:
            target.write(text.replace("\n", "\r\n") if crlf else text)
        print("patched ", path)
    print("\nDone. Rebuild. Undo with: python3 apply_shapes_stonecutter.py --undo")


if __name__ == "__main__":
    main()
