#!/usr/bin/env python3
"""REDSTONE_LOCK_BURNOUT: two Minecraft redstone behaviours.
 * Repeater lock: a POWERED repeater pointing into the SIDE of another repeater locks it: the locked one keeps its
   current output (on or off) whatever its input does, until the side repeater turns off. (No lock bar is drawn;
   a repeater change that was already scheduled when the lock started still lands.)
 * Torch burnout: a redstone torch that switches 8 times within 60 ticks (3 s) burns out: it stays OFF for 160 ticks
   (8 s) whatever its support does, then looks at its support again. Fast torch clocks therefore stop by themselves.
Edits src/redstone/Redstone.hpp and Redstone.cpp. Needs apply_redstone_weak_doors.py (it relies on its torch code).
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_LOCK_BURNOUT). Backups: *.before_lock_burnout"""
import sys
from pathlib import Path

MARK = "REDSTONE_LOCK_BURNOUT"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name):
    hits = [h for h in Path.cwd().rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and "nether" not in h.parts and h.parent.name == "redstone"]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


def t_hpp(t):
    if "#include <deque>" not in t:
        first = t.find("#include <")
        if first < 0:
            raise ValueError("no #include <...> line found")
        t = t[:first] + "#include <deque>\n" + t[first:]
    return rep(t, "    std::unordered_map<BlockPosition, std::uint64_t, PositionHash> pistonDue;\n",
               "    std::unordered_map<BlockPosition, std::uint64_t, PositionHash> pistonDue;\n"
               f"    // {MARK}: recent switch times of each torch, and torches that burnt out (until which tick)\n"
               "    std::unordered_map<BlockPosition, std::deque<std::uint64_t>, PositionHash> torchToggles;\n"
               "    std::unordered_map<BlockPosition, std::uint64_t, PositionHash> burntTorches;\n", "members")


EXPIRY = f'''    // {MARK}: a burnt-out torch looks at its support again after it has cooled down
    for (auto burnt = burntTorches.begin(); burnt != burntTorches.end();) {{
        if (burnt->second <= ticks) {{
            enqueue(burnt->first);
            burnt = burntTorches.erase(burnt);
        }} else {{
            ++burnt;
        }}
    }}
    if (!torchToggles.empty() && ticks % 200 == 0) {{   // forget old switch counts
        for (auto entry = torchToggles.begin(); entry != torchToggles.end();) {{
            if (entry->second.empty() || ticks - entry->second.back() > 60) entry = torchToggles.erase(entry);
            else ++entry;
        }}
    }}
'''

TORCH_OLD = ("        const bool shouldLight = !supportPowered;\n"
             "        if (shouldLight != redstoneTorchLit(torch)) {\n"
             "            scheduleBlockUpdate(torchPosition, 1, torch,\n"
             "                redstoneTorchBlock(redstoneTorchMount(torch), shouldLight));\n"
             "        }\n"
             "    };\n")
TORCH_NEW = f'''        const bool shouldLight = !supportPowered;
        const Block unlitTorch = redstoneTorchBlock(redstoneTorchMount(torch), false);
        if (burntTorches.count(torchPosition) != 0) {{   // {MARK}: burnt out, stays dark while it cools down
            if (redstoneTorchLit(torch)) scheduleBlockUpdate(torchPosition, 1, torch, unlitTorch);
            return;
        }}
        if (shouldLight != redstoneTorchLit(torch)) {{
            auto& toggles = torchToggles[torchPosition];
            while (!toggles.empty() && ticks - toggles.front() > 60) toggles.pop_front();
            if (toggles.size() >= 8) {{   // switching too fast: it burns out for 8 seconds
                toggles.clear();
                burntTorches[torchPosition] = ticks + 160;
                if (redstoneTorchLit(torch)) scheduleBlockUpdate(torchPosition, 1, torch, unlitTorch);
                return;
            }}
            toggles.push_back(ticks);
            scheduleBlockUpdate(torchPosition, 1, torch,
                redstoneTorchBlock(redstoneTorchMount(torch), shouldLight));
        }}
    }};
'''

LOCK = f'''        // {MARK}: a powered repeater pointing into the side of this one locks it (it keeps its output)
        const int sideStepX[2] = {{dz, -dz}};
        const int sideStepZ[2] = {{dx, -dx}};
        for (int side = 0; side < 2; ++side) {{
            const BlockPosition sidePosition{{position.x + sideStepX[side], position.y, position.z + sideStepZ[side]}};
            Block sideBlock = Block::Air;
            if (!readBlock(sidePosition, sideBlock)) return;
            if (isRepeater(sideBlock) && repeaterPowered(sideBlock)
                && repeaterOutput(sideBlock, sidePosition) == position) return;
        }}
'''


def t_cpp(t):
    t = rep(t, "    std::size_t scheduledWork = 0;\n", EXPIRY + "    std::size_t scheduledWork = 0;\n", "expiry")
    t = rep(t, TORCH_OLD, TORCH_NEW, "torch")
    t = rep(t, "        if (readFailed) return;\n        if (powered != repeaterPowered(current)) {\n",
            "        if (readFailed) return;\n" + LOCK + "        if (powered != repeaterPowered(current)) {\n", "repeater")
    return t


def main():
    plan = [(locate("Redstone.hpp"), t_hpp), (locate("Redstone.cpp"), t_cpp)]
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            die(f"{path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: already applied, nothing to do."); return
    if done:
        die("Partly applied already - restore the *.before_lock_burnout files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_lock_burnout")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild.")


main()
