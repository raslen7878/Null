#!/usr/bin/env python3
"""REDSTONE_PISTON_SLIME: slime blocks and pistons, like Minecraft.
 * Pushing: a slime block that gets pushed also carries every block stuck to its 6 sides (and those blocks carry
   whatever is in front of them, like any push). Up to 12 blocks move together; if one of them cannot move
   (bedrock, obsidian, chests, doors, an extended piston...) nothing moves and the piston tries again after 1 second.
 * Pulling (sticky piston): the block in front is pulled together with everything stuck to a slime block among them
   (only if the whole group fits: every block needs free room on its way). If the group can't move, the piston just
   retracts and leaves it.
 * Without slime blocks nothing changes (same 12-block line as before).
Edits src/redstone/Redstone.cpp only. Honey blocks are not in the game yet (no Block::HoneyBlock), so only slime sticks.
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_PISTON_SLIME). Backup: Redstone.cpp.before_slime"""
import sys
from pathlib import Path

MARK = "REDSTONE_PISTON_SLIME"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


PUSH_START = "                    // collect the line of blocks to push (at most 12)\n"
PUSH_END = ("                        due->second = ticks + 20;   // blocked: try again in one second\n"
            "                    }\n")
PULL_START = ("                        if (sticky) {\n"
              "                            const BlockPosition behind{front.x + dx, front.y + dy, front.z + dz};\n")
PULL_END = ("                                writeBlock(behind, Block::Air);\n"
            "                            }\n"
            "                        }\n")

HELPERS = f'''        // {MARK}: slime blocks stick to everything around them
        const auto isStickyBlock = [](Block b) {{ return b == Block::SlimeBlock; }};
        const auto stickTogether = [&](Block a, Block b) {{
            return !(isStickyBlock(a) && isStickyBlock(b)) || a == b;
        }};
'''

PUSH_NEW = f'''                    // {MARK}: collect the blocks to push: the line in front, plus whatever slime drags along (max 12)
                    std::vector<BlockPosition> moving;
                    std::unordered_set<BlockPosition, PositionHash> inMoving;
                    std::unordered_map<BlockPosition, Block, PositionHash> movingBlock;
                    std::function<int(const BlockPosition&)> addPush = [&](const BlockPosition& cell) -> int {{
                        if (inMoving.count(cell) != 0) return 0;
                        Block b = Block::Air;
                        if (!readBlock(cell, b)) return 2;
                        if (b == Block::Air || replaceable(b)) return 0;
                        if (immovable(b) || cell == position || moving.size() >= 12) return 1;
                        moving.push_back(cell);
                        inMoving.insert(cell);
                        movingBlock[cell] = b;
                        const BlockPosition ahead{{cell.x + dx, cell.y + dy, cell.z + dz}};
                        if (const int result = addPush(ahead)) return result;
                        if (isStickyBlock(b)) {{
                            for (const auto& o : TorchNeighborOffsetsForPiston) {{
                                const BlockPosition n{{cell.x + o[0], cell.y + o[1], cell.z + o[2]}};
                                if (n == position || n == ahead) continue;
                                Block nb = Block::Air;
                                if (!readBlock(n, nb)) return 2;
                                if (nb == Block::Air || replaceable(nb) || !stickTogether(b, nb)) continue;
                                if (const int result = addPush(n)) return result;
                            }}
                        }}
                        return 0;
                    }};
                    const int pushResult = addPush(front);
                    if (pushResult == 2) return;   // part of it is not loaded: try again later
                    if (pushResult == 0) {{
                        std::sort(moving.begin(), moving.end(), [&](const BlockPosition& a, const BlockPosition& b) {{
                            return a.x * dx + a.y * dy + a.z * dz > b.x * dx + b.y * dy + b.z * dz;
                        }});
                        for (const BlockPosition& cell : moving)
                            writeBlock({{cell.x + dx, cell.y + dy, cell.z + dz}}, movingBlock[cell]);
                        for (const BlockPosition& cell : moving) {{
                            if (inMoving.count({{cell.x - dx, cell.y - dy, cell.z - dz}}) == 0)
                                writeBlock(cell, Block::Air);   // nobody moved into this cell
                        }}
                        writeBlock(front, pistonHeadBlock(facing, sticky));
                        writeBlock(position, pistonBlock(facing, sticky, true));
                        pistonDue.erase(position);
                    }} else {{
                        due->second = ticks + 20;   // blocked: try again in one second
                    }}
'''

