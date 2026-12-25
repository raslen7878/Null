#!/usr/bin/env python3
"""REDSTONE_HUSK_HUNGER: a Husk's hit also gives the player Hunger (14 s, like vanilla on Normal).
Zombie.hpp gets `bool isHusk() const`; main.cpp checks it where the zombie attack lands.
Run from the project root:  python3 apply_husk_hunger.py [--dry-run]
Backups: *.before_huskhunger. Writes nothing unless every anchor is found."""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_HUSK_HUNGER"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name):
    hits = [p for p in (Path.cwd() / "src").rglob(name) if ".before" not in p.name]
    if len(hits) != 1:
        die(f"{name} found {len(hits)} times under src/ (expected 1). Run from the project root.")
    return hits[0]


hpp, main = find("Zombie.hpp"), find("main.cpp")
h, m = hpp.read_text(encoding="utf-8"), main.read_text(encoding="utf-8")
if MARK in h or MARK in m:
    print(f"{MARK}: already applied.")
    sys.exit(0)

a = "    void updateSunExposure(const World& world, bool daytime, float deltaTime);\n"
if h.count(a) != 1:
    die(f"anchor 'updateSunExposure' found {h.count(a)} times in Zombie.hpp (expected 1).")
h2 = h.replace(a, a + f"    bool isHusk() const {{ // {MARK}\n"
               "        return skin == ZombieModel::Skin::Husk;\n    }\n")

pat = (r"([ \t]*)if \(entity->mobType\(\) == MobType::Zombie &&\s*"
       r"static_cast<Zombie\*>\(entity\.get\(\)\)->attackPlayer\(player\.position\(\)\)\) \{\s*"
       r"hurtPlayerFrom\(entity->position, 3\.0f\);\n")
found = list(re.finditer(pat, m))
if len(found) != 1:
    die(f"anchor 'zombie attack' found {len(found)} times in main.cpp (expected 1).")
f = found[0]
i = f.group(1)
m2 = (m[:f.end()] +
      f"{i}    if (static_cast<Zombie*>(entity.get())->isHusk()) // {MARK}\n"
      f"{i}        statusEffects.add(EffectType::Hunger, 14.0f);\n" + m[f.end():])

if DRY:
    print(f"{MARK}: dry-run OK.")
    sys.exit(0)
for p, old, new in ((hpp, h, h2), (main, m, m2)):
    (p.parent / (p.name + ".before_huskhunger")).write_text(old, encoding="utf-8")
    p.write_text(new, encoding="utf-8")
print(f"{MARK}: done. Next: cbuild")
