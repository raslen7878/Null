#!/usr/bin/env python3
"""Melon and pumpkin stems: seeds, planting, growth, fruit, recipes, icons.

Needs apply_beetroot_seeds.py and apply_beetroot_hand.py first.
Run from the project root:  python3 apply_stems.py          (apply)
                            python3 apply_stems.py --undo   (restore)
Then:                       python3 assets/textures/generate_atlas.py   and rebuild.
"""
import importlib.util
import shutil
import sys
from pathlib import Path

MARK = "MELON_STEMS"
SUFFIX = ".before_stems"
H, CC = "src/Chunk.hpp", "src/Chunk.cpp"
INV_H, INV_C = "src/Inventory.hpp", "src/Inventory.cpp"
BI, DR, UI, HAND = ("src/BlockInteraction.cpp", "src/DroppedItems.cpp",
                    "src/InventoryUI.cpp", "src/HandRenderer.hpp")
CR = "src/Crafting.cpp"
WS = "src/WorldSave.cpp"
ATLAS = "assets/textures/generate_atlas.py"
TEXTURES = Path("assets/textures")
NEEDED = ("blocks/melon_stem.png", "items/melon_seeds.png", "items/pumpkin_seeds.png")
TINTED = TEXTURES / "blocks/stem_green.png"

