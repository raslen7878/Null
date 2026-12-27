#!/usr/bin/env python3
"""REDSTONE_NETHER_LINK: fixes 'undefined reference to MapSystem::captureBlockAtlas' when building
the standalone target mini_nether (adds an empty stub source to that target only).
Run from the project root. --dry-run supported."""
import sys, shutil
from pathlib import Path
MARK = "REDSTONE_NETHER_LINK"
cm = Path("nether/CMakeLists.txt")
stub = Path("nether/MapSystemStub.cpp")
if not cm.exists():
    print(f"{MARK}: nothing changed. nether/CMakeLists.txt not found (run from the project root)."); sys.exit(1)
t = cm.read_text(encoding="utf-8")
if MARK in t:
    print(f"{MARK}: already applied."); sys.exit(0)
a = '    "${CMAKE_CURRENT_SOURCE_DIR}/../src/TextureAtlas.cpp"\n)'
if t.count(a) != 1:
    print(f"{MARK}: nothing changed. anchor found {t.count(a)} times (expected 1)."); sys.exit(1)
t = t.replace(a, f'    "${{CMAKE_CURRENT_SOURCE_DIR}}/../src/TextureAtlas.cpp"\n    MapSystemStub.cpp # {MARK}\n)', 1)
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK."); sys.exit(0)
shutil.copy2(cm, str(cm) + ".before_nether_link")
cm.write_text(t, encoding="utf-8")
stub.write_text(f'''// {MARK}: the standalone Nether has no maps; the real MapSystem needs the whole overworld.
#include "MapSystem.hpp"

namespace MapSystem {{
void captureBlockAtlas(const unsigned char*, int, int) {{}}
}} // namespace MapSystem
''', encoding="utf-8")
print(f"{MARK}: done. Run: cd build && cmake .. && cbuild --target mini_nether -j2")
