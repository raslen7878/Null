#!/usr/bin/env python3
"""SPEARS: adds the Wooden, Stone, Copper, Iron, Golden and Diamond spear.

Phase 1 = the items themselves (no Netherite yet, no Lunge / charge attack):
  * ToolType      : 6 new values appended after Brush (old saves keep their ids)
  * Tools.cpp     : durability, damage, cooldown, knockback, durability loss
  * Crafting      : 6 recipes, 2 sticks leaning to the bottom-left, head in the top-right
  * UI atlas      : 6 icons at tiles 297..302 (UiRows 45 -> 51)
  * InventoryUI   : icon switch
  * main.cpp      : a spear reaches 1.5 blocks further than other weapons

Usage (from the project root, the folder that contains src/ and generate_atlas.py):
    python3 apply_spears.py            # patch
    python3 generate_atlas.py          # rebuild ui_atlas.png (needs assets/textures/items/*_spear.png)

Safe to run twice: every patch is skipped when its marker is already there.
Every patched file gets a <name>.before_spears backup, like your other patches.
"""

import shutil
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
SRC = ROOT / "src"
MARKER = "SPEARS"

applied = []
skipped = []


def patch(path, edits):
    """edits = [(old, new), ...]; every `old` must occur exactly once."""
    text = path.read_text(encoding="utf-8")
    if MARKER in text:
        skipped.append(path.name)
        return
    for old, new in edits:
        count = text.count(old)
        if count != 1:
            raise SystemExit(
                f"{path}: expected the anchor exactly once, found {count}:\n{old!r}")
        text = text.replace(old, new)
    backup = path.with_name(path.name + ".before_spears")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(text, encoding="utf-8")
    applied.append(path.name)


# --------------------------------------------------------------------- Tools.hpp
patch(SRC / "Tools.hpp", [(
    "    NetheriteSword,\n    Brush\n};\n",
    "    NetheriteSword,\n    Brush,\n"
    "    // SPEARS: appended to preserve the saved tool ids.\n"
    "    WoodenSpear,\n    StoneSpear,\n    CopperSpear,\n    IronSpear,\n"
    "    GoldSpear,\n    DiamondSpear\n};\n\n"
    "inline bool isSpearTool(ToolType tool) {   // SPEARS\n"
    "    return tool >= ToolType::WoodenSpear && tool <= ToolType::DiamondSpear;\n}\n",
)])

# --------------------------------------------------------------------- Tools.cpp
patch(SRC / "Tools.cpp", [
    # definitions table: 37 -> 43 entries
    ("constexpr std::array<ToolDefinition, 37> Definitions{{",
     "constexpr std::array<ToolDefinition, 43> Definitions{{"),
    ('    {ToolType::Brush, "Brush", 64, 1.0f, BlockCategory::Weapon, 0}\n}};',
     '    {ToolType::Brush, "Brush", 64, 1.0f, BlockCategory::Weapon, 0},\n'
     '    // SPEARS: name, durability, mining speed (unused), category, level\n'
     '    {ToolType::WoodenSpear, "Wooden Spear", 59, 1.0f, BlockCategory::Weapon, 0},\n'
     '    {ToolType::StoneSpear, "Stone Spear", 131, 1.0f, BlockCategory::Weapon, 1},\n'
     '    {ToolType::CopperSpear, "Copper Spear", 190, 1.0f, BlockCategory::Weapon, 1},\n'
     '    {ToolType::IronSpear, "Iron Spear", 250, 1.0f, BlockCategory::Weapon, 2},\n'
     '    {ToolType::GoldSpear, "Golden Spear", 32, 1.0f, BlockCategory::Weapon, 0},\n'
     '    {ToolType::DiamondSpear, "Diamond Spear", 1561, 1.0f, BlockCategory::Weapon, 3}\n}};'),
    # jab damage
    ("    case ToolType::NetheriteSword:\n        return 8.0f;\n",
     "    case ToolType::NetheriteSword:\n        return 8.0f;\n"
     "    // SPEARS: jab damage\n"
     "    case ToolType::WoodenSpear:\n    case ToolType::GoldSpear:\n        return 1.0f;\n"
     "    case ToolType::StoneSpear:\n    case ToolType::CopperSpear:\n        return 2.0f;\n"
     "    case ToolType::IronSpear:\n        return 3.0f;\n"
     "    case ToolType::DiamondSpear:\n        return 4.0f;\n"),
    # cooldown in seconds
    ("    case ToolType::Brush:\n    case ToolType::Shears:\n        return 1.0f;\n"
     "    case ToolType::None:\n        return 0.25f;\n",
     "    // SPEARS: the better the head, the slower the jab\n"
     "    case ToolType::WoodenSpear:\n        return 0.649f;\n"
     "    case ToolType::StoneSpear:\n        return 0.752f;\n"
     "    case ToolType::CopperSpear:\n        return 0.847f;\n"
     "    case ToolType::IronSpear:\n    case ToolType::GoldSpear:\n        return 0.952f;\n"
     "    case ToolType::DiamondSpear:\n        return 1.053f;\n"
     "    case ToolType::Brush:\n    case ToolType::Shears:\n        return 1.0f;\n"
     "    case ToolType::None:\n        return 0.25f;\n"),
    # knockback
    ("    case ToolType::Brush:\n    case ToolType::Shears:\n    case ToolType::None:\n"
     "        return 3.0f;\n    }\n",
     "    case ToolType::WoodenSpear:   // SPEARS\n    case ToolType::StoneSpear:\n"
     "    case ToolType::CopperSpear:\n    case ToolType::IronSpear:\n"
     "    case ToolType::GoldSpear:\n    case ToolType::DiamondSpear:\n        return 3.5f;\n"
     "    case ToolType::Brush:\n    case ToolType::Shears:\n    case ToolType::None:\n"
     "        return 3.0f;\n    }\n"),
    # durability lost per hit (1, like a sword)
    ("    case ToolType::NetheriteSword:\n        return 1;\n",
     "    case ToolType::NetheriteSword:\n"
     "    case ToolType::WoodenSpear:   // SPEARS\n    case ToolType::StoneSpear:\n"
     "    case ToolType::CopperSpear:\n    case ToolType::IronSpear:\n"
     "    case ToolType::GoldSpear:\n    case ToolType::DiamondSpear:\n        return 1;\n"),
])