# (file, old text, new text)
EDITS = [
    ('src/Chunk.hpp',
     '    ActivatorRailStateLast = ActivatorRailState0 + 11\n};',
     '    ActivatorRailStateLast = ActivatorRailState0 + 11,\n    // MELON_STEMS: appended to keep saved block IDs.\n    MelonStem0, MelonStem7 = MelonStem0 + 7,\n    PumpkinStem0, PumpkinStem7 = PumpkinStem0 + 7\n};'),
    ('src/Chunk.hpp',
     'static_cast<std::size_t>(Block::ActivatorRailStateLast) +',
     'static_cast<std::size_t>(Block::PumpkinStem7) +'),
    ('src/Chunk.hpp',
     '    ActivatorRailOnTexture\n};',
     '    ActivatorRailOnTexture,\n    StemTexture   // MELON_STEMS: tile 697\n};'),
    ('src/Chunk.hpp',
     'inline bool isCropBlock(Block block) {\n    return ',
     'inline bool isStemBlock(Block block) {   // MELON_STEMS\n    return block >= Block::MelonStem0 && block <= Block::PumpkinStem7;\n}\n\ninline bool isCropBlock(Block block) {\n    return isStemBlock(block) || '),
    ('src/Chunk.hpp',
     'inline int cropGrowthStage(Block block) {\n',
     'inline int cropGrowthStage(Block block) {\n    if (isStemBlock(block))   // MELON_STEMS\n        return (static_cast<int>(block) - static_cast<int>(Block::MelonStem0)) % 8;\n'),
    ('src/Chunk.hpp',
     '    const int clamped = std::clamp(stage, 0, 7);\n    if (isWheatCrop(crop)) {\n',
     '    const int clamped = std::clamp(stage, 0, 7);\n    if (isStemBlock(crop))   // MELON_STEMS\n        return static_cast<Block>(static_cast<int>(crop) - cropGrowthStage(crop) + clamped);\n    if (isWheatCrop(crop)) {\n'),
    ('src/Chunk.cpp',
     '    if (block >= Block::BeetrootStage0 && block <= Block::BeetrootStage3)\n        return static_cast<TextureTile>(',
     '    if (isStemBlock(block)) return TextureTile::StemTexture;   // MELON_STEMS\n    if (block >= Block::BeetrootStage0 && block <= Block::BeetrootStage3)\n        return static_cast<TextureTile>('),
    ('src/Inventory.hpp',
     '    Count = 211\n',
     '    MelonSeeds = 211,   // MELON_STEMS\n    PumpkinSeeds = 212,\n    Count = 213\n'),
    ('src/Inventory.cpp',
     '    case CraftItem::MelonSlice:\n        return "Melon Slice";',
     '    case CraftItem::MelonSeeds:   // MELON_STEMS\n        return "Melon Seeds";\n    case CraftItem::PumpkinSeeds:\n        return "Pumpkin Seeds";\n    case CraftItem::MelonSlice:\n        return "Melon Slice";'),
    ('src/BlockInteraction.cpp',
     '        case CraftItem::BeetrootSeeds: // BEETROOT_SEEDS\n',
     '        case CraftItem::MelonSeeds:   // MELON_STEMS\n        case CraftItem::PumpkinSeeds:\n        case CraftItem::BeetrootSeeds: // BEETROOT_SEEDS\n'),
    ('src/BlockInteraction.cpp',
     'item == CraftItem::BeetrootSeeds; // BEETROOT_SEEDS',
     'item == CraftItem::MelonSeeds || item == CraftItem::PumpkinSeeds ||   // MELON_STEMS\n           item == CraftItem::BeetrootSeeds; // BEETROOT_SEEDS'),
    ('src/BlockInteraction.cpp',
     '    if (item == CraftItem::BeetrootSeeds)\n        return Block::BeetrootStage0;',
     '    if (item == CraftItem::MelonSeeds)\n        return Block::MelonStem0;   // MELON_STEMS\n    if (item == CraftItem::PumpkinSeeds)\n        return Block::PumpkinStem0;\n    if (item == CraftItem::BeetrootSeeds)\n        return Block::BeetrootStage0;'),
    ('src/BlockInteraction.cpp',
     '    if (stage < 0)\n        return 0;\n    if (crop >= Block::BeetrootStage0',
     '    if (stage < 0)\n        return 0;\n    if (isStemBlock(crop)) {   // MELON_STEMS: a broken stem gives one seed\n        const CraftItem seed = crop <= Block::MelonStem7\n            ? CraftItem::MelonSeeds : CraftItem::PumpkinSeeds;\n        return droppedItems.spawnCraftStack(seed, 1, position) ? 1 : -1;\n    }\n    if (crop >= Block::BeetrootStage0'),
    ('src/BlockInteraction.cpp',
     '    // Saplings grow on slower random ticks than crops.',
     '    // MELON_STEMS: a full-grown stem puts one fruit on a free side.\n    for (int x = centerX - ScanRadius; x <= centerX + ScanRadius; ++x) {\n        for (int z = centerZ - ScanRadius; z <= centerZ + ScanRadius; ++z) {\n            for (int y = std::max(1, centerY - ScanDepth);\n                 y <= centerY + ScanDepth && y < Chunk::Height; ++y) {\n                Block stem = Block::Air;\n                if (!world.tryGetBlockAtWorld(x, y, z, stem)\n                    || (stem != Block::MelonStem7 && stem != Block::PumpkinStem7)\n                    || !randomDrop(300)) continue;\n                const Block fruit = stem == Block::MelonStem7 ? Block::Melon : Block::Pumpkin;\n                constexpr int Side[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};\n                bool hasFruit = false;\n                for (const auto& s : Side) {\n                    Block near = Block::Air;\n                    if (world.tryGetBlockAtWorld(x + s[0], y, z + s[1], near) && near == fruit)\n                        hasFruit = true;\n                }\n                if (hasFruit) continue;\n                const auto& side = Side[randomInt(0, 3)];\n                Block space = Block::Air;\n                Block ground = Block::Air;\n                if (world.tryGetBlockAtWorld(x + side[0], y, z + side[1], space)\n                    && space == Block::Air\n                    && world.tryGetBlockAtWorld(x + side[0], y - 1, z + side[1], ground)\n                    && (ground == Block::Dirt || ground == Block::Grass\n                        || ground == Block::CoarseDirt || isFarmlandBlock(ground))) {\n                    world.setBlockAtWorld(x + side[0], y, z + side[1], fruit);\n                }\n            }\n        }\n    }\n\n    // Saplings grow on slower random ticks than crops.'),
    ('src/Crafting.cpp',
     '        // CRAFTER: addExtra handles three',
     '        addExtraItem("Melon Seeds", {itemIngredient(CraftItem::MelonSlice)}, 1, 1,   // MELON_STEMS\n                     {{1, 0, 0, 0, 0, 0, 0, 0, 0}}, CraftItem::MelonSeeds, 1, true);\n        addExtraItem("Pumpkin Seeds", {blockIngredient(Block::Pumpkin)}, 1, 1,\n                     {{1, 0, 0, 0, 0, 0, 0, 0, 0}}, CraftItem::PumpkinSeeds, 4, true);\n        // CRAFTER: addExtra handles three'),
    ('src/DroppedItems.cpp',
     '    case CraftItem::Beetroot:\n        return 311;',
     '    case CraftItem::MelonSeeds:   // MELON_STEMS\n        return 318;\n    case CraftItem::PumpkinSeeds:\n        return 319;\n    case CraftItem::Beetroot:\n        return 311;'),
    ('src/HandRenderer.hpp',
     '            case CraftItem::Beetroot:\n',
     '            case CraftItem::MelonSeeds:   // MELON_STEMS\n                return 318;\n            case CraftItem::PumpkinSeeds:\n                return 319;\n            case CraftItem::Beetroot:\n'),
    ('src/InventoryUI.cpp',
     '    if (item == CraftItem::Beetroot || item == CraftItem::BeetrootSeeds) {',
     '    if (item == CraftItem::MelonSeeds || item == CraftItem::PumpkinSeeds) {   // MELON_STEMS\n        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(\n            item == CraftItem::MelonSeeds ? 318 : 319);\n        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true,\n                r.u0, r.vTop, r.u1, r.vBottom);\n        return;\n    }\n    if (item == CraftItem::Beetroot || item == CraftItem::BeetrootSeeds) {'),
    ('assets/textures/generate_atlas.py',
     '    (311, "items/beetroot.png"',
     '    (318, "items/melon_seeds.png", "Melon seeds"),   # MELON_STEMS\n    (319, "items/pumpkin_seeds.png", "Pumpkin seeds"),\n    (311, "items/beetroot.png"'),
    ('assets/textures/generate_atlas.py',
     '    (688, "blocks/crafter_west_triggered.png"',
     '    (697, "blocks/stem_green.png", "Melon / pumpkin stem"),   # MELON_STEMS\n    (688, "blocks/crafter_west_triggered.png"'),
    ('src/WorldSave.cpp',
     'static_cast<std::uint16_t>(Block::RedstonePressurePlateStateLast);',
     'static_cast<std::uint16_t>(BlockCount - 1);   // MELON_STEMS: every known block'),
]


