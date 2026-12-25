#!/usr/bin/env python3
"""Carrot icon patch: the carrot item uses items/carrot.png, and dropped / held
golden carrots, carrots and the two new potions get their model from their own png.

Run it from the project root (the folder that contains src/):

    python3 apply_carrot_icon_patch.py --dry-run
    python3 apply_carrot_icon_patch.py

Touches only src/TextureAtlas.cpp and src/DroppedItems.cpp, hunk by hunk, and skips
what is already there. Backups: <name>.before_carrot_icon
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

BACKUP_SUFFIX = ".before_carrot_icon"

PATCHES = {
    'src/TextureAtlas.cpp': r'''--- a/src/TextureAtlas.cpp
+++ b/src/TextureAtlas.cpp
@@ -667,6 +667,18 @@
             std::cerr << "Could not add slime ball item texture '" << iconPath << "'\n";
         }
     }
+    // CARROT_ICON: the carrot item uses items/carrot.png (the atlas file only has the
+    // crop growth stage there). A missing file keeps the old tile.
+    {
+        LoadedImage icon;
+        const std::filesystem::path iconPath = directory / "items" / "carrot.png";
+        if (std::filesystem::exists(iconPath) && loadPngRgba(iconPath.string(), icon)
+            && !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::Carrot),
+                              TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
+                              TextureAtlasLayout::UiColumns)) {
+            std::cerr << "Could not add carrot item texture '" << iconPath << "'\n";
+        }
+    }
     // GOLDEN_CARROT: golden carrot icon, by enum index.
     {
         LoadedImage icon;
''',
    'src/DroppedItems.cpp': r'''--- a/src/DroppedItems.cpp
+++ b/src/DroppedItems.cpp
@@ -1130,6 +1130,35 @@
         slimeBall = VoxelModel{};
         fromFiles(slimeBall, {"slime_ball"});
     }
+    // ITEM_ICON_MODELS: these items are not (or not correctly) in the ui_atlas.png
+    // file, so their dropped / held model is built from their own png: the carrot
+    // (the atlas file has the crop stage), the golden carrot and the newer potions.
+    // If the png is missing, the model from the atlas (or the fallback) stays.
+    {
+        struct IconModel {
+            CraftItem item;
+            std::vector<std::string> names;
+        };
+        const IconModel overrides[] = {
+            {CraftItem::Carrot, {"carrot"}},
+            {CraftItem::GoldenCarrot, {"golden_carrot"}},
+            {CraftItem::NightVisionPotion, {"night_vision_potion", "speed_potion"}},
+            {CraftItem::RegenerationPotion, {"regeneration_potion", "speed_potion"}},
+        };
+        for (const IconModel& entry : overrides) {
+            VoxelModel& model = craftVoxels[static_cast<std::size_t>(entry.item)];
+            const VoxelModel previous = model;
+            model = VoxelModel{};
+            fromFiles(model, entry.names);
+            if (model.vao == 0) {
+                model = previous;
+                continue;
+            }
+            if (previous.vbo != 0) glDeleteBuffers(1, &previous.vbo);
+            if (previous.vao != 0) glDeleteVertexArrays(1, &previous.vao);
+            if (previous.texture != 0) glDeleteTextures(1, &previous.texture);
+        }
+    }
     // If the UI atlas is missing or a craft item has no atlas tile, create a
     // small 3D pixel model instead of falling back to the old flat mesh.
     for (int itemId = 1; itemId < static_cast<int>(CraftItem::Count); ++itemId) {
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
