#!/usr/bin/env python3
"""Beetroot and beetroot seeds icons in the player's hand. Needs apply_beetroot_seeds.py first.

Run from the project root:  python3 apply_beetroot_hand.py          (apply)
                            python3 apply_beetroot_hand.py --undo   (remove)
"""
import sys
from pathlib import Path

HAND = Path("src/HandRenderer.hpp")
INVENTORY = Path("src/Inventory.hpp")
ANCHOR = "case CraftItem::SweetBerries: return static_cast<int>(UiTextureTile::SweetBerries);"
NEW = ("case CraftItem::Beetroot: return 311;        // BEETROOT_HAND\n"
       "            case CraftItem::BeetrootSeeds: return 312;   // BEETROOT_HAND\n"
       "            ")

if not HAND.is_file() or not INVENTORY.is_file():
    sys.exit("Run from the project root.")
text = HAND.read_text(encoding="utf-8")

if "--undo" in sys.argv:
    text = text.replace(NEW, "")
else:
    if "BeetrootSeeds" not in INVENTORY.read_text(encoding="utf-8"):
        sys.exit("Apply apply_beetroot_seeds.py first.")
    if "BEETROOT_HAND" in text:
        sys.exit("Already applied.")
    if text.count(ANCHOR) != 1:
        sys.exit("Anchor not found exactly once. Nothing was changed.")
    text = text.replace(ANCHOR, NEW + ANCHOR)

HAND.write_text(text, encoding="utf-8")
print("updated", HAND)
