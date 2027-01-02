#!/usr/bin/env python3
"""Adds MagmaBlock, the two Nether fungi and roots, Nether sprouts and twisting vines.

Also loads the textures of the Nether blocks added earlier (soul soil ... nether bricks),
which were never copied into the atlas. Run from the project root:
    python3 apply_nether_blocks.py
"""
import re
import sys
from pathlib import Path

MARKER = "NETHER_PLANTS"
NEW = ["MagmaBlock", "CrimsonFungus", "WarpedFungus", "CrimsonRoots", "WarpedRoots",
       "NetherSprouts", "TwistingVines"]
PLANTS = NEW[1:]
NAMES = ["Magma Block", "Crimson Fungus", "Warped Fungus", "Crimson Roots", "Warped Roots",
         "Nether Sprouts", "Twisting Vines"]

files = {}


def load(path):
    if path not in files:
        p = Path(path)
        if not p.exists():
            sys.exit(f"الملف غير موجود: {path} (شغّل السكربت من مجلد المشروع)")
        files[path] = [p.read_text(encoding="utf-8")] * 2  # [original, edited]
    return files[path][1]


def edit(path, pattern, make, what):
    """Replaces the first match of `pattern`; make(match) returns the new text."""
    text = load(path)
    m = re.search(pattern, text)
    if not m:
        sys.exit(f"لم أجد موضع التعديل ({what}) في {path} - لم يتغير أي ملف.")
    files[path][1] = text[:m.start()] + make(m) + text[m.end():]


def before(path, pattern, code, what):
    edit(path, pattern, lambda m: code + m.group(0), what)


def after(path, pattern, code, what):
    edit(path, pattern, lambda m: m.group(0) + code, what)


if MARKER in load("src/Chunk.hpp"):
    print("مطبّق من قبل، لا شيء للتغيير.")
    sys.exit(0)

# 1) Block ids: appended at the very end so saved worlds keep their ids.
def add_blocks(m):
    body = m.group(1).rstrip()
    if not re.sub(r"//[^\n]*", "", body).rstrip().endswith(","):
        body += ","
    return body + f"\n    // {MARKER}\n    " + ",\n    ".join(NEW) + "," + m.group(2)


edit("src/Chunk.hpp", r"(enum class Block\b[^{]*\{[\s\S]*?)(\n\};)", add_blocks, "enum Block")
edit("src/Chunk.hpp",
     r"(BlockCount\s*=\s*static_cast<std::size_t>\(\s*)Block::\w+",
     lambda m: m.group(1) + "Block::TwistingVines", "BlockCount")

# 2) Texture tiles 826..833 (after NetherBricks = 825).
edit("src/Chunk.hpp", r"(enum class TextureTile\s*:\s*int\s*\{[\s\S]*?)(\s*\};)",
     lambda m: m.group(1).rstrip().rstrip(",") + ",\n    " + f"// {MARKER}\n    "
     + ",\n    ".join(NEW + ["TwistingVinesPlant"]) + "," + m.group(2),
     "enum TextureTile")

# 3) Plants are drawn crossed and have no collision.
edit("src/Chunk.hpp",
     r"block\s*==\s*Block::TallDryGrass\s*\|\|\s*block\s*==\s*Block::TallDryGrassTop\s*;(\s*\})",
     lambda m: "block == Block::TallDryGrass || block == Block::TallDryGrassTop\n"
     "           || (block >= Block::CrimsonFungus && block <= Block::TwistingVines);"
     + m.group(1), "isPlantBlock")

# 4) Magma glows like in Minecraft (light level 3).
after("src/Chunk.hpp", r"inline float blockLightEmission\(Block block\)\s*\{",
      "\n    if (block == Block::MagmaBlock)\n        return 0.2f;", "light")

# 5) The top segment of a twisting vine uses the tip, the ones below use the stem.
after("src/Chunk.hpp", r"\?\s*TextureTile::Fire2\s*:",
      "\n                            block == Block::TwistingVines &&\n"
      "                                    blockAt(worldX, y + 1, worldZ) == Block::TwistingVines\n"
      "                                ? TextureTile::TwistingVinesPlant\n"
      "                                :", "vine mesh")

# 6) Which texture each block shows (also fixes nylium / debris sides and nether wart block).
code = "".join(f"    if (block == Block::{n})\n        return TextureTile::{n};\n" for n in NEW)
code += """    if (block == Block::NetherWartBlock)
        return TextureTile::NetherWartBlock;
    if (block == Block::WarpedNylium || block == Block::CrimsonNylium) {
        const bool warped = block == Block::WarpedNylium;
        if (face == static_cast<int>(BlockFace::Top))
            return warped ? TextureTile::WarpedNylium : TextureTile::CrimsonNylium;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::NetherrackTexture;
        return warped ? TextureTile::WarpedNyliumSide : TextureTile::CrimsonNyliumSide;
    }
    if (block == Block::AncientDebris)
        return face == static_cast<int>(BlockFace::Top) ||
                       face == static_cast<int>(BlockFace::Bottom)
                   ? TextureTile::AncientDebrisTop
                   : TextureTile::AncientDebrisSide;
"""
before("src/Chunk.cpp", r"[ \t]*if \(block == Block::SoulSoil\)", code, "textureForBlock")

