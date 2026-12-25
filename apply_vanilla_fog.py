#!/usr/bin/env python3
"""Fog like Minecraft's render-distance fog: it starts a tenth of the distance (at least 4 and at
most 64 blocks) before it ends, the same by day and by night. The end stays 6 blocks inside the
loaded world, so the edge of the world is still hidden. Underwater fog is not changed.

Run from the project root:  python3 apply_vanilla_fog.py          (apply)
                            python3 apply_vanilla_fog.py --undo   (restore)
"""
import re
import shutil
import sys
from pathlib import Path

found = list(Path("src").rglob("main.cpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/main.cpp not found).")
path = found[0]
backup = Path(str(path) + ".before_vanilla_fog")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

text = path.read_text(encoding="utf-8")
if "VANILLA_FOG" in text:
    sys.exit("Already applied.")
NEW = """            // VANILLA_FOG: like Minecraft's render-distance fog, the same day and night.
            const float fogEndPoint = renderDistance - 6.0f;
            const float fogSpan = std::clamp(renderDistance / 10.0f, 4.0f, 64.0f);
            const float fogNear = underwater ? 1.0f : fogEndPoint - fogSpan;
            const float fogFar = underwater ? 28.0f : fogEndPoint;
"""
pattern = re.compile(r"            // MORE_FOG:.*?const float fogFar = [^\n]*\n", re.S)
text, count = pattern.subn(lambda m: NEW, text)
if count != 1:
    sys.exit("The fog code was not found as expected (did you change it by hand?). Nothing was changed.")
shutil.copy2(path, backup)
path.write_text(text, encoding="utf-8")
print("patched", path)
