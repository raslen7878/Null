#!/usr/bin/env python3
"""REDSTONE_FIX_BLOCK_SIZES: finds block textures the atlas rejects ("Could not add block texture").
The block atlas only takes 16x16 tiles; some of your files are bigger (e.g. 128x128) or missing.
Usage (project root):
  python3 apply_fix_block_sizes.py                 list every problem file, change nothing
  python3 apply_fix_block_sizes.py NAME [NAME...]  shrink these files to 16x16 (NAME with or without .png)
  python3 apply_fix_block_sizes.py --all           shrink every square file whose size is a multiple of 16
Backups go to assets/textures/blocks_backup_big/.   Options: --dry-run"""
import shutil, sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    print("REDSTONE_FIX_BLOCK_SIZES: nothing changed. Pillow is missing (pip install pillow).")
    sys.exit(1)

DRY = "--dry-run" in sys.argv
ALL = "--all" in sys.argv
names = [a for a in sys.argv[1:] if not a.startswith("--")]
blocks = Path("assets/textures/blocks")
backup = Path("assets/textures/blocks_backup_big")
if not blocks.is_dir():
    print("REDSTONE_FIX_BLOCK_SIZES: nothing changed. assets/textures/blocks not found (run from the project root).")
    sys.exit(1)

def size_of(p):
    try:
        with Image.open(p) as im:
            return im.size
    except Exception as e:
        return None

big, odd, broken = [], [], []
for p in sorted(blocks.glob("*.png")):
    s = size_of(p)
    if s is None:
        broken.append(p)
    elif s == (16, 16):
        continue
    elif s[0] == s[1] and s[0] % 16 == 0:
        big.append((p, s))
    else:
        odd.append((p, s))   # e.g. 16x(16*n) animation strips: fine, not touched

if not names and not ALL:
    print(f"square files bigger than 16x16 (the atlas rejects them): {len(big)}")
    for p, s in big[:60]:
        print(f"  {p.name}  {s[0]}x{s[1]}")
    if len(big) > 60:
        print(f"  ... and {len(big) - 60} more")
    print(f"other sizes (animation strips etc., left alone): {len(odd)}")
    print(f"unreadable files: {len(broken)}" + "".join(f"\n  {p.name}" for p in broken[:20]))
    print("\nTo fix: name the files from the error message, or use --all.")
    sys.exit(0)

todo = []
if ALL:
    todo = big
else:
    wanted = {n if n.endswith(".png") else n + ".png" for n in names}
    for n in sorted(wanted):
        p = blocks / n
        if not p.exists():
            print(f"missing: {n} does not exist in {blocks} (get it with mcassets.py, or the code asks for a name that "
                  "vanilla does not have: waxed_* blocks reuse the unwaxed texture, e.g. waxed_cut_copper_slab -> cut_copper.png)")
            continue
        s = size_of(p)
        if s == (16, 16):
            print(f"{n}: already 16x16 (the error has another cause)")
        elif s and s[0] == s[1] and s[0] % 16 == 0:
            todo.append((p, s))
        else:
            print(f"{n}: size {s} is not a square multiple of 16, left alone")

for p, s in todo:
    if DRY:
        print(f"[dry-run] would shrink {p.name} {s[0]}x{s[1]} -> 16x16")
        continue
    backup.mkdir(exist_ok=True)
    if not (backup / p.name).exists():
        shutil.copy(p, backup / p.name)
    Image.open(p).convert("RGBA").resize((16, 16), Image.BOX).save(p)
    print(f"REDSTONE_FIX_BLOCK_SIZES: {p.name} {s[0]}x{s[1]} -> 16x16")
if todo and not DRY:
    print(f"backups: {backup}/")
