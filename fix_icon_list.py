#!/usr/bin/env python3
"""Fixes 'too many initializers for IconModel' in DroppedItems.cpp: the two REDSTONE_POISON_POTION
lines were inserted in the middle of the SplashHealingPotion entry; they go after it.

Run from the project root:  python3 fix_icon_list.py
"""
import sys
from pathlib import Path

found = list(Path("src").rglob("DroppedItems.cpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/DroppedItems.cpp not found).")
path = found[0]
text = path.read_text(encoding="utf-8")
BROKEN = (
    "            {CraftItem::SplashHealingPotion,\n"
    '            {CraftItem::PoisonPotion, {"poison_potion", "speed_potion"}},   // REDSTONE_POISON_POTION\n'
    '            {CraftItem::SplashPoisonPotion, {"splash_poison_potion", "splash_speed_potion"}},   // REDSTONE_POISON_POTION\n'
    '             {"splash_healing_potion", "splash_speed_potion"}}, // REDSTONE_SPLASH_ICONS\n')
FIXED = (
    "            {CraftItem::SplashHealingPotion,\n"
    '             {"splash_healing_potion", "splash_speed_potion"}}, // REDSTONE_SPLASH_ICONS\n'
    '            {CraftItem::PoisonPotion, {"poison_potion", "speed_potion"}},   // REDSTONE_POISON_POTION\n'
    '            {CraftItem::SplashPoisonPotion, {"splash_poison_potion", "splash_speed_potion"}},   // REDSTONE_POISON_POTION\n')
if text.count(BROKEN) != 1:
    sys.exit("The broken block was not found as expected. Nothing was changed.")
path.write_text(text.replace(BROKEN, FIXED), encoding="utf-8")
print("fixed", path)
