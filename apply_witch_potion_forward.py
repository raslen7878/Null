#!/usr/bin/env python3
"""REDSTONE_WITCH_POTION_FWD: moves the potion in the witch's hand a bit forward (PotionZ).
Usage (project root):  python3 apply_witch_potion_forward.py [Z]   default Z = 10.5 (was 8.0)
Running it again with another number just sets that number.   Options: --dry-run"""
import re, shutil, sys
from pathlib import Path

DRY = "--dry-run" in sys.argv
args = [a for a in sys.argv[1:] if not a.startswith("--")]
z = float(args[0]) if args else 10.5
hits = list(Path(".").glob("src/**/witch/WitchModel.cpp"))
if len(hits) != 1:
    print(f"REDSTONE_WITCH_POTION_FWD: nothing changed. expected one witch/WitchModel.cpp, found {len(hits)} (run from the project root).")
    sys.exit(1)
p = hits[0]
t = p.read_text()
pat = re.compile(r"(constexpr float PotionZ\s*=\s*)(-?[0-9.]+)(f?;)")
m = pat.findall(t)
if len(m) != 1:
    print(f"REDSTONE_WITCH_POTION_FWD: nothing changed. 'PotionZ' found {len(m)} times (apply_witch_potion.py first?).")
    sys.exit(1)
old = m[0][1]
if float(old) == z:
    print(f"REDSTONE_WITCH_POTION_FWD: PotionZ is already {z}.")
    sys.exit(0)
if DRY:
    print(f"[dry-run] PotionZ {old} -> {z}")
    sys.exit(0)
if not Path(str(p) + ".before_fwd").exists():
    shutil.copy(p, str(p) + ".before_fwd")
p.write_text(pat.sub(lambda mm: f"{mm.group(1)}{z}f;", t))
print(f"REDSTONE_WITCH_POTION_FWD: PotionZ {old} -> {z} in {p}. Next: cbuild.")
