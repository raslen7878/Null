#!/usr/bin/env python3
"""apply_fish_buckets.py  (FISH BUCKETS)

Run AFTER apply_axolotl_bucket.py (and do not run apply_axolotl_bucket.py again afterwards),
from the project root:
    python3 apply_fish_buckets.py

New items (icons: assets/textures/items/<name>.png):
    Bucket of Cod (cod_bucket), Bucket of Salmon (salmon_bucket),
    Bucket of Pufferfish (pufferfish_bucket), Bucket of Tropical Fish (tropical_fish_bucket)

  * right click a fish with a WATER BUCKET: the fish is scooped up (the fish disappears)
  * right click with a fish bucket on a block: the water is poured, the fish swims out
    (same species; a tropical fish comes out with the colours of the LAST one you scooped)
  * right click an adult axolotl with a Bucket of Tropical Fish: it falls in love and you
    get the EMPTY bucket back (vanilla breeding). The plain Tropical Fish item still works.

Files: Inventory.hpp, Inventory.cpp, InventoryUI.cpp, TextureAtlas.hpp, TextureAtlas.cpp,
HandRenderer.hpp, DroppedItems.cpp, BlockInteraction.cpp, Fish.hpp, main.cpp.
Each changed file first gets a copy named <file>.before_fish_buckets. Nothing is written
unless ALL anchors are found. Running it twice is safe.
"""
import glob
import math
import os
import re
import shutil
import sys

ROOT = os.getcwd()
TAG = "FISH_BUCKET"

# (CraftItem name, UI tile name, display name, png, FishModel variant expression)
BUCKETS = [
    ("CodBucket", "Bucket of Cod", "cod_bucket", "FishModel::Variant::Cod"),
    ("SalmonBucket", "Bucket of Salmon", "salmon_bucket", "FishModel::Variant::Salmon"),
    ("PufferfishBucket", "Bucket of Pufferfish", "pufferfish_bucket",
     "FishModel::Variant::Pufferfish"),
    ("TropicalFishBucket", "Bucket of Tropical Fish", "tropical_fish_bucket",
     "static_cast<FishModel::Variant>(tropicalBucketVariant)"),
]
NAMES = [b[0] for b in BUCKETS]


def atlas_load_blocks():
    text = ""
    for name, _display, png, _variant in BUCKETS:
        var = name[0].lower() + name[1:]
        text += (
            '    // FISH_BUCKET: a missing icon only blanks that tile.\n'
            '    LoadedImage %(var)sIcon;\n'
            '    const std::filesystem::path %(var)sPath = directory / "items" / "%(png)s.png";\n'
            '    if (!loadPngRgba(%(var)sPath.string(), %(var)sIcon)\n'
            '        || !copyAtlasTile(atlas, %(var)sIcon,\n'
            '                          static_cast<int>(UiTextureTile::%(name)s),\n'
            '                          TextureAtlasLayout::UiTileSize,\n'
            '                          TextureAtlasLayout::UiPadding,\n'
            '                          TextureAtlasLayout::UiColumns)) {\n'
            '        std::cerr << "Could not add bucket item texture \'" << %(var)sPath << "\'\\n";\n'
            '    }\n\n' % {"var": var, "png": png, "name": name})
    return text


def case_lines(template):
    return "".join(template % {"n": name} for name in NAMES)


def tile_chain():
    return "".join(
        "        : item == CraftItem::%(n)s ? UiTextureTile::%(n)s   // FISH_BUCKET\n" % {"n": n}
        for n in NAMES)


FISH_CONDITION = ("held.craftItem == CraftItem::CodBucket || held.craftItem == CraftItem::SalmonBucket\n"
                  "        || held.craftItem == CraftItem::PufferfishBucket\n"
                  "        || held.craftItem == CraftItem::TropicalFishBucket")

POUR_BRANCH = '''    if (%s) {   // FISH_BUCKET: pours like a water bucket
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
''' % FISH_CONDITION.replace("held.craftItem", "held.craftItem")