def make_stem_texture():
    """The vanilla stem texture is grey; write a green copy of it."""
    spec = importlib.util.spec_from_file_location("atlas_tool", ATLAS)
    atlas = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(atlas)
    rows = atlas.read_rgba_png(TEXTURES / "blocks/melon_stem.png")
    tint = (110, 190, 60)
    green = []
    for row in rows:
        new = bytearray(row)
        for i in range(0, len(new), 4):
            for c in range(3):
                new[i + c] = new[i + c] * tint[c] // 255
        green.append(bytes(new))
    atlas.write_png(TINTED, green, len(green[0]) // 4)


def main():
    names = sorted({name for name, _, _ in EDITS})
    missing = [name for name in names if not Path(name).is_file()]
    if missing:
        sys.exit("Run from the project root. Missing: " + ", ".join(missing))

    if "--undo" in sys.argv:
        for name in names:
            backup = Path(name + SUFFIX)
            if backup.is_file():
                shutil.move(backup, name)
                Path(name).touch()
                print("restored", name)
        return

    absent = [t for t in NEEDED if not (TEXTURES / t).is_file()]
    if absent:
        sys.exit(f"Missing under {TEXTURES}: " + ", ".join(absent))
    text = {name: Path(name).read_text(encoding="utf-8") for name in names}
    if any(MARK in t for t in text.values()):
        sys.exit("Already applied.")
    for name, old, new in EDITS:
        count = text[name].count(old)
        if count != 1:
            sys.exit(f"{name}: expected 1 match, found {count}: {old!r}\nNothing was changed.")
        text[name] = text[name].replace(old, new)
    make_stem_texture()
    for name in names:
        shutil.copy2(name, name + SUFFIX)
        Path(name).write_text(text[name], encoding="utf-8")
        print("patched", name)
    print("Now run: python3 assets/textures/generate_atlas.py  then rebuild.")


if __name__ == "__main__":
    main()
