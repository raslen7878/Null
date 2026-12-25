#!/usr/bin/env python3
"""
Run from the project root, after apply_furnace.py and apply_furnace_fix2.py.

  1. Recipe book: the page buttons / page number no longer overlap the last recipe row
     (the grid moves up 2 units, the buttons sit right below it).
  2. Charcoal: smelt any log in the furnace; it is a fuel (80 s, like coal).
  3. Glass: smelt sand in the furnace. Glass is see-through: blocks behind it stay visible.
     Breaking glass gives the glass block back.
  4. UI atlas gets a 5th row (room for the next items), block atlas gets the glass tile.
Backups: <file>.before_glass. All-or-nothing; atlases are regenerated at the end
(use --skip-atlas to avoid that).
"""
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(".")
for arg in sys.argv[1:]:
    if not arg.startswith("--"):
        root = Path(arg)
skip_atlas = "--skip-atlas" in sys.argv

EDITS = {}

EDITS["src/InventoryUI.cpp"] = [
("""                       46.0f + 25.0f * static_cast<float>(slot / RecipeBookColumns),""",
 """                       44.0f + 25.0f * static_cast<float>(slot / RecipeBookColumns),"""),
("bookGuiRect(layout, 38.0f, 137.0f, 12.0f, 17.0f)", "bookGuiRect(layout, 38.0f, 146.0f, 12.0f, 17.0f)"),
("bookGuiRect(layout, 93.0f, 137.0f, 12.0f, 17.0f)", "bookGuiRect(layout, 93.0f, 146.0f, 12.0f, 17.0f)"),
("layout.book.y + 141.0f * s, label.c_str(), s,", "layout.book.y + 150.5f * s, label.c_str(), s,"),
("""           || item == CraftItem::IronIngot) {""",
 """           || item == CraftItem::IronIngot
           || item == CraftItem::Charcoal) {"""),
("""        : item == CraftItem::IronIngot ? UiTextureTile::IronIngot
""",
 """        : item == CraftItem::IronIngot ? UiTextureTile::IronIngot
        : item == CraftItem::Charcoal ? UiTextureTile::Charcoal
"""),
]

EDITS["src/TextureAtlas.hpp"] = [("    IronIngot,\n};", "    IronIngot,\n    Charcoal,\n};")]
EDITS["src/TextureAtlasLayout.hpp"] = [("constexpr int UiRows = 4;", "constexpr int UiRows = 5;")]

EDITS["src/Inventory.hpp"] = [
("    Furnace = 11", "    Furnace = 11,\n    Charcoal = 12"),
("        && item <= CraftItem::Furnace;", "        && item <= CraftItem::Charcoal;"),
]

EDITS["src/Inventory.cpp"] = [
("""        || type == Block::Furnace;""", """        || type == Block::Furnace
        || type == Block::Glass;"""),
("""    case Block::LitFurnace: return "Furnace";""",
 """    case Block::LitFurnace: return "Furnace";
    case Block::Glass: return "Glass";"""),
("""    case CraftItem::Furnace: return "Furnace";""",
 """    case CraftItem::Furnace: return "Furnace";
    case CraftItem::Charcoal: return "Charcoal";"""),
]

EDITS["src/Chunk.hpp"] = [
("    LitFurnace = 23\n};", "    LitFurnace = 23,\n    Glass = 24\n};"),
("    FurnaceSide,\n    FurnaceTop\n};", "    FurnaceSide,\n    FurnaceTop,\n    Glass\n};"),
("""                        if (getWorldBlock(worldX + directions[face][0],
                                          y + directions[face][1],
                                          worldZ + directions[face][2]) == Block::Air) {""",
"""                        const Block neighbor = getWorldBlock(worldX + directions[face][0],
                                                             y + directions[face][1],
                                                             worldZ + directions[face][2]);
                        // Glass is see-through: the faces behind it must be drawn.
                        if (neighbor == Block::Air
                            || (neighbor == Block::Glass && block != Block::Glass)) {"""),
]

EDITS["src/Chunk.cpp"] = [(
"""    if (block == Block::Furnace || block == Block::LitFurnace) {""",
"""    if (block == Block::Glass) return TextureTile::Glass;
    if (block == Block::Furnace || block == Block::LitFurnace) {""")]

