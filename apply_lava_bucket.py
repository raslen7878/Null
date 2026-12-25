#!/usr/bin/env python3
"""LAVA_BUCKET: lava bucket + obsidian.
 1. CraftItem::LavaBucket ("Lava Bucket", icon items/lava_bucket.png; if the file is missing it is made from
    items/water_bucket.png by recolouring). Empty Bucket scoops a lava SOURCE; the full bucket pours a lava source
    into the free cell in front of the block you aim at and gives back an empty Bucket.
 2. Lava SOURCE touched by water -> Obsidian (lava flow stays Cobblestone, lava falling into water stays Stone).
Run from the project root. Options: --dry-run. Idempotent (marker LAVA_BUCKET). Backups: *.before_lava_bucket"""
import math
import re
import sys
from pathlib import Path

MARK = "LAVA_BUCKET"
BACKUP = ".before_lava_bucket"
STATE = {}


def find_root():
    for c in (Path.cwd(), Path(__file__).resolve().parent):
        if (c / "src" / "main.cpp").exists() and (c / "src" / "Inventory.hpp").exists():
            return c
    sys.exit(f"{MARK}: nothing changed. src/main.cpp not found - run from the project root.")


def locate(root, name, preferred):
    for rel in preferred:
        if (root / rel).exists():
            return root / rel
    hits = [h for h in root.rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts and ".before" not in h.name]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"{MARK}: nothing changed. {name}: cannot find it ({len(hits)} candidates).")


def once(t, anchor, label):
    n = t.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor[:90]!r}")


def after(t, anchor, addition, label):
    once(t, anchor, label)
    return t.replace(anchor, anchor + addition, 1)


def replace_once(t, old, new, label):
    once(t, old, label)
    return t.replace(old, new, 1)


def t_inventory_hpp(t):
    start = t.index("enum class CraftItem")
    m = re.search(r"\n    Count = (\d+)\n\};", t[start:])
    if m is None:
        raise ValueError("Inventory.hpp: 'Count = N' at the end of CraftItem not found")
    number = int(m.group(1))
    at, end = start + m.start(), start + m.end()
    return t[:at] + f"\n    LavaBucket = {number},   // {MARK}\n    Count = {number + 1}\n}};" + t[end:]


def t_inventory_cpp(t):
    a = '    case CraftItem::WaterBucket: return "Water Bucket";\n'
    return after(t, a, f'    case CraftItem::LavaBucket: return "Lava Bucket";   // {MARK}\n', "Inventory.cpp")


def t_atlas_hpp(t):
    m = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", t, re.S)
    if m is None:
        raise ValueError("TextureAtlas.hpp: enum UiTextureTile not found")
    names = [x.strip() for x in re.sub(r"//[^\n]*", "", m.group(1)).split(",") if x.strip()]
    STATE["ui_cells"] = len(names) + 1
    group = m.group(1)
    blanked = re.sub(r"//[^\n]*", lambda x: " " * len(x.group(0)), group)
    last = list(re.finditer(r"[A-Za-z_]\w*", blanked))[-1]
    if not re.match(r"\s*,", blanked[last.end():]):
        group = group[:last.end()] + "," + group[last.end():]
    return t[:m.start(1)] + group + f"\n    LavaBucket,   // {MARK}" + t[m.end(1):]


def t_layout(t):
    m = re.search(r"constexpr int UiRows = (\d+);", t)
    if m is None:
        raise ValueError("TextureAtlasLayout.hpp: UiRows not found")
    need = math.ceil(STATE["ui_cells"] / 6)
    if int(m.group(1)) < need:
        t = t.replace(m.group(0), f"constexpr int UiRows = {need};   // {MARK} (was {m.group(1)})", 1)
    return t


