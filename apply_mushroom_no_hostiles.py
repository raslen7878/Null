#!/usr/bin/env python3
"""MUSHROOM_NO_HOSTILES: no natural hostile mobs on Mushroom Fields islands (src/main.cpp).

All natural zombie / spider / creeper spawns go through the helper `spawnHostilePackAt`.
This adds one line there: a spawn column whose biome is Mushroom Fields is skipped, so the
helper tries another column (and gives up after its normal 4 attempts, as it already does).
The debug spawn keys (F6 / F7 / J) are not affected.

Needs apply_mushroom_fields.py to have been applied first (BiomeType::MushroomFields).

Usage (project root):
    python3 apply_mushroom_no_hostiles.py --dry-run
    python3 apply_mushroom_no_hostiles.py
    python3 apply_mushroom_no_hostiles.py --revert
Backup: src/main.cpp.before_mushroom_no_hostiles
Then rebuild:  cmake --build build
"""
import argparse
import shutil
import sys
from pathlib import Path

MARK = "MUSHROOM_NO_HOSTILES"
SUFFIX = ".before_mushroom_no_hostiles"
HELPER = "const auto spawnHostilePackAt = [&]("
LOADED = "if (!world.isChunkLoadedAt(x, z)) continue;\n"
LAMBDA_END = "return spawned;"


class PatchError(Exception):
    pass


def patch(text):
    if text.count(HELPER) != 1:
        raise PatchError("expected exactly 1 'spawnHostilePackAt' helper, found %d" % text.count(HELPER))
    start = text.index(HELPER)
    end = text.find(LAMBDA_END, start)
    if end < 0:
        raise PatchError("end of the spawnHostilePackAt helper not found")
    inside = text[start:end]
    if inside.count(LOADED) != 1:
        raise PatchError("expected exactly 1 chunk-loaded check inside the helper, found %d"
                         % inside.count(LOADED))
    at = start + inside.index(LOADED)
    line_start = text.rfind("\n", 0, at) + 1
    indent = text[line_start:at]
    insert = (indent + "// MUSHROOM_NO_HOSTILES: nothing hostile spawns on a Mushroom Fields island\n"
              + indent + "// (the F6 / F7 / J debug keys still work).\n"
              + indent + "if (world.biomeAtWorld(x, z) == BiomeType::MushroomFields) continue;\n")
    return text[:at + len(LOADED)] + insert + text[at + len(LOADED):]


def find_root():
    for candidate in (Path.cwd(), Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent):
        if (candidate / "src" / "main.cpp").exists():
            return candidate
    sys.exit("Run from the project root (src/main.cpp not found).")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()
    root = find_root()
    path = root / "src" / "main.cpp"
    backup = path.with_name(path.name + SUFFIX)

    if args.revert:
        if backup.exists():
            shutil.copy2(backup, path)
            backup.unlink()
            print("restored src/main.cpp")
        else:
            print("no backup found, nothing to revert")
        return 0

    text = path.read_text(encoding="utf-8")
    if MARK in text:
        print("Already applied, nothing to do.")
        return 0
    biome = root / "src" / "biomes" / "Biome.hpp"
    if not biome.exists() or "MushroomFields" not in biome.read_text(encoding="utf-8"):
        print("ERROR: BiomeType::MushroomFields not found. Apply apply_mushroom_fields.py first.\n"
              "Nothing was written.")
        return 1
    try:
        new = patch(text)
    except PatchError as error:
        print("ERROR: src/main.cpp -> %s\nNothing was written. Send me the current src/main.cpp." % error)
        return 1
    if args.dry_run:
        print("The edit point was found exactly once. Nothing was written.")
        return 0
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(new, encoding="utf-8")
    print("patched src/main.cpp (backup: %s)" % backup.name)
    print("Rebuild:  cmake --build build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
