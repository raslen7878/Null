#!/usr/bin/env python3
"""REDSTONE_BLAZE_GHAST_ITEMS: two new items, Blaze Rod and Ghast Tear.
 * Ghast Tear replaces the temporary Gold Nugget in the Regeneration potion (brewing stand).
 * If apply_nether_mobs_link.py is applied: Ghasts drop 0-1 Ghast Tear, Blazes 0-1 Blaze Rod.
 * New UI atlas tiles 1362 / 1363 (UiRows 227 -> 228). If assets/textures/items/blaze_rod.png or
   ghast_tear.png do not exist, small placeholder PNGs are created: replace them with your textures.
Edits Inventory.hpp/.cpp, TextureAtlas.hpp, TextureAtlasLayout.hpp, DroppedItems.cpp, HandRenderer.hpp,
InventoryUI.cpp, main.cpp and assets/textures/generate_atlas.py. Run from the project root.
After applying: cmake .. is NOT needed, but rebuild the atlas (the usual way you regenerate ui_atlas.png)
and cbuild. --dry-run supported."""
import sys, shutil, struct, zlib
from pathlib import Path

MARK = "REDSTONE_BLAZE_GHAST_ITEMS"
P = {"inv_h": "src/Inventory.hpp", "inv_c": "src/Inventory.cpp", "tex_h": "src/TextureAtlas.hpp",
     "lay": "src/TextureAtlasLayout.hpp", "drop": "src/DroppedItems.cpp", "hand": "src/HandRenderer.hpp",
     "ui": "src/InventoryUI.cpp", "main": "src/main.cpp", "gen": "assets/textures/generate_atlas.py"}
paths = {k: Path(v) for k, v in P.items()}
for p in paths.values():
    if not p.exists():
        print(f"{MARK}: nothing changed. {p} not found (run from the project root)."); sys.exit(1)
T = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
if all(MARK in t for t in T.values()):
    print(f"{MARK}: already applied."); sys.exit(0)
if any(MARK in t for t in T.values()):
    print(f"{MARK}: nothing changed. partly applied; restore the .before_blaze_ghast backups first."); sys.exit(1)

def rep(k, old, new):
    c = T[k].count(old)
    if c != 1:
        print(f"{MARK}: nothing changed. anchor {old[:70]!r} found {c} times in {paths[k]} (expected 1)."); sys.exit(1)
    T[k] = T[k].replace(old, new, 1)

rep("inv_h", "    PoplarChestBoat = 266,\n    Count = 267\n",
    f"    PoplarChestBoat = 266,\n    BlazeRod = 267,    // {MARK}\n    GhastTear = 268,   // {MARK}\n    Count = 269\n")
rep("inv_c", '    case CraftItem::PhantomMembrane:\n        return "Phantom Membrane"; // REDSTONE_SLOW_FALLING\n',
    '    case CraftItem::PhantomMembrane:\n        return "Phantom Membrane"; // REDSTONE_SLOW_FALLING\n'
    f'    case CraftItem::BlazeRod: return "Blaze Rod";   // {MARK}\n'
    f'    case CraftItem::GhastTear: return "Ghast Tear";   // {MARK}\n')
rep("tex_h", "    Boat = 1361,\n};", f"    Boat = 1361,\n    BlazeRod = 1362,    // {MARK}\n    GhastTear = 1363,   // {MARK}\n}};")
rep("lay", "constexpr int UiRows = 227;", f"constexpr int UiRows = 228; /* {MARK}: was 227 */")
rep("drop", "    case CraftItem::PhantomMembrane:\n        return static_cast<int>(UiTextureTile::PhantomMembrane); // REDSTONE_SLOW_FALLING\n",
    "    case CraftItem::PhantomMembrane:\n        return static_cast<int>(UiTextureTile::PhantomMembrane); // REDSTONE_SLOW_FALLING\n"
    f"    case CraftItem::BlazeRod:\n        return static_cast<int>(UiTextureTile::BlazeRod); // {MARK}\n"
    f"    case CraftItem::GhastTear:\n        return static_cast<int>(UiTextureTile::GhastTear); // {MARK}\n")
rep("drop", '            {CraftItem::PhantomMembrane, {"phantom_membrane"}}, // REDSTONE_SLOW_FALLING\n',
    '            {CraftItem::PhantomMembrane, {"phantom_membrane"}}, // REDSTONE_SLOW_FALLING\n'
    f'            {{CraftItem::BlazeRod, {{"blaze_rod"}}}},   // {MARK}\n'
    f'            {{CraftItem::GhastTear, {{"ghast_tear"}}}},   // {MARK}\n')
