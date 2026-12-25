#!/usr/bin/env python3
"""Milk Bucket.

  * Use an empty Bucket on an adult cow / mooshroom -> it becomes a Milk Bucket.
  * Hold the right mouse button on a Milk Bucket (1.6 s) -> every status effect is
    cured and you get the empty Bucket back.
  * New item CraftItem::MilkBucket (id 160) with the icon tile 206 (the next free tile
    after the fences; UiRows 36 already has room, so the layout and the generator are
    not touched).

Only the lines for the milk bucket are added; everything else in your files stays
as it is. Run it from the project root, after the food effects patches:

    python3 apply_milk_bucket_patch.py --dry-run
    python3 apply_milk_bucket_patch.py
    (then cbuild)

Put assets/textures/items/milk_bucket.png in place (without it the water bucket icon
is used). Backups: <name>.before_milk_bucket
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BACKUP_SUFFIX = ".before_milk_bucket"

PATCHES = {
    'src/main.cpp': r'''--- a/src/main.cpp
+++ b/src/main.cpp
@@ -18,6 +18,15 @@
 #include "Chest.hpp"
 #include "StatusEffects.hpp"
 #include "FoodEffects.hpp"
+
+// MILK_BUCKET: asks an animal whether it is a baby, if its class can tell (calves
+// cannot be milked). Animals without isBaby() count as adults.
+template <class Animal>
+auto animalIsBaby(const Animal& animal, int) -> decltype(static_cast<bool>(animal.isBaby())) {
+    return animal.isBaby();
+}
+template <class Animal>
+bool animalIsBaby(const Animal&, long) { return false; }
 #include <unordered_map>   // MOB_POOF
 #include "entities/core/EntityManager.hpp"
 #include "entities/core/Breeding.hpp"   // BREEDING
@@ -5177,6 +5186,20 @@
                 shearedSheep = true;
             }
         }
+        // MILK_BUCKET: an empty bucket used on an adult cow or mooshroom fills with milk.
+        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen
+            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr
+            && meleeTarget->mobType() == MobType::Cow) {
+            const std::size_t milkSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
+            const ItemStack& milkHeld = inventory.slot(milkSlot);
+            if (milkHeld.isCraftItem() && milkHeld.craftItem == CraftItem::Bucket
+                && !animalIsBaby(*static_cast<Cow*>(meleeTarget), 0)
+                && inventory.remove(milkSlot, 1)) {
+                (void)inventory.add(CraftItem::MilkBucket, 1);
+                soundManager.playGlobalSound(MobSound::WaterBucketFill);
+                shearedSheep = true;   // the click is used up
+            }
+        }
 // BUCKET: scoop water with an empty bucket, pour it with a full one.
         bool usedBucket = false;
         bool usedGlassBottle = false;
@@ -5200,7 +5223,8 @@
             const std::size_t selected = Inventory::MainSlotCount + inventory.selectedHotbar();
             const ItemStack heldPotion = inventory.slot(selected);   // copy: remove() may empty the slot
             const bool potionInHand = heldPotion.isCraftItem()
-                && isDrinkablePotion(heldPotion.craftItem);
+                && (isDrinkablePotion(heldPotion.craftItem)
+                    || heldPotion.craftItem == CraftItem::MilkBucket);   // MILK_BUCKET
             const bool canDrink = potionInHand && rightMouseDown && !inventoryOpen
                 && !craftingOpen && !worldMouseBlockedUntilRelease;
             if (drinkTimer >= 0.0f && (!canDrink || selected != drinkSlot)) {
@@ -5230,12 +5254,15 @@
                             statusEffects.add(EffectType::WaterBreathing, 180.0f);
                         } else if (heldPotion.craftItem == CraftItem::JumpBoostPotion) {
                             statusEffects.add(EffectType::JumpBoost, 180.0f);
+                        } else if (heldPotion.craftItem == CraftItem::MilkBucket) {
+                            statusEffects.clear();   // MILK_BUCKET: milk cures every effect
                         } else {
                             (void)survival.heal(8.0f);   // Healing is instant, not a timed effect
                             ambientParticles.spawnPotionBurst(
                                 player.position(), 0.97f, 0.14f, 0.14f);   // POTION_FX
                         }
-                        (void)inventory.add(CraftItem::EmptyGlassBottle, 1);
+                        (void)inventory.add(heldPotion.craftItem == CraftItem::MilkBucket
+                                                ? CraftItem::Bucket : CraftItem::EmptyGlassBottle, 1);
                         drankPotion = true;
                     }
                 } else if (drinkSoundTimer <= 0.0f) {
''',
    'src/InventoryUI.cpp': r'''--- a/src/InventoryUI.cpp
+++ b/src/InventoryUI.cpp
@@ -1037,6 +1037,7 @@
            || item == CraftItem::RegenerationPotion
            || item == CraftItem::WaterBreathingPotion   // POTIONS_3
            || item == CraftItem::JumpBoostPotion
+           || item == CraftItem::MilkBucket   // MILK_BUCKET
            || item == CraftItem::FireResistancePotion) {
         // Sugar and sugar cane use their item sprites from the same atlas.
 
@@ -1098,6 +1099,7 @@
         : item == CraftItem::RegenerationPotion ? UiTextureTile::RegenerationPotion
         : item == CraftItem::WaterBreathingPotion ? UiTextureTile::WaterBreathingPotion   // POTIONS_3
         : item == CraftItem::JumpBoostPotion ? UiTextureTile::JumpBoostPotion
+        : item == CraftItem::MilkBucket ? UiTextureTile::MilkBucket   // MILK_BUCKET
         : UiTextureTile::Stick;
         const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(static_cast<int>(tile));
         addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, 1.0f, true,
''',
    'src/Inventory.hpp': r'''--- a/src/Inventory.hpp
+++ b/src/Inventory.hpp
@@ -286,7 +286,8 @@
     RegenerationPotion = 157,   // POTIONS_2
     WaterBreathingPotion = 158,   // POTIONS_3
     JumpBoostPotion = 159,   // POTIONS_3
-    Count = 160
+    MilkBucket = 160,   // MILK_BUCKET
+    Count = 161
 };
 
 inline bool isValidCraftItem(CraftItem item) {
''',
    'src/Inventory.cpp': r'''--- a/src/Inventory.cpp
+++ b/src/Inventory.cpp
@@ -1192,6 +1192,7 @@
     case CraftItem::RegenerationPotion: return "Potion of Regeneration";   // POTIONS_2
     case CraftItem::WaterBreathingPotion: return "Potion of Water Breathing";   // POTIONS_3
     case CraftItem::JumpBoostPotion: return "Potion of Leaping";   // POTIONS_3 (the Jump Boost potion)
+    case CraftItem::MilkBucket: return "Milk Bucket";   // MILK_BUCKET
     case CraftItem::GoldenCarrot: return "Golden Carrot";   // GOLDEN_CARROT
     case CraftItem::None: return "";
     case CraftItem::Count: break;
''',
    'src/TextureAtlas.hpp': r'''--- a/src/TextureAtlas.hpp
+++ b/src/TextureAtlas.hpp
@@ -168,7 +168,8 @@
     PoplarFence, OakFenceGate, SpruceFenceGate, BirchFenceGate,
     JungleFenceGate, AcaciaFenceGate, DarkOakFenceGate, MangroveFenceGate,
     CherryFenceGate, PaleOakFenceGate, BambooFenceGate, CrimsonFenceGate,
-    WarpedFenceGate, PoplarFenceGate
+    WarpedFenceGate, PoplarFenceGate,
+    MilkBucket   // MILK_BUCKET: tile 206 (UiRows is 36 = 216 tiles)
 };
 
 struct LoadedImage {
''',
    'src/TextureAtlas.cpp': r'''--- a/src/TextureAtlas.cpp
+++ b/src/TextureAtlas.cpp
@@ -90,6 +90,10 @@
                   && static_cast<int>(UiTextureTile::JumpBoostPotion)
                       < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
               "Water breathing / leaping tiles must fit the UI atlas (raise UiRows first)");
+static_assert(static_cast<int>(UiTextureTile::MilkBucket) == 206
+                  && static_cast<int>(UiTextureTile::MilkBucket)
+                      < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
+              "Milk bucket tile must fit the UI atlas (raise UiRows first)");
 static_assert(static_cast<int>(UiTextureTile::MelonSlice) == 165
                   && static_cast<int>(UiTextureTile::GoldNugget) == 166
                   && static_cast<int>(UiTextureTile::GlisteringMelonSlice) == 167,
@@ -714,6 +718,20 @@
             std::cerr << "Could not add potion item texture '" << iconPath << "'\n";
         }
     }
+    // MILK_BUCKET: milk bucket icon (the water bucket icon if the file is missing).
+    {
+        LoadedImage icon;
+        const std::filesystem::path iconPath = directory / "items" / "milk_bucket.png";
+        if (!loadPngRgba(iconPath.string(), icon)) {
+            std::cerr << "Using the water bucket icon instead of '" << iconPath << "'\n";
+            (void)loadPngRgba((directory / "items" / "water_bucket.png").string(), icon);
+        }
+        if (!copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::MilkBucket),
+                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
+                           TextureAtlasLayout::UiColumns)) {
+            std::cerr << "Could not add milk bucket item texture '" << iconPath << "'\n";
+        }
+    }
     return true;
 }
 
''',
    'src/DroppedItems.cpp': r'''--- a/src/DroppedItems.cpp
+++ b/src/DroppedItems.cpp
@@ -47,6 +47,7 @@
     case CraftItem::RegenerationPotion: return static_cast<int>(UiTextureTile::RegenerationPotion);   // POTIONS_2
     case CraftItem::WaterBreathingPotion: return static_cast<int>(UiTextureTile::WaterBreathingPotion);   // POTIONS_3
     case CraftItem::JumpBoostPotion: return static_cast<int>(UiTextureTile::JumpBoostPotion);   // POTIONS_3
+    case CraftItem::MilkBucket: return static_cast<int>(UiTextureTile::MilkBucket);   // MILK_BUCKET
     case CraftItem::RawCod: return static_cast<int>(UiTextureTile::RawCod);   // FISH_ITEMS
     case CraftItem::RawSalmon: return static_cast<int>(UiTextureTile::RawSalmon);   // FISH_ITEMS
     case CraftItem::TropicalFish: return static_cast<int>(UiTextureTile::TropicalFish);   // FISH_ITEMS
@@ -1148,6 +1149,7 @@
             {CraftItem::RegenerationPotion, {"regeneration_potion", "speed_potion"}},
             {CraftItem::WaterBreathingPotion, {"water_breathing_potion", "speed_potion"}},
             {CraftItem::JumpBoostPotion, {"jump_boost_potion", "speed_potion"}},
+            {CraftItem::MilkBucket, {"milk_bucket", "water_bucket"}},
         };
         for (const IconModel& entry : overrides) {
             VoxelModel& model = craftVoxels[static_cast<std::size_t>(entry.item)];
''',
    'src/HandRenderer.hpp': r'''--- a/src/HandRenderer.hpp
+++ b/src/HandRenderer.hpp
@@ -360,6 +360,7 @@
             case CraftItem::RegenerationPotion: return static_cast<int>(UiTextureTile::RegenerationPotion);   // POTIONS_2
             case CraftItem::WaterBreathingPotion: return static_cast<int>(UiTextureTile::WaterBreathingPotion);   // POTIONS_3
             case CraftItem::JumpBoostPotion: return static_cast<int>(UiTextureTile::JumpBoostPotion);   // POTIONS_3
+            case CraftItem::MilkBucket: return static_cast<int>(UiTextureTile::MilkBucket);   // MILK_BUCKET
             case CraftItem::RawCod: return static_cast<int>(UiTextureTile::RawCod);   // FISH_ITEMS
             case CraftItem::RawSalmon: return static_cast<int>(UiTextureTile::RawSalmon);   // FISH_ITEMS
             case CraftItem::TropicalFish: return static_cast<int>(UiTextureTile::TropicalFish);   // FISH_ITEMS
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
