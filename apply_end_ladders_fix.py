#!/usr/bin/env python3
"""apply_end_ladders_fix.py - turns the End City ladders around (they hung on the wrong side).

    python3 apply_end_ladders_fix.py

end/EndCity.cpp now puts each ladder with `facing ^ LadderFacingFix`. The constant is 1 = turned
half a way round (+x <-> -x, +z <-> -z). If they are still wrong, change it in EndCity.cpp:
    1 = turn 180 degrees   2 = quarter turn one way   3 = quarter turn the other way
and rebuild. 0 = as the structure files say. Backup: EndCity.cpp.before_end_ladders_fix
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
path = ROOT / "end" / "EndCity.cpp"

text = path.read_text(encoding="utf-8")
if "LadderFacingFix" in text:
    raise SystemExit("already patched")
OLD_PUT = "builder.put(marker.x, marker.y, marker.z, ladderOf(marker.data));"
OLD_ANCHOR = "Block EndCity::pieceBlock("
if text.count(OLD_PUT) != 1 or text.count(OLD_ANCHOR) != 1:
    raise SystemExit("ladder code not found (run apply_end_ladders.py first)")
text = text.replace(OLD_PUT, "builder.put(marker.x, marker.y, marker.z, ladderOf(marker.data ^ LadderFacingFix));", 1)
text = text.replace(OLD_ANCHOR,
                    "// How the ladders of the structure files are turned: 0 as they are, 1 half a turn,\n"
                    "// 2 and 3 a quarter turn (xor with the facing).\n"
                    "constexpr int LadderFacingFix = 1;\n\n" + OLD_ANCHOR, 1)
backup = path.with_name(path.name + ".before_end_ladders_fix")
if not backup.exists():
    shutil.copy2(path, backup)
path.write_text(text, encoding="utf-8")
print(f"patched {path}")