CAPTURE_BLOCK = '''        // FISH_BUCKET: a water bucket used on a fish scoops it up (the fish is removed).
        static int tropicalBucketVariant = static_cast<int>(FishModel::Variant::TropicalA1);
        if (!axolotlCaptured && mobInFront && rightClicked && !inventoryOpen && !craftingOpen
            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr
            && meleeTarget->mobType() == MobType::Fish && !meleeTarget->dying
            && !meleeTarget->dead) {
            const std::size_t fishSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack fishHeld = inventory.slot(fishSlot);
            if (fishHeld.isCraftItem() && fishHeld.craftItem == CraftItem::WaterBucket
                && fishHeld.count > 0) {
                const FishModel::Variant scooped = static_cast<Fish*>(meleeTarget)->fishVariant();
                const CraftItem fishBucket =
                    scooped == FishModel::Variant::Cod ? CraftItem::CodBucket
                    : scooped == FishModel::Variant::Salmon ? CraftItem::SalmonBucket
                    : scooped == FishModel::Variant::Pufferfish ? CraftItem::PufferfishBucket
                    : CraftItem::TropicalFishBucket;
                Inventory candidate = inventory;
                const bool swapped = fishHeld.count == 1
                    ? candidate.setSlot(fishSlot, {Block::Air, 1, ToolType::None, 0, fishBucket})
                    : (candidate.remove(fishSlot, 1) && candidate.add(fishBucket, 1) == 0);
                if (swapped) {
                    inventory = candidate;
                    if (fishBucket == CraftItem::TropicalFishBucket) {
                        tropicalBucketVariant = static_cast<int>(scooped);
                    }
                    meleeTarget->dead = true;
                    axolotlCaptured = true;   // the click is used up (no pouring)
                    shearedSheep = true;
                    soundManager.playGlobalSound(MobSound::WaterBucketFill);
                }
            }
        }
'''

RELEASE_BLOCK = '''            // FISH_BUCKET: a fish bucket was emptied: the fish swims out.
            if (usedBucket && hasTarget
                && (heldItem == CraftItem::CodBucket || heldItem == CraftItem::SalmonBucket
                    || heldItem == CraftItem::PufferfishBucket
                    || heldItem == CraftItem::TropicalFishBucket)) {
                const FishModel::Variant releasedFish =
                    heldItem == CraftItem::CodBucket ? FishModel::Variant::Cod
                    : heldItem == CraftItem::SalmonBucket ? FishModel::Variant::Salmon
                    : heldItem == CraftItem::PufferfishBucket ? FishModel::Variant::Pufferfish
                    : static_cast<FishModel::Variant>(tropicalBucketVariant);
                const BlockPosition fishCells[2] = {target.placement, target.block};
                for (const BlockPosition& fishCell : fishCells) {
                    Block fishBlock = Block::Air;
                    if (world.tryGetBlockAtWorld(fishCell.x, fishCell.y, fishCell.z, fishBlock)
                        && fishBlock == Block::Water) {
                        entityManager.spawn(std::make_unique<Fish>(
                            Vec3{static_cast<float>(fishCell.x) + 0.5f,
                                 static_cast<float>(fishCell.y) + 0.3f,
                                 static_cast<float>(fishCell.z) + 0.5f}, releasedFish));
                        break;
                    }
                }
            }
'''

FEED_BLOCK = '''        // FISH_BUCKET: a Bucket of Tropical Fish on an adult axolotl: it falls in love and the
        // empty bucket comes back.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen
            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr
            && meleeTarget->mobType() == MobType::Axolotl && !meleeTarget->dying && !fedWolf) {
            const std::size_t axolotlFeedSlot =
                Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack axolotlFeed = inventory.slot(axolotlFeedSlot);
            if (axolotlFeed.isCraftItem()
                && axolotlFeed.craftItem == CraftItem::TropicalFishBucket && axolotlFeed.count > 0
                && Breeding::tryFeed(*meleeTarget, CraftItem::TropicalFish)) {
                Inventory candidate = inventory;
                const bool swapped = axolotlFeed.count == 1
                    ? candidate.setSlot(axolotlFeedSlot,
                                        {Block::Air, 1, ToolType::None, 0, CraftItem::Bucket})
                    : (candidate.remove(axolotlFeedSlot, 1)
                       && candidate.add(CraftItem::Bucket, 1) == 0);
                if (swapped) inventory = candidate;
                fedWolf = true;   // the click is used up
                shearedSheep = true;
            }
        }
'''

