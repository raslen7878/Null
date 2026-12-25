#!/usr/bin/env python3
"""Anvil, stage 1: block, textures, recipe, placing, dropping.
Run from the project root. All anchors are checked first; nothing is written if one fails."""
import re, sys
from pathlib import Path

ROOT = Path.cwd()
files, errors = {}, []

def find(name):
    for p in (ROOT / "src" / name, ROOT / name, ROOT / "src/redstone" / name,
              ROOT / "assets/textures" / name):
        if p.is_file():
            return p
    errors.append(f"file not found: {name}")

def edit(name, pattern, make, label, count=1):
    path = find(name)
    if not path:
        return
    text = files.get(path) or path.read_bytes().decode("utf-8")
    found = list(re.finditer(pattern, text))
    if len(found) != count:
        errors.append(f"{name}: '{label}' matched {len(found)} times")
        return
    for m in reversed(found):
        new = make(m.group(0))
        if "\r\n" in text:
            new = new.replace("\r\n", "\n").replace("\n", "\r\n")
        text = text[:m.start()] + new + text[m.end():]
    files[path] = text

def before(name, pattern, code, label):
    edit(name, pattern, lambda s: code + s, label)

def after(name, pattern, code, label):
    edit(name, pattern, lambda s: s + code, label)

chunk = find("Chunk.hpp")
if chunk and "AnvilState0" in chunk.read_text(encoding="utf-8"):
    sys.exit("Already applied.")

# Block ids (appended at the end) and atlas tiles
after("Chunk.hpp", r"BannerStateLast = BannerState0 \+ 319",
      ",\n    AnvilState0, // ANVIL: damage (3) x axis (2)\n    AnvilStateLast = AnvilState0 + 5", "block ids")
edit("Chunk.hpp", r"static_cast<std::size_t>\(Block::BannerStateLast\) \+",
     lambda s: s.replace("BannerStateLast", "AnvilStateLast"), "BlockCount")
after("Chunk.hpp", r"BellSide,\s+BellBottom",
      ",\n    AnvilSide, // ANVIL: tiles 807..810\n    AnvilTop,\n    ChippedAnvilTop,\n    DamagedAnvilTop", "tiles")
before("Chunk.hpp", r"// BELL\r?\nenum BellAttach",
       "// ANVIL\ninline bool isAnvilBlock(Block block) {\n"
       "    return block >= Block::AnvilState0 && block <= Block::AnvilStateLast;\n}\n"
       "inline int anvilDamage(Block block) {\n"
       "    return (static_cast<int>(block) - static_cast<int>(Block::AnvilState0)) / 2;\n}\n"
       "// 0 = long side along x, 1 = along z\n"
       "inline int anvilAxis(Block block) {\n"
       "    return (static_cast<int>(block) - static_cast<int>(Block::AnvilState0)) % 2;\n}\n", "helpers")

# Light and face culling: the anvil is not a full cube
edit("Chunk.hpp", r"isBellBlock\(block\) \|\| isBannerBlock\(block\)\) \{",
     lambda s: s.replace(") {", " || isAnvilBlock(block)) {"), "sky light")
edit("Chunk.hpp", r"return block != Block::Air && !isBellBlock\(block\)",
     lambda s: s + " && !isAnvilBlock(block)", "ambient light")
edit("Chunk.hpp", r"\|\| isBellBlock\(other\) // BELL",
     lambda s: s + "\n                      || isAnvilBlock(other) // ANVIL", "face hiding", 2)

# Shape
before("Chunk.hpp", r"if \(block == Block::Stonecutter\) \{",
       "if (isAnvilBlock(block)) { // ANVIL\n"
       "                        addAnvil(vertices, worldX, y, worldZ, block,\n"
       "                                 blockFaceLight(BlockFace::Top,\n"
       "                                                columnSkyLight[static_cast<std::size_t>(y)]));\n"
       "                        continue;\n                    }\n\n                    ", "mesh")
before("Chunk.hpp", r"static void addStonecutter\(",
       "static void addAnvil(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
       "                         Block block, float light); // ANVIL\n    ", "declaration")
