#!/usr/bin/env python3
"""REDSTONE_HUSK_SUN: the Husk no longer burns in daylight (vanilla). Only Zombie.cpp changes.
Run from the project root:  python3 apply_husk_sun.py [--dry-run]
Backup: Zombie.cpp.before_husksun. Writes nothing unless the anchor is found."""
import sys
from pathlib import Path

MARK = "REDSTONE_HUSK_SUN"
DRY = "--dry-run" in sys.argv
hits = [p for p in (Path.cwd() / "src").rglob("Zombie.cpp") if ".before" not in p.name]
if len(hits) != 1:
    print(f"{MARK}: nothing changed. Zombie.cpp found {len(hits)} times under src/ (expected 1). Run from the project root.")
    sys.exit(1)
p = hits[0]
t = p.read_text(encoding="utf-8")
if MARK in t:
    print(f"{MARK}: already applied.")
    sys.exit(0)
anchor = "void Zombie::updateSunExposure(const World& world, bool daytime, float deltaTime) {\n"
if t.count(anchor) != 1:
    print(f"{MARK}: nothing changed. anchor 'updateSunExposure' found {t.count(anchor)} times (expected 1).")
    sys.exit(1)
new = t.replace(anchor, anchor +
    f"    if (skin == ZombieModel::Skin::Husk) {{ // {MARK}: husks do not burn in the sun\n"
    "        sunCheckTimer = 0.25f;\n"
    "        sunExposureTime = 0.0f;\n"
    "        return;\n"
    "    }\n")
if DRY:
    print(f"{MARK}: dry-run OK.")
    sys.exit(0)
(p.parent / (p.name + ".before_husksun")).write_text(t, encoding="utf-8")
p.write_text(new, encoding="utf-8")
print(f"{MARK}: done. Next: cbuild")
