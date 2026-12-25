#!/usr/bin/env python3
"""REDSTONE_TRIDENT_SLOWMO (debug): a thrown trident flies in slow motion so you can screenshot it.
  python3 apply_trident_slowmo.py             -> flight at 10 % speed (default)
  python3 apply_trident_slowmo.py --factor 0.05   -> even slower (re-run to change it)
  python3 apply_trident_slowmo.py --remove    -> back to normal speed
Only Arrow.cpp changes (one line at the top of Arrow::update, tridents only). Rebuild with cbuild.
Backup: Arrow.cpp.before_slowmo (created once). Add --dry-run to only check."""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_TRIDENT_SLOWMO"
DRY = "--dry-run" in sys.argv
REMOVE = "--remove" in sys.argv
factor = 0.1
if "--factor" in sys.argv:
    try:
        factor = float(sys.argv[sys.argv.index("--factor") + 1])
    except (IndexError, ValueError):
        print(f"{MARK}: nothing changed. --factor needs a number, e.g. --factor 0.05")
        sys.exit(1)
if not 0.01 <= factor <= 1.0:
    print(f"{MARK}: nothing changed. --factor must be between 0.01 and 1.0")
    sys.exit(1)

hits = [p for p in (Path.cwd() / "src").rglob("Arrow.cpp") if ".before" not in p.name]
if len(hits) != 1:
    print(f"{MARK}: nothing changed. Arrow.cpp found {len(hits)} times under src/ (expected 1). Run from the project root.")
    sys.exit(1)
p = hits[0]
t = p.read_text(encoding="utf-8")
line_re = re.compile(r"^[ \t]*if \(trident\) deltaTime \*= [0-9.]+f; // " + MARK + r"\n", re.M)

if REMOVE:
    if not line_re.search(t):
        print(f"{MARK}: nothing to remove.")
        sys.exit(0)
    new = line_re.sub("", t)
else:
    if "isTrident" not in (p.parent / "Arrow.hpp").read_text(encoding="utf-8"):
        print(f"{MARK}: nothing changed. run apply_drowned_trident.py first.")
        sys.exit(1)
    anchor = "void Arrow::update(World& world, Vec3 playerPosition, float deltaTime) {\n"
    if t.count(anchor) != 1:
        print(f"{MARK}: nothing changed. anchor 'Arrow::update' found {t.count(anchor)} times (expected 1).")
        sys.exit(1)
    line = f"    if (trident) deltaTime *= {factor:g}f; // {MARK}\n"
    new = line_re.sub("", t).replace(anchor, anchor + line)

if DRY:
    print(f"{MARK}: dry-run OK.")
    sys.exit(0)
backup = p.parent / (p.name + ".before_slowmo")
if not backup.exists():
    backup.write_text(t, encoding="utf-8")
p.write_text(new, encoding="utf-8")
print(f"{MARK}: {'removed' if REMOVE else f'done (factor {factor:g})'}. Next: cbuild")
