#!/usr/bin/env python3
"""apply_end_ladders_revert.py - puts the ladders back the way the structure files have them.

    python3 apply_end_ladders_revert.py

Sets LadderFacingFix to 0 in end/EndCity.cpp (the half turn made them hang away from the wall).
Backup: EndCity.cpp.before_end_ladders_revert
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
path = ROOT / "end" / "EndCity.cpp"

text = path.read_text(encoding="utf-8")
OLD = "constexpr int LadderFacingFix = 1;"
if OLD not in text:
    raise SystemExit("LadderFacingFix = 1 not found (already 0, or the fix was never applied)")
backup = path.with_name(path.name + ".before_end_ladders_revert")
if not backup.exists():
    shutil.copy2(path, backup)
path.write_text(text.replace(OLD, "constexpr int LadderFacingFix = 0;", 1), encoding="utf-8")
print(f"patched {path}")
