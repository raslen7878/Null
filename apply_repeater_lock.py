#!/usr/bin/env python3
"""REDSTONE_REPEATER_LOCK: a repeater is LOCKED while a powered repeater next to it (on either side, not in front
or behind) points into it. A locked repeater keeps its current state: it ignores its input and a change that was
waiting is cancelled. When the side repeater turns off, the lock ends and the repeater follows its input again.
(Like Minecraft; the locked repeater is not drawn differently yet.)  No new block states: the lock comes from the
neighbours.  redstone/Redstone.cpp only. Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_REPEATER_LOCK). Backup: Redstone.cpp.before_repeater_lock"""
import sys
from pathlib import Path

MARK = "REDSTONE_REPEATER_LOCK"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


hits = [h for h in Path.cwd().rglob("Redstone.cpp")
        if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
        and ".before" not in h.name and "nether" not in h.parts and h.parent.name.lower() == "redstone"]
if len(hits) != 1:
    die(f"Redstone.cpp: {len(hits)} candidates (expected 1) - run from the project root.")
path = hits[0]
text = path.read_text(encoding="utf-8")
if "--remove" in sys.argv:   # take my block out again (e.g. when REDSTONE_LOCK_BURNOUT already locks repeaters)
    start = text.find("        {   // REDSTONE_REPEATER_LOCK:")
    end = text.find("        const BlockPosition input{position.x - dx, position.y, position.z - dz};\n", start)
    if start < 0 or end < 0:
        die("the REDSTONE_REPEATER_LOCK block was not found (already removed?).")
    if not DRY:
        bk = path.with_name(path.name + ".before_repeater_lock_remove")
        if not bk.exists():
            bk.write_bytes(path.read_bytes())
        path.write_text(text[:start] + text[end:], encoding="utf-8")
    print(f"{MARK}: block {'would be ' if DRY else ''}removed from {path}.")
    sys.exit(0)
if MARK in text:
    print(f"{MARK}: already applied.")
    sys.exit(0)
anchor = "        const BlockPosition input{position.x - dx, position.y, position.z - dz};\n"
if text.count(anchor) != 1:
    die(f"anchor found {text.count(anchor)} times (expected 1).")
CODE = f'''        {{   // {MARK}: a powered repeater at the side pointing into this one locks it
            const int sideDx = dz != 0 ? 1 : 0;
            const int sideDz = dx != 0 ? 1 : 0;
            bool locked = false;
            for (int sign = -1; sign <= 1; sign += 2) {{
                const BlockPosition sidePosition{{position.x + sideDx * sign, position.y, position.z + sideDz * sign}};
                Block sideBlock = Block::Air;
                if (!readBlock(sidePosition, sideBlock)) return;
                if (isRepeater(sideBlock) && repeaterPowered(sideBlock)
                    && repeaterOutput(sideBlock, sidePosition) == position) locked = true;
            }}
            if (locked) {{
                scheduled.erase(std::remove_if(scheduled.begin(), scheduled.end(),
                    [&](const ScheduledBlock& task) {{ return task.position == position; }}), scheduled.end());
                return;
            }}
        }}
'''
new = text.replace(anchor, CODE + anchor, 1)
if DRY:
    print(f"{MARK}: dry run OK - would patch {path}")
    sys.exit(0)
bk = path.with_name(path.name + ".before_repeater_lock")
if not bk.exists():
    bk.write_bytes(path.read_bytes())
path.write_text(new, encoding="utf-8")
print(f"{MARK}: patched {path}. Now run cbuild.")
