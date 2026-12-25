#!/usr/bin/env python3
"""fix_shore_biomes.py - repairs the World.cpp damaged by the first apply_shore_biomes.py
(a control character replaced the start of the '// OCEANS: ...' comment).
Usage: python3 fix_shore_biomes.py [project_root]"""
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
bad = "\x02, sand and gravel on its floor."
good = "    // OCEANS: sand beaches around the sea, sand and gravel on its floor."
fixed = 0
for path in root.rglob("World.cpp"):
    if ".before_" in path.name or "build" in path.relative_to(root).parts[0]:
        continue
    text = path.read_text(encoding="utf-8")
    if bad in text:
        path.write_text(text.replace(bad, good), encoding="utf-8")
        print("repaired", path)
        fixed += 1
if not fixed:
    print("nothing to repair (World.cpp has no damaged line)")
