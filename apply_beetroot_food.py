#!/usr/bin/env python3
"""Makes beetroot edible (vanilla: 1 hunger, 1.2 saturation) and compostable (65%).

Run from the project root:  python3 apply_beetroot_food.py          (apply)
                            python3 apply_beetroot_food.py --undo   (remove these lines)
"""
import sys
from pathlib import Path

MARK = "   // BEETROOT_FOOD"
# (file, anchor, line added before the anchor)
EDITS = [
    ("src/SurvivalStats.cpp", "    case CraftItem::Carrot: return 3.6f;\n",
     "    case CraftItem::Beetroot: return 1.2f;"),
    ("src/SurvivalStats.cpp", "    case CraftItem::Carrot: return 3;\n",
     "    case CraftItem::Beetroot: return 1;"),
    ("src/BlockInteraction.cpp", "        case CraftItem::PoisonousPotato:\n            return 65;\n",
     "        case CraftItem::Beetroot:"),
]

names = sorted({name for name, _, _ in EDITS})
missing = [name for name in names if not Path(name).is_file()]
if missing:
    sys.exit("Run from the project root. Missing: " + ", ".join(missing))
text = {name: Path(name).read_text(encoding="utf-8") for name in names}

if "--undo" in sys.argv:
    for name, _, line in EDITS:
        text[name] = text[name].replace(line + MARK + "\n", "")
else:
    if any(MARK in t for t in text.values()):
        sys.exit("Already applied.")
    for name, anchor, line in EDITS:
        if text[name].count(anchor) != 1:
            sys.exit(f"{name}: anchor not found exactly once: {anchor!r}\nNothing was changed.")
        text[name] = text[name].replace(anchor, line + MARK + "\n" + anchor)

for name in names:
    Path(name).write_text(text[name], encoding="utf-8")
    print("updated", name)
