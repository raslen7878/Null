#!/usr/bin/env python3
"""Dolphin's Grace: the effect a dolphin gives you.

  * While you swim (in water, off the ground, moving faster than 1 block/s), a dolphin
    within 10 blocks gives you Dolphin's Grace for 5 s. It is refreshed while a dolphin
    stays within 16 blocks, like vanilla's DolphinSwimWithPlayerGoal.
  * Effect: swimming speed x2, only while you are in the water.
  * It is not a potion. HUD icon: assets/textures/gui/dolphins_grace.png. The POTION_FX
    colour table has 13 effects. Milk Bucket cures it like the others.
  * The dolphins themselves are not touched: they already swim over to you now and then.

Run it from the project root, then build:

    python3 apply_dolphins_grace_patch.py --dry-run
    python3 apply_dolphins_grace_patch.py

Backups: <name>.before_dolphins_grace
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BACKUP_SUFFIX = ".before_dolphins_grace"

PATCHES = {
    'src/main.cpp': r'''--- a/src/main.cpp
+++ b/src/main.cpp
@@ -1696,9 +1696,9 @@
         // POTION_FX: swirls around the player while a potion effect is active (the colour is the
         // average of the active effects, like vanilla).
         {
-            static_assert(StatusEffects::TypeCount == 12,
+            static_assert(StatusEffects::TypeCount == 13,
                           "POTION_FX: add a colour for the new effect to EffectColors");
-            static constexpr float EffectColors[12][3] = {
+            static constexpr float EffectColors[13][3] = {
                 {0.20f, 0.92f, 1.00f},   // Speed
                 {0.89f, 0.60f, 0.23f},   // Fire Resistance
                 {0.12f, 0.12f, 0.63f},   // Night Vision
@@ -1711,6 +1711,7 @@
                 {0.35f, 0.42f, 0.51f},   // Slowness
                 {0.28f, 0.30f, 0.28f},   // Weakness
                 {0.50f, 0.51f, 0.57f},   // Invisibility
+                {0.53f, 0.64f, 0.75f},   // Dolphin's Grace
             };
             float swirlRed = 0.0f;
             float swirlGreen = 0.0f;
@@ -1955,7 +1956,8 @@
         if (!inventoryOpen && !craftingOpen && sleepTimer < 0.0f
             && world.isChunkLoadedAt(static_cast<int>(std::floor(player.position().x)),
                                   static_cast<int>(std::floor(player.position().z)))) {
-            player.setSpeedMultiplier(statusEffects.speedMultiplier());
+            player.setSpeedMultiplier(statusEffects.speedMultiplier()
+                * (player.inWater() ? statusEffects.swimSpeedMultiplier() : 1.0f));   // DOLPHINS_GRACE
             player.setJumpMultiplier(1.0f + statusEffects.jumpBoostExtra());   // JUMP_BOOST
             // NAUTILUS_RIDE: the nautilus carries the rider, so the player does not walk.
             if (riddenNautilus == nullptr) {
@@ -2236,6 +2238,33 @@
             }
             Mob::PlayerDetectionScale = statusEffects.mobDetectionScale(armorPieces);
         }
+        {
+            // DOLPHINS_GRACE: while you swim, a dolphin within 10 blocks gives you Dolphin's
+            // Grace for 5 s, refreshed for as long as it stays within 16 blocks (vanilla).
+            static bool dolphinEscort = false;
+            const Vec3 feet = player.position();
+            const Vec3 swimVelocity = player.velocity();
+            const bool swimmingFast = player.inWater() && !player.isGrounded()
+                && std::hypot(swimVelocity.x, swimVelocity.z) > 1.0f;
+            bool dolphinNear = false;
+            if (swimmingFast) {
+                const float range = dolphinEscort ? 16.0f : 10.0f;
+                for (const auto& entity : entityManager.entities()) {
+                    if (entity->mobType() != MobType::Dolphin || entity->dying || entity->dead) {
+                        continue;
+                    }
+                    const float dx = entity->position.x - feet.x;
+                    const float dy = entity->position.y - feet.y;
+                    const float dz = entity->position.z - feet.z;
+                    if (dx * dx + dy * dy + dz * dz <= range * range) {
+                        dolphinNear = true;
+                        break;
+                    }
+                }
+            }
+            dolphinEscort = dolphinNear;
+            if (dolphinNear) statusEffects.add(EffectType::DolphinsGrace, 5.0f);
+        }
         entityManager.update(world, player.position(), deltaTime);
         // MOB-DESPAWN-BEGIN (apply_mob_despawn.py): mobs far from the player disappear, so the
         // natural-spawn caps do not fill up with mobs that were left behind.
''',
    'src/StatusEffects.hpp': r'''--- a/src/StatusEffects.hpp
+++ b/src/StatusEffects.hpp
@@ -23,6 +23,7 @@
     Slowness,
     Weakness,
     Invisibility,
+    DolphinsGrace,
     Count
 };
 
@@ -45,6 +46,7 @@
         case EffectType::Slowness: return {"Slowness", false};
         case EffectType::Weakness: return {"Weakness", false};
         case EffectType::Invisibility: return {"Invisibility", true};
+        case EffectType::DolphinsGrace: return {"Dolphin's Grace", true};
         default: return {"", true};
     }
 }
@@ -97,6 +99,11 @@
         }
         return std::max(0.1f, 1.0f + change);
     }
+    // Dolphin's Grace: much faster swimming. main applies it only while the player is in
+    // the water; on land it does nothing.
+    float swimSpeedMultiplier() const {
+        return active(EffectType::DolphinsGrace) ? 2.0f : 1.0f;
+    }
     // Weakness: your melee hits do 4 damage less per level (never below 0).
     float weaknessPenalty() const {
         return active(EffectType::Weakness)
''',
    'src/UiAssets.hpp': r'''--- a/src/UiAssets.hpp
+++ b/src/UiAssets.hpp
@@ -88,6 +88,7 @@
     GLuint slownessEffectIcon{0};        // gui/slowness.png
     GLuint weaknessEffectIcon{0};        // gui/weakness.png
     GLuint invisibilityEffectIcon{0};    // gui/invisibility.png
+    GLuint dolphinsGraceEffectIcon{0};   // gui/dolphins_grace.png
 
     bool hasFont() const { return font != 0; }
 };
''',
    'src/UiAssets.cpp': r'''--- a/src/UiAssets.cpp
+++ b/src/UiAssets.cpp
@@ -317,6 +317,8 @@
         directory + "/gui/weakness.png"});
     assets.invisibilityEffectIcon = loadFirstTexture("invisibility.png", {
         directory + "/gui/invisibility.png"});
+    assets.dolphinsGraceEffectIcon = loadFirstTexture("dolphins_grace.png", {
+        directory + "/gui/dolphins_grace.png"});
     LoadedImage chest;
     if (loadPngRgba(directory + "/entity/chest/normal.png", chest)
         && chest.width == 64 && chest.height == 64) {
@@ -398,7 +400,8 @@
                                assets.jumpBoostEffectIcon,
                                assets.hungerEffectIcon, assets.poisonEffectIcon,
                                assets.nauseaEffectIcon, assets.slownessEffectIcon,
-                               assets.weaknessEffectIcon, assets.invisibilityEffectIcon};
+                               assets.weaknessEffectIcon, assets.invisibilityEffectIcon,
+                               assets.dolphinsGraceEffectIcon};
     for (GLuint texture : textures) {
         if (texture != 0) glDeleteTextures(1, &texture);
     }
''',
    'src/InventoryUI.cpp': r'''--- a/src/InventoryUI.cpp
+++ b/src/InventoryUI.cpp
@@ -2198,6 +2198,7 @@
         case EffectType::Slowness: return assets.slownessEffectIcon;
         case EffectType::Weakness: return assets.weaknessEffectIcon;
         case EffectType::Invisibility: return assets.invisibilityEffectIcon;
+        case EffectType::DolphinsGrace: return assets.dolphinsGraceEffectIcon;
         default: return 0;
     }
 }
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
