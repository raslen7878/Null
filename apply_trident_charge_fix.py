#!/usr/bin/env python3
"""REDSTONE_TRIDENT_CHARGE_FIX: HandRenderer::TridentCharge was private -> make it public.
Run from the project root after apply_trident_charge.py. --dry-run supported."""
import pathlib, re, sys
MARK = "REDSTONE_TRIDENT_CHARGE_FIX"
p = pathlib.Path("src/HandRenderer.hpp")
if not p.exists():
    print(f"{MARK}: nothing changed. {p} not found (run from the project root)."); sys.exit(1)
t = p.read_text(encoding="utf-8")
if MARK in t:
    print(f"{MARK}: already applied."); sys.exit(0)
pat = re.compile(r"^([ \t]*)static inline float TridentCharge\{0\.0f\};[^\n]*\n", re.M)
f = pat.findall(t)
if len(f) != 1:
    print(f"{MARK}: nothing changed. TridentCharge declaration found {len(f)} times (expected 1)."); sys.exit(1)
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry-run OK."); sys.exit(0)
(p.parent / (p.name + ".before_chargefix")).write_text(t, encoding="utf-8")
p.write_text(pat.sub(lambda m: f"public: // {MARK}\n{m.group(1)}static inline float TridentCharge{{0.0f}}; // 0..1\nprivate:\n", t, count=1), encoding="utf-8")
print(f"{MARK}: done. Next: cbuild")
