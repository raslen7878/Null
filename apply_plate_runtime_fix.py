#!/usr/bin/env python3
"""PLATE_RUNTIME_FIX: the game loads the pressure-plate pictures itself (TextureAtlas.cpp, patchBlockAtlas), straight from
blocks/<name>_pressure_plate.png. Those files are small 3D renders on a transparent background, so every plate looked
the same and wrong. This patch makes that list load the FLAT texture of each material instead:
  spruce..warped -> <wood>_planks.png, stone -> stone.png, polished blackstone -> polished_blackstone.png,
  light weighted -> gold_block.png, heavy weighted -> iron_block.png.
A name is only replaced when that file exists in assets/textures/blocks (otherwise the old name stays and a note is printed).
Edits src/TextureAtlas.cpp only. Then just rebuild (the atlas.png file is not involved).
Run from the project root. --dry-run supported. Idempotent (marker PLATE_RUNTIME_FIX). Backup: TextureAtlas.cpp.before_plate_runtime"""
import sys
from pathlib import Path

MARK = "PLATE_RUNTIME_FIX"
DRY = "--dry-run" in sys.argv
MAP = {
    571: ("spruce_pressure_plate.png", "spruce_planks.png"),
    572: ("birch_pressure_plate.png", "birch_planks.png"),
    573: ("jungle_pressure_plate.png", "jungle_planks.png"),
    574: ("acacia_pressure_plate.png", "acacia_planks.png"),
    575: ("dark_oak_pressure_plate.png", "dark_oak_planks.png"),
    576: ("mangrove_pressure_plate.png", "mangrove_planks.png"),
    577: ("cherry_pressure_plate.png", "cherry_planks.png"),
    578: ("pale_oak_pressure_plate.png", "pale_oak_planks.png"),
    579: ("bamboo_pressure_plate.png", "bamboo_planks.png"),
    580: ("crimson_pressure_plate.png", "crimson_planks.png"),
    581: ("warped_pressure_plate.png", "warped_planks.png"),
    582: ("polished_blackstone_pressure_plate.png", "polished_blackstone.png"),
    583: ("stone_pressure_plate.png", "stone.png"),
    584: ("light_weighted_pressure_plate.png", "gold_block.png"),
    585: ("heavy_weighted_pressure_plate.png", "iron_block.png"),
}


def main():
    root = Path.cwd()
    hits = [h for h in root.rglob("TextureAtlas.cpp") if h.parent.name == "src" and ".before" not in h.name
            and not any(p.startswith("build") for p in h.parts) and "nether" not in h.parts]
    if len(hits) != 1:
        sys.exit(f"{MARK}: nothing changed. TextureAtlas.cpp: {len(hits)} candidates - run from the project root.")
    path = hits[0]
    text = path.read_text(encoding="utf-8")
    if MARK in text:
        sys.exit(f"{MARK}: already applied, nothing to do.")
    blocks = root / "assets" / "textures" / "blocks"
    new = text
    changed = 0
    for index, (old, flat) in MAP.items():
        entry = f'{{{index},"{old}"}}'
        if new.count(entry) != 1:
            sys.exit(f"{MARK}: nothing changed. entry {entry} found {new.count(entry)} times (expected 1).")
        if not (blocks / flat).exists():
            print(f"note: {blocks / flat} does not exist, tile {index} keeps {old}")
            continue
        new = new.replace(entry, f'{{{index},"{flat}"}}', 1)
        changed += 1
    marker_anchor = '{570,"oak_planks.png"}'
    if new.count(marker_anchor) != 1:
        sys.exit(f"{MARK}: nothing changed. oak entry not found.")
    new = new.replace(marker_anchor, f'{{570,"oak_planks.png"}} /* {MARK}: plates use flat material textures */', 1)
    if changed == 0:
        sys.exit(f"{MARK}: nothing changed. none of the flat textures exist in {blocks}.")
    print(f"{'would change' if DRY else 'changed'}: {path} ({changed} of {len(MAP)} plates)")
    if not DRY:
        bk = path.with_name("TextureAtlas.cpp.before_plate_runtime")
        if not bk.exists():
            bk.write_bytes(path.read_bytes())
        path.write_text(new, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild.")


main()