PATCHES = [
    ("src/Inventory.cpp",
     '    case CraftItem::AxolotlBucket: return "Bucket of Axolotl";   // AXOLOTL_BUCKET',
     "".join('    case CraftItem::%s: return "%s";   // FISH_BUCKET\n' % (b[0], b[1]) for b in BUCKETS)
     + '    case CraftItem::AxolotlBucket: return "Bucket of Axolotl";   // AXOLOTL_BUCKET'),

    ("src/InventoryUI.cpp",
     "           || item == CraftItem::AxolotlBucket   // AXOLOTL_BUCKET\n",
     case_lines("           || item == CraftItem::%(n)s   // FISH_BUCKET\n")
     + "           || item == CraftItem::AxolotlBucket   // AXOLOTL_BUCKET\n"),

    ("src/InventoryUI.cpp",
     "        : item == CraftItem::AxolotlBucket ? UiTextureTile::AxolotlBucket   // AXOLOTL_BUCKET\n",
     tile_chain()
     + "        : item == CraftItem::AxolotlBucket ? UiTextureTile::AxolotlBucket   // AXOLOTL_BUCKET\n"),

    ("src/HandRenderer.hpp",
     "            case CraftItem::AxolotlBucket: return static_cast<int>(UiTextureTile::AxolotlBucket);   // AXOLOTL_BUCKET\n",
     case_lines("            case CraftItem::%(n)s: return static_cast<int>(UiTextureTile::%(n)s);   // FISH_BUCKET\n")
     + "            case CraftItem::AxolotlBucket: return static_cast<int>(UiTextureTile::AxolotlBucket);   // AXOLOTL_BUCKET\n"),

    ("src/DroppedItems.cpp",
     "    case CraftItem::AxolotlBucket: return static_cast<int>(UiTextureTile::AxolotlBucket);   // AXOLOTL_BUCKET\n",
     case_lines("    case CraftItem::%(n)s: return static_cast<int>(UiTextureTile::%(n)s);   // FISH_BUCKET\n")
     + "    case CraftItem::AxolotlBucket: return static_cast<int>(UiTextureTile::AxolotlBucket);   // AXOLOTL_BUCKET\n"),

    ("src/TextureAtlas.cpp",
     "    // AXOLOTL_BUCKET: a missing icon only blanks that tile.\n",
     atlas_load_blocks() + "    // AXOLOTL_BUCKET: a missing icon only blanks that tile.\n"),

    ("src/BlockInteraction.cpp",
     "    if (held.craftItem == CraftItem::WaterBucket\n"
     "        || held.craftItem == CraftItem::AxolotlBucket) {   // AXOLOTL_BUCKET\n",
     POUR_BRANCH
     + "    if (held.craftItem == CraftItem::WaterBucket\n"
       "        || held.craftItem == CraftItem::AxolotlBucket) {   // AXOLOTL_BUCKET\n"),

    ("src/entities/mobs/passive/fish/Fish.hpp",
     "    MobType mobType() const override { return MobType::Fish; }\n",
     "    MobType mobType() const override { return MobType::Fish; }\n"
     "    FishModel::Variant fishVariant() const { return variant; }   // FISH_BUCKET\n"),

    # --- main.cpp
    ("src/main.cpp",
     "// BUCKET: scoop water with an empty bucket, pour it with a full one.\n",
     CAPTURE_BLOCK + "// BUCKET: scoop water with an empty bucket, pour it with a full one.\n"),

    ("src/main.cpp",
     "            // AXOLOTL_BUCKET: the Axolotl Bucket was emptied: the axolotl swims out.\n",
     RELEASE_BLOCK
     + "            // AXOLOTL_BUCKET: the Axolotl Bucket was emptied: the axolotl swims out.\n"),

    ("src/main.cpp",
     "        // BREEDING: the right food on an animal puts an adult in love (a baby grows faster).\n",
     FEED_BLOCK
     + "        // BREEDING: the right food on an animal puts an adult in love (a baby grows faster).\n"),
]


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def patch_craft_count(text):
    if "CodBucket" in text:
        return text, None
    if "AxolotlBucket" not in text:
        return None, "Inventory.hpp: run apply_axolotl_bucket.py first (AxolotlBucket missing)"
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
    if "CodBucket" in text:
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
        lines.append("    %s%s   // FISH_BUCKET" % (name, "" if last else ","))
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
    for _name, _display, png, _variant in BUCKETS:
        if not os.path.exists(os.path.join(ROOT, "assets/textures/items/%s.png" % png)):
            print("warning: missing assets/textures/items/%s.png (that icon stays blank)" % png)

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
        backup = full + ".before_fish_buckets"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)

    print("Fish buckets applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    if note:
        print("note: " + note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
