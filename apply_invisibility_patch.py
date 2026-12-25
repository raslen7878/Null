#!/usr/bin/env python3
"""Invisibility (Potion of Invisibility, 3:00).

  * Brew: Night Vision potion + Fermented Spider Eye (the chain: Awkward -> Golden Carrot
    -> Night Vision -> Fermented Spider Eye -> Invisibility).
  * Mobs notice you from less far away: Mob::PlayerDetectionScale multiplies the range of
    NearestAttackablePlayerGoal (one line in TargetGoals.hpp). Vanilla formula: 70% x the
    share of armor slots you wear (at least 10%): no armor = 7% (a zombie sees you from
    about 2 blocks). A mob that already chases you keeps chasing you, like vanilla, and
    mobs you hit still retaliate.
  * Third person: your body is not drawn while invisible.
  * New item CraftItem::InvisibilityPotion (175), icon tile 221 (the last tile of the
    37-row atlas: raise UiRows to 38 before adding more icons), effect icon
    gui/invisibility.png, and the POTION_FX colour table has 12 effects.
  * generate_atlas.py also makes invisibility_potion.png.

Run it from the project root:

    python3 apply_invisibility_patch.py --dry-run
    python3 apply_invisibility_patch.py
    python3 assets/textures/generate_atlas.py     (then cbuild)

Backups: <name>.before_invisibility
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BACKUP_SUFFIX = ".before_invisibility"

PATCHES = {
    'src/main.cpp': r'''--- a/src/main.cpp
+++ b/src/main.cpp
@@ -1239,7 +1239,8 @@
                 case CraftItem::FireResistancePotion: return CraftItem::SlownessPotion;
                 case CraftItem::HealingPotion:
                 case CraftItem::WaterBreathingPotion: return CraftItem::HarmingPotion;
-                default: return CraftItem::None;   // Night Vision -> Invisibility comes later
+                case CraftItem::NightVisionPotion: return CraftItem::InvisibilityPotion;   // INVISIBILITY
+                default: return CraftItem::None;
                 }
             }
             return bottleItem == inputPotion ? outputPotion : CraftItem::None;
@@ -1634,9 +1635,9 @@
         // POTION_FX: swirls around the player while a potion effect is active (the colour is the
         // average of the active effects, like vanilla).
         {
-            static_assert(StatusEffects::TypeCount == 11,
+            static_assert(StatusEffects::TypeCount == 12,
                           "POTION_FX: add a colour for the new effect to EffectColors");
-            static constexpr float EffectColors[11][3] = {
+            static constexpr float EffectColors[12][3] = {
                 {0.20f, 0.92f, 1.00f},   // Speed
                 {0.89f, 0.60f, 0.23f},   // Fire Resistance
                 {0.12f, 0.12f, 0.63f},   // Night Vision
@@ -1648,6 +1649,7 @@
                 {0.33f, 0.11f, 0.29f},   // Nausea
                 {0.35f, 0.42f, 0.51f},   // Slowness
                 {0.28f, 0.30f, 0.28f},   // Weakness
+                {0.50f, 0.51f, 0.57f},   // Invisibility
             };
             float swirlRed = 0.0f;
             float swirlGreen = 0.0f;
@@ -2122,6 +2124,14 @@
                 }
             }
         }
+        {
+            // INVISIBILITY: mobs notice you from less far away (armor makes you visible again).
+            int armorPieces = 0;
+            for (const ItemStack& worn : inventory.equippedArmorView()) {
+                if (worn.isArmor()) ++armorPieces;
+            }
+            Mob::PlayerDetectionScale = statusEffects.mobDetectionScale(armorPieces);
+        }
         entityManager.update(world, player.position(), deltaTime);
         // MOB-DESPAWN-BEGIN (apply_mob_despawn.py): mobs far from the player disappear, so the
         // natural-spawn caps do not fill up with mobs that were left behind.
@@ -5697,6 +5707,8 @@
                             statusEffects.add(EffectType::JumpBoost, 180.0f);
                         } else if (heldPotion.craftItem == CraftItem::SlownessPotion) {
                             statusEffects.add(EffectType::Slowness, 90.0f);   // FERMENTED_SPIDER_EYE
+                        } else if (heldPotion.craftItem == CraftItem::InvisibilityPotion) {
+                            statusEffects.add(EffectType::Invisibility, 180.0f);   // INVISIBILITY
                         } else if (heldPotion.craftItem == CraftItem::WeaknessPotion) {
                             statusEffects.add(EffectType::Weakness, 90.0f);
                         } else if (heldPotion.craftItem == CraftItem::HarmingPotion) {
@@ -6566,7 +6578,9 @@
                     || (player.inWater() && !player.isGrounded());
                 playerAvatar.update(deltaTime, camera.yaw, camera.pitch, avatarSpeed,
                                     avatarSwims, player.isSeated());
-                if (thirdPerson) playerAvatar.draw(program, player.position());
+                if (thirdPerson && !statusEffects.active(EffectType::Invisibility)) {   // INVISIBILITY
+                    playerAvatar.draw(program, player.position());
+                }
             }
             {
                 // WATER_GEN: translucent water, after everything opaque.
''',
    'src/entities/core/Mob.hpp': r'''--- a/src/entities/core/Mob.hpp
+++ b/src/entities/core/Mob.hpp
@@ -30,6 +30,9 @@
     static constexpr float MaxHeadPitch = 40.0f;
     // main can flip this to false while the player is in creative mode (no targeting).
     static inline bool PlayerTargetable = true;
+    // INVISIBILITY: 1 = normal. Multiplies the distance at which a mob notices the player
+    // when it picks a new target (a mob already chasing you keeps going). main sets it.
+    static inline float PlayerDetectionScale = 1.0f;
 
     Mob(Vec3 feetPosition, float entityWidth, float entityHeight, float maxHealth);
     ~Mob() override;
''',
    'src/entities/ai/goal/target/TargetGoals.hpp': r'''--- a/src/entities/ai/goal/target/TargetGoals.hpp
+++ b/src/entities/ai/goal/target/TargetGoals.hpp
@@ -55,7 +55,7 @@
     bool canUse() override {
         if (interval > 0 && AiMath::randomInt(interval) != 0) return false;
         if (!Mob::PlayerTargetable) return false;
-        const float within = mob.followRange;
+        const float within = mob.followRange * Mob::PlayerDetectionScale;   // INVISIBILITY
         if (AiMath::distanceSqr(mob.position, mob.targetFeet()) > within * within) return false;
         return mob.hasLineOfSightToPlayer();
     }
''',
    'src/StatusEffects.hpp': r'''--- a/src/StatusEffects.hpp
+++ b/src/StatusEffects.hpp
@@ -22,6 +22,7 @@
     Nausea,
     Slowness,
     Weakness,
+    Invisibility,
     Count
 };
 
@@ -43,6 +44,7 @@
         case EffectType::Nausea: return {"Nausea", false};
         case EffectType::Slowness: return {"Slowness", false};
         case EffectType::Weakness: return {"Weakness", false};
+        case EffectType::Invisibility: return {"Invisibility", true};
         default: return {"", true};
     }
 }
@@ -100,6 +102,13 @@
         return active(EffectType::Weakness)
             ? 4.0f * static_cast<float>(amplifier(EffectType::Weakness) + 1) : 0.0f;
     }
+    // Invisibility: mobs only notice you from 70% of their range times the share of armor
+    // slots you wear (at least 10%), like vanilla: no armor = 7% (2 blocks for a zombie).
+    float mobDetectionScale(int armorPieces) const {
+        if (!active(EffectType::Invisibility)) return 1.0f;
+        const float cover = std::max(0.1f, static_cast<float>(armorPieces) / 4.0f);
+        return 0.7f * std::min(1.0f, cover);
+    }
     // Fire Resistance: no burn damage.
     bool fireImmune() const { return active(EffectType::FireResistance); }
     // Water Breathing: no air is used up under water.
''',
    'src/UiAssets.hpp': r'''--- a/src/UiAssets.hpp
+++ b/src/UiAssets.hpp
@@ -87,6 +87,7 @@
     GLuint nauseaEffectIcon{0};          // gui/nausea.png
     GLuint slownessEffectIcon{0};        // gui/slowness.png
     GLuint weaknessEffectIcon{0};        // gui/weakness.png
+    GLuint invisibilityEffectIcon{0};    // gui/invisibility.png
 
     bool hasFont() const { return font != 0; }
 };
''',
    'src/UiAssets.cpp': r'''--- a/src/UiAssets.cpp
+++ b/src/UiAssets.cpp
@@ -315,6 +315,8 @@
         directory + "/gui/slowness.png"});
     assets.weaknessEffectIcon = loadFirstTexture("weakness.png", {
         directory + "/gui/weakness.png"});
+    assets.invisibilityEffectIcon = loadFirstTexture("invisibility.png", {
+        directory + "/gui/invisibility.png"});
     LoadedImage chest;
     if (loadPngRgba(directory + "/entity/chest/normal.png", chest)
         && chest.width == 64 && chest.height == 64) {
@@ -396,7 +398,7 @@
                                assets.jumpBoostEffectIcon,
                                assets.hungerEffectIcon, assets.poisonEffectIcon,
                                assets.nauseaEffectIcon, assets.slownessEffectIcon,
-                               assets.weaknessEffectIcon};
+                               assets.weaknessEffectIcon, assets.invisibilityEffectIcon};
     for (GLuint texture : textures) {
         if (texture != 0) glDeleteTextures(1, &texture);
     }
''',
    'src/Inventory.hpp': r'''--- a/src/Inventory.hpp
+++ b/src/Inventory.hpp
@@ -301,7 +301,8 @@
     SlownessPotion = 172,   // FERMENTED_SPIDER_EYE
     HarmingPotion = 173,   // FERMENTED_SPIDER_EYE
     WeaknessPotion = 174,   // FERMENTED_SPIDER_EYE
-    Count = 175
+    InvisibilityPotion = 175,   // INVISIBILITY
+    Count = 176
 };
 
 inline bool isValidCraftItem(CraftItem item) {
@@ -324,7 +325,8 @@
         || item == CraftItem::JumpBoostPotion
         || item == CraftItem::SlownessPotion
         || item == CraftItem::HarmingPotion
-        || item == CraftItem::WeaknessPotion;
+        || item == CraftItem::WeaknessPotion
+        || item == CraftItem::InvisibilityPotion;
 }
 // ...and everything that fits in a brewing stand's three bottle slots.
 inline bool isBrewingBottle(CraftItem item) {
''',
    'src/Inventory.cpp': r'''--- a/src/Inventory.cpp
+++ b/src/Inventory.cpp
@@ -1135,6 +1135,7 @@
     case CraftItem::SlownessPotion: return "Potion of Slowness";   // FERMENTED_SPIDER_EYE
     case CraftItem::HarmingPotion: return "Potion of Harming";   // FERMENTED_SPIDER_EYE
     case CraftItem::WeaknessPotion: return "Potion of Weakness";   // FERMENTED_SPIDER_EYE
+    case CraftItem::InvisibilityPotion: return "Potion of Invisibility";   // INVISIBILITY
     case CraftItem::SlimeBall: return "Slime Ball";   // SLIME_LOOT
     case CraftItem::RawCod: return "Raw Cod";   // FISH_ITEMS
     case CraftItem::RawSalmon: return "Raw Salmon";   // FISH_ITEMS
''',
    'src/TextureAtlas.hpp': r'''--- a/src/TextureAtlas.hpp
+++ b/src/TextureAtlas.hpp
@@ -183,7 +183,8 @@
     FermentedSpiderEye,   // FERMENTED_SPIDER_EYE: tile 217
     SlownessPotion,   // FERMENTED_SPIDER_EYE: tile 218
     HarmingPotion,   // FERMENTED_SPIDER_EYE: tile 219
-    WeaknessPotion,   // FERMENTED_SPIDER_EYE: tile 220 (the atlas has tiles up to 221)
+    WeaknessPotion,   // FERMENTED_SPIDER_EYE: tile 220
+    InvisibilityPotion,   // INVISIBILITY: tile 221, the last tile of the 37-row atlas (222 tiles)
 };
 
 struct LoadedImage {
''',
    'src/TextureAtlas.cpp': r'''--- a/src/TextureAtlas.cpp
+++ b/src/TextureAtlas.cpp
@@ -131,6 +131,10 @@
                   && static_cast<int>(UiTextureTile::WeaknessPotion)
                       < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
               "Fermented spider eye tiles must fit the UI atlas (raise UiRows first)");
+static_assert(static_cast<int>(UiTextureTile::InvisibilityPotion) == 221
+                  && static_cast<int>(UiTextureTile::InvisibilityPotion)
+                      < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
+              "Invisibility potion tile must fit the UI atlas (raise UiRows first)");
 static_assert(static_cast<int>(UiTextureTile::MelonSlice) == 165
                   && static_cast<int>(UiTextureTile::GoldNugget) == 166
                   && static_cast<int>(UiTextureTile::GlisteringMelonSlice) == 167,
@@ -913,6 +917,7 @@
         {static_cast<int>(UiTextureTile::SlownessPotion), "slowness_potion.png", "speed_potion.png"},
         {static_cast<int>(UiTextureTile::HarmingPotion), "harming_potion.png", "healing_potion.png"},
         {static_cast<int>(UiTextureTile::WeaknessPotion), "weakness_potion.png", "speed_potion.png"},
+        {static_cast<int>(UiTextureTile::InvisibilityPotion), "invisibility_potion.png", "night_vision_potion.png"},
     };
     for (const FermentedPotionIcon& entry : fermentedPotions) {
         LoadedImage icon;
''',
    'src/DroppedItems.cpp': r'''--- a/src/DroppedItems.cpp
+++ b/src/DroppedItems.cpp
@@ -57,6 +57,7 @@
     case CraftItem::SlownessPotion: return static_cast<int>(UiTextureTile::SlownessPotion);   // FERMENTED_SPIDER_EYE
     case CraftItem::HarmingPotion: return static_cast<int>(UiTextureTile::HarmingPotion);   // FERMENTED_SPIDER_EYE
     case CraftItem::WeaknessPotion: return static_cast<int>(UiTextureTile::WeaknessPotion);   // FERMENTED_SPIDER_EYE
+    case CraftItem::InvisibilityPotion: return static_cast<int>(UiTextureTile::InvisibilityPotion);   // INVISIBILITY
     case CraftItem::HorseArmorLeather: return static_cast<int>(UiTextureTile::HorseArmorLeather);
     case CraftItem::HorseArmorCopper: return static_cast<int>(UiTextureTile::HorseArmorCopper);
     case CraftItem::HorseArmorIron: return static_cast<int>(UiTextureTile::HorseArmorIron);
@@ -1212,6 +1213,7 @@
             {CraftItem::SlownessPotion, {"slowness_potion", "speed_potion"}},
             {CraftItem::HarmingPotion, {"harming_potion", "healing_potion"}},
             {CraftItem::WeaknessPotion, {"weakness_potion", "speed_potion"}},
+            {CraftItem::InvisibilityPotion, {"invisibility_potion", "night_vision_potion", "speed_potion"}},
         };
         for (const IconModel& entry : overrides) {
             VoxelModel& model = craftVoxels[static_cast<std::size_t>(entry.item)];
''',
    'src/HandRenderer.hpp': r'''--- a/src/HandRenderer.hpp
+++ b/src/HandRenderer.hpp
@@ -371,6 +371,7 @@
             case CraftItem::SlownessPotion: return static_cast<int>(UiTextureTile::SlownessPotion);   // FERMENTED_SPIDER_EYE
             case CraftItem::HarmingPotion: return static_cast<int>(UiTextureTile::HarmingPotion);   // FERMENTED_SPIDER_EYE
             case CraftItem::WeaknessPotion: return static_cast<int>(UiTextureTile::WeaknessPotion);   // FERMENTED_SPIDER_EYE
+            case CraftItem::InvisibilityPotion: return static_cast<int>(UiTextureTile::InvisibilityPotion);   // INVISIBILITY
             case CraftItem::RawCod: return static_cast<int>(UiTextureTile::RawCod);   // FISH_ITEMS
             case CraftItem::RawSalmon: return static_cast<int>(UiTextureTile::RawSalmon);   // FISH_ITEMS
             case CraftItem::TropicalFish: return static_cast<int>(UiTextureTile::TropicalFish);   // FISH_ITEMS
''',
    'src/InventoryUI.cpp': r'''--- a/src/InventoryUI.cpp
+++ b/src/InventoryUI.cpp
@@ -1184,6 +1184,7 @@
            || item == CraftItem::SlownessPotion
            || item == CraftItem::HarmingPotion
            || item == CraftItem::WeaknessPotion
+           || item == CraftItem::InvisibilityPotion   // INVISIBILITY
            || item == CraftItem::FireResistancePotion) {
         // Sugar and sugar cane use their item sprites from the same atlas.
 
@@ -1252,6 +1253,7 @@
         : item == CraftItem::SlownessPotion ? UiTextureTile::SlownessPotion
         : item == CraftItem::HarmingPotion ? UiTextureTile::HarmingPotion
         : item == CraftItem::WeaknessPotion ? UiTextureTile::WeaknessPotion
+        : item == CraftItem::InvisibilityPotion ? UiTextureTile::InvisibilityPotion   // INVISIBILITY
         : item == CraftItem::HorseArmorLeather ? UiTextureTile::HorseArmorLeather
         : item == CraftItem::HorseArmorCopper ? UiTextureTile::HorseArmorCopper
         : item == CraftItem::HorseArmorIron ? UiTextureTile::HorseArmorIron
@@ -2169,6 +2171,7 @@
         case EffectType::Nausea: return assets.nauseaEffectIcon;
         case EffectType::Slowness: return assets.slownessEffectIcon;
         case EffectType::Weakness: return assets.weaknessEffectIcon;
+        case EffectType::Invisibility: return assets.invisibilityEffectIcon;
         default: return 0;
     }
 }
''',
    '*/generate_atlas.py': r'''--- a/*/generate_atlas.py
+++ b/*/generate_atlas.py
@@ -771,6 +771,10 @@
     generate_tinted_potion(source_dir, "weakness_potion.png", (135, 145, 135))
 
 
+def generate_invisibility_potion(source_dir):
+    generate_tinted_potion(source_dir, "invisibility_potion.png", (175, 180, 200))
+
+
 def generate_tinted_potion(source_dir, output_name, color):
     source_dir = Path(source_dir)
     bottle_path = resolve_tile_path(source_dir, "items/potion.png")
@@ -1187,6 +1191,7 @@
     generate_slowness_potion(source_dir)
     generate_harming_potion(source_dir)
     generate_weakness_potion(source_dir)
+    generate_invisibility_potion(source_dir)
     specifications = (
         (BLOCK_TILES, BLOCK_TILE_SIZE, BLOCK_COLUMNS, BLOCK_ROWS, "atlas.png"),
         (UI_TILES, UI_TILE_SIZE, UI_COLUMNS, UI_ROWS, "ui_atlas.png"),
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
    preferred = os.path.join(root, "assets", "textures", name)   # where the game's generator lives
    if os.path.isfile(preferred):
        return preferred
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
