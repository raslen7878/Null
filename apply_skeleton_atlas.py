#!/usr/bin/env python3
"""apply_skeleton_atlas.py - SKELETON_ATLAS: puts the bone and arrow icons into generate_atlas.py.

The game already loads items/bone.png and items/arrow.png when it starts (TextureAtlas.cpp), but
generate_atlas.py did not know them, so a regenerated ui_atlas.png had empty tiles for them. This adds both to
PATCHED_UI_TILES with the tile numbers they have in the UiTextureTile enum (read from your TextureAtlas.hpp, not
guessed) and raises UI_ROWS if the enum needs more rows.
Run from the project root after apply_skeleton.py. Idempotent, backup generate_atlas.py.before_skeleton_atlas,
--dry-run only checks. Then run generate_atlas.py again (python3 generate_atlas.py, where it lives).
"""
import math
import re
import sys
from pathlib import Path

MARK = "SKELETON_ATLAS"
root = Path.cwd()
header = next((p for p in (root / "src/TextureAtlas.hpp", *root.rglob("TextureAtlas.hpp"))
               if p.exists() and ".before" not in p.name), None)
gens = [p for p in root.rglob("generate_atlas.py") if ".before" not in p.name and "/." not in str(p)]
if header is None or not gens:
    sys.exit(f"{MARK}: nothing changed. Run it from the project root "
             f"(TextureAtlas.hpp {'found' if header else 'NOT found'}, generate_atlas.py "
             f"{'found' if gens else 'NOT found'}).")
# Several copies may exist (backups, old folders): use the ones that have the tile lists.
def usable(p):
    t = p.read_text(encoding="utf-8")
    return t.count("PATCHED_UI_TILES = (") == 1 and re.search(r"^UI_ROWS = \d+", t, re.M) is not None
good = sorted((p for p in gens if usable(p)), key=lambda p: len(p.parts))
print(f"{MARK}: generate_atlas.py found: " + ", ".join(str(p.relative_to(root)) for p in gens))
if not good:
    sys.exit(f"{MARK}: nothing changed. None of them has 'PATCHED_UI_TILES = (' once and a 'UI_ROWS = N' line "
             "(an old copy?). Send me the generate_atlas.py you actually run.")
if len(good) > 1:
    print(f"{MARK}: {len(good)} usable copies, all will be updated.")

m = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", header.read_text(encoding="utf-8"), re.S)
if not m:
    sys.exit(f"{MARK}: nothing changed. enum UiTextureTile not found in {header}.")
names = [x.strip() for x in re.sub(r"//[^\n]*", "", m.group(1)).split(",") if x.strip()]
if "Bone" not in names or "Arrow" not in names:
    sys.exit(f"{MARK}: nothing changed. Bone / Arrow are not in the UiTextureTile enum "
             "(apply_skeleton.py first).")
bone, arrow = names.index("Bone"), names.index("Arrow")

for gen in good:
    text = gen.read_text(encoding="utf-8")
    if '"items/bone.png"' in text and '"items/arrow.png"' in text:
        print(f"{MARK}: {gen.name} already has them.")
        continue
    start = text.find("PATCHED_UI_TILES = (")
    end = text.find("\n)\n", start) if start >= 0 else -1
    rows = re.search(r"^UI_ROWS = (\d+)([^\n]*)$", text, re.M)
    if start < 0 or end < 0 or rows is None or text.count("PATCHED_UI_TILES = (") != 1:
        sys.exit(f"{MARK}: nothing changed. PATCHED_UI_TILES or UI_ROWS not found once in {gen.name} (file edited?).")
    for index in (bone, arrow):
        if re.search(rf"^\s*\({index},", text[start:end], re.M):
            sys.exit(f"{MARK}: nothing changed in {gen}. Tile {index} is already used in PATCHED_UI_TILES - "
                     "send me TextureAtlas.hpp and generate_atlas.py.")
    need = math.ceil(len(names) / 6)
    print(f"{MARK}: Bone = tile {bone}, Arrow = tile {arrow}; the enum has {len(names)} tiles = {need} rows "
          f"(UI_ROWS is {rows.group(1)}).")
    if "--dry-run" in sys.argv:
        print(f"{MARK}: dry run OK ({gen}).")
        sys.exit(0)
    backup = gen.with_name(gen.name + ".before_skeleton_atlas")
    if not backup.exists():
        backup.write_text(text, encoding="utf-8")
    add = (f'    ({bone}, "items/bone.png", "Bone"),   # SKELETON\n'
           f'    ({arrow}, "items/arrow.png", "Arrow"),   # SKELETON')
    text = text[:end] + "\n" + add + text[end:]
    if int(rows.group(1)) < need:
        text = text.replace(rows.group(0), f"UI_ROWS = {need}   # SKELETON: bone and arrow tiles{rows.group(2)}", 1)
        print(f"{MARK}: UI_ROWS raised to {need} - TextureAtlasLayout::UiRows must be {need} too.")
    gen.write_text(text, encoding="utf-8")
    print(f"{MARK}: done ({gen}). Now run generate_atlas.py again.")