PULL_NEW = f'''                        if (sticky) {{
                            // {MARK}: pull the block in front, and what a slime block among them holds
                            const BlockPosition behind{{front.x + dx, front.y + dy, front.z + dz}};
                            Block start = Block::Air;
                            if (!readBlock(behind, start)) return;
                            std::vector<BlockPosition> pulling;
                            std::unordered_set<BlockPosition, PositionHash> inPulling;
                            std::unordered_map<BlockPosition, Block, PositionHash> pullBlock;
                            std::deque<BlockPosition> open;
                            bool pullOk = start != Block::Air && !replaceable(start);
                            if (pullOk) {{
                                pulling.push_back(behind);
                                inPulling.insert(behind);
                                pullBlock[behind] = start;
                                open.push_back(behind);
                            }}
                            while (pullOk && !open.empty()) {{
                                const BlockPosition cell = open.front();
                                open.pop_front();
                                const Block b = pullBlock[cell];
                                if (immovable(b)) {{ pullOk = false; break; }}
                                if (!isStickyBlock(b)) continue;
                                for (const auto& o : TorchNeighborOffsetsForPiston) {{
                                    const BlockPosition n{{cell.x + o[0], cell.y + o[1], cell.z + o[2]}};
                                    if (n == front || n == position || inPulling.count(n) != 0) continue;
                                    Block nb = Block::Air;
                                    if (!readBlock(n, nb)) return;
                                    if (nb == Block::Air || replaceable(nb) || !stickTogether(b, nb)) continue;
                                    if (pulling.size() >= 12) {{ pullOk = false; break; }}
                                    pulling.push_back(n);
                                    inPulling.insert(n);
                                    pullBlock[n] = nb;
                                    open.push_back(n);
                                }}
                            }}
                            for (std::size_t k = 0; pullOk && k < pulling.size(); ++k) {{   // every block needs room
                                const BlockPosition dest{{pulling[k].x - dx, pulling[k].y - dy, pulling[k].z - dz}};
                                if (dest == front || inPulling.count(dest) != 0) continue;
                                Block db = Block::Air;
                                if (!readBlock(dest, db)) return;
                                if (!(db == Block::Air || replaceable(db))) pullOk = false;
                            }}
                            if (pullOk) {{
                                std::sort(pulling.begin(), pulling.end(), [&](const BlockPosition& a, const BlockPosition& b) {{
                                    return a.x * dx + a.y * dy + a.z * dz < b.x * dx + b.y * dy + b.z * dz;
                                }});
                                for (const BlockPosition& cell : pulling)
                                    writeBlock({{cell.x - dx, cell.y - dy, cell.z - dz}}, pullBlock[cell]);
                                for (const BlockPosition& cell : pulling) {{
                                    if (inPulling.count({{cell.x + dx, cell.y + dy, cell.z + dz}}) == 0)
                                        writeBlock(cell, Block::Air);
                                }}
                            }}
                        }}
'''


def branch_end(t, open_index):
    """Index just after the "}" that closes the "{" at open_index (comments and strings are skipped)."""
    depth = 0
    i = open_index
    while i < len(t):
        c = t[i]
        if t.startswith("//", i):
            i = t.find("\n", i)
            if i < 0:
                return -1
            continue
        if t.startswith("/*", i):
            i = t.find("*/", i)
            if i < 0:
                return -1
            i += 2
            continue
        if c in "\"'":
            j = i + 1
            while j < len(t) and t[j] != c:
                j += 2 if t[j] == "\\" else 1
            i = j + 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return -1


def cut(t, start, end, label):
    if t.count(start) != 1 or t.count(end) != 1:
        raise ValueError(f"{label}: anchors found {t.count(start)}/{t.count(end)} times (expected 1/1)")
    a = t.index(start)
    b = t.index(end) + len(end)
    if b <= a:
        raise ValueError(f"{label}: anchors in the wrong order")
    return a, b


def main():
    hits = [h for h in Path.cwd().rglob("Redstone.cpp") if h.parent.name == "redstone" and ".before" not in h.name
            and not any(p.startswith("build") for p in h.parts) and "nether" not in h.parts]
    if len(hits) != 1:
        die(f"Redstone.cpp: {len(hits)} candidates - run from the project root.")
    path = hits[0]
    t = path.read_text(encoding="utf-8")
    if MARK in t:
        print(f"{MARK}: already applied, nothing to do."); return
    try:
        # work only inside the piston branch (another block, like the dispenser, may contain similar lines)
        head = "    if (isPiston(current)) {\n"
        if t.count(head) != 1:
            raise ValueError(f"piston branch: anchor found {t.count(head)} times (expected 1)")
        begin = t.index(head)
        end = branch_end(t, begin + len(head) - 2)   # the "{" that ends the head line
        if end < 0:
            raise ValueError("the end of the piston branch was not found")
        region = t[begin:end]
        helper_anchor = "        bool powered = false;\n        for (const auto& o : TorchNeighborOffsetsForPiston) {\n"
        if region.count(helper_anchor) != 1:
            raise ValueError(f"helpers: anchor found {region.count(helper_anchor)} times in the piston branch (expected 1)")
        a, b = cut(region, PUSH_START, PUSH_END, "push")
        old_push = region[a:b]
        if "immovable(b)" not in old_push or "writeBlock(front, pistonHeadBlock(facing, sticky));" not in old_push:
            raise ValueError("push: the old code is not what I expected")
        region = region[:a] + PUSH_NEW + region[b:]
        a, b = cut(region, PULL_START, PULL_END, "pull")
        if "writeBlock(front, pulled);" not in region[a:b]:
            raise ValueError("pull: the old code is not what I expected")
        region = region[:a] + PULL_NEW + region[b:]
        region = region.replace(helper_anchor, HELPERS + helper_anchor, 1)
        t = t[:begin] + region + t[end:]
        if "#include <algorithm>" not in t:
            t = "#include <algorithm>\n#include <deque>\n#include <functional>\n" + t
    except ValueError as e:
        die(str(e))
    print(f"{'would change' if DRY else 'changed'}: {path}")
    if not DRY:
        bk = path.with_name("Redstone.cpp.before_slime")
        if not bk.exists():
            bk.write_bytes(path.read_bytes())
        path.write_text(t, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild.")


main()
