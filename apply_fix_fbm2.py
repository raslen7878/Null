#!/usr/bin/env python3
"""FBM2_DEFAULT: gives fbm2() a default of 2 octaves.

World.cpp calls fbm2(seed, x, z) with three arguments in two places (old growth taiga patch,
mangrove patches) while the function needs four. The default fixes both calls (and any other)
without touching them. Backup: src/World.cpp.before_fbm2_default. Run from the project root.
    python3 apply_fix_fbm2.py [--dry-run]
"""
import sys
from pathlib import Path

MARK = "FBM2_DEFAULT"
path = Path("src/World.cpp")
if not path.exists():
    sys.exit("src/World.cpp not found - run from the project root")
text = path.read_text(encoding="utf-8")
if MARK in text:
    sys.exit("Already applied.")
old = "float fbm2(std::uint64_t seed, float x, float z, int octaves) {\n"
if text.count(old) != 1:
    sys.exit(f"{MARK}: nothing changed. The fbm2 definition was found {text.count(old)} times (expected 1).")
if "--dry-run" in sys.argv:
    sys.exit("Dry run OK.")
backup = path.with_name(path.name + ".before_fbm2_default")
if not backup.exists():
    backup.write_text(text, encoding="utf-8")
path.write_text(text.replace(old, "float fbm2(std::uint64_t seed, float x, float z, int octaves = 2) {   // "
                                + MARK + "\n", 1), encoding="utf-8")
print("Done. Rebuild: cmake --build build")
