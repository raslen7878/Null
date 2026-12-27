#!/usr/bin/env python3
"""REDSTONE_BLAZE_POWDER: finishes the Blaze Rod / Ghast Tear step (needs apply_blaze_ghast_items.py).
 * new item Blaze Powder (made from 1 Blaze Rod -> 2 powder), UI tile 1364;
 * the Brewing Stand fuel slot accepts Blaze Powder (planks still work too);
 * Brewing Stand recipe uses a Blaze Rod instead of the temporary stick (cobblestone x3 + rod);
 * Copper Bulb recipe uses a Blaze Rod instead of the temporary stick;
 * Blaze Rod burns 120 s in a furnace;
 * the '\\' test kit gives 4 Blaze Rods + 8 Blaze Powder (if apply_test_kit_portal.py is applied).
Run from the project root. --dry-run supported."""
import sys, shutil
from pathlib import Path

MARK = "REDSTONE_BLAZE_POWDER"
P = {"inv_h": "src/Inventory.hpp", "inv_c": "src/Inventory.cpp", "tex_h": "src/TextureAtlas.hpp",
     "drop": "src/DroppedItems.cpp", "hand": "src/HandRenderer.hpp", "ui": "src/InventoryUI.cpp",
     "main": "src/main.cpp", "gen": "assets/textures/generate_atlas.py", "craft": "src/Crafting.cpp",
     "furn": "src/Furnace.cpp"}
paths = {k: Path(v) for k, v in P.items()}
for p in paths.values():
    if not p.exists():
        print(f"{MARK}: nothing changed. {p} not found (run from the project root)."); sys.exit(1)
T = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
if "REDSTONE_BLAZE_GHAST_ITEMS" not in T["inv_h"]:
    print(f"{MARK}: nothing changed. apply apply_blaze_ghast_items.py first."); sys.exit(1)
if all(MARK in t for t in T.values()):
    print(f"{MARK}: already applied."); sys.exit(0)
if any(MARK in t for t in T.values()):
    print(f"{MARK}: nothing changed. partly applied; restore the .before_blaze_powder backups first."); sys.exit(1)
G = "REDSTONE_BLAZE_GHAST_ITEMS"

def rep(k, old, new):
    c = T[k].count(old)
    if c != 1:
        print(f"{MARK}: nothing changed. anchor {old[:70]!r} found {c} times in {paths[k]} (expected 1)."); sys.exit(1)
    T[k] = T[k].replace(old, new, 1)

rep("inv_h", f"    GhastTear = 268,   // {G}\n    Count = 269\n",
    f"    GhastTear = 268,   // {G}\n    BlazePowder = 269, // {MARK}\n    Count = 270\n")
rep("inv_c", f'    case CraftItem::GhastTear: return "Ghast Tear";   // {G}\n',
    f'    case CraftItem::GhastTear: return "Ghast Tear";   // {G}\n    case CraftItem::BlazePowder: return "Blaze Powder";   // {MARK}\n')
rep("tex_h", f"    GhastTear = 1363,   // {G}\n}};", f"    GhastTear = 1363,   // {G}\n    BlazePowder = 1364, // {MARK}\n}};")
rep("drop", f"    case CraftItem::GhastTear:\n        return static_cast<int>(UiTextureTile::GhastTear); // {G}\n",
    f"    case CraftItem::GhastTear:\n        return static_cast<int>(UiTextureTile::GhastTear); // {G}\n"
    f"    case CraftItem::BlazePowder:\n        return static_cast<int>(UiTextureTile::BlazePowder); // {MARK}\n")
rep("drop", f'            {{CraftItem::GhastTear, {{"ghast_tear"}}}},   // {G}\n',
    f'            {{CraftItem::GhastTear, {{"ghast_tear"}}}},   // {G}\n            {{CraftItem::BlazePowder, {{"blaze_powder"}}}},   // {MARK}\n')
rep("hand", f"            case CraftItem::GhastTear:\n                return static_cast<int>(UiTextureTile::GhastTear); // {G}\n",
    f"            case CraftItem::GhastTear:\n                return static_cast<int>(UiTextureTile::GhastTear); // {G}\n"
    f"            case CraftItem::BlazePowder:\n                return static_cast<int>(UiTextureTile::BlazePowder); // {MARK}\n")
rep("ui", f"               item == CraftItem::GhastTear /* {G} */ ||\n",
    f"               item == CraftItem::GhastTear /* {G} */ || item == CraftItem::BlazePowder /* {MARK} */ ||\n")
rep("ui", f"            : item == CraftItem::GhastTear           ? UiTextureTile::GhastTear   // {G}\n",
    f"            : item == CraftItem::GhastTear           ? UiTextureTile::GhastTear   // {G}\n"
    f"            : item == CraftItem::BlazePowder         ? UiTextureTile::BlazePowder   // {MARK}\n")
