#!/usr/bin/env python3
"""STARTER_BLACKSTONE: trims the starter kit in src/main.cpp and gives you Blackstone (+ Netherrack) for testing.
 * Removes the starter lines listed in REMOVE below (edit the list to taste, then run).
 * Adds a top-up block (like the pufferfish one): you always have at least 32 Blackstone and 16 Netherrack,
   also in existing worlds.
Run from the project root. Options: --dry-run. Idempotent (marker STARTER_BLACKSTONE), backup main.cpp.before_starter_blackstone."""
import re
import sys
from pathlib import Path

MARK = "STARTER_BLACKSTONE"
# Items whose `inventory.add(...)` starter line is removed (name as written in main.cpp):
REMOVE = ["Block::Terracotta", "Block::CopperBlock", "Block::CutCopperBlock", "Block::CartographyTable",
          "CraftItem::Paper", "CraftItem::MelonSlice", "CraftItem::Wheat", "CraftItem::Potato",
          "CraftItem::PoisonousPotato", "CraftItem::RabbitFoot", "CraftItem::Carrot",
          "CraftItem::MagmaCream", "CraftItem::NetherWart", "CraftItem::BrewingStand"]
TOPUP_BLOCKS = [("Blackstone", 32), ("Netherrack", 16)]

p = Path.cwd() / "src" / "main.cpp"
if not p.exists():
    sys.exit(f"{MARK}: src/main.cpp not found - run from the project root. Nothing changed.")
t = p.read_text(encoding="utf-8")
if MARK in t:
    sys.exit(f"{MARK}: already applied.")

removed = []
for name in REMOVE:
    pattern = re.compile(r"^[ \t]*if \(inventory\.add\(" + re.escape(name) + r", \d+\) != 0\) starterItemsReady = false;[^\n]*\n",
                         re.M)
    t, n = pattern.subn("", t)
    if n:
        removed.append(name)

anchor = "    // PLAYER_BOW / STARTER_BOW"
if t.count(anchor) != 1:
    sys.exit(f"{MARK}: anchor {anchor!r} found {t.count(anchor)} times (expected 1). Nothing changed. Send me main.cpp.")
lines = "".join(f"    if (inventory.count(Block::{b}) < {n}) inventory.add(Block::{b}, {n} - inventory.count(Block::{b}));\n"
                for b, n in TOPUP_BLOCKS)
t = t.replace(anchor, f"    // {MARK}: test blocks for the Nether (top-up, never piles up; remove when done).\n    {{\n{lines}    }}\n" + anchor, 1)

if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK. Would remove: {removed}")
    sys.exit(0)
b = p.with_name("main.cpp.before_starter_blackstone")
if not b.exists():
    b.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
p.write_text(t, encoding="utf-8")
print(f"{MARK}: removed starter lines for: {removed}")
print(f"{MARK}: done. Rebuild: cbuild")
