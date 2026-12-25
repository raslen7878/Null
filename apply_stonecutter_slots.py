#!/usr/bin/env python3
"""apply_stonecutter_slots.py  (STONECUTTER_SLOTS)

Puts the stonecutter's input and output items exactly where Minecraft puts them. Measured on
gui/stonecutter.png (panel at 0,0):
  input slot box   (19, 32) 18x18  -> item at (20, 33)   (the code had y = 31: one pixel too high)
  output slot      the big 26x26 frame at (138, 28), its item at (143, 33), i.e. the slot box
                   at (142, 32). The code had x = 138, y = 31: the item sat 4 pixels to the left
                   of the middle of the frame and 1 pixel too high.
The mouse hit-test and the highlight use the same rectangles, so they move with the items.

Usage: python3 apply_stonecutter_slots.py [project_root]      Backup: InventoryUI.cpp.before_stonecutter_slots
"""
import re
import sys
from pathlib import Path

TAG = "STONECUTTER_SLOTS"
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
hits = [p for p in ROOT.rglob("InventoryUI.cpp")
        if ".before_" not in p.name and ".backup" not in p.name
        and not any(part.startswith("build") for part in p.relative_to(ROOT).parts)
        and "stonecutterSlotRect" in p.read_text(encoding="utf-8", errors="ignore")]
if len(hits) != 1:
    sys.exit(f"InventoryUI.cpp (with stonecutterSlotRect): expected 1 file, found {len(hits)}")
path = hits[0]
text = path.read_text(encoding="utf-8")
if TAG in text:
    print("already patched")
    sys.exit(0)
text, n1 = re.subn(r"case 0: return guiRect\(layout, 19\.0f, 31\.0f, 18\.0f, 18\.0f\);( *)// input",
                   lambda m: "case 0: return guiRect(layout, 19.0f, 32.0f, 18.0f, 18.0f);   // input   " + TAG, text, count=1)
text, n2 = re.subn(r"case 1: return guiRect\(layout, 138\.0f, 31\.0f, 18\.0f, 18\.0f\);( *)// output",
                   lambda m: "case 1: return guiRect(layout, 142.0f, 32.0f, 18.0f, 18.0f);  // output (item at 143, 33)", text, count=1)
if n1 != 1 or n2 != 1:
    sys.exit("ERROR: the input/output rectangle lines were not found (is the stonecutter grid patch applied? "
             "the lines must read: case 0: return guiRect(layout, 19.0f, 31.0f, ...); // input)")
backup = path.with_name(path.name + ".before_stonecutter_slots")
if not backup.exists():
    backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
path.write_text(text, encoding="utf-8")
print("InventoryUI.cpp: patched (input 19,32; output 142,32)")
