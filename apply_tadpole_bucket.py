#!/usr/bin/env python3
"""apply_tadpole_bucket.py  (TADPOLE BUCKET)

Run AFTER apply_fish_buckets.py (and do not run apply_fish_buckets.py again afterwards),
from the project root:
    python3 apply_tadpole_bucket.py

New item Bucket of Tadpole (icon assets/textures/items/tadpole_bucket.png).
  * right click a tadpole with a WATER BUCKET: it is scooped up (it disappears)
  * right click with the Bucket of Tadpole on a block: the water is poured and the tadpole
    swims out (same frog variant as the one you scooped; it grows into a frog as usual)

Files: Inventory.hpp, Inventory.cpp, InventoryUI.cpp, TextureAtlas.hpp, TextureAtlas.cpp,
HandRenderer.hpp, DroppedItems.cpp, BlockInteraction.cpp, main.cpp.
Each changed file first gets a copy named <file>.before_tadpole_bucket. Nothing is written
unless ALL anchors are found. Running it twice is safe.

Limit: the variant is remembered only for the LAST tadpole you scooped.
"""
import glob
import math
import os
import re
import shutil
import sys

ROOT = os.getcwd()
TAG = "TADPOLE_BUCKET"
NAMES = ["TadpoleBucket"]

POUR_BRANCH = '''    if (%s) {   // TADPOLE_BUCKET: pours like a water bucket
        if (solidHit == nullptr) return false;
        BlockPosition cell = solidHit->placement;
        if (isPlantBlock(solidHit->blockType) || solidHit->blockType == Block::SnowLayer) {
            cell = solidHit->block;
        }
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, here)) return false;
        const bool freeCell = here == Block::Air || here == Block::SnowLayer || isFlowingWater(here)
            || (isPlantBlock(here) && !isSeagrassBlock(here));
        if (!freeCell) return false;
        Inventory candidate = inventory;
        if (!swapHeld(candidate, CraftItem::Bucket)) return false;
        clearPlantCell(world, cell.x, cell.y, cell.z);
        if (!world.setBlockAtWorld(cell.x, cell.y, cell.z, Block::Water)) return false;
        inventory = candidate;
        return true;
    }
''' % "held.craftItem == CraftItem::TadpoleBucket"


ATLAS_LOAD = (
    '    // TADPOLE_BUCKET: a missing icon only blanks that tile.\n'
    '    LoadedImage tadpoleBucketIcon;\n'
    '    const std::filesystem::path tadpoleBucketPath = directory / "items" / "tadpole_bucket.png";\n'
    '    if (!loadPngRgba(tadpoleBucketPath.string(), tadpoleBucketIcon)\n'
    '        || !copyAtlasTile(atlas, tadpoleBucketIcon,\n'
    '                          static_cast<int>(UiTextureTile::TadpoleBucket),\n'
    '                          TextureAtlasLayout::UiTileSize,\n'
    '                          TextureAtlasLayout::UiPadding,\n'
    '                          TextureAtlasLayout::UiColumns)) {\n'
    '        std::cerr << "Could not add bucket item texture \'" << tadpoleBucketPath << "\'\\n";\n'
    '    }\n\n')

CAPTURE_BLOCK = '''        // TADPOLE_BUCKET: a water bucket used on a tadpole scoops it up (it is removed).
        static int tadpoleBucketVariant = 0;   // frog variant of the last scooped tadpole
        if (!axolotlCaptured && mobInFront && rightClicked && !inventoryOpen && !craftingOpen
            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr
            && meleeTarget->mobType() == MobType::Tadpole && !meleeTarget->dying
            && !meleeTarget->dead) {
            const std::size_t tadpoleSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack tadpoleHeld = inventory.slot(tadpoleSlot);
            if (tadpoleHeld.isCraftItem() && tadpoleHeld.craftItem == CraftItem::WaterBucket
                && tadpoleHeld.count > 0) {
                Inventory candidate = inventory;
                const bool swapped = tadpoleHeld.count == 1
                    ? candidate.setSlot(tadpoleSlot, {Block::Air, 1, ToolType::None, 0,
                                                      CraftItem::TadpoleBucket})
                    : (candidate.remove(tadpoleSlot, 1)
                       && candidate.add(CraftItem::TadpoleBucket, 1) == 0);
                if (swapped) {
                    inventory = candidate;
                    tadpoleBucketVariant = static_cast<int>(
                        static_cast<Tadpole*>(meleeTarget)->variant());
                    meleeTarget->dead = true;
                    axolotlCaptured = true;   // the click is used up (no pouring)
                    shearedSheep = true;
                    soundManager.playGlobalSound(MobSound::WaterBucketFill);
                }
            }
        }
'''

