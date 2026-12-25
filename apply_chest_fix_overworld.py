#!/usr/bin/env python3
"""apply_chest_fix_overworld.py - the overworld chest front uses the real front of normal.png.

    python3 apply_chest_fix_overworld.py

assets/textures/generate_atlas.py cut the chest front from column x=14 of entity/chest/normal.png,
which is the plain BACK of the chest. The real front (with the latch notch baked in) is at x=42.
Patches only that line (backup: generate_atlas.py.before_chest_fix). Then regenerate the atlas /
rebuild as usual.
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "assets").is_dir() else ROOT.parent
target = ROOT / "assets" / "textures" / "generate_atlas.py"

OLD = 'lid_x, body_x = (14, 14) if part == "chest_front" else (0, 0)'
NEW = 'lid_x, body_x = (42, 42) if part == "chest_front" else (0, 0)   # 42 = front, 0 = side'

text = target.read_text(encoding="utf-8")
if OLD not in text:
    raise SystemExit("line not found (already patched?)")
backup = target.with_name(target.name + ".before_chest_fix")
if not backup.exists():
    shutil.copy2(target, backup)
target.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
print(f"patched {target} (backup: {backup.name})")
