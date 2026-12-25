#!/usr/bin/env python3
"""Spider loot, part 2: the item definitions for YOUR current files.

The first script already changed main.cpp (the loot), HandRenderer.hpp, SurvivalStats.cpp,
FoodEffects.hpp and the test. This one adds the items themselves:

  * CraftItem::String (id 169) and CraftItem::SpiderEye (id 170), names, icons
    (tiles 215 and 216), the dropped / hand / inventory drawing of both.
  * UiRows 36 -> 37: tile 216 does not fit in 216 tiles.

Run it from the project root:

    python3 apply_spider_loot_patch_2.py --dry-run
    python3 apply_spider_loot_patch_2.py
    (then cbuild)

Backups: <name>.before_spider_loot_2
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BACKUP_SUFFIX = ".before_spider_loot_2"

PATCHES = {
    'src/Inventory.hpp': r'''--- a/src/Inventory.hpp
+++ b/src/Inventory.hpp
@@ -295,7 +295,9 @@
     HorseArmorNetherite = 166,
     Bone = 167,   // SKELETON
     Arrow = 168,   // SKELETON
-    Count = 169
+    String = 169,   // SPIDER_LOOT
+    SpiderEye = 170,   // SPIDER_LOOT
+    Count = 171
 };
 
 inline bool isValidCraftItem(CraftItem item) {
''',
    'src/Inventory.cpp': r'''--- a/src/Inventory.cpp
+++ b/src/Inventory.cpp
@@ -1127,6 +1127,8 @@
     case CraftItem::SweetBerries: return "Sweet Berries";
     case CraftItem::Bone: return "Bone";   // SKELETON
     case CraftItem::Arrow: return "Arrow";   // SKELETON
+    case CraftItem::String: return "String";   // SPIDER_LOOT
+    case CraftItem::SpiderEye: return "Spider Eye";   // SPIDER_LOOT
     case CraftItem::SlimeBall: return "Slime Ball";   // SLIME_LOOT
     case CraftItem::RawCod: return "Raw Cod";   // FISH_ITEMS
     case CraftItem::RawSalmon: return "Raw Salmon";   // FISH_ITEMS
''',
    'src/TextureAtlas.hpp': r'''--- a/src/TextureAtlas.hpp
+++ b/src/TextureAtlas.hpp
@@ -178,6 +178,8 @@
     HorseArmorNetherite,
     Bone,   // SKELETON
     Arrow,   // SKELETON
+    String,   // SPIDER_LOOT: tile 215
+    SpiderEye,   // SPIDER_LOOT: tile 216 (UiRows raised to 37 = 222 tiles)
 };
 
 struct LoadedImage {
''',
    'src/TextureAtlas.cpp': r'''--- a/src/TextureAtlas.cpp
+++ b/src/TextureAtlas.cpp
@@ -121,6 +121,11 @@
                   && static_cast<int>(UiTextureTile::HorseArmorNetherite)
                       < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
               "Horse armor item tiles must match generate_atlas.py and fit the UI atlas");
+static_assert(static_cast<int>(UiTextureTile::String) == 215
+                  && static_cast<int>(UiTextureTile::SpiderEye) == 216
+                  && static_cast<int>(UiTextureTile::SpiderEye)
+                      < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
+              "String / spider eye tiles must fit the UI atlas (raise UiRows first)");
 static_assert(static_cast<int>(UiTextureTile::MelonSlice) == 165
                   && static_cast<int>(UiTextureTile::GoldNugget) == 166
                   && static_cast<int>(UiTextureTile::GlisteringMelonSlice) == 167,
@@ -878,6 +883,8 @@
     const SkeletonIcon skeletonIcons[] = {
         {static_cast<int>(UiTextureTile::Bone), "bone.png"},
         {static_cast<int>(UiTextureTile::Arrow), "arrow.png"},
+        {static_cast<int>(UiTextureTile::String), "string.png"},       // SPIDER_LOOT
+        {static_cast<int>(UiTextureTile::SpiderEye), "spider_eye.png"},   // SPIDER_LOOT
     };
     for (const SkeletonIcon& entry : skeletonIcons) {
         LoadedImage icon;
''',
    'src/TextureAtlasLayout.hpp': r'''--- a/src/TextureAtlasLayout.hpp
+++ b/src/TextureAtlasLayout.hpp
@@ -21,7 +21,7 @@
 constexpr int UiTileSize = 18;
 constexpr int UiPadding = 2;
 constexpr int UiColumns = 6;
-constexpr int UiRows = 36;   // WOOD_FENCE_ITEMS   // POTIONS_2 (was 29)
+constexpr int UiRows = 37;   // SPIDER_LOOT (was 36)   // WOOD_FENCE_ITEMS   // POTIONS_2 (was 29)
 constexpr int UiCellSize = UiTileSize + UiPadding * 2;
 constexpr int UiWidth = UiColumns * UiCellSize;
 constexpr int UiHeight = UiRows * UiCellSize;
''',
    'src/DroppedItems.cpp': r'''--- a/src/DroppedItems.cpp
+++ b/src/DroppedItems.cpp
@@ -50,6 +50,8 @@
     case CraftItem::WaterBreathingPotion: return static_cast<int>(UiTextureTile::WaterBreathingPotion);   // POTIONS_3
     case CraftItem::JumpBoostPotion: return static_cast<int>(UiTextureTile::JumpBoostPotion);   // POTIONS_3
     case CraftItem::MilkBucket: return static_cast<int>(UiTextureTile::MilkBucket);   // MILK_BUCKET
+    case CraftItem::String: return static_cast<int>(UiTextureTile::String);   // SPIDER_LOOT
+    case CraftItem::SpiderEye: return static_cast<int>(UiTextureTile::SpiderEye);   // SPIDER_LOOT
     case CraftItem::HorseArmorLeather: return static_cast<int>(UiTextureTile::HorseArmorLeather);
     case CraftItem::HorseArmorCopper: return static_cast<int>(UiTextureTile::HorseArmorCopper);
     case CraftItem::HorseArmorIron: return static_cast<int>(UiTextureTile::HorseArmorIron);
@@ -1164,6 +1166,8 @@
             {CraftItem::WaterBreathingPotion, {"water_breathing_potion", "speed_potion"}},
             {CraftItem::JumpBoostPotion, {"jump_boost_potion", "speed_potion"}},
             {CraftItem::MilkBucket, {"milk_bucket", "water_bucket"}},
+            {CraftItem::String, {"string"}},
+            {CraftItem::SpiderEye, {"spider_eye"}},
         };
         for (const IconModel& entry : overrides) {
             VoxelModel& model = craftVoxels[static_cast<std::size_t>(entry.item)];
''',
    'src/InventoryUI.cpp': r'''--- a/src/InventoryUI.cpp
+++ b/src/InventoryUI.cpp
@@ -1075,6 +1075,8 @@
            || item == CraftItem::WaterBreathingPotion   // POTIONS_3
            || item == CraftItem::JumpBoostPotion
            || item == CraftItem::MilkBucket   // MILK_BUCKET
+           || item == CraftItem::String   // SPIDER_LOOT
+           || item == CraftItem::SpiderEye
            || item == CraftItem::FireResistancePotion) {
         // Sugar and sugar cane use their item sprites from the same atlas.
 
@@ -1137,6 +1139,8 @@
         : item == CraftItem::WaterBreathingPotion ? UiTextureTile::WaterBreathingPotion   // POTIONS_3
         : item == CraftItem::JumpBoostPotion ? UiTextureTile::JumpBoostPotion
         : item == CraftItem::MilkBucket ? UiTextureTile::MilkBucket   // MILK_BUCKET
+        : item == CraftItem::String ? UiTextureTile::String   // SPIDER_LOOT
+        : item == CraftItem::SpiderEye ? UiTextureTile::SpiderEye
         : item == CraftItem::HorseArmorLeather ? UiTextureTile::HorseArmorLeather
         : item == CraftItem::HorseArmorCopper ? UiTextureTile::HorseArmorCopper
         : item == CraftItem::HorseArmorIron ? UiTextureTile::HorseArmorIron
''',
}

FULL_FILES = {}


def split_hunks(patch_text):
    header, hunks, current = [], [], None
    for line in patch_text.splitlines(keepends=True):
        if line.startswith("@@ "):
            current = [line]
            hunks.append(current)
        elif current is None:
            header.append(line)
        else:
            current.append(line)
    return "".join(header), ["".join(hunk) for hunk in hunks]


def run_patch(target, patch_text, extra, fuzz="2"):
    with tempfile.NamedTemporaryFile("w", suffix=".patch", delete=False,
                                     encoding="utf-8", newline="\n") as handle:
        handle.write(patch_text)
        patch_file = handle.name
    try:
        return subprocess.run(
            ["patch", "-l", "-F" + fuzz, "--no-backup-if-mismatch", "-r", os.devnull,
             "-i", patch_file] + extra + [target],
            capture_output=True, text=True, stdin=subprocess.DEVNULL)
    finally:
        os.unlink(patch_file)


def describe(hunk):
    lines = hunk.splitlines()
    changed = [l for l in lines[1:] if l[:1] in "+-" and l[1:].strip()]
    return "%s   e.g. %s" % (lines[0].split("@@")[1].strip(),
                             changed[0][:90] if changed else "")


def patch_file(full_path, patch_text, work_dir):
    """Applies every hunk to a temporary copy. Returns (work_copy, results, failed)."""
    header, hunks = split_hunks(patch_text)
    work = os.path.join(work_dir, os.path.basename(full_path))
    shutil.copyfile(full_path, work)
    results, failed = [], []
    for number, hunk in enumerate(hunks, 1):
        text = header + hunk
        # Looser matching here: a hunk whose new lines are already in the file counts as
        # applied even if you edited its surrounding lines.
        if run_patch(work, text, ["-R", "--dry-run"], fuzz="3").returncode == 0:
            results.append("already")
        elif run_patch(work, text, ["-N"]).returncode == 0:
            results.append("applied")
        else:
            results.append("failed")
            failed.append((number, hunk))
    return work, results, failed


def locate(root, path, chosen):
    """A path starting with */ is searched for in the whole project."""
    if not path.startswith("*/"):
        return os.path.join(root, path)
    if chosen:
        return os.path.abspath(chosen)
    name = path[2:]
    found = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "build", "node_modules", "__pycache__")]
        if name in files:
            found.append(os.path.join(folder, name))
    if len(found) > 1:
        print("[SEVERAL ] %s exists %d times: %s" % (name, len(found),
              ", ".join(os.path.relpath(p, root) for p in found)))
        print("             run again with --generator <the one your build uses>")
        return None
    return found[0] if found else None


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=".", help="project root (default: current folder)")
    parser.add_argument("--dry-run", action="store_true", help="change nothing, only report")
    parser.add_argument("--partial", action="store_true",
                        help="apply the hunks that fit even if others fail (writes .rej files)")
    parser.add_argument("--generator", help="path of generate_atlas.py if there are several copies")
    args = parser.parse_args()
    root = os.path.abspath(args.root)

    if shutil.which("patch") is None:
        sys.exit("The 'patch' program is missing. Install it with: sudo apt install patch")
    if not os.path.isfile(os.path.join(root, "src", "main.cpp")):
        sys.exit("src/main.cpp not found: run this from the project root or pass --root.")

    problems = changed = 0
    with tempfile.TemporaryDirectory() as work_dir:
        for path, patch_text in PATCHES.items():
            full_path = locate(root, path, args.generator)
            if full_path is None or not os.path.isfile(full_path):
                if path in FULL_FILES:
                    print("[new     ] %s (file did not exist)" % path)
                    if not args.dry_run:
                        with open(full_path, "w", encoding="utf-8", newline="\n") as handle:
                            handle.write(FULL_FILES[path])
                        changed += 1
                else:
                    print("[MISSING ] %s: file not found, skipped" % path)
                    problems += 1
                continue

            work, results, failed = patch_file(full_path, patch_text, work_dir)
            applied = results.count("applied")
            already = results.count("already")
            if failed and not args.partial:
                print("[CONFLICT] %s: left untouched, %d hunk(s) do not fit your version:"
                      % (path, len(failed)))
                for number, hunk in failed:
                    print("             hunk %d: %s" % (number, describe(hunk)))
                problems += 1
                continue
            if applied == 0 and not failed:
                print("[done    ] %s: already contains the changes" % path)
                continue
            summary = "%d hunk(s) applied, %d already there" % (applied, already)
            if args.dry_run:
                print("[would   ] %s: %s%s" % (path, summary,
                      ", %d would go to .rej" % len(failed) if failed else ""))
                continue
            backup = full_path + BACKUP_SUFFIX
            if not os.path.exists(backup):
                shutil.copy2(full_path, backup)
            shutil.copyfile(work, full_path)
            if failed:
                header = split_hunks(patch_text)[0]
                with open(full_path + ".rej", "w", encoding="utf-8") as handle:
                    handle.write(header + "".join(hunk for _, hunk in failed))
                print("[PARTIAL ] %s: %s; %d hunk(s) saved in %s.rej"
                      % (path, summary, len(failed), path))
                problems += 1
            else:
                print("[patched ] %s: %s" % (path, summary))
            changed += 1

    print()
    if args.dry_run:
        print("Dry run finished: nothing was changed.")
    else:
        print("%d file(s) changed. Backups end with %s" % (changed, BACKUP_SUFFIX))
    if problems:
        print("%d file(s) need attention (see above); send me those lines and I will fix them."
              % problems)
        sys.exit(1)
    print("Now run your build (cbuild).")


if __name__ == "__main__":
    main()