RELEASE_BLOCK = '''            // TADPOLE_BUCKET: the Bucket of Tadpole was emptied: the tadpole swims out.
            if (usedBucket && hasTarget && heldItem == CraftItem::TadpoleBucket) {
                const BlockPosition tadpoleCells[2] = {target.placement, target.block};
                for (const BlockPosition& tadpoleCell : tadpoleCells) {
                    Block tadpoleBlock = Block::Air;
                    if (world.tryGetBlockAtWorld(tadpoleCell.x, tadpoleCell.y, tadpoleCell.z,
                                                 tadpoleBlock)
                        && tadpoleBlock == Block::Water) {
                        entityManager.spawn(std::make_unique<Tadpole>(
                            Vec3{static_cast<float>(tadpoleCell.x) + 0.5f,
                                 static_cast<float>(tadpoleCell.y) + 0.3f,
                                 static_cast<float>(tadpoleCell.z) + 0.5f},
                            static_cast<FrogModel::Variant>(tadpoleBucketVariant)));
                        break;
                    }
                }
            }
'''

PATCHES = [
    ("src/Inventory.cpp",
     '    case CraftItem::CodBucket: return "Bucket of Cod";   // FISH_BUCKET\n',
     '    case CraftItem::TadpoleBucket: return "Bucket of Tadpole";   // TADPOLE_BUCKET\n'
     '    case CraftItem::CodBucket: return "Bucket of Cod";   // FISH_BUCKET\n'),

    ("src/InventoryUI.cpp",
     "           || item == CraftItem::CodBucket   // FISH_BUCKET\n",
     "           || item == CraftItem::TadpoleBucket   // TADPOLE_BUCKET\n"
     "           || item == CraftItem::CodBucket   // FISH_BUCKET\n"),

    ("src/InventoryUI.cpp",
     "        : item == CraftItem::CodBucket ? UiTextureTile::CodBucket   // FISH_BUCKET\n",
     "        : item == CraftItem::TadpoleBucket ? UiTextureTile::TadpoleBucket   // TADPOLE_BUCKET\n"
     "        : item == CraftItem::CodBucket ? UiTextureTile::CodBucket   // FISH_BUCKET\n"),

    ("src/HandRenderer.hpp",
     "            case CraftItem::CodBucket: return static_cast<int>(UiTextureTile::CodBucket);   // FISH_BUCKET\n",
     "            case CraftItem::TadpoleBucket: return static_cast<int>(UiTextureTile::TadpoleBucket);   // TADPOLE_BUCKET\n"
     "            case CraftItem::CodBucket: return static_cast<int>(UiTextureTile::CodBucket);   // FISH_BUCKET\n"),

    ("src/DroppedItems.cpp",
     "    case CraftItem::CodBucket: return static_cast<int>(UiTextureTile::CodBucket);   // FISH_BUCKET\n",
     "    case CraftItem::TadpoleBucket: return static_cast<int>(UiTextureTile::TadpoleBucket);   // TADPOLE_BUCKET\n"
     "    case CraftItem::CodBucket: return static_cast<int>(UiTextureTile::CodBucket);   // FISH_BUCKET\n"),

    ("src/TextureAtlas.cpp",
     "    // FISH_BUCKET: a missing icon only blanks that tile.\n    LoadedImage codBucketIcon;\n",
     ATLAS_LOAD + "    // FISH_BUCKET: a missing icon only blanks that tile.\n    LoadedImage codBucketIcon;\n"),

    ("src/BlockInteraction.cpp",
     "    if (held.craftItem == CraftItem::CodBucket || held.craftItem == CraftItem::SalmonBucket\n",
     POUR_BRANCH
     + "    if (held.craftItem == CraftItem::CodBucket || held.craftItem == CraftItem::SalmonBucket\n"),

    ("src/main.cpp",
     "        // FISH_BUCKET: a water bucket used on a fish scoops it up (the fish is removed).\n",
     CAPTURE_BLOCK
     + "        // FISH_BUCKET: a water bucket used on a fish scoops it up (the fish is removed).\n"),

    ("src/main.cpp",
     "            // FISH_BUCKET: a fish bucket was emptied: the fish swims out.\n",
     RELEASE_BLOCK
     + "            // FISH_BUCKET: a fish bucket was emptied: the fish swims out.\n"),
]


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def patch_craft_count(text):
    if "TadpoleBucket" in text:
        return text, None
    if "TropicalFishBucket" not in text:
        return None, "Inventory.hpp: run apply_fish_buckets.py first (TropicalFishBucket missing)"
    matches = list(re.finditer(r"(?m)^([ \t]*)Count\s*=\s*(\d+)\b", text))
    if len(matches) != 1:
        return None, "Inventory.hpp: 'Count = N' found %d times (expected 1)" % len(matches)
    match = matches[0]
    indent, number = match.group(1), int(match.group(2))
    new = ""
    for offset, name in enumerate(NAMES):
        new += "%s%s = %d,   // %s\n" % (indent, name, number + offset, TAG)
    new += "%sCount = %d" % (indent, number + len(NAMES))
    return text[:match.start()] + new + text[match.end():], None