# ------------------------------------------------------------------ Crafting.hpp
patch(SRC / "Crafting.hpp", [(
    "RedstonePlateHeavyWeighted,\nCount\n};",
    "RedstonePlateHeavyWeighted,\n"
    "    // SPEARS\n"
    "    WoodenSpear, StoneSpear, CopperSpear, IronSpear, GoldSpear, DiamondSpear,\n"
    "Count\n};",
)])

# ------------------------------------------------------------------ Crafting.cpp
patch(SRC / "Crafting.cpp", [
    # recipes (same order as the enum)
    ("        redstone::PressurePlateVariant::HeavyWeighted, 0)}\n}};",
     "        redstone::PressurePlateVariant::HeavyWeighted, 0)},\n"
     "    // SPEARS: one head + two sticks\n"
     '    {CraftRecipeId::WoodenSpear, "Wooden Spear",\n'
     "     {Block::Air, CraftItem::WoodenPlanks, 1},\n"
     "     {Block::Air, CraftItem::Stick, 2}, CraftItem::None, ToolType::WoodenSpear, 1},\n"
     '    {CraftRecipeId::StoneSpear, "Stone Spear",\n'
     "     {Block::Cobblestone, CraftItem::None, 1},\n"
     "     {Block::Air, CraftItem::Stick, 2}, CraftItem::None, ToolType::StoneSpear, 1},\n"
     '    {CraftRecipeId::CopperSpear, "Copper Spear",\n'
     "     {Block::Air, CraftItem::CopperIngot, 1},\n"
     "     {Block::Air, CraftItem::Stick, 2}, CraftItem::None, ToolType::CopperSpear, 1},\n"
     '    {CraftRecipeId::IronSpear, "Iron Spear",\n'
     "     {Block::Air, CraftItem::IronIngot, 1},\n"
     "     {Block::Air, CraftItem::Stick, 2}, CraftItem::None, ToolType::IronSpear, 1},\n"
     '    {CraftRecipeId::GoldSpear, "Golden Spear",\n'
     "     {Block::Air, CraftItem::GoldIngot, 1},\n"
     "     {Block::Air, CraftItem::Stick, 2}, CraftItem::None, ToolType::GoldSpear, 1},\n"
     '    {CraftRecipeId::DiamondSpear, "Diamond Spear",\n'
     "     {Block::Air, CraftItem::Diamond, 1},\n"
     "     {Block::Air, CraftItem::Stick, 2}, CraftItem::None, ToolType::DiamondSpear, 1}\n}};"),
    # patterns:  . . H / . S . / S . .   (mirrorable, like every vanilla shaped recipe)
    ("                           {Block::Air, CraftItem::IronIngot, 1}}}}\n}};\n\n"
     "#undef REDSTONE_BUTTON_PATTERN",
     "                           {Block::Air, CraftItem::IronIngot, 1}}}}\n"
     "    // SPEARS: head in the top-right corner, sticks in the middle and bottom-left\n"
     "    ,{3, 3, false, true, {{}, {}, Planks, {}, Stick, {}, Stick, {}, {}}}\n"
     "    ,{3, 3, false, true, {{}, {}, Cobble, {}, Stick, {}, Stick, {}, {}}}\n"
     "    ,{3, 3, false, true, {{}, {}, CopperItem, {}, Stick, {}, Stick, {}, {}}}\n"
     "    ,{3, 3, false, true, {{}, {}, IronIngotItem, {}, Stick, {}, Stick, {}, {}}}\n"
     "    ,{3, 3, false, true, {{}, {}, GoldItem, {}, Stick, {}, Stick, {}, {}}}\n"
     "    ,{3, 3, false, true, {{}, {}, DiamondItem, {}, Stick, {}, Stick, {}, {}}}\n"
     "}};\n\n#undef REDSTONE_BUTTON_PATTERN"),
])