rep("hand", "            case CraftItem::PhantomMembrane:\n                return static_cast<int>(UiTextureTile::PhantomMembrane); // REDSTONE_SLOW_FALLING\n",
    "            case CraftItem::PhantomMembrane:\n                return static_cast<int>(UiTextureTile::PhantomMembrane); // REDSTONE_SLOW_FALLING\n"
    f"            case CraftItem::BlazeRod:\n                return static_cast<int>(UiTextureTile::BlazeRod); // {MARK}\n"
    f"            case CraftItem::GhastTear:\n                return static_cast<int>(UiTextureTile::GhastTear); // {MARK}\n")
rep("ui", "               || item == CraftItem::PhantomMembrane ||\n",
    f"               || item == CraftItem::PhantomMembrane || item == CraftItem::BlazeRod ||\n"
    f"               item == CraftItem::GhastTear /* {MARK} */ ||\n")
rep("ui", "            : item == CraftItem::PhantomMembrane     ? UiTextureTile::PhantomMembrane\n",
    "            : item == CraftItem::PhantomMembrane     ? UiTextureTile::PhantomMembrane\n"
    f"            : item == CraftItem::BlazeRod            ? UiTextureTile::BlazeRod   // {MARK}\n"
    f"            : item == CraftItem::GhastTear           ? UiTextureTile::GhastTear   // {MARK}\n")
# brewing: Ghast Tear instead of the temporary gold nugget
rep("main", "                || item.craftItem == CraftItem::GoldNugget // regeneration (TEMPORARY:\n                                                           // stands in for Ghast Tear)\n",
    f"                || item.craftItem == CraftItem::GhastTear // regeneration ({MARK})\n")
rep("main", "        case CraftItem::GoldNugget: // TEMPORARY: stands in for the Ghast Tear\n",
    f"        case CraftItem::GhastTear: // {MARK}: Regeneration\n")
# loot (only when the Nether-mob script is there)
if "REDSTONE_NETHER_MOBS" in T["main"]:
    rep("main", "                        give(CraftItem::Gunpowder, between(0, 2));\n",
        f"                        give(CraftItem::Gunpowder, between(0, 2));\n                        give(CraftItem::GhastTear, between(0, 1)); // {MARK}\n")
    rep("main", "                    case nether::EntityType::SpawnerBlaze:\n                        experience = 10;\n",
        f"                    case nether::EntityType::SpawnerBlaze:\n                        experience = 10;\n                        give(CraftItem::BlazeRod, between(0, 1)); // {MARK}\n")
    loot = True
else:
    loot = False
# atlas generator
rep("gen", "UI_ROWS = 227", f"UI_ROWS = 228  # {MARK}: was 227")
rep("gen", "\n# Appended after the cave tiles to preserve all existing block atlas indices.\nPATCHED_BLOCK_TILES = (",
    "\n# Appended after the cave tiles to preserve all existing block atlas indices.\nPATCHED_BLOCK_TILES = (")
a = "    (341, \"items/trident.png\", \"Trident\"),   # REDSTONE_TRIDENT_ITEM\n"
rep("gen", a, a + f'    (1362, "items/blaze_rod.png", "Blaze rod"),   # {MARK}\n    (1363, "items/ghast_tear.png", "Ghast tear"),   # {MARK}\n')

def png(rows):
    raw = b"".join(b"\x00" + bytes(sum((list(px) for px in row), [])) for row in rows)
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")

def blaze_rod():
    g = [[(0, 0, 0, 0)] * 16 for _ in range(16)]
    for i in range(13):
        x, y = 2 + i, 13 - i
        for dx in (0, 1):
            col = (255, 170, 20, 255) if dx == 0 else (210, 110, 10, 255)
            if 0 <= x + dx < 16: g[y][x + dx] = col
    return g

def ghast_tear():
    g = [[(0, 0, 0, 0)] * 16 for _ in range(16)]
    for y in range(3, 13):
        half = 1 + (y - 3) * 4 // 9 if y < 9 else max(0, 4 - (y - 9))
        for x in range(8 - half, 8 + half):
            g[y][x] = (240, 245, 255, 255) if x < 8 else (190, 200, 225, 255)
    return g

if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK (loot hooks: {'yes' if loot else 'no, apply_nether_mobs_link.py not applied'})."); sys.exit(0)
for k, p in paths.items():
    shutil.copy2(p, str(p) + ".before_blaze_ghast")
    p.write_text(T[k], encoding="utf-8")
items = Path("assets/textures/items")
items.mkdir(parents=True, exist_ok=True)
for name, make in (("blaze_rod.png", blaze_rod), ("ghast_tear.png", ghast_tear)):
    target = items / name
    if not target.exists():
        target.write_bytes(png(make()))
        print(f"{MARK}: created a placeholder {target} - replace it with your own texture.")
print(f"{MARK}: done (loot hooks: {'yes' if loot else 'no'}). Regenerate the UI atlas (generate_atlas.py as usual), then cbuild.")
