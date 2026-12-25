#!/usr/bin/env python3
"""Food effects: Hunger, Poison and Nausea, and the foods that give them.

  Rotten Flesh  80%  Hunger I   0:30      Raw Chicken  30%  Hunger I   0:30
  Pufferfish    100% Hunger III + Nausea (0:15) + Poison II (1:00)  - now edible too

  * Hunger drains the food bar, Poison hurts (never below 1 health), Nausea sways the
    screen. Harmful effects get a second row under the helpful ones in the HUD.
  * New file src/FoodEffects.hpp holds the table of foods; add a case to give more foods
    an effect.

Run it from the project root, after apply_jump_fix_patch.py:

    python3 apply_food_effects_patch.py --dry-run
    python3 apply_food_effects_patch.py

Backups: <name>.before_food_effects
Effect icons: assets/textures/gui/hunger.png, poison.png and nausea.png.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BACKUP_SUFFIX = ".before_food_effects"

PATCHES = {
    'src/main.cpp': r'''--- a/src/main.cpp
+++ b/src/main.cpp
@@ -17,6 +17,7 @@
 #include "Furnace.hpp"
 #include "Chest.hpp"
 #include "StatusEffects.hpp"
+#include "FoodEffects.hpp"
 #include "entities/core/EntityManager.hpp"
 #include "entities/mobs/PassiveMobSpawnRules.hpp"
 #include "entities/mobs/hostile/zombie/Zombie.hpp"
@@ -1438,6 +1439,15 @@
         const float deltaTime = std::min(static_cast<float>(now - lastTime), 0.05f);
         statusEffects.update(deltaTime);
         (void)survival.heal(statusEffects.regenerationHealing(deltaTime));
+        // FOOD_EFFECTS: Hunger drains the food bar, Poison hurts but never kills.
+        survival.addExhaustion(statusEffects.hungerExhaustion(deltaTime));
+        {
+            const float poison = statusEffects.poisonDamage(deltaTime);
+            if (poison > 0.0f && survival.health() > 1.0f
+                && survival.damage(std::min(poison, survival.health() - 1.0f), 0)) {
+                soundManager.playGlobalSound(MobSound::PlayerHurt);
+            }
+        }
         lastTime = now;
         dayNight.update(deltaTime);
         // BED: the fade-out / time jump / fade-in sequence.
@@ -5016,7 +5026,13 @@
                 eatTimer += deltaTime;
                 eatBiteTimer -= deltaTime;
                 if (eatTimer >= foodEatSeconds(held.craftItem)) {
+                    const CraftItem eatenFood = held.craftItem;   // read before the stack can be emptied
                     ateFood = survival.consumeFood(inventory, selected);
+                    if (ateFood) {   // FOOD_EFFECTS
+                        std::uniform_real_distribution<float> chance(0.0f, 1.0f);
+                        applyFoodEffects(eatenFood, statusEffects,
+                                         [&]() { return chance(naturalMobSpawnRandom); });
+                    }
                     eatTimer = -1.0f;
                 } else if (eatBiteTimer <= 0.0f) {
                     soundManager.playGlobalSound(MobSound::PlayerEat);
@@ -5564,13 +5580,20 @@
                                    -std::fabs(std::cos(bobPhase)) * bobAmount, 0.0f})
                 * rotationZMatrix(std::sin(bobPhase) * bobAmount * 3.0f)
                 * rotationXMatrix(std::fabs(std::cos(bobPhase - 0.2f)) * bobAmount * 5.0f);
+            // FOOD_EFFECTS: nausea makes the picture sway and breathe.
+            const float nausea = statusEffects.nauseaStrength();
+            const float nauseaTime = static_cast<float>(glfwGetTime());
+            const Mat4 nauseaMatrix =
+                rotationZMatrix(std::sin(nauseaTime * 1.9f) * 4.0f * nausea)
+                * rotationXMatrix(std::sin(nauseaTime * 1.3f + 1.0f) * 1.5f * nausea);
             constexpr float BaseFieldOfView = 1.22173f;  // 70 degrees, Minecraft default
-            const float fieldOfView = BaseFieldOfView * (1.0f + 0.10f * sprintBlend);
+            const float fieldOfView = BaseFieldOfView * (1.0f + 0.10f * sprintBlend
+                + 0.04f * std::sin(nauseaTime * 2.4f) * nausea);
             const float aspectRatio = static_cast<float>(width) / static_cast<float>(height);
             const Mat4 projection = Mat4::perspective(
                 fieldOfView, aspectRatio, 0.1f, 220.0f);
             // THIRD_PERSON: viewEye is computed above (CAMERA_WATER_FIX).
-            const Mat4 view = (thirdPerson ? Mat4::identity() : bobMatrix) * Mat4::lookAt(
+            const Mat4 view = (thirdPerson ? Mat4::identity() : bobMatrix) * nauseaMatrix * Mat4::lookAt(
                 viewEye, viewEye + camera.forward(), {0.0f, 1.0f, 0.0f});
             const float sunAngle = (dayNight.phase() - 0.25f) * 6.28318530718f;
             const Vec3 sunDirection{std::cos(sunAngle), std::sin(sunAngle), 0.0f};
''',
    'src/InventoryUI.cpp': r'''--- a/src/InventoryUI.cpp
+++ b/src/InventoryUI.cpp
@@ -2004,6 +2004,9 @@
         case EffectType::Regeneration: return assets.regenerationEffectIcon;
         case EffectType::WaterBreathing: return assets.waterBreathingEffectIcon;
         case EffectType::JumpBoost: return assets.jumpBoostEffectIcon;
+        case EffectType::Hunger: return assets.hungerEffectIcon;
+        case EffectType::Poison: return assets.poisonEffectIcon;
+        case EffectType::Nausea: return assets.nauseaEffectIcon;
         default: return 0;
     }
 }
@@ -2029,7 +2032,7 @@
                                     const StatusEffects& statusEffects, GLuint uiAtlas,
                                     float panelRight, float panelTop, float panelScale) {
     if (assets == nullptr || width <= 0 || height <= 0) return;
-    struct EffectEntry { std::string name; GLuint icon; float seconds; };
+    struct EffectEntry { std::string name; GLuint icon; float seconds; bool beneficial; };
     std::array<EffectEntry, StatusEffects::TypeCount> effects{};
     int count = 0;
     for (std::size_t i = 0; i < StatusEffects::TypeCount; ++i) {
@@ -2038,7 +2041,8 @@
         effects[static_cast<std::size_t>(count++)] = {
             std::string(effectInfo(type).name)
                 + effectLevelSuffix(statusEffects.amplifier(type)),
-            effectIcon(*assets, type), statusEffects.secondsLeft(type)};
+            effectIcon(*assets, type), statusEffects.secondsLeft(type),
+            effectInfo(type).beneficial};
     }
     if (count == 0) return;
     const GLuint background = assets->effectBackground != 0
@@ -2057,10 +2061,12 @@
         const float unit = static_cast<float>(gameHotbarSlotSize(width, height)) / 18.0f;
         const float box = 24.0f * unit;
         const float step = 25.0f * unit;
+        int rowCount[2] = {0, 0};   // helpful effects on the top row, harmful ones below
         for (int index = 0; index < count; ++index) {
             const EffectEntry& effect = effects[static_cast<std::size_t>(index)];
-            const float x = static_cast<float>(width) - step * static_cast<float>(index + 1);
-            const float y = unit;
+            const int row = effect.beneficial ? 0 : 1;
+            const float x = static_cast<float>(width) - step * static_cast<float>(++rowCount[row]);
+            const float y = unit * (1.0f + 26.0f * static_cast<float>(row));
             const float alpha = effectBlinkAlpha(effect.seconds);
             if (background != 0) {
                 std::vector<float> quad;
''',
    'src/StatusEffects.hpp': r'''--- a/src/StatusEffects.hpp
+++ b/src/StatusEffects.hpp
@@ -17,6 +17,9 @@
     Regeneration,
     WaterBreathing,
     JumpBoost,
+    Hunger,
+    Poison,
+    Nausea,
     Count
 };
 
@@ -33,6 +36,9 @@
         case EffectType::Regeneration: return {"Regeneration", true};
         case EffectType::WaterBreathing: return {"Water Breathing", true};
         case EffectType::JumpBoost: return {"Jump Boost", true};
+        case EffectType::Hunger: return {"Hunger", false};
+        case EffectType::Poison: return {"Poison", false};
+        case EffectType::Nausea: return {"Nausea", false};
         default: return {"", true};
     }
 }
@@ -64,6 +70,7 @@
     void clear() {
         entries_ = {};
         regenerationTimer_ = 0.0f;
+        poisonTimer_ = 0.0f;
     }
     void remove(EffectType type) { entries_[index(type)] = {}; }
 
@@ -113,6 +120,34 @@
         return healed;
     }
 
+    // Hunger: 0.1 exhaustion per second per level, i.e. one hunger point every 40/level s.
+    float hungerExhaustion(float deltaTime) const {
+        return active(EffectType::Hunger)
+            ? 0.1f * static_cast<float>(amplifier(EffectType::Hunger) + 1) * deltaTime : 0.0f;
+    }
+    // Poison: one health point every 1.25 s at level I (halved per level). Returns the
+    // damage to deal this frame; the caller must never let it kill (vanilla leaves 1 HP).
+    float poisonDamage(float deltaTime) {
+        if (!active(EffectType::Poison)) {
+            poisonTimer_ = 0.0f;
+            return 0.0f;
+        }
+        const float interval =
+            1.25f / static_cast<float>(1 << std::min(amplifier(EffectType::Poison), 4));
+        poisonTimer_ += deltaTime;
+        float damage = 0.0f;
+        while (poisonTimer_ >= interval) {
+            poisonTimer_ -= interval;
+            damage += 1.0f;
+        }
+        return damage;
+    }
+    // Nausea: 0..1 strength of the screen sway; it fades out over the last 2 seconds.
+    float nauseaStrength() const {
+        return active(EffectType::Nausea)
+            ? std::min(1.0f, secondsLeft(EffectType::Nausea) / 2.0f) : 0.0f;
+    }
+
 private:
     struct Entry {
         float seconds{0.0f};
@@ -120,6 +155,7 @@
     };
     std::array<Entry, TypeCount> entries_{};
     float regenerationTimer_{0.0f};
+    float poisonTimer_{0.0f};
 
     static std::size_t index(EffectType type) { return static_cast<std::size_t>(type); }
 };
''',
    'src/UiAssets.hpp': r'''--- a/src/UiAssets.hpp
+++ b/src/UiAssets.hpp
@@ -75,6 +75,9 @@
     GLuint regenerationEffectIcon{0};    // gui/regeneration.png
     GLuint waterBreathingEffectIcon{0};  // gui/water_breathing.png
     GLuint jumpBoostEffectIcon{0};       // gui/jump_boost.png (or gui/jump.png)
+    GLuint hungerEffectIcon{0};          // gui/hunger.png
+    GLuint poisonEffectIcon{0};          // gui/poison.png
+    GLuint nauseaEffectIcon{0};          // gui/nausea.png
 
     bool hasFont() const { return font != 0; }
 };
''',
    'src/UiAssets.cpp': r'''--- a/src/UiAssets.cpp
+++ b/src/UiAssets.cpp
@@ -278,6 +278,12 @@
         directory + "/gui/water_breathing.png"});
     assets.jumpBoostEffectIcon = loadFirstTexture("jump_boost.png", {
         directory + "/gui/jump_boost.png", directory + "/gui/jump.png"});
+    assets.hungerEffectIcon = loadFirstTexture("hunger.png", {
+        directory + "/gui/hunger.png"});
+    assets.poisonEffectIcon = loadFirstTexture("poison.png", {
+        directory + "/gui/poison.png"});
+    assets.nauseaEffectIcon = loadFirstTexture("nausea.png", {
+        directory + "/gui/nausea.png"});
     LoadedImage chest;
     if (loadPngRgba(directory + "/entity/chest/normal.png", chest)
         && chest.width == 64 && chest.height == 64) {
@@ -351,7 +357,9 @@
                                assets.nightVisionEffectIcon,
                                assets.regenerationEffectIcon,
                                assets.waterBreathingEffectIcon,
-                               assets.jumpBoostEffectIcon};
+                               assets.jumpBoostEffectIcon,
+                               assets.hungerEffectIcon, assets.poisonEffectIcon,
+                               assets.nauseaEffectIcon};
     for (GLuint texture : textures) {
         if (texture != 0) glDeleteTextures(1, &texture);
     }
''',
    'src/SurvivalStats.cpp': r'''--- a/src/SurvivalStats.cpp
+++ b/src/SurvivalStats.cpp
@@ -32,6 +32,7 @@
     case CraftItem::SweetBerries: return 0.4f;
     case CraftItem::RawCod: return 0.4f;   // FISH_ITEMS
     case CraftItem::RawSalmon: return 0.4f;   // FISH_ITEMS
+    case CraftItem::Pufferfish:   // FOOD_EFFECTS
     case CraftItem::TropicalFish: return 0.2f;   // FISH_ITEMS
     case CraftItem::CookedCod: return 6.0f;   // FISH_ITEMS
     case CraftItem::CookedSalmon: return 9.6f;   // FISH_ITEMS
@@ -63,6 +64,7 @@
     case CraftItem::SweetBerries: return 2;
     case CraftItem::RawCod: return 2;   // FISH_ITEMS
     case CraftItem::RawSalmon: return 2;   // FISH_ITEMS
+    case CraftItem::Pufferfish:   // FOOD_EFFECTS
     case CraftItem::TropicalFish: return 1;   // FISH_ITEMS
     case CraftItem::CookedCod: return 5;   // FISH_ITEMS
     case CraftItem::CookedSalmon: return 6;   // FISH_ITEMS
''',
    'tests/SurvivalStatsTests.cpp': r'''--- a/tests/SurvivalStatsTests.cpp
+++ b/tests/SurvivalStatsTests.cpp
@@ -1,3 +1,4 @@
+#include "FoodEffects.hpp"
 #include "SurvivalSave.hpp"
 
 #include <cmath>
@@ -60,6 +61,30 @@
     passed &= expect(foodEatSeconds(CraftItem::DriedKelp) == 0.8f
                      && foodEatSeconds(CraftItem::GoldenCarrot) == 1.6f,
                      "dried kelp is eaten twice as fast as other food");
+    passed &= expect(foodNutrition(CraftItem::Pufferfish) == 1,
+                     "a pufferfish restores one hunger point");
+    {
+        StatusEffects effects;
+        applyFoodEffects(CraftItem::RottenFlesh, effects, [] { return 0.5f; });
+        passed &= expect(effects.active(EffectType::Hunger)
+                         && effects.secondsLeft(EffectType::Hunger) == 30.0f,
+                         "rotten flesh gives Hunger for 30 seconds (80 percent chance)");
+        StatusEffects lucky;
+        applyFoodEffects(CraftItem::RottenFlesh, lucky, [] { return 0.9f; });
+        passed &= expect(!lucky.active(EffectType::Hunger),
+                         "rotten flesh sometimes gives no effect");
+        StatusEffects chicken;
+        applyFoodEffects(CraftItem::RawChicken, chicken, [] { return 0.4f; });
+        passed &= expect(!chicken.active(EffectType::Hunger),
+                         "raw chicken gives Hunger only 30 percent of the time");
+        StatusEffects puffer;
+        applyFoodEffects(CraftItem::Pufferfish, puffer, [] { return 0.99f; });
+        passed &= expect(puffer.active(EffectType::Hunger) && puffer.amplifier(EffectType::Hunger) == 2
+                         && puffer.active(EffectType::Nausea)
+                         && puffer.secondsLeft(EffectType::Poison) == 60.0f
+                         && puffer.amplifier(EffectType::Poison) == 1,
+                         "pufferfish always gives Hunger III, Nausea and Poison II");
+    }
     SurvivalStats zeroHealth;
     passed &= expect(zeroHealth.damage(40.0f) && zeroHealth.health() == 0.0f
                      && !zeroHealth.damage(1.0f) && zeroHealth.health() == 0.0f,
''',
    'src/FoodEffects.hpp': r'''--- a/src/FoodEffects.hpp
+++ b/src/FoodEffects.hpp
@@ -0,0 +1,34 @@
+#pragma once
+
+#include "Inventory.hpp"
+#include "StatusEffects.hpp"
+
+#include <functional>
+
+// FOOD_EFFECTS: the status effects some foods give (Minecraft wiki, "Food effects").
+// `roll` returns a random number in [0, 1) and is only asked for effects that can fail.
+//
+//   Rotten Flesh  80%  Hunger I   0:30
+//   Raw Chicken   30%  Hunger I   0:30
+//   Pufferfish   100%  Hunger III 0:15, Nausea 0:15, Poison II 1:00
+//
+// To give another food an effect, add a case here. (Spider Eye, Poisonous Potato,
+// Golden Apple... can use the same helper once those items exist.)
+inline void applyFoodEffects(CraftItem food, StatusEffects& effects,
+                             const std::function<float()>& roll) {
+    switch (food) {
+    case CraftItem::RottenFlesh:
+        if (roll() < 0.8f) effects.add(EffectType::Hunger, 30.0f, 0);
+        break;
+    case CraftItem::RawChicken:
+        if (roll() < 0.3f) effects.add(EffectType::Hunger, 30.0f, 0);
+        break;
+    case CraftItem::Pufferfish:
+        effects.add(EffectType::Hunger, 15.0f, 2);
+        effects.add(EffectType::Nausea, 15.0f, 0);
+        effects.add(EffectType::Poison, 60.0f, 1);
+        break;
+    default:
+        break;
+    }
+}
''',
}

# Written as a whole file only if it does not exist yet.
FULL_FILES = {
    'src/FoodEffects.hpp': r'''#pragma once

#include "Inventory.hpp"
#include "StatusEffects.hpp"

#include <functional>

// FOOD_EFFECTS: the status effects some foods give (Minecraft wiki, "Food effects").
// `roll` returns a random number in [0, 1) and is only asked for effects that can fail.
//
//   Rotten Flesh  80%  Hunger I   0:30
//   Raw Chicken   30%  Hunger I   0:30
//   Pufferfish   100%  Hunger III 0:15, Nausea 0:15, Poison II 1:00
//
// To give another food an effect, add a case here. (Spider Eye, Poisonous Potato,
// Golden Apple... can use the same helper once those items exist.)
inline void applyFoodEffects(CraftItem food, StatusEffects& effects,
                             const std::function<float()>& roll) {
    switch (food) {
    case CraftItem::RottenFlesh:
        if (roll() < 0.8f) effects.add(EffectType::Hunger, 30.0f, 0);
        break;
    case CraftItem::RawChicken:
        if (roll() < 0.3f) effects.add(EffectType::Hunger, 30.0f, 0);
        break;
    case CraftItem::Pufferfish:
        effects.add(EffectType::Hunger, 15.0f, 2);
        effects.add(EffectType::Nausea, 15.0f, 0);
        effects.add(EffectType::Poison, 60.0f, 1);
        break;
    default:
        break;
    }
}
''',
}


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
