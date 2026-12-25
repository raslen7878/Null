#!/usr/bin/env python3
"""Adds the Night Vision and Regeneration potions to YOUR current files (second patch).

Run it from the project root (the folder that contains src/):

    python3 apply_potion_patch_2.py --dry-run     # only report what would happen
    python3 apply_potion_patch_2.py               # apply

It only touches the 8 files listed below, hunk by hunk, so your own code stays as
it is. A hunk that is already there is skipped (safe to run twice). If a hunk does
not fit, the whole file is left untouched and the problem is listed.
Backups: <name>.before_potion_patch2
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BACKUP_SUFFIX = ".before_potion_patch2"

PATCHES = {
    'src/main.cpp': r'''--- a/src/main.cpp
+++ b/src/main.cpp
@@ -969,20 +969,16 @@
     };
     const auto brewingSlotAccepts = [&](int slot, const ItemStack& item) {
         if (slot >= 0 && slot < 3) {
-            return item.isCraftItem()
-                && (item.craftItem == CraftItem::EmptyGlassBottle
-                    || item.craftItem == CraftItem::WaterBottle
-                    || item.craftItem == CraftItem::AwkwardPotion
-                    || item.craftItem == CraftItem::SpeedPotion
-                    || item.craftItem == CraftItem::HealingPotion
-                    || item.craftItem == CraftItem::FireResistancePotion);
+            return item.isCraftItem() && isBrewingBottle(item.craftItem);
         }
         if (slot == 3) return isBrewingFuel(item);
         return slot == 4 && item.isCraftItem()
             && (item.craftItem == CraftItem::NetherWart
                 || item.craftItem == CraftItem::Sugar
                 || item.craftItem == CraftItem::GlisteringMelonSlice
-                || item.craftItem == CraftItem::MagmaCream);
+                || item.craftItem == CraftItem::MagmaCream
+                || item.craftItem == CraftItem::GoldenCarrot   // night vision
+                || item.craftItem == CraftItem::GoldNugget);   // regeneration (TEMPORARY: stands in for Ghast Tear)
     };
     // Brewing stands use five position-keyed container slots: three bottles, plank fuel,
     // and a Nether Wart ingredient. The existing save path keeps them persistent.
@@ -1069,19 +1065,37 @@
             return false;
         }
         const CraftItem reagent = ingredient.craftItem;
-        const CraftItem inputPotion = reagent == CraftItem::NetherWart
-            ? CraftItem::WaterBottle
-            : (reagent == CraftItem::Sugar
-                || reagent == CraftItem::GlisteringMelonSlice
-                || reagent == CraftItem::MagmaCream)
-                ? CraftItem::AwkwardPotion : CraftItem::None;
-        const CraftItem outputPotion = reagent == CraftItem::NetherWart
-            ? CraftItem::AwkwardPotion
-            : reagent == CraftItem::Sugar ? CraftItem::SpeedPotion
-            : reagent == CraftItem::GlisteringMelonSlice
-                ? CraftItem::HealingPotion
-            : reagent == CraftItem::MagmaCream
-                ? CraftItem::FireResistancePotion : CraftItem::None;
+        // reagent -> the bottle it needs and the bottle it makes
+        CraftItem inputPotion = CraftItem::None;
+        CraftItem outputPotion = CraftItem::None;
+        switch (reagent) {
+        case CraftItem::NetherWart:
+            inputPotion = CraftItem::WaterBottle;
+            outputPotion = CraftItem::AwkwardPotion;
+            break;
+        case CraftItem::Sugar:
+            inputPotion = CraftItem::AwkwardPotion;
+            outputPotion = CraftItem::SpeedPotion;
+            break;
+        case CraftItem::GlisteringMelonSlice:
+            inputPotion = CraftItem::AwkwardPotion;
+            outputPotion = CraftItem::HealingPotion;
+            break;
+        case CraftItem::MagmaCream:
+            inputPotion = CraftItem::AwkwardPotion;
+            outputPotion = CraftItem::FireResistancePotion;
+            break;
+        case CraftItem::GoldenCarrot:
+            inputPotion = CraftItem::AwkwardPotion;
+            outputPotion = CraftItem::NightVisionPotion;
+            break;
+        case CraftItem::GoldNugget:   // TEMPORARY: stands in for the Ghast Tear
+            inputPotion = CraftItem::AwkwardPotion;
+            outputPotion = CraftItem::RegenerationPotion;
+            break;
+        default:
+            break;
+        }
         if (inputPotion == CraftItem::None || outputPotion == CraftItem::None) {
             progress = 0.0f;
             return false;
@@ -1409,6 +1423,7 @@
         const double now = glfwGetTime();
         const float deltaTime = std::min(static_cast<float>(now - lastTime), 0.05f);
         statusEffects.update(deltaTime);
+        (void)survival.heal(statusEffects.regenerationHealing(deltaTime));
         lastTime = now;
         dayNight.update(deltaTime);
         // BED: the fade-out / time jump / fade-in sequence.
@@ -4847,9 +4862,7 @@
             const std::size_t selected = Inventory::MainSlotCount + inventory.selectedHotbar();
             const ItemStack heldPotion = inventory.slot(selected);   // copy: remove() may empty the slot
             const bool potionInHand = heldPotion.isCraftItem()
-                && (heldPotion.craftItem == CraftItem::SpeedPotion
-                    || heldPotion.craftItem == CraftItem::HealingPotion
-                    || heldPotion.craftItem == CraftItem::FireResistancePotion);
+                && isDrinkablePotion(heldPotion.craftItem);
             const bool canDrink = potionInHand && rightMouseDown && !inventoryOpen
                 && !craftingOpen && !worldMouseBlockedUntilRelease;
             if (drinkTimer >= 0.0f && (!canDrink || selected != drinkSlot)) {
@@ -4871,6 +4884,10 @@
                             statusEffects.add(EffectType::Speed, 180.0f);
                         } else if (heldPotion.craftItem == CraftItem::FireResistancePotion) {
                             statusEffects.add(EffectType::FireResistance, 180.0f);
+                        } else if (heldPotion.craftItem == CraftItem::NightVisionPotion) {
+                            statusEffects.add(EffectType::NightVision, 180.0f);
+                        } else if (heldPotion.craftItem == CraftItem::RegenerationPotion) {
+                            statusEffects.add(EffectType::Regeneration, 45.0f);
                         } else {
                             (void)survival.heal(8.0f);   // Healing is instant, not a timed effect
                         }
@@ -5568,7 +5585,8 @@
             glUniform1f(glGetUniformLocation(program, "daylight"),
                         lighting.brightness);
             glUniform1f(glGetUniformLocation(program, "nightVision"),
-                        nightVision ? 1.0f : 0.0f);   // NIGHT_VISION
+                        std::max(nightVision ? 1.0f : 0.0f,
+                                 statusEffects.nightVisionScale()));   // NIGHT_VISION
             glUniform1f(glGetUniformLocation(program, "windTime"),
                         static_cast<float>(glfwGetTime()));   // WIND_SWAY
             glUniform3f(glGetUniformLocation(program, "fogColor"),
@@ -5702,7 +5720,9 @@
                 handFrame.aspect = aspectRatio;
                 handFrame.fieldOfView = BaseFieldOfView;
                 handFrame.light = lighting.brightness * (0.30f + 0.70f * handExposure);
-                if (nightVision) handFrame.light = std::max(handFrame.light, 0.85f);   // NIGHT_VISION
+                if (nightVision || statusEffects.active(EffectType::NightVision)) {
+                    handFrame.light = std::max(handFrame.light, 0.85f);
+                }   // NIGHT_VISION
                 const bool handBusy = inventoryOpen || craftingOpen || chestOpen
                     || furnaceOpen || brewingStandOpen || worldMouseBlockedUntilRelease;
                 handFrame.swingHeld = leftMouseDown && !handBusy;
@@ -5879,7 +5899,8 @@
                     static_cast<unsigned long long>(waterFlow.pending())));
                 debugLeft.push_back(DebugOverlay::format(
                     "Camera: %s   Night vision: %s", thirdPerson ? "third person" : "first person",
-                    nightVision ? "on" : "off"));
+                    (nightVision || statusEffects.active(EffectType::NightVision))
+                        ? "on" : "off"));
                 debugLeft.push_back(DebugOverlay::format(
                     "Seed: %llu", static_cast<unsigned long long>(world.seed())));
                 const auto glText = [](GLenum name) {
''',
    'src/InventoryUI.cpp': r'''--- a/src/InventoryUI.cpp
+++ b/src/InventoryUI.cpp
@@ -1033,6 +1033,8 @@
            || item == CraftItem::HealingPotion
            || item == CraftItem::MagmaCream
            || item == CraftItem::GoldenCarrot   // GOLDEN_CARROT
+           || item == CraftItem::NightVisionPotion   // POTIONS_2
+           || item == CraftItem::RegenerationPotion
            || item == CraftItem::FireResistancePotion) {
         // Sugar and sugar cane use their item sprites from the same atlas.
 
@@ -1090,6 +1092,8 @@
         : item == CraftItem::MagmaCream ? UiTextureTile::MagmaCream
         : item == CraftItem::FireResistancePotion ? UiTextureTile::FireResistancePotion
         : item == CraftItem::GoldenCarrot ? UiTextureTile::GoldenCarrot   // GOLDEN_CARROT
+        : item == CraftItem::NightVisionPotion ? UiTextureTile::NightVisionPotion   // POTIONS_2
+        : item == CraftItem::RegenerationPotion ? UiTextureTile::RegenerationPotion
         : UiTextureTile::Stick;
         const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(static_cast<int>(tile));
         addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, 1.0f, true,
@@ -1992,6 +1996,8 @@
     switch (type) {
         case EffectType::Speed: return assets.speedEffectIcon;
         case EffectType::FireResistance: return assets.fireResistanceEffectIcon;
+        case EffectType::NightVision: return assets.nightVisionEffectIcon;
+        case EffectType::Regeneration: return assets.regenerationEffectIcon;
         default: return 0;
     }
 }
@@ -2650,12 +2656,7 @@
         const Rect slot = brewingStandSlotRect(layout, index);
         const ItemStack& item = state.slots[static_cast<std::size_t>(index)];
         if (index < 3 && item.isCraftItem()
-            && (item.craftItem == CraftItem::EmptyGlassBottle
-                || item.craftItem == CraftItem::WaterBottle
-                || item.craftItem == CraftItem::AwkwardPotion
-                || item.craftItem == CraftItem::SpeedPotion
-                || item.craftItem == CraftItem::HealingPotion
-                || item.craftItem == CraftItem::FireResistancePotion)) {
+            && isBrewingBottle(item.craftItem)) {
             // Keep the 16px bottle sprite inside the 18px well; this preserves
             // its glass silhouette instead of enlarging the colored liquid.
             addCraftItemIcon(slot.x + s, slot.y + s, 16.0f * s, item.craftItem,
''',
    'src/Inventory.hpp': r'''--- a/src/Inventory.hpp
+++ b/src/Inventory.hpp
@@ -282,7 +282,9 @@
     GoldenCarrot = 153,   // GOLDEN_CARROT
     Pufferfish = 154,
     Saddle = 155,
-    Count = 156
+    NightVisionPotion = 156,   // POTIONS_2
+    RegenerationPotion = 157,   // POTIONS_2
+    Count = 158
 };
 
 inline bool isValidCraftItem(CraftItem item) {
@@ -290,6 +292,19 @@
         && item < CraftItem::Count;
 }
 
+// POTIONS: filled bottles that can be drunk...
+inline bool isDrinkablePotion(CraftItem item) {
+    return item == CraftItem::SpeedPotion || item == CraftItem::HealingPotion
+        || item == CraftItem::FireResistancePotion
+        || item == CraftItem::NightVisionPotion
+        || item == CraftItem::RegenerationPotion;
+}
+// ...and everything that fits in a brewing stand's three bottle slots.
+inline bool isBrewingBottle(CraftItem item) {
+    return item == CraftItem::EmptyGlassBottle || item == CraftItem::WaterBottle
+        || item == CraftItem::AwkwardPotion || isDrinkablePotion(item);
+}
+
 // DYES
 inline bool isDyeItem(CraftItem item) {
     return item >= CraftItem::WhiteDye && item <= CraftItem::BlackDye;
''',
    'src/Inventory.cpp': r'''--- a/src/Inventory.cpp
+++ b/src/Inventory.cpp
@@ -1188,6 +1188,8 @@
     case CraftItem::NautilusShell: return "Nautilus shell";
     case CraftItem::Pufferfish: return "Pufferfish";
     case CraftItem::Saddle: return "Saddle";
+    case CraftItem::NightVisionPotion: return "Potion of Night Vision";   // POTIONS_2
+    case CraftItem::RegenerationPotion: return "Potion of Regeneration";   // POTIONS_2
     case CraftItem::GoldenCarrot: return "Golden Carrot";   // GOLDEN_CARROT
     case CraftItem::None: return "";
     case CraftItem::Count: break;
''',
    'src/TextureAtlas.hpp': r'''--- a/src/TextureAtlas.hpp
+++ b/src/TextureAtlas.hpp
@@ -157,6 +157,8 @@
     GoldenCarrot,   // GOLDEN_CARROT: tile 173, the last free cell of the atlas
     Pufferfish,
     Saddle,
+    NightVisionPotion,   // POTIONS_2: tile 176
+    RegenerationPotion,   // POTIONS_2: tile 177 (UiRows is 30 = 180 tiles)
 };
 
 struct LoadedImage {
''',
    'src/TextureAtlas.cpp': r'''--- a/src/TextureAtlas.cpp
+++ b/src/TextureAtlas.cpp
@@ -80,6 +80,11 @@
                   && static_cast<int>(UiTextureTile::GoldenCarrot)
                       < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
               "Golden carrot tile must fit the UI atlas (raise UiRows before adding more tiles)");
+static_assert(static_cast<int>(UiTextureTile::NightVisionPotion) == 176
+                  && static_cast<int>(UiTextureTile::RegenerationPotion) == 177
+                  && static_cast<int>(UiTextureTile::RegenerationPotion)
+                      < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
+              "Potion tiles must fit the UI atlas (raise UiRows before adding more tiles)");
 static_assert(static_cast<int>(UiTextureTile::MelonSlice) == 165
                   && static_cast<int>(UiTextureTile::GoldNugget) == 166
                   && static_cast<int>(UiTextureTile::GlisteringMelonSlice) == 167,
@@ -673,6 +678,24 @@
             std::cerr << "Could not add golden carrot item texture '" << iconPath << "'\n";
         }
     }
+    // POTIONS_2: night vision and regeneration potion icons. A missing file falls
+    // back to the speed potion icon so the potion is never invisible.
+    constexpr const char* extraPotionIcons[] = {
+        "night_vision_potion.png", "regeneration_potion.png"};
+    for (std::size_t index = 0; index < std::size(extraPotionIcons); ++index) {
+        LoadedImage icon;
+        const std::filesystem::path iconPath = directory / "items" / extraPotionIcons[index];
+        if (!loadPngRgba(iconPath.string(), icon)) {
+            std::cerr << "Using the speed potion icon instead of '" << iconPath << "'\n";
+            (void)loadPngRgba((directory / "items" / "speed_potion.png").string(), icon);
+        }
+        if (!copyAtlasTile(atlas, icon,
+                static_cast<int>(UiTextureTile::NightVisionPotion) + static_cast<int>(index),
+                TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
+                TextureAtlasLayout::UiColumns)) {
+            std::cerr << "Could not add potion item texture '" << iconPath << "'\n";
+        }
+    }
     return true;
 }
 
''',
    'src/DroppedItems.cpp': r'''--- a/src/DroppedItems.cpp
+++ b/src/DroppedItems.cpp
@@ -43,6 +43,8 @@
     case CraftItem::SweetBerries: return static_cast<int>(UiTextureTile::SweetBerries);
     case CraftItem::SlimeBall: return static_cast<int>(UiTextureTile::SlimeBall);   // SLIME_LOOT
     case CraftItem::GoldenCarrot: return static_cast<int>(UiTextureTile::GoldenCarrot);   // GOLDEN_CARROT
+    case CraftItem::NightVisionPotion: return static_cast<int>(UiTextureTile::NightVisionPotion);   // POTIONS_2
+    case CraftItem::RegenerationPotion: return static_cast<int>(UiTextureTile::RegenerationPotion);   // POTIONS_2
     case CraftItem::RawCod: return static_cast<int>(UiTextureTile::RawCod);   // FISH_ITEMS
     case CraftItem::RawSalmon: return static_cast<int>(UiTextureTile::RawSalmon);   // FISH_ITEMS
     case CraftItem::TropicalFish: return static_cast<int>(UiTextureTile::TropicalFish);   // FISH_ITEMS
''',
    'src/HandRenderer.hpp': r'''--- a/src/HandRenderer.hpp
+++ b/src/HandRenderer.hpp
@@ -356,6 +356,8 @@
             case CraftItem::SweetBerries: return static_cast<int>(UiTextureTile::SweetBerries);
             case CraftItem::SlimeBall: return static_cast<int>(UiTextureTile::SlimeBall);   // SLIME_LOOT
             case CraftItem::GoldenCarrot: return static_cast<int>(UiTextureTile::GoldenCarrot);   // GOLDEN_CARROT
+            case CraftItem::NightVisionPotion: return static_cast<int>(UiTextureTile::NightVisionPotion);   // POTIONS_2
+            case CraftItem::RegenerationPotion: return static_cast<int>(UiTextureTile::RegenerationPotion);   // POTIONS_2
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


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=".", help="project root (default: current folder)")
    parser.add_argument("--dry-run", action="store_true", help="change nothing, only report")
    parser.add_argument("--partial", action="store_true",
                        help="apply the hunks that fit even if others fail (writes .rej files)")
    args = parser.parse_args()
    root = os.path.abspath(args.root)

    if shutil.which("patch") is None:
        sys.exit("The 'patch' program is missing. Install it with: sudo apt install patch")
    if not os.path.isfile(os.path.join(root, "src", "main.cpp")):
        sys.exit("src/main.cpp not found: run this from the project root or pass --root.")

    problems = changed = 0
    with tempfile.TemporaryDirectory() as work_dir:
        for path, patch_text in PATCHES.items():
            full_path = os.path.join(root, path)
            if not os.path.isfile(full_path):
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
