#!/usr/bin/env python3
"""REDSTONE_PISTON_TALL: when an extending piston destroys one half of a tall flower (lilac, peony, rose bush),
the other half no longer stays floating / standing alone - it is removed too.
 * redstone/Redstone.cpp only. Needs apply_piston_drops.py. Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_PISTON_TALL). Backup: Redstone.cpp.before_piston_tall"""
import sys
from pathlib import Path

MARK = "REDSTONE_PISTON_TALL"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


hits = [h for h in Path.cwd().rglob("Redstone.cpp")
        if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
        and ".before" not in h.name and "nether" not in h.parts]
if len(hits) != 1:
    die(f"Redstone.cpp: {len(hits)} candidates (expected 1) - run from the project root.")
path = hits[0]
text = path.read_text(encoding="utf-8")
if MARK in text:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if "REDSTONE_PISTON_DROPS" not in text:
    die("apply_piston_drops.py has not been applied.")

anchor = "                        writeBlock(position, pistonBlock(facing, sticky, true));\n"
if text.count(anchor) != 1:
    die(f"anchor found {text.count(anchor)} times (expected 1).")

new = anchor + f'''                        {{   // {MARK}: the other half of a destroyed tall flower goes too
                            Block other = Block::Air;
                            BlockPosition otherCell{{cell.x, cell.y + 1, cell.z}};
                            Block wantedTop = Block::Air;
                            switch (destroyedBlock) {{
                            case Block::Lilac: wantedTop = Block::LilacTop; break;
                            case Block::Peony: wantedTop = Block::PeonyTop; break;
                            case Block::RoseBush: wantedTop = Block::RoseBushTop; break;
                            default: break;
                            }}
                            if (wantedTop == Block::Air) {{   // the destroyed half was the top one
                                Block wantedBottom = Block::Air;
                                switch (destroyedBlock) {{
                                case Block::LilacTop: wantedBottom = Block::Lilac; break;
                                case Block::PeonyTop: wantedBottom = Block::Peony; break;
                                case Block::RoseBushTop: wantedBottom = Block::RoseBush; break;
                                default: break;
                                }}
                                otherCell = {{cell.x, cell.y - 1, cell.z}};
                                if (wantedBottom != Block::Air && readBlock(otherCell, other)
                                    && other == wantedBottom) {{
                                    writeBlock(otherCell, Block::Air);
                                }}
                            }} else if (readBlock(otherCell, other) && other == wantedTop) {{
                                writeBlock(otherCell, Block::Air);
                            }}
                        }}
'''
t = text.replace(anchor, new, 1)
if DRY:
    print(f"{MARK}: dry run OK - would patch {path}")
    sys.exit(0)
backup = path.with_name(path.name + ".before_piston_tall")
if not backup.exists():
    backup.write_text(text, encoding="utf-8")
path.write_text(t, encoding="utf-8")
print(f"{MARK}: patched {path}")
