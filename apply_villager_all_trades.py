#!/usr/bin/env python3
"""Copy the trade files of every profession into assets/data/villager_trade.
Run from the project root. Add --dry-run to only see the report."""
import json, re, shutil, sys
from pathlib import Path

SRC = Path("structers/data/minecraft/villager_trade")
DST = Path("assets/data/villager_trade")
HPP = Path("src/entities/mobs/passive/villager/VillagerTrades.hpp")
PROFESSIONS = ("armorer butcher cartographer cleric farmer fisherman fletcher "
               "leatherworker librarian mason shepherd toolsmith weaponsmith").split()

for p in (SRC, HPP):
    if not p.exists():
        sys.exit(f"ما لقيتش {p}: شغّل السكريبت من جذر المشروع")

# items the game knows: read from craftItemForId so both stay in sync
known = set(re.findall(r'\{"(\w+)",\s*CraftItem::', HPP.read_text(encoding="utf-8")))
armor = set(re.findall(r'\{"(\w+)",\s*ArmorType::', HPP.read_text(encoding="utf-8")))
known |= set(re.findall(r'\{"(\w+)",\s*Block::', HPP.read_text(encoding="utf-8")))
armor |= set(re.findall(r'\{"(\w+)",\s*ToolType::', HPP.read_text(encoding="utf-8")))

def problem(data):
    gift = data.get("gives", {}).get("id", "").removeprefix("minecraft:")
    if '"minecraft:enchant_' in json.dumps(data) and gift not in armor | {"bow", "enchanted_book"}:
        return "enchanted"
    for key in ("wants", "additional_wants", "gives"):
        stack = data.get(key)
        if stack is None:
            if key == "additional_wants":
                continue
            return f"missing {key}"
        item = stack.get("id", "").removeprefix("minecraft:")
        if "components" in stack or "functions" in stack:
            return f"components:{item}"
        if item not in known and not (key == "gives" and item in armor):
            return f"item:{item}"
    return None

dry = "--dry-run" in sys.argv
missing = {}
for prof in PROFESSIONS:
    counts = []
    for level in range(1, 6):
        ok = 0
        files = sorted((SRC / prof / str(level)).glob("*.json"))
        if prof in ("armorer", "toolsmith", "weaponsmith"):  # shared smith trades
            files += sorted((SRC / "smith" / str(level)).glob("*.json"))
        for f in files:
            if f.name.startswith("_"):
                continue
            why = problem(json.loads(f.read_text(encoding="utf-8")))
            if why:
                missing.setdefault(why, []).append(f"{prof}/{level}")
                continue
            ok += 1
            if not dry:
                out = DST / prof / str(level)
                out.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, out / f.name)
        counts.append(ok)
    print(f"{prof:14} " + "  ".join(f"L{i}={n}" for i, n in enumerate(counts, 1)))

print("\nتقايض متنحية (الأكثر تكرارا):")
for why, where in sorted(missing.items(), key=lambda kv: -len(kv[1])):
    print(f"  {len(where):3}  {why}")
