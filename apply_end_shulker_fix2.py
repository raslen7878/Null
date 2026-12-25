#!/usr/bin/env python3
"""apply_end_shulker_fix2.py - the inside of an open shulker flickered (a hatch pattern).

    python3 apply_end_shulker_fix2.py

The back of the shell lay exactly on the wall it sticks to, so the two faces fought over the same
pixels (z-fighting). The shell now stands 0.005 of a block in front of the wall. Patches
end/entities/mobs/hostile/shulker/Shulker.cpp (backup: Shulker.cpp.before_end_shulker_fix2).
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
path = ROOT / "end" / "entities" / "mobs" / "hostile" / "shulker" / "Shulker.cpp"

OLD = '    const Vec3 anchor{cellCentre.x + d.x * 0.5f, cellCentre.y + d.y * 0.5f, cellCentre.z + d.z * 0.5f};\n'
NEW = '    // 0.495, not 0.5: the shell stands a hair in front of the wall, so its back face does not flicker with it.\n    const Vec3 anchor{cellCentre.x + d.x * 0.495f, cellCentre.y + d.y * 0.495f, cellCentre.z + d.z * 0.495f};\n'

text = path.read_text(encoding="utf-8")
if "0.495f" in text:
    raise SystemExit("already patched")
if text.count(OLD) != 1:
    raise SystemExit("shulkerRootPose line not found (run apply_end_shulker.py first)")
backup = path.with_name(path.name + ".before_end_shulker_fix2")
if not backup.exists():
    shutil.copy2(path, backup)
path.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
print(f"patched {path}")
