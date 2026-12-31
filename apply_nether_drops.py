#!/usr/bin/env python3
"""Adds the missing Nether blocks to the drop table in src/NetherDrops.hpp.

Usage (from the project root):  python3 apply_nether_drops.py
Safe to run twice. Backup: src/NetherDrops.hpp.dropsbak
"""
import re
import shutil
import sys
from pathlib import Path

# (nether block, overworld block that drops and can be placed back)
ROWS = [
    ("SoulSoil", "SoulSoil"),
    ("NetherBricks", "NetherBricks"),
    ("Shroomlight", "Shroomlight"),
    ("WarpedWartBlock", "WarpedWartBlock"),
    ("NetherWartBlock", "NetherWartBlock"),
    ("WarpedNylium", "Netherrack"),   # like Minecraft: nylium drops netherrack
    ("CrimsonNylium", "Netherrack"),
]


def main():
    path = Path("src/NetherDrops.hpp")
    if not path.is_file():
        sys.exit("src/NetherDrops.hpp not found: run the script from the project root.")
    text = path.read_text(encoding="utf-8")
    missing = [(n, b) for n, b in ROWS
               if not re.search(r"\{\s*nether::Block::%s\s*," % n, text)]
    if not missing:
        print("Already applied, nothing to do.")
        return
    anchor = re.search(r"^[ \t]*// --- add your blocks above this line ---", text, re.MULTILINE)
    if anchor is None:
        sys.exit("The '// --- add your blocks above this line ---' comment was not found. "
                 "Nothing changed.")
    lines = "".join(
        f"        {{nether::Block::{n}, Block::{b}, CraftItem::None, 1}},\n" for n, b in missing)
    shutil.copy2(path, path.with_name(path.name + ".dropsbak"))
    path.write_text(text[:anchor.start()] + lines + text[anchor.start():], encoding="utf-8")
    print(f"Done: added {len(missing)} blocks to {path}")


if __name__ == "__main__":
    main()