rep("gen", f'    (1363, "items/ghast_tear.png", "Ghast tear"),   # {G}\n',
    f'    (1363, "items/ghast_tear.png", "Ghast tear"),   # {G}\n    (1364, "items/blaze_powder.png", "Blaze powder"),   # {MARK}\n')
# brewing fuel
rep("main", "        if (item.isCraftItem())\n            return isPlanksItem(item.craftItem);\n        return item.type == Block::BirchPlanks",
    f"        if (item.isCraftItem())\n            return item.craftItem == CraftItem::BlazePowder || // {MARK}\n                   isPlanksItem(item.craftItem);\n        return item.type == Block::BirchPlanks")
# furnace
rep("furn", "        if (stack.craftItem == CraftItem::Stick)\n            return 5.0f;\n",
    f"        if (stack.craftItem == CraftItem::Stick)\n            return 5.0f;\n        if (stack.craftItem == CraftItem::BlazeRod)\n            return 120.0f; // {MARK}\n")
# recipes
rep("craft", "     // BREWING_STAND: temporary recipe (Minecraft uses a blaze rod instead of the stick).\n"
             "     {CraftRecipeId::BrewingStand,\n      \"Brewing Stand\",\n      {Block::Cobblestone, CraftItem::None, 3},\n      {Block::Air, CraftItem::Stick, 1},",
    f"     // BREWING_STAND: cobblestone x3 + a blaze rod ({MARK}).\n"
    "     {CraftRecipeId::BrewingStand,\n      \"Brewing Stand\",\n      {Block::Cobblestone, CraftItem::None, 3},\n      {Block::Air, CraftItem::BlazeRod, 1},")
rep("craft", "     // Brewing Stand (temporary): _S_ / CCC\n     {3, 2, false, true, {RecipeIngredient{}, Stick, {}, Cobble, Cobble, Cobble}},",
    f"     // Brewing Stand: _R_ / CCC with R = blaze rod ({MARK})\n"
    "     {3, 2, false, true, {RecipeIngredient{}, BlazeRodItem, {}, Cobble, Cobble, Cobble}},")
rep("craft", "constexpr RecipeIngredient StickItem{Block::Air, CraftItem::Stick, 1}; // BOW_RECIPES\n",
    "constexpr RecipeIngredient StickItem{Block::Air, CraftItem::Stick, 1}; // BOW_RECIPES\n"
    f"constexpr RecipeIngredient BlazeRodItem{{Block::Air, CraftItem::BlazeRod, 1}}; // {MARK}\n")
rep("craft", "                          itemIngredient(CraftItem::RedstoneDust),\n                          itemIngredient(CraftItem::Stick)},\n                         3, 3, {{0, 1, 0, 3, 2, 3, 0, 3, 0}},",
    f"                          itemIngredient(CraftItem::RedstoneDust),\n                          itemIngredient(CraftItem::BlazeRod)}}, // {MARK}\n                         3, 3, {{{{0, 1, 0, 3, 2, 3, 0, 3, 0}}}},")
rep("craft", "        addExtraItem(\"Minecart with Chest\", // CHEST_MINECART\n",
    f"        addExtraItem(\"Blaze Powder\", {{itemIngredient(CraftItem::BlazeRod)}}, 1, 1, // {MARK}\n"
    f"                     {{{{1, 0, 0, 0, 0, 0, 0, 0, 0}}}}, CraftItem::BlazePowder, 2, true);\n"
    "        addExtraItem(\"Minecart with Chest\", // CHEST_MINECART\n")
# test kit (optional)
kit = "                (void)inventory.add(Block::Obsidian, 20);\n"
if "REDSTONE_TEST_KIT2" in T["main"] and T["main"].count(kit) == 1:
    T["main"] = T["main"].replace(kit, kit + f"                (void)inventory.add(CraftItem::BlazeRod, 4);   // {MARK}\n"
                                  f"                (void)inventory.add(CraftItem::BlazePowder, 8);   // {MARK}\n", 1)
    kitted = True
else:
    kitted = False

def png():
    import struct, zlib
    g = [[(0, 0, 0, 0)] * 16 for _ in range(16)]
    for (x, y) in ((6, 7), (7, 6), (8, 7), (9, 8), (7, 9), (8, 9), (6, 9), (9, 6), (7, 8), (8, 8), (10, 9), (5, 8)):
        g[y][x] = (255, 200, 40, 255) if (x + y) % 2 else (235, 140, 10, 255)
    raw = b"".join(b"\x00" + bytes(sum((list(px) for px in row), [])) for row in g)
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")

if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK."); sys.exit(0)
for k, p in paths.items():
    shutil.copy2(p, str(p) + ".before_blaze_powder")
    p.write_text(T[k], encoding="utf-8")
target = Path("assets/textures/items/blaze_powder.png")
target.parent.mkdir(parents=True, exist_ok=True)
if not target.exists():
    target.write_bytes(png())
    print(f"{MARK}: created a placeholder {target} - replace it with your own texture.")
print(f"{MARK}: done (test kit: {'yes' if kitted else 'no'}). Regenerate the UI atlas, then cbuild.")