# 7) Inventory.
before("src/Inventory.cpp", r"[ \t]*if \(type == Block::NetherBricks\)",
       "    if (type >= Block::MagmaBlock && type <= Block::TwistingVines)\n"
       "        return true;\n", "isValidBlock")
before("src/Inventory.cpp", r"[ \t]*case Block::NetherBricks:",
       "".join(f'    case Block::{b}:\n        return "{n}";\n' for b, n in zip(NEW, NAMES)),
       "display names")

# 8) Breaking a plant drops it.
before("src/BlockInteraction.cpp",
       r"[ \t]*case Block::RedMushroom:\s*case Block::BrownMushroom:\s*return block;",
       "".join(f"    case Block::{n}:\n" for n in PLANTS), "plantDrop")

# 9) Hardness and sounds.
before("src/Tools.cpp", r"[ \t]*if \(block == Block::CryingObsidian\)\s*return 50\.0f;",
       "    if (block == Block::MagmaBlock)\n        return 0.5f;\n", "hardness")
after("src/SoundManager.cpp",
      r"bool soundCategoryForBlock\(Block block,\s*SoundCategory\s*&\s*category\)\s*\{",
      "\n    if (block == Block::MagmaBlock) {\n        category = SoundCategory::Stone;\n"
      "        return true;\n    }\n"
      "    if (block >= Block::CrimsonFungus && block <= Block::TwistingVines) {\n"
      "        category = SoundCategory::Grass;\n        return true;\n    }", "sounds")

# 10) Atlas size: 834 tiles need 139 rows of 6.
edit("src/TextureAtlasLayout.hpp", r"constexpr int BlockRows = (\d+);",
     lambda m: f"constexpr int BlockRows = {max(139, int(m.group(1)))};", "BlockRows")

# 11) Load the textures at start-up.
LOADER = r"""    // NETHER_PLANTS: Nether block textures. A missing file only leaves that tile blank.
    {
        const std::pair<TextureTile, const char*> netherTiles[] = {
            {TextureTile::SoulSoil, "soul_soil.png"},
            {TextureTile::WarpedNyliumSide, "warped_nylium_side.png"},
            {TextureTile::WarpedNylium, "warped_nylium.png"},
            {TextureTile::WarpedWartBlock, "warped_wart_block.png"},
            {TextureTile::Shroomlight, "shroomlight.png"},
            {TextureTile::CrimsonNyliumSide, "crimson_nylium_side.png"},
            {TextureTile::CrimsonNylium, "crimson_nylium.png"},
            {TextureTile::NetherWartBlock, "nether_wart_block.png"},
            {TextureTile::AncientDebrisTop, "ancient_debris_top.png"},
            {TextureTile::AncientDebrisSide, "ancient_debris_side.png"},
            {TextureTile::NetherBricks, "nether_bricks.png"},
            {TextureTile::MagmaBlock, "magma.png"},
            {TextureTile::CrimsonFungus, "crimson_fungus.png"},
            {TextureTile::WarpedFungus, "warped_fungus.png"},
            {TextureTile::CrimsonRoots, "crimson_roots.png"},
            {TextureTile::WarpedRoots, "warped_roots.png"},
            {TextureTile::NetherSprouts, "nether_sprouts.png"},
            {TextureTile::TwistingVines, "twisting_vines.png"},
            {TextureTile::TwistingVinesPlant, "twisting_vines_plant.png"}};
        for (const auto& [tile, file] : netherTiles) {
            std::filesystem::path path = directory / file;
            if (!std::filesystem::exists(path)) // the Nether has its own copy
                path = std::filesystem::path("nether/assets/textures/block") / file;
            LoadedImage image;
            if (!loadPngRgba(path.string(), image)) {
                std::cerr << "Could not add Nether block texture '" << file << "'\n";
                continue;
            }
            if (image.height > image.width) { // animated strip: keep the first frame
                image.height = image.width;
                image.rgba.resize(static_cast<std::size_t>(image.width) * image.width * 4);
            }
            if (!copyAtlasTile(atlas, image, static_cast<int>(tile),
                               TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns))
                std::cerr << "Nether block texture does not fit the atlas: " << file << "\n";
        }
    }
"""
before("src/TextureAtlas.cpp", r"[ \t]*// CARTOGRAPHY_TABLE: a missing texture", LOADER,
       "patchBlockAtlas")

# 12) Nether drops (the first row of TwistingVines is the one used for placing).
rows = [(n, n) for n in NEW] + [("TwistingVinesPlant", "TwistingVines")]
existing = load("src/NetherDrops.hpp")
before("src/NetherDrops.hpp", r"[ \t]*// --- add your blocks above this line ---",
       "".join(f"        {{nether::Block::{n}, Block::{b}, CraftItem::None, 1}},\n"
               for n, b in rows if f"{{nether::Block::{n}," not in existing), "drop table")

for path, (original, edited) in files.items():
    if original != edited:
        Path(path + ".bak_nblocks").write_text(original, encoding="utf-8")
        Path(path).write_text(edited, encoding="utf-8")
        print("عُدّل:", path)

print("\nالآن نفّذ:\n  python3 assets/textures/generate_block_icon_map\n"
      "  python3 assets/textures/generate_atlas.py\n  cbuild")
