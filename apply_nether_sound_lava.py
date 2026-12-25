#!/usr/bin/env python3
"""NETHER_SOUND_LAVA: the four flowing-lava blocks have no break/step sound, like Lava (fixes the -Wswitch warning
in nether/NetherSound.cpp). Run from the project root. --dry-run supported. Idempotent (marker NETHER_SOUND_LAVA).
Backup: NetherSound.cpp.before_nether_sound_lava"""
import sys
from pathlib import Path

MARK = "NETHER_SOUND_LAVA"
root = Path.cwd()
hits = [h for h in root.rglob("NetherSound.cpp")
        if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts]
if len(hits) != 1:
    sys.exit(f"{MARK}: nothing changed. NetherSound.cpp: {len(hits)} candidates (expected 1) - run from the project root.")
path = hits[0]
t = path.read_text(encoding="utf-8")
if MARK in t:
    print(f"{MARK}: already applied, nothing to do.")
    sys.exit(0)
if "Block::LavaFlow1" not in (path.parent / "NetherChunk.hpp").read_text(encoding="utf-8"):
    sys.exit(f"{MARK}: nothing changed. Apply apply_nether_lava_flow.py first (no LavaFlow1 block yet).")
anchor = "    case Block::Air:\n    case Block::Lava:\n"
if t.count(anchor) != 1:
    sys.exit(f"{MARK}: nothing changed. anchor found {t.count(anchor)} times (expected 1).")
t = t.replace(anchor, anchor + f"    case Block::LavaFlow1:   // {MARK}\n    case Block::LavaFlow2:\n"
                              "    case Block::LavaFlow3:\n    case Block::LavaFall:\n", 1)
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK ({path.relative_to(root)}).")
else:
    bk = path.with_name(path.name + ".before_nether_sound_lava")
    if not bk.exists():
        bk.write_bytes(path.read_bytes())
    path.write_text(t, encoding="utf-8")
    print(f"{MARK}: done ({path.relative_to(root)}). Rebuild with cbuild.")
