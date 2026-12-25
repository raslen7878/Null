#!/usr/bin/env python3
"""Food effects, the part for YOUR current src/main.cpp (the other files are already done).

Adds in main.cpp: the FoodEffects include, Hunger and Poison each frame, the food effects
when you finish eating, the nausea screen sway, and the three new colours that your
POTION_FX swirl needs (the static_assert there now expects 9 effect types).

    python3 apply_food_effects_main_patch.py --dry-run
    python3 apply_food_effects_main_patch.py

Backup: main.cpp.before_food_effects_main
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BACKUP_SUFFIX = ".before_food_effects_main"

PATCHES = {
    'src/main.cpp': r'''--- a/src/main.cpp
+++ b/src/main.cpp
@@ -17,6 +17,7 @@
 #include "Furnace.hpp"
 #include "Chest.hpp"
 #include "StatusEffects.hpp"
+#include "FoodEffects.hpp"
 #include <unordered_map>   // MOB_POOF
 #include "entities/core/EntityManager.hpp"
 #include "entities/core/Breeding.hpp"   // BREEDING
@@ -1542,18 +1543,30 @@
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
         // POTION_FX: swirls around the player while a potion effect is active (the colour is the
         // average of the active effects, like vanilla).
         {
-            static_assert(StatusEffects::TypeCount == 6,
+            static_assert(StatusEffects::TypeCount == 9,
                           "POTION_FX: add a colour for the new effect to EffectColors");
-            static constexpr float EffectColors[6][3] = {
+            static constexpr float EffectColors[9][3] = {
                 {0.20f, 0.92f, 1.00f},   // Speed
                 {0.89f, 0.60f, 0.23f},   // Fire Resistance
                 {0.12f, 0.12f, 0.63f},   // Night Vision
                 {0.80f, 0.36f, 0.67f},   // Regeneration
                 {0.60f, 0.85f, 0.75f},   // Water Breathing
                 {0.99f, 1.00f, 0.52f},   // Jump Boost
+                {0.35f, 0.46f, 0.33f},   // Hunger
+                {0.31f, 0.58f, 0.19f},   // Poison
+                {0.33f, 0.11f, 0.29f},   // Nausea
             };
             float swirlRed = 0.0f;
             float swirlGreen = 0.0f;
@@ -5336,7 +5349,13 @@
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
@@ -5933,13 +5952,20 @@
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
