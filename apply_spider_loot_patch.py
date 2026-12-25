#!/usr/bin/env python3
"""Spider loot: String, Spider Eye, and eating a spider eye.

  * A spider that dies drops 0-2 String; if you killed it, one time in three also a
    Spider Eye.
  * Spider Eye is food (2 hunger, 3.2 saturation) and poisons you for 5 seconds.
  * New items CraftItem::String (161) and CraftItem::SpiderEye (162), icon tiles 207
    and 208 (the atlas still has room: UiRows 36 = 216 tiles).

Only the lines for this feature are added to your files. Run it from the project root,
after the milk bucket patch:

    python3 apply_spider_loot_patch.py --dry-run
    python3 apply_spider_loot_patch.py
    (then cbuild)

Put assets/textures/items/string.png and spider_eye.png in place.
Backups: <name>.before_spider_loot
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BACKUP_SUFFIX = ".before_spider_loot"

PATCHES = {
    'src/main.cpp': r'''--- a/src/main.cpp
+++ b/src/main.cpp
@@ -28,6 +28,7 @@
 template <class Animal>
 bool animalIsBaby(const Animal&, long) { return false; }
 #include <unordered_map>   // MOB_POOF
+#include <unordered_set>   // SPIDER_LOOT
 #include "entities/core/EntityManager.hpp"
 #include "entities/core/Breeding.hpp"   // BREEDING
 #include "entities/mobs/PassiveMobSpawnRules.hpp"
@@ -4415,6 +4416,38 @@
                 lastHitMob = nullptr;
             }
         }
+        // SPIDER_LOOT: a spider that starts dying drops 0-2 string, and when you killed it
+        // a spider eye one time in three. The spiders already handled are remembered so a
+        // dying spider does not drop again every frame.
+        {
+            static std::unordered_set<const Entity*> spidersHandled;
+            std::unordered_set<const Entity*> spidersNow;
+            for (const auto& entity : entityManager.entities()) {
+                if (entity->mobType() != MobType::Spider) continue;
+                spidersNow.insert(entity.get());
+                if (!(entity->dying || entity->dead)) continue;
+                if (!spidersHandled.insert(entity.get()).second) continue;
+                const bool killedByPlayer =
+                    entity.get() == lastHitMob && glfwGetTime() - lastHitTime < 6.0;
+                const int stringCount = static_cast<int>(naturalMobSpawnRandom() % 3U);
+                if (stringCount > 0) {
+                    ItemStack lootString;
+                    lootString.craftItem = CraftItem::String;
+                    lootString.count = stringCount;
+                    entity->pendingDrops.push_back(lootString);
+                }
+                if (killedByPlayer && naturalMobSpawnRandom() % 3U == 0U) {
+                    ItemStack lootEye;
+                    lootEye.craftItem = CraftItem::SpiderEye;
+                    lootEye.count = 1;
+                    entity->pendingDrops.push_back(lootEye);
+                }
+            }
+            for (auto handled = spidersHandled.begin(); handled != spidersHandled.end();) {
+                handled = spidersNow.count(*handled) != 0 ? std::next(handled)
+                                                          : spidersHandled.erase(handled);
+            }
+        }
         for (const auto& entity : entityManager.entities()) {
             for (const ItemStack& drop : entity->pendingDrops) {
                 if (!droppedItems.spawnCraftStack(
''',
    'src/Inventory.hpp': r'''--- a/src/Inventory.hpp
+++ b/src/Inventory.hpp
@@ -287,7 +287,9 @@
     WaterBreathingPotion = 158,   // POTIONS_3
     JumpBoostPotion = 159,   // POTIONS_3
     MilkBucket = 160,   // MILK_BUCKET
-    Count = 161
+    String = 161,   // SPIDER_LOOT
+    SpiderEye = 162,   // SPIDER_LOOT
+    Count = 163
 };
 
 inline bool isValidCraftItem(CraftItem item) {
''',
    'src/Inventory.cpp': r'''--- a/src/Inventory.cpp
+++ b/src/Inventory.cpp
@@ -1193,6 +1193,8 @@
     case CraftItem::WaterBreathingPotion: return "Potion of Water Breathing";   // POTIONS_3
     case CraftItem::JumpBoostPotion: return "Potion of Leaping";   // POTIONS_3 (the Jump Boost potion)
     case CraftItem::MilkBucket: return "Milk Bucket";   // MILK_BUCKET
+    case CraftItem::String: return "String";   // SPIDER_LOOT
+    case CraftItem::SpiderEye: return "Spider Eye";   // SPIDER_LOOT
     case CraftItem::GoldenCarrot: return "Golden Carrot";   // GOLDEN_CARROT
     case CraftItem::None: return "";
     case CraftItem::Count: break;
''',
    'src/TextureAtlas.hpp': r'''--- a/src/TextureAtlas.hpp
+++ b/src/TextureAtlas.hpp
@@ -169,7 +169,9 @@
     JungleFenceGate, AcaciaFenceGate, DarkOakFenceGate, MangroveFenceGate,
     CherryFenceGate, PaleOakFenceGate, BambooFenceGate, CrimsonFenceGate,
     WarpedFenceGate, PoplarFenceGate,
-    MilkBucket   // MILK_BUCKET: tile 206 (UiRows is 36 = 216 tiles)
+    MilkBucket,   // MILK_BUCKET: tile 206 (UiRows is 36 = 216 tiles)
+    String,   // SPIDER_LOOT: tile 207
+    SpiderEye   // SPIDER_LOOT: tile 208
 };
 
 struct LoadedImage {
''',
    'src/TextureAtlas.cpp': r'''--- a/src/TextureAtlas.cpp
+++ b/src/TextureAtlas.cpp
@@ -94,6 +94,11 @@
                   && static_cast<int>(UiTextureTile::MilkBucket)
                       < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
               "Milk bucket tile must fit the UI atlas (raise UiRows first)");
+static_assert(static_cast<int>(UiTextureTile::String) == 207
+                  && static_cast<int>(UiTextureTile::SpiderEye) == 208
+                  && static_cast<int>(UiTextureTile::SpiderEye)
+                      < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
+              "String / spider eye tiles must fit the UI atlas (raise UiRows first)");
 static_assert(static_cast<int>(UiTextureTile::MelonSlice) == 165
                   && static_cast<int>(UiTextureTile::GoldNugget) == 166
                   && static_cast<int>(UiTextureTile::GlisteringMelonSlice) == 167,
@@ -732,6 +737,19 @@
             std::cerr << "Could not add milk bucket item texture '" << iconPath << "'\n";
         }
     }
+    // SPIDER_LOOT: string and spider eye icons.
+    constexpr const char* spiderLootIcons[] = {"string.png", "spider_eye.png"};
+    for (std::size_t index = 0; index < std::size(spiderLootIcons); ++index) {
+        LoadedImage icon;
+        const std::filesystem::path iconPath = directory / "items" / spiderLootIcons[index];
+        if (!loadPngRgba(iconPath.string(), icon)
+            || !copyAtlasTile(atlas, icon,
+                              static_cast<int>(UiTextureTile::String) + static_cast<int>(index),
+                              TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
+                              TextureAtlasLayout::UiColumns)) {
+            std::cerr << "Could not add item texture '" << iconPath << "'\n";
+        }
+    }
     return true;
 }
 
''',
    'src/DroppedItems.cpp': r'''--- a/src/DroppedItems.cpp
+++ b/src/DroppedItems.cpp
@@ -48,6 +48,8 @@
     case CraftItem::WaterBreathingPotion: return static_cast<int>(UiTextureTile::WaterBreathingPotion);   // POTIONS_3
     case CraftItem::JumpBoostPotion: return static_cast<int>(UiTextureTile::JumpBoostPotion);   // POTIONS_3
     case CraftItem::MilkBucket: return static_cast<int>(UiTextureTile::MilkBucket);   // MILK_BUCKET
+    case CraftItem::String: return static_cast<int>(UiTextureTile::String);   // SPIDER_LOOT
+    case CraftItem::SpiderEye: return static_cast<int>(UiTextureTile::SpiderEye);   // SPIDER_LOOT
     case CraftItem::RawCod: return static_cast<int>(UiTextureTile::RawCod);   // FISH_ITEMS
     case CraftItem::RawSalmon: return static_cast<int>(UiTextureTile::RawSalmon);   // FISH_ITEMS
     case CraftItem::TropicalFish: return static_cast<int>(UiTextureTile::TropicalFish);   // FISH_ITEMS
@@ -1150,6 +1152,8 @@
             {CraftItem::WaterBreathingPotion, {"water_breathing_potion", "speed_potion"}},
             {CraftItem::JumpBoostPotion, {"jump_boost_potion", "speed_potion"}},
             {CraftItem::MilkBucket, {"milk_bucket", "water_bucket"}},
+            {CraftItem::String, {"string"}},
+            {CraftItem::SpiderEye, {"spider_eye"}},
         };
         for (const IconModel& entry : overrides) {
             VoxelModel& model = craftVoxels[static_cast<std::size_t>(entry.item)];
''',
    'src/HandRenderer.hpp': r'''--- a/src/HandRenderer.hpp
+++ b/src/HandRenderer.hpp
@@ -361,6 +361,8 @@
             case CraftItem::WaterBreathingPotion: return static_cast<int>(UiTextureTile::WaterBreathingPotion);   // POTIONS_3
             case CraftItem::JumpBoostPotion: return static_cast<int>(UiTextureTile::JumpBoostPotion);   // POTIONS_3
             case CraftItem::MilkBucket: return static_cast<int>(UiTextureTile::MilkBucket);   // MILK_BUCKET
+            case CraftItem::String: return static_cast<int>(UiTextureTile::String);   // SPIDER_LOOT
+            case CraftItem::SpiderEye: return static_cast<int>(UiTextureTile::SpiderEye);   // SPIDER_LOOT
             case CraftItem::RawCod: return static_cast<int>(UiTextureTile::RawCod);   // FISH_ITEMS
             case CraftItem::RawSalmon: return static_cast<int>(UiTextureTile::RawSalmon);   // FISH_ITEMS
             case CraftItem::TropicalFish: return static_cast<int>(UiTextureTile::TropicalFish);   // FISH_ITEMS
''',
    'src/InventoryUI.cpp': r'''--- a/src/InventoryUI.cpp
+++ b/src/InventoryUI.cpp
@@ -1038,6 +1038,8 @@
            || item == CraftItem::WaterBreathingPotion   // POTIONS_3
            || item == CraftItem::JumpBoostPotion
            || item == CraftItem::MilkBucket   // MILK_BUCKET
+           || item == CraftItem::String   // SPIDER_LOOT
+           || item == CraftItem::SpiderEye
            || item == CraftItem::FireResistancePotion) {
         // Sugar and sugar cane use their item sprites from the same atlas.
 
@@ -1100,6 +1102,8 @@
         : item == CraftItem::WaterBreathingPotion ? UiTextureTile::WaterBreathingPotion   // POTIONS_3
         : item == CraftItem::JumpBoostPotion ? UiTextureTile::JumpBoostPotion
         : item == CraftItem::MilkBucket ? UiTextureTile::MilkBucket   // MILK_BUCKET
+        : item == CraftItem::String ? UiTextureTile::String   // SPIDER_LOOT
+        : item == CraftItem::SpiderEye ? UiTextureTile::SpiderEye
         : UiTextureTile::Stick;
         const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(static_cast<int>(tile));
         addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, 1.0f, true,
''',
    'src/SurvivalStats.cpp': r'''--- a/src/SurvivalStats.cpp
+++ b/src/SurvivalStats.cpp
@@ -27,6 +27,7 @@
     case CraftItem::Apple: return 2.4f;
     case CraftItem::MelonSlice: return 1.2f;
     case CraftItem::Carrot: return 3.6f;
+    case CraftItem::SpiderEye: return 3.2f;   // SPIDER_LOOT
     case CraftItem::GoldenCarrot: return 14.4f;   // GOLDEN_CARROT
     case CraftItem::Potato: return 0.6f;
     case CraftItem::SweetBerries: return 0.4f;
@@ -59,6 +60,7 @@
     case CraftItem::Apple: return 4;
     case CraftItem::MelonSlice: return 2;
     case CraftItem::Carrot: return 3;
+    case CraftItem::SpiderEye: return 2;   // SPIDER_LOOT
     case CraftItem::GoldenCarrot: return 6;   // GOLDEN_CARROT
     case CraftItem::Potato: return 1;
     case CraftItem::SweetBerries: return 2;
''',
    'src/FoodEffects.hpp': r'''--- a/src/FoodEffects.hpp
+++ b/src/FoodEffects.hpp
@@ -11,6 +11,7 @@
 //   Rotten Flesh  80%  Hunger I   0:30
 //   Raw Chicken   30%  Hunger I   0:30
 //   Pufferfish   100%  Hunger III 0:15, Nausea 0:15, Poison II 1:00
+//   Spider Eye   100%  Poison I   0:05
 //
 // To give another food an effect, add a case here. (Spider Eye, Poisonous Potato,
 // Golden Apple... can use the same helper once those items exist.)
@@ -23,6 +24,9 @@
     case CraftItem::RawChicken:
         if (roll() < 0.3f) effects.add(EffectType::Hunger, 30.0f, 0);
         break;
+    case CraftItem::SpiderEye:   // SPIDER_LOOT
+        effects.add(EffectType::Poison, 5.0f, 0);
+        break;
     case CraftItem::Pufferfish:
         effects.add(EffectType::Hunger, 15.0f, 2);
         effects.add(EffectType::Nausea, 15.0f, 0);
''',
    'tests/SurvivalStatsTests.cpp': r'''--- a/tests/SurvivalStatsTests.cpp
+++ b/tests/SurvivalStatsTests.cpp
@@ -77,6 +77,11 @@
         applyFoodEffects(CraftItem::RawChicken, chicken, [] { return 0.4f; });
         passed &= expect(!chicken.active(EffectType::Hunger),
                          "raw chicken gives Hunger only 30 percent of the time");
+        StatusEffects eye;
+        applyFoodEffects(CraftItem::SpiderEye, eye, [] { return 0.99f; });
+        passed &= expect(eye.active(EffectType::Poison) && eye.secondsLeft(EffectType::Poison) == 5.0f
+                         && foodNutrition(CraftItem::SpiderEye) == 2,
+                         "a spider eye restores two hunger and always poisons for 5 seconds");
         StatusEffects puffer;
         applyFoodEffects(CraftItem::Pufferfish, puffer, [] { return 0.99f; });
         passed &= expect(puffer.active(EffectType::Hunger) && puffer.amplifier(EffectType::Hunger) == 2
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
