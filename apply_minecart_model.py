#!/usr/bin/env python3
"""Minecart model with the vanilla shape: 20x16x2 floor and four 16x8x2 walls.

Run from the project root:  python3 apply_minecart_model.py          (apply)
                            python3 apply_minecart_model.py --undo   (restore)
"""
import re
import shutil
import sys
from pathlib import Path

found = list(Path("src").rglob("Minecart.cpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/.../Minecart.cpp not found).")
path = found[0]
backup = Path(str(path) + ".before_minecart_model")
# the two minecart fixes share the file: undo them in reverse order of applying
if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

text = path.read_text(encoding="utf-8")
if "MINECART_MODEL" in text:
    sys.exit("Already applied.")

PARTS = """    // MINECART_MODEL: floor (laid flat in draw) and four walls; +Z is the driving direction.
    // Part order: floor, front, back, right (+X), left (-X).
    return {part({0, 2, 0}, {-10, -8, -1}, {10, 8, 1}, 0, 10),
            part({0, 7, 9}, {-8, -4, -1}, {8, 4, 1}, 0, 0),
            part({0, 7, -9}, {-8, -4, -1}, {8, 4, 1}, 0, 0),
            part({7, 7, 0}, {-8, -4, -1}, {8, 4, 1}, 0, 0),
            part({-7, 7, 0}, {-8, -4, -1}, {8, 4, 1}, 0, 0)};
"""
DRAW = """    // MINECART_MODEL: the floor is pitched flat; the yaw turns every part into place.
    constexpr std::array<float, 5> angles{90.0f, 0.0f, 0.0f, 0.0f, 0.0f};
    constexpr std::array<float, 5> turns{90.0f, 0.0f, 180.0f, 90.0f, -90.0f};
    skin->draw(shaderProgram, position, yaw, angles.data(), angles.size(), 0.0f, 0.0f,
               turns.data());
"""
text, a = re.subn(r"    // Four low metal walls[^\n]*\n    return \{part.*?\};\n",
                  lambda _: PARTS, text, flags=re.S)
text, b = re.subn(r"    constexpr std::array<float, 5> angles\{\};\n    skin->draw\(.*?\);\n",
                  lambda _: DRAW, text, flags=re.S)
if a != 1 or b != 1:
    sys.exit("Code not found. Nothing was changed.")
shutil.copy2(path, backup)
path.write_text(text, encoding="utf-8")
print("patched", path)
