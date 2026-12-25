#!/usr/bin/env python3
"""Water Breathing and Jump Boost (Potion of Leaping) potions + effects.

Run it from the project root (the folder that contains src/):

    python3 apply_water_jump_patch.py --dry-run
    python3 apply_water_jump_patch.py

Touches 11 files in src/, hunk by hunk, and skips what is already there.
Backups: <name>.before_water_jump
Also copy the four potion icons to assets/textures/items/ and make sure
assets/textures/gui/ has water_breathing.png and jump_boost.png (the effect icons).
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BACKUP_SUFFIX = ".before_water_jump"

PATCHES = {
    'src/main.cpp': r'''--- a/src/main.cpp
+++ b/src/main.cpp
@@ -648,6 +648,7 @@
         if (inventory.add(CraftItem::GoldNugget, 3) != 0) starterItemsReady = false;
         if (inventory.add(CraftItem::MelonSlice, 4) != 0) starterItemsReady = false;
         if (inventory.add(CraftItem::Carrot, 8) != 0) starterItemsReady = false;   // STARTER_CARROTS
+        if (inventory.add(CraftItem::RabbitFoot, 4) != 0) starterItemsReady = false;   // STARTER_RABBIT_FOOT
         for (const ToolType tool : {ToolType::IronPickaxe, ToolType::IronAxe,
                                     ToolType::IronShovel, ToolType::IronHoe,
                                     ToolType::IronSword}) {
@@ -708,7 +709,8 @@
         for (const CraftItem item : {CraftItem::WoodenPlanks, CraftItem::Stick,
                                       CraftItem::Coal, CraftItem::RawIron,
                                       CraftItem::RawCopper, CraftItem::RawGold,
-                                      CraftItem::Carrot, CraftItem::GoldNugget}) {   // STARTER_CARROTS
+                                      CraftItem::Carrot, CraftItem::GoldNugget,
+                                      CraftItem::RabbitFoot, CraftItem::Pufferfish}) {   // STARTER_CARROTS
             const int missing = Inventory::MaximumStackSize - inventory.count(item);
             if (missing > 0) inventory.add(item, missing);
         }
@@ -980,7 +982,9 @@
                 || item.craftItem == CraftItem::GlisteringMelonSlice
                 || item.craftItem == CraftItem::MagmaCream
                 || item.craftItem == CraftItem::GoldenCarrot   // night vision
-                || item.craftItem == CraftItem::GoldNugget);   // regeneration (TEMPORARY: stands in for Ghast Tear)
+                || item.craftItem == CraftItem::GoldNugget   // regeneration (TEMPORARY: stands in for Ghast Tear)
+                || item.craftItem == CraftItem::Pufferfish   // water breathing
+                || item.craftItem == CraftItem::RabbitFoot);   // jump boost (leaping)
     };
     // Brewing stands use five position-keyed container slots: three bottles, plank fuel,
     // and a Nether Wart ingredient. The existing save path keeps them persistent.
@@ -1095,6 +1099,14 @@
             inputPotion = CraftItem::AwkwardPotion;
             outputPotion = CraftItem::RegenerationPotion;
             break;
+        case CraftItem::Pufferfish:
+            inputPotion = CraftItem::AwkwardPotion;
+            outputPotion = CraftItem::WaterBreathingPotion;
+            break;
+        case CraftItem::RabbitFoot:
+            inputPotion = CraftItem::AwkwardPotion;
+            outputPotion = CraftItem::JumpBoostPotion;
+            break;
         default:
             break;
         }
@@ -1650,7 +1662,17 @@
                 survival.addExhaustion(distance * (horizontalSpeed > 5.5f ? 0.1f : 0.01f));
             }
             if (player.jumpedThisFrame()) survival.addExhaustion(0.2f);
+            // JUMP_BOOST: on the frame of the jump, add the extra launch speed.
+            if (player.jumpedThisFrame() && statusEffects.active(EffectType::JumpBoost)
+                && velocity.y > 0.0f) {
+                player.addImpulse(Vec3{0.0f, velocity.y * statusEffects.jumpBoostExtra(), 0.0f});
+            }
             float landingDistance = player.takeLandingDistance();
+            // JUMP_BOOST: every level absorbs one block of the fall, like vanilla.
+            if (landingDistance > 0.0f && statusEffects.active(EffectType::JumpBoost)) {
+                landingDistance = std::max(0.0f, landingDistance - static_cast<float>(
+                    statusEffects.amplifier(EffectType::JumpBoost) + 1));
+            }
             float landingDamageScale = 1.0f;
             if (landingDistance > 0.0f) {   // DRIPSTONE_INTERACTION: the tip of a stalagmite
                 const int feetX = static_cast<int>(std::floor(player.position().x));
@@ -3672,7 +3694,8 @@
             soundManager.playGlobalSound(MobSound::PlayerHurt, 0.55f);
         }
         // AIR_UPDATE: breath meter and drowning.
-        const AirTickResult airEvents = survival.updateAir(deltaTime, player.headUnderwater());
+        const AirTickResult airEvents = survival.updateAir(
+            deltaTime, player.headUnderwater() && !statusEffects.canBreatheUnderwater());
         if (airEvents.drowned) soundManager.playGlobalSound(MobSound::PlayerHurt, 0.55f);
         if (airEvents.bubbleLost) soundManager.playGlobalSound(MobSound::BubbleBurst, 0.5f);
         if (meleeCooldown > 0.0f) {
@@ -4890,6 +4913,10 @@
                             statusEffects.add(EffectType::NightVision, 180.0f);
                         } else if (heldPotion.craftItem == CraftItem::RegenerationPotion) {
                             statusEffects.add(EffectType::Regeneration, 45.0f);
+                        } else if (heldPotion.craftItem == CraftItem::WaterBreathingPotion) {
+                            statusEffects.add(EffectType::WaterBreathing, 180.0f);
+                        } else if (heldPotion.craftItem == CraftItem::JumpBoostPotion) {
+                            statusEffects.add(EffectType::JumpBoost, 180.0f);
                         } else {
                             (void)survival.heal(8.0f);   // Healing is instant, not a timed effect
                         }
''',
    'src/InventoryUI.cpp': r'''--- a/src/InventoryUI.cpp
+++ b/src/InventoryUI.cpp
@@ -1035,6 +1035,8 @@
            || item == CraftItem::GoldenCarrot   // GOLDEN_CARROT
            || item == CraftItem::NightVisionPotion   // POTIONS_2
            || item == CraftItem::RegenerationPotion
+           || item == CraftItem::WaterBreathingPotion   // POTIONS_3
+           || item == CraftItem::JumpBoostPotion
            || item == CraftItem::FireResistancePotion) {
         // Sugar and sugar cane use their item sprites from the same atlas.
 
@@ -1094,6 +1096,8 @@
         : item == CraftItem::GoldenCarrot ? UiTextureTile::GoldenCarrot   // GOLDEN_CARROT
         : item == CraftItem::NightVisionPotion ? UiTextureTile::NightVisionPotion   // POTIONS_2
         : item == CraftItem::RegenerationPotion ? UiTextureTile::RegenerationPotion
+        : item == CraftItem::WaterBreathingPotion ? UiTextureTile::WaterBreathingPotion   // POTIONS_3
+        : item == CraftItem::JumpBoostPotion ? UiTextureTile::JumpBoostPotion
         : UiTextureTile::Stick;
         const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(static_cast<int>(tile));
         addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, 1.0f, true,
@@ -1998,6 +2002,8 @@
         case EffectType::FireResistance: return assets.fireResistanceEffectIcon;
         case EffectType::NightVision: return assets.nightVisionEffectIcon;
         case EffectType::Regeneration: return assets.regenerationEffectIcon;
+        case EffectType::WaterBreathing: return assets.waterBreathingEffectIcon;
+        case EffectType::JumpBoost: return assets.jumpBoostEffectIcon;
         default: return 0;
     }
 }
''',
    'src/StatusEffects.hpp': r'''--- a/src/StatusEffects.hpp
+++ b/src/StatusEffects.hpp
@@ -15,6 +15,8 @@
     FireResistance,
     NightVision,
     Regeneration,
+    WaterBreathing,
+    JumpBoost,
     Count
 };
 
@@ -29,6 +31,8 @@
         case EffectType::FireResistance: return {"Fire Resistance", true};
         case EffectType::NightVision: return {"Night Vision", true};
         case EffectType::Regeneration: return {"Regeneration", true};
+        case EffectType::WaterBreathing: return {"Water Breathing", true};
+        case EffectType::JumpBoost: return {"Jump Boost", true};
         default: return {"", true};
     }
 }
@@ -75,6 +79,14 @@
     }
     // Fire Resistance: no burn damage.
     bool fireImmune() const { return active(EffectType::FireResistance); }
+    // Water Breathing: no air is used up under water.
+    bool canBreatheUnderwater() const { return active(EffectType::WaterBreathing); }
+    // Jump Boost: extra launch speed as a fraction of a normal jump. Vanilla adds
+    // 0.1 blocks/tick to the 0.42 launch speed for every level.
+    float jumpBoostExtra() const {
+        return active(EffectType::JumpBoost)
+            ? 0.1f / 0.42f * static_cast<float>(amplifier(EffectType::JumpBoost) + 1) : 0.0f;
+    }
     // Night Vision: 0..1 brightness boost for the shader. During the last 10
     // seconds it flickers, like vanilla.
     float nightVisionScale() const {
''',
    'src/UiAssets.hpp': r'''--- a/src/UiAssets.hpp
+++ b/src/UiAssets.hpp
@@ -73,6 +73,8 @@
     GLuint fireResistanceEffectIcon{0};  // gui/fire_resistance.png
     GLuint nightVisionEffectIcon{0};     // gui/night_vision.png
     GLuint regenerationEffectIcon{0};    // gui/regeneration.png
+    GLuint waterBreathingEffectIcon{0};  // gui/water_breathing.png
+    GLuint jumpBoostEffectIcon{0};       // gui/jump_boost.png (or gui/jump.png)
 
     bool hasFont() const { return font != 0; }
 };
''',
    'src/UiAssets.cpp': r'''--- a/src/UiAssets.cpp
+++ b/src/UiAssets.cpp
@@ -274,6 +274,10 @@
         directory + "/gui/night_vision.png"});
     assets.regenerationEffectIcon = loadFirstTexture("regeneration.png", {
         directory + "/gui/regeneration.png"});
+    assets.waterBreathingEffectIcon = loadFirstTexture("water_breathing.png", {
+        directory + "/gui/water_breathing.png"});
+    assets.jumpBoostEffectIcon = loadFirstTexture("jump_boost.png", {
+        directory + "/gui/jump_boost.png", directory + "/gui/jump.png"});
     LoadedImage chest;
     if (loadPngRgba(directory + "/entity/chest/normal.png", chest)
         && chest.width == 64 && chest.height == 64) {
@@ -345,7 +349,9 @@
                                assets.speedEffectIcon, assets.healingEffectIcon,
                                assets.fireResistanceEffectIcon,
                                assets.nightVisionEffectIcon,
-                               assets.regenerationEffectIcon};
+                               assets.regenerationEffectIcon,
+                               assets.waterBreathingEffectIcon,
+                               assets.jumpBoostEffectIcon};
     for (GLuint texture : textures) {
         if (texture != 0) glDeleteTextures(1, &texture);
     }
''',
    'src/Inventory.hpp': r'''--- a/src/Inventory.hpp
+++ b/src/Inventory.hpp
@@ -284,7 +284,9 @@
     Saddle = 155,
     NightVisionPotion = 156,   // POTIONS_2
     RegenerationPotion = 157,   // POTIONS_2
-    Count = 158
+    WaterBreathingPotion = 158,   // POTIONS_3
+    JumpBoostPotion = 159,   // POTIONS_3
+    Count = 160
 };
 
 inline bool isValidCraftItem(CraftItem item) {
@@ -297,7 +299,9 @@
     return item == CraftItem::SpeedPotion || item == CraftItem::HealingPotion
         || item == CraftItem::FireResistancePotion
         || item == CraftItem::NightVisionPotion
-        || item == CraftItem::RegenerationPotion;
+        || item == CraftItem::RegenerationPotion
+        || item == CraftItem::WaterBreathingPotion
+        || item == CraftItem::JumpBoostPotion;
 }
 // ...and everything that fits in a brewing stand's three bottle slots.
 inline bool isBrewingBottle(CraftItem item) {
''',
    'src/Inventory.cpp': r'''--- a/src/Inventory.cpp
+++ b/src/Inventory.cpp
@@ -1190,6 +1190,8 @@
     case CraftItem::Saddle: return "Saddle";
     case CraftItem::NightVisionPotion: return "Potion of Night Vision";   // POTIONS_2
     case CraftItem::RegenerationPotion: return "Potion of Regeneration";   // POTIONS_2
+    case CraftItem::WaterBreathingPotion: return "Potion of Water Breathing";   // POTIONS_3
+    case CraftItem::JumpBoostPotion: return "Potion of Leaping";   // POTIONS_3 (the Jump Boost potion)
     case CraftItem::GoldenCarrot: return "Golden Carrot";   // GOLDEN_CARROT
     case CraftItem::None: return "";
     case CraftItem::Count: break;
''',
    'src/TextureAtlas.hpp': r'''--- a/src/TextureAtlas.hpp
+++ b/src/TextureAtlas.hpp
@@ -159,6 +159,8 @@
     Saddle,
     NightVisionPotion,   // POTIONS_2: tile 176
     RegenerationPotion,   // POTIONS_2: tile 177 (UiRows is 30 = 180 tiles)
+    WaterBreathingPotion,   // POTIONS_3: tile 178
+    JumpBoostPotion,   // POTIONS_3: tile 179, the last cell of the 30-row atlas
 };
 
 struct LoadedImage {
''',
    'src/TextureAtlas.cpp': r'''--- a/src/TextureAtlas.cpp
+++ b/src/TextureAtlas.cpp
@@ -85,6 +85,11 @@
                   && static_cast<int>(UiTextureTile::RegenerationPotion)
                       < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
               "Potion tiles must fit the UI atlas (raise UiRows before adding more tiles)");
+static_assert(static_cast<int>(UiTextureTile::WaterBreathingPotion) == 178
+                  && static_cast<int>(UiTextureTile::JumpBoostPotion) == 179
+                  && static_cast<int>(UiTextureTile::JumpBoostPotion)
+                      < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
+              "Water breathing / leaping tiles must fit the UI atlas (raise UiRows first)");
 static_assert(static_cast<int>(UiTextureTile::MelonSlice) == 165
                   && static_cast<int>(UiTextureTile::GoldNugget) == 166
                   && static_cast<int>(UiTextureTile::GlisteringMelonSlice) == 167,
@@ -693,7 +698,8 @@
     // POTIONS_2: night vision and regeneration potion icons. A missing file falls
     // back to the speed potion icon so the potion is never invisible.
     constexpr const char* extraPotionIcons[] = {
-        "night_vision_potion.png", "regeneration_potion.png"};
+        "night_vision_potion.png", "regeneration_potion.png",
+        "water_breathing_potion.png", "jump_boost_potion.png"};
     for (std::size_t index = 0; index < std::size(extraPotionIcons); ++index) {
         LoadedImage icon;
         const std::filesystem::path iconPath = directory / "items" / extraPotionIcons[index];
''',
    'src/DroppedItems.cpp': r'''--- a/src/DroppedItems.cpp
+++ b/src/DroppedItems.cpp
@@ -45,6 +45,8 @@
     case CraftItem::GoldenCarrot: return static_cast<int>(UiTextureTile::GoldenCarrot);   // GOLDEN_CARROT
     case CraftItem::NightVisionPotion: return static_cast<int>(UiTextureTile::NightVisionPotion);   // POTIONS_2
     case CraftItem::RegenerationPotion: return static_cast<int>(UiTextureTile::RegenerationPotion);   // POTIONS_2
+    case CraftItem::WaterBreathingPotion: return static_cast<int>(UiTextureTile::WaterBreathingPotion);   // POTIONS_3
+    case CraftItem::JumpBoostPotion: return static_cast<int>(UiTextureTile::JumpBoostPotion);   // POTIONS_3
     case CraftItem::RawCod: return static_cast<int>(UiTextureTile::RawCod);   // FISH_ITEMS
     case CraftItem::RawSalmon: return static_cast<int>(UiTextureTile::RawSalmon);   // FISH_ITEMS
     case CraftItem::TropicalFish: return static_cast<int>(UiTextureTile::TropicalFish);   // FISH_ITEMS
@@ -1144,6 +1146,8 @@
             {CraftItem::GoldenCarrot, {"golden_carrot"}},
             {CraftItem::NightVisionPotion, {"night_vision_potion", "speed_potion"}},
             {CraftItem::RegenerationPotion, {"regeneration_potion", "speed_potion"}},
+            {CraftItem::WaterBreathingPotion, {"water_breathing_potion", "speed_potion"}},
+            {CraftItem::JumpBoostPotion, {"jump_boost_potion", "speed_potion"}},
         };
         for (const IconModel& entry : overrides) {
             VoxelModel& model = craftVoxels[static_cast<std::size_t>(entry.item)];
''',
    'src/HandRenderer.hpp': r'''--- a/src/HandRenderer.hpp
+++ b/src/HandRenderer.hpp
@@ -358,6 +358,8 @@
             case CraftItem::GoldenCarrot: return static_cast<int>(UiTextureTile::GoldenCarrot);   // GOLDEN_CARROT
             case CraftItem::NightVisionPotion: return static_cast<int>(UiTextureTile::NightVisionPotion);   // POTIONS_2
             case CraftItem::RegenerationPotion: return static_cast<int>(UiTextureTile::RegenerationPotion);   // POTIONS_2
+            case CraftItem::WaterBreathingPotion: return static_cast<int>(UiTextureTile::WaterBreathingPotion);   // POTIONS_3
+            case CraftItem::JumpBoostPotion: return static_cast<int>(UiTextureTile::JumpBoostPotion);   // POTIONS_3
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