EDITS["src/WorldSave.cpp"] = [(
"static_cast<std::uint8_t>(Block::LitFurnace);", "static_cast<std::uint8_t>(Block::Glass);")]
EDITS["src/DroppedItems.hpp"] = [(
"static_cast<std::size_t>(Block::LitFurnace) + 1;", "static_cast<std::size_t>(Block::Glass) + 1;")]
EDITS["src/DroppedItems.cpp"] = [(
"blockId <= static_cast<int>(Block::LitFurnace); ++blockId) {",
"blockId <= static_cast<int>(Block::Glass); ++blockId) {")]

EDITS["src/SoundManager.cpp"] = [(
"""    case Block::LitFurnace:
        category = SoundCategory::Stone;""",
"""    case Block::LitFurnace:
    case Block::Glass:
        category = SoundCategory::Stone;""")]

EDITS["src/Furnace.cpp"] = [
("""        if (stack.craftItem == CraftItem::Coal) return 80.0f;""",
 """        if (stack.craftItem == CraftItem::Coal
            || stack.craftItem == CraftItem::Charcoal) return 80.0f;"""),
("""    if (input.type == Block::Cobblestone) {
        result = ItemStack{Block::Stone, 1};
        return true;
    }""",
"""    if (input.type == Block::Cobblestone) {
        result = ItemStack{Block::Stone, 1};
        return true;
    }
    if (input.type == Block::Sand) {
        result = ItemStack{Block::Glass, 1};
        return true;
    }
    if (input.type == Block::Wood || input.type == Block::JungleLog
        || input.type == Block::AcaciaLog) {
        result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::Charcoal};
        return true;
    }"""),
]

EDITS["assets/textures/generate_atlas.py"] = [
("UI_ROWS = 4", "UI_ROWS = 5"),
("""    ("blocks/furnace_top.png", "Furnace top"),
)""",
"""    ("blocks/furnace_top.png", "Furnace top"),
    ("blocks/glass.png", "Glass"),
)"""),
("""    ("items/iron_ingot.png", "Iron ingot"),
)""",
"""    ("items/iron_ingot.png", "Iron ingot"),
    ("items/charcoal.png", "Charcoal"),
)"""),
("""    "items/iron_ingot.png",
}""",
"""    "items/iron_ingot.png",
    "items/charcoal.png",
}"""),
]

EDITS["tests/TextureAtlasTests.py"] = [("(132, 88)", "(132, 110)")]
OPTIONAL = {"tests/TextureAtlasTests.py"}

texts = {}
for name, edits in EDITS.items():
    path = root / name
    if not path.is_file():
        if name in OPTIONAL:
            print("skipping (not found):", name)
            continue
        sys.exit(f"ERROR: {path} not found (run from the project root)")
    text = path.read_text(encoding="utf-8")
    skipped = False
    for old, new in edits:
        found = text.count(old)
        if found != 1:
            if name in OPTIONAL:
                print(f"skipping {name}: anchor matched {found} times")
                skipped = True
                break
            sys.exit(f"ERROR: in {name} an anchor matched {found} times (expected 1):\n"
                     f"{old[:160]}...\nNothing was changed. Did you run apply_furnace.py "
                     "and apply_furnace_fix2.py first?")
        text = text.replace(old, new)
    if not skipped:
        texts[name] = text

for name, text in texts.items():
    path = root / name
    shutil.copy2(path, str(path) + ".before_glass")
    path.write_text(text, encoding="utf-8")
    print("patched", path)

if not skip_atlas:
    textures = root / "assets" / "textures"
    for atlas in ("atlas.png", "ui_atlas.png"):
        if (textures / atlas).is_file():
            shutil.copy2(textures / atlas, textures / (atlas + ".before_glass"))
    result = subprocess.run([sys.executable, "generate_atlas.py"], cwd=textures)
    print("atlases regenerated" if result.returncode == 0
          else "WARNING: generate_atlas.py failed; run it yourself from assets/textures")
print("Done. Rebuild: cmake --build build")
