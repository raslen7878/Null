#!/usr/bin/env python3
"""REDSTONE_PORTAL_CORNERS: the 4x5 portal frame no longer needs its 4 corner blocks (like Minecraft),
and a failed ignition prints why. Edits src/BlockInteraction.cpp. --dry-run supported."""
import sys, shutil
from pathlib import Path
MARK = "REDSTONE_PORTAL_CORNERS"
p = Path("src/BlockInteraction.cpp")
if not p.exists():
    print(f"{MARK}: nothing changed. {p} not found (run from the project root)."); sys.exit(1)
t = p.read_text(encoding="utf-8")
if MARK in t:
    print(f"{MARK}: already applied."); sys.exit(0)
a = "                        const bool frame = w == 0 || w == 3 || h == 0 || h == 4;\n"
b = "        clicked != Block::Obsidian)\n        return false;\n\n    // Find a 4x5 perimeter"
for anchor in (a, b):
    if t.count(anchor) != 1:
        print(f"{MARK}: nothing changed. anchor {anchor[:50]!r} found {t.count(anchor)} times (expected 1)."); sys.exit(1)
t = t.replace(a, a + f"                        if ((w == 0 || w == 3) && (h == 0 || h == 4))\n                            continue; // {MARK}: corners are optional\n", 1)
t = t.replace(b, "        clicked != Block::Obsidian) {\n        std::cerr << \"[PORTAL] the clicked block is not obsidian\\n\"; // " + MARK +
              "\n        return false;\n    }\n\n    // Find a 4x5 perimeter", 1)
# a final diagnostic when no frame matched
c = "                return true;\n            }\n        }\n    }\n    return false;\n}\n\n// WOOD_SIGNS"
if t.count(c) != 1:
    print(f"{MARK}: nothing changed. end anchor found {t.count(c)} times (expected 1)."); sys.exit(1)
t = t.replace(c, c.replace("    return false;\n}", "    std::cerr << \"[PORTAL] no valid frame: needs obsidian 4 wide x 5 tall (corners optional), \"\n                 \"an empty 2x3 inside, click an obsidian frame block\\n\"; // " + MARK + "\n    return false;\n}"), 1)
if "#include <iostream>" not in t:
    t = t.replace("#include <cstdlib>\n", "#include <cstdlib>\n#include <iostream> // " + MARK + "\n", 1)
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK."); sys.exit(0)
shutil.copy2(p, str(p) + ".before_portal_corners")
p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. cbuild.")
