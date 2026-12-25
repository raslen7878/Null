#!/usr/bin/env python3
"""apply_axolotl_bucket.py  (AXOLOTL, part 2)

Run AFTER apply_axolotl.py, from the project root:
    python3 apply_axolotl_bucket.py

  * new item CraftItem::AxolotlBucket (icon assets/textures/items/axolotl_bucket.png)
  * right click an axolotl with a WATER BUCKET: it is scooped up (the axolotl disappears,
    the bucket becomes an Axolotl Bucket, sound item/bucket/fill_axolotl1-3)
  * right click with the Axolotl Bucket on a block: the water is poured and the axolotl
    swims out (same variant as the one you scooped; you get an empty bucket back)

Files: Inventory.hpp, Inventory.cpp, InventoryUI.cpp, TextureAtlas.hpp, TextureAtlas.cpp,
HandRenderer.hpp, DroppedItems.cpp, BlockInteraction.cpp, MobSound.hpp, SoundManager.cpp,
main.cpp. Each changed file first gets a copy named <file>.before_axolotl_bucket.
Nothing is written unless ALL anchors are found. Running it twice is safe.

Limit: the variant is remembered only for the LAST axolotl you scooped (an item stack has no
extra data). With several different axolotl buckets in the inventory the variant of the
last scooped one is used.
"""
import glob
import math
import os
import re
import shutil
import sys

ROOT = os.getcwd()
TAG = "AXOLOTL_BUCKET"

ATLAS_LOAD_BLOCK = '''    // AXOLOTL_BUCKET: a missing icon only blanks that tile.
    LoadedImage axolotlBucketIcon;
    const std::filesystem::path axolotlBucketPath = directory / "items" / "axolotl_bucket.png";
    if (!loadPngRgba(axolotlBucketPath.string(), axolotlBucketIcon)
        || !copyAtlasTile(atlas, axolotlBucketIcon,
                          static_cast<int>(UiTextureTile::AxolotlBucket),
                          TextureAtlasLayout::UiTileSize,
                          TextureAtlasLayout::UiPadding,
                          TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add axolotl bucket item texture '" << axolotlBucketPath << "'\\n";
    }

'''

KELP_ANCHOR = ('    LoadedImage kelp;\n'
               '    const std::filesystem::path kelpPath = directory / "blocks" / "kelp.png";\n')

CAPTURE_BLOCK = '''        // AXOLOTL_BUCKET: a water bucket used on an axolotl scoops it up (the axolotl is removed).
        static int axolotlBucketVariant = 0;   // variant of the last scooped axolotl
        bool axolotlCaptured = false;
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen
            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr
            && meleeTarget->mobType() == MobType::Axolotl && !meleeTarget->dying
            && !meleeTarget->dead) {
            const std::size_t bucketSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack bucketHeld = inventory.slot(bucketSlot);
            if (bucketHeld.isCraftItem() && bucketHeld.craftItem == CraftItem::WaterBucket
                && bucketHeld.count > 0) {
                Inventory candidate = inventory;
                const bool swapped = bucketHeld.count == 1
                    ? candidate.setSlot(bucketSlot, {Block::Air, 1, ToolType::None, 0,
                                                     CraftItem::AxolotlBucket})
                    : (candidate.remove(bucketSlot, 1)
                       && candidate.add(CraftItem::AxolotlBucket, 1) == 0);
                if (swapped) {
                    inventory = candidate;
                    axolotlBucketVariant = static_cast<int>(
                        static_cast<Axolotl*>(meleeTarget)->variant());
                    meleeTarget->dead = true;
                    axolotlCaptured = true;
                    shearedSheep = true;   // the click is used up
                    soundManager.playGlobalSound(MobSound::AxolotlBucketFill);
                }
            }
        }
'''

RELEASE_BLOCK = '''            // AXOLOTL_BUCKET: the Axolotl Bucket was emptied: the axolotl swims out.
            if (usedBucket && heldItem == CraftItem::AxolotlBucket && hasTarget) {
                const BlockPosition releaseCells[2] = {target.placement, target.block};
                for (const BlockPosition& releaseCell : releaseCells) {
                    Block releaseBlock = Block::Air;
                    if (world.tryGetBlockAtWorld(releaseCell.x, releaseCell.y, releaseCell.z,
                                                 releaseBlock)
                        && releaseBlock == Block::Water) {
                        entityManager.spawn(std::make_unique<Axolotl>(
                            Vec3{static_cast<float>(releaseCell.x) + 0.5f,
                                 static_cast<float>(releaseCell.y) + 0.3f,
                                 static_cast<float>(releaseCell.z) + 0.5f},
                            static_cast<AxolotlModel::Variant>(axolotlBucketVariant), false));
                        break;
                    }
                }
            }
'''

