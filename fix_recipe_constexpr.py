#!/usr/bin/env python3
"""RECIPE_CONSTEXPR: fixes "call to non-constexpr function redstone::noteBlockBlock" in src/Crafting.cpp.
The recipe table is constexpr, so every redstone:: helper that Crafting.cpp calls must be constexpr.
Finds the redstone:: helpers called in Crafting.cpp that return Block and are declared `inline Block name(` in
src/redstone/BlockStates.hpp, and makes them `inline constexpr Block name(`. Nothing else changes.
Run from the project root. --dry-run supported. Idempotent. Backup BlockStates.hpp.before_recipe_constexpr"""
import re
import sys
from pathlib import Path

MARK = "RECIPE_CONSTEXPR"
DRY = "--dry-run" in sys.argv


def find(name, folder):
    hits = [h for h in Path.cwd().rglob(name) if h.parent.name == folder and ".before" not in h.name
            and not any(p.startswith("build") for p in h.parts)]
    if len(hits) != 1:
        sys.exit(f"{MARK}: nothing changed. {name}: {len(hits)} candidates - run from the project root.")
    return hits[0]


crafting = find("Crafting.cpp", "src")
states = find("BlockStates.hpp", "redstone")
names = sorted(set(re.findall(r"redstone::(\w+)\(", crafting.read_text(encoding="utf-8"))))
t = states.read_text(encoding="utf-8")
changed = []
for n in names:
    old = re.compile(r"(?m)^inline Block " + re.escape(n) + r"\(")
    if old.search(t):
        t = old.sub(f"inline constexpr Block {n}(", t, count=1)
        changed.append(n)
if not changed:
    print(f"{MARK}: nothing to change (helpers used in Crafting.cpp: {', '.join(names) or 'none'}).")
    sys.exit(0)
print(f"{'would make constexpr' if DRY else 'made constexpr'}: {', '.join(changed)}")
if not DRY:
    bk = states.with_name(states.name + ".before_recipe_constexpr")
    if not bk.exists():
        bk.write_bytes(states.read_bytes())
    states.write_text(t, encoding="utf-8")