def t_atlas_cpp(t):
    b = "    return true;\n}\n\n} // namespace"
    once(t, b, "end of patchUiAtlas")
    ui = (f"    // {MARK}: lava bucket icon, by enum index. A missing file only blanks its tile.\n"
          "    {\n"
          "        LoadedImage lavaBucketIcon;\n"
          "        const std::filesystem::path lavaBucketPath = directory / \"items\" / \"lava_bucket.png\";\n"
          "        if (!loadPngRgba(lavaBucketPath.string(), lavaBucketIcon)\n"
          "            || !copyAtlasTile(atlas, lavaBucketIcon, static_cast<int>(UiTextureTile::LavaBucket),\n"
          "                              TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,\n"
          "                              TextureAtlasLayout::UiColumns)) {\n"
          "            std::cerr << \"Could not add item texture '\" << lavaBucketPath << \"'\\n\";\n"
          "        }\n    }\n")
    return t.replace(b, ui + b, 1)


def t_dropped_cpp(t):
    a = "    case CraftItem::WaterBucket: return static_cast<int>(UiTextureTile::WaterBucket);\n"
    return after(t, a, f"    case CraftItem::LavaBucket: return static_cast<int>(UiTextureTile::LavaBucket);   // {MARK}\n",
                 "DroppedItems.cpp")


def t_hand(t):
    a = "            case CraftItem::WaterBucket: return static_cast<int>(UiTextureTile::WaterBucket);\n"
    return after(t, a, f"            case CraftItem::LavaBucket: return static_cast<int>(UiTextureTile::LavaBucket);   // {MARK}\n",
                 "HandRenderer.hpp")


def t_inventory_ui(t):
    t = replace_once(t, "           || item == CraftItem::WaterBucket\n",
                     f"           || item == CraftItem::WaterBucket\n           || item == CraftItem::LavaBucket   // {MARK}\n",
                     "InventoryUI.cpp (icon list)")
    return replace_once(t, "        : item == CraftItem::WaterBucket ? UiTextureTile::WaterBucket\n",
                        "        : item == CraftItem::WaterBucket ? UiTextureTile::WaterBucket\n"
                        f"        : item == CraftItem::LavaBucket ? UiTextureTile::LavaBucket   // {MARK}\n",
                        "InventoryUI.cpp (tile map)")


def t_interaction(t):
    t = replace_once(
        t, "            if (block != Block::Water) continue;   // only source blocks can be scooped\n"
           "            Inventory candidate = inventory;\n"
           "            if (!swapHeld(candidate, CraftItem::WaterBucket)) return false;\n",
        "            if (block != Block::Water && block != Block::Lava) continue;   // only source blocks can be scooped\n"
        f"            Inventory candidate = inventory;   // {MARK}\n"
        "            if (!swapHeld(candidate, block == Block::Lava ? CraftItem::LavaBucket : CraftItem::WaterBucket)) return false;\n",
        "BlockInteraction.cpp (scoop)")
    pour = (f"    if (held.craftItem == CraftItem::LavaBucket) {{   // {MARK}: pours a lava source\n"
            "        if (solidHit == nullptr) return false;\n"
            "        BlockPosition cell = solidHit->placement;\n"
            "        if (isPlantBlock(solidHit->blockType) || solidHit->blockType == Block::SnowLayer) {\n"
            "            cell = solidHit->block;\n"
            "        }\n"
            "        Block here = Block::Air;\n"
            "        if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, here)) return false;\n"
            "        const bool freeCell = here == Block::Air || here == Block::SnowLayer || isFlowingLava(here)\n"
            "            || (isPlantBlock(here) && !isSeagrassBlock(here));\n"
            "        if (!freeCell) return false;\n"
            "        Inventory candidate = inventory;\n"
            "        if (!swapHeld(candidate, CraftItem::Bucket)) return false;\n"
            "        clearPlantCell(world, cell.x, cell.y, cell.z);\n"
            "        if (!world.setBlockAtWorld(cell.x, cell.y, cell.z, Block::Lava)) return false;\n"
            "        inventory = candidate;\n"
            "        return true;\n"
            "    }\n")
    anchor = "    return false;\n}\n\n// BREWING: filling a glass bottle"
    once(t, anchor, "BlockInteraction.cpp (end of useBucket)")
    return t.replace(anchor, pour + anchor, 1)