# --------------------------------------------------------------- TextureAtlas.hpp
patch(SRC / "TextureAtlas.hpp", [(
    "    CompassFrame31\n};",
    "    CompassFrame31,\n"
    "    // SPEARS: tiles 297..302, the last tiles so no other icon moves\n"
    "    WoodenSpear,\n    StoneSpear,\n    CopperSpear,\n    IronSpear,\n"
    "    GoldenSpear,\n    DiamondSpear\n};",
)])

# ---------------------------------------------------------- TextureAtlasLayout.hpp
patch(SRC / "TextureAtlasLayout.hpp", [(
    "constexpr int UiRows = 45;   // REDSTONE_COMPONENTS_2 item icons",
    "constexpr int UiRows = 51;   // SPEARS: tiles through 302 (was 45, REDSTONE_COMPONENTS_2)",
)])

# ------------------------------------------------------------------ TextureAtlas.cpp
patch(SRC / "TextureAtlas.cpp", [(
    '              "Turtle scute icon exceeds the UI atlas (raise UiRows)");   // TURTLE_SCUTE\n',
    '              "Turtle scute icon exceeds the UI atlas (raise UiRows)");   // TURTLE_SCUTE\n\n'
    "static_assert(static_cast<int>(UiTextureTile::DiamondSpear) == 302\n"
    "                  && static_cast<int>(UiTextureTile::DiamondSpear)\n"
    "                      < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,\n"
    '              "Spear icons must be tiles 297..302 and fit the UI atlas");   // SPEARS\n',
)])

# ----------------------------------------------------------------- InventoryUI.cpp
patch(SRC / "InventoryUI.cpp", [(
    "    case ToolType::Brush: tile = UiTextureTile::Brush; break;\n",
    "    case ToolType::Brush: tile = UiTextureTile::Brush; break;\n"
    "    // SPEARS\n"
    "    case ToolType::WoodenSpear: tile = UiTextureTile::WoodenSpear; break;\n"
    "    case ToolType::StoneSpear: tile = UiTextureTile::StoneSpear; break;\n"
    "    case ToolType::CopperSpear: tile = UiTextureTile::CopperSpear; break;\n"
    "    case ToolType::IronSpear: tile = UiTextureTile::IronSpear; break;\n"
    "    case ToolType::GoldSpear: tile = UiTextureTile::GoldenSpear; break;\n"
    "    case ToolType::DiamondSpear: tile = UiTextureTile::DiamondSpear; break;\n",
)])

# ----------------------------------------------------------------------- main.cpp
patch(SRC / "main.cpp", [(
    "        bool mobInFront = combatEnabled\n"
    "            && entityManager.raycast(camera.position, camera.forward(),\n"
    "                                    4.0f, meleeTarget, meleeDistance);\n",
    "        // SPEARS: a spear reaches 1.5 blocks further than any other weapon.\n"
    "        const ItemStack& meleeReachStack = inventory.selectedStack();\n"
    "        const float meleeReach =\n"
    "            meleeReachStack.isTool() && isSpearTool(meleeReachStack.tool) ? 5.5f : 4.0f;\n"
    "        bool mobInFront = combatEnabled\n"
    "            && entityManager.raycast(camera.position, camera.forward(),\n"
    "                                    meleeReach, meleeTarget, meleeDistance);\n",
)])

# ------------------------------------------------------------------ generate_atlas.py
patch(ROOT / "assets" / "textures" / "generate_atlas.py", [
    ("UI_ROWS = 45   # REDSTONE_COMPONENTS_2 item icons",
     "UI_ROWS = 51   # SPEARS: tiles through 302 (was 45, REDSTONE_COMPONENTS_2)"),
    ('    (265, "blocks/redstone_torch.png", "Redstone torch item (block texture fallback; '
     'item icon missing)"),\n)',
     '    (265, "blocks/redstone_torch.png", "Redstone torch item (block texture fallback; '
     'item icon missing)"),\n'
     "    # SPEARS: the last UI tiles (TextureAtlas.hpp: WoodenSpear .. DiamondSpear)\n"
     '    (297, "items/wooden_spear.png", "Wooden spear"),\n'
     '    (298, "items/stone_spear.png", "Stone spear"),\n'
     '    (299, "items/copper_spear.png", "Copper spear"),\n'
     '    (300, "items/iron_spear.png", "Iron spear"),\n'
     '    (301, "items/golden_spear.png", "Golden spear"),\n'
     '    (302, "items/diamond_spear.png", "Diamond spear"),\n)'),
])

print("patched :", ", ".join(applied) or "-")
print("skipped :", ", ".join(skipped) or "-", "(already has SPEARS)" if skipped else "")
if applied:
    print("next    : python3 generate_atlas.py   # rebuild ui_atlas.png, then build the game")