PATCHES = [
    # --- item registration -------------------------------------------------------------
    ("src/Inventory.cpp",
     '    case CraftItem::ArmadilloScute: return "Armadillo Scute";',
     '    case CraftItem::AxolotlBucket: return "Bucket of Axolotl";   // AXOLOTL_BUCKET\n'
     '    case CraftItem::ArmadilloScute: return "Armadillo Scute";'),

    ("src/InventoryUI.cpp",
     "           || item == CraftItem::ArmadilloScute\n",
     "           || item == CraftItem::AxolotlBucket   // AXOLOTL_BUCKET\n"
     "           || item == CraftItem::ArmadilloScute\n"),

    ("src/InventoryUI.cpp",
     "        : item == CraftItem::ArmadilloScute ? UiTextureTile::ArmadilloScute\n",
     "        : item == CraftItem::AxolotlBucket ? UiTextureTile::AxolotlBucket   // AXOLOTL_BUCKET\n"
     "        : item == CraftItem::ArmadilloScute ? UiTextureTile::ArmadilloScute\n"),

    ("src/HandRenderer.hpp",
     "            case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);",
     "            case CraftItem::AxolotlBucket: return static_cast<int>(UiTextureTile::AxolotlBucket);   // AXOLOTL_BUCKET\n"
     "            case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);"),

    ("src/DroppedItems.cpp",
     "    case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);",
     "    case CraftItem::AxolotlBucket: return static_cast<int>(UiTextureTile::AxolotlBucket);   // AXOLOTL_BUCKET\n"
     "    case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);"),

    ("src/TextureAtlas.cpp", KELP_ANCHOR, ATLAS_LOAD_BLOCK + KELP_ANCHOR),

    # --- pouring: the Axolotl Bucket pours like a water bucket --------------------------
    ("src/BlockInteraction.cpp",
     "    if (held.craftItem == CraftItem::WaterBucket) {\n        if (solidHit == nullptr) return false;",
     "    if (held.craftItem == CraftItem::WaterBucket\n"
     "        || held.craftItem == CraftItem::AxolotlBucket) {   // AXOLOTL_BUCKET\n"
     "        if (solidHit == nullptr) return false;"),

    # --- sound -------------------------------------------------------------------------
    ("src/MobSound.hpp",
     "    BowHit,",
     "    AxolotlBucketFill,   // AXOLOTL_BUCKET\n    BowHit,"),

    ("src/SoundManager.cpp",
     "    case MobSound::BowHit: return 0.8f;",
     "    case MobSound::AxolotlBucketFill: return 0.9f;   // AXOLOTL_BUCKET\n"
     "    case MobSound::BowHit: return 0.8f;"),

    ("src/SoundManager.cpp",
     '        {MobSound::BowHit, "entities/bow", numberedNames("bowhit", 4)},',
     '        {MobSound::AxolotlBucketFill, "item/bucket", numberedNames("fill_axolotl", 3)},   // AXOLOTL_BUCKET\n'
     '        {MobSound::BowHit, "entities/bow", numberedNames("bowhit", 4)},'),

    # --- main.cpp ----------------------------------------------------------------------
    ("src/main.cpp",
     "// BUCKET: scoop water with an empty bucket, pour it with a full one.\n",
     CAPTURE_BLOCK + "// BUCKET: scoop water with an empty bucket, pour it with a full one.\n"),

    ("src/main.cpp",
     "            usedBucket = useBucket(world, inventory, camera.position, camera.forward(),",
     "            usedBucket = !axolotlCaptured   // AXOLOTL_BUCKET\n"
     "                && useBucket(world, inventory, camera.position, camera.forward(),"),

    ("src/main.cpp",
     "            if (usedBucket || usedGlassBottle) {\n                soundManager.playGlobalSound(\n",
     RELEASE_BLOCK +
     "            if (usedBucket || usedGlassBottle) {\n                soundManager.playGlobalSound(\n"),
]


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def patch_craft_count(text):
    """Appends CraftItem::AxolotlBucket before 'Count = N' using id N (Count becomes N+1)."""
    if "AxolotlBucket" in text:
        return text, None
    matches = list(re.finditer(r"(?m)^([ \t]*)Count\s*=\s*(\d+)\b", text))
    if len(matches) != 1:
        return None, "Inventory.hpp: 'Count = N' found %d times (expected 1)" % len(matches)
    match = matches[0]
    indent, number = match.group(1), int(match.group(2))
    new = "%sAxolotlBucket = %d,   // %s\n%sCount = %d" % (indent, number, TAG, indent, number + 1)
    return text[:match.start()] + new + text[match.end():], None


def patch_ui_enum(text):
    """Appends the UI tile AxolotlBucket at the END of the enum (no existing icon moves)."""
    if re.search(r"\bAxolotlBucket\b", text):
        return text, None
    match = re.search(r"(enum class UiTextureTile[^{]*\{)(.*?)(\n\};)", text, re.S)
    if not match:
        return None, "TextureAtlas.hpp: enum class UiTextureTile not found"
    body = match.group(2)
    lines = body.rstrip().split("\n")
    last = lines[-1]
    code, sep, comment = last.partition("//")
    code = code.rstrip()
    if not code.strip():
        return None, "TextureAtlas.hpp: could not find the last UiTextureTile entry"
    if code.endswith(","):
        code = code[:-1]
    lines[-1] = code + "," + ((("   //" + comment) if sep else ""))
    lines.append("    AxolotlBucket   // AXOLOTL_BUCKET: the last tile, so no other icon moves")
    new_body = "\n".join(lines)
    return text[:match.start(2)] + new_body + text[match.end(2):], None


def tile_count(atlas_hpp_text):
    match = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", atlas_hpp_text, re.S)
    if not match:
        return None
    body = re.sub(r"//[^\n]*", "", match.group(1))
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    names = [item.strip() for item in body.split(",") if item.strip()]
    if any("=" in name for name in names) or "AxolotlBucket" not in names:
        return None
    return names.index("AxolotlBucket") + 1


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
        return "UiRows/UiColumns not found: check by hand if the icon does not show"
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
    if not os.path.exists(os.path.join(ROOT, "src/entities/mobs/passive/axolotl/Axolotl.hpp")):
        print("Run apply_axolotl.py first (Axolotl.hpp not found).")
        return 1
    if not os.path.exists(os.path.join(ROOT, "assets/textures/items/axolotl_bucket.png")):
        print("warning: missing assets/textures/items/axolotl_bucket.png (the icon stays blank)")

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
            continue   # already applied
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
        backup = full + ".before_axolotl_bucket"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)

    print("Axolotl bucket applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    if note:
        print("note: " + note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