before("Chunk.cpp", r"void Chunk::addStonecutter\(",
"""void Chunk::addAnvil(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block,
                     float light) {
    const bool alongZ = anvilAxis(block) == 1;
    // Sizes in pixels: "length" runs along the long side, "width" across it.
    const auto box = [&](float length, float width, float y0, float y1) {
        const float hx = (alongZ ? width : length) / 32.0f;
        const float hz = (alongZ ? length : width) / 32.0f;
        addTextureBox(vertices, worldX, y, worldZ, 0.5f - hx, y0 / 16.0f, 0.5f - hz,
                      0.5f + hx, y1 / 16.0f, 0.5f + hz, TextureTile::AnvilSide, light);
    };
    box(12.0f, 12.0f, 0.0f, 4.0f); // base
    box(10.0f, 8.0f, 4.0f, 5.0f);
    box(8.0f, 4.0f, 5.0f, 10.0f);  // neck
    box(16.0f, 10.0f, 10.0f, 16.0f); // head
    constexpr float tint[4][4] = {{1, 1, 1, 0}, {1, 1, 1, 0}, {1, 1, 1, 0}, {1, 1, 1, 0}};
    const float sx = alongZ ? 0.625f : 1.0f;
    const float sz = alongZ ? 1.0f : 0.625f;
    addLodFace(vertices, worldX + 0.5f - sx / 2, y + 1.0f, worldZ + 0.5f - sz / 2,
               static_cast<int>(BlockFace::Top),
               textureForBlock(block, static_cast<int>(BlockFace::Top)), sx, 0.002f, sz,
               light, tint);
}

""", "definition")
before("Chunk.cpp", r"if \(block == Block::Grindstone\)\s+return face",
       "if (isAnvilBlock(block)) { // ANVIL\n"
       "        if (face != static_cast<int>(BlockFace::Top)) return TextureTile::AnvilSide;\n"
       "        return anvilDamage(block) == 0   ? TextureTile::AnvilTop\n"
       "               : anvilDamage(block) == 1 ? TextureTile::ChippedAnvilTop\n"
       "                                         : TextureTile::DamagedAnvilTop;\n"
       "    }\n    ", "textures")

# Atlas: one more row
edit("generate_atlas.py", r"BLOCK_ROWS = 135", lambda s: "BLOCK_ROWS = 136", "rows")
edit("TextureAtlasLayout.hpp", r"BlockRows\s*[={]\s*135", lambda s: s[:-3] + "136", "BlockRows")
after("generate_atlas.py", r'\(806, "blocks/bell_bottom\.png", "Bell bottom"\),[^\n\r]*',
      "".join(f'\n    ({i}, "blocks/{f}.png", "{f}"),   # ANVIL' for i, f in
              enumerate(("anvil", "anvil_top", "chipped_anvil_top", "damaged_anvil_top"), 807)), "atlas list")

# Item, name, recipe
after("Inventory.cpp", r"bool Inventory::isValidBlock\(Block type\) \{",
      "\n    if (type == Block::AnvilState0)\n        return true; // ANVIL", "valid item")
before("Inventory.cpp", r'case Block::Stonecutter:\s+return "Stonecutter";',
       'case Block::AnvilState0:\n        return "Anvil";\n    ', "name")
before("Crafting.cpp", r"// BANNER: six wool of one colour over a stick\.",
       'addExtra("Anvil", {blockIngredient(Block::IronBlock), iron}, 3, 3,\n'
       "                 {{1, 1, 1, 0, 2, 0, 2, 2, 2}}, Block::AnvilState0, 1);\n        ", "recipe")

# Breaking, sound category, placing
before("BlockInteraction.cpp", r": isBellBlock\(actual\)\s+\? Block::BellState0",
       ": isAnvilBlock(actual) ? Block::AnvilState0 // ANVIL\n        ", "drop")
edit("BlockInteraction.cpp", r"actual == Block::IronChain \|\| actual == Block::Stonecutter \|\|",
     lambda s: s + " isAnvilBlock(actual) ||", "stone list")
edit("SoundManager.cpp", r"block == Block::Grindstone \|\| isBellBlock\(block\) \|\|",
     lambda s: s + " isAnvilBlock(block) ||", "sound")
before("main.cpp", r"\} else if \(!inventory\.selectedStack\(\)\.isCraftItem\(\) &&\s+"
       r"inventory\.selectedStack\(\)\.type == Block::BellState0\)",
       "} else if (!inventory.selectedStack().isCraftItem() &&\n"
       "                           inventory.selectedStack().type == Block::AnvilState0) { // ANVIL\n"
       "                    const Vec3 look = camera.forward();\n"
       "                    if (!player.intersectsBlock(target.placement.x, target.placement.y,\n"
       "                                                target.placement.z) &&\n"
       "                        placeSelectedBlock(world, inventory, target, false)) {\n"
       "                        if (std::abs(look.x) > std::abs(look.z))\n"
       "                            world.setBlockAtWorld(\n"
       "                                target.placement.x, target.placement.y, target.placement.z,\n"
       "                                static_cast<Block>(static_cast<int>(Block::AnvilState0) + 1));\n"
       "                        soundManager.playPlace(Block::AnvilState0);\n"
       "                    }\n                ", "placing")

if errors:
    sys.exit("Nothing was changed:\n  " + "\n  ".join(errors))
for path, text in files.items():
    path.with_name(path.name + ".bak_anvil").write_bytes(path.read_bytes())
    path.write_bytes(text.encode("utf-8"))
    print("patched", path.relative_to(ROOT))