def patch_ui_enum(text):
    if "TadpoleBucket" in text:
        return text, None
    match = re.search(r"(enum class UiTextureTile[^{]*\{)(.*?)(\n\};)", text, re.S)
    if not match:
        return None, "TextureAtlas.hpp: enum class UiTextureTile not found"
    lines = match.group(2).rstrip().split("\n")
    code, sep, comment = lines[-1].partition("//")
    code = code.rstrip()
    if not code.strip():
        return None, "TextureAtlas.hpp: could not find the last UiTextureTile entry"
    if code.endswith(","):
        code = code[:-1]
    lines[-1] = code + "," + (("   //" + comment) if sep else "")
    for index, name in enumerate(NAMES):
        last = index == len(NAMES) - 1
        lines.append("    %s%s   // TADPOLE_BUCKET" % (name, "" if last else ","))
    return text[:match.start(2)] + "\n".join(lines) + text[match.end(2):], None


def tile_count(atlas_hpp_text):
    match = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", atlas_hpp_text, re.S)
    if not match:
        return None
    body = re.sub(r"//[^\n]*", "", match.group(1))
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    names = [item.strip() for item in body.split(",") if item.strip()]
    if any("=" in name for name in names) or NAMES[-1] not in names:
        return None
    return names.index(NAMES[-1]) + 1


def raise_ui_rows(texts):
    needed_tiles = tile_count(texts.get("src/TextureAtlas.hpp", ""))
    if needed_tiles is None:
        return "could not count the UI tiles: check UiRows yourself"
    pattern_rows = re.compile(r"(UiRows\s*(?:=|\{)\s*)(\d+)")
    pattern_cols = re.compile(r"UiColumns\s*(?:=|\{)\s*(\d+)")
    rows_file = None
    columns = None
    for path in sorted(glob.glob(os.path.join(ROOT, "src", "*.hpp"))):
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
        text = texts.get(rel)
        if text is None:
            text = read(path)
        if columns is None:
            found = pattern_cols.search(text)
            if found:
                columns = int(found.group(1))
        if rows_file is None and pattern_rows.search(text):
            rows_file = rel
            texts.setdefault(rel, text)
    if rows_file is None or columns is None:
        return "UiRows/UiColumns not found: check by hand if an icon does not show"
    current = int(pattern_rows.search(texts[rows_file]).group(2))
    needed = int(math.ceil(needed_tiles / float(columns)))
    if current >= needed:
        return None
    texts[rows_file] = pattern_rows.sub(lambda m: m.group(1) + str(needed), texts[rows_file],
                                        count=1)
    return "UiRows raised from %d to %d in %s" % (current, needed, rows_file)


def main():
    if not os.path.isdir(os.path.join(ROOT, "src")):
        print("Run this script from the project root (the folder that contains src/).")
        return 1
    if not os.path.exists(os.path.join(ROOT, "assets/textures/items/tadpole_bucket.png")):
        print("warning: missing assets/textures/items/tadpole_bucket.png (the icon stays blank)")

    texts = {}
    errors = []

    def load(path):
        if path in texts:
            return True
        full = os.path.join(ROOT, path)
        if not os.path.exists(full):
            errors.append("missing file: " + path)
            return False
        texts[path] = read(full)
        return True

    for path, old, new in PATCHES:
        if not load(path):
            continue
        text = texts[path]
        if new in text:
            continue
        count = text.count(old)
        if count != 1:
            errors.append("%s: anchor found %d times (expected 1): %r" % (path, count, old[:70]))
            continue
        texts[path] = text.replace(old, new, 1)

    if load("src/Inventory.hpp"):
        result, error = patch_craft_count(texts["src/Inventory.hpp"])
        if error:
            errors.append(error)
        else:
            texts["src/Inventory.hpp"] = result
    if load("src/TextureAtlas.hpp"):
        result, error = patch_ui_enum(texts["src/TextureAtlas.hpp"])
        if error:
            errors.append(error)
        else:
            texts["src/TextureAtlas.hpp"] = result

    if errors:
        print("Nothing was changed. Problems:")
        for error in errors:
            print("  - " + error)
        return 1

    note = raise_ui_rows(texts)

    changed = []
    for path, text in texts.items():
        full = os.path.join(ROOT, path)
        if read(full) == text:
            continue
        backup = full + ".before_tadpole_bucket"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)

    print("Tadpole bucket applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    if note:
        print("note: " + note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
