#!/usr/bin/env python3
"""fix_plant_flip.py - plants / flowers / fire drawn upside down.

Cause: in Chunk::addPlant the vertical texture coordinates were changed to
    constexpr float v[4] = {0.0f, 1.0f, 1.0f, 0.0f};   // bottom of the plant -> TOP of the image
which turns every plant (and the fire) upside down. This puts back
    constexpr float v[4] = {1.0f, 0.0f, 0.0f, 1.0f};   // bottom of the plant -> bottom of the image
Only that one line changes. Backup: src/Chunk.cpp.before_plant_flip_fix

Run from the project root:
    python3 fix_plant_flip.py --dry-run
    python3 fix_plant_flip.py
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

WRONG = re.compile(r"constexpr float v\[4\] = \{0\.0f, 1\.0f, 1\.0f, 0\.0f\};")
RIGHT = "constexpr float v[4] = {1.0f, 0.0f, 0.0f, 1.0f};"


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    path = args.root.resolve() / "src" / "Chunk.cpp"
    if not path.exists():
        print("src/Chunk.cpp not found (run from the project root)")
        return 1
    text = path.read_text(encoding="utf-8")
    start = text.find("void Chunk::addPlant")
    if start < 0:
        print("Chunk::addPlant not found; send me src/Chunk.cpp")
        return 1
    end = text.find("\n}\n", start)
    body = text[start:end]
    if RIGHT in body:
        print("Already correct (v = {1, 0, 0, 1}); nothing to change.")
        return 0
    if len(WRONG.findall(body)) != 1:
        print("NOTHING CHANGED: the line 'constexpr float v[4] = {0, 1, 1, 0}' was not found "
              "once inside addPlant. Send me src/Chunk.cpp.")
        return 1
    if args.dry_run:
        print("Dry run OK: one line in addPlant would be fixed.")
        return 0
    backup = path.with_name("Chunk.cpp.before_plant_flip_fix")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(text[:start] + WRONG.sub(RIGHT, body) + text[end:], encoding="utf-8")
    print("Fixed. Rebuild:  cmake --build build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
