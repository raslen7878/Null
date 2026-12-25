#!/usr/bin/env python3
"""REDSTONE_TRIDENT_HAND_TUNE: pose of the trident in your hand (first person). Defaults = straight and lower.
  python3 apply_trident_hand_tune.py                 -> roll 0 (upright), lowered 6 px, scale 1
  python3 apply_trident_hand_tune.py --roll 10       -> tilt it a little (vanilla is 25)
  python3 apply_trident_hand_tune.py --y 9 --x -2    -> lower / move (units: sixteenths of a block;
                                                        x: + right, y: + up, z: + back toward you)
  python3 apply_trident_hand_tune.py --scale 0.8     -> smaller
Re-run with other numbers as often as you like, then cbuild. Needs apply_trident_hand.py first.
Backup: HandRenderer.hpp.before_handtune (created once)."""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_TRIDENT_HAND_TUNE"
DRY = "--dry-run" in sys.argv


def opt(name, default):
    if name in sys.argv:
        try:
            return float(sys.argv[sys.argv.index(name) + 1])
        except (IndexError, ValueError):
            print(f"{MARK}: nothing changed. {name} needs a number.")
            sys.exit(1)
    return default


roll, x, y, z, scale = opt("--roll", 0.0), opt("--x", -3.0), opt("--y", 11.0), opt("--z", 1.0), opt("--scale", 1.0)
if not 0.2 <= scale <= 2.0 or abs(roll) > 90 or max(abs(x), abs(y), abs(z)) > 60:
    print(f"{MARK}: nothing changed. values out of range (scale 0.2..2, roll -90..90, x/y/z within 60).")
    sys.exit(1)
hits = [p for p in (Path.cwd() / "src").rglob("HandRenderer.hpp") if ".before" not in p.name]
if len(hits) != 1:
    print(f"{MARK}: nothing changed. HandRenderer.hpp found {len(hits)} times under src/ (expected 1).")
    sys.exit(1)
p = hits[0]
t = p.read_text(encoding="utf-8")
if "REDSTONE_TRIDENT_HAND" not in t:
    print(f"{MARK}: nothing changed. run apply_trident_hand.py first.")
    sys.exit(1)
pat = re.compile(r"(call\.kind = Kind::Trident;\n)([ \t]*)call\.model = swingShift.*?;[^\n]*\n(?=[ \t]*appendHeldTrident)", re.S)
found = pat.findall(t)
if len(found) != 1:
    print(f"{MARK}: nothing changed. the trident pose block was found {len(found)} times (expected 1).")
    sys.exit(1)


def fmt(v):
    return f"{v:g}" + ("" if "." in f"{v:g}" else ".0") + "f"


def repl(m):
    i = m.group(2)
    return (m.group(1) +
            f"{i}call.model = swingShift * translationMatrix({{0.56f, -0.52f, -0.72f}}) * swingTurn *\n"
            f"{i}             translationMatrix({{{fmt(x)} / 16.0f, {fmt(y)} / 16.0f, {fmt(z)} / 16.0f}}) *\n"
            f"{i}             handRotationY(-90.0f) * handRotationZ({fmt(roll)}) *\n"
            f"{i}             handScale({fmt(scale)}, {fmt(scale)}, {fmt(scale)}); // {MARK}\n")


new = pat.sub(repl, t, count=1)
if DRY:
    print(f"{MARK}: dry-run OK (roll {roll:g}, x {x:g}, y {y:g}, z {z:g}, scale {scale:g}).")
    sys.exit(0)
backup = p.parent / (p.name + ".before_handtune")
if not backup.exists():
    backup.write_text(t, encoding="utf-8")
p.write_text(new, encoding="utf-8")
print(f"{MARK}: done (roll {roll:g}, x {x:g}, y {y:g}, z {z:g}, scale {scale:g}). Next: cbuild")
