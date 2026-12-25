#!/usr/bin/env python3
"""REDSTONE_WITCH_POTION_TUNE: sets the size / place / thickness of the potion in the witch's hand.
Usage (project root, after apply_witch_potion_v2.py):
  python3 apply_witch_potion_tune.py [--size S] [--x X] [--y Y] [--z Z] [--layers N]
  defaults: --size 0.5 --x 0 --y 18.5 --z 7.5 --layers 2
  size   = skin pixels per icon pixel (bigger = bigger bottle; 0.5 = about 8 px tall)
  x      = left/right (negative = her right)     y = height (feet = 0, hands ~ 17-19)
  z      = forward from the body (body front is 3, the nose tip 6)
  layers = cubes deep (1 flat ... 3 thick)
Run it again with other numbers to change them (only the numbers you pass change).   Options: --dry-run"""
import re, shutil, sys
from pathlib import Path

MARK = "REDSTONE_WITCH_POTION_TUNE"
argv = sys.argv[1:]
DRY = "--dry-run" in argv
opts = {}
i = 0
while i < len(argv):
    a = argv[i]
    if a in ("--size", "--x", "--y", "--z", "--layers"):
        try:
            opts[a[2:]] = float(argv[i + 1])
        except (IndexError, ValueError):
            print(f"{MARK}: nothing changed. {a} needs a number.")
            sys.exit(1)
        i += 2
    else:
        i += 1
first_run = not opts
if first_run:
    opts = {"size": 0.5, "x": 0.0, "y": 18.5, "z": 7.5, "layers": 2}

hits = list(Path(".").glob("src/**/witch/WitchModel.cpp"))
if len(hits) != 1:
    print(f"{MARK}: nothing changed. expected one witch/WitchModel.cpp, found {len(hits)} (run from the project root).")
    sys.exit(1)
p = hits[0]
t = p.read_text()
if "REDSTONE_WITCH_POTION_V2" not in t:
    print(f"{MARK}: nothing changed. run apply_witch_potion_v2.py first.")
    sys.exit(1)

names = {"size": "PotionPixel", "x": "PotionX", "y": "PotionY", "z": "PotionZ"}
for key, const in names.items():
    if key in opts:
        pat = re.compile(rf"(constexpr float {const}\s*=\s*)(-?[0-9.]+)(f;)")
        if len(pat.findall(t)) != 1:
            print(f"{MARK}: nothing changed. '{const}' not found exactly once.")
            sys.exit(1)
        t = pat.sub(lambda m: f"{m.group(1)}{opts[key]}{m.group(3)}", t)
if "layers" in opts:
    n = int(opts["layers"])
    if not 1 <= n <= 4:
        print(f"{MARK}: nothing changed. --layers must be 1..4.")
        sys.exit(1)
    pat = re.compile(r"(constexpr int Layers\s*=\s*)(\d+)(;)")
    if len(pat.findall(t)) != 1:
        print(f"{MARK}: nothing changed. 'Layers' not found exactly once.")
        sys.exit(1)
    t = pat.sub(lambda m: f"{m.group(1)}{n}{m.group(3)}", t)

if DRY:
    print("[dry-run] would set", opts)
    sys.exit(0)
if not Path(str(p) + ".before_tune").exists():
    shutil.copy(p, str(p) + ".before_tune")
p.write_text(t)
print(f"{MARK}: set {opts} in {p}. Next: cbuild.")
