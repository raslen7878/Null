#!/usr/bin/env python3
"""FIX_ROWS: fixes "static assertion failed: Mangrove texture tiles exceed the block atlas".

It counts the entries of enum class TextureTile (Chunk.hpp) and raises BlockRows in
TextureAtlasLayout.hpp so that all of them fit (6 columns). It also makes sure you start every
game with a saddle in the inventory (main.cpp, next to the other starter / kit items).

Idempotent (marker FIX_ROWS). Backups <file>.before_fix_rows. --dry-run only reports.
Run from the project root, then: cmake --build build
"""
import math
import re
import sys
from pathlib import Path

MARK = "FIX_ROWS"
BACKUP = ".before_fix_rows"

SADDLE_ANCHOR = ("                                      CraftItem::RawCopper, CraftItem::RawGold}) {\n"
                 "            const int missing = Inventory::MaximumStackSize - inventory.count(item);\n"
                 "            if (missing > 0) inventory.add(item, missing);\n        }\n")
SADDLE_NEW = SADDLE_ANCHOR + ("        // FIX_ROWS: always carry one saddle (nautilus / horse tests).\n"
                              "        if (inventory.count(CraftItem::Saddle) < 1) inventory.add(CraftItem::Saddle, 1);\n")


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "main.cpp").exists():
            return c
    sys.exit("src/main.cpp not found - run this from the project root.")


def one(root, name):
    hits = [h for h in (root / "src").rglob(name) if "build" not in h.parts]
    if len(hits) != 1:
        sys.exit(f"{MARK}: nothing changed. {name}: {len(hits)} candidates found (expected 1).")
    return hits[0]


def count_tiles(text):
    m = re.search(r"enum class TextureTile\s*:\s*int\s*\{(.*?)\n\};", text, re.S)
    if m is None:
        sys.exit(f"{MARK}: nothing changed. enum class TextureTile not found in Chunk.hpp.")
    body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    names = [e.strip() for e in body.split(",") if e.strip()]
    if any("=" in n for n in names):
        sys.exit(f"{MARK}: nothing changed. TextureTile has explicit values; send me Chunk.hpp.")
    if names and names[-1] in ("Count", "TileCount"):
        names = names[:-1]
    return len(names), names


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    chunk = one(root, "Chunk.hpp")
    layout = one(root, "TextureAtlasLayout.hpp")
    mainp = root / "src" / "main.cpp"
    total, names = count_tiles(chunk.read_text(encoding="utf-8"))
    ltext = layout.read_text(encoding="utf-8")
    cols = re.search(r"constexpr int BlockColumns = (\d+);", ltext)
    rows = re.search(r"constexpr int BlockRows = (\d+);", ltext)
    if cols is None or rows is None:
        sys.exit(f"{MARK}: nothing changed. BlockColumns / BlockRows not found in {layout.name}.")
    need = math.ceil(total / int(cols.group(1)))
    print(f"  TextureTile has {total} entries -> needs {need} rows (BlockRows is {rows.group(1)}).")
    plan = []
    if int(rows.group(1)) < need:
        plan.append((layout, ltext, ltext.replace(
            rows.group(0), f"constexpr int BlockRows = {need};   // {MARK} (was {rows.group(1)})", 1)))
    mtext = mainp.read_text(encoding="utf-8")
    if MARK in mtext:
        print("  src/main.cpp: saddle already added")
    elif mtext.count(SADDLE_ANCHOR) != 1:
        sys.exit(f"{MARK}: nothing changed. main.cpp: starter-kit anchor found "
                 f"{mtext.count(SADDLE_ANCHOR)} times (expected 1). Send me main.cpp.")
    else:
        plan.append((mainp, mtext, mtext.replace(SADDLE_ANCHOR, SADDLE_NEW, 1)))
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would change.")
        return
    for path, old, new in plan:
        bak = path.with_name(path.name + BACKUP)
        if not bak.exists():
            bak.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Rebuild: cmake --build build")


main()
