#!/usr/bin/env python3
"""Minecart rocks from side to side when you hit it.

Needs apply_rail_icons.py first (it also adds the slope tilt).
Run from the project root:  python3 apply_minecart_wobble.py          (apply)
                            python3 apply_minecart_wobble.py --undo   (restore)
"""
import shutil
import sys
from pathlib import Path

SUFFIX = ".before_minecart_wobble"


def one(name):
    found = list(Path("src").rglob(name))
    if len(found) != 1:
        sys.exit(f"Run from the project root ({name} not found).")
    return found[0]


cpp, hpp = one("Minecart.cpp"), one("Minecart.hpp")

if "--undo" in sys.argv:
    for path in (cpp, hpp):
        backup = Path(str(path) + SUFFIX)
        if backup.is_file():
            shutil.move(backup, path)
            path.touch()
            print("restored", path)
    sys.exit()

text = {p: p.read_text(encoding="utf-8") for p in (cpp, hpp)}
if "slopePitch" not in text[cpp]:
    sys.exit("Apply apply_rail_icons.py first.")
if "MINECART_WOBBLE" in text[cpp]:
    sys.exit("Already applied.")

EDITS = [
    (hpp, "    float throttle{0.0f};\n",
     "    float throttle{0.0f};\n"
     "    float wobble{0.0f};       // MINECART_WOBBLE: seconds left\n"
     "    float wobbleSide{1.0f};   // every hit starts to the other side\n"),
    (cpp, "void Minecart::onHurt(bool died) {\n",
     "void Minecart::onHurt(bool died) {\n"
     "    wobble = 0.6f;   // MINECART_WOBBLE\n"
     "    wobbleSide = -wobbleSide;\n"),
    (cpp, "    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);\n",
     "    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);\n"
     "    wobble = std::max(0.0f, wobble - dt);\n"),
    (cpp, "    skin->draw(shaderProgram, position, yaw, angles.data(), angles.size(), 0.0f, 0.0f,\n",
     "    // MINECART_WOBBLE: a fast side to side roll that dies out.\n"
     "    const float roll = wobbleSide * 25.0f * wobble * std::sin((0.6f - wobble) * 30.0f);\n"
     "    skin->draw(shaderProgram, position, yaw, angles.data(), angles.size(), 0.0f, roll,\n"),
]

for path, old, new in EDITS:
    if text[path].count(old) != 1:
        sys.exit(f"{path}: code not found. Nothing was changed.")
    text[path] = text[path].replace(old, new)
for path, content in text.items():
    shutil.copy2(path, str(path) + SUFFIX)
    path.write_text(content, encoding="utf-8")
    print("patched", path)
