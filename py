#!/usr/bin/env python3
"""fix_chunk_stray_newline.py - removes lines that are only a literal \\n in Chunk.cpp.
Run from the project root. Backup: Chunk.cpp.before_stray_fix"""
import shutil
import sys
from pathlib import Path

path = Path("src/Chunk.cpp")
if not path.exists():
    sys.exit("src/Chunk.cpp not found - run this from the project root")

lines = path.read_text(encoding="utf-8").split("\n")
bad = [i for i, line in enumerate(lines) if line.strip() == "\\n"]
if not bad:
    sys.exit("No stray \\n line found; nothing changed.")

shutil.copy2(path, str(path) + ".before_stray_fix")
for i in bad:
    print("Removing line %d: %r" % (i + 1, lines[i]))
lines = [line for i, line in enumerate(lines) if i not in set(bad)]
path.write_text("\n".join(lines), encoding="utf-8")
print("Done. Rebuild: cmake --build build -j")

