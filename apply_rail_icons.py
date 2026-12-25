#!/usr/bin/env python3
"""Rails in the inventory (block atlas icon) and a minecart that tilts on slopes.

Needs apply_minecart_model.py first.
Run from the project root:  python3 apply_rail_icons.py          (apply)
                            python3 apply_rail_icons.py --undo   (restore)
"""
import re
import shutil
import sys
from pathlib import Path

SUFFIX = ".before_rail_icons"


def one(name):
    found = list(Path("src").rglob(name))
    if len(found) != 1:
        sys.exit(f"Run from the project root ({name} not found).")
    return found[0]


ui, cpp, hpp = one("InventoryUI.cpp"), one("Minecart.cpp"), one("Minecart.hpp")
files = (ui, cpp, hpp)

if "--undo" in sys.argv:
    for path in files:
        backup = Path(str(path) + SUFFIX)
        if backup.is_file():
            shutil.move(backup, path)
            path.touch()
            print("restored", path)
    sys.exit()

text = {p: p.read_text(encoding="utf-8") for p in files}
if any("RAIL_ICON_FIX" in t for t in text.values()):
    sys.exit("Already applied.")


def patch(path, pattern, new):
    text[path], count = re.subn(pattern, new, text[path], flags=re.S)
    if count != 1:
        sys.exit(f"{path}: code not found. Nothing was changed.")


patch(ui, r"(// RAILS: thin texture icon.*?)addQuad\(x, y,", r"\1appendQuad(blockVertices, x, y,"
      )
patch(ui, r"(// RAILS: thin texture icon)", r"\1 (RAIL_ICON_FIX: block atlas)")
patch(hpp, r"(    float throttle\{0\.0f\};\n)", r"\1    float slopePitch{0.0f}; // RAIL_ICON_FIX\n")
patch(cpp, r"(    velocity\.y = 0\.0f;\n    const int shape = railShape\(track\);\n)",
      r"\1    slopePitch = 0.0f;\n")
patch(cpp, r"(    yaw = std::atan2\(dx, dz\) \* 57\.2957795f;\n\}\n\nvoid Minecart::draw)",
      "    // RAIL_ICON_FIX: 45 degrees on slopes (negative = nose up).\n"
      "    const float rise = shape == 2 ? dx : shape == 3 ? -dx\n"
      "                       : shape == 4 ? -dz : shape == 5 ? dz : 0.0f;\n"
      "    slopePitch = -45.0f * rise;\n" + r"\1")
patch(cpp, r"            velocity\.y -= 18\.0f \* dt;\n",
      "            slopePitch = 0.0f;\n            velocity.y -= 18.0f * dt;\n")
patch(cpp, r"turns\.data\(\)\);", "turns.data(), nullptr, slopePitch);")

for path in files:
    shutil.copy2(path, str(path) + SUFFIX)
    path.write_text(text[path], encoding="utf-8")
    print("patched", path)
