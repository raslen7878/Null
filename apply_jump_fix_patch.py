#!/usr/bin/env python3
"""Jump Boost fix + icons in the atlas generator.

  * Player: new setJumpMultiplier(); main.cpp uses it for Jump Boost (the impulse used
    before only keeps the larger of two speeds, so it never made the jump higher).
  * generate_atlas.py: the carrot item uses items/carrot.png (it was the crop stage 3),
    the golden carrot and the four newer potions are baked into ui_atlas.png, and the
    potion icons are generated with the project's own tint code.

Run it from the project root, after apply_water_jump_patch.py:

    python3 apply_jump_fix_patch.py --dry-run
    python3 apply_jump_fix_patch.py
    (then run your usual generate_atlas.py, and cbuild)

generate_atlas.py is searched for in the whole project; if there are several copies
choose one with --generator PATH. Backups: <name>.before_jump_fix
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BACKUP_SUFFIX = ".before_jump_fix"

PATCHES = {
    'src/main.cpp': r'''--- a/src/main.cpp
+++ b/src/main.cpp
@@ -1622,6 +1622,7 @@
             && world.isChunkLoadedAt(static_cast<int>(std::floor(player.position().x)),
                                   static_cast<int>(std::floor(player.position().z)))) {
             player.setSpeedMultiplier(statusEffects.speedMultiplier());
+            player.setJumpMultiplier(1.0f + statusEffects.jumpBoostExtra());   // JUMP_BOOST
             // NAUTILUS_RIDE: the nautilus carries the rider, so the player does not walk.
             if (riddenNautilus == nullptr) {
                 player.update(window, world, camera, deltaTime);
@@ -1662,11 +1663,6 @@
                 survival.addExhaustion(distance * (horizontalSpeed > 5.5f ? 0.1f : 0.01f));
             }
             if (player.jumpedThisFrame()) survival.addExhaustion(0.2f);
-            // JUMP_BOOST: on the frame of the jump, add the extra launch speed.
-            if (player.jumpedThisFrame() && statusEffects.active(EffectType::JumpBoost)
-                && velocity.y > 0.0f) {
-                player.addImpulse(Vec3{0.0f, velocity.y * statusEffects.jumpBoostExtra(), 0.0f});
-            }
             float landingDistance = player.takeLandingDistance();
             // JUMP_BOOST: every level absorbs one block of the fall, like vanilla.
             if (landingDistance > 0.0f && statusEffects.active(EffectType::JumpBoost)) {
''',
    'src/Player.hpp': r'''--- a/src/Player.hpp
+++ b/src/Player.hpp
@@ -19,6 +19,10 @@
     void setSpeedMultiplier(float multiplier) {
         speedMultiplier = multiplier > 0.0f ? multiplier : 1.0f;
     }
+    // JUMP_BOOST: 1 = normal jump, 1.24 = Jump Boost I.
+    void setJumpMultiplier(float multiplier) {
+        jumpMultiplier = multiplier > 0.0f ? multiplier : 1.0f;
+    }
 
     Vec3 position() const { return feetPosition; }
     Vec3 velocity() const { return movementVelocity; }
@@ -50,6 +54,7 @@
     bool riding{false};
     bool flying{false};          // NOCLIP
     float speedMultiplier{1.0f};
+    float jumpMultiplier{1.0f};   // JUMP_BOOST
     bool flyKeyWasDown{false};
     bool waterAt(const World& world, float y) const;
     void updateFlight(GLFWwindow* window, Camera& camera, float dt);   // NOCLIP
''',
    'src/Player.cpp': r'''--- a/src/Player.cpp
+++ b/src/Player.cpp
@@ -336,7 +336,7 @@
 
     const bool spaceDown = glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS;
     if (spaceDown && grounded && !inWaterFlag) {
-        movementVelocity.y = JumpSpeed;
+        movementVelocity.y = JumpSpeed * jumpMultiplier;   // JUMP_BOOST
         grounded = false;
         fallDistance = 0.0f;
         jumpedThisFrameFlag = true;
''',
    '*/generate_atlas.py': r'''--- a/*/generate_atlas.py
+++ b/*/generate_atlas.py
@@ -375,7 +375,7 @@
     ("items/netherite_hoe.png", "Netherite hoe"),
     ("items/netherite_sword.png", "Netherite sword"),
     ("blocks/wheat_stage7.png", "Wheat"),
-    ("blocks/carrots_stage3.png", "Carrot"),
+    ("items/carrot.png", "Carrot"),   # CARROT_ICON: the item, not the crop stage
     ("blocks/potato.png", "Potato"),
     ("items/rabbit.png", "Raw rabbit"),
     ("items/cooked_rabbit.png", "Cooked rabbit"),
@@ -436,6 +436,11 @@
     (168, "items/healing_potion.png", "Potion of Healing"),
     (169, "items/magma_cream.png", "Magma Cream"),
     (170, "items/fire_resistance_potion.png", "Potion of Fire Resistance"),
+    (173, "items/golden_carrot.png", "Golden carrot"),   # GOLDEN_CARROT
+    (176, "items/night_vision_potion.png", "Potion of Night Vision"),   # POTIONS_2
+    (177, "items/regeneration_potion.png", "Potion of Regeneration"),   # POTIONS_2
+    (178, "items/water_breathing_potion.png", "Potion of Water Breathing"),   # POTIONS_3
+    (179, "items/jump_boost_potion.png", "Potion of Leaping"),   # POTIONS_3 (Jump Boost)
 )
 
 # Appended after the cave tiles to preserve all existing block atlas indices.
@@ -467,6 +472,7 @@
     "items/beef.png", "items/cooked_beef.png",
     "items/mutton.png", "items/cooked_mutton.png", "items/rotten_flesh.png",
     "items/wheat_seeds.png", "items/apple.png",
+    "items/carrot.png",   # CARROT_ICON
     "blocks/white_bed_foot_up.png", "blocks/white_wool.png", "items/flint.png",
     "items/flint_and_steel.png",
     "items/gunpowder.png",
@@ -737,6 +743,22 @@
     generate_tinted_potion(source_dir, "fire_resistance_potion.png", (255, 128, 32))
 
 
+def generate_night_vision_potion(source_dir):
+    generate_tinted_potion(source_dir, "night_vision_potion.png", (80, 70, 215))
+
+
+def generate_regeneration_potion(source_dir):
+    generate_tinted_potion(source_dir, "regeneration_potion.png", (235, 100, 190))
+
+
+def generate_water_breathing_potion(source_dir):
+    generate_tinted_potion(source_dir, "water_breathing_potion.png", (40, 135, 195))
+
+
+def generate_jump_boost_potion(source_dir):
+    generate_tinted_potion(source_dir, "jump_boost_potion.png", (70, 235, 90))
+
+
 def generate_tinted_potion(source_dir, output_name, color):
     source_dir = Path(source_dir)
     bottle_path = resolve_tile_path(source_dir, "items/potion.png")
@@ -1146,6 +1168,10 @@
     generate_speed_potion(source_dir)
     generate_healing_potion(source_dir)
     generate_fire_resistance_potion(source_dir)
+    generate_night_vision_potion(source_dir)
+    generate_regeneration_potion(source_dir)
+    generate_water_breathing_potion(source_dir)
+    generate_jump_boost_potion(source_dir)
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
