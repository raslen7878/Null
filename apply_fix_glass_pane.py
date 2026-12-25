#!/usr/bin/env python3
"""REDSTONE_FIX_GLASS_PANE: assets/textures/blocks/glass_pane.png is 128x128 but the block atlas only
accepts 16x16 tiles (TextureAtlasLayout::BlockTileSize), hence "Could not add block texture".
Shrinks it to 16x16 (a backup .before_fix is kept). Run from the project root.   Options: --dry-run"""
import shutil, sys
from pathlib import Path

MARK = "REDSTONE_FIX_GLASS_PANE"
DRY = "--dry-run" in sys.argv
path = Path("assets/textures/blocks/glass_pane.png")

def stop(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)

try:
    from PIL import Image
except ImportError:
    stop("Pillow is missing (pip install pillow), or resize the file to 16x16 by hand.")
if not path.exists():
    stop(f"{path} not found (run from the project root).")
img = Image.open(path).convert("RGBA")
w, h = img.size
if (w, h) == (16, 16):
    print(f"{MARK}: already 16x16, nothing to do. (Another cause then: run the game and send me the new message.)")
    sys.exit(0)
if w != h or w % 16:
    stop(f"unexpected size {w}x{h}; expected a square multiple of 16.")
if DRY:
    print(f"[dry-run] would shrink {path} from {w}x{h} to 16x16")
    sys.exit(0)
shutil.copy(path, str(path) + ".before_fix")
img.resize((16, 16), Image.BOX).save(path)
print(f"{MARK}: done. {path} {w}x{h} -> 16x16 (backup: {path}.before_fix)")
others = [p.name for p in sorted(path.parent.glob("*.png"))
          if Image.open(p).size != (16, 16) and "glass_pane" in p.name]
if others:
    print(f"note: {len(others)} other pane textures are not 16x16 either (e.g. {others[0]}); they cause no error here, "
          "so they are not loaded through the block atlas.")
