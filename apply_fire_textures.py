#!/usr/bin/env python3
"""apply_fire_textures.py - use your real fire textures. Needs apply_fire.py first.

Your fire_0.png / fire_1.png are animated strips (16x512 = 32 frames of 16x16). The game
has no texture animation for blocks, so this script cuts ONE frame out of each strip:
  * blocks/fire.png  <- first frame of fire_0.png (the first one its .mcmeta plays)
  * blocks/fire2.png <- first frame of fire_1.png
and the mesh draws every fire with one of the two (chosen by its position), so a field of
fires does not look copy-pasted.

Where it looks for fire_0.png / fire_1.png: --source DIR first, then assets/textures
(anywhere below it), then the project root.

Run from the project root:
    python3 apply_fire_textures.py --source ~/Templates/tests --dry-run
    python3 apply_fire_textures.py --source ~/Templates/tests
Backups: <name>.before_fire_textures (also for the old fire.png). Nothing is written unless
everything is found.
"""
import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

TAG = "before_fire_textures"


class Edit:
    def __init__(self, label, pattern, replace, marker):
        self.label, self.pattern, self.replace, self.marker = label, pattern, replace, marker


EDITS = {
    "src/Chunk.hpp": [
        Edit("tile Fire2", r"BedBottom,\s*\n\s*Fire\n\};",
             "BedBottom,\n    Fire,\n    Fire2\n};", "    Fire,\n    Fire2"),
        Edit("pick one of two fires",
             r"addPlant\(vertices, worldX, y, worldZ, cachedTexture\(block, 0\),\s*\n\s*block == Block::Fire \? 1\.0f",
             "addPlant(vertices, worldX, y, worldZ,\n"
             "                                 block == Block::Fire && ((worldX + worldZ) & 1) != 0\n"
             "                                     ? TextureTile::Fire2 : cachedTexture(block, 0),\n"
             "                                 block == Block::Fire ? 1.0f",
             "TextureTile::Fire2 : cachedTexture"),
    ],
    "assets/textures/generate_atlas.py": [
        Edit("atlas tile fire2", r'\("blocks/fire\.png", "Fire"\),\s*\n\)',
             '("blocks/fire.png", "Fire"),\n    ("blocks/fire2.png", "Fire 2"),\n)',
             '("blocks/fire2.png", "Fire 2")'),
    ],
}


def find_file(name, roots):
    for base in roots:
        if base is None or not base.exists():
            continue
        direct = base / name
        if direct.is_file():
            return direct
        for candidate in sorted(base.rglob(name)):
            if candidate.is_file():
                return candidate
    return None


def first_frame_index(png):
    meta = png.with_name(png.name + ".mcmeta")
    if not meta.exists():
        return 0
    try:
        frames = json.loads(meta.read_text(encoding="utf-8")).get("animation", {}).get("frames")
    except (ValueError, OSError):
        return 0
    if not frames:
        return 0
    first = frames[0]
    return int(first["index"] if isinstance(first, dict) else first)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--source", type=Path, default=None,
                        help="folder that contains fire_0.png and fire_1.png")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-atlas", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    textures = root / "assets" / "textures"
    search = [args.source.expanduser().resolve() if args.source else None, textures, root]

    problems = []
    fire0 = find_file("fire_0.png", search)
    fire1 = find_file("fire_1.png", search)
    for name, found in (("fire_0.png", fire0), ("fire_1.png", fire1)):
        if found is None:
            problems.append(f"{name} not found (use --source DIR)")
        else:
            print(f"  found {name}: {found}")
    if not (textures / "generate_atlas.py").exists():
        problems.append("assets/textures/generate_atlas.py not found")
        generator = None
    else:
        spec = importlib.util.spec_from_file_location("generate_atlas",
                                                      textures / "generate_atlas.py")
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)

    frames = {}
    if generator is not None:
        for name, found in (("fire.png", fire0), ("fire2.png", fire1)):
            if found is None:
                continue
            rows = generator.read_rgba_png(found)
            width = len(rows[0]) // 4
            if width != 16 or len(rows) % 16 != 0 or len(rows) < 16:
                problems.append(f"{found}: expected 16 wide and a multiple of 16 tall, "
                                f"got {width}x{len(rows)}")
                continue
            index = first_frame_index(found)
            count = len(rows) // 16
            if index >= count:
                index = 0
            print(f"  {found.name}: {count} frames, using frame {index} -> blocks/{name}")
            frames[name] = [bytearray(r) for r in rows[index * 16:(index + 1) * 16]]

    new_contents = {}
    print("Checking anchors...")
    for relative, edits in EDITS.items():
        path = root / relative
        if not path.exists():
            problems.append(f"{relative}: file not found")
            continue
        text = original = path.read_text(encoding="utf-8")
        for edit in edits:
            if edit.marker in text:
                status = "skipped"
            elif len(re.findall(edit.pattern, text)) != 1:
                status = "missing"
                problems.append(f"{relative}: anchor '{edit.label}' not found exactly once "
                                "(run apply_fire.py first?)")
            else:
                text = re.sub(edit.pattern, lambda m: edit.replace, text)
                status = "applied"
            print(f"  {status:8} {relative}: {edit.label}")
        if text != original:
            new_contents[path] = text

    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
        return 1
    if args.dry_run:
        print(f"\nDry run OK: {len(new_contents)} file(s) and 2 textures would be written.")
        return 0

    for name, rows in frames.items():
        target = textures / "blocks" / name
        if target.exists():
            backup = target.with_name(target.name + "." + TAG)
            if not backup.exists():
                shutil.copy2(target, backup)
        generator.write_png(target, rows, 16)
        print(f"  wrote {target.relative_to(root)}")
    for path, text in new_contents.items():
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path.relative_to(root)}")

    if not args.no_atlas:
        atlas = textures / "atlas.png"
        backup = atlas.with_name("atlas.png." + TAG)
        if atlas.exists() and not backup.exists():
            shutil.copy2(atlas, backup)
        print("Regenerating atlases...")
        if subprocess.run([sys.executable, "generate_atlas.py"], cwd=textures).returncode != 0:
            print("generate_atlas.py failed (message above). The C++ edits are already applied.")
            return 1
    print("\nDone. Rebuild:  cmake --build build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