def t_lavaflow(t):
    return replace_once(t, "here == Block::Lava ? Block::Stone : Block::Cobblestone",
                        f"here == Block::Lava ? Block::Obsidian : Block::Cobblestone   /* {MARK} */", "LavaFlow.hpp (obsidian)")


def make_icon(root):
    """items/lava_bucket.png from water_bucket.png if it does not exist."""
    target = root / "assets" / "textures" / "items" / "lava_bucket.png"
    if target.exists():
        return "present"
    src = root / "assets" / "textures" / "items" / "water_bucket.png"
    if not src.exists():
        return "missing"
    from PIL import Image
    img = Image.open(src).convert("RGBA")
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if a and b > r + 20:
                v = (r + g + b) / 3 / 170.0
                px[x, y] = (min(255, int(255 * (0.55 + 0.45 * v))), min(255, int(120 * v + 40)), 10, a)
    STATE["icon"] = (target, img)
    return "made"


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    jobs = [
        (locate(root, "Inventory.hpp", ["src/Inventory.hpp"]), t_inventory_hpp),
        (locate(root, "Inventory.cpp", ["src/Inventory.cpp"]), t_inventory_cpp),
        (locate(root, "TextureAtlas.hpp", ["src/TextureAtlas.hpp"]), t_atlas_hpp),
        (locate(root, "TextureAtlasLayout.hpp", ["src/TextureAtlasLayout.hpp"]), t_layout),
        (locate(root, "TextureAtlas.cpp", ["src/TextureAtlas.cpp"]), t_atlas_cpp),
        (locate(root, "DroppedItems.cpp", ["src/DroppedItems.cpp"]), t_dropped_cpp),
        (locate(root, "HandRenderer.hpp", ["src/HandRenderer.hpp"]), t_hand),
        (locate(root, "InventoryUI.cpp", ["src/InventoryUI.cpp"]), t_inventory_ui),
        (locate(root, "BlockInteraction.cpp", ["src/BlockInteraction.cpp"]), t_interaction),
        (locate(root, "LavaFlow.hpp", ["src/LavaFlow.hpp"]), t_lavaflow),
    ]
    done = [p for p, _ in jobs if MARK in p.read_text(encoding="utf-8")]
    checked = [p for p, fn in jobs if fn is not t_layout]   # the layout file may legitimately stay unchanged
    if len([p for p in done if p in checked]) == len(checked):
        print(f"{MARK}: already applied.")
        return
    if done:
        sys.exit(f"{MARK}: nothing changed. Partly applied ({[p.name for p in done]}): restore the .before_lava_bucket backups first.")
    plan = []
    for path, fn in jobs:
        old = path.read_text(encoding="utf-8")
        try:
            new = fn(old)
        except ValueError as error:
            sys.exit(f"{MARK}: nothing changed. {error}\nThe file was edited? Send me {path.name}.")
        plan.append((path, old, new))
    icon = make_icon(root)
    if icon == "missing":
        print(f"{MARK}: NOTE: items/lava_bucket.png and items/water_bucket.png are both missing: the icon will be blank.")
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} files (icon: {icon})")
        return
    for path, old, new in plan:
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    if "icon" in STATE:
        target, img = STATE["icon"]
        img.save(target)
        print("  assets/textures/items/lava_bucket.png: made from water_bucket.png (replace it with a real one if you like)")
    for build in root.glob("build*"):
        d, s = build / "assets" / "textures" / "items", root / "assets" / "textures" / "items" / "lava_bucket.png"
        if d.is_dir() and s.exists():
            (d / "lava_bucket.png").write_bytes(s.read_bytes())
    print(f"{MARK}: done. Rebuild: cbuild")


main()
