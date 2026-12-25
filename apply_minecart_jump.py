#!/usr/bin/env python3
"""Minecart off the rails: no more one-block hop, and it stops at walls.

Run from the project root:  python3 apply_minecart_jump.py          (apply)
                            python3 apply_minecart_jump.py --undo   (restore)
"""
import re
import shutil
import sys
from pathlib import Path

found = list(Path("src").rglob("Minecart.cpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/.../Minecart.cpp not found).")
path = found[0]
backup = Path(str(path) + ".before_minecart_jump")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

text = path.read_text(encoding="utf-8")
if "MINECART_JUMP" in text:
    sys.exit("Already applied.")

# everything from the fall to the "return;" of the off-rail branch
pattern = re.compile(r"            velocity\.y -= 18\.0f \* dt;\n.*?\n            return;\n", re.S)
new = """            // MINECART_JUMP: move sideways first (stop at a wall), then fall.
            const float nextX = position.x + velocity.x * dt;
            const float nextZ = position.z + velocity.z * dt;
            if (world.isSolidAtBlock(static_cast<int>(std::floor(nextX)),
                                     static_cast<int>(std::floor(position.y + 0.01f)),
                                     static_cast<int>(std::floor(nextZ)))) {
                velocity.x = 0.0f;
                velocity.z = 0.0f;
            } else {
                position.x = nextX;
                position.z = nextZ;
            }
            velocity.y -= 18.0f * dt;
            position.y += velocity.y * dt;
            const int cell = static_cast<int>(std::floor(position.y));
            if (world.isSolidAtBlock(static_cast<int>(std::floor(position.x)), cell,
                                     static_cast<int>(std::floor(position.z)))) {
                position.y = static_cast<float>(cell) + 1.0f;
                velocity.y = 0.0f;
                const float friction = std::pow(0.05f, dt);
                velocity.x *= friction;
                velocity.z *= friction;
            }
            return;
"""
text, count = pattern.subn(lambda _: new, text)
if count != 1:
    sys.exit("Code not found. Nothing was changed.")
shutil.copy2(path, backup)
path.write_text(text, encoding="utf-8")
print("patched", path)
