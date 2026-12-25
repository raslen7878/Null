#!/usr/bin/env python3
"""REDSTONE_PISTON_COLLISION: the piston head and the extended piston body are no longer a full cube for the PLAYER.
 * head: plate 4/16 at the front + rod 4x4 (6/16..10/16) behind it
 * extended body: 12/16 deep + the rod in the front 4/16
 Works for the 6 facings. Selection box (breaking) stays a full cube. Mobs still treat the cell as solid.
 * Player.cpp: new `pistonBoxesAt`, hooked in `boardBoxesAt`; `isFullSolid` leaves these blocks out.
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_PISTON_COLLISION).
Backup: Player.cpp.before_piston_collision"""
import sys
from pathlib import Path

MARK = "REDSTONE_PISTON_COLLISION"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


hits = [h for h in Path.cwd().rglob("Player.cpp")
        if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
        and ".before" not in h.name and h.parent.name == "src"]
if len(hits) != 1:
    die(f"Player.cpp: {len(hits)} candidates (expected 1) - run from the project root.")
path = hits[0]
text = path.read_text(encoding="utf-8")
if MARK in text:
    print(f"{MARK}: already applied.")
    sys.exit(0)

FUNC = f'''// {MARK}: the piston head (plate + rod) and the extended piston body (12/16 + rod) only fill part
// of their cell. t runs along the facing: 0 = back of the cell, 1 = front.
int pistonBoxesAt(Block block, int x, int y, int z, SolidBox* boxes) {{
    const int facing = redstone::pistonFacing(block);
    const bool head = redstone::isPistonHead(block);
    const int axis = facing <= 1 ? 1 : (facing <= 3 ? 2 : 0);   // 0 x, 1 y, 2 z
    const bool positive = facing == 1 || facing == 3 || facing == 5;
    const float origin[3] = {{static_cast<float>(x), static_cast<float>(y), static_cast<float>(z)}};
    auto make = [&](float t0, float t1, float low, float high) {{
        float minV[3] = {{origin[0] + low, origin[1] + low, origin[2] + low}};
        float maxV[3] = {{origin[0] + high, origin[1] + high, origin[2] + high}};
        minV[axis] = origin[axis] + (positive ? t0 : 1.0f - t1);
        maxV[axis] = origin[axis] + (positive ? t1 : 1.0f - t0);
        return SolidBox{{minV[0], maxV[0], minV[1], maxV[1], minV[2], maxV[2]}};
    }};
    constexpr float Rod0 = 6.0f / 16.0f;
    constexpr float Rod1 = 10.0f / 16.0f;
    constexpr float Plate = 12.0f / 16.0f;
    if (head) {{
        boxes[0] = make(Plate, 1.0f, 0.0f, 1.0f);
        boxes[1] = make(0.0f, Plate, Rod0, Rod1);
    }} else {{
        boxes[0] = make(0.0f, Plate, 0.0f, 1.0f);
        boxes[1] = make(Plate, 1.0f, Rod0, Rod1);
    }}
    return 2;
}}

'''

HOOK = f'''    if (redstone::isPistonHead(block) || (redstone::isPiston(block) && redstone::pistonExtended(block))) {{   // {MARK}
        return pistonBoxesAt(block, x, y, z, boxes);
    }}
'''

try:
    t = text
    t = rep(t, "// DOOR_COLLISION / WOOD_FENCES: doors, trapdoors, fences and fence gates fill only their boxes",
            FUNC + "// DOOR_COLLISION / WOOD_FENCES: doors, trapdoors, fences and fence gates fill only their boxes",
            "function")
    t = rep(t, "    if (!isShapedBlock(block)) return 0;\n    BlockBox local[MaxShapeBoxes];",
            HOOK + "    if (!isShapedBlock(block)) return 0;\n    BlockBox local[MaxShapeBoxes];", "hook")
    t = rep(t, "&& (isShapedBlock(block) || block == Block::BigDripleaf));",
            "&& (isShapedBlock(block) || block == Block::BigDripleaf\n"
            f"                 || redstone::isPistonHead(block)   // {MARK}\n"
            "                 || (redstone::isPiston(block) && redstone::pistonExtended(block))));",
            "isFullSolid")
except ValueError as e:
    die(str(e))

if DRY:
    print(f"{MARK}: dry run OK - would patch {path}")
    sys.exit(0)
backup = path.with_name(path.name + ".before_piston_collision")
if not backup.exists():
    backup.write_text(text, encoding="utf-8")
path.write_text(t, encoding="utf-8")
print(f"{MARK}: patched {path}")
