#!/usr/bin/env python3
"""fix_structures_cmake.py - repairs the CMakeLists.txt edits of the first apply_structures_v1.py.

The first version also added StructureData.cpp next to NetherWorld.cpp / EndWorld.cpp, which broke
the nether and end targets. This script (run it from the project root):
  1. removes every StructureData.cpp it finds in the CMakeLists.txt files,
  2. adds src/StructureData.cpp only next to a plain  World.cpp  (the main game),
  3. prints every line it changed.
Safe to run more than once.   Then run cmake again and rebuild.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "src").is_dir() else ROOT.parent
TOKEN = r"(?:[\w./${}-]*/)?StructureData\.cpp"
WORLD = r"(?<![\w.])((?:[\w./${}-]*/)?)World\.cpp(?![\w.])"

changed = 0
added = 0
for cmake in sorted(ROOT.rglob("CMakeLists.txt")):
    parts = cmake.relative_to(ROOT).parts
    if any(p.startswith(("build", "cmake-build", "_deps")) for p in parts):
        continue
    original = cmake.read_text(encoding="utf-8")
    text = re.sub(r"[ \t]+" + TOKEN, "", original)           # 1. remove the old edits
    text, count = re.subn(WORLD, lambda m: m.group(0) + " " + m.group(1) + "StructureData.cpp", text)
    added += count
    if text != original:
        cmake.write_text(text, encoding="utf-8")
        changed += 1
        print(f"fixed {cmake.relative_to(ROOT)}: StructureData.cpp next to {count} World.cpp")
        for number, line in enumerate(text.splitlines(), 1):
            if "StructureData.cpp" in line:
                print(f"   line {number}: {line.strip()}")
    else:
        print(f"ok    {cmake.relative_to(ROOT)} (nothing to change)")
if not changed:
    print("\nNothing changed. Check with:  grep -rn StructureData --include=CMakeLists.txt .")
else:
    print("\nNow run cmake again and rebuild.")
if added == 0:
    print("\nWARNING: no plain World.cpp was found in any CMakeLists.txt, so src/StructureData.cpp is in "
          "no target yet.\nAdd it by hand to the sources of the game (the target that has src/World.cpp).")
